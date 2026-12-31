"""Check 2% ticket sizing on the pinned Round 19 history. No MT5 connection."""
import csv
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_evidence import ROOT, START, END, DAY, TICK_START, extension, load_inputs, encode
from m1_managed import ManagedBook
from m1_sizing import replay
from m1_trailing import stamp
from replay_m1_swing import Rules

DOC = ROOT / "docs/research/m1-risk-2026-12-26"


class RiskBook(ManagedBook):
    def __init__(self, risk, cap, cost):
        super().__init__(Rules(False, cap, 30), 2, cost, 1000., risk, 500, False, False)
        self.drawdown_pair = (self.initial, self.initial)

    def mark(self, values):
        before, peak = self.drawdown, self.peak
        super().mark(values)
        if self.drawdown > before:
            marks = np.atleast_1d(values)
            peaks = np.maximum.accumulate(np.maximum(peak, marks))
            i = int(np.argmax((peaks - marks) / peaks))
            self.drawdown_pair = float(peaks[i]), float(marks[i])

    def enter(self, minute, plan, close, bid, ask):
        basis = min(self.balance, self.equity(bid, ask))
        skipped = super().enter(minute, plan, close, bid, ask)
        if skipped:
            return skipped
        p = self.active[-1]
        p.basis = basis
        p.planned = (p.risk + self.slip + self.fee) * p.lots
        p.combined = sum(t.planned for t in self.active) / basis * 100
        if p.planned > basis * self.risk_pct / 100 + 1e-8:
            raise ValueError("Order exceeds planned risk")

    def finish(self, minute, event):
        p = event[-1]
        super().finish(minute, event)
        t = self.ledger[-1]
        t.update(basis=p.basis, planned=p.planned, combined_pct=p.combined,
                 realized_pct=t["usd"] * 100 / p.basis)


def measure(m, plans, start, end, risk, cap, *, cost=1, spread=.22, ticks=None):
    book = RiskBook(risk, cap, cost)
    r = replay(book, m, plans, start, end, spread=spread, ticks=ticks)
    ledger = sorted(book.ledger, key=lambda t: t["opened"])
    high, low = book.drawdown_pair
    if (abs(r["equity_drawdown_pct"] - (high-low)*100/high) > 1e-6 or
            abs(sum(t["usd"] for t in ledger) - r["net_usd"]) > 1e-5):
        raise ValueError("Drawdown or P&L mismatch")
    r.pop("branches")
    r.update(leverage=book.leverage, drawdown_peak=round(high, 6), drawdown_trough=round(low, 6),
             peak_margin_usage_pct=round(book.peak_usage, 6), margin_skips=book.skips["margin"],
             max_combined_pct=round(max((t["combined_pct"] for t in ledger), default=0.), 6),
             worst_trade_pct=round(min((t["realized_pct"] for t in ledger), default=0.), 6),
             over_budget=sum(-t["realized_pct"] > risk + 1e-8 for t in ledger),
             per_day=round(r["closed"]/r["days"], 5))
    return r, ledger


def write_table(name, records):
    with (DOC/name).open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)


def main():
    model, _, start, end = extension()
    _, ticks, _ = load_inputs()
    saved = json.loads((ROOT / "docs/research/m1-quality-2026-12-26/validation.json").read_bytes())
    plans = model.plans("round19")
    results, table, rows = {}, [], []
    for cap in (2, 3):
        for risk in (.10, 2.):
            key = f"{cap}R_{risk:.2f}pct"
            cases = results[key] = {}
            for name, a, b, opts in [
                ("base", start, end, {}),
                ("stress", start, end, dict(cost=2)),
                ("wide", start, end, dict(spread=.32)),
                ("sep_dec", START, END + DAY, {}),
                ("ticks", TICK_START, END, dict(ticks=ticks)),
            ]:
                result, trades = measure(model.f.m, plans, a, b, risk, cap, **opts)
                cases[name] = result
                if risk == .10 and name in ("base","wide","stress"):
                    original = saved["full"][f"none_{cap}R"][name]
                    if any(original[k] != result[k] for k in
                           ("closed","net_usd","equity_drawdown_pct","month_usd","exits")):
                        raise ValueError("Historical control changed")
                fields = ("risk_pct","reward","days","closed","per_day","net_usd","balance",
                          "equity_drawdown_pct","drawdown_peak","drawdown_trough","worst_trade_pct",
                          "max_combined_pct","over_budget","margin_skips","peak_margin_usage_pct")
                table.append(dict(scenario=name, **{k:result[k] for k in fields}))
                if name == "base":
                    for t in trades:
                        rows.append(dict(setting=key, opened=stamp(t["opened"]), closed=stamp(t["closed"]),
                                         side=t["side"], reason=t["reason"], **{k:round(t[k],8) for k in
                                          ("basis","lots","planned","combined_pct","entry","sl","tp",
                                           "exit","usd","realized_pct")}))
    DOC.mkdir(parents=True, exist_ok=True)
    write_table("comparison.csv", table)
    write_table("trades.csv", rows)
    (DOC/"validation.json").write_bytes(encode(results))


if __name__ == "__main__":
    main()
