"""Kalshi Scanner last-20 (real settled bets) is mirrored as a DISPLAY-ONLY strip. No network."""
import os, re, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class KalshiFormDisplay(unittest.TestCase):
    def test_display_only_wiring(self):
        s = open(os.path.join(ROOT, "scan.py")).read()
        self.assertIn('kform = {(c.get("nickname") or "").lower(): c["form20"]', s)
        # the strip overrides x["dots"] (display); the elite inputs dots20/pnl20 are never set from it
        blk = s[s.index("kf = kform.get("):s.index("kf = kform.get(") + 400]
        self.assertIn('x["dots"] = kf["dots"][-20:]', blk)
        self.assertNotIn("dots20", blk)
        self.assertNotIn("pnl20", blk)

    def test_front_end_shows_20_dots_with_newest_marked(self):
        a = open(os.path.join(ROOT, "docs", "app.js")).read()
        self.assertIn("slice(real ? -20 : -10)", a)
        self.assertIn(" newest", a)
        self.assertIn("of 20", a)


if __name__ == "__main__":
    unittest.main()
