"""Small artificial price paths for Round 19 exit comparisons."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_trailing import EXITS, run, paired, signals
from test_m1_managed import replay, BUY, SELL


def path(mode, bars, plan=BUY, ordered=False):
    def bridge(m, plans, rules, a, b, *, ledger, **options):
        r, entries = run(m, plans, a, b, mode, **options)
        ledger.extend(entries.values())
        if mode == "fixed" and not ordered:
            # The test fixture uses .20 spread, use .22 for the fixed paired check below.
            _, standard = run(m, plans, a, b, mode)
            paired(m, a, b, standard, "fixed")
        return r
    result, (ticket,) = replay(bars, {1: plan}, ordered=ordered, engine=bridge)
    return result, ticket


class TrailingTest(unittest.TestCase):
    def test_thresholds_never_replace_baseline(self):
        base = SimpleNamespace(atr=1)
        extra = SimpleNamespace(atr=5)
        engine = SimpleNamespace(base={1: base}, extra={1: extra, 2: extra})
        self.assertEqual(signals(engine, 6), engine.base)
        self.assertEqual(signals(engine, 5), {1: base, 2: extra})

    def test_same_fill_size_and_initial_bracket_different_exits(self):
        bars = [(100,), (101, 100), (104, 108)]
        for ordered in (False, True):
            tickets = [path(mode, bars, ordered=ordered)[1] for mode in EXITS]
            for key in ("entry", "opened", "lots", "original_sl", "tp"):
                self.assertEqual(len({r[key] for r in tickets}), 1)
            self.assertEqual([r["reason"] for r in tickets], ["target", "stop", "target"])
            self.assertLess(tickets[1]["usd"], tickets[0]["usd"])

    def test_delayed_waits_for_initial_risk_net_of_costs(self):
        # BUY at 100.30 with 97 stop, exit reserve .17 per ounce.
        # Initial planned loss 3.47. Bid 103.94 yields exactly 3.47 net.
        below, t = path("delayed", [(100,), (103.93, 96)])
        self.assertEqual(below["updates"], 0)
        self.assertLess(t["usd"], 0)
        met, t = path("delayed", [(100,), (103.94, 96)])
        self.assertEqual(met["updates"], 1)
        self.assertGreater(t["usd"], 0)

    def test_delayed_sell_and_gap(self):
        for ordered in (False, True):
            r, t = path("delayed", [(100,), (96,), (104,)], plan=SELL, ordered=ordered)
            self.assertLess(t["sl"], t["entry"])
            self.assertEqual(r["trailing_losses"], 1)
            self.assertLess(t["usd"], 0)

    def test_extremes_do_not_activate_a_retroactive_stop(self):
        for mode in EXITS:
            r, t = path(mode, [(100, 105, 96)])
            self.assertEqual(r["updates"], 0)
            self.assertEqual(t["sl"], t["original_sl"])

    def test_earlier_trailing_exit_does_not_change_frozen_volume(self):
        def bridge(m, plans, rules, a, b, *, ledger, **ignored):
            _, original = run(m, plans, a, b, "fixed")
            r, rows = paired(m, a, b, original, "immediate")
            self.assertEqual(r["targets_cut"], 1)
            for t, trade in rows.items():
                self.assertEqual(trade["lots"], original[t]["lots"])
                self.assertLess(trade["closed"], original[t]["closed"])
            ledger.extend(rows.values())
            return r
        replay([(100,), (101, 100), (104, 108)], engine=bridge)


if __name__ == "__main__":
    unittest.main()
