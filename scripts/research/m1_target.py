"""Round 19 entry, exit and friction trials. Offline data only, no terminal."""
import csv
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_group import (GroupBook, EXT_START, EXT_END, TICK_START, END, TRANSFER_START,
                      TRANSFER_END, ROOT, JULY, JAN, engine, january, swing_plans,
                      load_extension, load_inputs, load_transfer, replay, stamp)
from replay_m1_swing import Rules, prices
from capture_m1_swing import label

DOC = ROOT / "docs/research/m1-target-2026-12-26"
OLD = ROOT / "docs/research/m1-group-2026-12-26"
EPS = 1.e-9
DAY = 86400
RESERVE = .27  # pre-trade estimate regardless of subsequently simulated fills


@dataclass(frozen=True)
class Trial:
    name: str
    mask: int = 0
    minutes: int = 30
    cap: int = 3
    mode: str = "covered"


CASES = [Trial("Covered"), Trial("LossHedge", mode="drawdown"),
         Trial("01", 1), Trial("02", 2), Trial("03", 4), Trial("04", 8),
         Trial("05", 16), Trial("06", 0, 60), Trial("07", 0, 60, 4),
         Trial("08", 8, 60, 4), Trial("09", 16, 60, 4), Trial("10", 10, 60, 4)]


def signals(study):
    f = study.f
    fast, slow = (f.avg(f.m, f.i, n) for n in (25, 50))
    masks = {}
    for i, p in study.base.items():
        x, s = study.idx[i], p.side
        width = f.hi[x] - f.lo[x]
        tail = f.hi[x] - f.c[x] if s > 0 else f.c[x] - f.lo[x]
        body = (width > 0 and tail <= .25*width + EPS
                and s*(f.c[x]-f.o[x]) + EPS >= .5*p.atr)
        five = study.model.body[5][x] == s
        aligned = s * (fast[x]-slow[x]) > 0
        masks[i] = int(body) + 2*int(five) + 4*int(aligned)
    plans = {0:study.base, -1:swing_plans(f) | study.base}
    for mask in (1, 2, 4):
        plans[mask] = {i:p for i,p in study.base.items() if masks[i] & mask}
    return plans


def quote_guard(mask, side, bid, ask, bracket):
    entry, sl, tp = bracket
    planned = side*(entry-sl) + RESERVE
    if mask & 8 and ask-bid+RESERVE > .12*planned + EPS:
        return "high_cost"
    if mask & 16 and side*(tp-entry)-RESERVE + EPS < 2*planned:
        return "net_room"


class TargetBook(GroupBook):
    def __init__(self, case, cost=1, proxy=None):
        super().__init__(case.mode, 0., cost)
        self.rules = Rules(False, case.cap, case.minutes)
        self.mask, self.proxy = case.mask, proxy

    def step(self, minute, bid, ask, *args, **kwargs):
        if self.proxy is not None:
            ask = round(bid + self.proxy[minute], 8)
        super().step(minute, bid, ask, *args, **kwargs)

    def entry_guard(self, minute, plan, bid, ask):
        reason = super().entry_guard(minute, plan, bid, ask)
        if reason or not self.mask & 24:
            return reason
        bracket = prices(plan, self.signal_close, bid, ask, self.rules.reward)
        # The parent handles rejected brackets with their original reason.
        if not isinstance(bracket, str):
            return quote_guard(self.mask, plan.side, bid, ask, bracket)

    def enter(self, minute, plan, close, bid, ask):
        self.signal_close = close
        reason = super().enter(minute, plan, close, bid, ask)
        if not reason:
            self.active[-1].entry_spread = ask - bid
        return reason

    def finish(self, minute, event):
        index, _, _, p = event
        if self.low is None:
            exit_spread = self.ask[index] - self.bid[index]
        else:
            exit_spread = self.ask - self.bid
        super().finish(minute, event)
        # Attribute quoted spread against the bid path. P&L already includes it.
        spread = p.entry_spread if p.side > 0 else exit_spread
        self.ledger[-1]["friction"] = (spread + 2*self.slip + self.fee)*p.lots


def lagged_proxy(m):
    return {int(m["time"][i]):(int(m["spread"][i-1])+1)/100
            for i in range(1,len(m)) if m["time"][i] - m["time"][i-1] == 60}


def run(case, m, selected, start, end, *, cost=1, proxy=None, book_type=TargetBook, **opts):
    book = book_type(case, cost, proxy)
    result = replay(book, m, selected, start, end, **opts)
    trades = book.ledger
    by_day = Counter(t["opened"]//DAY for t in trades)
    if (abs(sum(t["usd"] for t in trades)-result["net_usd"]) > 1.e-5
            or result["max_stop_budget_pct"] > .5000001 or book.peak_open > 10
            or max(by_day.values(), default=0) > 10
            or any(t["opened"]//DAY != t["closed"]//DAY or
                   t["closed"]-t["opened"] > case.minutes*60 for t in trades)):
        raise ValueError("Replay failed sizing or position checks")
    winners = [t["usd"] for t in trades if t["usd"] > 0]
    measures = {k:result[k] for k in ("days","closed","wins","net_usd","balance","equity_drawdown_pct",
                "profit_factor_usd","max_stop_budget_pct","worst_day_usd")}
    measures.update(peak_balance=round(book.closed_peak, 6), buys=result["buy"]["n"],
        sells=result["sell"]["n"], peak_open=book.peak_open, active_days=len(by_day),
        per_day=round(len(trades)/result["days"], 5),
        win_pct=round(len(winners)*100/len(trades), 5) if trades else None,
        mean_win=round(sum(winners)/len(winners), 6) if winners else None,
        costs_usd=round(sum(t["friction"] for t in trades), 6),
        high_cost=book.skips["high_cost"], net_room=book.skips["net_room"],
        volume_skips=book.skips["volume"], margin_skips=book.skips["margin"],
        over_30=sum(t["closed"]-t["opened"] > 1800 for t in trades),
        spread="previous+0.01" if proxy is not None else result["spread"], cost_multiplier=cost)
    return measures, book


def write(name, rows, directory=DOC):
    with (directory/name).open("w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)


def broker_scenarios(broker, prior, tape):
    """Use the MT5 archive only. Keep the July and August spread checks on broker bars."""
    return [
        ("base", broker, EXT_START, EXT_END, {}),
        ("cheaper", broker, EXT_START, EXT_END, dict(spread=.16)),
        ("spread24", broker, EXT_START, EXT_END, dict(spread=.24)),
        ("proxy", broker, EXT_START, EXT_END, dict(proxy=lagged_proxy(broker.f.m))),
        ("wide", broker, EXT_START, EXT_END, dict(spread=.32)),
        ("stress", broker, EXT_START, EXT_END, dict(cost=2)),
        ("early", broker, EXT_START, JULY, {}),
        ("later", broker, JULY, EXT_END, {}),
        ("january", prior, JAN, EXT_START, {}),
        ("broker22", broker, JULY, label("2026-09-01"), {}),
        ("broker37", broker, JULY, label("2026-09-01"), dict(spread=.37)),
        ("ticks", broker, TICK_START, END, dict(ticks=tape)),
        ("delay", broker, TICK_START, END, dict(ticks=tape, delay=1))]


def scenarios_for(broker, prior, feed, tape):
    """Original 1.07 archive reproduction, kept separate from the current MT5 workflow."""
    rows = broker_scenarios(broker, prior, tape)
    return rows[:-2] + [
        ("twelve22", feed, TRANSFER_START, TRANSFER_END, {}),
        ("twelve37", feed, TRANSFER_START, TRANSFER_END, dict(spread=.37)),
    ] + rows[-2:]


def main():
    bars, _ = load_extension()
    broker, prior = engine(bars, EXT_END), january(bars)
    feed = engine(load_transfer()[0], TRANSFER_END)
    _, tape, _ = load_inputs()
    full = {e:signals(e) for e in (broker, prior, feed)}
    scenarios = scenarios_for(broker, prior, feed, tape)
    with (OLD/"comparison.csv").open(encoding="utf8") as f:
        old = {(r["test"], r["scenario"]):r for r in csv.DictReader(f)}
    DOC.mkdir(parents=True, exist_ok=True)
    table, ledger, checks, months = [], [], [], []
    benchmark = old["Covered","base"]
    for case in CASES:
        key = dict(test=case.name, mask=case.mask, minutes=case.minutes, target=case.cap)
        runs = {}
        for scenario, e, a, b, opts in scenarios:
            selected = full[e][-1 if case.mode == "drawdown" else (case.mask & 7)]
            r, book = run(case, e.f.m, selected, a, b, **opts)
            previous = old.get(({"Covered":"Covered","LossHedge":"04"}.get(case.name,""),scenario))
            if previous:
                for k in ("closed","peak_open","net_usd","equity_drawdown_pct","wins"):
                    if r[k] != float(previous[k]):
                        raise ValueError((case.name,scenario,k,r[k],previous[k]))
            runs[scenario] = r
            table.append(dict(**key,scenario=scenario,**r))
            if scenario == "base":
                if r["volume_skips"] or r["margin_skips"]:
                    raise ValueError("Use full replays for all windows")
                profit = Counter()
                for t in book.ledger:
                    profit[stamp(t["closed"])[:7]] += t["usd"]
                    ledger.append(dict(test=case.name, opened=stamp(t["opened"]), closed=stamp(t["closed"]),
                        side=t["side"], context=t["context"], reason=t["reason"],
                        **{k:round(t[k], 10) for k in ("entry","sl","tp","exit","lots","usd","basis",
                          "planned","combined_pct","friction")}))
                months.extend(dict(test=case.name,month=month,net_usd=round(net,6))
                              for month,net in sorted(profit.items()))
        base = runs["base"]
        tests = {s:runs[s]["net_usd"] > 0 for s in ("early","later","wide","stress","twelve22","twelve37")}
        tests.update(higher_net=base["net_usd"] > float(benchmark["net_usd"]),
                     drawdown_ok=base["equity_drawdown_pct"] <= float(benchmark["equity_drawdown_pct"]),
                     sample=base["closed"] >= 100 and min(base["buys"],base["sells"]) > 0)
        checks.append(dict(**key, **tests, passed=all(tests.values())))
        print(case.name, *(base[k] for k in ("closed","net_usd","equity_drawdown_pct","costs_usd")),
              *(runs[s]["net_usd"] for s in ("early","later","wide","stress","twelve22","twelve37")), flush=True)
    write("comparison.csv", table)
    write("trades.csv",ledger)
    write("checks.csv",checks)
    write("months.csv",months)


if __name__ == "__main__":
    main()
