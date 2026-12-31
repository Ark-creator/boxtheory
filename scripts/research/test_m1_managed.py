"""Offline examples of gold ticket management, fill order and margin checks."""
import json
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import m1_sizing
from m1_managed import simulate
from m1_setups import Setup
from replay_m1_swing import Rules


OPEN = 9 * 3600
BUY = Setup(1, 2, 97, 0, 100, 100)
SELL = Setup(-1, 2, 103, 0, 100, 100)
RULES = Rules(False, 2., 15)


def replay(path, plans=None, *, ordered=False, rules=RULES, engine=simulate, **options):
    """Each tuple is a minute of one-second bid quotes. The spread is $0.20."""
    seed = path[0][0]
    bars = [(OPEN - 60, seed, seed, seed, seed)]
    quotes = []
    for j, bids in enumerate(path):
        t = OPEN + j * 60
        bars.append((t, bids[0], bids[-1], min(bids), max(bids)))
        quotes.extend(((t + i) * 1000, b, round(b + .20, 8)) for i, b in enumerate(bids))
    m = np.array(bars, dtype=[("time", "i8"), ("open", float), ("close", float),
                              ("low", float), ("high", float)])
    ticks = np.array(quotes, dtype=[("time_msc", "i8"), ("bid", float), ("ask", float)])
    rows = []
    result = engine(m, {1: BUY} if plans is None else plans, rules, OPEN, OPEN + len(path) * 60,
                    spread=.20, ticks=ticks if ordered else None, ledger=rows, **options)
    return result, rows


class ManagedTest(unittest.TestCase):
    def test_trail_checks_distance_to_unchanged_target(self):
        # TP 106.60. A quote just one cent inside the minimum distance
        # precludes a stop change, but a legal partial remains possible.
        for mark, trials in ((106.41, 0), (106.40, 1)):
            for ordered in (False, True):
                result, (row,) = replay([(100,), (mark, 97)], ordered=ordered, partial=True, trail=True)
                self.assertEqual(result["trail_updates"], trials)
                self.assertEqual(result["partials"], 1)
                self.assertEqual(row["tp"], 106.60)

    def test_disabled_matches_unmanaged_base_stress_ticks_and_candle_tie(self):
        path = [(100, 100, 110, 96), (100,), (100,), (100, 100, 98, 93)]
        for ordered in (False, True):
            for cost in (1, 2):
                with self.subTest(ordered=ordered, cost=cost):
                    options = dict(plans={1: BUY, 4: SELL}, ordered=ordered, cost=cost, delay=1)
                    before, _ = replay(path, engine=m1_sizing.simulate, **options)
                    result, rows = replay(path, **options)
                    # Only the previous model groups all trades into two branches.
                    before.pop("branches")
                    self.assertEqual(before, {k: result[k] for k in before})
                    self.assertEqual(rows[0]["reason"], "target" if ordered else "tie_stop")
                    self.assertEqual(result["partials"] + result["trail_updates"] + result["trailing_exits"], 0)
                    json.dumps(result, allow_nan=False)

    def test_only_opening_mark_can_trigger_and_short_checks_ask(self):
        # Both trades reach 1R intraminute. At the next open miss the
        # threshold by one cent, then attain 1R again before losing.
        for plan, path in ((BUY, [(100, 105), (103.59, 105, 96)]),
                           (SELL, [(100, 95), (96.61, 95, 104)])):
            for ordered in (False, True):
                with self.subTest(side=plan.side, ordered=ordered):
                    result, (row,) = replay(path, {1: plan}, ordered=ordered, partial=True, trail=True)
                    self.assertEqual(row["sl"], plan.stop)
                    self.assertEqual(row["reason"], "stop")
                    self.assertEqual(result["partials"] + result["trail_updates"] + result["trailing_exits"], 0)

    def test_buy_uses_original_r_rounds_down_and_never_loosens(self):
        # Entry 100.30 and initial stop 97 give exactly 1R at 103.60.
        path = [(100,), (103.60,), (104.555,), (103.90, 100)]
        result, (row,) = replay(path, partial=True, trail=True)
        self.assertEqual((result["partials"], result["trail_updates"], result["trailing_exits"]), (1, 2, 1))
        self.assertEqual((row["original_sl"], row["sl"], row["reason"]), (97, 101.25, "stop"))
        self.assertEqual((row["lots"], row["partial_lots"]), (.28, .14))
        partial = .14 * (103.60 - 100.30 - .17)
        net = partial + .14 * (101.25 - 100.30 - .17)
        self.assertAlmostEqual(row["partial_usd"], partial)
        self.assertAlmostEqual(row["usd"], net)
        self.assertAlmostEqual(row["r"], net / (.28 * 3.30))
        self.assertAlmostEqual(result["net_usd"], net)
        self.assertAlmostEqual(result["balance"], 1000 + net)
        self.assertEqual((result["closed"], result["wins"]), (1, 1))

    def test_short_rounds_up_and_exits_on_ask(self):
        # Entry 99.90, original R 3.10. Bid 95.245 means ask 95.445.
        path = [(100,), (96.60,), (95.245,), (96.50, 98.36)]
        result, (row,) = replay(path, {1: SELL}, partial=True, trail=True)
        self.assertEqual((row["original_sl"], row["sl"], row["reason"]), (103, 98.55, "stop"))
        self.assertEqual((result["partials"], result["trail_updates"], result["trailing_exits"]), (1, 2, 1))
        self.assertAlmostEqual(row["partial_usd"], .15 * (99.90 - 96.80 - .17))
        self.assertAlmostEqual(row["usd"], .15 * (3.10 + 1.35 - 2 * .17))
        self.assertAlmostEqual(row["exit"], 98.65)

    def test_opening_exits_take_priority_over_management(self):
        for mark, reason, exit_price in ((104, "time", 103.90), (110, "target", 106.50), (96, "stop", 95.90)):
            for ordered in (True, False):
                with self.subTest(reason=reason, ordered=ordered):
                    result, (row,) = replay([(100,), (mark,)], rules=Rules(False, 2, 1),
                                            ordered=ordered, partial=True, trail=True)
                    self.assertEqual(row["reason"], reason)
                    self.assertAlmostEqual(row["exit"], exit_price)
                    self.assertEqual(result["partials"] + result["trail_updates"] + result["trailing_exits"], 0)

    def test_minimum_lot_cannot_be_split_but_can_trail(self):
        result, (row,) = replay([(100,), (104,), (98,)], initial=50, trail=True, partial=True)
        self.assertEqual((row["lots"], row["partial_lots"], row["partial_usd"]), (.01, 0, 0))
        self.assertEqual((result["partials"], result["trail_updates"], result["trailing_exits"]), (0, 1, 1))
        self.assertAlmostEqual(row["exit"], 97.90)
        self.assertAlmostEqual(row["usd"], .01 * (98 - 100.30 - .17))

    def test_odd_lot_partial_rounds_down_once_and_books_combined_loss(self):
        result, (row,) = replay([(100,), (104,), (105,), (96,)], initial=1010, partial=True)
        self.assertEqual((row["lots"], row["partial_lots"], row["sl"]), (.29, .14, 97))
        self.assertEqual((result["partials"], result["trail_updates"]), (1, 0))
        net = .14 * (104 - 100.30 - .17) + .15 * (96 - 100.30 - .17)
        self.assertAlmostEqual(row["usd"], net)
        self.assertAlmostEqual(result["net_usd"], net)
        self.assertEqual((result["closed"], result["losses"]), (1, 1))

    def test_double_costs_shift_trigger_and_charge_proportional_exits(self):
        result, (row,) = replay([(100,), (103.60,), (103.80, 107)], cost=2, partial=True)
        self.assertEqual((row["lots"], row["partial_lots"], row["reason"]), (.26, .13, "target"))
        self.assertAlmostEqual(row["partial_usd"], .13 * (103.80 - 100.40 - .34))
        self.assertAlmostEqual(result["net_usd"], .13 * (3.40 + 6.20 - 2 * .34))

    def test_partial_blocks_same_minute_add(self):
        path = [(100,), (101,), (102, 104), (104, 111)]
        plans = {1: BUY, 4: Setup(1, 2, 101)}
        ordinary, _ = replay(path, plans)
        self.assertEqual(ordinary["adds"]["n"], 1)
        result, rows = replay(path, plans, partial=True)
        self.assertEqual((result["partials"], result["closed"], result["adds"]["n"]), (1, 1, 0))
        self.assertEqual((len(rows), sum(result["skipped"].values())), (1, 1))

    def test_first_tick_manages_before_delayed_entry_or_later_quote(self):
        result, (row,) = replay([(100, 100, 100), (104, 99, 108)], ordered=True, delay=1,
                                trail=True, partial=True)
        self.assertEqual((result["partials"], row["sl"], row["reason"]), (1, 100.70, "stop"))
        self.assertAlmostEqual(row["exit"], 98.90)
        peak = 1000 + .28 * (104 - 100.30 - .17)
        self.assertAlmostEqual(result["equity_drawdown_pct"], 100 * .14 * (104 - 99) / peak, places=5)

    def test_candle_drawdown_capped_at_tightened_stop(self):
        result, (row,) = replay([(100,), (104, 98)], trail=True)
        self.assertAlmostEqual(row["sl"], 100.70)
        peak = 1000 + .28 * (104 - 100.30 - .17)
        self.assertAlmostEqual(result["equity_drawdown_pct"], 100 * .28 * 3.30 / peak, places=5)

    def test_margin_skip_does_not_consume_cooldown_or_entry(self):
        plans = {1: Setup(1, 2, 4997), 2: Setup(1, 2, 4995)}
        result, (row,) = replay([(5000,), (5000, 4994)], plans, leverage=1)
        self.assertEqual((result["margin_skips"], result["skipped"]["margin"]), (1, 1))
        self.assertEqual((row["opened"], row["lots"]), (OPEN + 60, .18))
        self.assertAlmostEqual(result["peak_margin_usd"], .18 * 5000.20)

    def test_concurrent_margin_includes_existing_ticket(self):
        path = [(5000,), (5001,), (5002,), (5002, 5011)]
        plans = {1: Setup(1, 2, 4997), 4: Setup(1, 2, 4999)}
        tight, _ = replay(path, plans, leverage=2)
        self.assertEqual((tight["margin_skips"], tight["closed"]), (1, 1))
        self.assertAlmostEqual(tight["peak_margin_usd"], .28 * 5000.20 / 2)
        ample, _ = replay(path, plans, leverage=500)
        self.assertEqual((ample["margin_skips"], ample["closed"]), (0, 2))
        self.assertAlmostEqual(ample["peak_margin_usd"], .28 * (5000.20 + 5002.20) / 500)

    def test_partial_releases_margin_only_for_reduced_volume(self):
        path = [(5000,), (5004,), (5004.4,), (5004.4, 5013)]
        plans = {1: Setup(1, 2, 4997), 4: Setup(1, 2, 5001)}
        whole, _ = replay(path, plans, leverage=2)
        self.assertEqual(whole["margin_skips"], 1)
        result, rows = replay(path, plans, leverage=2, partial=True)
        self.assertEqual((result["margin_skips"], result["partials"], len(rows)), (0, 1, 2))
        self.assertAlmostEqual(result["peak_margin_usd"], (.14 * 5000.20 + .25 * 5004.60) / 2)

    def test_gap_below_stop_out_level_aborts_replay(self):
        # Initial margin about $960. The gap leaves <$192 in equity.
        with self.assertRaisesRegex(ValueError, "stop-out"):
            replay([(5000,), (4700,)], {1: Setup(1, 2, 4997)}, leverage=15, risk_pct=1.)


if __name__ == "__main__":
    unittest.main()
