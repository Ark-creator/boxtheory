"""Offline flat-entry limits for the XAUUSD-STDc quote replay."""
import math
import sys
from copy import copy
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_managed import Ticket
from m1_sizing import MAX_LOT, MIN_LOT, STEP
from m1_target import DAY, EPS, stamp
from replay_m1_swing import prices


@dataclass(frozen=True)
class Limit:
    minute: int
    side: int
    entry: float
    stop: float
    target: float
    lots: float
    basis: float
    margin_per_lot: float
    planned: float


def prepare(book, minute, plan, close, bid, ask, times, attempt):
    """Return the first executable index, fixed order and decision, without mutating the book."""
    if book.active or len(bid) != len(ask) or len(times) != len(bid):
        raise ValueError("Require a flat book and aligned tick arrays")
    expiry = (minute + 10) * 1000
    if attempt is None or attempt >= len(times) or times[attempt] >= expiry:
        return None, None, "limit_expired"
    if attempt < 0 or times[attempt] < minute * 1000:
        raise ValueError("Placement outside the decision minute")

    # The parent will roll its counters in step(). Preview that transition on
    # a shallow copy, retaining the same flat-entry policy as a market order.
    preview = copy(book)
    if preview.day != minute // DAY:
        preview.day, preview.entries, preview.losses = minute // DAY, 0, 0
    preview.signal_close = close
    b, a = float(bid[attempt]), float(ask[attempt])
    reason = preview.entry_guard(minute, plan, b, a)
    if reason:
        return None, None, reason
    if abs(b - close) > .25 * plan.atr + EPS:
        return None, None, "drift"

    # Project the current spread onto the limit. prices() also checks drift at
    # that projected bid, stop distance, reward room and broker price grid.
    side = plan.side
    offset = side * math.ceil(max(20., 10 * plan.atr) - EPS) / 100
    bracket = prices(plan, close, round(b - offset, 2), round(a - offset, 2), book.rules.reward)
    if isinstance(bracket, str):
        return None, None, bracket
    entry, stop, target = bracket
    basis = book.balance
    unit_loss = abs(entry - stop) + book.slip + book.fee
    lots = min(MAX_LOT, math.floor(basis * book.risk_pct / 100 / unit_loss / STEP + 1e-10) / 100)
    if lots < MIN_LOT:
        return None, None, "volume"
    per_lot = entry / book.leverage
    if (per_lot + a - b + book.slip + book.fee) * lots > basis + EPS:
        return None, None, "margin"
    order = Limit(minute, side, entry, stop, target, lots, basis, per_lot, unit_loss * lots)

    # Ignore touches and pre-submission ticks. Require one point of penetration
    # by the ask for a buy or the bid for a sell. Never improve on the limit.
    executable = ask if side == 1 else bid
    for q in range(attempt + 1, len(times)):
        if times[q] >= expiry:
            break
        if side * (entry - executable[q]) >= .01 - EPS:
            return q, order, "limit_filled"
    return None, None, "limit_expired"


def fill(book, minute, plan, close, bid, ask, order):
    """Open the pre-sized ticket. The caller's ordinary tick exits start at this same quote."""
    if (book.active or minute != order.minute or plan.side != order.side
            or book.balance != order.basis or book.attempt is None
            or plan.side * (order.entry - (ask if plan.side == 1 else bid)) < .01 - EPS):
        raise ValueError("Invalid pending limit fill")
    if order.planned > order.basis * book.risk_pct / 100 + EPS:
        raise ValueError("Limit exceeds planned risk")
    # Even a gap through the stop fills the order. Rechecking drift or
    # recalculating the bracket here would discard the most adverse moves.
    book.through(book.attempt)
    p = Ticket(plan.side, order.entry, order.stop, order.target, minute, False,
               order.stop, order.lots, order.lots, order.margin_per_lot)
    p.basis, p.planned = order.basis, order.planned
    p.combined = 100 * p.planned / p.basis
    p.period, p.context, p.min_prior_r = plan.period, "flat", None
    p.entry_spread = ask - bid
    book.active.append(p)
    book.entries += 1
    book.last_entry = minute
    book.peak_open = max(book.peak_open, len(book.active))
    book.max_stop_budget_pct = max(book.max_stop_budget_pct, p.combined)
    book.mark(book.equity(bid, ask))
    book.audit.append(dict(time=stamp(minute), side=plan.side, context=p.context,
                           source="regular", price_test="passed", decision="opened"))
    return None
