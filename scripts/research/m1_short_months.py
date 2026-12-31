"""Re-run the short-period cases from flat on complete MT5 calendar windows."""
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from statistics import median

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import m1_exposure
from m1_calendar import EPOCH, INITIAL, TARGET, _advance
from m1_short import (BY_CODE, DAY, DOC, EXT_END, engine, features, origin, read,
                      require, save, simulate)

CODES = ("R02", "S06", "S07", "W10")
COUNTS = {1: 210, 2: 189}


def continuous():
    """Check realized balances in saved exit order, retaining same-minute ticket order."""
    trades = read("trades", DOC)
    baseline = {r["code"]: r for r in read("candles", DOC) if r["phase"] == "base"}
    for code in CODES:
        group = [r for r in trades if r["code"] == code]
        result = baseline[code]
        require(len(group) == int(result["closed"]), "Missing base trades")
        balance, first, amount, last = Decimal(INITIAL), "", None, ""
        for ticket in group:
            require(last <= ticket["closed"], "Unordered ledger exits")
            last = ticket["closed"]
            balance += Decimal(ticket["usd"])
            if not first and balance >= TARGET:
                first, amount = last, round(balance, 6)
        require(abs(float(balance) - float(result["balance"])) < 1e-5 and
                first == result["first_double"], "Base balance or first crossing disagrees")
        print(code, "continuous first double", first or "never", amount or "",
              "end", round(balance, 6), flush=True)


def calendar(days, name):
    """Use the same broker start days and exclusive calendar endpoints as exposure.windows."""
    expected = [(int(r["months"]), r["start"], r["end_exclusive"])
                for r in read("windows-" + name, m1_exposure.DOC) if float(r["risk_pct"]) == .5]
    periods = []
    for d in days:
        start = EPOCH + timedelta(days=d)
        for n in COUNTS:
            end = _advance(start, n)
            until = (end - EPOCH).days * DAY
            if until <= EXT_END:
                periods.append((n, start.isoformat(), end.isoformat(), d * DAY, until))
    require([p[:3] for p in periods] == expected, "Calendar changed from m1_exposure")
    for n, count in COUNTS.items():
        require(len({p[1] for p in periods if p[0] == n}) == count, "Calendar count mismatch")
    return periods


def windows(code):
    study = engine(m1_exposure.load_extension()[0], EXT_END)
    data, case, m = features(study), BY_CODE[code], study.f.m
    days = np.unique(m["time"] // DAY).tolist()
    require(len(days) == 231, "Wrong number of broker sessions")
    output = []
    for n, first, stop, start, until in calendar(days, origin(case)):
        # Independent full simulations reset daily and weekly state and loss streaks.
        r, book, _ = simulate(data, case, m, "base", start, until)
        require(book.initial == INITIAL and book.leverage == 500 and not book.active,
                "Account settings or final positions changed")
        require((book.closed_peak >= TARGET) == bool(r["first_double"]), "Target mismatch")
        # The realized peak may occur while another position remains open.
        flat_time, flat_usd = m1_exposure.flat_target(book) if r["first_double"] else ("", None)
        require(book.balance < TARGET or bool(flat_time), "Unverified ending double")
        output.append(dict(code=code, months=n, start=first, end_exclusive=stop, sessions=r["days"],
                           trades=r["closed"], end_usd=r["balance"],
                           peak_closed_usd=round(book.closed_peak, 6), dd_pct=r["equity_drawdown_pct"],
                           finished_double=book.balance >= TARGET, touched_double=bool(r["first_double"]),
                           first_double=r["first_double"], flat_double=bool(flat_time),
                           flat_time=flat_time, flat_usd=flat_usd))
    print(code, "complete calendar replays", len(output), flush=True)
    return output


def summarize(records):
    results = []
    for code in CODES:
        for n, count in COUNTS.items():
            group = [r for r in records if r["code"] == code and r["months"] == n]
            ends = [r["end_usd"] for r in group]
            require(len(ends) == count, "Missing window results")
            results.append(dict(code=code, months=n, windows=count,
                                profitable=sum(v > INITIAL for v in ends),
                                flat=ends.count(INITIAL), losing=sum(v < INITIAL for v in ends),
                                worst=min(ends), median=round(median(ends), 6), best=max(ends),
                                touched_double=sum(r["touched_double"] for r in group),
                                flat_double=sum(r["flat_double"] for r in group),
                                finished_double=sum(r["finished_double"] for r in group),
                                worst_dd_pct=max(r["dd_pct"] for r in group)))
    return results


def main():
    continuous()
    with ProcessPoolExecutor(max_workers=len(CODES)) as pool:
        records = [r for group in pool.map(windows, CODES) for r in group]
    stats = summarize(records)
    save("month-windows", records)
    save("month-summary", stats)
    for row in stats:
        print(row)


if __name__ == "__main__":
    main()
