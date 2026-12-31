"""Independent checks for broker-aligned, fully closed M5, M15 and M30 candles."""
import sys
import unittest
from bisect import bisect_right
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from capture_m1_swing import DATA
from m1_refine import completed, development, Refine, rules
from m1_setups import Setup
from m1_trials import DEC, Features
from replay_m1_swing import Book, prices, Rules
from test_m1_setups import example


PERIODS = (5, 15, 30)


def reference(m, n):
    """Publish each OHLC as soon as all n consecutive broker minutes have closed."""
    closed = {}
    chunk = []
    for row in m:
        t = int(row["time"])
        if t % (60 * n) == 0:
            chunk = []
        chunk.append(row)
        if (t + 60) % (60 * n) == 0 and len(chunk) == n:
            closed[t + 60] = (chunk[0]["open"], max(x["high"] for x in chunk),
                              min(x["low"] for x in chunk), chunk[-1]["close"])
    return closed


def series(clock):
    """A decision with 200 prior candles, and subsequent prices we can poison."""
    bars = example("2026-09-08T" + clock)
    m = bars["M1"] = np.concatenate([bars["M1"], bars["M1"][-60:]])
    idx = np.arange(len(m))
    m["time"] = m["time"][0] + 60 * idx
    m["open"] = 1000.0 + idx
    m["close"] = m["open"] + .25
    # Make the largest high and smallest low occur inside each five-bar group.
    m["high"] = m["open"] + np.where(idx % 5 == 2, 10., 1.)
    m["low"] = m["open"] - np.where(idx % 5 == 1, 10., 1.)
    return bars


class CompletedCandleTest(unittest.TestCase):
    def test_rejects_future_offsets_and_inadequate_history(self):
        feat = Features(series("11:59"))
        for n, back in ((7, 0), (15, -1), (30, 5)):
            with self.subTest(n=n, back=back), self.assertRaises(ValueError):
                completed(feat, n, back)

    def test_last_minute_then_hour_close_then_one_minute_later(self):
        feat = Features(series("11:59"))
        self.assertEqual(list(feat.i[:3]), [200, 201, 202])
        for n in PERIODS:
            for back in range(3):
                with self.subTest(n=n, back=back):
                    actual = np.column_stack(completed(feat, n, back))
                    # 12:00 is at index 201. At 11:59 the bucket ending at
                    # 12:00 is still open, and at 12:01 the next is still open.
                    end = 201 - back * n
                    for index, stop in enumerate((end - n, end, end)):
                        rows = feat.m[stop - n:stop]
                        expected = [rows["open"][0], max(rows["high"]), min(rows["low"]), rows["close"][-1]]
                        np.testing.assert_array_equal(actual[index], expected)
            for a, b in zip(completed(feat, n), completed(feat, n, 0)):
                np.testing.assert_array_equal(a, b)

    def test_forming_bucket_and_future_prices_are_invisible(self):
        for clock in ("09:00", "11:14", "11:15", "11:29", "11:30", "11:59", "12:00", "18:59"):
            for n in PERIODS:
                bars = series(clock)
                before = Features({k: v.copy() for k, v in bars.items()})
                self.assertEqual(before.i[0], 200)
                minute = int(clock[-2:])
                # Include earlier, closed M1 bars belonging to the current,
                # incomplete higher bucket. None can affect the last closed one.
                tail = bars["M1"][200 - minute % n:]
                tail["open"], tail["high"], tail["low"], tail["close"] = 2000, 5000, 1, 2
                after = Features(bars)
                for back in range(3):
                    with self.subTest(clock=clock, n=n, back=back):
                        old = [x[0] for x in completed(before, n, back)]
                        new = [x[0] for x in completed(after, n, back)]
                        self.assertEqual(old, new)


class RefineHistoryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # This check needs only the development prefix. Avoid loading ticks,
        # transfer history or any later OHLC into either calculation.
        prefix = {}
        try:
            for frame in ("M1", "H1", "H4", "D1"):
                raw = np.load(DATA / (frame + ".npy"), mmap_mode="r", allow_pickle=False)
                prefix[frame] = raw[:raw["time"].searchsorted(DEC)].copy()
        except FileNotFoundError as exc:
            raise unittest.SkipTest(f"Private M1 history unavailable: {exc.filename}") from exc
        cls.refinement = development(prefix)
        cls.candles = {n: reference(prefix["M1"], n) for n in PERIODS}

    def test_development_against_independent_publication_clock(self):
        feat = self.refinement.feat
        decisions = feat.m["time"][feat.i]
        self.assertEqual(len(decisions), 61 * 600)
        self.assertTrue(np.all(decisions < DEC))
        for n in PERIODS:
            closed = self.candles[n]
            publication = sorted(closed)
            for back in range(3):
                with self.subTest(n=n, back=back):
                    expected = [closed[publication[bisect_right(publication, int(t)) - 1 - back]]
                                for t in decisions]
                    actual = completed(feat, n, back)
                    self.assertEqual(len(actual), 4)
                    for column in actual:
                        self.assertEqual(column.shape, (len(decisions),))
                    np.testing.assert_array_equal(np.column_stack(actual), expected)

    def test_development_entries_match_independent_failed_breakout_filters(self):
        model = self.refinement
        baseline = model.feat.signals(10)
        self.assertEqual(model.plans(10), baseline)
        self.assertEqual(len(baseline), 201)
        times = {n: sorted(self.candles[n]) for n in PERIODS}
        expected = {trial: {} for trial in (15, 16, 17)}
        for i, setup in baseline.items():
            decision = int(model.feat.m["time"][i])
            confirms = {}
            for n in PERIODS:
                stamp = times[n][bisect_right(times[n], decision) - 1]
                opening, _, _, close = self.candles[n][stamp]
                # A failed breakout moves opposite the eventual fade trade.
                confirms[n] = close < opening if setup.side == 1 else close > opening
            for trial, periods in [(15, (30,)), (16, (15, 30)), (17, PERIODS)]:
                if setup.atr < 2 or all(confirms[n] for n in periods):
                    expected[trial][i] = setup
        for trial in range(15, 21):
            with self.subTest(trial=trial):
                self.assertEqual(model.plans(trial), expected[trial if trial <= 17 else 16])
        self.assertLess(expected[17].keys(), expected[16].keys())
        self.assertLess(expected[16].keys(), expected[15].keys())
        self.assertLess(expected[15].keys(), baseline.keys())


class RefineRulesTest(unittest.TestCase):
    def test_m15_m30_must_oppose_fade_without_filtering_quiet_pullbacks(self):
        model = Refine(Features(series("11:59")))
        i = int(model.feat.i[0])
        for side in (1, -1):
            model.body[5][0] = side
            for m15, m30 in ((-side, -side), (side, -side), (-side, side), (0, -side), (-side, 0)):
                with self.subTest(side=side, m15=m15, m30=m30):
                    model.body[15][0], model.body[30][0] = m15, m30
                    model.control = {i: Setup(side=side, atr=2, period=0)}
                    self.assertEqual(i in model.plans(19), m15 == m30 == -side)
                    self.assertNotIn(i, model.plans(17))
                    model.control = {i: Setup(side=side, atr=1.99, period=100)}
                    self.assertIn(i, model.plans(19))

    def test_reward_and_expiry_changes_are_isolated(self):
        for trial in (10, 15, 16, 17):
            self.assertEqual(rules(trial), Rules(False, 1.5, 15))
        self.assertEqual(rules(18), Rules(False, 2, 15))
        self.assertEqual(rules(19), Rules(False, 2, 30))
        self.assertEqual(rules(20), Rules(False, 2.5, 30))

    def test_selected_cap_respects_nearer_obstacles_for_both_directions(self):
        for side, stop, obstacle, limited in ((1, 97, 105, 104.9), (-1, 103, 96, 96.1)):
            plan = Setup(side=side, atr=2, stop=stop)
            entry, sl, tp = prices(plan, 100, 100, 100.20, rules(19).reward)
            self.assertAlmostEqual(tp - entry, 2 * (entry - sl))
            plan = Setup(side=side, atr=2, stop=stop, obstacle=obstacle)
            self.assertAlmostEqual(prices(plan, 100, 100, 100.20, rules(19).reward)[2], limited)

    def test_time_exit_is_on_minute_30_instead_of_15(self):
        for trial, expiry in ((10, 15), (19, 30)):
            book = Book(rules(trial), 2, 1)
            start = 14 * 3600
            for minute in range(expiry + 1):
                setup = Setup(side=1, atr=2, stop=97) if not minute else None
                book.step(start + minute * 60, 100, 100.20, setup, 100, low=99, high=101)
                self.assertEqual(len(book.active), int(minute < expiry))
            self.assertEqual(book.ledger[0]["reason"], "time")
            self.assertEqual(book.ledger[0]["closed"], start + expiry * 60)


if __name__ == "__main__":
    unittest.main()
