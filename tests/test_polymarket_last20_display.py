"""Precision shows each capper's Polymarket last-20 strip (20 dots, W-L, P&L) - display only."""
import os, re, subprocess, shutil, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _read(p):
    with open(os.path.join(ROOT, p), encoding="utf-8") as f:
        return f.read()


class Last20Display(unittest.TestCase):
    def test_scan_passes_last20_to_display_fields_only(self):
        s = _read("scan.py")
        i = s.index('d20 = x.get("dots20")')
        block = s[i:i + 420]
        self.assertIn('x["dots"] = d20[-20:]', block)
        self.assertIn('x["fpnl"] = x["pnl20"]', block)
        self.assertNotIn("eliteTier", block)
        self.assertNotIn('x["dots20"] =', block)

    def test_strip_markup(self):
        js = _read("docs/app.js")
        for needle in ['dgrid', 'dot e', 'newest', 'of 20 settled', 'oldest', 'fpnl']:
            self.assertIn(needle, js)

    def test_polymarket_only_links_and_freshness(self):
        js = _read("docs/app.js")
        self.assertIn("whale-scanner-kexg2auz/", js)
        self.assertIn("scanner-paper-race/", js)
        self.assertIn("Full feeds", js)
        self.assertIn("STALE_MIN = 45", js)
        self.assertIn("visibilitychange", js)
        self.assertIn("180000", js)
        self.assertNotIn("kalshi-scanner/", js)

    def test_every_tab_still_reachable(self):
        js = _read("docs/app.js")
        keys = set(re.findall(r'data-panel="(\w+)"', js))
        for k in ["picks", "deck", "coming", "ranked", "backed", "soccer", "combos", "all", "alerts", "top", "cash", "score", "how"]:
            self.assertIn(k, keys)
            self.assertIn('["%s",' % k, js)  # listed in primaryTabs/moreTabs, so it gets a button

    def test_js_parses(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node not available")
        subprocess.check_call([node, "-e", "new Function(require('fs').readFileSync(%r,'utf8'))" % os.path.join(ROOT, "docs/app.js")])


if __name__ == "__main__":
    unittest.main()
