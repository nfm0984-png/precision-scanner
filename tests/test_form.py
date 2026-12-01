import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import form


class FormTest(unittest.TestCase):
    def test_kalshi_order_dedupe_and_cap(self):
        sr = {"picks": {"a|T1|Yes": {"capper": "Ann", "startTs": 3, "status": "win"},
                        "a|T2|Yes": {"capper": "Ann", "startTs": 1, "status": "loss"},
                        "a|T3|Yes": {"capper": "Ann", "startTs": 5, "status": "open"}}}
        tp = {"picks": [{"id": "a|T1|Yes", "nickname": "Ann", "startTs": 3, "status": "loss"},
                        {"id": "a|T4|No", "nickname": "Ann", "startTs": 4, "status": "push"}]}
        self.assertEqual(form.kalshi_seq(sr, tp)["ann"], "LWP")
        many = {"picks": {"x|%d" % i: {"capper": "B", "startTs": i, "status": "win" if i % 2 else "loss"} for i in range(30)}}
        self.assertEqual(len(form.kalshi_seq(many, None)["b"]), 10)
        self.assertEqual(form.kalshi_seq(many, None)["b"][-1], "W")

    def test_poly_and_merge(self):
        p = {"capperHistory": {"cappers": [{"name": "Z", "wallet": "0xAB", "last20": {"dots": "WWLX"}}, {"name": "E", "last20": {"dots": ""}}]}}
        m = form.poly_seq(p)
        self.assertEqual(m, {"z": "WWL", "0xab": "WWL"})
        self.assertEqual(form.merge(m, {"z": "W"})["z"], "WWL")

    def test_medians_need_history(self):
        h = {"cappers": {"A": [{"cost": c} for c in (10, 20, 30, 40, 50)], "B": [{"cost": 5}]}}
        self.assertEqual(form.kalshi_medians(h), {"a": 30.0})

    def test_kalshi_last20_merges_baked_and_pnl(self):
        sr = {"picks": {"a|T1|Yes": {"capper": "Ann", "startTs": 1, "status": "win", "cost": 40, "contracts": 100}}}
        baked = {"Ann": {"dots": "LWLWLWLWLWLWLWLWLWLW", "pnl": 12.5, "n": 20}}
        rec = form.kalshi_last20(sr, None, n=20, extras=baked)
        self.assertEqual(rec["ann"]["dots"], "LWLWLWLWLWLWLWLWLWLW")
        self.assertEqual(rec["ann"]["pnl"], 12.5)
        # without a longer baked strip, rebuild from ticks and compute P&L
        rec2 = form.kalshi_last20(sr, None, n=20)
        self.assertEqual(rec2["ann"]["dots"], "W")
        self.assertEqual(rec2["ann"]["pnl"], 60.0)
        self.assertEqual(rec2["ann"]["vol"], 40.0)

    def test_kalshi_seq_result_alias_and_extras_list(self):
        tp = {"picks": [{"nickname": "Bo", "ticker": "KX", "yesNo": "Yes", "startTs": 2, "result": "loss"}]}
        extra = {"picks": [{"id": "bo|KX2|No", "name": "Bo", "startTs": 3, "status": "win"}]}
        self.assertEqual(form.kalshi_seq(None, tp, extras=extra)["bo"], "LW")


class MatchupTest(unittest.TestCase):
    def test_no_espn_league_uses_source_title_or_unknown(self):
        import scan
        self.assertEqual(scan.matchup_of({"ticker": "KXCS2GAME-26DEC01X-FLY", "game": "Counter-Strike: 100 Thieves vs. FlyQuest"}),
                         ("Counter-Strike: 100 Thieves vs FlyQuest", "source title"))
        self.assertEqual(scan.matchup_of({"ticker": "KXMLBNEXTTEAM-26X-NONE", "game": "Enrique Hernández Next Team"}), ("matchup unknown", None))
        self.assertEqual(scan.matchup_of({"ticker": "KXMVEZ", "combo": True, "game": "MVE", "legs": [{"ticker": "KXCS2GAME-26DEC01Y-A", "game": "A vs B"}]})[0], "A vs B")


if __name__ == "__main__":
    unittest.main()
