"""A return can move complete ID pairs without changing the source edition."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from review_pairs import check


class ReviewTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / 'source.txt'
        self.draft = self.root / 'new'
        self.draft.mkdir()
        self.first = '★★0000001★★ 山道\n☆☆0000001☆☆ 山路\n'
        self.last = '★★0000002★★ 海辺\n☆☆0000002☆☆ 海边\n'
        self.source.write_text(self.first + self.last, encoding='utf-8')
        (self.draft / 'rewritten.txt').write_text(self.last, encoding='utf-8')
        self.edit = self.draft / 'translated.txt'
        self.edit.write_text(self.first, encoding='utf-8-sig')

    def test_moved_ids(self):
        self.assertEqual(check(self.draft, self.source, global_ids=True)['pairs'], 2)
        with self.assertRaises(ValueError):
            check(self.draft, self.source)

    def test_lost_duplicate_changed_source(self):
        for case in (self.first + self.last, self.first.replace('山道', '里道'), self.first.replace('1', '3')):
            self.edit.write_text(case, encoding='utf-8')
            with self.assertRaises(ValueError):
                check(self.draft, self.source, global_ids=True)
        self.edit.unlink()
        with self.assertRaises(ValueError):
            check(self.draft, self.source, global_ids=True)


if __name__ == '__main__':
    unittest.main()
