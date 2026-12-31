"""Offline USD-equivalent sizing for XAUUSD-STDc with one ounce per lot.

Use the original book for entries, stops, fills and daily controls. Mark open
positions at bid for longs or ask for shorts, net of the modeled exit costs.
Tick equity follows observed order. M1 equity drawdown is an upper envelope
within the fill model. After opening gaps, allow a favorable extreme followed
by an adverse extreme, each capped at the brackets. An actual exit may preclude
this sequence. These extrema never affect sizing or subsequent trade decisions.
No margin, conversion, financing or unobserved intrabar gaps are modeled.
"""
import math
import sys
from collections import Counter
from dataclasses import asdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from replay_m1_swing import Book, date_label, stats

MIN_LOT, STEP, MAX_LOT = .01, .01, 1000.


class SizedBook(Book):
    def __init__(self, rules, slots, cost, initial, risk_pct):
        super().__init__(rules, slots, cost)
        self.cost = cost
        if not (math.isfinite(initial) and initial > 0 and 0 < risk_pct <= 100
                and math.isfinite(cost) and cost >= 0):
            raise ValueError("Invalid account, risk or cost")
        self.initial = initial
        self.balance = self.peak = self.closed_peak = float(initial)
        self.risk_pct = risk_pct
        self.drawdown = self.closed_drawdown = 0.
        self.max_stop_budget_pct = 0.

    def equity(self, bid, ask, *, bound_stop=False):
        value = self.balance
        for p in self.active:
            price = bid if p.side == 1 else ask
            gross = np.minimum(p.side * (price - p.entry), p.side * (p.target - p.entry))
            if bound_stop:
                gross = max(gross, -p.risk)
            value = value + (gross - self.slip - self.fee) * p.lots
        return value

    def mark(self, values):
        peaks = np.maximum.accumulate(np.maximum(self.peak, np.atleast_1d(values)))
        self.drawdown = max(self.drawdown, float(np.max((peaks - values) / peaks)))
        self.peak = float(peaks[-1])

    def through(self, index):
        """Advance marks to a fill before mutating the inherited book."""
        if self.cursor > index:
            return
        if self.active:
            if self.low is None:
                block = slice(self.cursor, index + 1)
                self.mark(self.equity(self.bid[block], self.ask[block]))
            else:
                if self.cursor == 0:
                    self.mark(self.equity(self.bid, self.ask))
                if index == 1:
                    spread = self.ask - self.bid
                    # All simultaneous tickets have the same direction.
                    side = self.active[0].side
                    extrema = (self.high, self.low) if side == 1 else (self.low, self.high)
                    for bid in extrema:
                        self.mark(self.equity(bid, round(bid + spread, 8), bound_stop=True))
        self.cursor = index + 1

    def step(self, minute, bid, ask, plan, close, *, low=None, high=None, attempt=0):
        self.bid, self.ask, self.low, self.high = bid, ask, low, high
        self.cursor, self.attempt = 0, attempt
        super().step(minute, bid, ask, plan, close, low=low, high=high, attempt=attempt)
        self.through(1 if low is not None else len(bid) - 1)

    def enter(self, minute, plan, close, bid, ask):
        self.through(self.attempt)
        basis = min(self.balance, self.equity(bid, ask))
        budget = basis * self.risk_pct / 100
        previous = self.last_entry
        reason = super().enter(minute, plan, close, bid, ask)
        if reason:
            return reason
        p = self.active[-1]
        # Entry already includes one adverse fill. Reserve exit slip and fee
        # as well. A gap through the stop can still cost more than the budget.
        unit_loss = p.risk + self.slip + self.fee
        p.lots = min(MAX_LOT, math.floor(max(0., budget) / unit_loss / STEP + 1e-10) / 100)
        if p.lots < MIN_LOT:
            self.active.pop()
            self.entries -= 1
            self.last_entry = previous
            return "volume"
        self.max_stop_budget_pct = max(self.max_stop_budget_pct, float(100 * unit_loss * p.lots / basis))
        p.period = plan.period
        self.mark(self.equity(bid, ask))

    def finish(self, minute, event):
        index, _, _, p = event
        self.through(index)
        super().finish(minute, event)
        row = self.ledger[-1]
        pnl = row["r"] * p.risk * p.lots
        row.update(lots=p.lots, usd=pnl, period=p.period)
        self.balance += pnl
        self.closed_peak = max(self.closed_peak, self.balance)
        self.closed_drawdown = max(self.closed_drawdown, (self.closed_peak - self.balance) / self.closed_peak)


def simulate(m, plans, rules, start, end, *, cost=1, slots=2, ticks=None, delay=0,
             spread=.22, initial=1000, risk_pct=.10, ledger=None):
    """Single account. Risk is in percent per ticket, so .10 means 0.1%."""
    book = SizedBook(rules, slots, cost, initial, risk_pct)
    return replay(book, m, plans, start, end, ticks=ticks, delay=delay, spread=spread, ledger=ledger)


def replay(book, m, plans, start, end, *, ticks=None, delay=0, spread=.22, ledger=None):
    """Replay either the original sized book or another book with the same trade ledger."""
    rules, slots, cost = book.rules, book.slots, book.cost
    initial, risk_pct = book.initial, book.risk_pct
    times = m["time"]
    lo, hi = np.searchsorted(times, [start, end])
    if ticks is not None:
        boundaries = np.searchsorted(ticks["time_msc"], np.r_[times[lo:hi], end] * 1000)
    signals = 0
    for i in range(lo, hi):
        plan = plans.get(i)
        if not plan and not book.active:
            continue
        signals += int(plan is not None)
        minute, close = int(times[i]), float(m["close"][i - 1])
        if ticks is None:
            bid = float(m["open"][i])
            book.step(minute, bid, round(bid + spread, 8), plan, close,
                      low=float(m["low"][i]), high=float(m["high"][i]))
        else:
            chunk = ticks[boundaries[i - lo]:boundaries[i - lo + 1]]
            q = int(chunk["time_msc"].searchsorted((minute + delay) * 1000))
            if q == len(chunk) or chunk["time_msc"][q] >= (minute + 10) * 1000:
                q = None
            book.step(minute, chunk["bid"], chunk["ask"], plan, close, attempt=q)
    rows = book.ledger
    if book.active or len(rows) + sum(book.skips.values()) != signals:
        raise ValueError("Unresolved position or unaccounted signal")
    if ledger is not None:
        ledger.extend(rows)
    month_n, month_r, month_usd = Counter(), Counter(), Counter()
    daily = {int(day): 0. for day in np.unique(times[lo:hi] // 86400)}
    for row in rows:
        month = date_label(row["closed"])[:7]
        month_n[month] += 1
        month_r[month] += row["r"]
        month_usd[month] += row["usd"]
        daily[row["closed"] // 86400] += row["usd"]
    best = max(daily.values(), default=0.)
    worst = min(daily.values(), default=0.)
    gains = sum(max(row["usd"], 0.) for row in rows)
    losses = sum(max(-row["usd"], 0.) for row in rows)
    branches = {}
    for key in ("pullback", "reversal"):
        subset = [r for r in rows if (r["period"] >= 100 if key == "pullback" else r["period"] == 0)]
        branches[key] = dict(n=len(subset), net_usd=round(sum(r["usd"] for r in subset), 6),
                             net_r=round(sum(r["r"] for r in subset), 6))
    groups = {}
    for key, side in (("buy", 1), ("sell", -1), ("adds", 0)):
        subset = [r for r in rows if (r["side"] == side if side else r["added"])]
        groups[key] = dict(n=len(subset), net_r=round(sum(r["r"] for r in subset), 6))
    lots = [r["lots"] for r in rows]
    return dict(**asdict(rules), slots=slots, cost=cost, delay=delay,
                spread=spread if ticks is None else "observed", initial=initial, risk_pct=risk_pct,
                signals=signals, **stats(rows), **groups, skipped=dict(book.skips),
                losses=sum(r["r"] < 0 for r in rows), exits=dict(Counter(r["reason"] for r in rows)),
                month_n=dict(month_n), month_r={k: round(v, 6) for k, v in month_r.items()},
                month_usd={k: round(v, 6) for k, v in month_usd.items()},
                days=len(daily), active_days=len({r["opened"] // 86400 for r in rows}),
                best_day_usd=round(best, 6), worst_day_usd=round(worst, 6),
                ex_best_day_usd=round(sum(daily.values()) - best, 6),
                max_stop_budget_pct=round(book.max_stop_budget_pct, 8),
                profit_factor_usd=round(gains / losses, 6) if losses else None, branches=branches,
                lot_min=min(lots, default=None), lot_median=round(float(np.median(lots)), 3) if lots else None,
                lot_max=max(lots, default=None), balance=round(book.balance, 6),
                net_usd=round(book.balance - initial, 6), return_pct=round(100 * (book.balance / initial - 1), 6),
                equity_drawdown_pct=round(100 * book.drawdown, 6),
                closed_drawdown_pct=round(100 * book.closed_drawdown, 6))
