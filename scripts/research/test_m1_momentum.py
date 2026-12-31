"""Execution and timing checks for the momentum trials."""
import sys
import unittest
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_momentum import (CASES, PROFIT_CHECKS, Momentum, MomentumBook, breakouts,
                         mt5_scenarios, plans)
from m1_target import END, EXT_END, TICK_START, engine, load_extension
from test_m1_managed import OPEN, BUY, SELL


def step(book, offset, price, signal=None):
    book.step(OPEN+offset*60, price, round(price+.22,8), signal, price, low=price, high=price)


class MomentumExecutionTests(unittest.TestCase):
    def test_presets_match_each_trial(self):
        root = Path(__file__).resolve().parents[2]/"mt5/GoldLogic_M1_Evidence"
        for case in CASES:
            key = "Momentum"+case.name if case.name.isdigit() else case.name
            preset = dict(line.split("=") for line in (root/f"Round19-{key}.set").read_text().splitlines())
            expected = dict(InpPolicy=2, InpModel=0, InpRiskPercent=.5, InpMaxTickets=10,
                            InpGroupR=0., InpMinutes=case.minutes, InpTargetR=case.cap,
                            InpMomentum=case.momentum, InpAddR=case.add_r, InpEntryFilter=0)
            for k,v in expected.items():
                self.assertEqual(float(preset[k]), v, (case,k))

    def test_add_only_breakout_never_starts_or_hedges(self):
        for mode in (5,6):
            book = MomentumBook(Momentum("x", momentum=mode, add_r=.5))
            step(book,0,100.,replace(BUY,period=1))
            self.assertFalse(book.active)
            step(book,1,100.,BUY)
            step(book,2,102.5,replace(SELL,period=1,stop=106.))
            self.assertEqual(len(book.active),1)
            step(book,3,102.5,replace(BUY,period=1,stop=99.))
            self.assertEqual(len(book.active),2)
            self.assertGreater(book.active[-1].min_prior_r,.5)
            step(book,4,103.,replace(BUY,stop=100.))
            self.assertEqual(len(book.active),2)

    def test_gain_threshold_uses_exit_price_and_fees(self):
        for direction, zero, unit in ((BUY,100.49,3.49),(SELL,99.51,3.27)):
            for threshold in (.5,1.):
                for gap in (-.01,0.,.01):
                    case = Momentum("x", momentum=3, add_r=threshold)
                    book = MomentumBook(case)
                    step(book,0,100.,direction)
                    price = round(zero + direction.side*(threshold*unit+gap),5)
                    step(book,1,price,replace(direction,stop=price-direction.side*3,period=1))
                    self.assertEqual(len(book.active),1+int(gap>=0),(direction,threshold,gap))

    def test_larger_cap_and_timeout(self):
        book = MomentumBook(Momentum("x", minutes=90, cap=5))
        step(book,0,100.,BUY)
        self.assertAlmostEqual(book.active[0].target,116.32)
        step(book,89,102.)
        self.assertTrue(book.active)
        step(book,90,102.)
        self.assertEqual(book.ledger[0]["reason"],"time")

    def test_no_entry_on_minute_of_stop(self):
        book = MomentumBook(Momentum("x", momentum=2))
        step(book,0,100.,BUY)
        step(book,1,96.,replace(SELL,period=1,stop=99.))
        self.assertFalse(book.active)
        self.assertEqual(book.skips["spacing"],1)


class MomentumSignalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bars = load_extension()[0]
        cls.study = engine(cls.bars, EXT_END)
        cls.all_plans = plans(cls.study)

    def test_mt5_only_prices_and_matched_tick_dates(self):
        prior, tape = object(), object()
        cases = mt5_scenarios(self.study, prior, tape)
        self.assertEqual(PROFIT_CHECKS, ("early", "later", "wide", "stress"))
        names = {"base","cheaper","spread24","proxy","wide","stress","early","later",
                 "january","broker22","broker37","tick_bars","ticks","delay","delay2","delay5"}
        self.assertEqual({row[0] for row in cases}, names)
        self.assertEqual(len(cases), len(names))
        delays = {"ticks":0, "delay":1, "delay2":2, "delay5":5}
        for name, source, start, stop, options in cases:
            self.assertIs(source, prior if name == "january" else self.study)
            if name in delays or name == "tick_bars":
                self.assertEqual((start, stop), (TICK_START, END))
            if name in delays:
                self.assertIs(options["ticks"], tape)
                self.assertEqual(options.get("delay", 0), delays[name])
            else:
                self.assertNotIn("ticks", options)

    def test_channel_boundaries_and_m5_m15_direction(self):
        f = self.study.f
        for mode in (1,3,4,6):
            both = set()
            pure = breakouts(self.study,mode)
            for i,p in pure.items():
                x, side = self.study.idx[i],p.side
                j = i-2 if mode==4 else i-1
                length = 10 if mode==6 else 30
                channel = f.m[j-length:j]
                edge = max(channel["high"]) if side>0 else min(channel["low"])
                self.assertEqual(p.level,edge)
                self.assertEqual(f.trend[x],side)
                self.assertEqual(p.period,1)
                self.assertGreater(side*(f.m["close"][j]-edge),0)
                if mode==3:
                    for n in (5,15):
                        end = i-int(f.m["time"][i]//60 % n)
                        self.assertGreater(side*(f.m["close"][end-1]-f.m["open"][end-n]),0)
                if mode==4:
                    self.assertGreater(side*(f.c[x]-(f.ph[x] if side==1 else f.pl[x])),0)
                both.add(side)
            self.assertEqual(both,{-1,1})

    def test_regular_signals_take_priority(self):
        base = self.study.base
        self.assertTrue(base.keys() & self.all_plans[1].keys())
        for mode in (2,3,4,5,6):
            self.assertTrue(all(self.all_plans[mode][i]==p for i,p in base.items()))

    def test_future_data_does_not_change_signals(self):
        cutoff = EXT_END-90*86400
        sample = plans(engine(self.bars, cutoff))
        times = self.study.f.m["time"]
        for mode in sample:
            self.assertEqual(sample[mode],{i:p for i,p in self.all_plans[mode].items() if times[i]<cutoff})


if __name__ == "__main__":
    unittest.main()
