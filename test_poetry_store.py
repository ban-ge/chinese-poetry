import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import poetry_store as store


class StoreTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        config = patch.multiple(store, DATA=root, DB=root/'database/library.sqlite3')
        config.start()
        self.addCleanup(config.stop)
        self.path = root/'poems.json'
        self.rows = [dict(id=str(i), title='同题', author='甲', content=[text],
                          verification_status='未核实')
                     for i, text in enumerate(('甲。', '乙。'))]
        self.save()

    def save(self):
        self.path.write_text(json.dumps(self.rows), encoding='utf-8')

    def test_versions(self):
        found = store.search('《同题》', '甲', limit=1)
        self.assertEqual(found['total'], 2)
        self.assertEqual(len(found['results']), 1)
        self.assertEqual(store.search('同题', '乙')['total'], 0)

    def test_refresh_and_stable_id(self):
        store.build()
        self.rows.reverse()
        self.rows[0]['title'] = '改题'
        self.save()
        self.assertEqual(store.search('改题')['results'][0]['id'], '1')
        store.correct('1', {'content': ['丙。']})
        store.build()
        self.assertEqual(store.search('改题')['results'][0]['content'], ['丙。'])

    def test_reject_invalid_updates(self):
        before = self.path.read_bytes()
        for change in ({'id': '2'}, {'content': []}, {'content': ['乙。']}):
            with self.assertRaises(ValueError):
                store.correct('0', change)
        self.assertEqual(before, self.path.read_bytes())
