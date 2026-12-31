"""Synthetic order and volume tests for the volatility and exit changes."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_climate import ClimateBook,fraction,screen,pace
from m1_climate_signals import Context
from test_m1_adds_rules import plan,clock,step,CASES,OPEN
from test_m1_ratchet_rules import quote


def account(code,ratio=1.,regime="trend",**opts):
    return ClimateBook(code,{OPEN:Context(regime,ratio,"original",2.)},
                       CASES["L21"],pace.S06,set(),{OPEN},lambda _:2.,**opts)


def candle(code,side=1,cost=1,**opts):
    b = account(code,cost=cost,**opts)
    b.step(OPEN,100.,100.20,plan(side=side),100.,low=100.,high=100.)
    return b,b.active[0]


class Rules(unittest.TestCase):
    def test_tiers(self):
        for shift,ratio in ((1.,1.),(.75,1.25),(.50,1.5)):
            b,p = candle("V3",ratio=ratio)
            self.assertEqual(p.tier,2.*shift)
            for losses,normal in ((0,2.),(1,.75),(2,.5)):
                b.streak = losses
                self.assertEqual(b.budget(OPEN),normal*shift)
        self.assertEqual(fraction(Context("extreme",1.,"original",2.)),.5)
        self.assertEqual(candle("S06",ratio=2.)[1].tier,2.)

    def test_screen(self):
        self.assertIsNone(screen(2.,100.,100.30,100.66))
        self.assertEqual(screen(2.,100.,100.31,100.47),"unstable")
        self.assertEqual(screen(2.,100.,100.,100.37),"expensive")
        self.assertEqual(screen(4.,100.,100.,100.41),"expensive")

    def test_tight_refresh(self):
        for code in ("S06","V5","V6","P12E3","V7"):
            b = account(code,pre=150,wire=250,clock=clock((0,100.),(100,100.07),(500,100.08)))
            step(b,signal=plan())
            self.assertEqual(len(b.active),int(code=="S06"))
            self.assertEqual(b.trace[0]["gate"],"frozen" if code=="S06" else "outside_tolerance")

    def test_partial_both_sides(self):
        for side in (1,-1):
            for cost in (1,2):
                b,p = candle("V4",side,cost)
                quote(b,p,1,1.5*p.risk-.02)
                self.assertEqual(b.partials,0)
                quote(b,p,2,1.5*p.risk+.01)
                self.assertAlmostEqual(p.partial_lots,round(100*p.original_lots)//2/100)
                self.assertAlmostEqual(b.balance,1000+p.partial_usd)
                self.assertGreaterEqual(b.reserve([p]),p.planned)
                quote(b,p,3,2*p.risk)
                self.assertEqual(b.partials,1)
                quote(b,p,4,-p.risk)
                t = b.ledger[-1]
                self.assertEqual(t["reason"],"stop")
                net = (side*(t["exit"]-p.entry)-b.fee)*p.lots+p.partial_usd
                self.assertAlmostEqual(b.balance,1000+net)
                self.assertAlmostEqual(net,t["usd"])
                self.assertEqual(t["cut_at"],OPEN+120)

    def test_protective_exit_precedes_partial(self):
        for side in (1,-1):
            b,p = candle("V7",side)
            quote(b,p,1,side*(p.target-p.entry)+.50)
            self.assertEqual(b.partials,0)
            self.assertEqual(b.ledger[0]["reason"],"target")

    def test_minimum_and_same_minute(self):
        b,p = candle("V4")
        b.manage(OPEN,108.,108.2)
        self.assertEqual(b.partials,0)
        p.lots = p.original_lots = .01
        quote(b,p,1,1.6*p.risk)
        self.assertEqual(b.partials,0)

    def test_price_revisit_does_not_repeat_cut(self):
        b = account("V4",clock=clock((0,100.),(60000,106.),(60001,106.02),(120000,96.)))
        step(b,signal=plan())
        step(b,1,signal=plan(106.))
        self.assertEqual(b.partials,1)
        step(b,2)
        self.assertEqual(len(b.ledger),1)
        self.assertAlmostEqual(b.balance-1000,b.ledger[0]["usd"])


if __name__=="__main__":
    unittest.main()
