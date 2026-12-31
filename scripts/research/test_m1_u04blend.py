"""Closed-candle routing, controls, adaptive exposure, and delayed quote tests."""
from dataclasses import replace
from pathlib import Path
import sys
import unittest
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_u04blend import RULES,Book,Context,features,f,gate,branch,weight,unpack,trailing
from test_m1_hybrid import SWING
from test_m1_frontier import OPEN,CASES,bar,clock,plan,step

ACTIVE = Context(**vars(SWING),fast=.35,earlier=-.25,last_tr=1.5)
DRIVE = replace(ACTIVE,efficiency=.30,earlier=.25,turns=5)
FLAT = replace(ACTIVE,fast=0,earlier=.2,turns=6)
RULE = RULES["J02"]


def account(code="J02",ctx=ACTIVE,**kw):
    meta = {OPEN+60*j:ctx for j in range(15)}
    return Book(code+"-P35",meta,CASES["U04"],f.pace.S06,set(),set(meta),lambda _:2.,**kw)


class BlendedPolicy(unittest.TestCase):
    def test_ignore_future_price_changes(self):
        m = np.zeros(35,dtype=[("time","i8"),("close","f8"),("high","f8"),("low","f8")])
        m["time"] = np.arange(len(m))*60
        m["close"][:31] = np.r_[100.-np.arange(21),81.+np.arange(10)]
        m["low"] = m["close"]-.5
        m["high"] = m["close"]+.5
        ctx = features(m,31,SWING)
        self.assertEqual((ctx.earlier,ctx.fast,ctx.last_tr),(-1.,1.,1.5))
        for k in ("close","high","low"):
            m[k][31:] = 777.
        self.assertEqual(ctx,features(m,31,SWING))

    def test_priority_and_transition(self):
        for ctx,expected in ((ACTIVE,"swing"),(DRIVE,"drive"),(FLAT,"mixed"),
             (replace(DRIVE,last_tr=4.8),"shock"),(replace(DRIVE,ratio=1.501),"shock")):
            self.assertEqual(branch(RULE,ctx,1,.49),expected)
        self.assertEqual(branch(RULE,replace(ACTIVE,earlier=0.),1,.49),"swing")
        self.assertEqual(branch(RULE,replace(ACTIVE,turns=4),1,.49),"swing")
        self.assertEqual(branch(RULE,replace(ACTIVE,atr=1.2),1,.49),"mixed")

    def test_mirror_swing_and_drive(self):
        down = replace(ACTIVE,fast=-.2,earlier=.2,turns=0,m5=1,m30=1)
        self.assertEqual(branch(RULE,down,-1,.49),"swing")
        self.assertIsNone(gate(RULE,down,-1,.49))
        self.assertEqual(weight(RULE,down,-1,.49,1000,1000),.5)
        self.assertEqual(branch(RULE,replace(down,efficiency=-.15),-1,.49),"drive")

    def test_guards(self):
        self.assertEqual(gate(RULE,replace(ACTIVE,ratio=2),1,.49),"condition")
        self.assertEqual(gate(RULE,replace(ACTIVE,atr=.97),1,.49),"atr_cost")
        self.assertEqual(gate(RULE,replace(DRIVE,m5=-1,last_tr=5.),1,.49),"confirmation")
        self.assertEqual(gate(RULE,FLAT,-1,.49),"confirmation")
        self.assertIsNone(gate(replace(RULE,mixed=1),FLAT,-1,.49))
        self.assertIsNone(gate(RULE,replace(DRIVE,m5=-1,m15=-1),1,.49))
        self.assertEqual(gate(replace(RULE,votes=1),replace(DRIVE,m5=-1,m15=-1),1,.49),"confirmation")

    def test_stacked_reductions(self):
        weak = replace(ACTIVE,m5=0,atr=1.3)
        self.assertEqual(weight(RULE,weak,1,.49,960,1000),.125)
        self.assertEqual(weight(RULE,weak,1,.49,961,1000),.25)
        self.assertEqual(weight(RULE,replace(weak,last_tr=5.,m5=1),1,.49,960,1000),.25)

    def test_decision_is_frozen_on_delayed_quotes(self):
        for ctx,label,trail in ((ACTIVE,"swing",True),(DRIVE,"drive",False)):
            tape = clock((0,3999.8),(151,4000.),(400,4000.6),(401,4001.))
            b = account(ctx=ctx,clock=tape,pre=150,wire=250)
            step(b,signal=plan(3999.8,1))
            p, = b.active
            self.assertEqual((p.lots,p.entry_ms),(1.,400))
            self.assertEqual((b.routes[OPEN],b.wants_trail(OPEN)),(label,trail))
            self.assertAlmostEqual(p.gross,4.)
            self.assertEqual(p.lots,b.requests[0]["lots"])
            self.assertEqual(p.stop,b.requests[0]["stop"])

    def test_stop_switches(self):
        for name,ctx,allowed in (("J02",ACTIVE,True),("J02",DRIVE,False),
                ("J02D1",ACTIVE,False),("J02D2",ACTIVE,False),("J02D3",DRIVE,True),
                ("U04",ACTIVE,False),("G15",ACTIVE,True),("G15D4",ACTIVE,True),
                ("J18",ACTIVE,True),("J18",DRIVE,False),("J18",FLAT,True)):
            b = account(name,ctx)
            bar(b,bid=3999.8,distance=3.)
            p, = b.active
            b.manage(OPEN+60,p.entry+6.,p.entry+6.2)
            self.assertEqual(p.stop>p.original_sl,allowed)
            previous = p.stop
            b.manage(OPEN+120,p.entry+5.5,p.entry+5.7)
            self.assertEqual(previous,p.stop)
        self.assertEqual(branch(unpack("J02D4-P35")[0],ACTIVE,1,.49),"mixed")

    def test_cap_includes_open_lots(self):
        class Position:
            lots = 1.
        b = account()
        self.assertEqual(b.sizing(OPEN,1,4000.,4000.,.2,3997.,1000.,[Position()]),0.)
        self.assertEqual(b.sizing(OPEN,1,4000.,4000.,.2,3997.,0.,[]),0.)

    def test_invalid_rules(self):
        for code in ("J17-P20","J18-P40","V04-P35","J02D5-P40","J02-P45"):
            with self.assertRaises(ValueError):
                unpack(code)

    def test_followup_does_not_change_frozen_grid(self):
        self.assertNotIn("J17",RULES)
        r = unpack("J17-P35")[0]
        self.assertIsNone(gate(r,replace(ACTIVE,ratio=2.5,atr=.6),-1,.49))
        self.assertEqual(weight(r,FLAT,-1,.49,1000,1000),.75)
        self.assertEqual(weight(r,replace(ACTIVE,m5=0),1,.49,1000,1000),.5)
        self.assertEqual(weight(r,replace(ACTIVE,m5=0),1,.49,960,1000),.25)
        self.assertEqual(weight(r,DRIVE,1,.49,970,1000),1.)

    def test_followup_selective_stops(self):
        r = unpack("J17-P35")[0]
        for label in ("drive","mixed","swing","shock"):
            self.assertEqual(trailing(r,label),label in ("swing","shock"))
        b = account("J17",replace(FLAT,m5=0))
        bar(b,bid=3999.8,distance=3.)
        t, = b.active
        self.assertAlmostEqual(t.gross,3.)
        self.assertFalse(b.wants_trail(t.opened))

    def test_exit_only_preserves_capped_sizing(self):
        self.assertNotIn("J18",RULES)
        r = unpack("J18-P35")[0]
        for ctx in (FLAT,ACTIVE,DRIVE,replace(FLAT,ratio=2.5,atr=.5)):
            self.assertIsNone(gate(r,ctx,-1,.49))
            self.assertEqual(weight(r,ctx,-1,.49,920,1000),1.)
            a,b = (account(code,ctx)for code in ("J12D1","J18"))
            for book in (a,b):
                bar(book,bid=3999.8,distance=3.)
            self.assertEqual(a.skips,b.skips)
            if ctx.atr==.5:
                self.assertEqual((len(a.active),len(b.active),b.skips["distance"]),(0,0,1))
                continue
            x,y = a.active[0],b.active[0]
            self.assertEqual((x.lots,x.stop,x.target),(y.lots,y.stop,y.target))


if __name__=="__main__":
    unittest.main()
