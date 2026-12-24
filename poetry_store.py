"""Offline catalogue for ban-ge/chinese-poetry. Python 3.9+, standard library only."""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import tempfile
import unicodedata

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data'
DB = ROOT / 'database/library.sqlite3'
REPOSITORY = 'https://github.com/ban-ge/chinese-poetry'


def key(text):
    return ''.join(c.casefold() for c in unicodedata.normalize('NFKC', text)
                   if not c.isspace() and not unicodedata.category(c).startswith('P'))


def validate(records):
    ids, works = set(), set()
    for p in records:
        uid = p['id']
        if not isinstance(uid, str) or not uid.strip() or uid in ids:
            raise ValueError(f'无效或重复 ID {uid}')
        ids.add(uid)
        lines = p['content']
        if not (p['title'].strip() and p['author'].strip() and isinstance(lines, list)
                and all(isinstance(s, str) for s in lines) and ''.join(lines).strip()):
            raise ValueError(f'{uid} 篇名、作者或正文无效')
        work = p['author'], p['title'], ''.join(lines)
        if work in works:
            raise ValueError(f'{uid} 作者、篇名和正文重复')
        works.add(work)
        if p['verification_status'] not in ('已核实', '未核实'):
            raise ValueError(f'{uid} 核实状态无效')
        override = p.get('pinyin_override')
        if override:
            values = [override.get('title'), *override.get('lines', [None]*len(lines))]
            texts = [p['title'], *lines]
            if len(values) != len(texts) or any(v is not None and
                    (not isinstance(v, list) or len(v) != len(re.findall(r'[\u3400-\u4dbf\u4e00-\u9fff\U00020000-\U0003134f]', t))
                     or not all(isinstance(s, str) and s.strip() for s in v))
                    for t, v in zip(texts, values)):
                raise ValueError(f'{uid} 拼音修正必须与正文逐字对应')
    if not ids:
        raise ValueError('词库为空')


def load():
    rows = json.loads((DATA/'poems.json').read_bytes())
    validate(rows)
    return rows


def atomic_write(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        temp = Path(tmp.name)
        tmp.write(data)
    try:
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def build():
    data = (DATA/'poems.json').read_bytes()
    rows = json.loads(data)
    validate(rows)
    digest = hashlib.sha256(data).hexdigest()
    DB.parent.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=DB.parent, delete=False) as tmp:
        path = Path(tmp.name)
    try:
        with closing(sqlite3.connect(path)) as conn, conn:
            conn.executescript('''
                CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
                CREATE TABLE poems (id TEXT PRIMARY KEY, source_index INTEGER,
                    title_key TEXT, author_key TEXT, raw_json TEXT NOT NULL);
                CREATE INDEX by_author ON poems(author_key);
                CREATE INDEX by_title ON poems(title_key);
            ''')
            conn.execute("INSERT INTO metadata VALUES ('sha256',?)", (digest,))
            conn.executemany('INSERT INTO poems VALUES (?,?,?,?,?)', (
                (r['id'], i, key(r['title']), key(r['author']), json.dumps(r, ensure_ascii=False))
                for i, r in enumerate(rows)))
            if conn.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
                raise ValueError('索引完整性检查失败')
        os.replace(path, DB)
    finally:
        path.unlink(missing_ok=True)
    return {'records': len(rows), 'sha256': digest, 'database': str(DB)}


def ensure_index():
    digest = hashlib.sha256((DATA/'poems.json').read_bytes()).hexdigest()
    if DB.exists():
        with closing(sqlite3.connect(DB.as_uri()+'?mode=ro', uri=True)) as conn:
            if conn.execute("SELECT value FROM metadata WHERE key='sha256'").fetchone() == (digest,):
                return DB
    build()
    return DB


def search(title, author=None, limit=10):
    term = key(title)
    if not term or not 1 <= limit <= 100:
        raise ValueError('请输入有效篇名，返回数量须为 1 至 100')
    with closing(sqlite3.connect(ensure_index().as_uri()+'?mode=ro', uri=True)) as conn:
        where = 'instr(title_key, ?) > 0'
        params = [term]
        if author:
            where += ' AND author_key = ?'
            params.append(key(author))
        total = conn.execute('SELECT count(*) FROM poems WHERE '+where, params).fetchone()[0]
        results = conn.execute('SELECT raw_json FROM poems WHERE '+where+
            ' ORDER BY title_key=? DESC,length(title_key),title_key,author_key,source_index LIMIT ?',
            [*params, term, limit])
        return {'query': title, 'total': total, 'results': [json.loads(r[0]) for r in results]}


def correct(uid, patch):
    if not isinstance(patch, dict) or not patch or 'id' in patch:
        raise ValueError('请提供非空的字段对象，不可修改 id')
    rows = load()
    record = next((r for r in rows if r['id'] == uid), None)
    if record is None:
        raise ValueError('未找到指定记录 ID')
    record.update(patch)
    validate(rows)
    atomic_write(DATA/'poems.json', (json.dumps(rows, ensure_ascii=False, indent=2)+'\n').encode())
    build()
    return {'status': 'updated', 'id': uid, 'fields': list(patch), 'preserved_on_rebuild': True}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='action', required=True)
    commands.add_parser('build', help='重建本地 SQLite 索引')
    commands.add_parser('validate', help='检查作品与关联数据文件')
    query = commands.add_parser('search', help='按标题检索')
    query.add_argument('title')
    query.add_argument('--author')
    query.add_argument('--limit', type=int, default=10)
    edit = commands.add_parser('correct', help='按 ID 修正 JSON 并重建索引')
    edit.add_argument('id')
    edit.add_argument('patch', type=Path)
    args = parser.parse_args()
    try:
        if args.action == 'validate':
            result = {'poems': len(load()), **{f.stem: len(json.loads(f.read_bytes()))
                     for f in [DATA/'collections.json', DATA/'poetTimelines.json']}}
        elif args.action == 'build':
            result = build()
        elif args.action == 'correct':
            result = correct(args.id, json.loads(args.patch.read_bytes()))
        else:
            result = search(args.title, args.author, args.limit)
    except (ValueError, TypeError, KeyError, OSError, sqlite3.Error) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))
