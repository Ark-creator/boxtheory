"""Synthetic quote construction and attribution for the frozen strategy comparison."""
import sys
from pathlib import Path
import unittest
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_stability_bridge import FixedSpread, minute_bars, ticket_delta, compare


def sample():
    return np.array([(10,10.,10.18),(22,10.,10.24),(65,10.02,10.20),
                     (60001,10.02,10.22),(60073,9.97,10.14)],
                    dtype=[("time_msc","i8"),("bid","f8"),("ask","f8")])


def ticket(side,entry,exit,size,charge):
    return dict(side=side,period=1,raw_entry=entry,raw_exit=exit,lots=size,cost_per_oz=charge,
                usd=(side*(exit-entry)-charge)*size)


class BridgeTests(unittest.TestCase):
    def test_bid_volume(self):
        bars = minute_bars(sample())
        np.testing.assert_array_equal(bars["time"],[0,60])
        np.testing.assert_array_equal(bars["open"],[10.,10.02])
        np.testing.assert_array_equal(bars["close"],[10.02,9.97])
        np.testing.assert_array_equal(bars["tick_volume"],[2,2])
        np.testing.assert_array_equal(bars["spread"],[18,17])
        with self.assertRaises(ValueError):
            minute_bars(sample()[::-1])

    def test_synthetic_ask(self):
        raw = sample()
        wrapper = FixedSpread(raw)
        np.testing.assert_array_equal(raw["time_msc"],wrapper["time_msc"])
        np.testing.assert_array_equal(raw["bid"],wrapper[:]["bid"])
        np.testing.assert_allclose(wrapper[:]["ask"]-raw["bid"],.22)
        np.testing.assert_array_equal(raw,sample())

    def test_fixed_price_and_quantity(self):
        for side in (1,-1):
            a = ticket(side,102,104,5,.27)
            b = ticket(side,103,106,4,0.)
            result = ticket_delta(a,b)
            self.assertAlmostEqual(result["direct_cost"],1.35)
            self.assertAlmostEqual(result["entry"],-5*side)
            self.assertAlmostEqual(result["exit"],10*side)
            self.assertAlmostEqual(result["quantity"],-3*side)
            self.assertAlmostEqual(sum(result.values()),b["usd"]-a["usd"])
        with self.assertRaises(ValueError):
            ticket_delta(a,dict(b,side=1))

    def test_eligibility(self):
        def rows(net,minute):
            return (dict(stage=minute,code="Z",net=net,dd_pct=0.),
                    [dict(minute=minute,usd=net)],
                    [dict(minute=i,decision="opened" if i==minute else "paused") for i in (1,2)])
        result,changes = compare(rows(-3,1),rows(-1,2))
        self.assertEqual(result["net_change"],2)
        self.assertEqual(result["removed"],3)
        self.assertEqual(result["added"],-1)
        self.assertEqual(result["shared"],0)
        self.assertEqual(changes[1]["prior_decision"],"paused")


if __name__=="__main__":
    unittest.main()
