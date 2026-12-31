"""Synthetic checks for the offline L21 / WF1 risk sensitivity study."""
import sys
import unittest
from types import SimpleNamespace
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_exposure import CASES, RISKS, account, flat_target
from test_m1_adds_rules import clock, step, plan, OPEN
from m1_lab import stamp


class Exposure(unittest.TestCase):
    def test_isolated_sizing_and_frozen_ticket(self):
        for c in CASES:
            for risk in RISKS:
                b = account(c,risk,(),clock=clock((0,100.),(300,100.2)),pre=150,wire=250)
                step(b,signal=plan())
                p = b.active[0]
                frozen = b.requests[0]
                self.assertEqual(p.lots,frozen["lots"])
                self.assertLessEqual(p.planned,risk*10+1e-8)
                self.assertGreater((p.lots+.01)*(p.planned/p.lots),risk*10)
                self.assertGreater(frozen["fill_stop_pct"],risk)
            self.assertEqual(account(c,.5,()).risk_pct,.5)

    def test_unlisted_risk(self):
        for risk in (0,-1,float("nan"),float("inf"),3.):
            with self.assertRaises(ValueError):
                account(CASES[0],risk,())

    def test_flat_target_ignores_unsettled_profit(self):
        trades = [dict(opened=OPEN,closed=OPEN+120,usd=1100.),
                  dict(opened=OPEN+60,closed=OPEN+180,usd=-150.)]
        book = SimpleNamespace(ledger=trades)
        self.assertEqual(flat_target(book),("",None))
        trades.append(dict(opened=OPEN+240,closed=OPEN+300,usd=50.))
        self.assertEqual(flat_target(book),(stamp(OPEN+300),2000.))


if __name__=="__main__":
    unittest.main()
