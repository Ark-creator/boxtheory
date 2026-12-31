"""Focused tests of the J18 guards and unchanged controls."""
from dataclasses import replace
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_j18guard import Book,RULES,gate,opposition,weight,resolve
from test_m1_u04blend import ACTIVE,DRIVE,FLAT,account
from test_m1_frontier import OPEN,CASES,bar,clock,plan,step
from m1_u04blend import f


def guarded(name,ctx,**opts):
    meta = {OPEN+60*i:ctx for i in range(15)}
    return Book(name+"-P35",meta,CASES["U04"],f.pace.S06,set(),set(meta),lambda _:2.,**opts)


class EntryControl(unittest.TestCase):
    def test_symmetric_opposition(self):
        for side in (-1,1):
            for i in range(8):
                ctx = replace(ACTIVE,fast=side*(-.2 if i&1 else -.19),
                              earlier=side*(-.2 if i&2 else .20),m5=-side if i&4 else 0)
                self.assertEqual(opposition(ctx,side),i.bit_count())
                self.assertEqual(gate(RULES["K03"],ctx,side,.49),
                                 "confirmation" if i.bit_count()>=2 else None)
                self.assertIsNone(gate(RULES["K01"],ctx,side,.49))

    def test_cost_boundaries(self):
        rule = RULES["K03"]
        ctx = replace(DRIVE,atr=1.5,m5=1)
        self.assertIsNone(gate(rule,ctx,1,1))
        self.assertEqual(gate(rule,ctx,1,1.0001),"atr_cost")
        self.assertEqual(weight(rule,ctx,1,1,800,1000),.5)
        self.assertEqual(weight(rule,ctx,1,.75,800,1000),1.)

    def test_stacked_reductions(self):
        ctx = replace(FLAT,atr=1.6,m5=-1,fast=-.3)
        self.assertEqual(weight(RULES["K02"],ctx,1,1.,960,1000),.125)
        self.assertEqual(weight(RULES["K02"],ctx,1,1.,961,1000),.25)

    def test_original_books(self):
        for name in ("J18","J12D1","G15D4"):
            a,b = guarded(name,DRIVE),account(name,DRIVE)
            for book in (a,b):
                bar(book,bid=3999.8,distance=3.)
            self.assertEqual(a.active,b.active)
            self.assertEqual(a.skips,b.skips)

    def test_rejected_order(self):
        ctx = replace(FLAT,m5=-1,fast=-.3)
        b = guarded("K03",ctx)
        bar(b,bid=3999.8,distance=3.)
        self.assertFalse(b.active)
        self.assertEqual(b.skips["confirmation"],1)

    def test_reduced_order_and_occupied_capacity(self):
        ctx = replace(DRIVE,atr=.91,m5=1)
        b = guarded("K03",ctx)
        bar(b,bid=3999.8,distance=2.)
        p, = b.active
        self.assertEqual((p.lots,p.factor,p.ceiling),(.5,.5,2.))
        self.assertEqual(b.sizing(OPEN,1,4000,4000,.20,3998,1000,b.active),0.)

    def test_delayed_submission(self):
        ctx = replace(DRIVE,earlier=.4,m5=1)
        b = guarded("K03",ctx,clock=clock((0,3999.8),(151,4000.),(400,4000.6),(401,4001.)),
                    pre=150,wire=250)
        step(b,signal=plan(3999.8,1))
        p, = b.active
        self.assertEqual((p.lots,p.entry_ms,p.stop),(b.requests[0]["lots"],400,b.requests[0]["stop"]))
        self.assertFalse(b.wants_trail(OPEN))

    def test_codes(self):
        self.assertEqual(len(RULES),12)
        for code in ("K03-P40","K01-P20","K13-P35","U04-P35"):
            with self.assertRaises(ValueError):
                resolve(code)


if __name__=="__main__":
    unittest.main()
