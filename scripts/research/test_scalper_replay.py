"""Offline fixtures for both quote resolutions. No terminal or private data needed."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scalper_replay import Tape, bracket, check_ohlc, replay, summarize


SPEC = dict(grid=.01, minimum_distance=.2)


def plan(second=0, side=1):
    return dict(decision=second, side=side, entry=100, stop=100 - 10 * side, target=100 + 15 * side)


def quotes(seconds, bids, spread=.2):
    bid = np.array(bids, float)
    return Tape(np.array(seconds) * 1000, bid, bid + spread)


class ReplayTest(unittest.TestCase):
    def test_buy_costs_and_first_tick_after_gap(self):
        tape = quotes([0, 1, 3605], [100, 99, 85])
        trades, _ = replay(tape, [plan()], SPEC, "time_exit")
        self.assertEqual(trades[0]["reason"], "stop")
        self.assertAlmostEqual(trades[0]["net_r"], (85 - .1 - 100.3 - .07) / 10.3)

    def test_short_exits_use_ask_and_cap_gap_profit(self):
        tape = quotes([0, 1, 2], [100, 84.95, 83])
        trades, _ = replay(tape, [plan(side=-1)], SPEC, "reference", cost=0)
        self.assertEqual(trades[0]["exit_ms"], 2000)
        self.assertEqual(trades[0]["net_r"], 1.5)

    def test_minute_time_exit_precedes_intraminute_extremes(self):
        tape = quotes([0, 3600], [100, 102])
        tape.low, tape.high, tape.spread = np.array([99, 87]), np.array([101, 120]), .2
        self.assertEqual(tape.exit(0, 1, 90, 115, True), (1, 102, "time"))
        self.assertEqual(tape.exit(0, 1, 90, 115, False), (1, 90, "tie_stop"))
        tape.bid[1] = 117
        self.assertEqual(tape.exit(0, 1, 90, 115, False), (1, 115, "target"))

    def test_short_minute_spread_and_stop(self):
        tape = quotes([0], [100])
        tape.low, tape.high, tape.spread = np.array([84.9]), np.array([109.8]), .2
        self.assertEqual(tape.exit(0, -1, 110, 85, False), (0, 110, "stop"))

    def test_tick_rounding_and_prefill_checks(self):
        buy = dict(plan(), stop=90.001, target=115.009)
        sell = dict(plan(side=-1), stop=109.999, target=84.991)
        self.assertEqual(bracket(buy, 100, 100.2, SPEC, 0), (100.2, 90, 115))
        self.assertEqual(bracket(sell, 100, 100.2, SPEC, 0), (100, 110, 85))
        self.assertEqual(bracket(buy, 101, 101.2, SPEC, 0), "drift")
        self.assertEqual(bracket(sell, 100, 109.9, SPEC, 0), "bracket")

    def test_no_late_entry_or_retry(self):
        tape = quotes([60, 61], [102, 100])
        self.assertEqual(replay(tape, [plan()], SPEC, "reference", delay=60)[1], {"drift": 1})
        expired = quotes([180], [100])
        self.assertEqual(replay(expired, [plan()], SPEC, "reference")[1], {"expired": 1})

    def test_unclosed_position_blocks_and_is_excluded(self):
        tape = quotes([0, 300], [100, 100])
        result = summarize(*replay(tape, [plan(), plan(300)], SPEC, "reference"))
        self.assertEqual(result["open"], 1)
        self.assertEqual(result["closed"], 0)
        self.assertEqual(result["net_r"], 0)
        self.assertEqual(result["skipped"], {"busy": 1})

    def test_entry_limits_and_day_reset(self):
        decisions = [0, 300, 2100, 4200, 6300, 86400]
        tape = quotes([t + delta for t in decisions for delta in (0, 300)], [100, 116] * 6)
        # Use separate quotes at the second decision, after the initial exit.
        tape.time[1] = 1000
        trades, skipped = replay(tape, [plan(t) for t in decisions], SPEC, "entry_limits")
        self.assertEqual(len(trades), 4)
        self.assertEqual(skipped, {"cooldown": 1, "daily": 1})
        wide = quotes([0], [100], .6)
        self.assertEqual(replay(wide, [plan()], SPEC, "entry_limits")[1], {"spread": 1})

    def test_candle_mismatch_aborts(self):
        prices = dict.fromkeys(("open", "high", "low", "close"), np.array([100, 101]))
        bars = dict(time=[0], open=[100], high=[101], low=[100], close=[101])
        check_ohlc(np.array([0, 60]), prices, 300, bars)
        with self.assertRaisesRegex(ValueError, "close"):
            check_ohlc(np.array([0, 60]), prices, 300, dict(bars, close=[100]))


if __name__ == "__main__":
    unittest.main()
