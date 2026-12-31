"""Mirrored entry decisions, historical context boundaries and frozen dispatch."""
from dataclasses import replace
from pathlib import Path
import sys
import unittest
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_entryguard import Book,Context,REASONS,features,panel,tags,veto,j
from test_m1_frontier import CASES,OPEN,bar,step,plan,clock
from test_m1_g15exit import D

CLEAR = Context(**vars(D),hour=.3,floor30=3990.,roof30=4010.,last_close=4000.,
                body=1.,prior_high=3999.,prior_low=3997.)


def account(model,ctx=CLEAR,**opts):
    info = {OPEN+k*60:ctx for k in range(20)}
    return Book(model+"-P35",info,CASES["U04"],j.f.pace.S06,set(),set(info),lambda _:2.,**opts)


class Entries(unittest.TestCase):
    def test_only_completed_prices(self):
        m = np.zeros(75,dtype=[("time","i8")]+[(k,"f8")for k in ("open","high","low","close")])
        m["time"] = np.arange(75)*60
        m["close"] = np.arange(75)
        m["open"] = m["close"]-.7
        m["low"] = m["close"]-1
        m["high"] = m["close"]+2
        m["high"][60] = 900.
        x = features(m,61,D)
        self.assertEqual((x.hour,x.floor30,x.roof30,x.last_close,x.prior_high,x.prior_low),(1.,29.,61.,60.,61.,58.))
        for k in ("open","close","low","high"):
            m[k][61:] = 0.
        self.assertEqual(features(m,61,D),x)
        m["time"][61] += 60
        with self.assertRaises(ValueError):
            features(m,61,D)

    def test_opposed_direction_needs_both_candles(self):
        for side in (-1,1):
            x = replace(CLEAR,hour=-side*.2,m30=-side,m15=-side)
            self.assertEqual(veto("E01",x,side),"trend_veto")
            for ctx in (replace(x,m15=0),replace(x,m30=0),replace(x,hour=-side*.19)):
                self.assertIsNone(veto("E01",ctx,side))
            self.assertIsNone(veto("E01",x,-side))

    def test_range_midpoint_breakout_and_boundary(self):
        for s in (1,-1):
            x = replace(CLEAR,efficiency=.2*s,turns=10,last_close=4000+s*10)
            self.assertEqual(veto("E02",x,s),"range_veto")
            for ctx in (replace(x,turns=9),replace(x,efficiency=.201*s),
                        replace(x,last_close=4000.),replace(x,last_close=4000+s*10.01)):
                self.assertIsNone(veto("E02",ctx,s))
            self.assertIsNone(veto("E02",x,-s))

    def test_mirror_reversal_and_body_filter(self):
        for side in (1,-1):
            x = replace(CLEAR,fast=.2*side,earlier=-.2*side,body=side,
                        prior_high=4001.,prior_low=3999.,last_close=4000+2*side)
            self.assertIsNone(veto("E03",x,side))
            self.assertEqual(veto("E03",x,-side),"turn_veto")
            for ctx in (replace(x,body=0),replace(x,last_close=4000+side)):
                self.assertEqual(veto("E03",ctx,side),"turn_veto")
            self.assertIsNone(veto("E03",replace(x,earlier=-.19*side),-side))

    def test_overlapping_filters_and_order(self):
        x = replace(CLEAR,hour=-.3,m30=-1,m15=-1,fast=-.3,earlier=.2,
                    efficiency=.1,turns=13,last_close=4005.)
        self.assertEqual(tags(x,1),REASONS)
        for model,reason in zip(("E01","E02","E03","E04","E05"),(*REASONS,"trend_veto","trend_veto")):
            b = account(model,x)
            bar(b,bid=3999.8,distance=3.)
            self.assertFalse(b.active)
            self.assertEqual(b.rejected,{OPEN:reason})
            c = account(model,replace(x,ratio=2.))
            bar(c,bid=3999.8,distance=3.)
            self.assertFalse(c.rejected)
            self.assertEqual(c.skips["condition"],1)
        for name in ("G15D4","GJ4"):
            self.assertIsNone(veto(name,x,1))

    def test_brackets_and_exposure_are_frozen(self):
        fills = set()
        for code in panel():
            model = code.split("-")[0]
            tape = clock((0,3999.8),(151,4000.),(400,4000.6),(401,4001.))
            b = account(model,clock=tape,pre=150,wire=250)
            step(b,signal=plan(3999.8,1))
            p, = b.active
            q, = b.requests
            self.assertEqual((p.lots,p.stop,p.target),(q["lots"],q["stop"],q["target"]))
            self.assertEqual((p.lots,p.entry_ms,p.ceiling),(1.,400,4.))
            self.assertEqual(b.wants_trail(OPEN),model not in ("GJ4","E05"))
            fills.add((p.lots,p.entry,p.stop,p.target))
        self.assertEqual(len(fills),1)

    def test_invalid_names(self):
        for name in ("E06","U04","E0"):
            with self.assertRaises(ValueError):
                account(name)
        with self.assertRaises(ValueError):
            Book.parse("E02-P40")


if __name__=="__main__":
    unittest.main()
