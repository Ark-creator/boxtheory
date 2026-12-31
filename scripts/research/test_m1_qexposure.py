"""Exposure is distinct from stop risk. Test gross, adaptive and account limits."""
from dataclasses import replace
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_m1_entryguard import CLEAR
from test_m1_frontier import CASES,OPEN,bar,step,clock,plan
from m1_qexposure import Book,BENCH,size,j,parent,mode,ceiling,panel,control


def account(model,ctx=CLEAR,**opts):
    info = {OPEN+k*60:ctx for k in range(20)}
    return Book(model+"-P35",info,CASES["U04"],j.f.pace.S06,set(),set(info),lambda _:2.,**opts)


class ExposureChecks(unittest.TestCase):
    def test_control_mapping(self):
        self.assertEqual(len(set(panel())),15)
        for model in BENCH:
            self.assertEqual(mode(model),"original")
            for suffix in ("","X48","X60","X80","C48"):
                self.assertEqual(parent(model+suffix),model)
        for key in ("E03","G15D4","E03QX40","E02R","E02QX80"):
            with self.assertRaises(ValueError):
                account(key)
        with self.assertRaises(ValueError):
            Book.parse("E03Q-P40")

    def test_clipped_policy(self):
        for name in BENCH:
            for weight,cap in ((1.,4.8),(.75,4.8),(.5,4.),(.25,2.),(.0625,.5)):
                self.assertEqual(ceiling(name+"C48",weight),cap)
                self.assertEqual(ceiling(name+"X80",weight),8*weight)
                self.assertLessEqual(ceiling(name+"X48",weight),cap)
            for invalid in (0,1.001,-1):
                with self.assertRaises(ValueError):
                    ceiling(name,invalid)

    def test_sizes_and_brackets_on_both_sides(self):
        for name in BENCH:
            for side in (1,-1):
                ctx = replace(CLEAR,m5=side,m15=side,m30=side,body=side,fast=side*.3,
                              earlier=side*.25,efficiency=side*.3,hour=side*.3)
                entries = set()
                for suffix,lots in (("",1.),("X48",1.2),("X60",1.5),("X80",2.),("C48",1.2)):
                    b = account(name+suffix,ctx)
                    bar(b,bid=3999.8,side=side,distance=3.)
                    p, = b.active
                    self.assertEqual((p.lots,p.ceiling,p.factor),(lots,4*lots,1.))
                    self.assertLessEqual(p.tier,3.5)
                    entries.add((p.entry,p.original_sl,p.target))
                self.assertEqual(len(entries),1)

    def test_no_change_to_quality_or_drawdown_reductions(self):
        for name in BENCH:
            for ctx in (CLEAR,replace(CLEAR,m5=0),replace(CLEAR,hour=-.25,ratio=1.6)):
                for basis in (960.,1000.):
                    expected = control.size(name,ctx,1,.49,basis,1000.)
                    for suffix in ("","X48","X60","X80","C48"):
                        self.assertEqual(size(name+suffix,ctx,1,.49,basis,1000.),expected)

    def test_reserve_open_positions_and_unchanged_ticket_budget(self):
        class Position:
            lots = 1.2
        for name in BENCH:
            b = account(name+"C48")
            self.assertEqual(b.sizing(OPEN,1,4000.,4000.,.2,3997.,1000.,[Position()]),0.)
            for suffix in ("","X48","X60","X80","C48"):
                b = account(name+suffix)
                self.assertEqual(b.sizing(OPEN,1,4000.,4000.,.2,3900.,1000.,[]),3.5)
                self.assertEqual(b.sizing(OPEN,1,4000.,4000.,.2,3900.,0.,[]),0.)

    def test_delay_freezes_order_size_and_stops_tighten_only(self):
        for name in BENCH:
            for suffix,lots in (("X80",2.),("C48",1.2)):
                tape = clock((0,3999.8),(151,4000.),(400,4000.6),(401,4001.))
                b = account(name+suffix,clock=tape,pre=150,wire=250)
                step(b,signal=plan(3999.8,1))
                p, = b.active
                q, = b.requests
                self.assertEqual((p.entry_ms,p.lots),(400,lots))
                self.assertEqual((p.lots,p.stop,p.target),(q["lots"],q["stop"],q["target"]))
                self.assertLessEqual(p.gross,p.ceiling)
                b.manage(OPEN+60,p.entry+6.,p.entry+6.2)
                self.assertEqual(p.stop,p.original_sl)
                mark = p.entry+1.8*p.risk
                b.manage(OPEN+120,mark,mark+.2)
                self.assertGreater(p.stop,p.original_sl)
                stop = p.stop
                b.manage(OPEN+180,mark-.5,mark-.3)
                self.assertEqual(stop,p.stop)

    def test_entry_vetoes(self):
        for suffix in ("","X48","X60","X80","C48"):
            for name,x,reason in (("E02",replace(CLEAR,efficiency=.1,turns=12,last_close=4001.),"range_veto"),
                                  ("E03Q",replace(CLEAR,earlier=.2,fast=-.3),"turn_veto")):
                b = account(name+suffix,x)
                bar(b,bid=3999.8,distance=3.)
                self.assertEqual(b.rejected,{OPEN:reason})
                self.assertFalse(b.active)


if __name__=="__main__":
    unittest.main()
