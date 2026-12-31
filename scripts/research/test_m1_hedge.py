"""Regression paths for paired gold settlement, timing and re-entry."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_hedge import Pairs, summary
from test_m1_managed import BUY, SELL, OPEN


class PairTest(unittest.TestCase):
    def pair(self, mode="immediate", plan=BUY, trigger="swing"):
        book = Pairs(2, trigger, mode)
        book.begin(OPEN, 100., 100.22, 0, plan, 100.)
        self.assertEqual(len(book.active), 2)
        a, b = book.active
        self.assertEqual(a.lots, b.lots)
        self.assertEqual(a.side, -b.side)
        self.assertLessEqual(a.risk, 5.)
        return book

    def test_equal_hedge_has_constant_loss(self):
        for plan in (BUY, SELL):
            b = self.pair(plan=plan)
            for bid in (99, 100, 101):
                self.assertAlmostEqual(b.mark(bid, bid+.22)[0], 1000 - .98*b.active[0].lots)

    def test_replacement_never_resets_mate_stop_or_lifetime(self):
        b = self.pair()
        first_sell = b.active[1]
        b.begin(OPEN+120, 101, 101.22, -1)
        self.assertEqual(b.reopens, 1)
        self.assertIs(b.active[0], first_sell)
        self.assertEqual(first_sell.sl, 103.22)
        self.assertEqual(b.active[1].quote, 101.22)
        self.assertGreater(b.balance, 1000)
        self.assertLess(b.mark(101,101.22)[0], 1000)
        b.begin(OPEN+1800, 100, 100.22, 1)
        self.assertEqual(summary(b, 1)["trades"], 3)
        self.assertEqual(len(b.active), 0)

    def test_fresh_requires_two_later_candles_in_winner_direction(self):
        b = self.pair("fresh")
        b.begin(OPEN+120, 99, 99.22, 1)
        self.assertEqual(len(b.active), 1)
        b.begin(OPEN+180, 99, 99.22, -1)
        b.begin(OPEN+240, 99, 99.22, 1)
        self.assertEqual(b.reopens, 0)
        b.begin(OPEN+300, 99, 99.22, -1)
        self.assertEqual(b.reopens, 1)
        self.assertEqual(b.active[1].side, -1)

    def test_recovered_mate_blocks_new_hedge(self):
        b = self.pair("fresh")
        b.begin(OPEN+120, 101, 101.22, -1)
        b.begin(OPEN+240, 99, 99.22, 1)
        self.assertEqual(b.reopens, 0)
        self.assertEqual(summary(b, 1)["recovered"], 1)

    def test_gap_stop_exits_before_replacement(self):
        b = self.pair()
        b.begin(OPEN+120, 105, 105.22, -1)
        self.assertEqual(b.reopens, 0)
        self.assertEqual(b.trades[0]["reason"], "stop")
        self.assertAlmostEqual(b.trades[0]["exit"], 105.32)
        self.assertLess(b.trades[0]["net"], -b.trades[0]["planned"])

    def test_crossed_protection_uses_price_order(self):
        b = self.pair()
        b.segment(OPEN, 100, 108, .22)
        self.assertEqual([t["reason"] for t in b.trades], ["stop", "target"])
        self.assertAlmostEqual(b.trades[0]["exit"], 103.32)
        self.assertAlmostEqual(b.trades[1]["exit"], 106.56)
        self.assertTrue(summary(b, 1)["winning_pairs"])

    def test_four_ticket_ceiling_and_combined_limit(self):
        b = self.pair()
        b.begin(OPEN+180,100,100.22,0,BUY,100.)
        b.begin(OPEN+360,100,100.22,0,BUY,100.)
        self.assertEqual(len(b.active), 4)
        self.assertLessEqual(b.max_risk, 2.)
        self.assertEqual(b.skips["full"], 1)

    def test_half_risk_profit_is_net_of_costs(self):
        b = self.pair("bank", trigger="half")
        b.begin(OPEN+60, 102.23, 102.45, 0)
        self.assertFalse(b.trades)
        b.begin(OPEN+120, 102.24, 102.46, 0)
        self.assertEqual(len(b.trades), 1)
        self.assertLess(b.banks[0]["pair_equity"], 0)
        self.assertEqual(b.reopens, 0)


if __name__ == "__main__":
    unittest.main()
