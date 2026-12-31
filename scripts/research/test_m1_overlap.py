"""Offline examples of independently managed positions on a common quote."""
import sys
import unittest
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_overlap import run, POLICIES, OverlapBook
from test_m1_managed import OPEN, BUY, SELL, replay


def sample(path, plans, policy, ordered=False):
    def bridge(m, signals, rules, a, b, *, ledger, **opts):
        r, book = run(m, signals, a, b, 3, policy, **opts)
        ledger.extend(book.ledger)
        return r
    return replay(path, plans, ordered=ordered, engine=bridge)


class OverlapTest(unittest.TestCase):
    def test_ten_slots_and_loss_limit(self):
        for slots in (4, 8, 9, 10):
            for policy in POLICIES:
                book = OverlapBook(3, policy, 1, slots=slots)
                self.assertEqual(book.daily_limit, max(8, slots))
                book.day, book.entries, book.losses = 0, max(8, slots)-1, 0
                self.assertIsNone(book.entry_guard(OPEN, BUY, 100, 100.2))
                book.entries += 1
                self.assertEqual(book.entry_guard(OPEN, BUY, 100, 100.2), "daily")
                book.entries, book.losses = 3, 3
                self.assertEqual(book.entry_guard(OPEN, BUY, 100, 100.2), "daily")
        for bad in (0,11):
            with self.assertRaises(ValueError):
                OverlapBook(3, "independent", 1, slots=bad)

    def test_ten_mixed_trades_then_reject_next_and_manage_exits(self):
        book = OverlapBook(3, "swing", 1, slots=10)
        for i in range(11):
            plan = BUY if i%2==0 else SELL
            book.step(OPEN+i*60,100.,100.20,plan,100.,low=100.,high=100.)
            self.assertEqual(len(book.active), min(10,i+1))
        self.assertEqual(book.skips["daily"],1)
        self.assertEqual(sum(t.side==1 for t in book.active),5)
        book.step(OPEN+660,100.,100.20,None,100.,low=100.,high=104.)
        self.assertEqual(len(book.active),5)
        self.assertTrue(all(t.side==1 for t in book.active))
        book.step(OPEN+720,100.,100.20,None,100.,low=100.,high=112.)
        self.assertEqual((book.peak_open,len(book.active),len(book.ledger)),(10,0,10))
        self.assertTrue(all(t["planned"]<=.005*t["basis"]+1e-8 for t in book.ledger))

    def test_same_minute_exit_and_daily_limits(self):
        for policy in POLICIES:
            book = OverlapBook(3, policy, 1)
            book.day, book.entries, book.losses = 0, 0, 0
            book.last_exit = OPEN
            self.assertEqual(book.entry_guard(OPEN, BUY, 100,100.2), "spacing")
            book.entries = 8
            self.assertEqual(book.entry_guard(OPEN+60, SELL, 100,100.2), "daily")
            book.entries, book.losses = 3,3
            self.assertEqual(book.entry_guard(OPEN+60, BUY, 100,100.2), "daily")

    def test_opposite_can_open_and_close_without_closing_first(self):
        for ordered in (True, False):
            for policy in POLICIES:
                r, rows = sample([(100,), (100,104), (104,112)], {1:BUY,2:SELL}, policy, ordered)
                if policy == "classic":
                    self.assertEqual(len(rows),1)
                    continue
                self.assertEqual((r["peak_open"],r["opposite"]), (2,1))
                self.assertEqual([t["side"] for t in rows],[-1,1])
                self.assertEqual([t["reason"] for t in rows],["stop","target"])
                self.assertEqual(rows[1]["sl"],97)
                self.assertEqual(rows[1]["tp"],109.8)

    def test_fallback_requires_opposing_position(self):
        sell = replace(SELL, period=-1)
        for first in (BUY,SELL,None):
            plans={2:sell}
            if first:
                plans[1]=first
            r,_=sample([(100,), (100,), (112,)],plans,"swing")
            self.assertEqual(r["opposite"], int(first==BUY))

    def test_same_side_allowed_on_next_bar_with_policy_gate(self):
        for policy in POLICIES:
            for bid in (100,100.46,100.47):
                r,_=sample([(100,bid), (bid,), (112,)],{1:BUY,2:BUY},policy)
                expected=policy in ("independent","swing") or (policy=="covered" and bid>=100.47)
                self.assertEqual(r["same"],int(expected))

    def test_four_slots_and_separate_brackets(self):
        r, rows = sample([(100,)]*5+[(112,)],{1:BUY,2:SELL,3:BUY,4:SELL,5:BUY},"independent")
        self.assertEqual((len(rows),r["peak_open"]), (4,4))
        self.assertEqual(r["opposite"],3)
        self.assertTrue(all(t["planned"] <= t["basis"]*.005 + 1e-8 for t in rows))
        self.assertEqual({t["sl"] for t in rows},{97,103})

    def test_mixed_mark_uses_common_price_for_equal_positions(self):
        # A slightly closer stop offsets the first position's marked costs
        # so the second order rounds down to the same 1.44-lot size.
        sell = replace(SELL, stop=103.19)
        book = OverlapBook(3, "independent", 1)
        book.step(OPEN,100.,100.20,BUY,100.,low=100.,high=100.)
        book.step(OPEN+60,100.,100.20,sell,100.,low=98.,high=102.)
        a,b = book.active
        self.assertEqual(a.lots,b.lots)
        self.assertAlmostEqual(book.drawdown, .94*a.lots/1000)
        self.assertEqual(book.mixed_minutes,1)


if __name__=="__main__":
    unittest.main()
