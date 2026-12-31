"""Offline unit checks for U04 adaptive protections."""
from pathlib import Path
import sys
import unittest
from types import SimpleNamespace
from dataclasses import replace
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_u04adaptive import Book,Context,gate,factor,unpack,RULES,f,TIERS
from test_m1_frontier import OPEN,CASES,bar,clock,plan,step

CTX = Context("trend",1.,"original",2.,-1,1,1)


def account(code,side=1,**opts):
    ctx = replace(CTX,m5=side,m15=side,m30=side)
    meta = {OPEN+i*60:ctx for i in range(12)}
    return Book(code,meta,CASES["U04"],f.pace.S06,set(),set(meta),lambda _:2.,**opts)


class AdaptiveTests(unittest.TestCase):
    def test_side_confirmation_separates_m15_and_m30(self):
        rule = RULES["V04"]
        self.assertIsNone(gate(rule,CTX,1,.49))
        self.assertEqual(gate(rule,CTX,-1,.49),"confirmation")
        other = replace(CTX,m5=-1)
        self.assertIsNone(gate(rule,other,-1,.49))
        self.assertEqual(gate(rule,other,1,.49),"confirmation")
        self.assertIsNone(gate(RULES["V02"],other,1,.49))

    def test_thresholds_and_removals(self):
        rule = RULES["V04"]
        self.assertIsNone(gate(rule,replace(CTX,atr=.98),1,.49))
        self.assertEqual(gate(rule,replace(CTX,atr=.97),1,.49),"atr_cost")
        self.assertEqual(gate(rule,replace(CTX,regime="range"),1,.49),"condition")
        self.assertEqual(gate(rule,replace(CTX,ratio=2.),1,.49),"condition")
        self.assertEqual(factor(rule,replace(CTX,ratio=1.51),.49),.5)
        self.assertEqual(factor(rule,replace(CTX,atr=1.46),.49),.5)
        self.assertEqual(factor(rule,replace(CTX,atr=1.47),.49),1.)
        for k in range(1,7):
            r,p = unpack(f"V04D{k}-P35")
            self.assertEqual(r,replace(rule,omit=k))
            self.assertEqual(p.ticket,3.5)

    def test_frozen_lots_and_entry_stop(self):
        for side in (-1,1):
            for p in TIERS:
                tape = clock((0,3999.8),(151,4000.),(400,4000.6),(401,4001.))
                b = account("V04-"+p,side,pre=150,wire=250,clock=tape)
                step(b,signal=plan(3999.8,side))
                t, = b.active
                q, = b.requests
                self.assertEqual((t.lots,q["lots"]),(1.5,1.5))
                self.assertAlmostEqual(t.gross,6.)
                self.assertEqual(t.original_sl,t.stop)
                self.assertEqual(t.entry_ms,400)

    def test_stop_moves_only_when_eligible_and_never_reverses(self):
        for side in (-1,1):
            b = account("V04-P35",side)
            p = SimpleNamespace(opened=OPEN,entry=100.,side=side,risk=3.,
                                target=100.+side*20.,stop=100.-side*3.)
            b.active = [p]
            def update(i,delta):
                mark = 100.+side*delta
                b.manage(OPEN+i*60,mark if side>0 else mark-.2,mark if side<0 else mark+.2)
            update(0,10)
            update(1,5.24)
            self.assertFalse(b.moves)
            update(2,5.25)
            self.assertAlmostEqual(p.stop,100.+side*1.25)
            update(2,7)
            update(3,5.)
            self.assertEqual(b.trail_updates,1)
            update(4,9)
            self.assertAlmostEqual(p.stop,100.+side*5.)
            update(5,19.9)
            self.assertEqual(len(b.moves),2)

    def test_control_and_ablation_settings(self):
        for p in TIERS:
            b = account("U04-"+p)
            self.assertIsNone(b.limit)
            self.assertFalse(b.trail)
            for label,limited,trail in (("V04",6,True),("V04D5",None,True),("V04D6",6,False)):
                b = account(label+"-"+p)
                self.assertEqual((b.limit,b.trail),(limited,trail))
                bar(b,bid=3999.8)
                self.assertEqual(len(b.active),1)
                self.assertEqual(b.active[0].lots<=1.5,bool(limited))


if __name__=="__main__":
    unittest.main()
