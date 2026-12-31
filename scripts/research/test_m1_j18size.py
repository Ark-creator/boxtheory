"""Causal sizing, book-level exposure limits and paired controls for J18."""
from dataclasses import replace
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_j18size import RULES,Book,ceiling,votes,panel,j
from m1_j18size_followup import gain_limit
from test_m1_u04blend import ACTIVE,DRIVE,account
from test_m1_frontier import OPEN,CASES,bar,clock,plan,step

R = RULES["R03"]
STRONG = replace(DRIVE,m5=1,m15=1,m30=1)


def size_book(name,ctx=STRONG,**opts):
    meta = {OPEN+60*k:ctx for k in range(15)}
    trial = "R03" if name.startswith("A") else None
    return Book(name+"-P35",meta,CASES["U04"],j.f.pace.S06,set(),set(meta),lambda _:2.,trial=trial,**opts)


class TestSize(unittest.TestCase):
    def test_vote_direction(self):
        self.assertEqual(votes(STRONG,1),4)
        self.assertEqual(votes(STRONG,-1),0)
        x = replace(STRONG,efficiency=-.2,fast=-.2,m5=-1,m15=1,m30=-1)
        self.assertEqual(votes(x,-1),4)
        self.assertEqual(votes(x,1),1)

    def test_loss_and_volatility_priority(self):
        for maximum in (4.8,8.,12.):
            self.assertEqual(ceiling(R,maximum,STRONG,1,.49,960,1000),2.)
            self.assertEqual(ceiling(R,maximum,STRONG,1,.49,961,1000),maximum)
            self.assertEqual(ceiling(R,maximum,STRONG,-1,.49,1100,1100),2.)
            for ratio,expected in ((1.5,maximum),(1.51,4.),(2.,2.)):
                self.assertEqual(ceiling(R,maximum,replace(STRONG,ratio=ratio),1,.49,1000,1000),expected)
            self.assertEqual(ceiling(R,maximum,replace(STRONG,last_tr=4.8),1,.49,1000,1000),4.)

    def test_cost_thresholds(self):
        for atr,expected in ((.74,2.),(.75,4.),(1.49,4.),(1.5,12.)):
            self.assertEqual(ceiling(R,12.,replace(STRONG,atr=atr),1,.50,1000,1000),expected)

    def test_remaining_volume(self):
        class Holding:
            lots = 2.
        b = size_book("A80")
        self.assertEqual(b.sizing(OPEN,1,4000.,4000.,.2,3997.,1000.,[Holding()]),0.)
        self.assertEqual(b.sizing(OPEN,1,4000.,4000.,.2,3997.,0.,[]),0.)

    def test_static_unchanged(self):
        for name in ("U04","J18"):
            a,b = size_book(name),account(name,STRONG)
            for x in (a,b):
                bar(x,bid=3999.8,distance=3.)
            self.assertEqual(a.active,b.active)
            self.assertEqual(a.skips,b.skips)
        low = replace(STRONG,m5=-1,m15=-1,efficiency=-.2,fast=-.2)
        for name,expected in (("A80",.5),("F80",2.)):
            x = size_book(name,low)
            bar(x,bid=3999.8,distance=3.)
            self.assertEqual(x.active[0].lots,expected)

    def test_delay_keeps_submission(self):
        b = size_book("A80",clock=clock((0,3999.8),(151,4000.),(400,4000.6),(401,4001.)),
                      pre=150,wire=250)
        step(b,signal=plan(3999.8,1))
        p, = b.active
        self.assertEqual(p.lots,2.)
        self.assertEqual((p.lots,p.stop,p.entry_ms),(b.requests[0]["lots"],b.requests[0]["stop"],400))
        self.assertFalse(b.wants_trail(OPEN))

    def test_earned_exposure(self):
        for balance,limit in ((790.,4.),(1000.,4.),(1250.,9.),(2000.,12.)):
            self.assertEqual(gain_limit(balance),limit)
            self.assertLessEqual(.02*(limit-4)*balance,.5*max(0.,balance-1000.))

    def test_unknown(self):
        self.assertEqual(len(panel()),9)
        with self.assertRaises(ValueError):
            Book.parse("A120-P40")
        with self.assertRaises(ValueError):
            Book.parse("A400-P35")


if __name__=="__main__":
    unittest.main()
