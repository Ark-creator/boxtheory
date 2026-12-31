"""Closed-bar XAUUSD strategy trials. The development path excludes all extra dates."""
import argparse
import csv
import hashlib
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_refine import (DEC, START, END, DAY, ROOT, DATA, TICK_START, TRANSFER_START,
                       TRANSFER_END, TRANSFER_SPREAD, Refine, Features, fixtures,
                       load_inputs, load_transfer, development, encode)
from check_m1_history import date_label
from m1_activity import variants
from m1_managed import simulate
from m1_setups import window
from replay_m1_swing import Rules

STUDY = ROOT / "docs/research/m1-evidence-2026-12-26"
CONTROLS = ("round19", "local15", "trailing")
TRIALS = {
    1: "Confirmed Bollinger continuation with H1/H4 agreement",
    2: "Require a contraction in relative band width before continuation",
    3: "Fade an outside close only after an M1 close back inside the breached band",
    4: "Require a five-minute shock of 2.5 prior ATR and a one-quarter retracement",
    5: "Only reverse shocks back toward the SMA100 and SMA200 trend",
    6: "Limit aligned shock reversals to the afternoon high-volatility session",
    7: "Use five basis points of price instead of a fixed dollar ATR threshold for the extra trades",
    8: "Allow additional Local 15 reversals when they also agree with the longer MA trend",
    9: "Use additional trend-aligned range failures only before the afternoon shock window",
    10: "Also require an afternoon reversal to close through the previous candle body midpoint",
}


class Research:
    def __init__(self, model):
        self.model = model
        self.f = f = model.feat
        self.base = model.plans(19)
        self.local = variants(model)["local15"]
        self.extra = {i:p for i,p in self.local.items() if i not in self.base}
        self.idx = model.idx
        m = f.m
        tr = np.maximum(m["high"][1:], m["close"][:-1]) - np.minimum(m["low"][1:], m["close"][:-1])
        self.before = np.round(window(tr, 14).mean(axis=1)[f.i - 21], 8)
        self.origin = m["close"][f.i - 7]
        self.move = f.pc - self.origin
        self.hour = m["time"][f.i] % DAY // 3600
        # 20 bars ending on i-2, then wait for a confirming i-1 close.
        prices = window(m["close"], 20)[f.i - 21]
        self.mid = prices.mean(axis=1)
        self.sd = prices.std(axis=1)
        self.band_side = np.sign(f.pc - self.mid).astype(int)
        self.band = np.round(self.mid + 2 * self.band_side * self.sd, 8)
        self.outside = self.band_side * (f.pc - self.band) > 0

    def plans(self, n):
        f = self.f
        if n == "round19":
            return self.base
        if n in ("local15", "trailing"):
            return self.local
        if n == 1:
            s = f.trend
            follow = ((self.band_side == s) & self.outside & (s * (f.pc - f.po) > 0)
                      & (s * (f.c - f.o) > 0) & (s * (f.c - f.pc) > 0))
            return f.build(np.where(follow, s, 0), self.band) | self.base
        if n == 2:
            prices = window(f.m["close"], 20)
            recent, prior = prices[f.i - 22], prices[f.i - 42]
            narrow = recent.std(axis=1) / recent.mean(axis=1) <= .75 * prior.std(axis=1) / prior.mean(axis=1)
            return {i:p for i,p in self.plans(1).items() if i in self.base or narrow[self.idx[i]]}
        if n == 3:
            s = self.band_side
            reverse = (self.outside & (s*(f.pc-f.po) > 0) & (s*(f.c-f.o) < 0)
                       & (s*(f.c-self.band) < 0) & (s*(f.c-self.mid) > 0))
            return f.build(np.where(reverse, -s, 0), self.band) | self.base
        if n == 4:
            s = np.sign(self.move).astype(int)
            turn = ((abs(self.move) + 1e-9 >= 2.5 * self.before) & (s*(f.pc-f.po) > 0)
                    & (s*(f.c-f.o) < 0) & (s*(f.pc-f.c) + 1e-9 >= .25*abs(self.move)))
            return f.build(np.where(turn, -s, 0), self.origin) | self.base
        if n == 5:
            fast = f.avg(f.m, f.i, 100)
            slow = f.avg(f.m, f.i, 200)
            aligned = np.sign(fast - slow)
            return {i:p for i,p in self.plans(4).items() if i in self.base or aligned[self.idx[i]] == p.side}
        if n == 6:
            return {i:p for i,p in self.plans(5).items() if i in self.base or
                    (self.hour[self.idx[i]] >= 14 and p.atr >= 2)}
        if n == 7:
            return {i:p for i,p in self.plans(5).items() if i in self.base or
                    (self.hour[self.idx[i]] >= 14 and p.atr + 1e-9 >= .0005*f.c[self.idx[i]])}
        if n == 8:
            direction = np.sign(f.avg(f.m, f.i, 100) - f.avg(f.m, f.i, 200))
            return {i:p for i,p in self.extra.items() if direction[self.idx[i]] == p.side} | self.plans(7)
        if n == 9:
            afternoon = self.plans(7)
            return {i:p for i,p in self.plans(8).items() if i in afternoon or self.hour[self.idx[i]] < 14}
        if n == 10:
            midpoint = (f.po + f.pc) / 2
            return {i:p for i,p in self.plans(9).items() if i in self.base or self.hour[self.idx[i]] < 14
                    or p.side*(f.c[self.idx[i]]-midpoint[self.idx[i]]) > 1e-9}
        raise ValueError(n)


def measure(engine, name, plans, start, end, *, balances=None, **opts):
    ledger = []
    result = simulate(engine.f.m, plans, Rules(False, 2, 30), start, end, ledger=ledger,
                      trail=name == "trailing", **opts)
    if result["closed"] + sum(result["skipped"].values()) != result["signals"]:
        raise ValueError("Unaccounted signals")
    if balances is not None:
        changes = Counter()
        for trade in ledger:
            if trade["closed"] // DAY != trade["opened"] // DAY:
                raise ValueError("An overnight position would require intraday pricing")
            changes[trade["closed"] // DAY] += trade["usd"]
        running = result["initial"]
        for day in np.unique(engine.f.m["time"] // DAY):
            running += changes[day]
            balances[date_label(day * DAY)] = round(running, 6)
        if abs(running - result["balance"]) > 1e-5:
            raise ValueError("Daily account reconciliation failed")
    core = {int(engine.f.m["time"][i]) for i in engine.base}
    extra = [t for t in ledger if t["opened"] not in core]
    return dict(result, per_day=round(result["closed"] / result["days"], 5),
                extra_count=len(extra), extra_net=round(sum(t["usd"] for t in extra), 6))


def trial(engine, n):
    plans = engine.plans(n)
    cases = {k: measure(engine, n, plans, START, DEC, **options)
             for k, options in [("base", {}), ("stress", {"cost": 2}), ("wide", {"spread": .32})]}
    b = cases["base"]
    dd = max(r["equity_drawdown_pct"] for r in cases.values())
    score = min(r["net_usd"] for r in cases.values())
    active = b["closed"] >= 2*b["days"]
    eligible = (active and b["active_days"] >= 30 and b["buy"]["n"] and b["sell"]["n"]
                and dd <= 2 and score > 0
                and all(b["month_usd"].get(k, 0) > 0 for k in ("2026-09", "2026-10", "2026-11")))
    print(n, b["closed"], b["per_day"], *(round(r["net_usd"], 3) for r in cases.values()),
          "maxDD", round(dd,3), "eligible", bool(eligible), "extra", b["extra_count"], b["extra_net"],
          "months", b["month_usd"])
    return dict(name=TRIALS.get(n, n), active=active, eligible=bool(eligible), worst_dd=dd,
                score=score, **cases)


def select(bars):
    engine = Research(development(bars))
    if list(TRIALS) != list(range(1, 11)):
        raise ValueError("Exactly ten trials required")
    controls = {name: trial(engine, name) for name in CONTROLS}
    rounds = {str(n): trial(engine, n) for n in TRIALS}
    ranked = sorted(rounds, key=lambda n: (-rounds[n]["score"], rounds[n]["worst_dd"], int(n)))
    eligible = [k for k in ranked if rounds[k]["eligible"]]
    chosen = (eligible or [k for k in ranked if rounds[k]["active"]] or ranked)[0]
    return dict(plan_sha256=hashlib.sha256((STUDY/"PLAN.md").read_bytes()).hexdigest(),
                selected=int(chosen), qualified=bool(eligible), controls=controls, rounds=rounds)


def freeze(selection):
    path = STUDY / "selection.json"
    if not path.exists():
        with path.open("xb") as stream:
            stream.write(encode(selection))
    if path.read_bytes() != encode(selection):
        raise ValueError("Earlier frozen selection differs")
    print("Selected", selection["selected"], "SHA256", hashlib.sha256(path.read_bytes()).hexdigest())


def export_fixtures(engine, tag, chosen):
    folder = DATA.parent / STUDY.name
    folder.mkdir(parents=True, exist_ok=True)
    for n in ("round19", "local15", chosen):
        key = f"round{n}" if isinstance(n, int) else n
        fixtures(engine.f, engine.plans(n), folder / f"{key}-{tag}.json")


def extension():
    from m1_history_extension import EXT_START, EXT_END, load_extension
    full, audit = load_extension()
    model = Research(Refine(Features(full)))
    if len(model.f.i) != audit["decision_minutes"]:
        raise ValueError("Missing study decisions")
    return model, audit, EXT_START, EXT_END


def validate(selection, ticks, original, export=False):
    if (STUDY / "selection.json").read_bytes() != encode(selection):
        raise ValueError("Selection does not match the frozen development metrics")
    chosen = selection["selected"]
    broker, audit, start, end = extension()
    other, meta = load_transfer()
    transfer = Research(Refine(Features(other)))
    if export:
        export_fixtures(broker, "broker", chosen)
        export_fixtures(transfer, "transfer", chosen)
    results, balances = {}, {}
    for n in (chosen, *CONTROLS):
        key = f"round{n}" if n==chosen else n
        plans = {e:e.plans(n) for e in (broker, transfer)}
        groups = {}
        for period, engine, first, last, tape, spread in (
            ("development", broker, START, DEC, None, .22),
            ("earlier", broker, start, START, None, .22),
            ("december", broker, DEC, END + DAY, None, .22),
            ("new", broker, END + DAY, end, None, .22),
            ("ticks", broker, TICK_START, END, ticks, .22),
            ("transfer", transfer, TRANSFER_START, TRANSFER_END, None, TRANSFER_SPREAD),
            ("full", broker, start, end, None, .22),
        ):
            group = groups[period] = {}
            options = {"base": {}, "stress": {"cost": 2}}
            if tape is not None:
                options["delay"] = {"delay": 1}
            elif engine is broker:
                options["wide"] = {"spread": .32}
            for tag, kw in options.items():
                series = balances.setdefault(key, {}) if (period,tag)==("full","base") else None
                r = measure(engine, n, plans[engine], first, last, balances=series,
                            **({"spread": spread, "ticks": tape} | kw))
                if period == "development":
                    prior = (selection["rounds"][str(chosen)] if n == chosen else selection["controls"][n])
                    if r != prior[tag]:
                        raise ValueError("Extending the data changed the development results")
                group[tag] = r
            b = group["base"]
            print(n, period, b["closed"], b["per_day"], b["net_usd"], b["equity_drawdown_pct"],
                  "stress", group["stress"]["net_usd"], "delay/wide",group.get("delay",group.get("wide",{})).get("net_usd"))
        checks = [groups[k][c] for k in ("earlier","december","ticks","transfer") for c in ("base","stress")]
        screens = dict(development=selection["qualified"] if n == chosen else selection["controls"][n]["eligible"],
                       trades=all(r["closed"] >= 10 for r in checks),
                       profit=all(r["net_usd"] > 0 for r in checks),
                       drawdown=all(r["equity_drawdown_pct"] <= 2 for r in checks),
                       delayed_tick=groups["ticks"]["delay"]["net_usd"] > 0,
                       later=groups["new"]["base"]["net_usd"] > 0)
        results[key] = dict(passed=all(screens.values()), screens=screens, groups=groups)
    with (STUDY/"daily.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["date", *balances])
        for date in sorted(balances["round19"]):
            writer.writerow([date, *(v[date] for v in balances.values())])
    return dict(selection_sha256=hashlib.sha256(encode(selection)).hexdigest(),
                selected=chosen, original=original, broker=audit, transfer=meta, results=results)


def summary(selection, report):
    fields = ["days", "active_days", "closed", "per_day", "wins", "net_usd", "equity_drawdown_pct",
              "profit_factor_usd", "extra_count", "extra_net", "lot_min", "lot_median", "lot_max",
              "peak_margin_usd", "margin_skips", "max_stop_budget_pct"]
    with (STUDY/"comparison.csv").open("w",newline="",encoding="utf-8") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["name", "period", "cost_model", *fields])
        for key, row in selection["rounds"].items():
            for tag in ("base","stress","wide"):
                writer.writerow(["round"+key,"development",tag,*(row[tag][f] for f in fields)])
        for name, record in report["results"].items():
            for period, cases in record["groups"].items():
                if period=="development" and name not in CONTROLS:
                    continue
                for tag, result in cases.items():
                    writer.writerow([name,period,tag,*(result[f] for f in fields)])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--freeze", action="store_true")
    mode.add_argument("--check", action="store_true")
    parser.add_argument("--fixtures", action="store_true")
    if (args := parser.parse_args()).fixtures and not args.check:
        parser.error("--fixtures requires --check")
    bars, ticks, audit = load_inputs()
    selection = select(bars)
    if args.freeze:
        freeze(selection)
    if args.check:
        results = validate(selection, ticks, audit, args.fixtures)
        (STUDY / "validation.json").write_bytes(encode(results))
        summary(selection, results)
