"""Closed-bar scores, allocation ceilings, portfolio and order checks."""
from dataclasses import replace
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_m1_entryguard import CLEAR
from test_m1_frontier import CASES,OPEN,bar,step,plan,clock
from m1_qualitysize import Book,size,j,BENCH,panel,parent,mode,Size


def account(model,ctx=CLEAR,**opts):
    info = {OPEN+k*60:ctx for k in range(20)}
    return Book(model+"-P35",info,CASES["U04"],j.f.pace.S06,set(),set(info),lambda _:2.,**opts)


def choose(ctx=CLEAR,setting="Q",side=1,cost=.49,basis=1000.):
    return size("E03"+setting,ctx,side,cost,basis,1000.)


class TestQualitySizing(unittest.TestCase):
    def test_profiles(self):
        self.assertEqual(len(set(panel())),12)
        for name in BENCH:
            self.assertEqual(mode(name),"original")
            self.assertEqual(parent(name+"R"),name)
        for bad in ("U04","GJ4","E04Q","E02X","E03UR"):
            with self.assertRaises(ValueError):
                account(bad)

    def test_strong_buys_and_sells(self):
        for side in (1,-1):
            ctx = replace(CLEAR,m5=side,m15=side,m30=side,body=side,fast=side*.2,hour=side*.3)
            for suffix,f in (("",1.),("U",.75),("Q",1.),("R",1.)):
                self.assertEqual(choose(ctx,suffix,side),Size(4,False,1.,f,False))
            weak = replace(ctx,m5=0)
            self.assertEqual(choose(weak,"Q",side),Size(4,False,.5,.5,False))
            self.assertEqual(choose(weak,"R",side),Size(4,False,.5,.75,True))

    def test_pressure_and_noise_thresholds(self):
        for ctx in (replace(CLEAR,hour=-.2),replace(CLEAR,turns=10,efficiency=.2),
                    replace(CLEAR,last_tr=4.8)):
            self.assertEqual(choose(ctx),Size(4,True,1.,.5,False))
            self.assertEqual(choose(replace(ctx,m5=0),"R"),Size(4,True,.5,.25,False))
        for ctx in (replace(CLEAR,ratio=1.51),replace(CLEAR,atr=1.46)):
            self.assertEqual(choose(ctx,"R"),Size(4,True,.5,.25,False))
        self.assertEqual(choose(replace(CLEAR,ratio=1.50,atr=1.47)),Size(4,False,1.,1.,False))

    def test_quality_thresholds_and_drawdown(self):
        x = replace(CLEAR,body=0.,fast=.199)
        self.assertEqual(choose(x),Size(2,False,1.,.75,False))
        self.assertEqual(choose(replace(x,m30=-1)),Size(1,False,1.,.5,False))
        self.assertEqual(choose(replace(CLEAR,m5=0),"R",basis=960.),Size(4,False,.25,.25,False))
        self.assertEqual(choose(replace(CLEAR,m5=0),"R",basis=960.01),Size(4,False,.5,.75,True))
        self.assertEqual(choose(replace(CLEAR,m5=0,ratio=1.7),"R",basis=960.),Size(4,True,.125,.0625,False))

    def test_hard_gross_cap_on_delayed_orders(self):
        for base in BENCH:
            for suffix,lots in (("",.5),("U",.37),("Q",.5),("R",.75)):
                tape = clock((0,3999.8),(151,4000.),(400,4000.6),(401,4001.))
                b = account(base+suffix,replace(CLEAR,m5=0),clock=tape,pre=150,wire=250)
                step(b,signal=plan(3999.8,1))
                p, = b.active
                q, = b.requests
                self.assertEqual((p.lots,p.entry_ms),(lots,400))
                self.assertEqual((p.lots,p.stop,p.target),(q["lots"],q["stop"],q["target"]))
                self.assertLessEqual(p.gross,p.ceiling)
                self.assertEqual(p.decision.restored,suffix=="R")

    def test_count_open_quantity_and_stop_tightening(self):
        class Position:
            lots = .75
        for suffix in ("U","Q","R"):
            b = account("G15D4"+suffix,replace(CLEAR,m5=0))
            self.assertEqual(b.sizing(OPEN,1,4000.,4000.,.2,3997.,1000.,[Position()]),0.)
            bar(b,bid=3999.8,distance=3.)
            p, = b.active
            b.manage(OPEN+60,p.entry+6.,p.entry+6.2)
            self.assertGreater(p.stop,p.original_sl)
            prev = p.stop
            b.manage(OPEN+120,p.entry+5.5,p.entry+5.7)
            self.assertEqual(p.stop,prev)

    def test_vetoes_are_preserved(self):
        for suffix in ("","U","Q","R"):
            for name,x,reason in (("E02",replace(CLEAR,efficiency=.1,turns=12,last_close=4001.),"range_veto"),
                                  ("E03",replace(CLEAR,earlier=.2,fast=-.3),"turn_veto")):
                b = account(name+suffix,x)
                bar(b,bid=3999.8,distance=3.)
                self.assertEqual(b.rejected,{OPEN:reason})
                self.assertFalse(b.active)


if __name__=="__main__":
    unittest.main()
