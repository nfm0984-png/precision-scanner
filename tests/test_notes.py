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


if __name__ == "__main__":
    unittest.main()
