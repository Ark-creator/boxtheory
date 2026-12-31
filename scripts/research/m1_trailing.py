"""Offline comparison of fixed and trailing exits at Round 19 sizing."""
import csv
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_evidence import (ROOT, STUDY, START, DEC, TICK_START, END, TRANSFER_START,
                         TRANSFER_END, TRANSFER_SPREAD, extension, load_inputs,
                         load_transfer, Research, Refine, Features, encode)
from m1_frequency import FrequencyBook, RULES, EPS
from m1_managed import ManagedBook, Ticket
from m1_sizing import replay

DOC = ROOT / "docs/research/m1-trailing-2026-12-26"
EXITS = ("fixed", "immediate", "delayed")
STEPS = (None, 6, 5, 4, 3)


def signals(engine, minimum):
    if minimum is None:
        return engine.base
    return {i: p for i, p in engine.extra.items() if p.atr >= minimum} | engine.base


class ExitBook(ManagedBook):
    """Leave entry, stop placement, sizing, daily limits and exits on the parent."""
    def __init__(self, mode, cost=1):
        if mode not in EXITS:
            raise ValueError(mode)
        super().__init__(RULES, 2, cost, 1000., .10, 500, mode != "fixed", False)
        self.mode = mode

    def manage(self, minute, bid, ask):
        if self.mode == "fixed":
            return
        # Reuse only the previous experiment's ratchet, never its sizing or caps.
        if self.mode == "immediate":
            return FrequencyBook.manage(self, minute, bid, ask)
        positions = self.active
        reserve = self.slip + self.fee
        # Require one planned loss in net open profit to start, ticket by ticket.
        # After activation the original monotonic stop remains in force.
        self.active = [p for p in positions if p.stop != p.original_sl or
                       p.side * ((bid if p.side == 1 else ask) - p.entry) - reserve
                       >= p.risk + reserve - EPS]
        try:
            FrequencyBook.manage(self, minute, bid, ask)
        finally:
            self.active = positions


class MatchedBook(ExitBook):
    """Diagnostic only. Every ticket comes directly from the fixed-exit ledger."""
    def enter(self, minute, plan, close, bid, ask):
        self.through(self.attempt)
        if minute != plan["opened"] or len(self.active) >= self.slots:
            raise ValueError("Inconsistent diagnostic entry")
        s = plan["side"]
        entry = ask if s == 1 else bid
        if abs(entry + s * self.slip - plan["entry"]) > EPS:
            raise ValueError("Cannot reproduce the original fill")
        stop = plan["original_sl"]
        lots = plan["lots"]
        p = Ticket(s, plan["entry"], stop, plan["tp"], minute, plan["added"],
                   stop, lots, lots, entry / self.leverage)
        p.period = plan["period"]
        self.active.append(p)
        self.last_entry = minute
        self.entries += 1
        self.mark(self.equity(bid, ask))


def run(m, plans, a, b, mode, *, cost=1, spread=.22, ticks=None, delay=0, matched=False):
    if matched and (ticks is not None or cost != 1 or spread != .22 or delay):
        raise ValueError("Paired analysis uses original M1 fills only")
    book = (MatchedBook if matched else ExitBook)(mode, cost)
    result = replay(book, m, plans, a, b, spread=spread, ticks=ticks, delay=delay)
    result.pop("branches")
    if matched:
        result.pop("max_stop_budget_pct")
    elif result["max_stop_budget_pct"] > .10 + EPS:
        raise ValueError("Risk budget exceeded")
    ledger = book.ledger
    n = len(ledger)
    if abs(sum(t["usd"] for t in ledger) - result["net_usd"]) > 1e-5:
        raise ValueError("Profit reconciliation failed")
    moved = [t for t in ledger if t["original_sl"] != t["sl"]]
    exits = [t for t in moved if t["reason"] in ("stop", "tie_stop")]
    for t in moved:
        if t["side"] * (t["sl"] - t["entry"]) < book.slip + book.fee + .01 - EPS:
            raise ValueError("Trailing order did not lock modeled net profit")
    # Ordered quotes can have a different spread at each fill. Do not report
    # a synthetic fixed-spread cost estimate for those cases.
    fees = None if ticks is not None else sum(t["lots"] for t in ledger) * (spread + .27 * cost)
    result.update(mode=mode, matched=matched, per_day=round(n / result["days"], 5),
                  modeled_cost_usd=None if fees is None else round(fees, 6),
                  updates=book.trail_updates, tightened=len(moved), trailing_exits=len(exits),
                  trailing_losses=sum(t["usd"] < 0 for t in exits),
                  win_pct=round(100 * result["wins"] / n, 4) if n else None)
    return result, {t["opened"]: t for t in ledger}


def paired(m, a, b, original, mode):
    plans = {int(np.searchsorted(m["time"], t)): row for t, row in original.items()}
    r, rows = run(m, plans, a, b, mode, matched=True)
    if original.keys() != rows.keys() or (mode == "fixed" and rows != original):
        raise ValueError("Paired tickets differ from originals")
    for t, row in rows.items():
        if (row["closed"] > original[t]["closed"] or
            any(original[t][k] != row[k] for k in ("side", "entry", "original_sl", "tp", "lots"))):
            raise ValueError("Paired replay changed opening conditions or extended a ticket")
    deltas = [rows[t]["usd"] - tick["usd"] for t, tick in original.items()]
    r.update(improved=sum(v > EPS for v in deltas), worse=sum(v < -EPS for v in deltas),
             unchanged=sum(abs(v) <= EPS for v in deltas),
             saved_usd=round(sum(max(v, 0) for v in deltas), 6),
             given_up_usd=round(sum(max(-v, 0) for v in deltas), 6),
             recovered=sum(old["usd"] < 0 < rows[t]["usd"] for t, old in original.items()),
             targets_cut=sum(old["reason"] == "target" and rows[t]["reason"] != "target"
                             for t, old in original.items()))
    return r, rows


def summarize(engine, a, b, quotes, other):
    historical = json.loads((STUDY / "validation.json").read_bytes())["results"]["round19"]["groups"]
    cases = [
        ("full", a, b, {}),
        ("wide", a, b, dict(spread=.32)),
        ("stress", a, b, dict(cost=2)),
        ("feb_aug", a, START, {}),
        ("sep_nov", START, DEC, {}),
        ("dec", DEC, b, {}),
        ("ticks", TICK_START, END, dict(ticks=quotes)),
        ("delay", TICK_START, END, dict(ticks=quotes, delay=1)),
        ("transfer", TRANSFER_START, TRANSFER_END, dict(spread=TRANSFER_SPREAD)),
    ]
    controls = dict(full=("full","base"), wide=("full","wide"), stress=("full","stress"),
                    feb_aug=("earlier","base"), sep_nov=("development","base"),
                    ticks=("ticks","base"), delay=("ticks","delay"), transfer=("transfer","base"))
    baseline, entries = run(engine.f.m, engine.base, a, b, "fixed")
    paired_results, matched_rows = {}, {}
    for mode in EXITS:
        r, rows = paired(engine.f.m, a, b, entries, mode)
        paired_results[mode], matched_rows[mode] = r, rows
        print("paired", mode, r["closed"], r["net_usd"], r["equity_drawdown_pct"], flush=True)
    results, trades = {}, {}
    primary = {int(engine.f.m["time"][i]) for i in engine.base}
    for minimum in STEPS:
        plans = signals(engine, minimum)
        extras = signals(other, minimum)
        for mode in EXITS:
            name = ("original" if minimum is None else "atr" + str(minimum)) + "_" + mode
            group = results[name] = {}
            for key, start, end, args in cases:
                m, stream = (other.f.m, extras) if key == "transfer" else (engine.f.m, plans)
                r, rows = run(m, stream, start, end, mode, **args)
                if r["closed"] != len(rows):
                    raise ValueError("Duplicate entry minute")
                if name == "original_fixed" and key in controls:
                    period, setting = controls[key]
                    old = historical[period][setting]
                    if any(value != old[k] for k, value in r.items() if k in old):
                        raise ValueError("Baseline changed in " + key)
                if key == "full":
                    trades[name] = rows
                    r["added_setups"] = sum(t not in primary for t in rows)
                    r["extra_vs_baseline"] = len(rows.keys() - entries.keys())
                    r["omitted_vs_baseline"] = len(entries.keys() - rows.keys())
                    r["extra_net_usd"] = round(sum(t["usd"] for k,t in rows.items() if k not in entries), 6)
                group[key] = r
            current = group["full"]
            passed = (current["net_usd"] > baseline["net_usd"] and
                      current["equity_drawdown_pct"] <= baseline["equity_drawdown_pct"] and
                      all(row["net_usd"] > 0 for row in group.values()))
            current["passed"] = passed
            print(name, current["closed"], current["net_usd"], current["equity_drawdown_pct"],
                  group["stress"]["net_usd"], group["ticks"]["net_usd"], passed, flush=True)
    return paired_results, matched_rows, results, trades, primary


def stamp(t):
    # Decode a raw broker calendar label without applying a PC timezone adjustment.
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d %H:%M")


def write_csv(name, rows):
    with (DOC / name).open("w", encoding="utf-8", newline="") as f:
        out = csv.DictWriter(f, fieldnames=list(rows[0]))
        out.writeheader()
        out.writerows(rows)


def export(pairs, paired_rows, results, trades, primary):
    comparison, tickets, matched = [], [], []
    for name, groups in results.items():
        for condition, r in groups.items():
            metrics = ("days", "closed", "per_day", "net_usd", "balance", "equity_drawdown_pct",
                       "win_pct", "modeled_cost_usd", "profit_factor_usd", "tightened", "trailing_exits",
                       "trailing_losses", "added_setups", "extra_vs_baseline", "omitted_vs_baseline", "passed")
            comparison.append(dict(strategy=name, scenario=condition, **{k:r.get(k) for k in metrics}))
        for t, row in sorted(trades[name].items()):
            tickets.append(dict(strategy=name, signal="round19" if t in primary else "local15",
                                opened=stamp(t), closed=stamp(row["closed"]), side=row["side"],
                                **{k: round(row[k], 8) for k in ("lots","entry","original_sl","sl","tp","exit","usd")},
                                reason=row["reason"]))
    for t, row in sorted(paired_rows["fixed"].items()):
        record = dict(opened=stamp(t), side=row["side"], entry=round(row["entry"], 8),
                      lots=row["lots"], original_sl=row["original_sl"], tp=row["tp"])
        for mode in EXITS:
            ticket = paired_rows[mode][t]
            for k in ("closed","reason","exit","sl","usd"):
                val = ticket[k]
                record[mode+"_"+k] = stamp(val) if k == "closed" else val if k == "reason" else round(val, 8)
        matched.append(record)
    write_csv("comparison.csv", comparison)
    write_csv("matched.csv", matched)
    write_csv("trades.csv", tickets)
    checksums = {f:hashlib.sha256((DOC/f).read_bytes()).hexdigest()
                 for f in ("PLAN.md", "comparison.csv", "matched.csv", "trades.csv")}
    (DOC / "validation.json").write_bytes(encode(dict(hashes=checksums, matched=pairs, results=results)))


if __name__ == "__main__":
    engine, _, a, b = extension()
    _, quotes, _ = load_inputs()
    alternate, _ = load_transfer()
    export(*summarize(engine, a, b, quotes, Research(Refine(Features(alternate)))))
