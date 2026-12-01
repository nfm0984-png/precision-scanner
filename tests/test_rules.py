import os, sys, unittest
from datetime import datetime
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import rules, procheck  # noqa: E402

PT = ZoneInfo("America/Los_Angeles")


def ts(y, mo, d, h, mi=0):
    return int(datetime(y, mo, d, h, mi, tzinfo=PT).timestamp())


NOW_AM = ts(2026, 11, 30, 9)
NOW_PM = ts(2026, 11, 30, 20)


def base(**kw):
    c = {"source": "poly", "ticker": "KXSERIEAGAME-26NOV30LECATA-ATA", "yesNo": "No", "league": "SEA", "price": 0.47,
         "entry": 0.48, "usd": 1500, "agree": 1, "cappers": ["w1"], "startTs": ts(2026, 11, 30, 9, 30) + 3600,
         "capN": 91, "capRoi": 16.5, "people": [{"name": "w1", "stake": 1500}]}
    c.update(kw)
    return c


class Window(unittest.TestCase):
    def test_today_only_before_7pm(self):
        self.assertTrue(rules.window_ok(ts(2026, 11, 30, 17), NOW_AM))
        self.assertFalse(rules.window_ok(ts(2026, 12, 1, 12), NOW_AM))

    def test_today_and_tomorrow_after_7pm(self):
        self.assertTrue(rules.window_ok(ts(2026, 12, 1, 12), NOW_PM))
        self.assertFalse(rules.window_ok(ts(2026, 12, 2, 12), NOW_PM))

    def test_started_games_out(self):
        self.assertFalse(rules.window_ok(NOW_AM - 60, NOW_AM))


class Gates(unittest.TestCase):
    def test_passes(self):
        self.assertEqual(rules.gates(base(startTs=ts(2026, 11, 30, 12)), NOW_AM), [])

    def test_min_stake(self):
        self.assertIn("lead capper bet under $1,000", rules.gates(base(usd=999, startTs=ts(2026, 11, 30, 12)), NOW_AM))

    def test_lead_capper_must_bet_1000(self):
        # $2,400 total from three small bets is NOT enough: the lead capper's own bet must be $1,000+
        c = base(usd=2400, people=[{"name": "a", "stake": 900}, {"name": "b", "stake": 800}, {"name": "c", "stake": 700}], startTs=ts(2026, 11, 30, 12))
        self.assertIn("lead capper bet under $1,000", rules.gates(c, NOW_AM))
        c["people"][1]["stake"] = 1000
        self.assertEqual(rules.gates(c, NOW_AM), [])
        self.assertIn("lead capper bet under $1,000", rules.gates(base(people=[], startTs=ts(2026, 11, 30, 12)), NOW_AM))

    def test_big_backers_and_rank(self):
        c = base(people=[{"name": "a", "stake": 999}, {"name": "b", "stake": 1000}, {"name": "c", "stake": 5000}])
        self.assertEqual([x["name"] for x in rules.big_backers(c)], ["c", "b"])
        solo = {"tier": "proven", "score": 30, "anchor": {"name": "a"}, "eliteBackers": [], "anchorQ": 10}
        duo = {"tier": "proven", "score": 20, "anchor": {"name": "b"}, "eliteBackers": [{"name": "c"}], "anchorQ": 10}
        none = {"tier": "proven", "score": 99, "anchor": None, "eliteBackers": []}
        self.assertEqual(sorted([none, solo, duo], key=rules.rank_key, reverse=True), [duo, solo, none])

    def test_slip_6c(self):
        self.assertTrue(rules.slip_ok(0.54, 0.48))
        self.assertFalse(rules.slip_ok(0.55, 0.48))
        self.assertIn("price >6c worse than entry", rules.gates(base(price=0.56, startTs=ts(2026, 11, 30, 12)), NOW_AM))

    def test_payout_floor_and_locks(self):
        self.assertFalse(rules.price_ok(0.95))
        self.assertFalse(rules.price_ok(1.0))
        self.assertTrue(rules.price_ok(0.90))

    def test_mm_jackpot_flip(self):
        for k in ("mm", "jackpot", "flipped"):
            self.assertTrue(rules.gates(base(startTs=ts(2026, 11, 30, 12), **{k: True}), NOW_AM))

    def test_max_pay(self):
        self.assertEqual(rules.max_pay(0.48, 0.47), 0.54)
        self.assertEqual(rules.max_pay(0.88, 0.88), 0.91)


class Exclusions(unittest.TestCase):
    def test_nba_single(self):
        self.assertIn("NBA single (elite 40–54¢ only)", rules.exclusions(base(ticker="KXNBAGAME-26NOV30WASCHA-WAS", league="NBA")))

    def test_elite_nba_band_only(self):
        nba = dict(ticker="KXNBAGAME-26NOV30WASCHA-WAS", league="NBA", price=0.44, anchor={"name": "elite"})
        self.assertEqual(rules.exclusions(base(**nba)), [])
        self.assertIn("NBA single (elite 40–54¢ only)", rules.exclusions(base(**{**nba, "price": 0.39})))
        self.assertIn("NBA single (elite 40–54¢ only)", rules.exclusions(base(**{**nba, "price": 0.55})))
        self.assertIn("NBA single (elite 40–54¢ only)", rules.exclusions(base(ticker=nba["ticker"], league="NBA", price=0.44)))
        # Kalshi 55–82¢ dead band still applies even with an elite anchor
        self.assertIn("Kalshi single 55-82c", rules.exclusions(base(source="kalshi", price=0.70, anchor={"name": "elite"})))

    def test_tennis(self):
        self.assertIn("tennis", rules.exclusions(base(ticker="KXATPMATCH-X", league="ATP")))

    def test_props(self):
        self.assertIn("player prop", rules.exclusions(base(ticker="KXNFLPASSYDS-X", bt="player prop")))

    def test_kalshi_single_dead_band(self):
        self.assertIn("Kalshi single 55-82c", rules.exclusions(base(source="kalshi", price=0.70)))
        self.assertEqual(rules.exclusions(base(source="kalshi", price=0.45)), [])
        self.assertEqual(rules.exclusions(base(source="poly", price=0.70)), [])

    def test_pileup(self):
        self.assertIn("5+ whale pileup", rules.exclusions(base(agree=5)))
        self.assertEqual(rules.exclusions(base(agree=4)), [])

    def test_demoted(self):
        self.assertIn("regine/falcon999", rules.exclusions(base(cappers=["Falcon999"])))

    def test_combo_tennis_leg(self):
        c = base(source="kalshi", combo=True, legs=[{"ticker": "KXWTAMATCH-1", "league": "WTA"}, {"ticker": "KXNFLGAME-1"}])
        self.assertIn("tennis leg", rules.exclusions(c))

    def test_combo_nba_legs_ok(self):
        c = base(source="kalshi", combo=True, ticker="KXMVE-1", league="", legs=[{"ticker": "KXNBAGAME-1"}, {"ticker": "KXNFLGAME-1"}])
        self.assertEqual(rules.exclusions(c), [])


class Legs(unittest.TestCase):
    def test_three_leg_combo_out(self):
        c = base(source="kalshi", combo=True, ticker="KXMVE-1", legs=[{"ticker": "KXNFLGAME-1"}] * 3)
        self.assertIn("combo over 2 legs", rules.exclusions(c))

    def test_coin_flip(self):
        self.assertEqual(rules.coin_flip(3000, 2800, 1, 1), "flip")
        self.assertEqual(rules.coin_flip(6000, 2000, 1, 1), "keep")
        self.assertEqual(rules.coin_flip(1000, 900, 3, 1), "keep")


class Lanes(unittest.TestCase):
    def test_kalshi_combo(self):
        self.assertEqual(rules.lanes_for(base(source="kalshi", combo=True, ticker="KXMVE-1")), ["k-combo"])

    def test_kalshi_soccer(self):
        self.assertEqual(rules.lanes_for(base(source="kalshi")), ["k-soccer"])

    def test_kalshi_nfl_single_not_a_lane(self):
        self.assertEqual(rules.lanes_for(base(source="kalshi", ticker="KXNFLGAME-1", league="NFL")), [])

    def test_poly_dog(self):
        self.assertIn("p-dog", rules.lanes_for(base(ticker="KXNHLGAME-1", league="NHL", price=0.35)))

    def test_poly_proven_only_good(self):
        self.assertIn("p-proven", rules.lanes_for(base(source="poly-proven", provenVerdict="GOOD")))
        self.assertNotIn("p-proven", rules.lanes_for(base(source="poly-proven", provenVerdict="CAUTION")))

    def test_poly_one_whale_needs_record(self):
        self.assertIn("p-one", rules.lanes_for(base(ticker="KXNHLGAME-1", league="NHL", price=0.6)))
        self.assertEqual(rules.lanes_for(base(ticker="KXNHLGAME-1", league="NHL", price=0.6, capN=5)), [])

    def test_poly_nhl_favorite_two_whales_not_a_lane(self):
        self.assertEqual(rules.lanes_for(base(ticker="KXNHLGAME-1", league="NHL", price=0.6, agree=2)), [])

    def test_elite_lane_bypass(self):
        c = base(ticker="KXNFLGAME-1", league="NFL", price=0.60, agree=2, capN=5, capRoi=6)
        self.assertEqual(rules.lanes_for(c), [])
        self.assertEqual(rules.assign_lanes(c), [])
        c["anchor"] = {"name": "elite"}
        self.assertEqual(rules.assign_lanes(c), ["e-lead"])
        # a pick already in a lane keeps that lane
        soccer = base(source="kalshi", anchor={"name": "elite"})
        self.assertEqual(rules.assign_lanes(soccer), ["k-soccer"])


class Ranking(unittest.TestCase):
    def test_small_sample_never_tops_proven(self):
        small = base(capN=4, capRoi=300.0)
        prov = base(capN=120, capRoi=8.0)
        for c in (small, prov):
            c["lanes"] = rules.lanes_for(c)
            c["tier"] = rules.proven_tier(c)
            c["score"] = rules.score(c, {"points": 30 if c is small else 0})
        ranked = sorted([small, prov], key=rules.rank_key, reverse=True)
        self.assertIs(ranked[0], prov)

    def test_red_flag_ranks_last(self):
        a = {"tier": "proven", "score": 40, "redFlags": ["smart money heavily on the other side"]}
        b = {"tier": "building", "score": 10, "redFlags": []}
        self.assertIs(sorted([a, b], key=rules.rank_key, reverse=True)[0], b)

    def test_shrink(self):
        self.assertLess(rules.shrink(100, 5, 30), rules.shrink(30, 300, 30))

    def test_verdict_and_stake(self):
        c = {"tier": "proven", "score": 30, "redFlags": []}
        self.assertEqual(rules.verdict(c), "STRONG")
        self.assertEqual(rules.stake_note("STRONG"), "$4")
        self.assertEqual(rules.stake_note("STRONG", {"combo": True, "tier": "proven"}), "$5")
        c["pro"] = {"verdict": "CAUTION"}
        self.assertEqual(rules.verdict(c), "GOOD")
        c["pro"] = {"verdict": "OK"}
        c["redFlags"] = ["x"]
        self.assertEqual(rules.verdict(c), "LEAN")
        self.assertEqual(rules.stake_note("LEAN"), "$2")


class ProCheck(unittest.TestCase):
    def test_devig(self):
        p = procheck.devig([procheck.american_to_p("-188"), procheck.american_to_p("+158")])
        self.assertAlmostEqual(sum(p), 1.0, places=6)
        self.assertGreater(p[0], 0.6)

    def test_team_match_city_initial(self):
        mk = lambda d, n, a: {"team": {"displayName": d, "shortDisplayName": n, "name": n, "abbreviation": a}}
        self.assertFalse(procheck.team_match("New York R", mk("New York Islanders", "Islanders", "NYI")))
        self.assertTrue(procheck.team_match("New York R", mk("New York Rangers", "Rangers", "NYR")))
        self.assertTrue(procheck.team_match("Carolina", mk("Carolina Panthers", "Panthers", "CAR")))

    def test_verdicts(self):
        self.assertEqual(procheck.verdict(0.60, 0.55, False, False), "GOOD")
        self.assertEqual(procheck.verdict(0.40, 0.30, False, False), "GOOD")
        self.assertEqual(procheck.verdict(0.45, 0.47, False, False), "CAUTION")
        self.assertEqual(procheck.verdict(0.50, 0.49, False, False), "OK")
        self.assertEqual(procheck.verdict(0.60, 0.55, True, False), "CAUTION")
        self.assertEqual(procheck.verdict(None, 0.5, False, True), "OK")


if __name__ == "__main__":
    unittest.main()
