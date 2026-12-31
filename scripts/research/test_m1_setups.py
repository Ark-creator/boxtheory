"""Causal checks for the M1 Swing research signal, using only synthetic bars."""
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_setups import Setup, candidate_indices, setups


MINUTE = 60
HOUR = 3600
DAY = 86400
PRICE_FIELDS = ("open", "high", "low", "close")
BUY = Setup(1, 2, 998.5, 1003, 1000.0075, 200, 1)
SELL = Setup(-1, 2, 1001.5, 997, 999.9925, 200, 1)


def example(decision="2026-12-15T12:00"):
    """Each final row opens the forming interval on the broker's clock."""
    t = int(datetime.fromisoformat(decision).replace(tzinfo=timezone.utc).timestamp())

    def bars(duration, price):
        rows = np.empty(len(price), dtype=[("time", "i8")] + [(k, "f8") for k in PRICE_FIELDS])
        rows["time"] = (t // duration + np.arange(1 - len(price), 1)) * duration
        rows["open"] = rows["close"] = price
        rows["low"], rows["high"] = price - 1, price + 1
        return rows

    m = bars(MINUTE, np.full(201, 1000.0))
    m[198]["close"] = 1000.5
    m[199] = (t - MINUTE, 1000.0, 1001.2, 999.2, 1001.0)
    day = bars(DAY, np.full(2, 999.0))
    day[0]["low"], day[0]["high"] = 995, 1003
    return {"M1": m, "H1": bars(HOUR, np.arange(954, 1006)),
            "H4": bars(4 * HOUR, np.arange(962, 989)), "D1": day}


class M1SetupTest(unittest.TestCase):
    def test_buy_and_mirrored_sell(self):
        frames = example()
        self.assertEqual(setups(frames), {200: BUY})
        for rows in frames.values():
            rows["open"], rows["close"] = 2000 - rows["open"], 2000 - rows["close"]
            rows["low"], rows["high"] = 2000 - rows["high"], 2000 - rows["low"]
        self.assertEqual(setups(frames), {200: SELL})

    def test_poisoning_forming_prices_cannot_change_any_decision(self):
        for clock in ("11:59", "12:00", "12:01"):
            frames = example("2026-12-15T" + clock)
            self.assertEqual(setups(frames), {200: BUY})
            for label, rows in frames.items():
                with self.subTest(clock=clock, timeframe=label):
                    # A completed daily high of 1001.5 would cap the target.
                    # A completed higher close of 20 would destroy the trend.
                    rows[-1] = (rows[-1]["time"], 1001, 1001.5, 10, 20)
                    self.assertEqual(setups(frames), {200: BUY})

    def test_higher_bars_become_eligible_exactly_on_close(self):
        for tf in ("H1", "H4"):
            with self.subTest(timeframe=tf):
                frames = example()
                end = frames["M1"][-1]["time"]
                frames[tf][-2] = (frames[tf][-2]["time"], 900, 901, 899, 900)
                self.assertEqual(setups(frames), {})
                # Same higher bars one minute earlier, before the weak bar closed.
                frames["M1"]["time"] -= 60
                self.assertEqual(frames["M1"][-1]["time"], end - 60)
                self.assertEqual(setups(frames), {200: BUY})

    def test_m1_gap_or_insufficient_history_skips_signal(self):
        for index in (0, 99, 199):
            frames = example()
            frames["M1"]["time"][:index+1] -= MINUTE
            self.assertEqual(setups(frames), {})
        frames = example()
        frames["M1"] = frames["M1"][1:]
        self.assertEqual(setups(frames), {})

    def test_higher_warmup_and_staleness(self):
        for tf in ("H1", "H4", "D1"):
            with self.subTest(timeframe=tf):
                frames = example()
                frames[tf] = frames[tf][2:] if tf != "D1" else frames[tf][1:]
                with self.assertRaises(ValueError):
                    candidate_indices(frames)
                frames = example()
                if tf == "D1":
                    frames[tf][0]["time"] -= 4 * DAY
                else:
                    frames[tf] = np.delete(frames[tf], -2)
                self.assertEqual(setups(frames), {})

    def test_broker_session_and_weekend(self):
        for decision, eligible in (("14T09:00", True), ("15T08:59", False),
                                   ("15T18:59", True), ("15T19:00", False),
                                   ("12T12:00", False), ("13T12:00", False)):
            with self.subTest(decision=decision):
                frames = example("2026-12-" + decision)
                if decision.startswith("14"):
                    frames["D1"][0]["time"] -= 2 * DAY  # Friday's completed range
                self.assertEqual(setups(frames), {200: BUY} if eligible else {})

    def test_support_excludes_the_signal_low_and_uses_prior_60(self):
        frames = example()
        frames["M1"][199]["low"] = 998.6  # penetrates SMA by too much but reclaims 999
        frames["M1"][138]["low"] = 980
        trade = setups(frames)[200]
        self.assertEqual((trade.level, trade.period, trade.confluence), (999, 0, 1))
        frames["M1"][139]["low"] = 980
        self.assertEqual(setups(frames), {})


if __name__ == "__main__":
    unittest.main()
