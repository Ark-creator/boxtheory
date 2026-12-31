"""Synthetic, offline checks for the short-window M1 management variants."""
import sys
import unittest
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_short_rules import BY_CODE, ShortBook
from test_m1_adds_rules import CASES, OPEN, candle, clock, plan, step


# OPEN is Friday morning on the broker clock.
THURSDAY, MONDAY = -1440, 3*1440


def account(code, *, strong=(), hot=(), **options):
    def times(minutes):
        return {OPEN + 60*i for i in minutes}
    return ShortBook(CASES["L21"], BY_CODE[code], times(hot), times(strong),
                     lambda _: 1., **options)


def bar(b, minute, bid, signal=None):
    b.step(OPEN+60*minute, bid, round(bid+.20, 2), signal, bid, low=bid, high=bid)


class Sizing(unittest.TestCase):
    def test_normal_strong_and_reduced_tiers(self):
        for code, normal, lots, after in (
            ("S01", 2., 5.76, (2., 2.)), ("S02", 2., 5.76, (.75, .5)),
            ("S03", 1., 2.88, (.75, .5)), ("S04", 1.5, 4.32, (.75, .5)),
        ):
            with self.subTest(code=code):
                b = account(code, strong=(2,))
                candle(b, 0, 100.)
                self.assertEqual((b.active[0].tier, b.active[0].lots), (normal, lots))
                self.assertEqual(b.budget(OPEN+120), 2.)
                bar(b, 1, 97.)
                self.assertEqual(b.budget(OPEN+120), after[0])
                b.streak = 2
                self.assertEqual(b.budget(OPEN+120), after[1])

    def test_streak_reset_only_for_s05(self):
        for code, expected in (("S03", .75), ("S05", 2.)):
            b = account(code, strong=(MONDAY,))
            candle(b, 0, 100.)
            bar(b, 1, 97.)
            self.assertEqual((b.losses, b.streak), (1, 1))
            last = b.balance
            candle(b, MONDAY, 100.)
            self.assertEqual((b.losses, b.opening, b.active[0].tier), (0, last, expected))
            bar(b, MONDAY+1, 114.)
            self.assertEqual(b.streak, 0)

    def test_combined_and_daily_caps_do_not_resize_the_next_ticket(self):
        b = account("S04")
        self.assertEqual(candle(b, 0, 100.), "opened")
        self.assertEqual(candle(b, 1, 102.), "opened")
        self.assertAlmostEqual(b.active[-1].book_pct, 2.99808)
        self.assertEqual(candle(b, 2, 104.), "combined")
        self.assertEqual((b.entries, len(b.active)), (2, 2))
        b = account("S01")
        candle(b, 0, 100.)
        bar(b, 1, 97.)
        self.assertEqual(candle(b, 2, 100.), "day_floor")
        self.assertEqual(b.entries, 1)
        self.assertEqual(candle(b, MONDAY, 100.), "opened")


class FlatPauses(unittest.TestCase):
    def test_gain_is_assessed_only_after_all_positions_close(self):
        for finish, paused in ((98., False), (115., True)):
            b = account("S06")
            candle(b, 0, 100.)
            candle(b, 1, 102.)
            # First position expires at a profit, second remains open.
            bar(b, 60, 105.)
            self.assertGreater(b.balance, 1010.)
            self.assertFalse(b.day_pause)
            self.assertEqual(len(b.active), 1)
            bar(b, 61, finish)
            self.assertFalse(b.active)
            self.assertEqual(b.day_pause, paused)
            self.assertEqual(candle(b, 62, 100.), "paused" if paused else "opened")
            if paused:
                self.assertEqual(candle(b, MONDAY, 100.), "opened")
                self.assertFalse(b.day_pause)

    def test_daily_gain_below_trigger_does_not_pause(self):
        b = account("S06")
        candle(b, 0, 100.)
        bar(b, 60, 103.90)
        self.assertTrue(1000. < b.balance < 1010.)
        self.assertEqual(candle(b, 61, 100.), "opened")

    def test_week_gain_carries_over_friday_and_resets_monday(self):
        for code in ("S07", "S08"):
            b = account(code)
            candle(b, THURSDAY, 100.)
            bar(b, THURSDAY+1, 114.)
            self.assertTrue(b.week_pause)
            self.assertEqual(candle(b, 0, 100.), "paused")
            self.assertEqual(b.week_open, 1000.)
            friday = b.balance
            self.assertEqual(candle(b, MONDAY, 100.), "opened")
            self.assertEqual(b.week_open, friday)
            self.assertFalse(b.week_pause)

    def test_only_s08_pauses_on_two_percent_weekly_loss(self):
        for code, decision in (("S07", "opened"), ("S08", "paused")):
            b = account(code)
            candle(b, THURSDAY, 100.)
            bar(b, THURSDAY+1, 93.50)  # Gap below stop. Realized loss slightly exceeds 2%.
            self.assertLess(b.balance, 980.)
            self.assertEqual(candle(b, 0, 100.), decision)
            if code == "S08":
                self.assertEqual(candle(b, MONDAY, 100.), "opened")
                self.assertEqual(b.active[0].tier, .75)

    def test_shadow_cannot_request_an_order_during_pause(self):
        b = account("S06", clock=clock((0, 100.), (60000, 114.), (120000, 100.)))
        step(b, 0, plan())
        step(b, 1)
        step(b, 2, plan())
        self.assertEqual(b.trace[-1]["decision"], "paused")
        self.assertEqual((len(b.requests), len(b.ledger)), (1, 1))


class Brackets(unittest.TestCase):
    def test_cost_stop_uses_executable_side_at_one_r(self):
        for side in (1, -1):
            for cost in (1, 2):
                with self.subTest(side=side, cost=cost):
                    b = account("S09", cost=cost)
                    bar(b, 0, 100., plan(side=side))
                    p = b.active[0]
                    cutoff = p.entry+side*p.risk-(.20 if side < 0 else 0.)
                    bar(b, 1, round(cutoff-side*.01, 2))
                    self.assertEqual(p.stop, p.original_sl)
                    bar(b, 2, round(cutoff, 2))
                    self.assertAlmostEqual(side*(p.stop-p.entry), .17*cost)
                    bar(b, 3, round(cutoff+side, 2))
                    self.assertEqual(b.trail_updates, 1)
                    bar(b, 4, round(p.stop-(.20 if side < 0 else 0.), 2))
                    self.assertEqual((b.ledger[0]["usd"], b.losses, b.streak), (0., 0, 0))

    def test_cost_stop_waits_for_a_later_minute_and_manages_tickets_individually(self):
        tape = clock((0, 100.), (500, 106.), (60000, 102.), (120000, 104.),
                     (120100, 100.47))
        b = account("S09", clock=tape)
        step(b, 0, plan())
        self.assertEqual(b.trail_updates, 0)
        step(b, 1, plan(102.))
        step(b, 2)
        self.assertEqual((b.trail_updates, b.trailing_exits), (1, 1))
        self.assertEqual(b.ledger[0]["usd"], 0.)
        self.assertEqual(len(b.active), 1)
        self.assertEqual(b.active[0].stop, 99.)

    def test_target_cap_uses_quoted_distance_in_candles_and_tick_preview(self):
        for side, hot, target in ((1, (), 106.60), (-1, (), 94.),
                                  (1, (0,), 107.20), (-1, (0,), 93.40)):
            with self.subTest(side=side, hot=hot):
                a = account("S10", hot=hot)
                bar(a, 0, 100., plan(side=side))
                b = account("S10", hot=hot, clock=clock((0, 100.), (200, 100.4)), wire=250)
                step(b, 0, plan(side=side))
                self.assertAlmostEqual(a.active[0].target, target)
                self.assertAlmostEqual(b.active[0].target, target)
                self.assertEqual(b.requests[0]["target"], target)
                self.assertEqual(a.active[0].lots, b.active[0].lots)
                self.assertNotEqual(a.active[0].entry, b.active[0].entry)

    def test_target_cap_preserves_nearer_obstacle_and_refresh_reprices_only_once(self):
        signal = replace(plan(), obstacle=105.)
        a = account("S10")
        bar(a, 0, 100., signal)
        self.assertAlmostEqual(a.active[0].target, 104.90)
        tape = clock((0, 100.), (100, 100.05), (380, 100.50))
        b = account("S10", pre=150, wire=250, clock=tape)
        step(b, 0, plan())
        self.assertEqual([r["target"] for r in b.requests], [106.60, 106.75])
        self.assertEqual(b.active[0].target, 106.75)
        self.assertTrue(b.active[0].refreshed)


if __name__ == "__main__":
    unittest.main()
