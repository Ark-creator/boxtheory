"""Run pre-specified, MT5-only XAUUSD-STDc execution tests. No trade API calls."""
import argparse
import json
import sys
from collections import Counter
from dataclasses import replace
from functools import partial
from pathlib import Path
from tempfile import mkdtemp

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_m1_history import require
from m1_execution_data import (DOC, ROOT, DAY, END, TICK_START, FINAL, EXT_START, EXT_END,
                               history, demo, label)
from m1_momentum import (Momentum, MomentumBook, breakouts, engine, run, stamp, write, EPS)
from m1_target_windows import check_windows
from m1_passive import prepare, fill
from m1_managed import ManagedBook
from replay_m1_swing import Rules, prices

CASES = [Momentum("Trial07"), Momentum("Momentum09", momentum=3, add_r=.5)]
CASES.extend(replace(CASES[1], name=f"E{i:02d}") for i in range(1, 11))
TICK_ONLY = {"E02", "E03", "E04", "E05", "E10"}
DELAYS = (0, 250, 500, 1000)


def retest(study, impulses):
    """Re-evaluate trend, swing, ATR and obstacles after the retest candle closes."""
    f = study.f
    side, level = np.zeros(len(f.i), int), np.zeros(len(f.i))
    for i, impulse in impulses.items():
        j = i+1
        if j not in study.idx or f.m["time"][j]-f.m["time"][i] != 60:
            continue
        x, s = study.idx[j], impulse.side
        extreme = f.lo[x] if s > 0 else f.hi[x]
        if (f.trend[x] == s and abs(extreme-impulse.level) <= .25*f.atr[x]+EPS
                and s*(f.c[x]-impulse.level) > 0):
            side[x], level[x] = s, impulse.level
    return f.build(side, level, period=1)


def selections(study):
    impulses = breakouts(study, 3)
    usual = impulses | study.base
    after = retest(study, impulses) | study.base
    m = study.f.m
    hours = m["time"]//3600 % 24
    plans = {c.name:usual for c in CASES}
    plans.update(Trial07=study.base, E01=after, E10=after,
                 E08={i:p for i,p in usual.items() if hours[i] < 14},
                 E09={i:p for i,p in usual.items() if hours[i] >= 14})
    hot = {int(m["time"][i]) for i,p in (usual | after).items()
           if m["high"][i-1] - m["low"][i-1] + EPS >= 1.5*p.atr}
    return plans, hot


class QuoteClock:
    def __init__(self, tape):
        self.tape = tape
        self.ms = np.ascontiguousarray(tape["time_msc"])
        self.medians = {}

    def minute(self, t):
        start, end = np.searchsorted(self.ms, [t*1000, (t+60)*1000])
        return self.ms[start:end]

    def spread_cap(self, t):
        if t not in self.medians:
            i, j = np.searchsorted(self.ms, [(t-60)*1000, t*1000])
            require(j > i, "Missing previous-minute spread")
            self.medians[t] = float(np.median(self.tape["ask"][i:j]-self.tape["bid"][i:j]))
        return self.medians[t]


class ExecutionBook(MomentumBook):
    def __init__(self, case, cost=1, proxy=None, *, clock=None, hot=()):
        super().__init__(case, cost, proxy)
        self.code, self.clock, self.hot = case.name, clock, hot
        self.trail = self.code == "E07"
        self.trace = []

    def manage(self, minute, bid, ask):
        # GroupBook overrides this hook for portfolio exits. E07 manages
        # individual stops instead. Keep the unchanged controls untouched.
        if self.trail:
            return ManagedBook.manage(self, minute, bid, ask)
        return super().manage(minute, bid, ask)

    def enter(self, minute, plan, close, bid, ask):
        if self.order is None:
            reason = super().enter(minute, plan, close, bid, ask)
        else:
            reason = fill(self, minute, plan, close, bid, ask, self.order)
        if not reason:
            p = self.active[-1]
            p.limit = self.order is not None
            p.entry_ms = self.trace[-1]["decision_ms"] if self.clock else None
        return reason

    def finish(self, minute, event):
        p = event[-1]
        super().finish(minute, event)
        t = self.ledger[-1]
        t.update(passive=p.limit, entry_ms=p.entry_ms)
        if p.limit:
            t["friction"] -= self.slip * p.lots
        # ManagedBook records any earlier partial proceeds in the same ticket.
        require(abs((p.side*(t["exit"]-p.entry)-self.fee)*p.lots+t["partial_usd"]-t["usd"]) < 1e-7,
                "Exit or fee discrepancy")

    def select(self, minute, plan, close, bid, ask, times, first):
        if first is None:
            return None, "expired"
        if not self.active and (self.code == "E03" or self.code == "E02" and plan.period == 1):
            q, self.order, status = prepare(self, minute, plan, close, bid, ask, times, first)
            return q, status
        dynamic = self.code in ("E04","E10")
        retry = self.code in ("E05","E10") and not self.active
        if not dynamic and not retry:
            return first, "first"
        cap = self.clock.spread_cap(minute) if dynamic else float("inf")
        # Keep active-ticket checks at the original decision. A retry can only
        # change the price filter while flat, never a rejected portfolio check.
        end = times.searchsorted((minute+10)*1000) if retry else first+1
        for q in range(first, end):
            if ask[q] - bid[q] > cap + EPS:
                continue
            if retry and isinstance(prices(plan, close, bid[q], ask[q], self.rules.reward), str):
                continue
            return q, "first" if q == first else "retry"
        return None, "no_valid_quote" if retry else "dynamic_spread"

    def step(self, minute, bid, ask, plan, close, *, low=None, high=None, attempt=0):
        self.order = None
        if plan and self.code in ("E06","E10"):
            high_range = minute in self.hot
            self.rules = Rules(False, 3 if high_range else self.case.cap, self.case.minutes)
            if high_range:
                plan = replace(plan, stop=plan.stop-plan.side*.15*plan.atr)
        observe = plan is not None and self.clock is not None
        if observe:
            times = self.clock.minute(minute)
            require(len(times) == len(bid) and len(times), "Quote boundaries")
            first = attempt
            attempt, gate = self.select(minute, plan, close, bid, ask, times, first)
            def offset(q):
                return int(times[q])-minute*1000 if q is not None else None
            # A request frozen at the first quote can arrive after the entry
            # window. The delayed book separately verifies the dispatch time.
            decision = first if gate=="frozen" else attempt
            if attempt is not None:
                require(first <= attempt and offset(decision)<10000, "Invalid decision time")
            bracket = (prices(plan, close, bid[first], ask[first], self.rules.reward)
                       if first is not None else "expired")
            self.trace.append(dict(minute=stamp(minute), side=plan.side, period=plan.period,
                                   first_ms=offset(first), decision_ms=offset(decision), gate=gate,
                                   first_bracket=bracket if isinstance(bracket,str) else "passed"))
            prior = len(self.audit)
        super().step(minute, bid, ask, plan, close, low=low, high=high, attempt=attempt)
        if observe:
            require(len(self.audit)-prior == int(attempt is not None), "Decision not logged")
            self.trace[-1]["decision"] = self.audit[-1]["decision"] if attempt is not None else gate

def summarize(case, phase, delay, measures, book):
    trades = book.ledger
    gates = Counter(t["gate"] for t in book.trace)
    fills = [t for t in book.trace if t["decision"] == "opened"]
    if book.clock:
        require(len(trades) == len(fills) and all(delay <= t["decision_ms"] < 10000 for t in fills),
                "Filled outside decision window")
    require(book.leverage == 500 and book.risk_pct == .50 and book.initial == 1000, "Account changed")
    return dict(test=case.name, phase=phase, delay_ms=delay, **measures,
                passive=sum(t["passive"] for t in trades), expired_limits=gates["limit_expired"],
                retried=sum(t["gate"]=="retry" for t in fills), trail_updates=book.trail_updates,
                max_combined_pct=round(max((t["combined_pct"] for t in trades), default=0.),6),
                max_margin_pct=round(book.peak_usage,6),
                worst_trade_pct=round(min((t["realized_pct"] for t in trades), default=0.),6),
                over_budget=sum(t["realized_pct"] < -.5000001 for t in trades))


def replay_ticks(study, plans, hot, tape, phases, dest):
    rows, ledger, trace, changes = [], [], [], []
    clock = QuoteClock(tape)
    factory = partial(ExecutionBook, clock=clock, hot=hot)
    for case in CASES:
        for phase, start, end in phases:
            for cost in (1,2):
                for delay in DELAYS:
                    r, book = run(case, study.f.m, plans[case.name], start, end,
                                  cost=cost, ticks=tape, delay=delay/1000, book_type=factory)
                    row = summarize(case, phase, delay, r, book)
                    if phase == "prior" and cost == 1 and not delay:
                        reference = {"Trial07":(5,7.4751), "Momentum09":(12,9.3253)}
                        if case.name in reference:
                            require((r["closed"],r["net_usd"]) == reference[case.name], "Tick control changed")
                    rows.append(row)
                    if phase in ("all","demo"):
                        key = dict(test=case.name, delay_ms=delay, cost=cost)
                        ledger.extend(dict(**key, **dict(t, opened=stamp(t["opened"]), closed=stamp(t["closed"])))
                                      for t in book.ledger)
                        trace.extend(dict(**key, **t) for t in book.trace)
                        current = {(stamp(t["opened"]),t["side"]):t["usd"] for t in book.ledger}
                        if delay == 0:
                            baseline = current
                            continue
                        lost = baseline.keys() - current.keys()
                        extra = current.keys() - baseline.keys()
                        common = baseline.keys() & current.keys()
                        gone = sum(baseline[t] for t in lost)
                        added = sum(current[t] for t in extra)
                        repriced = sum(current[t]-baseline[t] for t in common)
                        delta = sum(current.values())-sum(baseline.values())
                        require(abs(added-gone+repriced-delta)<1e-6, "Timing attribution error")
                        changes.append(dict(**key, lost=len(lost), lost_net=round(gone,6),
                                            extra=len(extra), extra_net=round(added,6),
                                            common=len(common), common_change=round(repriced,6),
                                            total_change=round(delta,6)))
        print("ticks",case.name, [r["net_usd"] for r in rows if r["test"]==case.name
              and r["phase"] in ("all","demo") and r["cost_multiplier"]==1], flush=True)
    for name, data in [("ticks",rows), ("tick-trades",ledger), ("decisions",trace), ("timing",changes)]:
        if data:
            write(name+".csv", data, dest)
    return rows


def replay_candles(study, plans, hot):
    m = study.f.m
    days = np.unique(m["time"][m["time"] < EXT_END]//DAY).tolist()
    require(len(days)==231, "Candle sessions")
    factory = partial(ExecutionBook, hot=hot)
    july = label("2026-07-01")
    rows, ledger, detail, windows, checks = [], [], [], [], []
    ranges = (("base", EXT_START, EXT_END, {}), ("wide", EXT_START, EXT_END, dict(spread=.32)),
              ("stress", EXT_START, EXT_END, dict(cost=2)), ("early", EXT_START, july, {}),
              ("later", july, EXT_END, {}))
    for case in CASES:
        if case.name in TICK_ONLY:
            continue
        selected = plans[case.name]
        for phase, start, end, opts in ranges:
            r, book = run(case, m, selected, start, end, book_type=factory, **opts)
            rows.append(summarize(case, phase, None, r, book))
            if phase != "base":
                continue
            reference = {"Trial07":(318,228.2854,13.981938), "Momentum09":(438,188.471,9.581917)}
            if case.name in reference:
                require((r["closed"],r["net_usd"],r["equity_drawdown_pct"]) == reference[case.name],
                        "Candle control changed")
            require(not r["volume_skips"] and not r["margin_skips"], "Cannot resize windows")
            ledger.extend(dict(test=case.name, **dict(t, opened=stamp(t["opened"]), closed=stamp(t["closed"])))
                          for t in book.ledger)
            check_windows(case, m, selected, days, book, phase, r["spread"],
                          detail, windows, checks, book_type=factory)
    for name, data in [("candles",rows), ("candle-trades",ledger), ("windows",detail),
                       ("window-summary",windows), ("window-audit",checks)]:
        write(name+".csv",data,DOC)
    return rows, windows


def compare_dates(study, plans, hot, tape, ticks):
    """Change one execution assumption at a time on identical broker dates."""
    rows = []
    synthetic = tape.copy()
    synthetic["ask"] = np.round(tape["bid"]+.22, 8)
    for case in CASES:
        if case.name in TICK_ONLY:
            continue
        for phase, start, end in [("prior",TICK_START,END), ("recent",END,FINAL),
                                  ("all",TICK_START,FINAL)]:
            item = dict(test=case.name, phase=phase)
            for feed, quotes in (("bars",None), ("bid_path",synthetic)):
                clock = QuoteClock(quotes) if quotes is not None else None
                factory = partial(ExecutionBook, clock=clock, hot=hot)
                measures, _ = run(case, study.f.m, plans[case.name], start, end,
                                  ticks=quotes, book_type=factory)
                item[feed+"_trades"] = measures["closed"]
                item[feed+"_net"] = measures["net_usd"]
            for delay in DELAYS:
                r = next(t for t in ticks if t["phase"]==phase and t["test"]==case.name
                         and t["cost_multiplier"]==1 and t["delay_ms"]==delay)
                item[f"actual_{delay}ms_trades"] = r["closed"]
                item[f"actual_{delay}ms_net"] = r["net_usd"]
            rows.append(item)
    write("matched-dates.csv",rows,DOC)


def decisions(ticks, candles, windows):
    out = []
    for case in CASES:
        name = case.name
        bars = {r["phase"]:r for r in candles if r["test"]==name}
        base = bars.get("base",{})
        median = next((r["median_end"] for r in windows
                       if r["months"]==2 and r["test"]==name), None)
        normal = [r for r in ticks if r["test"]==name and r["cost_multiplier"]==1]
        splits = [r for r in normal if r["phase"]!="all"]
        require(len(splits)==8, "Missing split")
        good = sum(r["net_usd"] > 0 for r in splits)
        failures = []
        if not bars:
            failures.append("insufficient_tick_history")
        else:
            if base["net_usd"] <= candles[0]["net_usd"]:
                failures.append("full_net")
            if base["equity_drawdown_pct"] >= 10:
                failures.append("drawdown")
            if base["closed"] < 100 or not min(base["buys"],base["sells"]):
                failures.append("trades")
            if median <= 1000:
                failures.append("median_two_months")
            failures.extend(k for k in ("wide","stress","early","later") if bars[k]["net_usd"]<=0)
        if good < 8:
            failures.append("tick_splits")
        out.append(dict(test=name, full_net=base.get("net_usd"), full_dd_pct=base.get("equity_drawdown_pct"),
                        median_two_month_end=median, positive_tick_splits_of_8=good,
                        worst_tick_split_net=min(r["net_usd"] for r in splits),
                        qualified=not failures, reason=" ".join(failures)))
    write("checks.csv",out,DOC)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo",type=Path,help="Replay a saved, verified demo observation directory offline")
    args = parser.parse_args()
    if args.demo:
        bars, tape, coverage, start, end = demo(args.demo)
        dest = Path(mkdtemp(prefix="m1-demo-replay-", dir=ROOT/"storage/app/private/signal-research"))
        phases = [("demo",start,end)]
    else:
        bars, tape, coverage, audit = history()
        end, dest = FINAL, DOC
        dest.mkdir(exist_ok=True,parents=True)
        (dest/"history.json").write_text(json.dumps(audit,indent=2)+"\n", encoding="utf8")
        phases = [("prior",TICK_START,END), ("recent",END,FINAL), ("all",TICK_START,FINAL)]
    write("coverage.csv",coverage,dest)
    study = engine(bars, end)
    plans, hot = selections(study)
    ticks = replay_ticks(study, plans, hot, tape, phases, dest)
    if not args.demo:
        candles, windows = replay_candles(study, plans, hot)
        decisions(ticks, candles, windows)
        compare_dates(study, plans, hot, tape, ticks)
    print("Saved",dest)


if __name__ == "__main__":
    main()
