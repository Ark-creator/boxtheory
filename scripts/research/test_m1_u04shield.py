"""Risk boundaries, symmetry and order timing for the offline G family."""
from dataclasses import replace
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))

from m1_u04shield import RULES,Book,f,gate,weight,unpack
from test_m1_hybrid import SWING
from test_m1_frontier import OPEN,CASES,bar,clock,plan,step

RULE = RULES["G15"]


def account(code="G15",ctx=SWING,**kw):
    meta = {OPEN+60*j:ctx for j in range(15)}
    return Book(code+"-P35",meta,CASES["U04"],f.pace.S06,set(),set(meta),lambda _:2.,**kw)


class EntryAndSizing(unittest.TestCase):
    def test_both_directions(self):
        for side in (-1,1):
            ctx = replace(SWING,m5=side,m15=side,m30=side)
            self.assertIsNone(gate(RULE,ctx,side,.49))
            self.assertEqual(gate(RULE,replace(ctx,m5=0),side,.49),"confirmation")
            self.assertEqual(gate(RULE,replace(ctx,m15=0,m30=0),side,.49),"confirmation")
            other = replace(ctx,m30=-1) if side==1 else replace(ctx,m15=1)
            self.assertIsNone(gate(RULE,other,side,.49))

    def test_reversal_exception(self):
        r = RULES["G21"]
        self.assertIsNone(gate(r,SWING,-1,.49))
        for edit in (dict(efficiency=-.251),dict(turns=9),dict(atr=1.71),dict(m30=0)):
            self.assertEqual(gate(r,replace(SWING,**edit),-1,.49),"confirmation")
        self.assertIsNone(gate(r,replace(SWING,efficiency=.25,turns=10,atr=1.715),-1,.49))

    def test_volatility_boundaries(self):
        self.assertIsNone(gate(RULE,SWING,1,1.))
        self.assertEqual(gate(RULE,SWING,1,1.001),"atr_cost")
        self.assertEqual(gate(RULE,replace(SWING,ratio=2.),1,.49),"condition")

    def test_tier_multipliers(self):
        self.assertEqual(weight(RULE,SWING,1,.49,961,1000),1.)
        self.assertEqual(weight(RULE,SWING,1,.49,960,1000),.5)
        noisy = replace(SWING,atr=1.25,ratio=1.6)
        self.assertEqual(weight(RULE,noisy,1,.49,1000,1000),.5)
        self.assertEqual(weight(RULE,noisy,-1,.49,960,1000),.125)
        self.assertEqual(weight(replace(RULE,omit=2),noisy,-1,.49,960,1000),1.)

    def test_cap_before_delayed_fill(self):
        for side in (-1,1):
            tape = clock((0,3999.8),(151,4000.),(400,4000.6),(401,4001.))
            ctx = replace(SWING,m5=side,m15=side,m30=side)
            for ratio,amount in ((1.5,1.),(1.6,.5)):
                b = account(ctx=replace(ctx,ratio=ratio),clock=tape,pre=150,wire=250)
                step(b,signal=plan(3999.8,side))
                p, = b.active
                self.assertEqual((p.lots,p.entry_ms,p.factor),(amount,400,amount))
                self.assertAlmostEqual(p.gross,p.ceiling)
                self.assertEqual(p.lots,b.requests[0]["lots"])

    def test_held_positions_consume_cap(self):
        b = account()
        class Position:
            lots = 1.
        for side in (1,-1):
            self.assertEqual(b.sizing(OPEN,side,4000.,4000.,.2,4000.-side*4.,1000.,[Position()]),0.)
        self.assertEqual(b.sizing(OPEN,1,4000.,4000.,.2,3996.,0.,[]),0.)

    def test_fixed_and_trailing_variants(self):
        for name,active in (("G15",True),("G13",False),("G15D1",False),("G15D3",False),
                            ("V04",True),("U04",False)):
            b = account(name,replace(SWING,regime="trend"))
            bar(b,bid=3999.8,distance=3.)
            p, = b.active
            b.manage(OPEN+60,p.entry+6.,p.entry+6.2)
            self.assertEqual(p.stop>p.original_sl,active)
            current = p.stop
            b.manage(OPEN+120,p.entry+5.5,p.entry+5.7)
            self.assertAlmostEqual(current,p.stop)

    def test_invalid_parameters(self):
        for code in ("G25-P20","V04D1-P35","G15D5-P40","G15-P45"):
            with self.assertRaises(ValueError):
                unpack(code)


if __name__=="__main__":
    unittest.main()
