"""Offline Round 19 volume, frequency and protective-stop study. No terminal access."""
import argparse
import csv
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from capture_m1_swing import label
from m1_evidence import extension, STUDY, TICK_START, END, ROOT, load_inputs, encode
from m1_managed import ManagedBook, Ticket, simulate
from m1_sizing import replay, MAX_LOT, MIN_LOT
from replay_m1_swing import prices, Rules, date_label

DOC = ROOT / "docs/research/m1-frequency-2026-12-26"
MAY = label("2026-05-01")
TARGET = 3140 / 231
RULES = Rules(False, 2., 30)
LIMITS = ("budget", "margin")
EPS = 1.e-9


def reversals(engine, step):
    """Only completed candles. 0 = halfway into prior body, 8 = beyond wick."""
    if step not in range(9):
        raise ValueError(step)
    f = engine.f
    s = np.sign(f.c - f.o).astype(int)
    midpoint = (f.pc + f.po) / 2
    wick = np.where(s == 1, f.ph, f.pl)
    level = midpoint + (wick - midpoint) * (step / 8)
    ok = ((s * (f.pc - f.po) < 0) & (s * (f.c - level) > EPS)
          & (s == engine.model.body[5]) & (s == engine.model.body[15]))
    return f.build(np.where(ok, s, 0), level) | engine.base


def grid(side, price, toward_profit):
    # The cap rounds toward profit. A trailing order rounds away from the quote.
    ticks = side * price * 100
    return side * (math.ceil(ticks - EPS) if toward_profit else math.floor(ticks + EPS)) / 100


class FrequencyBook(ManagedBook):
    def __init__(self, rules, *, limit, scale=10, high=True, trail=True, fixed=False, cost=1):
        if limit not in LIMITS or scale not in (1, 10) or (fixed and scale != 10):
            raise ValueError("Bad experiment configuration")
        super().__init__(rules, 2, cost, 1000., .10 * scale, 500, trail, False)
        self.limit, self.scale, self.high_rate, self.fixed = limit, scale, high, fixed

    def enter(self, minute, plan, close, bid, ask):
        self.through(self.attempt)
        if self.losses >= (30 if self.high_rate else 3) or self.entries >= (80 if self.high_rate else 8):
            return "daily"
        if minute == self.last_exit or minute - self.last_entry < 180:
            return "spacing"
        if len(self.active) >= self.slots:
            return "full"
        side = plan.side
        mark = bid if side == 1 else ask
        for p in self.active:
            if p.side != side or side * (mark - p.entry) + EPS < .25 * p.risk:
                return "no_add"
        quote = prices(plan, close, bid, ask, self.rules.reward)
        if isinstance(quote, str):
            return quote
        entry, structural, target = quote
        equity = self.equity(bid, ask)
        basis = min(equity, self.balance)
        fill = entry + side * self.slip
        reserve = self.slip + self.fee
        original_loss = side * (fill - structural) + reserve
        original_steps = math.floor(.001 * max(0., basis) / original_loss * 100 + 1.e-10)
        lots = 2.28 if self.fixed else min(MAX_LOT, original_steps * self.scale / 100)
        if lots < MIN_LOT:
            return "volume"
        per_lot = entry / self.leverage
        friction = ask - bid + self.slip + reserve
        if lots * (per_lot + friction) > equity - self.margin() + EPS:
            return "margin"
        allocation = basis * self.risk_pct / 100 if self.limit == "budget" else lots * per_lot
        cap = .60 * allocation
        cap_stop = grid(side, fill - side * (cap / lots - reserve), True)
        stop = side * max(side * structural, side * cap_stop)
        risk = side * (entry - stop)
        target = side * min(side * target, side * grid(side, entry + side * 2 * risk, False))
        if min(side * (mark - stop), side * (target - mark)) < .20 - EPS:
            return "cap_distance"
        planned = lots * (side * (fill - stop) + reserve)
        if planned > cap + EPS or side * (target - fill) <= reserve or risk <= 0:
            return "cap_cost"
        p = Ticket(side, fill, stop, target, minute, bool(self.active), stop, lots, lots, per_lot)
        p.period = plan.period
        p.planned, p.cap = planned, cap
        p.friction = friction * lots
        p.tightened = side * (stop - structural) > EPS
        self.active.append(p)
        self.max_stop_budget_pct = max(self.max_stop_budget_pct, 100 * planned / basis)
        self.mark(self.equity(bid, ask))
        self.entries += 1
        self.last_entry = minute

    def manage(self, minute, bid, ask):
        if not self.trail:
            return
        for p in self.active:
            s = p.side
            mark = bid if s == 1 else ask
            net = s * (mark - p.entry) - self.slip - self.fee
            if minute <= p.opened or net < .21 - EPS:
                continue
            stop = grid(s, mark - s * max(.20, net / 2), False)
            if (s * (stop - p.stop) > EPS and s * (stop - p.entry) >= self.slip + self.fee + .01 - EPS
                    and min(s * (mark - stop), s * (p.target - mark)) >= .20 - EPS):
                p.stop = stop
                self.trail_updates += 1

    def finish(self, minute, event):
        p = event[-1]
        super().finish(minute, event)
        self.ledger[-1].update(cap=p.cap, planned=p.planned, friction=p.friction,
                               tightened=p.tightened, margin=p.margin_per_lot * p.lots)


def run(m, plans, rules, start, end, *, ledger=None, spread=.22, ticks=None, delay=0, **params):
    book = FrequencyBook(rules, **params)
    result = replay(book, m, plans, start, end, ticks=ticks, delay=delay, spread=spread, ledger=ledger)
    rows = book.ledger
    trailed = [t for t in rows if t["sl"] != t["original_sl"]]
    caught = [t for t in trailed if t["reason"] in ("stop", "tie_stop")]
    n = len(rows)
    costs = sum(t["friction"] for t in rows)
    if abs(sum(t["usd"] for t in rows) - result["net_usd"]) > 1e-5:
        raise ValueError("Ledger mismatch")
    if any(t["planned"] > t["cap"] + EPS for t in rows):
        raise ValueError("Invalid initial cap")
    result.pop("branches")
    return dict(result, limit=book.limit, scale=book.scale, high=book.high_rate,
                fixed=book.fixed, trail=book.trail, per_day=round(n / result["days"], 6),
                average_lots=round(sum(t["lots"] for t in rows) / n, 6) if n else None,
                estimated_cost=round(costs, 6), cost_per_trade=round(costs / n, 6) if n else None,
                peak_margin_usd=round(book.peak_margin, 6),
                tightened=sum(t["tightened"] for t in rows), trail_updates=book.trail_updates,
                trailed=len(trailed), trailing_exits=len(caught),
                protected_wins=sum(t["usd"] > 0 for t in caught),
                cap_breaches=sum(-t["usd"] > t["cap"] + EPS for t in rows),
                worst_trade=round(min((t["usd"] for t in rows), default=0.), 6),
                last_trade=date_label(rows[-1]["opened"]) if rows else None)


def select(engine, start):
    trials = []
    for step in range(9):
        plans = reversals(engine, step)
        row = dict(step=step)
        for limit in LIMITS:
            r = run(engine.f.m, plans, RULES, start, MAY, limit=limit)
            row[limit] = r["closed"]
            row["days"] = r["days"]
        row["error"] = round(sum(abs(row[k] / row["days"] - TARGET) for k in LIMITS) / 2, 6)
        trials.append(row)
        print(row, flush=True)
    step = min(trials, key=lambda row: (row["error"], -row["step"]))["step"]
    return dict(step=step, counts=trials, plan_sha256=hashlib.sha256((DOC/"PLAN.md").read_bytes()).hexdigest())


def verify_control(m, base, a, b):
    ref = json.loads((STUDY / "validation.json").read_bytes())["results"]["round19"]["groups"]["full"]["base"]
    rows = []
    control = simulate(m, base, RULES, a, b, ledger=rows)
    if any(v != ref[k] for k, v in control.items()):
        raise ValueError("Original baseline was not reproduced")
    gross_cost = sum(r["lots"] * .49 for r in rows)
    return dict(control, per_day=control["closed"] / control["days"], estimated_cost=gross_cost,
                cost_per_trade=gross_cost / control["closed"], average_lots=gross_cost / .49 / control["closed"])


def evaluate(engine, a, b, selection, ticks):
    m = engine.f.m
    summary = {"round19": verify_control(m, engine.base, a, b)}
    details = []
    for limit in LIMITS:
        summary["original_" + limit] = run(m, engine.base, RULES, a, b, high=False, limit=limit)
    for name, step in [("selected", selection["step"]), ("faster", 5)]:
        plans = reversals(engine, step)
        for limit in LIMITS:
            for test, x, y, options in [
                ("full", a, b, {}),
                ("no_trail", a, b, dict(trail=False)),
                ("one_x", a, b, dict(scale=1)),
                ("fixed", a, b, dict(fixed=True)),
                ("later", MAY, b, {}),
                ("wide", a, b, dict(spread=.32)),
                ("stress", a, b, dict(cost=2)),
                ("ticks", TICK_START, END, dict(ticks=ticks)),
                ("delay", TICK_START, END, dict(ticks=ticks, delay=1)),
            ]:
                name_id = "_".join([name, limit, test])
                rows = []
                r = run(m, plans, RULES, x, y, limit=limit, ledger=rows, **options)
                summary[name_id] = r
                print(name_id, r["closed"], r["per_day"], r["net_usd"], r["equity_drawdown_pct"],
                      r["cost_per_trade"], r["last_trade"], flush=True)
                if test == "full" or (name == "faster" and test == "ticks"):
                    for row in rows:
                        details.append(dict(scenario=name_id,
                            source="R19" if int(np.searchsorted(m["time"], row["opened"])) in engine.base else "reversal",
                            **row))
    return summary, details


def save(summary, details):
    fields = ["days", "closed", "per_day", "active_days", "wins", "average_lots", "cost_per_trade",
              "estimated_cost", "net_usd", "balance", "equity_drawdown_pct", "profit_factor_usd",
              "worst_trade", "cap_breaches", "trailed", "trailing_exits", "protected_wins", "last_trade"]
    def write_csv(name, keys, rows):
        with (DOC / name).open("w", newline="", encoding="utf8") as f:
            writer = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)
    write_csv("comparison.csv", ["scenario", *fields], [dict(scenario=k, **v) for k,v in summary.items()])
    from datetime import datetime, timezone
    def stamp(t):
        # The broker label has no timezone. UTC here only decodes its raw integer.
        return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d %H:%M")
    for row in details:
        for k in ("opened", "closed"):
            row[k] = stamp(row[k])
        for k in tuple(row):
            if isinstance(row[k], float):
                row[k] = round(row[k], 8)
    for suffix, filename in [("_full", "trades.csv"), ("_ticks", "tick-check.csv")]:
        write_csv(filename, list(details[0]), [t for t in details if t["scenario"].endswith(suffix)])
    hashes = {n: hashlib.sha256((DOC / n).read_bytes()).hexdigest()
              for n in ("PLAN.md", "selection.json", "FOLLOWUP.md", "comparison.csv", "trades.csv", "tick-check.csv")}
    (DOC/"validation.json").write_bytes(encode(dict(hashes=hashes, results=summary)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--select", action="store_true", help="Write first-period count selection once")
    args = parser.parse_args()
    engine, _, a, b = extension()
    selection = select(engine, a)
    if args.select:
        with (DOC / "selection.json").open("xb") as f:
            f.write(encode(selection))
    else:
        if (DOC / "selection.json").read_bytes() != encode(selection):
            raise ValueError("Count selection changed")
        _, ticks, _ = load_inputs()
        save(*evaluate(engine, a, b, selection, ticks))
