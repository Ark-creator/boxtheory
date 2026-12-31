"""Deterministic sizing, account path and execution parity checks."""
import json
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_setups import Setup
from m1_sizing import SizedBook, simulate
from replay_m1_swing import Rules, run

BUY = Setup(1, 2, 97, 0, 100, 100)
SELL = Setup(-1, 2, 103, 0, 100, 100)
OPEN = 9 * 3600
RULES = Rules(False, 2, 15)


def candle(book, minutes, plan=BUY, price=100, low=None, high=None):
    book.step(OPEN + 60 * minutes, price, price + .2, plan, price,
              low=price if low is None else low, high=price if high is None else high)


class SizingTests(unittest.TestCase):
    def test_step_floor_reserves_entry_exit_fee_and_spread(self):
        for cost, expected in ((1, .28), (2, .26)):
            book = SizedBook(RULES, 2, cost, 1000, .10)
            candle(book, 0, low=90)
            self.assertEqual(book.ledger[0]["lots"], expected)
            loss = expected * (3.20 + cost * .27)
            self.assertAlmostEqual(book.balance, 1000 - loss)
            self.assertLessEqual(loss, 1)
            self.assertGreater((expected + .01) * (3.20 + cost * .27), 1)

    def test_below_minimum_skips_without_spending_entry_or_cooldown(self):
        book = SizedBook(RULES, 2, 1, 34.7, .1)
        candle(book, 0, low=96)
        self.assertEqual(book.ledger[0]["lots"], .01)
        candle(book, 3)
        self.assertEqual(book.skips, {"volume": 1})
        self.assertEqual((book.entries, book.last_entry), (1, OPEN))
        candle(book, 4, SELL)
        self.assertEqual((book.entries, book.active[0].lots), (2, .01))

    def test_cap_and_unrealized_profit_does_not_raise_add_budget(self):
        huge = SizedBook(RULES, 2, 1, 1e7, .1)
        candle(huge, 0)
        self.assertEqual(huge.active[0].lots, 1000.)
        book = SizedBook(RULES, 2, 1, 1000, 1.)
        candle(book, 0)
        candle(book, 3, BUY, price=102)
        self.assertEqual([p.lots for p in book.active], [2.88, 1.82])
        self.assertTrue(book.active[1].added)

    def test_open_gap_can_exceed_reserved_loss_short_uses_ask(self):
        book = SizedBook(RULES, 2, 1, 1000, .10)
        candle(book, 0, SELL)
        candle(book, 1, None, price=105)
        loss = .30 * (105.20 - 99.90 + .17)
        self.assertAlmostEqual(book.balance, 1000 - loss)
        self.assertAlmostEqual(book.drawdown, loss / 1000)
        self.assertGreater(book.drawdown, .001)

    def test_m1_drawdown_envelope_and_stop_first(self):
        book = SizedBook(RULES, 2, 1, 1000, .1)
        candle(book, 0, low=94, high=110)
        peak = 1000 + .28 * (106.60 - 100.30 - .17)
        self.assertEqual(book.ledger[0]["reason"], "tie_stop")
        self.assertAlmostEqual(book.peak, peak)
        self.assertAlmostEqual(book.drawdown, (peak - book.balance) / peak)
        self.assertAlmostEqual(book.closed_drawdown, (1000 - book.balance) / 1000)

    def test_tick_drawdown_ignores_pre_and_post_trade_quotes(self):
        book = SizedBook(RULES, 2, 1, 1000, .1)
        bid = np.array([110., 100., 105., 98., 110., 92.])
        book.step(OPEN, bid, bid + .2, BUY, 100, attempt=1)
        high = 1000 + .28 * (105 - 100.3 - .17)
        self.assertAlmostEqual(book.drawdown, .28 * (105 - 98) / high)
        self.assertEqual(book.closed_drawdown, 0.)
        self.assertAlmostEqual(book.peak, book.balance)
        self.assertAlmostEqual(book.balance, 1000 + .28 * (106.60 - 100.30 - .17))

    def test_tick_exit_between_quotes_of_addition(self):
        book = SizedBook(RULES, 2, 1, 1000, .1)
        candle(book, 0)
        bid = np.array([101., 102., 106.60, 96., 99.])
        book.step(OPEN + 180, bid, bid + .2, BUY, 102., attempt=1)
        self.assertEqual([r["reason"] for r in book.ledger], ["target", "stop"])
        gain = .28 * (106.60 - 100.30 - .17)
        high = 1000 + gain + .18 * (106.60 - 102.30 - .17)
        self.assertAlmostEqual(book.peak, high)
        self.assertAlmostEqual(book.drawdown, .18 * (106.60 - 96) / high)
        self.assertAlmostEqual(book.balance, 1000 + gain + .18 * (96 - 102.30 - .17))

    def test_original_results_identical_when_volume_sufficient(self):
        m = np.array([(OPEN - 60, 100, 100, 100, 100), (OPEN, 100, 100, 96, 110),
                      (OPEN + 180, 100, 100, 93, 101), (OPEN + 86400, 100, 100, 100, 100)],
                     dtype=[("time", int), ("open", float), ("close", float), ("low", float), ("high", float)])
        args = (m, {1: BUY, 2: SELL}, RULES, OPEN, OPEN + 86460)
        ticks = np.array([((OPEN + i) * 1000, b, b + .2)
                          for i, b in ((0, 100), (1, 100), (2, 110), (3, 96), (180, 100), (182, 100), (183, 93))],
                         dtype=[("time_msc", np.int64), ("bid", float), ("ask", float)])
        for tape in (None, ticks):
            for cost in (1, 2):
                opts = dict(ticks=tape, cost=cost, delay=1, spread=.20)
                before, after = run(*args, **opts), simulate(*args, **opts)
                self.assertEqual(before, {k: after[k] for k in before})
                json.dumps(after, allow_nan=False)
                self.assertEqual((after["days"], after["active_days"]), (2, 1))
                self.assertEqual(sum(after["month_n"].values()), 2)
                self.assertEqual(sum(after["month_usd"].values()), after["net_usd"])
        empty = simulate(*args, initial=10)
        self.assertEqual((empty["closed"], empty["balance"], empty["equity_drawdown_pct"]), (0, 10, 0))
        self.assertEqual(empty["skipped"], {"volume": 2})
        self.assertIsNone(empty["lot_median"])
        self.assertIsNone(empty["profit_factor_usd"])
        for key in ("max_stop_budget_pct", "best_day_usd", "worst_day_usd", "ex_best_day_usd"):
            self.assertEqual(empty[key], 0)

    def test_daily_concentration_branches_and_stop_budget(self):
        m = np.array([(OPEN - 60, 100, 100, 100, 100), (OPEN, 100, 100, 96, 100),
                      (OPEN + 86400, 100, 100, 93, 101)],
                     dtype=[("time", int), ("open", float), ("close", float), ("low", float), ("high", float)])
        plans = {1: BUY, 2: Setup(-1, 2, 103, 0, 100, 0)}
        metrics = simulate(m, plans, RULES, OPEN, OPEN + 86460, spread=.2)
        loss, gain = .28 * 3.47, .30 * 5.73
        self.assertAlmostEqual(metrics["best_day_usd"], gain)
        self.assertAlmostEqual(metrics["worst_day_usd"], -loss)
        self.assertAlmostEqual(metrics["ex_best_day_usd"], -loss)
        self.assertAlmostEqual(metrics["profit_factor_usd"], gain / loss, places=5)
        self.assertAlmostEqual(metrics["max_stop_budget_pct"], .30 * 3.27 * 100 / (1000 - loss))
        for branch, result in (("pullback", -loss), ("reversal", gain)):
            self.assertEqual(metrics["branches"][branch]["n"], 1)
            self.assertAlmostEqual(metrics["branches"][branch]["net_usd"], result)


if __name__ == "__main__":
    unittest.main()
