"""Offline replay for independent tickets. Every entry requires a separate M1 signal."""
import csv
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_risk import RiskBook, ROOT, END, TICK_START, encode, load_inputs, replay, stamp
from m1_quality import (january, engine, JULY, JAN, EXT_START, EXT_END, TRANSFER_START,
                        TRANSFER_END, TRANSFER_SPREAD, load_extension, load_transfer)
from replay_m1_swing import prices

DOC = ROOT/"docs/research/m1-overlap-2026-12-26"
POLICIES = ("classic", "independent", "covered", "swing")
EPS = 1.e-9


def swing_plans(f):
    side = np.sign(f.c - f.o).astype(int)
    edge = np.where(side == 1, f.ph, f.pl)
    ok = (side * (f.pc - f.po) < 0) & (side * (f.c - edge) > 0)
    return f.build(np.where(ok, side, 0), edge, -1)


class OverlapBook(RiskBook):
    def __init__(self, cap, policy, cost, *, slots=4, daily_limit=None):
        super().__init__(.50, cap, cost)
        if policy not in POLICIES or slots not in range(1, 11):
            raise ValueError((policy, slots))
        self.slots, self.policy = slots, policy
        # Override only for the controls isolating concurrency from daily limits.
        self.daily_limit = max(8, slots) if daily_limit is None else daily_limit
        if self.daily_limit not in range(1, 11):
            raise ValueError(self.daily_limit)
        self.peak_open = self.mixed_minutes = 0
        self.audit = []

    def entry_guard(self, minute, plan, bid, ask):
        if self.policy == "classic":
            return super().entry_guard(minute, plan, bid, ask)
        if self.losses >= 3 or self.entries >= self.daily_limit:
            return "daily"
        if minute == self.last_exit or minute - self.last_entry < 60:
            return "spacing"
        if len(self.active) >= self.slots:
            return "full"
        if plan.period < 0 and (self.policy != "swing" or
                                not any(p.side != plan.side for p in self.active)):
            return "no_opposite"
        if self.policy == "covered":
            for p in self.active:
                if p.side == plan.side:
                    mark = bid if p.side == 1 else ask
                    if p.side * (mark-p.entry) + EPS < self.slip + self.fee:
                        return "not_covered"

    def enter(self, minute, plan, close, bid, ask):
        opposite = any(p.side != plan.side for p in self.active)
        if plan.period < 0 and not opposite:
            return "no_opposite"
        context = "opposite" if opposite else "same" if self.active else "flat"
        quote = prices(plan, close, bid, ask, self.rules.reward)
        result = super().enter(minute, plan, close, bid, ask)
        self.audit.append(dict(time=stamp(minute), side=plan.side, context=context,
                               source="swing" if plan.period < 0 else "regular",
                               price_test=quote if isinstance(quote,str) else "passed",
                               decision=result or "opened"))
        if not result:
            self.active[-1].context = context
            self.peak_open = max(self.peak_open, len(self.active))
        return result

    def finish(self, minute, event):
        super().finish(minute, event)
        self.ledger[-1]["context"] = event[-1].context

    def through(self, index):
        # The historical one-direction method marks the favorable extreme then
        # the adverse one. With both sides active, sample both possible high/low
        # orders and all SL/TP crossings, always marking at a common bid/ask.
        if (self.low is None or index != 1 or self.cursor > index or
                len({p.side for p in self.active}) < 2):
            return super().through(index)
        super().through(0)
        self.mixed_minutes += 1
        spread = self.ask - self.bid
        levels = {round(q-(spread if p.side < 0 else 0), 8)
                  for p in self.active for q in (p.stop, p.target)}
        marks = []
        for extremes in ((self.high,self.low), (self.low,self.high)):
            frozen = {}
            start = self.bid
            for end in extremes:
                path = sorted((x for x in levels if min(start,end)<x<max(start,end)), reverse=end<start)
                for bid in [*path, end]:
                    value = self.balance
                    for j,p in enumerate(self.active):
                        mark = bid if p.side > 0 else round(bid+spread,8)
                        if j not in frozen:
                            if p.side*(mark-p.stop) <= EPS:
                                frozen[j] = p.stop
                            elif p.side*(mark-p.target) >= -EPS:
                                frozen[j] = p.target
                        value += (p.side*(frozen.get(j,mark)-p.entry)-self.slip-self.fee)*p.lots
                    marks.append(value)
                start = end
        # The primary M1 engine counts ties as stops, even when the two
        # possible paths disagree. Include that conservative settlement too.
        settlement = self.balance
        for p in self.active:
            worst, best = (self.low,self.high) if p.side > 0 else (self.high+spread,self.low+spread)
            quote = p.stop if p.side*(worst-p.stop) <= EPS else p.target if p.side*(best-p.target) >= -EPS else (
                self.bid if p.side > 0 else self.ask)
            settlement += (p.side*(quote-p.entry)-self.slip-self.fee)*p.lots
        self.mark([max(marks), min(min(marks), settlement)])
        self.cursor = 2


def run(m, plans, start, end, cap, policy, *, cost=1, slots=4, daily_limit=None, **opts):
    book = OverlapBook(cap, policy, cost, slots=slots, daily_limit=daily_limit)
    result = replay(book, m, plans, start, end, **opts)
    trades = book.ledger
    counts = Counter(t["context"] for t in trades)
    more = [t for t in trades if t["context"] != "flat"]
    reverse = [t for t in trades if t["context"] == "opposite"]
    if (result["max_stop_budget_pct"] > .5000001 or
        abs(sum(t["usd"] for t in trades) - result["net_usd"]) > 1e-5 or
        len(set(t["opened"] for t in trades)) != len(trades) or
        book.peak_open > book.slots):
        raise ValueError("Inconsistent position history")
    if any(t["context"] != "opposite" and t["period"] < 0 for t in trades):
        raise ValueError("Stray fallback entry")
    out = {k:result[k] for k in ("closed","days","wins","balance","net_usd","equity_drawdown_pct",
                                 "max_stop_budget_pct","profit_factor_usd","exits","month_usd")}
    out.update(per_day=round(len(trades)/result["days"],5), buys=result["buy"]["n"],
               sells=result["sell"]["n"], same=counts["same"], opposite=len(reverse),
               peak_open=book.peak_open, extra_net=round(sum(t["usd"] for t in more),6),
               opposite_net=round(sum(t["usd"] for t in reverse),6),
               combined=round(max((t["combined_pct"] for t in trades),default=0.),6),
               margin_skips=book.skips["margin"])
    return out, book


def write(name, rows):
    with (DOC/name).open("w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def compare(baseline, ledger):
    before = {t["opened"]:t for t in baseline}
    after = {t["opened"]:t for t in ledger}
    changes = {}
    for label in ("flat", "same", "opposite"):
        added = [after[i] for i in after.keys()-before.keys() if after[i]["context"] == label]
        changes[label] = [len(added), round(sum(t["usd"] for t in added), 6)]
    dropped = before.keys()-after.keys()
    changes["dropped"] = [len(dropped), round(-sum(before[i]["usd"] for i in dropped), 6)]
    common = before.keys() & after.keys()
    changes["common"] = [len(common), round(sum(after[i]["usd"]-before[i]["usd"] for i in common), 6)]
    return changes


def main():
    bars, _ = load_extension()
    broker = engine(bars, EXT_END)
    prior = january(bars)
    feed = engine(load_transfer()[0], TRANSFER_END)
    _, tape, _ = load_inputs()
    fallback = {e:swing_plans(e.f) for e in [broker, prior, feed]}
    scenarios = [
        ("base", broker, EXT_START, EXT_END, {}),
        ("wide", broker, EXT_START, EXT_END, dict(spread=.32)),
        ("stress", broker, EXT_START, EXT_END, dict(cost=2)),
        ("early", broker, EXT_START, JULY, {}),
        ("later", broker, JULY, EXT_END, {}),
        ("january", prior, JAN, EXT_START, {}),
        ("transfer", feed, TRANSFER_START, TRANSFER_END, dict(spread=TRANSFER_SPREAD)),
        ("ticks", broker, TICK_START, END, dict(ticks=tape)),
        ("delay", broker, TICK_START, END, dict(ticks=tape,delay=1))]
    table, audit, ledgers, cases, impact = [], [], [], {}, {}
    for source in ("round19", "local15", 9):
        base = {e:e.plans(source) for e in fallback}
        combined = {e:fallback[e] | base[e] for e in fallback}
        for cap in ((3,2) if source=="round19" else (3,)):
            for policy in POLICIES:
                key = f"{source}_{cap}R_{policy}"
                group = cases[key] = {}
                for test, e, start, end, opts in (scenarios if source=="round19" else scenarios[:3]):
                    batch = combined[e] if policy == "swing" else base[e]
                    r, book = run(e.f.m,batch,start,end,cap,policy,**opts)
                    group[test] = r
                    table.append(dict(strategy=key,setting=test,
                                      **{k:v for k,v in r.items() if not isinstance(v,dict)}))
                    if test=="base":
                        print(key, *(r[k] for k in ("closed","same","opposite","peak_open","net_usd",
                                                   "equity_drawdown_pct","opposite_net")),flush=True)
                        if source=="round19":
                            if policy=="classic":
                                original = book.ledger
                            impact[key] = compare(original,book.ledger)
                            audit.extend(dict(strategy=key,**t) for t in book.audit)
                            for t in book.ledger:
                                ledgers.append(dict(strategy=key, opened=stamp(t["opened"]),closed=stamp(t["closed"]),
                                    source="swing" if t["period"]<0 else "regular",context=t["context"],
                                    side=t["side"],reason=t["reason"],
                                    **{k:round(t[k],8) for k in ("entry","sl","tp","exit","lots","usd","basis","planned")}))
    write("comparison.csv",table)
    write("decisions.csv",audit)
    write("trades.csv",ledgers)
    (DOC/"results.json").write_bytes(encode(dict(results=cases, attribution=impact)))


if __name__ == "__main__":
    main()
