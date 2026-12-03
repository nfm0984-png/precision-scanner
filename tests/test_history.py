import unittest
from lib import history


def pos(i, won, cost=1000, cat="SPORTS", pnl=None):
    return {"category": cat, "net_cost": cost, "won": won, "resolved_at": 1700000000 + i * 100, "pnl": pnl if pnl is not None else (50 if won else -cost)}


class History(unittest.TestCase):
    def test_last_20_oldest_first_and_filters(self):
        rows = [pos(i, i % 2 == 0) for i in range(30)] + [pos(99, True, cost=100), pos(98, True, cat="POLITICS"), pos(97, None)]
        dots, pnl, total = history.settled(rows)
        self.assertEqual(len(dots), 20)
        self.assertEqual(total, 30)  # small bets, non-sports and unresolved never count
        self.assertEqual(dots, "".join("W" if i % 2 == 0 else "L" for i in range(10, 30)))

    def test_short_history_is_not_padded(self):
        dots, pnl, total = history.settled([pos(i, True) for i in range(12)])
        self.assertEqual((len(dots), total), (12, 12))

    def test_apply_never_shortens_or_touches_dots20(self):
        dash = {"picks": [{"people": [{"name": "A", "wallet": "0x1", "dots": "WL", "dots20": "WLWL"}]}]}
        history.orca.available = lambda: True
        history.fetch = lambda w: ("W" * 5, 10.0, 5)
        st = history.apply(dash, {})
        x = dash["picks"][0]["people"][0]
        self.assertEqual((x["dots"], x["dots20"], x["fset"]), ("WWWWW", "WLWL", 5))
        self.assertEqual((st["short"], st["backfilled"]), (1, 1))


if __name__ == "__main__":
    unittest.main()
