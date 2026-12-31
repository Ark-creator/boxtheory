"""Synthetic offline tests for frozen requests and winner-only additions."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_adds_rules import AddBook, POLICIES
from m1_execution_data import DAY, label
from m1_execution_study import QuoteClock
from m1_lab_rules import LabBook, MODELS
from m1_setups import Setup


OPEN = label("2026-12-04") + 9*3600
CASES = {c.name: c for c in POLICIES}
OLD = {c.name: c for c in MODELS}


def plan(bid=100., side=1, period=1):
    return Setup(side, 2., bid-side*3, period=period)


def clock(*quotes):
    """Offsets are milliseconds after OPEN. An omitted ask implies 20 cents."""
    tape = np.array([(OPEN*1000+ms, bid, ask[0] if ask else round(bid+.2, 2))
                     for ms, bid, *ask in quotes],
                    dtype=[("time_msc", "i8"), ("bid", "f8"), ("ask", "f8")])
    return QuoteClock(tape)


def step(book, minute=0, signal=None):
    t = OPEN+minute*60
    start, end = book.clock.ms.searchsorted([t*1000, (t+60)*1000])
    tape = book.clock.tape[start:end]
    q = 0 if tape["time_msc"][0] < (t+10)*1000 else None
    book.step(t, tape["bid"], tape["ask"], signal, float(tape["bid"][0]), attempt=q)


def order(*quotes, side=1, **timing):
    book = AddBook(CASES["L21"], clock=clock(*quotes), **timing)
    step(book, signal=plan(quotes[0][1], side))
    return book


class RequestTiming(unittest.TestCase):
    def test_no_delays_without_recorded_quotes(self):
        for opts in (dict(transport=250),dict(pre=150)):
            with self.assertRaisesRegex(ValueError,"recorded quotes"):
                AddBook(CASES["L21"],**opts)

    def test_preflight_checks_both_prices_at_send_even_on_exact_timestamp(self):
        for changed in ((250, 100., 100.21), (250, 99.99, 100.20)):
            with self.subTest(quote=changed):
                b = order((100, 100.), changed, (251, 100.), pre=150, transport=250)
                self.assertEqual(b.requests[0]["status"], "quote_changed")
                self.assertIsNone(b.requests[0]["fill"])
                self.assertEqual((b.entries, b.peak_open, b.balance), (0, 0, 1000.))
                self.assertFalse(b.active or b.ledger)

    def test_asof_fill_uses_last_known_price_and_keeps_request_unchanged(self):
        for side in (1, -1):
            with self.subTest(side=side):
                prices = [(100, 100.), (251, 100.+side*.2), (500, 100.+side*.8)]
                # Change only a later quote. Neither value should reach the fill.
                for future in (100., 100.+side*1.2):
                    b = order(*prices, (501, future), side=side, pre=150, transport=250)
                    p, r = b.active[0], b.requests[0]
                    self.assertEqual((r["decision_ms"], r["send_ms"], r["arrival_ms"]),
                                     (100, 250, 500))
                    self.assertEqual((r["status"], p.entry_ms), ("filled", 500))
                    self.assertAlmostEqual(r["quote"], 100.20 if side == 1 else 100.)
                    self.assertAlmostEqual(r["transit_move"], .80)
                    self.assertAlmostEqual(p.entry, r["quote"]+side*.90)
                    self.assertAlmostEqual(p.stop, 100.-side*3.)
                    self.assertAlmostEqual(p.target, 113. if side == 1 else 88.)
                    self.assertEqual(p.lots, 1.44 if side == 1 else 1.52)
                    self.assertEqual((p.stop, p.target, p.lots), (r["stop"], r["target"], r["lots"]))
                    self.assertLessEqual(r["planned_pct"], .5)
                    self.assertGreater(r["fill_stop_pct"], .5)
                    self.assertAlmostEqual(r["fill_stop_pct"]-r["planned_pct"], .8*p.lots/10.)

    def test_fill_between_quotes_and_post_fill_stop_exceeds_planned_risk(self):
        b = order((30, 100.), (200, 100.8), (281, 97.), transport=250)
        r, trade = b.requests[0], b.ledger[0]
        self.assertEqual((r["arrival_ms"], trade["entry_ms"], trade["reason"]), (280, 280, "stop"))
        self.assertAlmostEqual(trade["entry"], 101.1)
        self.assertAlmostEqual(trade["realized_pct"], -r["fill_stop_pct"])
        self.assertLess(trade["realized_pct"], -.5)
        self.assertAlmostEqual(b.balance, 1000.+trade["usd"])

    def test_preflight_age_and_ten_second_dispatch_boundary(self):
        for first, pre, expected in ((100, 5899, "filled"), (100, 5900, "late"),
                                     (9900, 99, "filled"), (9900, 100, "late")):
            with self.subTest(first=first, pre=pre):
                b = order((first, 100.), pre=pre)
                self.assertEqual(b.requests[0]["status"], expected)
                self.assertEqual(b.entries, int(expected == "filled"))
        expired = order((10000, 100.))
        self.assertFalse(expired.requests or expired.active)
        self.assertEqual(expired.trace[0]["decision"], "expired")

    def test_dispatch_before_ten_seconds_can_fill_after_ten(self):
        b = order((9900, 100.), (10200, 100.25), pre=99, transport=250)
        self.assertEqual(b.requests[0]["status"], "filled")
        self.assertEqual(b.trace[0]["decision_ms"], 9900)
        self.assertEqual(b.active[0].entry_ms, 10249)
        self.assertAlmostEqual(b.active[0].entry, 100.55)

    def test_cross_minute_or_negative_delay_fails_closed(self):
        for kwargs in ({"transport": -1}, {"pre": -1}, {"transport": 59900}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                order((100, 100.), **kwargs)

    def test_reject_invalid_bracket_or_insufficient_margin_at_arrival(self):
        for start, change, status in (
            (100., (250, 97.19), "arrival_bracket"),
            (100., (250, 112.89), "arrival_bracket"),
            (346980., (250, 346980., 346980.30), "arrival_margin"),
        ):
            with self.subTest(change=change):
                b = order((0, start), change, transport=250)
                self.assertEqual(b.requests[0]["status"], status)
                self.assertIsNone(b.requests[0]["fill"])
                self.assertEqual((b.entries, b.balance, b.peak_open), (0, 1000., 0))

    def test_prior_position_stops_in_transit_without_canceling_sent_add(self):
        # The dip hits both stop levels, but only the first ticket exists then.
        c = clock((0, 100.), (60000, 102.), (60100, 96.8), (60200, 102.1))
        b = AddBook(CASES["L21"], clock=c, transport=250)
        step(b, 0, plan())
        step(b, 1, plan(102.))
        self.assertEqual((b.entries, b.losses, b.peak_open), (2, 1, 1))
        self.assertEqual([r["status"] for r in b.requests], ["filled", "filled"])
        self.assertEqual(b.ledger[0]["reason"], "stop")
        self.assertAlmostEqual(b.ledger[0]["exit"], 96.70)
        self.assertEqual(len(b.active), 1)
        p = b.active[0]
        self.assertTrue(p.added)
        self.assertEqual(p.basis, 1000.)
        self.assertLess(b.balance, p.basis)
        self.assertAlmostEqual(p.entry, 102.4)
        self.assertAlmostEqual(p.combined, b.requests[-1]["planned_pct"])

    def test_opening_exit_blocks_same_minute_and_day_limits_reset(self):
        c = clock((0, 100.), (60000, 96.), (3*DAY*1000, 100.))
        b = AddBook(CASES["L21"], clock=c, transport=250)
        step(b, 0, plan())
        b.losses = 2
        step(b, 1, plan(96.))
        self.assertEqual((len(b.requests), len(b.ledger), b.losses), (1, 1, 3))
        self.assertFalse(b.active)
        step(b, 3*DAY//60, plan())
        self.assertEqual((b.entries, b.losses, len(b.requests)), (1, 0, 2))

    def test_zero_latency_matches_original_tick_ledger(self):
        c = clock((75, 100.), (60015, 102.), (120020, 104.), (120080, 96.))
        for name in ("E06", "L19", "L20", "L21"):
            with self.subTest(case=name):
                old = LabBook(OLD[name], clock=c, hot={OPEN})
                new = AddBook(CASES[name], clock=c, hot={OPEN})
                for book in (old, new):
                    step(book, 0, plan())
                    step(book, 1, plan(102.))
                    step(book, 2)
                self.assertTrue(old.ledger)
                self.assertEqual(new.ledger, old.ledger)
                self.assertAlmostEqual(new.drawdown, old.drawdown)
                self.assertAlmostEqual(new.peak_usage, old.peak_usage)
                self.assertEqual(new.balance, old.balance)


def candle(book, minute, bid, period=1):
    book.step(OPEN+60*minute, bid, bid+.20, plan(bid, period=period), bid, low=bid, high=bid)
    return book.audit[-1]["decision"]


class Additions(unittest.TestCase):
    def test_caps_do_not_change_daily_limit(self):
        for name, cap in (("A01", 2), ("A02", 3), ("A03", 4)):
            b = AddBook(CASES[name])
            for i in range(cap):
                self.assertEqual(candle(b, i, 100.+2*i), "opened")
            self.assertEqual(candle(b, cap, 100.+2*cap), "ticket_cap")
            self.assertEqual((b.entries, b.peak_open, b.daily_limit), (cap, cap, 10))

    def test_interval_and_source_apply_only_to_additions(self):
        for name, interval in (("A04", 3), ("A05", 5), ("A10", 5)):
            b = AddBook(CASES[name])
            self.assertEqual(candle(b, 0, 100.), "opened")
            self.assertEqual(candle(b, interval-1, 102.), "spacing_add")
            self.assertEqual(candle(b, interval, 102.), "opened")
        for name, blocked, ok in (("A08", 1, 100), ("A09", 100, 1)):
            b = AddBook(CASES[name])
            self.assertEqual(candle(b, 0, 100., blocked), "opened")
            self.assertEqual(candle(b, 1, 102., blocked), "source")
            self.assertEqual(candle(b, 2, 102., ok), "opened")

    def test_every_ticket_must_pass_escalating_thresholds(self):
        for name, acceptable in (("A06", 104.21), ("A07", 105.94)):
            b = AddBook(CASES[name])
            candle(b, 0, 100.)
            self.assertEqual(candle(b, 1, 102.), "opened")
            self.assertEqual(candle(b, 2, acceptable-.01), "deeper_threshold")
            self.assertEqual(candle(b, 3, acceptable), "opened")


if __name__ == "__main__":
    unittest.main()
