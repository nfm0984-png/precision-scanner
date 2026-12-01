import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import extras


class SplitChecklist(unittest.TestCase):
    """Regression (Dec 1 8:31 AM run): quality-split dicts have no heavyUsd."""
    def test_quality_split_line(self):
        c = {"price": 0.6, "entry": 0.58, "source": "poly",
             "split": {"winUsd": 5000, "otherUsd": 9000, "winN": 1, "otherN": 3, "winQ": 21.7, "otherQ": 0, "by": "capper quality"}}
        items, _ = extras.checklist(c)
        self.assertTrue(any("capper quality" in str(i) for i in items))

    def test_legacy_split_line(self):
        c = {"price": 0.6, "split": {"heavyUsd": 9000, "otherUsd": 2000}}
        items, _ = extras.checklist(c)
        self.assertTrue(any("Lopsided split" in str(i) for i in items))


if __name__ == "__main__":
    unittest.main()
