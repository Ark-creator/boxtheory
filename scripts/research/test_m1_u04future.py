"""Deterministic checks of paired U04 price transforms on a toy tape."""
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase,main
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))

from m1_u04future import FIRST,DAY,DAYS,market,PRICES,np,REGIMES
from m1_u04future_follow import generate
from m1_u04future_results import both


class ScenarioTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SimpleNamespace(last=4000.)
        size = np.full(42,600)
        start = size.cumsum()-size
        group = np.repeat(np.arange(42),size)
        m = np.zeros(len(group),dtype=[("time","i8")]+[(k,"f8") for k in PRICES])
        m["time"] = DAYS[group]*DAY+np.tile(np.arange(540,1140)*60,42)
        for k in PRICES:
            m[k] = 4000.
        cls.draw = m,np.zeros((4,len(group))),group,size,start,np.arange(42)

    def test_flat_drift_reversals_and_input_unchanged(self):
        for k in (1,2,3,4):
            m,_ = market(self.source,self.draw,FIRST,k)
            mid = m["close"][21*600-1]
            self.assertEqual(mid>4000,k in (1,3))
            if k>=3:
                self.assertEqual(m["close"][-1],4000.)
        self.assertTrue(np.all(self.draw[1]==0))

    def test_jumps_change_open_and_share_draw(self):
        a,shocks = market(self.source,self.draw,FIRST,8)
        b,other = market(self.source,self.draw,FIRST,9)
        self.assertEqual(shocks,other)
        self.assertEqual(len(shocks.split()),9)
        session,minute,jump,delay = shocks.split()[0].split("/")
        i = (int(session)-1)*600+int(minute)-540
        self.assertEqual(a["open"][i],b["open"][i])
        self.assertGreater(abs(a["open"][i]-a["close"][i-1]),20)
        self.assertLess(abs(a["open"][i+int(delay)]-4000),abs(a["open"][i]-4000))
        self.assertGreater(abs(b["open"][i+int(delay)]-4000),abs(b["open"][i]-4000))

    def test_no_future_moves_in_first_half(self):
        parts = list(self.draw)
        parts[1] = parts[1].copy()
        parts[1][:,21*600:] = .0001
        for k in range(len(REGIMES)):
            a,_ = market(self.source,self.draw,FIRST,k)
            b,_ = market(self.source,parts,FIRST,k)
            self.assertTrue(np.array_equal(a[:21*600],b[:21*600]))

    def test_same_transform_in_followup(self):
        parts = list(self.draw)
        parts[1] = np.random.default_rng(812).normal(0,.00015,self.draw[1].shape)
        for k,scale,window in ((5,.55,240),(6,1.45,35)):
            a,_ = market(self.source,parts,FIRST,k)
            self.assertTrue(np.array_equal(a,generate(self.source,parts,scale,window)))

    def test_consistency_requires_two_positive_results(self):
        for a,b,expected in [(30,20,True),(30,0,False),(-5,45,False),(0,10,False)]:
            self.assertEqual(both(dict(first_net=a,second_net=b)),expected)


if __name__=="__main__":
    main()
