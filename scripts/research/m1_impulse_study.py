"""Fixed-size-risk, offline comparison of additional entries and position management."""
import argparse
import csv
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_refine import (DEC, START, END, DAY, ROOT, DATA, TICK_START, TRANSFER_START,
                       TRANSFER_END, TRANSFER_SPREAD, Refine, Features, fixtures,
                       load_inputs, load_transfer, append_day, development, encode)
from replay_m1_swing import Rules
from m1_impulse import signals
from m1_managed import simulate

STUDY = ROOT / "docs/research/m1-impulse-2026-12-17"
EXITS = {
    "fixed2": (2, False, False),
    "trail2": (2, True, False),
    "half2": (2, False, True),
    "halftrail2": (2, True, True),
    "fixed3": (3, False, False),
    "halftrail3": (3, True, True),
}
CONTROLS = ("round19-fixed2", "local15-fixed2")


def measure(model, plans, name, start, end, **kwargs):
    entry, exit_name = name.split("-")
    reward, trail, partial = EXITS[exit_name]
    ledger = []
    r = simulate(model.feat.m, plans[entry], Rules(False, reward, 30), start, end,
                 trail=trail, partial=partial, ledger=ledger, **kwargs)
    if (sum(t["partial_lots"] > 0 for t in ledger) != r["partials"] or
            abs(sum(t["usd"] for t in ledger) - r["net_usd"]) > 1e-5 or
            r["max_stop_budget_pct"] > r["risk_pct"] + 1e-8 or
            r["signals"] != r["closed"] + sum(r["skipped"].values())):
        raise ValueError("Sizing, count or partial reconciliation failed")
    return dict(r, trades_per_day=round(r["closed"] / r["days"], 6),
                partial_net_usd=round(sum(t["partial_usd"] for t in ledger), 6))


def select(model):
    plans = signals(model)
    rows = {}
    for key in plans:
        for kind in EXITS:
            name = f"{key}-{kind}"
            base, stress = (measure(model, plans, name, START, DEC, cost=i) for i in (1, 2))
            worst = min(base["net_usd"], stress["net_usd"])
            dd = max(base["equity_drawdown_pct"], stress["equity_drawdown_pct"])
            enough = base["closed"] >= 2 * base["days"]
            qualified = (enough and dd <= 2 and worst > 0 and
                         all(base["month_usd"].get(month, 0.) > 0 for month in ("2026-09", "2026-10", "2026-11")))
            rows[name] = dict(base=base, stress=stress, enough=enough, qualified=qualified, worst=worst, dd=dd)
            print(name, base["closed"], base["net_usd"], stress["net_usd"], round(dd, 3), qualified)
    ranked = sorted(rows, key=lambda name: (-rows[name]["worst"], rows[name]["dd"]))
    eligible = [name for name in ranked if rows[name]["qualified"]]
    selected = eligible[0] if eligible else next(name for name in ranked if rows[name]["enough"])
    new = next((name for name in eligible if name not in CONTROLS), None)
    return dict(plan_sha256=hashlib.sha256((STUDY / "PLAN.md").read_bytes()).hexdigest(),
                selected=selected, qualified=bool(eligible), new=new, development=rows)


def validate(frozen, bars, ticks, audit, export):
    extended, extra = append_day(bars)
    other, metadata = load_transfer()
    broker, transfer = Refine(Features(extended)), Refine(Features(other))
    maps = {model: signals(model) for model in (broker, transfer)}
    if export:
        folder = DATA.parent / STUDY.name
        folder.mkdir(parents=True, exist_ok=True)
        for model, tag in ((broker, "broker"), (transfer, "transfer")):
            for key, plans in maps[model].items():
                fixtures(model.feat, plans, folder / f"{key}-{tag}.json")
    results = {}
    # Preserve the preselected comparison. Also show the development leader
    # with no activity requirement, and fixed examples of the other controls
    # so that each proposed change can be inspected without reselection.
    leader = max(frozen["development"], key=lambda k: frozen["development"][k]["worst"])
    diagnostics = [leader, "breakout-fixed2", "momentum-fixed2", "local15-half2", "local15-halftrail2"]
    for name in dict.fromkeys([*CONTROLS, frozen["selected"], frozen["new"], *diagnostics]):
        if not name:
            continue
        groups = {}
        for period, model, start, end, tape, spread in (
            ("development", broker, START, DEC, None, .22),
            ("december", broker, DEC, END + DAY, None, .22),
            ("ticks", broker, TICK_START, END, ticks, .22),
            ("transfer", transfer, TRANSFER_START, TRANSFER_END, None, TRANSFER_SPREAD),
            ("broker", broker, START, END + DAY, None, .22),
        ):
            cases = {"base": {}, "stress": {"cost": 2}}
            if period == "broker":
                cases.update(wider={"spread": .32}, lower_leverage={"leverage": 100})
            if tape is not None:
                cases["delay"] = {"delay": 1}
            groups[period] = {}
            for key, kwargs in cases.items():
                options = {"spread": spread, "ticks": tape} | kwargs
                r = measure(model, maps[model], name, start, end, **options)
                if period == "development" and r != frozen["development"][name][key]:
                    raise ValueError("Development changed with later history")
                groups[period][key] = r
                print(name, period, key, r["closed"], r["net_usd"], r["equity_drawdown_pct"],
                      r["peak_margin_usd"], r["partials"], r["trailing_exits"])
        checks = [groups[g][k] for g in ("december", "ticks", "transfer") for k in ("base", "stress")]
        screens = dict(development=frozen["development"][name]["qualified"],
                       count=all(r["closed"] >= 10 for r in checks),
                       net=all(r["net_usd"] > 0 for r in checks),
                       drawdown=all(r["equity_drawdown_pct"] <= 2 for r in checks),
                       delay=groups["ticks"]["delay"]["net_usd"] > 0)
        results[name] = dict(screens=screens, passed=all(screens.values()), groups=groups)
    return dict(selection_sha256=hashlib.sha256(encode(frozen)).hexdigest(), selected=frozen["selected"],
                broker=audit, extra_day=extra, transfer=metadata, results=results)


def summary(frozen, validation):
    keys = ["closed", "trades_per_day", "wins", "net_usd", "equity_drawdown_pct", "lot_median",
            "partials", "partial_net_usd", "trail_updates", "trailing_exits", "peak_margin_usd",
            "peak_usage_pct", "margin_skips", "leverage"]
    with (STUDY / "comparison.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["model", "period", "scenario", *keys])
        for name, row in frozen["development"].items():
            for key in ("base", "stress"):
                writer.writerow([name, "development", key, *(row[key][k] for k in keys)])
        for name, record in validation["results"].items():
            for period, cases in record["groups"].items():
                if period != "development":
                    for key, r in cases.items():
                        writer.writerow([name, period, key, *(r[k] for k in keys)])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--freeze", action="store_true")
    mode.add_argument("--check", action="store_true")
    parser.add_argument("--fixtures", action="store_true")
    args = parser.parse_args()
    if args.fixtures and not args.check:
        parser.error("--fixtures requires --check")
    bars, ticks, audit = load_inputs()
    frozen = select(development(bars))
    path = STUDY / "selection.json"
    if args.freeze and not path.exists():
        with path.open("xb") as stream:
            stream.write(encode(frozen))
    if args.freeze or args.check:
        if not path.exists() or path.read_bytes() != encode(frozen):
            raise ValueError("Frozen selection missing or different")
    print("Selected", frozen["selected"], "qualified", frozen["qualified"], "new", frozen["new"])
    if args.check:
        validation = validate(frozen, bars, ticks, audit, args.fixtures)
        (STUDY / "validation.json").write_bytes(encode(validation))
        summary(frozen, validation)
