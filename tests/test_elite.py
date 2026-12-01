import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import elite


def person(name, dots, rec, roi, sport, stake, med, month="+$10.0k", kname=None, alt=None):
    p = {"name": name, "dots": dots, "rec": list(rec), "roi": roi, "stake": stake, "med": med, "month": month,
         "sportRec": {"sport": sport[0], "w": sport[1], "l": sport[2], "n": sport[1] + sport[2], "roi": sport[3]}}
    if kname is not None:
        p["kname"] = kname
    if alt:
        p["sportAlt"] = alt
    return p


# Last night's case (Dec 1, CS2 100 Thieves vs FlyQuest), stats as the scanners showed them
JIAOWOBABA = person("jiaowobaba", "WWWWWWWLWWWWWWWLWWLW", (59, 20), 10.9, ("Esports", 0, 0, None), 19500, 1148, "+$19.5k",
                    alt={"w": 29, "l": 9, "n": 38, "roi": 15.2, "sport": "Esports"})  # CS2 29-9 from the capper ledger, not the per-sport file
SPARTACHIO = person("spartachio", "LLLLWWWWWWWWLLLLWLLL", (49, 48), 21.3, ("Esports", 0, 0, None), 4000, 2080)
FORGELABS = person("ForgeLabs", "LLWLWLLLLLLLWWWLWWWL", (38, 36), 10.6, ("Esports", 0, 0, None), 4000, 13500, "-$69.2k")
GOLDSTAR = person("goldstar1", "LLLLLLWLLWLWWWWWLLLL", (106, 186), 6.5, ("Esports", 0, 0, None), 3400, 3000)


class Classify(unittest.TestCase):
    def test_cold_by_last20_or_month(self):
        self.assertEqual(elite.classify(SPARTACHIO)[0], "cold")
        self.assertEqual(elite.classify(FORGELABS)[0], "cold")
        self.assertEqual(elite.classify(GOLDSTAR)[0], "cold")
        p = person("x", "WWWWWWWWWWWWWWWWWWWW", (100, 50), 10, ("NBA", 30, 10, 12), 2000, 1000, month="-$1.0k")
        self.assertEqual(elite.classify(p)[0], "cold")

    def test_elite_needs_proven_hot_and_not_small(self):
        self.assertEqual(elite.classify(JIAOWOBABA)[0], "elite")
        hot_unproven = person("y", "WWWWWWWWWWWWWWLLLLLW", (10, 5), 10, ("NBA", 3, 1, 20), 2000, 1000)
        self.assertEqual(elite.classify(hot_unproven)[0], "solid")
        small = dict(JIAOWOBABA, stake=500)
        self.assertEqual(elite.classify(small)[0], "solid")
        no_sport = dict(JIAOWOBABA, sportAlt=None)
        self.assertNotEqual(elite.classify(no_sport)[0], "elite")

    def test_kalshi_capper_uses_overall_record(self):
        k = person("k", "WWWWWWWLLWWWLWWWWWLW", (229, 170), None, ("", 0, 0, None), 4440, 959, kname="k", month="", )
        k["allTime"] = "+$61.2k"
        k["kGraded"] = [399, 77131.8]
        self.assertEqual(elite.classify(k)[0], "elite")
        loser = dict(k, rec=[47, 105])
        self.assertNotEqual(elite.classify(loser)[0], "elite")


class Tweaks(unittest.TestCase):
    """Noel Dec 1 8:17 AM."""
    def test_arbitrage_book_cannot_lead(self):
        arb = person("ippeiarbs", "WWWWWWWWWWWWWWWWWWWL", (371, 29), None, ("", 0, 0, None), 1229, 1000, kname="ippeiarbs", month="")
        arb["allTime"] = "+$113.5k"
        arb["kGraded"] = [400, -1651.86]
        c, why = elite.classify(arb)
        self.assertNotEqual(c, "elite")
        self.assertTrue(any("per graded bet" in w for w in why))
        arb["kGraded"] = None  # unknown profit fails the floor too
        self.assertNotEqual(elite.classify(arb)[0], "elite")

    def test_winning_last20_beats_small_loss(self):
        j = dict(JIAOWOBABA, dots20="WLWWLWWWLLLWWWWWWLWW", pnl20=-767, vol20=60000)
        self.assertNotEqual(elite.classify(j)[0], "cold")
        big = dict(j, pnl20=-9000)
        self.assertEqual(elite.classify(big)[0], "cold")
        fallback = dict(j, vol20=None, med=1148)  # 2x usual = $2,296
        self.assertNotEqual(elite.classify(fallback)[0], "cold")
        self.assertEqual(elite.classify(dict(fallback, pnl20=-3000))[0], "cold")
        even = dict(j, dots20="WLWLWLWLWLWLWLWLWLWL")  # 10-10 isn't a winning last 20
        self.assertEqual(elite.classify(even)[0], "cold")


class Splits(unittest.TestCase):
    def test_hot_specialist_beats_cold_pile(self):
        thieves = {"people": [JIAOWOBABA, person("b2", "WWWWWWWWWWWLLWWWWWWW", (40, 10), 12, ("Esports", 20, 5, 18), 2400, 2000)]}
        flyquest = {"people": [SPARTACHIO, FORGELABS, GOLDSTAR]}  # 3 cappers, $11.4k: headcount and dollars both favour FlyQuest
        qa, qb = elite.side_quality([thieves]), elite.side_quality([flyquest])
        self.assertIsNotNone(qa)
        self.assertIsNone(qb)
        self.assertEqual(elite.split(qa, qb), "a")
        self.assertEqual(thieves["anchor"]["name"], "jiaowobaba")
        self.assertEqual([p["name"] for p in thieves["eliteBackers"]], ["b2"])
        self.assertEqual(len(flyquest["coldNotes"]), 3)

    def test_close_quality_is_a_coin_flip(self):
        self.assertEqual(elite.split(20.0, 15.0), "flip")
        self.assertEqual(elite.split(None, None), "flip")
        self.assertEqual(elite.split(10.0, 25.0), "b")

    def test_cold_never_boosts(self):
        c = {"people": [JIAOWOBABA, SPARTACHIO, FORGELABS]}
        elite.annotate(c)
        self.assertEqual(c["eliteBackers"], [])
        self.assertEqual(elite.boost(c), round(0.3 * c["anchorQ"], 2))


if __name__ == "__main__":
    unittest.main()
