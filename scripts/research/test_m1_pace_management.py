"""Synthetic candle and quote tests for S06 management variations P07 to P12."""
import sys
import unittest
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_execution_data import DAY, frames
from m1_pace import PaceBook, engine, prepare
from test_m1_adds_rules import OPEN, candle, clock, plan, step
from test_m1_lab_rules import MONDAY as SYNTHETIC_MONDAY, synthetic
from test_m1_short_rules import MONDAY, bar


MANAGEMENT = tuple(f"P{n:02}" for n in range(7, 13))


class PaceManagement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        study = engine(frames(synthetic(), SYNTHETIC_MONDAY), SYNTHETIC_MONDAY+2*DAY)
        cls.prepared = prepare(study)

    def account(self, code, *, hot=(), strong=(), **options):
        (case, exp, _, _, _), _ = self.prepared[code]
        return PaceBook(code, case, exp, {OPEN+60*t for t in hot},
                        {OPEN+60*t for t in strong}, lambda _: 1., **options)

    def test_management_uses_the_frozen_s06_entry_stream_and_risk_flags(self):
        baseline, signals = self.prepared["S06"]
        self.assertTrue(signals)
        for code in MANAGEMENT:
            args, plans = self.prepared[code]
            self.assertEqual(plans, signals)
            self.assertEqual(args[2:], baseline[2:])
            self.assertEqual(args[1].code, "S06")

    def test_daily_profit_pause_resets_with_compounded_balance(self):
        for code in ("S06", *MANAGEMENT):
            with self.subTest(code=code):
                b = self.account(code)
                candle(b, 0, 100.)
                bar(b, 1, 114.)
                self.assertGreater(b.balance, 1010.)
                self.assertEqual(candle(b, 2, 100.), "paused")
                earned = b.balance
                self.assertEqual(candle(b, MONDAY, 100.), "opened")
                self.assertFalse(b.day_pause)
                self.assertEqual((b.opening, b.active[0].basis), (earned, earned))
                self.assertGreater(b.active[0].lots, b.ledger[0]["lots"])

    def test_p07_expiry_in_candles_and_ordered_quotes(self):
        for code, minutes in (("S06", 60), ("P07", 30)):
            b = self.account(code)
            candle(b, 0, 100.)
            bar(b, minutes-1, 101.)
            self.assertEqual(len(b.active), 1)
            bar(b, minutes, 101.)
            self.assertEqual(b.ledger[0]["reason"], "time")
            self.assertEqual(b.ledger[0]["closed"], OPEN+minutes*60)
            tape = clock((0, 100.), (minutes*60000, 101.), (minutes*60000+10, 95.))
            q = self.account(code, clock=tape)
            step(q, 0, plan())
            step(q, minutes)
            self.assertEqual(q.ledger[0]["reason"], "time")
            self.assertAlmostEqual(q.balance, b.balance)

    def test_p08_target_cap_respects_hot_stop_and_nearer_obstacles(self):
        for side in (1, -1):
            for hot in ((), (0,)):
                b = self.account("P08", hot=hot)
                bar(b, 0, 100., plan(side=side))
                p = b.active[0]
                quote = 100.20 if side > 0 else 100.
                self.assertAlmostEqual(p.target, quote+3*(quote-p.stop))
                q = self.account("P08", hot=hot, clock=clock((0, 100.), (200, 100.40)), wire=250)
                step(q, 0, plan(side=side))
                self.assertEqual(q.requests[0]["target"], p.target)
                self.assertEqual(q.active[0].target, p.target)
            obstacle = 100.+side*5
            b = self.account("P08")
            bar(b, 0, 100., replace(plan(side=side), obstacle=obstacle))
            self.assertAlmostEqual(b.active[0].target, obstacle-side*.10)

    def test_p09_trailing_trigger_uses_executable_price_and_original_risk(self):
        for side in (1, -1):
            b = self.account("P09")
            bar(b, 0, 100., plan(side=side))
            p = b.active[0]
            risk = p.risk
            trigger = p.entry+side*1.5*risk
            spread = .20 if side == -1 else 0.
            bar(b, 1, round(trigger-spread-side*.01, 2))
            self.assertEqual(b.trail_updates, 0)
            bar(b, 2, round(trigger-spread, 2))
            self.assertAlmostEqual(p.stop, trigger-side*2.)
            bar(b, 3, round(trigger-spread+side*.50, 2))
            bar(b, 4, round(trigger-spread, 2))
            self.assertAlmostEqual(p.stop, trigger-side*1.50)
            self.assertEqual((p.risk, b.trail_updates), (risk, 2))
            bar(b, 5, round(p.stop-spread, 2))
            self.assertGreater(b.ledger[0]["usd"], 0.)

    def test_p10_blocks_new_orders_after_a_loss_even_if_another_remains_open(self):
        b = self.account("P10")
        candle(b, 0, 100.)
        candle(b, 1, 102.)
        bar(b, 2, 99.)  # Stop only the second ticket.
        self.assertEqual((b.losses, len(b.active)), (1, 1))
        self.assertTrue(b.day_pause)
        self.assertEqual(candle(b, 3, 103.), "paused")
        bar(b, 60, 101.)
        self.assertFalse(b.active)
        self.assertEqual(candle(b, 61, 100.), "paused")
        self.assertEqual(candle(b, MONDAY, 100.), "opened")

    def test_p10_shadow_prevents_a_request_after_a_closed_loss(self):
        for code, count in (("S06", 2), ("P10", 1)):
            tape = clock((0, 100.), (60000, 97.), (120000, 100.))
            b = self.account(code, clock=tape, pre=150, wire=250)
            step(b, 0, plan())
            step(b, 1)
            step(b, 2, plan())
            self.assertEqual(len(b.requests), count)
            if code == "P10":
                self.assertEqual(b.trace[-1]["decision"], "paused")

    def test_p11_resets_p12_caps_streak_only_at_new_broker_day(self):
        for code, carried, next_tier in (("S06", 2, .50), ("P11", 0, 2.), ("P12", 1, .75)):
            with self.subTest(code=code):
                b = self.account(code, strong=(MONDAY,))
                candle(b, 0, 100.)
                bar(b, 1, 97.)
                candle(b, 2, 100.)
                self.assertEqual(b.active[0].tier, .75)
                bar(b, 3, 97.)
                self.assertEqual((b.streak, b.budget(OPEN+240)), (2, .5))
                balance = b.balance
                self.assertLess(balance, 1000.)
                self.assertEqual(candle(b, MONDAY, 100.), "opened")
                p = b.active[0]
                self.assertEqual((b.opening, p.basis), (balance, balance))
                self.assertEqual((b.losses, p.streak, p.tier), (0, carried, next_tier))
                bar(b, MONDAY+1, 114.)
                self.assertEqual(b.streak, 0)


if __name__ == "__main__":
    unittest.main()
