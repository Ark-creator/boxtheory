"""Closed-candle route, gross sizing, delayed order and stop checks."""
from dataclasses import replace
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_g15exit import Book,j,LIMITS,PROTECTED,panel
from test_m1_u04blend import ACTIVE,DRIVE
from test_m1_frontier import CASES,OPEN,bar,step,plan,clock

D = replace(DRIVE,m5=1,m15=1,m30=1,atr=2.,ratio=1.,last_tr=1.,kind="original")


def account(name,ctx=D,**opts):
    info = {OPEN+k*60:ctx for k in range(20)}
    return Book(name+"-P35",info,CASES["U04"],j.f.pace.S06,set(),set(info),lambda _:2.,**opts)


class ProtectedTests(unittest.TestCase):
    def test_panel(self):
        self.assertEqual(set(panel()),{x+"-P35" for x in ("G15D4","J18","F48","U04","GJ4","G48","GJ48")})
        for x in ("GJ48-P40","GJ48","G12-P35"):
            with self.assertRaises((ValueError,AssertionError,RuntimeError)):
                Book.parse(x)

    def test_protected_cap(self):
        for model in PROTECTED:
            for ctx,factor in ((D,1.),(replace(D,m5=0),.5),(replace(D,m5=0,ratio=1.51),.25)):
                b = account(model,ctx)
                bar(b,bid=3999.8,distance=3.)
                p, = b.active
                cap = 4. if model in ("G15D4","GJ4") else 4.8
                self.assertEqual((p.factor,p.ceiling),(factor,cap*factor))
                self.assertAlmostEqual(p.lots,cap*factor/4.)
                self.assertAlmostEqual(p.gross,cap*factor)

    def test_guard_boundaries(self):
        for model in PROTECTED:
            r = account(model).protection
            self.assertEqual(j.prior.gate(r,replace(D,atr=.979),1,.49),"atr_cost")
            self.assertEqual(j.prior.gate(r,replace(D,ratio=2.),1,.49),"condition")
            self.assertIsNone(j.prior.gate(r,replace(D,atr=.98,m5=-1,m15=-1),1,.49))
            self.assertEqual(j.prior.weight(r,replace(D,ratio=1.5),1,.49,960.01,1000.),1.)
            self.assertEqual(j.prior.weight(r,replace(D,m15=0,atr=1.4),1,.49,960.,1000.),.125)

    def test_drive_trail_and_no_loosening(self):
        for model in PROTECTED:
            for ctx in (D,replace(D,last_tr=5.),ACTIVE):
                b = account(model,ctx)
                bar(b,bid=3999.8,distance=3.)
                p, = b.active
                enabled = ctx!=D or model in ("G15D4","G48")
                self.assertEqual(b.wants_trail(OPEN),enabled)
                b.manage(OPEN+60,p.entry+6.,p.entry+6.2)
                self.assertEqual(p.stop>p.original_sl,enabled)
                stop = p.stop
                b.manage(OPEN+120,p.entry+5.5,p.entry+5.7)
                self.assertEqual(p.stop,stop)

    def test_at_submission_in_either_direction(self):
        for model in PROTECTED:
            for side in (1,-1):
                ctx = replace(D,efficiency=.3*side,fast=.35*side,m5=side,m15=side,m30=side)
                tape = clock((0,3999.8),(151,4000.),(400,4000.6),(401,4001.))
                b = account(model,ctx,clock=tape,pre=150,wire=250)
                step(b,signal=plan(3999.8,side))
                p, = b.active
                req, = b.requests
                self.assertEqual((b.routes[OPEN],p.entry_ms),("drive",400))
                self.assertEqual((p.lots,p.stop,p.target),(req["lots"],req["stop"],req["target"]))
                self.assertLessEqual(p.gross,LIMITS[model])
                self.assertEqual(b.wants_trail(OPEN),model in ("G15D4","G48"))


if __name__=="__main__":
    unittest.main()
