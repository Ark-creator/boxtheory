"""Offline stability checks on the four archived 2026 MT5 candle ledgers."""
import csv
import hashlib
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from capture_m1_swing import ROOT
from check_m1_history import DAY, date_label, require
from m1_history_extension import CACHE, EXT_START, EXT_END, M1_SHA256

SOURCE = ROOT / "docs/research/m1-lab-mt5-2026-12-26"
DEST = ROOT / "docs/research/m1-adds-mt5-2026-12-26/stability"
NAMES = ("L21", "E06", "L19", "L20")
METRICS = NAMES + tuple("L21-" + name for name in NAMES[1:])
INITIAL, DRAWS, SEED, BLOCK = 1000., 50_000, 20261226, 5


def read(name):
    with (SOURCE / name).open(encoding="utf-8", newline="") as stream:
        return [r for r in csv.DictReader(stream) if r["test"] in NAMES]


def paths():
    """All sessions come from the pinned candle archive, including inactive days."""
    m = np.load(CACHE, allow_pickle=False)
    require(hashlib.sha256(m.tobytes()).hexdigest() == M1_SHA256, "MT5 history changed")
    t = m["time"]
    sessions = np.unique(t[(t >= EXT_START) & (t < EXT_END)] // DAY) * DAY
    dates = np.array(list(map(date_label, sessions)))
    require(len(dates) == 231 and dates[0] == "2026-02-02" and dates[-1] == "2026-12-22",
            "Unexpected replay calendar")
    index = {day: n for n, day in enumerate(dates)}
    controls = {r["test"]: r for r in read("candles.csv") if r["phase"] == "base"}
    pnl = np.zeros((len(dates), len(NAMES)))
    active = np.zeros_like(pnl, dtype=bool)
    trades = read("trades.csv")
    for j, name in enumerate(NAMES):
        rows = sorted((r for r in trades if r["test"] == name), key=lambda r: r["opened"])
        ref = controls[name]
        require(len(rows) == int(ref["closed"]) == len({r["opened"] for r in rows}) and
                len(dates) == int(ref["days"]), f"{name} entries or calendar changed")
        for row in rows:
            day = row["opened"][:10]
            require(day in index and day == row["closed"][:10] and row["closed"] >= row["opened"],
                    f"Unexpected {name} holding period")
            i = index[day]
            if not active[i, j]:
                require(row["context"] == "flat" and
                        abs(float(row["basis"]) - INITIAL - pnl[:i, j].sum()) < 1e-7,
                        f"{name} opening balance mismatch on {day}")
            active[i, j] = True
            pnl[i, j] += float(row["usd"])
        require(active[:, j].sum() == int(ref["active_days"]) == 142 and
                abs(pnl[:, j].sum() - float(ref["net_usd"])) < 1e-6 and
                abs(INITIAL + pnl[:, j].sum() - float(ref["balance"])) < 1e-6,
                f"{name} failed archived balance check")
    balances = INITIAL + pnl.cumsum(axis=0)
    require(np.all(balances > 0), "Nonpositive balance")
    opening = np.vstack([np.full(len(NAMES), INITIAL), balances[:-1]])
    returns = pnl / opening
    np.testing.assert_allclose(INITIAL * np.cumprod(1 + returns, axis=0), balances, atol=1e-8, rtol=0)
    return dates, pnl, returns


def metrics(values):
    """Individual outcomes and the paired L21 advantage, on the same draws."""
    return np.concatenate([values, values[..., :1] - values[..., 1:]], axis=-1)


def compound(returns):
    return INITIAL * (np.prod(1 + returns, axis=0) - 1)


def months(dates, pnl, returns):
    labels = np.array([day[:7] for day in dates])
    unique = np.unique(labels)
    rows, dollar, percent = [], [], []
    for month in unique:
        keep = labels == month
        net = metrics(pnl[keep].sum(axis=0))
        pct = metrics(100 * compound(returns[keep]) / INITIAL)
        dollar.append(net)
        percent.append(pct)
        row = dict(month=month, sessions=int(keep.sum()))
        for k, name in enumerate(METRICS):
            row[name + "_usd"] = round(net[k], 6)
            row[name + ("_pct" if k < len(NAMES) else "_pp")] = round(pct[k], 6)
        rows.append(row)
    np.testing.assert_allclose(np.sum(dollar, axis=0), metrics(pnl.sum(axis=0)), atol=1e-8, rtol=0)
    return rows, labels, unique, np.array(dollar), np.array(percent)


def concentration(dates, pnl, returns, labels, unique, dollar, percent):
    daily = metrics(pnl)
    result = []
    for k, name in enumerate(METRICS):
        top = np.argsort(-daily[:, k], kind="stable")
        best, second = unique[np.argsort(-dollar[:, k], kind="stable")[:2]]
        other_months = ~np.isin(labels, [best, second])
        row = dict(outcome=name, net_usd=round(daily[:, k].sum(), 6),
                   positive_months=int((percent[:, k] > 1e-9).sum()),
                   negative_months=int((percent[:, k] < -1e-9).sum()), months=len(unique),
                   best_month=best, second_best_month=second, worst_month=unique[dollar[:, k].argmin()],
                   top_two_months_original_usd=round(daily[~other_months, k].sum(), 6),
                   without_best_month_net_usd=round(metrics(compound(returns[labels != best]))[k], 6),
                   without_top_2_months_net_usd=round(metrics(compound(returns[other_months]))[k], 6),
                   best_day=dates[top[0]], second_best_day=dates[top[1]],
                   top_two_original_usd=round(daily[top[:2], k].sum(), 6))
        for count in (1, 2, 5, 10):
            keep = np.ones(len(dates), dtype=bool)
            keep[top[:count]] = False
            row[f"without_top_{count}_net_usd"] = round(metrics(compound(returns[keep]))[k], 6)
        result.append(row)
    return result


def resample(returns, starts, block=BLOCK):
    """Compound chronological blocks. Truncate the last one to the original length."""
    n, columns = returns.shape
    require(starts.shape[1] == (n + block - 1) // block and
            np.all((starts >= 0) & (starts <= n - block)), "Invalid block starts")
    blocks = np.lib.stride_tricks.sliding_window_view(1 + returns, block, axis=0)
    growth = blocks.prod(axis=-1)
    totals = np.ones((len(starts), columns))
    for sample in starts[:, :-1].T:
        totals *= growth[sample]
    last = n - block * (starts.shape[1] - 1)
    totals *= blocks[starts[:, -1], :, :last].prod(axis=-1)
    return INITIAL * (totals - 1)


def bootstrap(returns, neutral):
    n = len(returns)
    starts = np.random.default_rng(SEED).integers(0, n-BLOCK+1, size=(DRAWS, (n+BLOCK-1)//BLOCK))
    rows = []
    for scenario in ("observed", "neutralize_two"):
        r = returns.copy()
        if scenario == "neutralize_two":
            r[neutral] = 0.
        actual = metrics(compound(r))
        simulated = metrics(resample(r, starts))
        for k, name in enumerate(METRICS):
            values = simulated[:, k]
            q05, q50, q95 = np.quantile(values, [.05, .50, .95])
            rows.append(dict(scenario=scenario, outcome=name, path_net_usd=round(actual[k], 6),
                             p05_usd=round(q05, 6), p50_usd=round(q50, 6), p95_usd=round(q95, 6),
                             below_zero_pct=round(100 * np.mean(values < 0), 4)))
    return rows


def save(name, rows):
    with (DEST / name).open("w", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    dates, pnl, returns = paths()
    monthly, *groups = months(dates, pnl, returns)
    sensitivity = concentration(dates, pnl, returns, *groups)
    neutral = np.argsort(-(pnl[:, 0] - pnl[:, 1]), kind="stable")[:2]
    samples = bootstrap(returns, neutral)
    DEST.mkdir(parents=True, exist_ok=True)
    save("monthly.csv", monthly)
    save("concentration.csv", sensitivity)
    save("bootstrap.csv", samples)
    method = f"""# Stability of the four MT5 add rules

The [prior base ledger](../../m1-lab-mt5-2026-12-26/trades.csv) covers {dates[0]} through {dates[-1]} on the broker clock. Each rule traded on 142 of 231 sessions. The 89 inactive days per rule contribute zero. Positions close the same day. The first trade's sizing basis matches that day's starting closed balance. Compounding daily net divided by that balance from $1,000 reconstructs every daily close and the [archived totals](../../m1-lab-mt5-2026-12-26/candles.csv).

L19 allows one position. L20, E06 and L21 require existing positions to have gained at least 1, 0.5 and 0.25 times their initial risk, respectively, before adding. Differences always subtract the comparison rule from L21.

* [Months](monthly.csv) shows the original dollar gains and monthly returns. Paired returns are percentage-point differences. December ends on the 22nd.
* [Concentration](concentration.csv) counts months by return sign. Each row ranks dates and months by its own original dollar gain or paired dollar advantage. The removal columns set those dates' returns to zero on both sides before recompounding. This keeps subsequent percentage returns fixed, unlike the [earlier full rerun](../../m1-lab-mt5-2026-12-26/concentration.csv) that recalculated lot sizes and trades.
* [Bootstrap](bootstrap.csv) uses {DRAWS:,} paired paths and NumPy seed {SEED}. Each path draws 47 overlapping five-session blocks with replacement from 227 possible starting positions, preserving order within each block and retaining only the first 231 sessions. Every rule and scenario uses identical dates. Neutralization sets {dates[neutral[0]]} and {dates[neutral[1]]}, the two largest L21 gains over E06, to zero for all rules before sampling.

Percentiles are dollar gains over $1,000 or differences in terminal dollars. The below-zero share counts paths ending below $1,000 for one rule or behind the comparator for a pair. These are conditional simulations of previously selected candle results. The resampling preserves short runs and can repeat rare gains, but breaks longer regimes and gives edge dates less weight. It does not replay execution, margin or lot rounding. The shares do not estimate future probabilities.

The final date matters. L21 trailed E06 by ${pnl[-1, 1] - pnl[-1, 0]:.2f} on {dates[-1]}. Only one five-session block includes that date, versus five for an interior date. This can make the resampled L21 advantage look larger than the historical advantage.
"""
    (DEST / "README.md").write_text(method, encoding="utf-8")
    print("Verified sessions", len(dates), "and wrote", DEST)


if __name__ == "__main__":
    main()
