"""No external files, terminal or prices needed."""
import math
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_entry_rules import LABELS, DAY, gates, choose, daily, FIXED
from m1_entry_refresh import RefreshBook
from m1_setups import Setup
from test_m1_adds_rules import clock, step, plan, OPEN
from m1_lab import label


class Entries(unittest.TestCase):
    def setUp(self):
        self.m = m = np.zeros(250,dtype=[("time","i8"),("close","f8"),("tick_volume","i8")])
        m["time"] = OPEN+np.arange(-201,49)*60
        m["close"] = 100+np.arange(len(m))*.01
        m["tick_volume"] = 5

    def allowed(self,side=1,period=1,atr=2.45):
        return set(gates(self.m,201,Setup(side,atr,90.,period=period),1))

    def test_closed_only_and_exact_thresholds(self):
        allowed = self.allowed()
        self.assertEqual(allowed,{"F02","F05","F06","F07","F08","F09"})
        self.m["close"][201:] = -5000
        self.m["tick_volume"][201:] = 0
        self.assertEqual(allowed,self.allowed())
        self.m["tick_volume"][200] = 4
        self.assertEqual(allowed-{"F08","F09"},self.allowed(atr=2.449))

    def test_impulse_excluded_from_sma_and_median(self):
        self.m["close"][200] = -9999
        self.assertIn("F06",self.allowed())
        self.m["close"][200] = 9999
        self.assertNotIn("F07",self.allowed())
        self.m["tick_volume"][170:186] = 9
        self.assertNotIn("F08",self.allowed())

    def test_regular_preserved_late_sell_and_time_boundary(self):
        self.assertEqual(self.allowed(-1,100),set(LABELS)-{"L21","F02"})
        self.assertNotIn("F03",self.allowed(-1))
        self.m["time"] += 5*3600
        self.assertEqual(self.allowed(-1),{"F02","F03","F04","F07","F08","F09","F10"})
        self.assertNotIn("F10",self.allowed())

    def test_gap_guard(self):
        self.m["time"][0] -= 60
        with self.assertRaisesRegex(ValueError,"Incomplete"):
            self.allowed()


class Monthly(unittest.TestCase):
    def setUp(self):
        self.start = label("2026-02-01")//DAY
        self.obs = {(k,mode):{i:(0.,1) for i in range(self.start-60,self.start)}
                    for k in LABELS for mode in ("base","stress")}

    def test_daily_returns(self):
        days = [200,201,202]
        ledger = [dict(opened=d*DAY,closed=d*DAY+60,usd=v) for d,v in ((200,100),(202,-110))]
        s = daily(days,ledger)
        self.assertEqual(s[201],(0,0))
        self.assertAlmostEqual(math.expm1(sum(v[0] for v in s.values())),-.01)

    def test_strict_prior_month_minimum_and_lower_return(self):
        self.assertEqual(choose(self.obs,"2026-02")[0],"L21")
        for mode in ("base","stress"):
            self.obs["F02",mode][self.start-1] = (.03,1)
            self.obs["F03",mode][self.start-1] = (.03,1)
            for d in range(self.start-60,self.start-29):
                self.obs["F05",mode][d] = (.1,0)
        self.obs["F01","base"][self.start-1] = (.06,1)
        self.obs["F01","stress"][self.start-1] = (.01,1)
        first = choose(self.obs,"2026-02")
        self.assertEqual(first[0],"F02")
        for (name,mode),values in self.obs.items():
            values[self.start] = (1 if name=="F01" else -1,10)
            values[self.start-61] = (-1,10)
        self.assertEqual(first,choose(self.obs,"2026-02"))


class Refresh(unittest.TestCase):
    def replay(self,*quotes):
        book = RefreshBook(FIXED[0],pre=150,transport=250,clock=clock(*quotes))
        step(book,signal=plan())
        return book

    def test_refresh_sizes_from_new_quote_and_pays_for_second_check(self):
        for future in (100.,100.8):
            book = self.replay((0,100.),(75,100.1),(550,100.2),(551,future))
            first,second = book.requests
            self.assertEqual((first["status"],second["status"]),("quote_changed","filled"))
            self.assertEqual((second["decision_ms"],second["send_ms"],second["arrival_ms"]),(150,300,550))
            self.assertLess(second["lots"],first["lots"])
            self.assertAlmostEqual(second["fill"],100.5)
            self.assertEqual(book.entries,1)

    def test_refresh_never_skips_second_check(self):
        b = self.replay((0,100.),(100,100.1),(300,100.2),(301,100.1))
        self.assertEqual([r["status"] for r in b.requests],["quote_changed"]*2)
        self.assertEqual(b.entries,0)
        b = self.replay((9750,100.),(9800,100.1))
        self.assertEqual([r["status"] for r in b.requests],["quote_changed","late"])

    def test_refresh_not_permitted_for_an_addition(self):
        b = self.replay((0,100.),(60000,102.),(60100,102.1))
        step(b,minute=1,signal=plan(102.))
        self.assertEqual([r["status"] for r in b.requests],["filled","quote_changed"])
        self.assertTrue(b.requests[1]["added"])


if __name__=="__main__":
    unittest.main()
