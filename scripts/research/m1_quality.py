"""Round 19 entry and payoff study using archived prices only."""
import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from capture_m1_swing import label
from m1_evidence import (Research, Refine, Features, STUDY, ROOT, START, END, TICK_START,
                         TRANSFER_START, TRANSFER_END, TRANSFER_SPREAD, load_inputs,
                         load_transfer, encode)
from m1_history_extension import EXT_START, EXT_END, CACHE, M1_SHA256, load_extension
from m1_managed import ManagedBook
from m1_sizing import replay
from m1_trailing import stamp
from replay_m1_swing import prices, Rules

DOC = ROOT / "docs/research/m1-quality-2026-12-26"
JULY = label("2026-07-01")
JAN = label("2026-01-08")
EPS = 1.e-8
CAPS = (2., 2.5, 3.)
FILTERS = ("none", "close", "body", "room", "close+body", "close+room", "body+room",
           "close+body+room")
COSTS = {"base": {}, "stress": {"cost": 2}, "wide": {"spread": .32}}
CONTROL = "none_2R"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def engine(bars, end):
    # Truncate all frames before building any selection features.
    return Research(Refine(Features({tf: rows[rows["time"] < end] for tf, rows in bars.items()})))


def january(bars):
    m = np.load(CACHE, allow_pickle=False)
    if hashlib.sha256(m.tobytes()).hexdigest() != M1_SHA256:
        raise ValueError("Changed history")
    data = dict(bars, M1=m[(m["time"] >= JAN) & (m["time"] < EXT_START)])
    study = engine(data, EXT_START)
    if len(study.f.i) != 17 * 600:
        raise ValueError("Incomplete January history")
    return study


def confirmation(side, o, h, low, c, atr, filters):
    if "close" in filters:
        if h <= low or side * (2*c - h - low) + EPS < .5 * (h - low):
            return False
    if "body" in filters and side * (c - o) + EPS < .5 * atr:
        return False
    return True


def screened(study, filters):
    f = study.f
    return {i: p for i, p in study.base.items() for x in [study.idx[i]]
            if confirmation(p.side, f.o[x], f.hi[x], f.lo[x], f.c[x], f.atr[x], filters)}


def room(side, entry, stop, target):
    # The executable quote already incorporates spread. Model entry and exit
    # slippage and the single round-trip commission once in each possible outcome.
    loss = side * (entry - stop) + .27
    upside = side * (target - entry) - .27
    return loss > 0 and upside + EPS >= 1.5 * loss


class QualityBook(ManagedBook):
    def __init__(self, cap, use_room, cost):
        super().__init__(Rules(False, cap, 30), 2, cost, 1000., .10, 500, False, False)
        self.use_room = use_room

    def enter(self, minute, plan, close, bid, ask):
        if self.use_room:
            # Screen at the same original bracket for all three exit choices.
            quote = prices(plan, close, bid, ask, 2.)
            if isinstance(quote, str):
                return quote
            if not room(plan.side, *quote):
                return "room"
        return super().enter(minute, plan, close, bid, ask)


def run(m, plans, a, b, cap, use_room, *, cost=1, spread=.22, ticks=None, delay=0):
    book = QualityBook(cap, use_room, cost)
    metrics = replay(book, m, plans, a, b, spread=spread, ticks=ticks, delay=delay)
    rows = book.ledger
    positive = [t["usd"] for t in rows if t["usd"] > 0]
    negative = [t["usd"] for t in rows if t["usd"] < 0]
    n = len(rows)
    if (abs(sum(positive) + sum(negative) - metrics["net_usd"]) > 1.e-5
            or metrics["max_stop_budget_pct"] > .10 + EPS or len(positive) != metrics["wins"]):
        raise ValueError("Ledger or risk mismatch")
    costs = None if ticks is not None else round(sum(t["lots"] for t in rows) * (spread + .27*cost), 6)
    out = {k:metrics[k] for k in ("days", "closed", "wins", "net_usd", "balance", "active_days",
                                  "profit_factor_usd", "equity_drawdown_pct", "month_usd",
                                  "max_stop_budget_pct", "exits", "skipped", "signals")}
    out.update(buys=metrics["buy"]["n"], sells=metrics["sell"]["n"],
               per_day=round(n / metrics["days"], 6), costs_usd=costs,
               mean_win=round(sum(positive)/len(positive), 6) if positive else None,
               mean_loss=round(sum(negative)/len(negative), 6) if negative else None,
               net_per_trade=round(metrics["net_usd"]/n, 6) if n else None)
    return out, rows


def configurations():
    for filters in FILTERS:
        for cap in CAPS:
            yield f"{filters}_{cap:g}R", filters, cap


def period(study, a, b, *, ledgers=None):
    results = {}
    plans = {f: screened(study, f) for f in FILTERS}
    for name, filters, cap in configurations():
        out = results[name] = {}
        for k, opts in COSTS.items():
            result, rows = run(study.f.m, plans[filters], a, b, cap, "room" in filters, **opts)
            out[k] = result
            if ledgers is not None and k == "base":
                ledgers[name] = rows
    return results


def improves(r, control):
    return (r["net_usd"] > control["net_usd"] and r["mean_win"] is not None
            and r["mean_win"] > control["mean_win"]
            and r["equity_drawdown_pct"] <= control["equity_drawdown_pct"])


def rank(groups):
    ranking = {}
    for name, cases in groups.items():
        r = cases["base"]
        adequate = r["closed"] >= 40 and min(r["buys"], r["sells"]) >= 10
        minimum = min(q["net_usd"] for q in cases.values())
        worst = max(q["equity_drawdown_pct"] for q in cases.values())
        qualifies = adequate and minimum > 0 and improves(r, groups[CONTROL]["base"])
        ranking[name] = dict(adequate=adequate, qualifies=qualifies, minimum=minimum, worst_dd=worst)
    candidates = [n for n in ranking if n != CONTROL and ranking[n]["adequate"]]
    chosen = max(candidates, key=lambda n: (ranking[n]["qualifies"], ranking[n]["minimum"],
                                            -ranking[n]["worst_dd"]))
    return chosen, ranking


def selection(bars):
    groups = period(engine(bars, JULY), EXT_START, JULY)
    selected, scores = rank(groups)
    return dict(plan_sha256=digest(DOC/"PLAN.md"), selected=selected,
                qualifies=scores[selected]["qualifies"], scores=scores, development=groups)


def additional(bars, broker, chosen):
    jan = january(bars)
    _, quotes, _ = load_inputs()
    alt = engine(load_transfer()[0], TRANSFER_END)
    checks = {}
    for name, filters, cap in configurations():
        if name not in (chosen, CONTROL):
            continue
        out = checks[name] = {}
        for key, feed, a, b, kwargs in [
            ("january", jan, JAN, EXT_START, {}),
            ("ticks", broker, TICK_START, END, dict(ticks=quotes)),
            ("delay", broker, TICK_START, END, dict(ticks=quotes, delay=1)),
            ("transfer", alt, TRANSFER_START, TRANSFER_END, dict(spread=TRANSFER_SPREAD))
        ]:
            plans = screened(feed, filters)
            out[key], _ = run(feed.f.m, plans, a, b, cap, "room" in filters, **kwargs)
    return checks


def write_csv(path, rows):
    with (DOC/path).open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def validate(bars, frozen):
    if (DOC/"selection.json").read_bytes() != encode(frozen):
        raise ValueError("Reproduction differs from frozen selection")
    chosen = frozen["selected"]
    broker = engine(bars, EXT_END)
    early = engine(bars, JULY)
    if early.base != {i: p for i,p in broker.base.items() if broker.f.m["time"][i] < JULY}:
        raise ValueError("Signal history changed after adding later bars")
    ledgers = {}
    later = period(broker, JULY, EXT_END)
    full = period(broker, EXT_START, EXT_END, ledgers=ledgers)
    extra = additional(bars, broker, chosen)
    reference = json.loads((STUDY/"validation.json").read_bytes())["results"]["round19"]["groups"]
    for scenario, result in full[CONTROL].items():
        for field in ("closed", "net_usd", "balance", "wins", "exits", "equity_drawdown_pct", "month_usd"):
            if result[field] != reference["full"][scenario][field]:
                raise ValueError("Original results changed: " + field)
    for case, scenario, k in (("ticks", "base", "ticks"), ("ticks", "delay", "delay"),
                              ("transfer", "base", "transfer")):
        if extra[CONTROL][k]["net_usd"] != reference[case][scenario]["net_usd"]:
            raise ValueError("Original check changed: " + k)
    screens = {"development": frozen["qualifies"]}
    for sample, group in [("later", later), ("full", full)]:
        screens[sample+"_improves"] = improves(group[chosen]["base"], group[CONTROL]["base"])
        screens[sample+"_costs"] = all(q["net_usd"] > 0 for q in group[chosen].values())
    for case, row in extra[chosen].items():
        screens[case] = row["closed"] >= 10 and row["net_usd"] > 0
    result = dict(selected=chosen, passed=all(screens.values()), screens=screens,
                  later=later, full=full, checks=extra)
    table = []
    def append(name, sample, setting, r):
        row = dict(configuration=name, window=sample, costs=setting,
                   chosen=name==chosen, control=name==CONTROL)
        row.update({k:r[k] for k in ("days", "closed", "per_day", "buys", "sells", "wins",
                    "mean_win", "mean_loss", "net_per_trade", "costs_usd", "net_usd",
                    "balance", "equity_drawdown_pct", "profit_factor_usd")})
        table.append(row)
    for sample, groups in [("development", frozen["development"]), ("later", later), ("full", full)]:
        for name, scenarios in groups.items():
            for setting, metrics in scenarios.items():
                append(name, sample, setting, metrics)
    for name, group in extra.items():
        for sample, r in group.items():
            append(name, sample, "observed_spread" if sample in ("ticks","delay") else "base", r)
    write_csv("comparison.csv", table)
    tickets = []
    for name, ledger in ledgers.items():
        for row in ledger:
            tickets.append(dict(configuration=name, opened=stamp(row["opened"]), closed=stamp(row["closed"]),
                side=row["side"], setup="pullback" if row["period"] else "failed_breakout",
                lots=row["lots"], entry=round(row["entry"], 8), stop=row["sl"], target=row["tp"],
                exit=round(row["exit"], 8), reason=row["reason"], usd=round(row["usd"], 8)))
    write_csv("trades.csv", tickets)
    result["hashes"] = {n:digest(DOC/n) for n in ("PLAN.md","selection.json","comparison.csv","trades.csv")}
    (DOC/"validation.json").write_bytes(encode(result))
    print("Selection", chosen, screens)
    for name, cases in full.items():
        q = cases["base"]
        print(name, q["closed"], q["mean_win"], q["net_usd"], q["equity_drawdown_pct"],
              cases["stress"]["net_usd"], cases["wide"]["net_usd"], later[name]["base"]["net_usd"])
    for name, cases in extra.items():
        print(name, [(key, r["closed"], r["net_usd"]) for key,r in cases.items()])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--select", action="store_true", help="Write initial selection once")
    args = parser.parse_args()
    data, _ = load_extension()
    frozen = selection(data)
    if args.select:
        with (DOC/"selection.json").open("xb") as f:
            f.write(encode(frozen))
    else:
        validate(data, frozen)
