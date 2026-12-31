"""Symmetry, chronology, controls and submission-time cost guards."""
from dataclasses import replace
from pathlib import Path
import sys
import unittest
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_swingentry import Book,Context,features,gate,unpack,RULES,f
from test_m1_hybrid import SWING
from test_m1_frontier import OPEN,CASES,bar,clock,plan,step

BASE = Context(**vars(SWING),high=102.,low=98.,recent_high=101.,recent_low=99.,
               close=100.,impulse=.5,body=.2,location=.8)
RULE = RULES["W02"]


def spawn(mode="W02",ctx=BASE,**kw):
    meta = {OPEN+60*i:ctx for i in range(5)}
    return Book(mode+"-P35",meta,CASES["U04"],f.pace.S06,set(),set(meta),lambda _:2.,**kw)


class SwingEntryChecks(unittest.TestCase):
    def test_features_ignore_decision_candle(self):
        m = np.zeros(17,dtype=[("time","i8"),("open","f8"),("high","f8"),("low","f8"),("close","f8")])
        m["time"] = 60*np.arange(len(m))
        m["high"] = np.arange(len(m))+1.
        m["low"] = np.arange(len(m))-1.
        m["close"] = np.arange(len(m))
        ctx = features(m,15,SWING)
        self.assertEqual((ctx.high,ctx.low,ctx.recent_high,ctx.recent_low,ctx.impulse),(12.,-1.,15.,11.,3.))
        for k in ("high","low","open","close"):
            m[k][15:] = 999.
        self.assertEqual(ctx,features(m,15,SWING))
        m["high"][14] = m["low"][14] = 14.
        self.assertEqual(features(m,15,SWING).location,.5)

    def test_failed_break_both_sides(self):
        for side,c in [(1,replace(BASE,recent_high=103.,close=102.)),
                       (-1,replace(BASE,recent_low=97.,close=98.))]:
            self.assertEqual(gate(RULE,c,side,.49,4.),"failed_break")
            self.assertIsNone(gate(RULE,replace(c,close=c.close+.1*side),side,.49,4.))
            self.assertIsNone(gate(replace(RULE,omit=1),c,side,.49,4.))

    def test_close_and_reversal(self):
        rule = replace(RULE,mode="close")
        self.assertEqual(gate(rule,BASE,-1,.49,4.),"weak_close")
        self.assertIsNone(gate(rule,replace(BASE,recent_high=103.),-1,.49,4.))
        self.assertIsNone(gate(rule,replace(BASE,location=.3,body=-1),-1,.49,4.))
        self.assertEqual(gate(rule,replace(BASE,location=.69),1,.49,4.),"weak_close")

    def test_room_and_reversal(self):
        rule = replace(RULE,mode="room")
        near = replace(BASE,close=101.2,recent_high=101.4)
        self.assertEqual(gate(rule,near,1,.49,4.),"little_room")
        self.assertIsNone(gate(rule,replace(near,recent_low=97.),1,.49,4.))

    def test_chase_direction_and_cost_threshold(self):
        for s in (1,-1):
            self.assertIsNone(gate(RULE,replace(BASE,impulse=s*2.),s,.48,3.))
            self.assertIsNone(gate(RULE,replace(BASE,impulse=-s*3.),s,.48,3.))
            self.assertEqual(gate(RULE,replace(BASE,impulse=s*2.01),s,.48,3.),"chase")
            self.assertEqual(gate(RULE,BASE,s,.49,3.),"cost_distance")

    def test_no_trailing_and_risk_control(self):
        for side in (-1,1):
            for name in ("W02","H01D2"):
                b = spawn(name)
                bar(b,bid=3999.8,distance=3.2,side=side)
                t, = b.active
                self.assertFalse(b.wants_trail(t.opened))
                self.assertAlmostEqual(t.gross,6.)
                self.assertEqual(t.lots,1.5)
                self.assertLessEqual(t.planned,t.basis*.035)

    def test_quote_preview_has_final_say(self):
        for side in (-1,1):
            tape = clock((0,3999.8),(151,3999.8),(400,3999.8-.5*side))
            b = spawn(clock=tape,pre=150,wire=250)
            step(b,signal=plan(3999.8,side))
            t, = b.active
            self.assertEqual((t.entry_ms,t.lots),(400,1.5))
            self.assertEqual(b.requests[0]["status"],"filled")
            self.assertGreater(.47,.16*abs(b.requests[0]["fill_quote"]-t.stop))
            rejected = spawn(ctx=replace(BASE,impulse=side*3.),clock=tape,pre=150,wire=250)
            step(rejected,signal=plan(3999.8,side))
            self.assertFalse(rejected.active)

    def test_unknown_rules(self):
        for code in ("W13-P35","H01D1-P35","W01D5-P35","W02-P45"):
            with self.assertRaises(ValueError):
                unpack(code)


if __name__=="__main__":
    unittest.main()
