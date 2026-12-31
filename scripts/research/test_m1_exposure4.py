"""Use synthetic trades to check budget boundaries and delays, without MT5 access."""
from pathlib import Path
import unittest
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))

from m1_exposure4 import Book,PROFILES,BASE,guard,f,unpack
from test_m1_frontier import CASES,OPEN,clock,step,bar,plan
from test_m1_ratchet_rules import quote


def account(code,strong=True,kind="original",atr=2.,**opts):
    c,_ = unpack(code)
    info = {OPEN+60*i:f.Features("trend",1.,kind,atr,1) for i in range(16)}
    return Book(code,info,CASES[c],f.pace.S06,set(),set(info) if strong else set(),lambda _:atr,**opts)


class ExposureTests(unittest.TestCase):
    def test_two_sides_all_tiers(self):
        for prefix in BASE:
            for label,p in PROFILES.items():
                for strong,losses,raw in ((True,0,2),(False,0,1),(True,1,.75),(False,2,.50)):
                    for side in (-1,1):
                        b = account(prefix+"-"+label,strong)
                        b.streak = losses
                        bar(b,side=side,bid=4000.)
                        t, = b.active
                        pct = raw if label=="S40" and raw!=2 else raw*p.ticket/2
                        self.assertEqual(t.tier,pct)
                        self.assertAlmostEqual(t.basis,1000.)
                        unit = abs(t.entry-t.stop)+.17
                        self.assertLessEqual(t.planned,pct*10+1e-7)
                        self.assertGreater((t.lots+.01)*unit,pct*10-1e-7)
                        self.assertAlmostEqual(t.book_pct,t.planned/10)
                        self.assertEqual(t.original_tier,t.tier)

    def test_low_atr_reduction_is_applied_once(self):
        for label in ("P40","S40","P35"):
            for name in BASE:
                for atr in (1.59,1.60):
                    b = account(name+"-"+label,kind="pullback",atr=atr)
                    bar(b,bid=4000.)
                    t, = b.active
                    factor = .5 if name=="U04" and atr<1.60 else 1.
                    self.assertEqual(t.tier,PROFILES[label].ticket*factor)
                    self.assertEqual(t.original_tier,PROFILES[label].ticket)

    def test_aggregate_and_daily_limits_are_independent(self):
        self.assertEqual(guard(PROFILES["P20"],1000.,31.,1000.,1000.),"combined")
        self.assertEqual(guard(PROFILES["A40"],1000.,31.,1000.,1000.),"day_floor")
        self.assertIsNone(guard(PROFILES["A40"],1000.,31.,1002.,1000.))
        self.assertIsNone(guard(PROFILES["P40"],1000.,40.,1000.,1000.))
        self.assertEqual(guard(PROFILES["P40"],1000.,40.01,1000.,1000.),"combined")
        self.assertEqual(guard(PROFILES["P40"],975.,16.,975.,1000.),"day_floor")

    def test_four_percent_cannot_stack(self):
        for c in ("B02-P40","U04-P40","U04-S40"):
            b = account(c)
            bar(b,bid=4000.)
            bar(b,offset=1,bid=4002.)
            self.assertEqual(len(b.active),1)
            self.assertEqual(b.skips["combined"],1)

    def test_stop_loss_room_blocks_same_day_and_resets(self):
        b = account("U04-P40")
        bar(b,bid=4000.)
        t, = b.active
        quote(b,t,1,-t.risk)
        self.assertEqual(b.streak,1)
        bar(b,offset=3,bid=4000.)
        self.assertFalse(b.active)
        self.assertEqual(b.skips["day_floor"],1)
        nxt = OPEN+86400
        b.info[nxt] = b.info[OPEN]
        b.step(nxt,4000.,4000.2,plan(4000.),4000.,low=4000.,high=4000.)
        self.assertEqual(b.active[0].tier,1.5)

    def test_frozen_lots_survive_adverse_transit(self):
        for side in (-1,1):
            b = account("U04-P40",clock=clock((0,4000.),(150,4000.),(400,4000.+side*.3)),
                        pre=150,wire=250)
            step(b,signal=plan(4000.,side))
            p, = b.active
            order, = b.requests
            self.assertEqual((p.lots,p.entry_ms),(order["lots"],400))
            self.assertLessEqual(order["planned_pct"],4.)
            self.assertGreater(p.actual_pct,4.)
            self.assertEqual(p.tier,4.)


if __name__=="__main__":
    unittest.main()
