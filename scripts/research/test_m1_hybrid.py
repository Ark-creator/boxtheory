"""Deterministic hybrid entry, timing and selective trailing tests."""
from dataclasses import replace
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))

from m1_hybrid import Book,Context,features,route,unpack,RULES,f,np,prior
from test_m1_frontier import OPEN,CASES,bar,clock,plan,step
from test_m1_ratchet_rules import quote

SWING = Context("range",1.1,"original",2.0,-1,1,1,.05,15)
TREND = replace(SWING,regime="trend",efficiency=.55,turns=6)


def new(code,ctx,**kw):
    meta = {OPEN+60*j:ctx for j in range(12)}
    return Book(code,meta,CASES["U04"],f.pace.S06,set(),set(meta),lambda _:1.0,**kw)


class RoutingChecks(unittest.TestCase):
    def test_causal_features_and_no_future_closes(self):
        arr = np.zeros(35,dtype=[("time","i8"),("close","f8")])
        ctx = prior.Context("neutral",1.,"original",2.,1,1,-1)
        arr["time"] = 60*np.arange(len(arr))
        arr["close"] = 100+np.arange(len(arr))%2
        a = features(arr,31,ctx)
        self.assertEqual((a.efficiency,a.turns),(0.,29))
        arr["close"][31:] = 999
        self.assertEqual(a,features(arr,31,ctx))
        arr["close"][:31] = 100.+np.arange(31)
        self.assertEqual(features(arr,31,ctx).efficiency,1.)
        arr["close"][:31] = 100.
        self.assertEqual(features(arr,31,ctx).turns,0)

    def test_quiet_spike_and_unclear_are_blocked(self):
        h = RULES["H01"]
        self.assertEqual(route(h,SWING,1,1.01),"atr_cost")
        self.assertEqual(route(h,replace(SWING,ratio=2.),1,.5),"condition")
        self.assertEqual(route(h,replace(SWING,turns=9),1,.5),"condition")
        self.assertEqual(route(h,replace(SWING,atr=1.74),1,.5),"condition")
        self.assertEqual(route(h,replace(SWING,atr=1.75,turns=10,efficiency=.25),1,.5),"swing")

    def test_direction_and_confirmation(self):
        h = RULES["H01"]
        self.assertEqual(route(h,replace(TREND,m5=-1),1,.49),"trend")
        self.assertEqual(route(h,replace(TREND,m5=-1,m15=-1),1,.49),"confirmation")
        self.assertEqual(route(h,replace(TREND,efficiency=-.55),-1,.49),"trend")
        self.assertEqual(route(h,replace(TREND,efficiency=-.55,m30=1),-1,.49),"confirmation")
        self.assertEqual(route(h,TREND,-1,.49),"condition")
        self.assertEqual(route(unpack("H01D1-P35")[0],SWING,1,.49),"disabled")
        self.assertEqual(route(unpack("H01D2-P35")[0],TREND,1,.49),"disabled")

    def test_decision_route_is_frozen_and_capped_for_both_sides(self):
        for side in (-1,1):
            for ctx,label in ((SWING,"swing"),(replace(TREND,efficiency=.55*side),"trend")):
                tape = clock((0,3999.8),(151,4000.),(400,4000.6),(401,4001.))
                b = new("H01-P40",ctx,pre=150,wire=250,clock=tape)
                step(b,signal=plan(3999.8,side))
                t, = b.active
                self.assertAlmostEqual(t.gross,6.)
                self.assertEqual((t.lots,t.entry_ms),(1.5,400))
                self.assertEqual(b.routes[OPEN],label)
                self.assertEqual(b.wants_trail(OPEN),label=="trend")

    def test_trailing_is_per_ticket_and_can_be_disabled(self):
        for k,trend,swing in (("H01",True,False),("H02",False,True),
                              ("H01D3",True,True),("H01D4",False,False)):
            for ctx,eligible in ((TREND,trend),(SWING,swing)):
                b = new(k+"-P35",ctx)
                bar(b,bid=3999.8,distance=3.)
                t, = b.active
                self.assertEqual(b.wants_trail(OPEN),eligible)
                b.manage(OPEN+60,t.entry+6.,t.entry+6.2)
                self.assertEqual(t.stop>t.entry,eligible)
                last = t.stop
                b.manage(OPEN+120,t.entry+5.5,t.entry+5.7)
                self.assertEqual(t.stop,last)


if __name__=="__main__":
    unittest.main()
