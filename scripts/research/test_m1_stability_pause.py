"""Check F1 and F2 pause behavior using synthetic fills on both sides."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_stability_pause import Earlier,EntryBook
from m1_stability import Context,f,DAY
from test_m1_adds_rules import CASES,OPEN
from test_m1_ratchet_rules import quote
from test_m1_stability import entry


def start(cls,n,side):
    b = cls("T01",{OPEN:Context("trend",1.,"original",2.,side,0.,1.)},
            CASES["L21"],f.pace.S06,set(),{OPEN},lambda _:2.,rule="A",test=n)
    entry(b,side=side,bid=5999.8)
    return b,b.active[0]


class Pauses(unittest.TestCase):
    def test_threshold_and_reset(self):
        for side in (1,-1):
            for n in (0,12):
                for cls,limit in ((Earlier,2.5),(EntryBook,5.)):
                    for usd in (limit-.01,limit):
                        with self.subTest(side=side,n=n,cls=cls,usd=usd):
                            b,p = start(cls,n,side)
                            self.assertEqual(p.lots,.50 if n==12 else 1.)
                            delta = usd/p.lots+b.slip+b.fee
                            quote(b,p,1,delta)
                            self.assertFalse(b.day_pause)
                            quote(b,p,60,delta)
                            self.assertAlmostEqual(b.balance,1000+usd)
                            self.assertEqual(b.day_pause,usd>=limit)
                            b.step(OPEN+DAY,100.,100.2,None,100.,low=100.,high=100.)
                            self.assertFalse(b.day_pause)

    def test_earlier_pause_does_not_exit_positions(self):
        for n in (0,12):
            b,p = start(Earlier,n,1)
            quote(b,p,1,7.)
            self.assertFalse(b.day_pause)
            self.assertEqual(len(b.active),1)
            quote(b,p,2,-p.risk)
            self.assertFalse(b.day_pause)
            self.assertLess(b.balance,b.opening)


if __name__=="__main__":
    unittest.main()
