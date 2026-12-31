"""Closed-bar inputs, mirrored signals, exposure priority and timing controls."""
from dataclasses import replace
from pathlib import Path
import sys
import unittest
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_j18turn import RULES,Book,Context,features,setting,panel,j
from m1_j18turn_components import SplitBook
from m1_j18turn_gradual import reduce_cap,Gradual
from m1_j18turn_timing import RandomBook,schedule
from test_m1_u04blend import ACTIVE
from test_m1_frontier import OPEN,CASES,bar,clock,plan,step

BUY = Context(**vars(replace(ACTIVE,m5=1,atr=2.,ratio=1.)),minute=OPEN,body=.4,location=.6,
              turn_up=False,turn_down=False,breach=1,through=1,spike_tr=3.)
SELL = replace(BUY,m5=-1,body=-.4,location=.4,breach=-1,through=-1)


def decision(x=BUY,s=1,r="W07",basis=1000.,cost=.49):
    return setting(RULES[r],12.,x,s,cost,basis,1000.)


def make(name,ctx=BUY,cls=Book,**opts):
    meta = {OPEN+60*k:replace(ctx,minute=OPEN+60*k)for k in range(15)}
    trial = "W07" if name[0] in "TC" else None
    return cls(name+"-P35",meta,CASES["U04"],j.f.pace.S06,set(),set(meta),lambda _:2.,trial=trial,**opts)


def sample():
    m = np.zeros(17,dtype=[("time","i8")]+[(k,"f8") for k in ("open","high","low","close")])
    m["time"] = OPEN+np.arange(len(m))*60
    m["open"],m["close"],m["low"],m["high"] = 99.,100.,98.,101.
    m["close"][14],m["high"][14] = 102.,103.
    return m


class TestTurn(unittest.TestCase):
    def test_strictly_closed(self):
        m = sample()
        x = features(m,15,ACTIVE)
        self.assertEqual((x.through,x.breach,x.location,x.body,x.spike_tr),(1,1,.8,3.,3.))
        for k in ("open","high","low","close"):
            m[k][15:]=99_999.
        self.assertEqual(x,features(m,15,ACTIVE))
        m["time"][15]+=60
        with self.assertRaises(ValueError):
            features(m,15,ACTIVE)

    def test_boundaries(self):
        m = sample()
        m["close"][14]=101.
        x = features(m,15,ACTIVE)
        self.assertEqual((x.breach,x.through,x.turn_up,x.turn_down),(0,0,True,False))
        m["low"][9]=94.
        self.assertEqual(features(m,15,ACTIVE).spike_tr,7.)
        m["low"][8]=75.
        self.assertEqual(features(m,15,ACTIVE).spike_tr,7.)

    def test_mirrored(self):
        for s,x in [(1,BUY),(-1,SELL)]:
            self.assertEqual(decision(x,s),(12.,"break"))
            self.assertEqual(decision(x,-s),(4.,"normal"))
            self.assertEqual(decision(x,s,"W08"),(4.,"normal"))
            for flat in (replace(x,m5=0),replace(x,body=0.),replace(x,breach=0)):
                self.assertEqual(decision(flat,s),(4.,"normal"))

    def test_different_triggers(self):
        for s,x in [(1,BUY),(-1,SELL)]:
            turn = replace(x,breach=0,m5=0,turn_up=s>0,turn_down=s<0)
            spike = replace(turn,spike_tr=4.8)
            self.assertEqual(decision(turn,s),(4.,"normal"))
            self.assertEqual(decision(turn,s,"W03"),(12.,"turn"))
            self.assertEqual(decision(turn,s,"W11"),(12.,"turn"))
            self.assertEqual(decision(spike,s,"W11"),(12.,"spike"))
            self.assertEqual(decision(replace(spike,through=0),s),(4.,"normal"))

    def test_protection_first(self):
        for x in (replace(BUY,ratio=1.501),replace(BUY,last_tr=4.8),replace(BUY,atr=.7,last_tr=.1)):
            self.assertEqual(decision(replace(x,spike_tr=6.)),(2.,"protect"))
        self.assertEqual(decision(basis=960.),(2.,"protect"))
        self.assertEqual(decision(basis=960.01),(12.,"break"))
        self.assertEqual(decision(replace(BUY,ratio=1.5)),(12.,"break"))
        self.assertEqual(decision(cost=2/3),(12.,"break"))
        self.assertEqual(decision(cost=.67),(4.,"normal"))

    def test_capacity(self):
        for name,size in (("C04",1.),("T48",1.2),("T120",3.)):
            b = make(name)
            bar(b,bid=3999.8,distance=3.)
            p, = b.active
            self.assertEqual(p.lots,size)
            self.assertLessEqual(p.gross,p.ceiling+1e-8)
            self.assertEqual(b.sizing(OPEN,1,4000.,4000.,.2,3997.,1000.,[p]),0.)

    def test_delayed(self):
        b = make("T48",clock=clock((0,3999.8),(151,4000.),(400,4000.6),(401,4001.)),
                 pre=150,wire=250)
        step(b,signal=plan(3999.8,1))
        p, = b.active
        self.assertEqual((p.lots,p.stop,p.entry_ms),(b.requests[0]["lots"],b.requests[0]["stop"],400))
        self.assertEqual((p.lots,p.pattern),(1.2,"break"))

    def test_schedules(self):
        m = sample()
        def make_plan(keys):
            return m,{"U04":(None,keys,None)}
        x = schedule(make_plan([4,8,12]),331005)
        y = schedule(make_plan([2,4,12]),331005)
        self.assertEqual(x[OPEN+12*60],y[OPEN+12*60])
        b = make("T120",replace(BUY,m5=0),cls=RandomBook,lottery={OPEN:.25},rate=.3)
        self.assertEqual(b.decision(OPEN,1,.49,1000.,1000.),(12.,"random"))
        self.assertEqual(b.decision(OPEN,1,.49,960.,1000.),(2.,"protect"))
        self.assertEqual(b.decision(OPEN,1,.8,1000.,1000.),(4.,"normal"))

    def test_diagnostics(self):
        for guard,expected in (("market",4.),("none",4.),("drawdown",2.),("both",2.)):
            b = make("T120",cls=SplitBook,signals="break+spike",guards=guard)
            self.assertEqual(b.decision(OPEN,1,.49,960.,1000.)[0],expected)
        b = make("T120",replace(BUY,spike_tr=5.),cls=SplitBook,signals="break",guards="both")
        self.assertEqual(b.decision(OPEN,1,.49,1000.,1000.),(4.,"normal"))

    def test_gradual(self):
        b = make("T48",cls=Gradual)
        for value,cap in [(940.,2.),(960.,2.),(970.,3.4),(980.,4.8),(1020.,4.8)]:
            self.assertAlmostEqual(b.decision(OPEN,1,.49,value,1000.)[0],cap)
        for cap in (2.,4.,4.8):
            sequence = [reduce_cap(cap,v,1000.)for v in range(800,1100)]
            self.assertEqual(sequence,sorted(sequence))
            self.assertEqual((min(sequence),max(sequence)),(2.,cap))
        self.assertEqual(b.decision(OPEN,1,2.,970.,1000.),(2.,"protect"))

    def test_limits(self):
        self.assertEqual(len(panel()),7)
        self.assertEqual(len(RULES),12)
        with self.assertRaises(ValueError):
            Book.parse("T120-P40")
        with self.assertRaises(ValueError):
            Book.parse("T400-P35")


if __name__=="__main__":
    unittest.main()
