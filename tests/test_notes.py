import unittest

from lib import notes, polywhaler as pw


class NotesTest(unittest.TestCase):
    def test_price_check(self):
        self.assertEqual(notes.price_check({"price": 0.50, "orca": {"polyPrice": 0.53}})["label"], "Kalshi 3¢ cheaper")
        self.assertEqual(notes.price_check({"price": 0.55, "orca": {"polyPrice": 0.53}})["label"], "Polymarket 2¢ cheaper")
        self.assertEqual(notes.price_check({"price": 0.53, "orca": {"polyPrice": 0.533}})["diff"], 0)
        self.assertIsNone(notes.price_check({"price": 0.5, "combo": True, "orca": {"polyPrice": 0.4}}))
        self.assertIsNone(notes.price_check({"price": 0.5, "orca": {}}))

    def test_rings_need_two_backers(self):
        by_w = {"0xa": [{"id": "c1", "conf": 0.9}], "0xb": [{"id": "c1", "conf": 0.9}], "0xc": [{"id": "c2", "conf": 1}]}
        self.assertEqual(len(pw.rings(["0xA", "0xb"], by_w)), 1)
        self.assertEqual(pw.rings(["0xa", "0xc"], by_w), [])

    def test_esports_filter(self):
        self.assertTrue(pw.is_esports({"market": {"category": "esports"}}))
        self.assertTrue(pw.is_esports({"market": {"ticker": "KXVALORANTGAME-26DEC03"}}))
        self.assertTrue(pw.is_esports({"market": {"title": "Dota 2: Team A vs Team B"}}))
        self.assertFalse(pw.is_esports({"market": {"title": "Kansas City wins by over 1.5 points", "ticker": "KXNFLSPREAD-X"}}))

    def test_league_and_matchup(self):
        self.assertEqual(notes.league_of("KXEPLTOTAL"), "EPL")
        self.assertEqual(notes.league_of("KXNCAAMBGAME"), "NCAAB")
        self.assertEqual(notes.league_of("KXDFBPOKALTOTAL"), "DFB Pokal")
        self.assertEqual(notes.emoji_of("EPL"), "⚽")
        self.assertEqual(notes.matchup_from_event({"title": "Aston Villa vs Everton: Total Goals", "sub_title": "AVL vs EVE (Dec 2)"}),
                         "Aston Villa vs Everton")
        self.assertIsNone(notes.matchup_from_event({"title": "Heisman Trophy Winner", "sub_title": "2026-27 season"}))

    def test_bet_label_keeps_real_stat(self):
        lab, _ = notes.leg_label({"title": "Buddy Hield: 2+ threes", "yes_sub_title": "Buddy Hield: 2+"}, "yes")
        self.assertEqual(lab, "Buddy Hield 2+ threes")
        lab, _ = notes.leg_label({"title": "Will over 6.5 goals be scored?", "yes_sub_title": "Reg Time: Over 6.5 goals scored"}, "yes")
        self.assertEqual(lab, "Over 6.5 goals (reg time)")
        lab, _ = notes.leg_label({"title": "Will over 5.5 goals be scored?", "yes_sub_title": "Over 5.5 goals scored"}, "yes")
        self.assertEqual(lab, "Over 5.5 goals")
        lab, _ = notes.leg_label({"title": "Who will win Heisman Trophy?", "yes_sub_title": "Jeremiah Smith"}, "yes")
        self.assertEqual(lab, "Jeremiah Smith")

    def test_when_and_finished(self):
        from datetime import datetime
        from zoneinfo import ZoneInfo
        start = int(datetime(2026, 12, 3, 20, 15, tzinfo=ZoneInfo("America/Los_Angeles")).timestamp())
        now = int(datetime(2026, 12, 3, 10, 30, tzinfo=ZoneInfo("America/Los_Angeles")).timestamp())
        self.assertEqual(notes.game_state(start, "active", now), "upcoming")
        self.assertEqual(notes.when_label(start, "upcoming"), "Thu Dec 3, 8:15 PM PT")
        self.assertEqual(notes.when_label(start, "live"), "LIVE")
        yday = int(datetime(2026, 12, 2, 14, 30, tzinfo=ZoneInfo("America/Los_Angeles")).timestamp())
        self.assertEqual(notes.game_state(yday, "active", now), "finished")
        self.assertEqual(notes.game_state(yday, "finalized", now), "settled")
        today_start = int(datetime(2026, 12, 3, 9, 0, tzinfo=ZoneInfo("America/Los_Angeles")).timestamp())
        self.assertEqual(notes.game_state(today_start, "active", now), "live")


    def test_roster_tag_and_split(self):
        from lib import rosters
        self.assertEqual(rosters.split_prop("Buddy Hield 2+ threes"), ("Buddy Hield", "2+ threes"))
        self.assertEqual(rosters.split_prop("Over 5.5 goals"), None)
        self.assertEqual(rosters.split_prop("Kansas City wins by over 1.5 points"), None)
        # inject a fake daily index — no network
        rosters._MEM["NBA"] = {"by_name": {
            "buddy hield": [{"abbr": "CHI", "team": "Chicago Bulls", "id": "4"}],
            "jalen smith": [{"abbr": "CHI", "team": "Chicago Bulls", "id": "4"}],
            "tre jones": [{"abbr": "CHI", "team": "Chicago Bulls", "id": "4"}],
            "same name": [{"abbr": "LAL", "team": "Los Angeles Lakers", "id": "13"},
                          {"abbr": "BOS", "team": "Boston Celtics", "id": "2"}],
        }}
        self.assertEqual(rosters.tag_bet("Buddy Hield 2+ threes", "NBA", matchup="Cleveland vs Chicago"),
                         "Buddy Hield (CHI) 2+ threes")
        self.assertEqual(rosters.tag_bet("Unknown Player 2+ threes", "NBA"), "Unknown Player 2+ threes")
        # two hits, neither uniquely in the game → omit
        self.assertEqual(rosters.tag_bet("Same Name 2+ points", "NBA", matchup="Cleveland vs Chicago"),
                         "Same Name 2+ points")
        # two hits, exactly one side is in the game → use that
        rosters._MEM["NBA"]["by_name"]["same name"] = [
            {"abbr": "CHI", "team": "Chicago Bulls", "id": "4"},
            {"abbr": "BOS", "team": "Boston Celtics", "id": "2"},
        ]
        self.assertEqual(rosters.tag_bet("Same Name 2+ points", "NBA", matchup="Cleveland vs Chicago"),
                         "Same Name (CHI) 2+ points")
        self.assertEqual(rosters._norm("Christian Anderson Jr."), "christian anderson")
        self.assertEqual(rosters._abbr("NBA", "GS"), "GSW")
        self.assertEqual(rosters._abbr("NBA", "CHI"), "CHI")


class UsualStakeTest(unittest.TestCase):
    def _fills(self, name, bets):
        # bets: list of (ticker, usd) on BUY/Yes unless a tuple is longer
        out = []
        for i, b in enumerate(bets):
            ticker, usd = b[0], b[1]
            side, outcome = (b[2], b[3]) if len(b) > 3 else ("BUY", "Yes")
            out.append({"trader": name, "kalshiId": "id-" + name, "ticker": ticker,
                        "side": side, "outcome": outcome, "usd": usd})
        return out

    def test_high_fun_normal_and_new(self):
        # usual median of 10, 10, 10, 10, 10 = 10; current 30 -> 3.0x 🔥
        hist = self._fills("hot", [("A", 10), ("B", 10), ("C", 10), ("D", 10), ("E", 10)])
        row = {"trader": "hot", "kalshiId": "id-hot", "ticker": "F", "side": "BUY", "outcome": "Yes", "usd": 30}
        info = notes.usual_for(row, fills=hist + [row])
        self.assertEqual(info["tag"], "high")
        self.assertEqual(info["mult"], 3.0)
        self.assertEqual(info["med"], 10)
        self.assertEqual(info["medN"], 5)

        # 5 vs usual 10 -> 0.5x 🎈
        row2 = dict(row, ticker="G", usd=5)
        info = notes.usual_for(row2, fills=hist + [row2])
        self.assertEqual(info["tag"], "fun")
        self.assertEqual(info["mult"], 0.5)

        # 15 vs usual 10 -> 1.5x normal
        row3 = dict(row, ticker="H", usd=15)
        info = notes.usual_for(row3, fills=hist + [row3])
        self.assertEqual(info["tag"], "normal")
        self.assertEqual(info["mult"], 1.5)

        # only two other bets -> new wallet, no guessed multiple
        thin = self._fills("newish", [("A", 10), ("B", 20)])
        row4 = {"trader": "newish", "kalshiId": "id-newish", "ticker": "C", "side": "BUY", "outcome": "Yes", "usd": 60}
        info = notes.usual_for(row4, fills=thin + [row4])
        self.assertEqual(info["tag"], "new")
        self.assertIsNone(info["mult"])
        self.assertEqual(info["medN"], 2)

        # no history at all
        row5 = {"trader": "first", "ticker": "Z", "side": "BUY", "outcome": "Yes", "usd": 12000}
        info = notes.usual_for(row5, fills=[row5])
        self.assertEqual(info["tag"], "new")
        self.assertEqual(info["medN"], 0)
        self.assertIsNone(info["mult"])

    def test_merges_fills_and_excludes_current(self):
        # two fills on the same current market should not inflate usual
        fills = self._fills("w", [("A", 10), ("B", 10), ("C", 10), ("CUR", 20), ("CUR", 40)])
        row = {"trader": "w", "kalshiId": "id-w", "ticker": "CUR", "side": "BUY", "outcome": "Yes", "usd": 60}
        info = notes.usual_for(row, fills=fills)
        self.assertEqual(info["med"], 10)
        self.assertEqual(info["medN"], 3)
        self.assertEqual(info["mult"], 6.0)
        self.assertEqual(info["tag"], "high")

    def test_attach_usual_writes_fields(self):
        fills = self._fills("w", [("A", 8), ("B", 10), ("C", 12)])
        rows = [{"trader": "w", "kalshiId": "id-w", "ticker": "D", "side": "BUY", "outcome": "Yes", "usd": 30},
                {"trader": "stranger", "ticker": "E", "side": "SELL", "outcome": "No", "usd": 11000}]
        notes.attach_usual(rows, fills + rows)
        self.assertEqual(rows[0]["tag"], "high")
        self.assertEqual(rows[0]["mult"], 3.0)
        self.assertEqual(rows[1]["tag"], "new")
        self.assertIsNone(rows[1]["mult"])


if __name__ == "__main__":
    unittest.main()
