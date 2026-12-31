"""M1 gold rounds 11 to 20. Only fully closed broker candles can affect plans."""
import argparse
import hashlib
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_trials import (Features, load_inputs, load_transfer, TRANSFER_START, TRANSFER_END,
                       TRANSFER_SPREAD, DATA, START, DEC, END, ROOT, TICK_START, encode, fixtures)
from m1_extra_day import append_day
from m1_sizing import simulate
from replay_m1_swing import Rules

REPORT = ROOT / "docs/research/m1-refine-2026-12-17"
PRIVATE = DATA.parent / REPORT.name
DAY = 86400


def completed(feat, n, back=0):
    """Aligned OHLC as of entry, using the 200 continuous minutes checked by candidate_indices."""
    if n not in (5, 15, 30) or back < 0 or (back + 2) * n - 1 > 200:
        raise ValueError("Outside contiguous history")
    m, i = feat.m, feat.i
    end = i - (m["time"][i] // 60 % n) - back * n
    low, high = feat.bounds(m, end, n)
    return m["open"][end - n], high, low, m["close"][end - 1]


TRIALS = {
    10: ("Prior confirmation model", 1.5, 15),
    11: ("Require the M5 candle body to agree with the proposed trade", 1.5, 15),
    12: ("Apply M5 direction only to failed breakouts and restore quiet pullbacks", 1.5, 15),
    13: ("Use M15 confirmation for failed breakouts in place of M5", 1.5, 15),
    14: ("Compare M30 directional context for failed breakouts", 1.5, 15),
    15: ("Fade only after an M30 move in the direction of the failed breakout", 1.5, 15),
    16: ("Require both M15 and M30 to support the move that failed", 1.5, 15),
    17: ("Extend breakout confirmation to all three intermediate timeframes", 1.5, 15),
    18: ("Keep round 16 entries and raise the target cap to two times initial risk", 2, 15),
    19: ("Give the two-risk target up to 30 minutes to fill", 2, 30),
    20: ("Test a 2.5-risk target cap with the same 30-minute expiry", 2.5, 30),
}


class Refine:
    def __init__(self, feat):
        self.feat = feat
        self.control = feat.signals(10)
        self.idx = {int(i): x for x, i in enumerate(feat.i)}
        self.body = {}
        for n in (5, 15, 30):
            o, _, _, c = completed(feat, n)
            self.body[n] = np.sign(c - o)

    def plans(self, trial):
        if trial == 10:
            return self.control
        if trial == 11:
            return {i: p for i, p in self.control.items() if self.body[5][self.idx[i]] == p.side}
        if trial == 12:
            return {i: p for i, p in self.control.items() if p.period or self.body[5][self.idx[i]] == p.side}
        if trial == 13:
            return {i: p for i, p in self.control.items() if p.period or self.body[15][self.idx[i]] == p.side}
        if trial == 14:
            return {i: p for i, p in self.control.items() if p.period or self.body[30][self.idx[i]] == p.side}
        if trial == 15:
            return {i: p for i, p in self.control.items() if p.period or self.body[30][self.idx[i]] == -p.side}
        if trial == 16:
            return {i: p for i, p in self.plans(15).items() if p.period or self.body[15][self.idx[i]] == -p.side}
        if trial == 17:
            return {i: p for i, p in self.plans(16).items() if p.period or self.body[5][self.idx[i]] == -p.side}
        if trial in (18, 19, 20):
            return self.plans(16)
        raise ValueError(trial)


def rules(trial):
    return Rules(False, *TRIALS[trial][1:])


def development(bars):
    return Refine(Features({key: rows[rows["time"] < DEC] for key, rows in bars.items()}))


def evaluate(engine, trial, start, end, **kwargs):
    return simulate(engine.feat.m, engine.plans(trial), rules(trial), start, end, **kwargs)


def compare(engine, trial):
    base, stress = (evaluate(engine, trial, START, DEC, cost=x) for x in (1, 2))
    eligible = (base["closed"] >= 30 and base["active_days"] >= 15 and base["buy"]["n"] > 0
                and base["sell"]["n"] > 0 and all(base["month_n"].get(m, 0) >= 5
                                                  for m in ("2026-09", "2026-10", "2026-11")))
    dd = max(base["equity_drawdown_pct"], stress["equity_drawdown_pct"])
    score = min(base["return_pct"], stress["return_pct"]) / max(.1, dd)
    print(trial, base["closed"], base["return_pct"], stress["return_pct"], dd, round(score, 4), eligible)
    return dict(trial=trial, name=TRIALS[trial][0], base=base, stress=stress,
                worst_dd_pct=dd, eligible=eligible, score=score)


def select(engine):
    rows = [compare(engine, n) for n in TRIALS]
    choice = max((r for r in rows if r["eligible"]), key=lambda r: (
        r["score"], r["base"]["return_pct"], -r["worst_dd_pct"], -r["trial"]))
    return dict(plan_sha256=hashlib.sha256((REPORT / "PLAN.md").read_bytes()).hexdigest(),
                selected=choice["trial"], development=rows)


def validate(bars, ticks, audit, selection, export):
    trial = selection["selected"]
    extended, extra = append_day(bars)
    other, metadata = load_transfer()
    broker, transfer = Refine(Features(extended)), Refine(Features(other))
    if export:
        PRIVATE.mkdir(parents=True, exist_ok=True)
        for model, name in ((broker, "confirmation.json"), (transfer, "transfer.json")):
            fixtures(model.feat, model.plans(trial), PRIVATE / name)

    cases = []
    for source, engine, start, end, tape, spread in [
        ("development", broker, START, DEC, None, .22),
        ("december", broker, DEC, END, None, .22),
        ("tick_dates_m1", broker, TICK_START, END, None, .22),
        ("ticks", broker, TICK_START, END, ticks, .22),
        ("transfer", transfer, TRANSFER_START, TRANSFER_END, None, TRANSFER_SPREAD),
        ("extra_day", broker, END, END + DAY, None, .22),
        ("full_broker", broker, START, END + DAY, None, .22),
    ]:
        settings = [(1, 2, 0), (2, 2, 0), (1, 1, 0)]
        if tape is not None:
            settings.extend([(1, 2, 1), (1, 2, 5)])
        for n in dict.fromkeys((10, trial)):
            for cost, slots, delay in settings:
                result = evaluate(engine, n, start, end, cost=cost, slots=slots,
                                  ticks=tape, delay=delay, spread=spread)
                if source == "development" and slots == 2:
                    expected = next(row for row in selection["development"] if row["trial"] == n)
                    if result != expected["base" if cost == 1 else "stress"]:
                        raise ValueError("Later data changed development results")
                cases.append(dict(source=source, trial=n, **result))
                print(source, n, cost, slots, delay, result["closed"], result["return_pct"],
                      result["equity_drawdown_pct"])

    sizing = []
    for source, engine, start, end, spread in [
        ("full_broker", broker, START, END + DAY, .22), ("december", broker, DEC, END, .22),
        ("transfer", transfer, TRANSFER_START, TRANSFER_END, TRANSFER_SPREAD)
    ]:
        for initial in (100, 1000, 10000):
            for risk in (.05, .10, .20):
                result = evaluate(engine, trial, start, end, spread=spread, initial=initial, risk_pct=risk)
                sizing.append(dict(source=source, trial=trial, **result))
    primary = [c for c in cases if c["trial"] == trial and c["slots"] == 2 and c["delay"] == 0]
    checks = [c for c in primary if c["source"] in ("december", "ticks", "transfer")]
    screens = dict(enough_trades=len(checks) == 6 and all(c["closed"] >= 10 for c in checks),
                   profitable_checks=all(c["return_pct"] > 0 for c in checks),
                   development_ex_best_day=all(c["ex_best_day_usd"] > 0 for c in primary
                                               if c["source"] == "development"),
                   equity_drawdown=all(c["equity_drawdown_pct"] <= 2 for c in primary))
    return dict(selection_sha256=hashlib.sha256(encode(selection)).hexdigest(),
                selected=trial, screens=screens, passed=all(screens.values()), broker=audit, extra_day=extra,
                transfer=metadata, cases=cases, sizing=sizing)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("trial", type=int, nargs="?", choices=TRIALS)
    action.add_argument("--freeze", action="store_true")
    action.add_argument("--validate", action="store_true")
    parser.add_argument("--fixtures", action="store_true")
    args = parser.parse_args()
    if args.fixtures and not args.validate:
        parser.error("--fixtures requires --validate")
    bars, ticks, audit = load_inputs()
    engine = development(bars)
    if args.trial is not None:
        print(encode(compare(engine, args.trial)).decode())
    else:
        choice = select(engine)
        path = REPORT / "selection.json"
        print("Selected", choice["selected"])
        if args.freeze and not path.exists():
            with path.open("xb") as stream:
                stream.write(encode(choice))
        if args.freeze or args.validate:
            if not path.exists() or path.read_bytes() != encode(choice):
                raise ValueError("Frozen development results missing or changed")
        if args.validate:
            results = validate(bars, ticks, audit, choice, args.fixtures)
            (REPORT / "validation.json").write_bytes(encode(results))
            print("Screens", results["screens"])
