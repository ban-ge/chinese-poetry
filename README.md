# 古诗词库 · Chinese Poetry

本仓库收录中国古诗文、教材出处、作品合集和诗人时间线。数据采用 UTF-8 编码的 JSON 格式，配套的 Python 工具支持检索、校订和校验，仅使用标准库。

当前收录 **2,434 条诗文、4 组合集、223 条诗人时间线**。作品包括诗、词、散曲、辞赋与文言文，覆盖教材选篇和课外拓展。条数按作品版本计算，同一篇名可能对应不同作者或选段。

[诗文数据](data/poems.json) · [合集](data/collections.json) · [诗人时间线](data/poetTimelines.json) · [查询工具](poetry_store.py) · [项目声明](#项目声明)

## 第一次使用

仅使用数据时直接打开 JSON 即可。命令行工具需要 Python 3.9 或更高版本。以下命令在终端运行。

```bash
git clone https://github.com/ban-ge/chinese-poetry.git
cd chinese-poetry
python3 poetry_store.py validate
python3 poetry_store.py search '静夜思' --author '李白'
python3 poetry_store.py search '论语十二章' --limit 5
```

查询返回 `query`、匹配总数 `total` 和完整记录列表 `results`。标题支持部分匹配，忽略空格和标点，精确匹配优先。作者按姓名匹配。默认返回 10 条，`--limit` 范围为 1 至 100。

## 数据与版本

| 文件 | 内容 |
| --- | --- |
| [data/poems.json](data/poems.json) | 诗文数组，正文和教材信息的维护入口 |
| [data/collections.json](data/collections.json) | 按合集和分组组织的篇名目录。同名作品需再核对作者与正文 |
| [data/poetTimelines.json](data/poetTimelines.json) | 诗人条目。n 为姓名，p 为生平阶段，阶段内 es 为事件，y 为年份，loc 为地点 |
| database/library.sqlite3 | 由诗文数据生成的检索索引，首次查询自动建立，正文文件变化后自动刷新，不纳入 Git |

### 示例记录（节选）

```json
{
  "id": "poems.json:1",
  "title": "静夜思",
  "author": "李白",
  "dynasty": "唐代",
  "content": ["床前明月光，", "疑是地上霜。", "举头望明月，", "低头思故乡。"],
  "grade": 1,
  "term": 2,
  "collection_label": "一年级下册",
  "verification_status": "已核实"
}
```

| 字段 | 使用说明 |
| --- | --- |
| id | 稳定的记录标识。按字符串保存，禁止依赖数组位置。新增记录使用未占用的新 ID，已有 ID 不随排序改变 |
| title、author、dynasty、type | 篇名、作者、朝代和体裁 |
| content | 有序文本片段。按顺序直接拼接即可还原正文，保留标点与异文 |
| grade、term、collection_label | 年级、学期和册次或分类。字段可能缺失或为空，年级 0 不代表幼儿园 |
| textbook_refs | 教材定位，可含 book、page、pdf_page、section、edition、url。印刷页码与 PDF 页码可能不同 |
| textbook_citations | 教材中的引句或片段，用于区分引用与全文收录 |
| verification_status、verification_source | 正文核实状态及可用的核定来源。已核实不等于已收录于教材 |
| supplement_source | 补录渠道与选目出处，可与正文核定来源不同 |
| translation、annotation、appreciation、background | 译文、注释、赏析和创作背景，按实际可用情况提供 |
| author_info、tags、pinyin_override | 可选作者资料、标签和特殊读音修正 |

《论语十二章》在七年级上册和高中选择性必修上册中选取了不同的篇章。可通过册次、首句和记录 ID 区分两个版本。

## Python 示例

以下示例均在仓库根目录运行。

### 按 ID 读取正文

```python
import json
from pathlib import Path

poems = json.loads(Path("data/poems.json").read_bytes())
by_id = {p["id"]: p for p in poems}
print("".join(by_id["poems.json:1"]["content"]))
```

### 按篇名查找不同选段

```python
from poetry_store import search

for poem in search("论语十二章")["results"]:
    print(poem["id"], poem.get("collection_label"), poem["content"][0])
```

## 校订与维护

1. 用 search 确认版本和 ID，对照对应教材或其他可靠底本。正文核实状态与教材收录情况分别维护。
2. 准备 UTF-8 JSON 补丁，只写需要修改的字段。补丁按顶层字段替换，修改 content 或 textbook_refs 时须提供完整数组。改动正文后复查拼音、出处和核实状态。
3. 执行以下命令，将示例 ID 和补丁路径替换为目标记录与实际文件。`correct` 会更新 `data/poems.json` 并重建索引。

```bash
python3 poetry_store.py correct 'poems.json:1' correction.json
python3 poetry_store.py validate
python3 -m unittest -v
git diff --stat
```

新增作品可编辑 data/poems.json。保留独立选段，避免重复导入。validate 检查 ID、作者、篇名、正文、核实状态、拼音长度和重复记录，并读取合集和时间线统计数量。它不对照外部教材，也不判定异文优劣。

### 重建索引

索引缺失或损坏时，可运行 `python3 poetry_store.py build` 从 `data/poems.json` 重新生成。直接修改 SQLite 的内容会在重建时丢失。

## 项目声明

本项目整理中国古诗文及相关资料，供学习、教学、研究和应用开发使用。

### 数据来源

整理与校订过程中参考了[国家中小学智慧教育平台](https://basic.smartedu.cn/)上的统编语文教材，以及[古文岛](https://www.guwendao.net/)、[百度汉语](https://hanyu.baidu.com/)、[百度百科](https://baike.baidu.com/)、[维基文库](https://zh.wikisource.org/)等公开资料。

各篇参考来源有所不同。查阅具体版本时，可按记录中的 `textbook_refs`、`textbook_citations`、`verification_source` 和 `supplement_source` 追溯教材页码、引用范围及补录依据。部分记录的来源信息尚不完整。

### 版权与许可

**代码和数据分别适用以下条款。**

| 内容 | 适用范围与使用条件 |
| --- | --- |
| Python 工具与测试代码 | 采用 [MIT 许可证](LICENSE)。复制或分发代码及其实质性部分时，请保留版权和许可声明。 |
| 项目自主整理且有权授权的部分 | 在项目享有权利的范围内，原创的选编、编排及标注采用 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.zh-hans)。允许复制、改编及商业使用，须注明来源、提供许可链接并标明所作修改。 |
| 已进入公共领域的古诗文原作 | 项目不对原作主张专有权利。现代整理本中的新增内容可能另受保护。 |
| 第三方译文、注释、赏析及其他资料 | 权利归原作者或相关权利人所有。上述 MIT 和 CC BY 4.0 许可不覆盖这些内容。使用或再分发前请核实适用条款，必要时取得授权。 |

同一条记录可能包含不同权利来源的内容。公开可访问或标注“已核实”均不代表整条记录已获自由再分发授权。

自主整理部分的署名示例如下，可按实际使用情况修改。

> 来源：[ban-ge/chinese-poetry](https://github.com/ban-ge/chinese-poetry)，依据 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 使用。修改说明：节选并调整字段顺序。

### 免责声明

古诗文不同版本在选段、用字、断句和标点上可能存在差异。项目不保证资料完整或无误。涉及教学、考试或默写时，请以适用的现行教材及考试要求为准。所列平台与出版机构仅供来源查证，本项目不代表这些机构，也未获其官方背书。

### 权利反馈

如认为某项内容侵犯了您的权益，请通过 [GitHub Issues](https://github.com/ban-ge/chinese-poetry/issues) 提供作品 ID 或文件位置、涉及的字段及可公开查证的权属依据。请勿在公开讨论中上传身份证件、私人联系方式或未脱敏的授权文件。维护者将核查并酌情更正、补充署名或移除相关内容。

### 参与贡献

欢迎通过 [Issues](https://github.com/ban-ge/chinese-poetry/issues) 或 [Pull Requests](https://github.com/ban-ge/chinese-poetry/pulls) 提交校勘建议、资料补充和工具改进。校勘时请附作品 ID、当前文字、建议文字和可核查的出处。涉及教材时，请尽量注明版次、册次与页码。请仅提交有权分享的内容，并注明来源及许可条件。
