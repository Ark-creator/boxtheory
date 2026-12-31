"""Checks for the offline switch, including how new proposals are sized."""
from dataclasses import replace
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_faswitch import Context,Book,gate,setting,trail,panel,j,old,EPS,MAX
from test_m1_u04blend import ACTIVE
from test_m1_frontier import CASES,OPEN,bar,step,plan,clock
from m1_faswitch_retest import first_touch
import numpy as np

R = old.Rule(2,3.,4)
SWING = Context(**vars(replace(ACTIVE,m5=-1,m15=-1,efficiency=.1,fast=.1,turns=10,
                    ratio=1.,last_tr=1.5,atr=2.,kind="original")),body=.7)


def route(name="M12",ctx=SWING,side=1,basis=1000.,cost=.49):
    return setting(name,R,ctx,side,cost,basis,1000.)


def account(name,ctx=SWING,**opts):
    info = {OPEN+k*60:ctx for k in range(20)}
    return Book(name+"-P35",info,CASES["U04"],j.f.pace.S06,set(),set(info),lambda _:2.,**opts)


class SwitchTest(unittest.TestCase):
    def test_first_touch(self):
        m = np.zeros(14,dtype=[("time","i8")]+[(k,"f8")for k in ("open","close","low","high")])
        m["time"] = OPEN+np.arange(14)*60
        m["open"],m["close"],m["low"],m["high"] = 101.,102.,100.5,103.
        m["low"][4] = 100.
        self.assertEqual(first_touch(m,1,1,100.),5)
        m["low"][5:] = 0.
        self.assertEqual(first_touch(m,1,1,100.),5)
        m["close"][4] = 99.
        self.assertIsNone(first_touch(m,1,1,100.))
        m["high"][1:4] = 102.5
        self.assertEqual(first_touch(m,1,-1,103.),5)
        m["time"][5] += 60
        self.assertIsNone(first_touch(m,1,-1,103.))

    def test_retest_expiry(self):
        m = np.zeros(14,dtype=[("time","i8")]+[(k,"f8")for k in ("open","close","low","high")])
        m["time"] = OPEN+np.arange(14)*60
        m["open"],m["close"],m["low"] = 101.,102.,100.5
        m["low"][11] = 99.
        self.assertIsNone(first_touch(m,1,1,100.))
        m["low"][10] = 99.
        self.assertEqual(first_touch(m,1,1,100.),11)

    def test_mirrored_full_size(self):
        for side in (1,-1):
            ctx = replace(SWING,body=.4*side,m5=-side,m15=-side,m30=-side)
            self.assertEqual(route(ctx=ctx,side=side),(12.,"swing"))
            self.assertEqual(route("M48",ctx,side),(4.8,"swing"))
            self.assertEqual(route("D2",ctx,side),(2.,"swing"))
            self.assertEqual(route(ctx=replace(ctx,body=0.),side=side),(2.,"adaptive"))

    def test_market_priority(self):
        for x in (replace(SWING,ratio=1.51),replace(SWING,last_tr=4.8)):
            self.assertEqual(route(ctx=x),(2.,"guard"))
            self.assertEqual(route(ctx=replace(x,kind="breakout")),(2.,"guard"))
        self.assertEqual(route(basis=960.),(2.,"guard"))
        self.assertEqual(route(basis=960.01),(12.,"swing"))
        self.assertEqual(route(ctx=replace(SWING,ratio=1.50)),(12.,"swing"))
        self.assertEqual(gate(replace(SWING,ratio=2.),.49),"condition")
        self.assertEqual(gate(replace(SWING,atr=.734),.49),"atr_cost")
        self.assertIsNone(gate(replace(SWING,atr=.735),.49))

    def test_turns_and_strength(self):
        for ctx in (replace(SWING,turns=9),replace(SWING,efficiency=-.21)):
            self.assertEqual(route(ctx=ctx)[1],"adaptive")
        self.assertEqual(route(cost=.67)[1],"adaptive")
        self.assertEqual(route(ctx=replace(SWING,efficiency=-.2))[1],"swing")
        self.assertEqual(route(ctx=replace(SWING,kind="breakout",m5=1,m15=1)),(12.,"trend"))

    def test_unchanged_references(self):
        for code in ("F120","A120","J18"):
            rule = R if code=="A120" else None
            self.assertEqual(setting(code,rule,SWING,1,.49,940.,1000.),
                             (old.ceiling(rule,MAX[code],SWING,1,.49,940.,1000.),"reference"))

    def test_per_fill_stop(self):
        for k,pair in (("swing",(1.25,1.5)),("guard",(1.,1.25)),("trend",(2.,2.5))):
            self.assertEqual(trail(k,"drive","M12"),pair)
            self.assertEqual(trail(k,"shock","D3"),(1.75,2.))
            self.assertIsNone(trail(k,"drive","D3"))
        self.assertIsNone(trail("adaptive","drive","M48"))

    def test_limits_at_order(self):
        for name,lots in (("M12",3.),("M48",1.2),("D2",.5)):
            b = account(name)
            bar(b,bid=3999.8,distance=3.)
            p, = b.active
            self.assertEqual((p.lots,p.pattern),(lots,"swing"))
            self.assertEqual(b.sizing(OPEN,1,4000.,4000.,.2,3997.,1000.,[p]),0.)

    def test_delayed(self):
        b = account("M48",clock=clock((0,3999.8),(151,4000.),(400,4000.6),(401,4001.)),
                    pre=150,wire=250)
        step(b,signal=plan(3999.8,1))
        p, = b.active
        self.assertEqual((p.lots,p.stop,p.entry_ms),(b.requests[0]["lots"],b.requests[0]["stop"],400))
        self.assertEqual((p.lots,p.pattern),(1.2,"swing"))

    def test_known_profiles(self):
        self.assertEqual(len(panel()),8)
        with self.assertRaises(ValueError):
            Book.parse("M12-P40")


if __name__=="__main__":
    unittest.main()
