"""Restart fixed-cost M1 trade paths at $1,000 on every complete calendar window.

The caller must check for zero volume and margin skips in the source run.
Signals and exits must be independent of lot size, with no overnight positions,
partial closes or group decisions. The prices here are executable M1 fills.
"""
from calendar import monthrange
from datetime import date, timedelta
from math import floor, isfinite
from operator import index

from m1_sizing import MAX_LOT, MIN_LOT, STEP


EPOCH = date(1970, 1, 1)
DAY = 86400
INITIAL, TARGET = 1000., 2000.
SPREAD, SLIP, FEE = .22, .10, .07
RISK_PCT, LEVERAGE = .50, 500
EPS = 1.e-8


def _advance(day, months):
    year, month = divmod(day.month - 1 + months, 12)
    year += day.year
    month += 1
    return date(year, month, min(day.day, monthrange(year, month)[1]))


def _sessions(ledger, days, spread):
    events = {d: [] for d in days}
    seen = set()
    for t in ledger:
        opened, closed = index(t["opened"]), index(t["closed"])
        day = opened // DAY
        if (day not in events or closed // DAY != day or closed < opened
                or opened % 60 or closed % 60 or opened in seen):
            raise ValueError("Invalid M1 ticket times or duplicate entry")
        seen.add(opened)
        if t["reason"] == "group" or t["partial_lots"] or t["partial_usd"]:
            raise ValueError("Only individual, unscaled exits can be resized")
        side, entry, tp = t["side"], t["entry"], t["tp"]
        gross = side * (tp - entry)
        loss = side * (entry - t["original_sl"]) + SLIP + FEE
        unit = side * (t["exit"] - entry) - FEE
        if (side not in (-1, 1) or min(entry, tp, t["original_sl"], t["exit"], t["lots"]) <= 0
                or not all(isfinite(x) for x in (gross, loss, unit, t["lots"], t["planned"], t["usd"]))
                or gross <= 0 or loss <= SLIP + FEE or unit > gross + EPS
                or abs(unit*t["lots"] - t["usd"]) > EPS or abs(loss*t["lots"] - t["planned"]) > EPS):
            raise ValueError("Ticket conflicts with the base price, fee or stop model")
        if "friction" in t and not abs(t["friction"] - (spread + 2*SLIP + FEE)*t["lots"]) <= EPS:
            raise ValueError("Calendar restarts require the specified spread and base slippage")
        # A successful entry cannot follow an exit in the same M1 candle.
        # Sort it before any intrabar hits. Keep the ledger's order on exit ties.
        events[day].append((opened, 0, t, loss, gross, unit))
        events[day].append((closed, 1, t, loss, gross, unit))
    for items in events.values():
        items.sort(key=lambda e: e[:2])
    return events


def _day(items, balance, spread):
    peak = upper = balance
    active = {}
    for _, closing, t, loss, gross, unit in items:
        if closing:
            _, lots, _, _ = active.pop(t["opened"])
            balance += unit * lots
            peak = max(peak, balance)
            continue
        # Undo the entry slip. An incoming buy executes at ask, a sell at bid.
        side = t["side"]
        quote = round(t["entry"] - side * SLIP, 8)
        bid = round(quote - spread, 8) if side == 1 else quote
        ask = round(bid + spread, 8)
        equity, margin, worst = balance, 0., 0.
        for other, volume, used, downside in active.values():
            sign = other["side"]
            mark = bid if sign == 1 else ask
            gain = min(sign*(mark-other["entry"]), sign*(other["tp"]-other["entry"]))
            equity += (gain - SLIP - FEE) * volume
            margin += used
            worst += downside
        budget = min(balance, equity) * RISK_PCT / 100
        lots = min(MAX_LOT, floor(budget / loss / STEP + 1.e-10) / 100)
        per_lot = quote / LEVERAGE
        if lots < MIN_LOT or lots * loss > budget + EPS:
            raise ValueError("Window would change volume eligibility or exceed stop budget")
        if lots*(per_lot + spread + 2*SLIP + FEE) > equity - margin + 1.e-9:
            raise ValueError("Window would change margin eligibility")
        # A gap can lose more than the original stop. Bound downside for all
        # open tickets before accepting the next interval's stop-out safety.
        downside = lots * max(loss, -unit, spread + 2*SLIP + FEE)
        if balance - worst - downside <= .20 * (margin + lots*per_lot):
            raise ValueError("Cannot rule out a stop-out in the restarted account")
        active[t["opened"]] = (t, lots, lots*per_lot, downside)
        # Every ticket's largest possible gain is capped at its target. Giving
        # the day all these gross gains, without any losses, bounds intraday equity.
        upper += gross * lots
    if active or peak > upper + EPS:
        raise ValueError("Inconsistent session settlement")
    return balance, peak, upper


def calendar_windows(ledger, session_days, end_day, *, spread=SPREAD):
    """Use [start, start + months) in broker dates, retaining no-trade days.

    Day numbers are integers since 1970-01-01. The end of coverage is exclusive.
    Closed peak includes every settled ticket, even if another ticket is open.
    """
    days = [index(d) for d in session_days]
    stop = index(end_day)
    if days != sorted(set(days)) or (days and days[-1] >= stop):
        raise ValueError("Sessions must increase strictly and precede end_day")
    if not isfinite(spread) or spread < 0:
        raise ValueError("Invalid fixed spread")
    events = _sessions(ledger, days, spread)
    records = []
    for i, first in enumerate(days):
        start = EPOCH + timedelta(days=first)
        balance = peak = bound = INITIAL
        trades, j = 0, i
        for months in (1, 2):
            until = _advance(start, months)
            limit = (until - EPOCH).days
            if limit > stop:
                break
            while j < len(days) and days[j] < limit:
                items = events[days[j]]
                balance, high, upper = _day(items, balance, spread)
                peak, bound = max(peak, high), max(bound, upper)
                trades += len(items) // 2
                j += 1
            if peak < TARGET and bound >= TARGET - EPS:
                raise ValueError("Target ambiguous. Replay marked equity at finer resolution")
            records.append(dict(months=months, start=start.isoformat(), end_exclusive=until.isoformat(),
                                trades=trades, end_usd=round(balance, 6), peak_closed_usd=round(peak, 6),
                                target_bound_usd=round(bound, 6), doubled=bool(peak >= TARGET)))
    return sorted(records, key=lambda row: (row["months"], row["start"]))
