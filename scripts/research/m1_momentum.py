"""MT5-only momentum study using archived broker candles and recorded quotes."""
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_setups import window
from m1_target import (DAY, END, EPS, EXT_END, EXT_START, ROOT, TICK_START, TargetBook, Trial,
                       broker_scenarios, engine, january, load_extension, load_inputs, run, stamp, write)

DOC = ROOT / "docs/research/m1-momentum-mt5-2026-12-26"
PROFIT_CHECKS = ("early", "later", "wide", "stress")


@dataclass(frozen=True)
class Momentum(Trial):
    minutes: int = 60
    cap: int = 4
    momentum: int = 0
    add_r: float = 0.


CASES = [
    Momentum("Trial07"), Momentum("WinnersOnly", add_r=.5),
    Momentum("01", momentum=1), Momentum("02", momentum=2),
    Momentum("03", momentum=3), Momentum("04", momentum=4),
    Momentum("05", minutes=90, cap=5),
    Momentum("06", momentum=5, add_r=.5), Momentum("07", momentum=5, add_r=1.),
    Momentum("08", momentum=6, add_r=.5), Momentum("09", momentum=3, add_r=.5),
    Momentum("10", momentum=3, add_r=.5, minutes=90, cap=5)
]


def breakouts(study, mode):
    """Pure extra signals. Bar i is the earliest entry. The channel ends before the impulse."""
    if mode not in range(1, 7):
        raise ValueError(mode)
    f = study.f
    m, s = f.m, f.trend
    x = f.i - (2 if mode == 4 else 1)
    low, high = f.bounds(m, x, 10 if mode == 6 else 30)
    edge = np.where(s == 1, high, low)
    atr = f.atr
    if mode == 4:
        tr = np.maximum(m["high"][1:], m["close"][:-1]) - np.minimum(m["low"][1:], m["close"][:-1])
        atr = np.round(window(tr, 14).mean(axis=1)[x-14], 8)
    close = m["close"][x]
    width = m["high"][x] - m["low"][x]
    tail = np.where(s == 1, m["high"][x]-close, close-m["low"][x])
    valid = ((s != 0) & (atr > 0) & (width > 0) & (width <= 2.5*atr)
             & (s*(close-edge)+EPS >= .10*atr)
             & (s*(close-m["open"][x])+EPS >= .75*atr) & (tail <= .25*width+EPS))
    if mode == 3:
        valid &= (study.model.body[5] == s) & (study.model.body[15] == s)
    if mode == 4:
        valid &= (s*(f.c-f.o) > 0) & (s*(f.c-np.where(s == 1, f.ph, f.pl)) > 0)
    # build() checks current range and constructs the structural stop and opposing levels.
    return f.build(np.where(valid, s, 0), edge, period=1)


def plans(study):
    channel = breakouts(study, 1)
    combined = channel | study.base
    return {0:study.base, 1:channel, 2:combined, 5:combined,
            **{mode:breakouts(study, mode) | study.base for mode in (3,4,6)}}


class MomentumBook(TargetBook):
    def __init__(self, case, cost=1, proxy=None):
        super().__init__(case, cost, proxy)
        self.case = case

    def entry_guard(self, minute, plan, bid, ask):
        reason = super().entry_guard(minute, plan, bid, ask)
        if reason:
            return reason
        add_only = plan.period == 1 and self.case.momentum in (5, 6)
        if add_only and not self.active:
            return "flat_breakout"
        if add_only or self.case.add_r:
            for p in self.active:
                if p.side != plan.side:
                    return "opposing"
                quote = bid if p.side == 1 else ask
                net = p.side*(quote-p.entry) - self.slip - self.fee
                if net + EPS < self.case.add_r*(p.risk+self.slip+self.fee):
                    return "add_gain"

    def enter(self, minute, plan, close, bid, ask):
        gains = [(p.side*((bid if p.side > 0 else ask)-p.entry)-self.slip-self.fee)
                 / (p.risk+self.slip+self.fee) for p in self.active]
        skipped = super().enter(minute, plan, close, bid, ask)
        if not skipped:
            self.active[-1].min_prior_r = min(gains, default=None)
        return skipped

    def finish(self, minute, event):
        super().finish(minute, event)
        self.ledger[-1]["min_prior_r"] = event[-1].min_prior_r


def attribution(trades, case):
    new = [t for t in trades if t["period"] == 1]
    adds = [t for t in trades if t["context"] == "same"]
    added_breaks = [t for t in new if t["added"]]
    if case.momentum in (5, 6) and len(new) != len(added_breaks):
        raise ValueError("Breakout entered from flat")
    if case.add_r and any(t["added"] and (t["context"] != "same" or
            t["min_prior_r"] + EPS < case.add_r) for t in trades):
        raise ValueError("Added to an unqualified trade")
    def net(seq):
        return round(sum(t["usd"] for t in seq), 6)
    return dict(breakouts=len(new), breakout_net=net(new), same_adds=len(adds),
                add_net=net(adds), breakout_adds=len(added_breaks), breakout_add_net=net(added_breaks),
                opposite=sum(t["context"] == "opposite" for t in trades),
                over_60=sum(t["closed"]-t["opened"] > 3600 for t in trades),
                peak_risk_pct=round(max((t["combined_pct"] for t in trades), default=0.), 6))


def compare(control, trades):
    def indexed(rows):
        return {(t["opened"],t["side"]):t["usd"] for t in rows}
    a, b = indexed(control), indexed(trades)
    common = a.keys() & b.keys()
    extra, missing = b.keys()-common, a.keys()-common
    gain = sum(b[k] for k in extra)
    absent = sum(a[k] for k in missing)
    change = sum(b[k]-a[k] for k in common)
    total = sum(b.values())-sum(a.values())
    if abs(gain-absent+change-total) > 1.e-6:
        raise ValueError("Differences do not reconcile")
    return dict(new=len(extra), new_net=round(gain,6), removed=len(missing),
                removed_net=round(absent,6), common=len(common), change_common=round(change,6),
                total_change=round(total,6))


def mt5_scenarios(broker, prior, tape):
    # Compare tick execution to M1 for the same dates, with no change to entry rules.
    return broker_scenarios(broker, prior, tape) + [
        ("tick_bars", broker, TICK_START, END, {}),
        ("delay2", broker, TICK_START, END, dict(ticks=tape, delay=2)),
        ("delay5", broker, TICK_START, END, dict(ticks=tape, delay=5)),
    ]


def main():
    from m1_target_windows import check_windows
    bars, _ = load_extension()
    broker, prior = engine(bars, EXT_END), january(bars)
    _, tape, tick_audit = load_inputs()
    full = {e:plans(e) for e in (broker, prior)}
    scenarios = mt5_scenarios(broker, prior, tape)
    times = broker.f.m["time"]
    days = np.unique(times[(times >= EXT_START) & (times < EXT_END)]//DAY).tolist()
    DOC.mkdir(parents=True, exist_ok=True)
    if CASES[0].name != "Trial07":
        raise ValueError("The unchanged benchmark must be run first")
    print("MT5 broker history",len(days),"sessions,",tick_audit["ticks"],"ticks from",
          tick_audit["tick_start"],"to",tick_audit["tick_end_exclusive"],"exclusive",flush=True)
    table, ledger, checks, months, delta = [], [], [], [], []
    details, summary, spread_checks, audit = [], [], [], []
    for case in CASES:
        runs = {}
        key = dict(test=case.name, momentum=case.momentum, add_r=case.add_r,
                   minutes=case.minutes, target=case.cap)
        for scenario, e, a, b, opts in scenarios:
            selected = full[e][case.momentum]
            r, book = run(case, e.f.m, selected, a, b, book_type=MomentumBook, **opts)
            runs[scenario] = r
            r.update(attribution(book.ledger,case))
            table.append(dict(**key,scenario=scenario,**r))
            if scenario in ("base","wide","cheaper"):
                if r["volume_skips"] or r["margin_skips"] or r["days"] != len(days):
                    raise ValueError("Window would require full replay")
                data, stats, direct = [], [], []
                check_windows(case, e.f.m, selected, days, book, scenario, r["spread"],
                              data, stats, direct, book_type=MomentumBook)
                spread_checks.extend(dict(spread=r["spread"],**t) for t in stats)
                audit.extend(dict(spread=r["spread"],**t) for t in direct)
                if scenario == "base":
                    details.extend(data)
                    summary.extend(stats)
            if scenario == "base":
                if case.name == "Trial07":
                    control = book.ledger
                    benchmark = r
                delta.append(dict(test=case.name,**compare(control,book.ledger)))
                profit = Counter()
                for t in book.ledger:
                    profit[stamp(t["closed"])[:7]] += t["usd"]
                    ledger.append(dict(test=case.name, opened=stamp(t["opened"]), closed=stamp(t["closed"]),
                        source="breakout" if t["period"]==1 else "regular", side=t["side"],
                        context=t["context"], reason=t["reason"], min_prior_r=t["min_prior_r"],
                        **{k:round(t[k], 10) for k in ("entry","sl","tp","exit","lots","usd","basis",
                          "planned","combined_pct","friction")}))
                months.extend(dict(test=case.name, month=month,net_usd=round(net,6))
                              for month,net in sorted(profit.items()))
                print("BASE",case.name,*(r[k] for k in ("closed","net_usd","equity_drawdown_pct","breakouts",
                        "breakout_net","same_adds","add_net")),flush=True)
        base = runs["base"]
        tests = {s:runs[s]["net_usd"] > 0 for s in PROFIT_CHECKS}
        tests.update(higher_net=base["net_usd"] > benchmark["net_usd"],
                     drawdown_ok=base["equity_drawdown_pct"] <= benchmark["equity_drawdown_pct"],
                     median_2m_positive=summary[-1]["median_end"] > 1000.,
                     sample=base["closed"] >= 100 and min(base["buys"],base["sells"]) > 0)
        checks.append(dict(**key, **tests, passed=all(tests.values())))
        print("Done",case.name,*(runs[s]["net_usd"] for s in PROFIT_CHECKS),
              tests, flush=True)
    for name, rows in (("comparison",table),("trades",ledger),("checks",checks),("months",months),
                       ("windows",details),("window-summary",summary),("window-spreads",spread_checks),
                       ("window-audit",audit),("versus-trial07",delta)):
        write(name+".csv",rows,DOC)


if __name__ == "__main__":
    main()
