"""Independent switches and the candidate screen, using synthetic fixtures only."""
import unittest
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_robust import CODES,mask,RobustBook,pace
from m1_robust_history import rank,impacts
from m1_climate_signals import Context
from test_m1_adds_rules import OPEN,CASES,plan,clock,step
from test_m1_ratchet_rules import quote


def make(code,**opts):
    return RobustBook(code,{OPEN:Context("trend",1.55,"original",2.)},
                      CASES["L21"],pace.S06,set(),{OPEN},lambda _:2.,**opts)


class SwitchTests(unittest.TestCase):
    def test_all_masks(self):
        self.assertEqual({mask(c) for c in CODES if c!="P12"},set(range(32)))
        for code in CODES:
            b = make(code)
            self.assertEqual(b.policy,"E3" if mask(code)&16 else "E0")
            self.assertEqual(b.budget(OPEN),1. if mask(code)&4 else 2.)
            b.step(OPEN,100.,100.20,plan(),100.,low=100.,high=100.)
            p = b.active[0]
            quote(b,p,1,1.7*p.risk)
            self.assertEqual(b.partials,int(bool(mask(code)&8)))
            quote(b,p,2,-p.risk)
            self.assertAlmostEqual(b.balance,1000+b.ledger[0]["usd"])

    def test_dispatch_is_separate_from_size(self):
        for code in ("S06","B04","B16","B20","W6"):
            c = clock((0,100.),(100,100.07),(500,100.08))
            b = make(code,clock=c,schedule={OPEN:(150,250)})
            step(b,signal=plan())
            self.assertEqual(len(b.active),int(not(mask(code)&16)))
            self.assertEqual(b.requests[0]["send_ms"],150)
            self.assertEqual(b.requests[0]["arrival_ms"],400)

    def test_pair_effects(self):
        history = [dict(code=c,phase=phase,net=(mask(c)&2)*10.,dd_pct=1.)
                   for c in CODES for phase in ("older","early","late","base","stress","wide")]
        for r in impacts(history):
            self.assertEqual(r["helped"],16 if r["bit"]==2 else 0)
            self.assertEqual(r["tied"],0 if r["bit"]==2 else 16)

    def test_screen_weaker_period_overrules_high_net(self):
        rows = []
        for c in CODES:
            for phase in ("older","early"):
                for cost in (1,2):
                    value = {"W6":300,"S06":400,"P12":500,"B01":200,
                             "B02":150,"B03":200}.get(c,50)
                    rows.append(dict(code=c,phase=phase,cost=cost,sessions=100,
                                trades=39 if c=="B03" else 40,dd_pct=12.,
                                net=2 if c=="B01" and phase=="older" and cost==2 else value))
        self.assertEqual([t["code"] for t in rank(rows) if t["selected"]],["B02"])


if __name__=="__main__":
    unittest.main()
