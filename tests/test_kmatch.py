import unittest
from lib import kmatch


class KMatch(unittest.TestCase):
    PM = {"0xabc": {"outcomes": ["Over", "Under"], "ask": [0.47, 0.55], "last": [0.46, 0.54]}}

    def pick(self, **kw):
        c = {"ticker": "KX-1", "yesNo": "Yes", "label": "Over", "polySide": "yes", "cid": "0xabc", "price": 0.46, "entry": 0.43}
        c.update(kw)
        return c

    def mk(self):
        return {"KX-1": {"title": "t", "yes_ask_dollars": "0.46", "no_ask_dollars": "0.55"}}

    def test_cheaper(self):
        c = self.pick()
        kmatch.annotate([c], self.mk(), self.PM)
        kx = c["kx"]
        self.assertEqual((kx["yes"], kx["no"], kx["poly"], kx["diff"], kx["cmp"], kx["polyBasis"]), (46, 55, 47, -1, "cheaper", "live"))

    def test_pricier_and_same(self):
        c = self.pick(price=0.50)
        kmatch.annotate([c], self.mk(), self.PM)
        self.assertEqual(c["kx"]["cmp"], "pricier")
        c = self.pick(price=0.47)
        kmatch.annotate([c], self.mk(), self.PM)
        self.assertEqual(c["kx"]["cmp"], "same")

    def test_second_outcome_by_label_and_by_side(self):
        c = self.pick(label="Under", polySide="no", yesNo="No", price=0.55)
        kmatch.annotate([c], self.mk(), self.PM)
        self.assertEqual(c["kx"]["poly"], 55)
        c = self.pick(label="Something else", polySide="no", yesNo="No", price=0.55)
        kmatch.annotate([c], self.mk(), self.PM)
        self.assertEqual(c["kx"]["poly"], 55)

    def test_fallback_to_entry_and_combo(self):
        c = self.pick(cid=None)
        kmatch.annotate([c], self.mk(), {})
        self.assertEqual((c["kx"]["polyBasis"], c["kx"]["poly"]), ("entry", 43))
        k = {"combo": True, "price": 0.3}
        kmatch.annotate([k], {}, {})
        self.assertTrue(k["kx"]["combo"])

    def test_does_not_touch_ranking_fields(self):
        c = self.pick(score=12.3, verdict="STRONG", lane="p-one")
        before = {k: v for k, v in c.items()}
        kmatch.annotate([c], self.mk(), self.PM)
        self.assertEqual({k: v for k, v in c.items() if k != "kx"}, before)


if __name__ == "__main__":
    unittest.main()
