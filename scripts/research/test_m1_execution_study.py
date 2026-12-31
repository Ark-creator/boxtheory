"""Regression checks for the quote-only execution variants and matched dates."""
import csv
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_execution_study import CASES, DAY, DELAYS, DOC, ExecutionBook, QuoteClock, selections, engine
from m1_execution_data import END, FINAL, history
from test_m1_managed import BUY, SELL, OPEN


def book(name, **kwargs):
    return ExecutionBook(next(c for c in CASES if c.name == name), **kwargs)


def quotes(data):
    tape = np.array([(OPEN*1000+t,bid,bid+spread) for t,bid,spread in data],
                    dtype=[("time_msc","i8"),("bid","f8"),("ask","f8")])
    return QuoteClock(tape)


def replay(name, clock):
    b = book(name, clock=clock)
    data = clock.tape[clock.tape["time_msc"] >= OPEN*1000]
    b.step(OPEN,data["bid"],data["ask"],BUY,100.)
    return b


class ExecutionChecks(unittest.TestCase):
    def test_spread_uses_only_closed_minute(self):
        t = quotes([(-1000,100,.21), (0,100,.22), (250,100,.21), (400,100,.22)])
        self.assertAlmostEqual(t.spread_cap(OPEN),.21)
        self.assertEqual(replay("E04",t).trace[-1]["decision"], "dynamic_spread")
        self.assertEqual(replay("E10",t).active[0].entry_ms,250)
        self.assertEqual(replay("Momentum09",t).active[0].entry_ms,0)

    def test_first_valid_recheck_and_expiry(self):
        t = quotes([(0,101,.22),(343,100,.22),(500,99.80,.22)])
        self.assertEqual(replay("E05",t).active[0].entry_ms,343)
        self.assertEqual(replay("Momentum09",t).trace[0]["decision"], "drift")
        t = quotes([(0,101,.22),(10000,100,.22)])
        self.assertFalse(replay("E05",t).active)

    def test_adaptive_widens_and_resizes_both_directions(self):
        for p in (BUY, SELL):
            base, widened = book("E06"), book("E06",hot={OPEN})
            for b in (base,widened):
                b.step(OPEN,100.,100.2,p,100.,low=100.,high=100.)
            before, after = base.active[0],widened.active[0]
            self.assertAlmostEqual(p.side*(before.stop-after.stop),.30)
            self.assertLess(after.lots,before.lots)
            self.assertLessEqual(after.planned,5.0+1e-9)
            entry = 100.2 if p.side==1 else 100.
            self.assertAlmostEqual(after.target-entry,3*(entry-after.stop))
            self.assertAlmostEqual(before.target-entry,4*(entry-before.stop))

    def test_trailing_uses_next_minute_open(self):
        b = book("E07")
        b.step(OPEN,100.,100.2,BUY,100.,low=100.,high=105.)
        self.assertEqual(b.trail_updates,0)
        b.step(OPEN+60,105.,105.2,None,100.,low=104.,high=106.)
        self.assertEqual(b.trail_updates,1)
        self.assertAlmostEqual(b.active[0].stop,101.70)
        b.step(OPEN+120,104.,104.2,None,104.,low=100.,high=104.)
        self.assertEqual(b.trailing_exits,1)
        self.assertGreater(b.ledger[0]["usd"],0.)

    def test_later_quotes_cannot_change_earlier_signals(self):
        bars, _, _, _ = history()
        full, hot = selections(engine(bars, FINAL))
        early, hot_early = selections(engine(bars, END))
        t = bars["M1"]["time"]
        self.assertEqual(hot_early, {x for x in hot if x<END})
        for k in full:
            self.assertEqual(early[k],{i:p for i,p in full[k].items() if t[i] < END})
        self.assertEqual(full["E08"] | full["E09"], full["Momentum09"])
        self.assertFalse(full["E08"].keys() & full["E09"].keys())
        self.assertTrue(all(t[i]%DAY>=14*3600 for i in full["E09"]))

    def test_complete_tick_matrix_and_ledger(self):
        def read(name):
            with (DOC/(name+".csv")).open() as f:
                return list(csv.DictReader(f))
        rows = read("ticks")
        matrix = {(r["test"],r["phase"],int(r["delay_ms"]),int(r["cost_multiplier"])) for r in rows}
        expected = {(case.name,phase,delay,cost) for case in CASES for phase in ("all","prior","recent")
                    for delay in DELAYS for cost in (1,2)}
        self.assertEqual(matrix,expected)
        self.assertEqual(len(rows),len(expected))
        trades = read("tick-trades")
        for r in rows:
            self.assertLessEqual(float(r["max_stop_budget_pct"]),.5000001)
            if r["phase"] != "all":
                continue
            group = [t for t in trades if t["test"]==r["test"] and t["delay_ms"]==r["delay_ms"]
                     and t["cost"]==r["cost_multiplier"]]
            self.assertEqual(len(group),int(r["closed"]))
            self.assertAlmostEqual(sum(float(t["usd"]) for t in group), float(r["net_usd"]),places=5)
            self.assertAlmostEqual(sum(float(t["friction"]) for t in group),float(r["costs_usd"]),places=5)


if __name__ == "__main__":
    unittest.main()
