"""Broker-free tests of price reconstruction, gap handling and the 4x criterion."""
import sys
from pathlib import Path
import unittest
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_scenarios as sim
from m1_scenarios_market import Source, PRICES, REGIMES, DAYS, DAY, prices, fingerprint
from m1_history_extension import CACHE


class FlatBalanceTests(unittest.TestCase):
    def test_unsettled_peak(self):
        rows = [dict(opened=0,closed=60,usd=3100),dict(opened=0,closed=120,usd=-300)]
        curve,peak,day = sim.account(rows,[0])
        self.assertEqual((curve[-1],peak,day),(3800,3800,0))

    def test_touch_then_loss(self):
        rows = [dict(opened=0,closed=60,usd=3000),dict(opened=DAY,closed=DAY+60,usd=-100)]
        curve,peak,day = sim.account(rows,[0,1])
        self.assertEqual((curve[-1],peak,day),(3900,4000,1))

    def test_flat(self):
        curve,peak,day = sim.account([],list(range(42)))
        self.assertEqual((curve[-1],peak,day),(1000,1000,0))


@unittest.skipUnless(CACHE.is_file(),"Needs the existing offline MT5 archive")
class Scenarios(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = Source()
        cls.draw = cls.src.draw(34)

    def test_whole_blocks_rebased(self):
        m = prices(self.src,self.draw,34,"Mixed blocks")
        _,_,_,size,first,ix = self.draw
        for i in range(len(ix)):
            if i%5:
                self.assertEqual(ix[i-1]+1,ix[i])
            old = self.src.slices[ix[i]]
            sl = slice(first[i],first[i]+size[i])
            prior = self.src.last if not i else m["close"][first[i]-1]
            for k in PRICES:
                expected = prior*old[k]/self.src.before[ix[i]]
                np.testing.assert_allclose(m[k][sl],expected,rtol=0,atol=.012)
            np.testing.assert_array_equal(m["time"][sl]%DAY,old["time"]%DAY)

    def test_seed_and_mirror(self):
        a = prices(self.src,self.draw,34,"Upward drift")
        b = prices(self.src,self.draw,34,"Downward drift")
        self.assertEqual(fingerprint(a),fingerprint(prices(self.src,self.src.draw(34),34,"Upward drift")))
        for k,l in zip(PRICES,("open","low","high","close")):
            np.testing.assert_allclose(a[k]*b[l]/self.src.last**2,1.,atol=.000005)

    def test_generated_shock(self):
        m = prices(self.src,self.draw,34,"Shock and recoil")
        time = int((DAYS[-1]+1)*DAY)
        z,data = sim.prepare(self.src.frames(m),time,42)
        for code in sim.CODES:
            result,b = sim.pace.replay(z,data,code,sim.START,time)
            t = min(b.ledger,key=lambda t:t["usd"])
            i = int(m["time"].searchsorted(t["closed"]))
            self.assertTrue(m["close"][i-1] > t["sl"] > m["open"][i] > t["exit"])
            self.assertAlmostEqual(t["planned"],9.9864)
            self.assertAlmostEqual(t["usd"],-199.4214)
            self.assertAlmostEqual(t["usd"],(t["exit"]-t["entry"]-.07)*t["lots"])
            self.assertEqual(42,result["days"])

    def test_all_regimes(self):
        self.assertEqual(len(REGIMES),len({fingerprint(prices(self.src,self.draw,34,k)) for k in REGIMES}))


if __name__=="__main__":
    unittest.main()
