"""Pure synthetic risk checks for the archived MT5 limit study."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_limits_rules import LimitBook, POLICIES, decide
from m1_exposure import CASES
from test_m1_adds_rules import clock, step, plan, OPEN

BASE,COMBINED,DAILY,BOTH,FLEX,BUFFER = POLICIES


def bar(b,minute,bid,signal=None):
    b.step(OPEN+minute*60,bid,bid+.2,signal,bid,low=bid,high=bid)


class Limits(unittest.TestCase):
    def test_exact_cap_and_profit_is_not_extra_combined_room(self):
        self.assertEqual(decide(BOTH,1000,1000,1000,10,2),(None,1.,False))
        self.assertEqual(decide(BOTH,1000,1000,1000,10.01,2)[0],"combined")
        self.assertEqual(decide(DAILY,1050,1050,1000,20,2)[0],None)
        self.assertEqual(decide(BOTH,1050,1050,1000,20,2)[0],"combined")
        self.assertEqual(decide(BOTH,989,989,1000,0,2)[0],"day_floor")
        self.assertEqual(decide(FLEX,980,980,1000,0,2)[0],"day_floor")

    def test_full_ticket_rejected_both_directions(self):
        for side in (1,-1):
            b = LimitBook(CASES[0],COMBINED,())
            for i in range(3):
                bid = 100.+side*i*2
                bar(b,i,bid,plan(bid,side))
            self.assertEqual(len(b.active),2)
            self.assertEqual(b.skips["combined"],1)
            self.assertEqual((b.entries,b.last_entry),(2,OPEN+60))

    def test_loss_carries_until_next_day_and_gap_overrun(self):
        b = LimitBook(CASES[0],BOTH,())
        bar(b,0,100.,plan())
        bar(b,1,96.)
        self.assertLess(b.balance,989)
        bar(b,2,100.,plan())
        self.assertEqual(b.skips["day_floor"],1)
        self.assertFalse(b.active)
        bar(b,1440,100.,plan())
        self.assertEqual(b.opening,b.balance)
        self.assertEqual(len(b.active),1)

    def test_reduction_never_reduces_future_budget(self):
        b = LimitBook(CASES[0],FLEX,())
        bar(b,0,100.,plan())
        bar(b,1,96.)
        bar(b,2,100.,plan())
        p = b.active[0]
        self.assertTrue(p.reduced)
        self.assertLess(p.planned,b.balance*.01)
        self.assertGreaterEqual(b.balance-p.planned,980.-1e-8)
        self.assertEqual(b.risk_pct,1.)

    def test_slip_in_transit_is_reserved_for_next_ticket(self):
        b = LimitBook(CASES[0],BOTH,(),clock=clock((0,100.),(100,100.1),(60000,102.)),wire=250)
        step(b,signal=plan())
        step(b,minute=1,signal=plan(102.))
        self.assertGreater(b.requests[0]["fill_stop_pct"],1.)
        self.assertEqual(len(b.requests),1)
        self.assertEqual(b.trace[-1]["gate"],"combined")
        self.assertEqual(len(b.active),1)

    def test_reduction_at_first_quote_and_frozen_quantity(self):
        b = LimitBook(CASES[0],BUFFER,(),clock=clock((0,100.),(60000,102.),(60200,102.1)),wire=250)
        step(b,signal=plan())
        step(b,minute=1,signal=plan(102.))
        order = b.requests[-1]
        self.assertTrue(order["reduced"])
        self.assertEqual(order["lots"],b.active[-1].lots)
        self.assertGreaterEqual(order["day_after_stops_pct"],-1.8000001)
        self.assertLess(b.active[-1].filled_day,-1.8)
        self.assertEqual(b.risk_pct,1.)


if __name__=="__main__":
    unittest.main()
