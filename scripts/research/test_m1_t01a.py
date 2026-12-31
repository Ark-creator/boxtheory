"""Synthetic checks of T01A tier scaling, order size and daily pause."""
from pathlib import Path
import unittest
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_t01a import Book,CODES,cap,f,unpack
from test_m1_frontier import CASES,OPEN,bar,clock,plan,step
from test_m1_ratchet_rules import quote


def account(code,**opts):
    info = {OPEN+i*60:f.Features("trend",1.,"original",2.,1) for i in range(10)}
    return Book(code,info,CASES["T01"],f.pace.S06,set(),set(info),lambda _:2.,**opts)


class T01ATests(unittest.TestCase):
    def test_cap_allows_existing_lots_and_protects_empty_accounts(self):
        self.assertAlmostEqual(cap(4.,1000.,4000.,1.,2.),.10)
        self.assertEqual(cap(4.,1000.,4000.,1.6,10.),0.)
        self.assertEqual(cap(4.,0.,4000.,0.,100.),0.)

    def test_all_scaled_tiers_before_position_cap(self):
        for code in CODES:
            key,profile = unpack(code)
            self.assertEqual(key,"T01A")
            for losses,factor in ((0,1.),(1,.375),(2,.25)):
                for side in (-1,1):
                    b = account(code)
                    b.streak = losses
                    bar(b,bid=100.,side=side)
                    p, = b.active
                    self.assertAlmostEqual(p.tier,profile.ticket*factor)
                    self.assertAlmostEqual(p.original_tier,p.tier)
                    self.assertLessEqual(p.gross,6.)

    def test_cap_remains_six_times_in_transit(self):
        for code in CODES:
            for side in (-1,1):
                tape = clock((0,3999.8),(151,4000.),(400,4000.6),(401,4001.))
                b = account(code,pre=150,wire=250,clock=tape)
                step(b,signal=plan(3999.8,side))
                p, = b.active
                q, = b.requests
                self.assertEqual((p.lots,q["lots"]),(1.5,1.5))
                self.assertAlmostEqual(p.gross,6.)
                self.assertAlmostEqual(p.original_tier,unpack(code)[1].ticket)
                self.assertLess(p.tier,p.original_tier)
                self.assertEqual(q["arrival_ms"],400)

    def test_pause_at_half_percent_after_close_only(self):
        for code in CODES:
            for net in (4.99,5.,6.):
                b = account(code)
                bar(b,bid=5999.8)
                p, = b.active
                self.assertEqual(p.lots,1.)
                quote(b,p,1,net+b.slip+b.fee)
                self.assertFalse(b.day_pause)
                quote(b,p,60,net+b.slip+b.fee)
                self.assertAlmostEqual(b.balance,1000+net)
                self.assertEqual(b.day_pause,net>=5.)
                b.step(OPEN+86400,100.,100.2,None,100.,low=100.,high=100.)
                self.assertFalse(b.day_pause)


if __name__=="__main__":
    unittest.main()
