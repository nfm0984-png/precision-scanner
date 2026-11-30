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
        self.assertEqual(len(form.kalshi_seq(many, None)["b"]), 20)
        self.assertEqual(form.kalshi_seq(many, None)["b"][-1], "W")

    def test_poly_and_merge(self):
        p = {"capperHistory": {"cappers": [{"name": "Z", "wallet": "0xAB", "last20": {"dots": "WWLX"}}, {"name": "E", "last20": {"dots": ""}}]}}
        m = form.poly_seq(p)
        self.assertEqual(m, {"z": "WWL", "0xab": "WWL"})
        self.assertEqual(form.merge(m, {"z": "W"})["z"], "WWL")

    def test_medians_need_history(self):
        h = {"cappers": {"A": [{"cost": c} for c in (10, 20, 30, 40, 50)], "B": [{"cost": 5}]}}
        self.assertEqual(form.kalshi_medians(h), {"a": 30.0})


if __name__ == "__main__":
    unittest.main()
