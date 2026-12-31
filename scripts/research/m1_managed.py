"""M1 gold replay with USD margin, stop management and volume-weighted partial exits."""
import math
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_sizing import SizedBook, MIN_LOT, STEP, MAX_LOT, replay
from replay_m1_swing import Book, Position, first_exit


@dataclass
class Ticket(Position):
    original_sl: float
    original_lots: float
    lots: float
    margin_per_lot: float
    partial_usd: float = 0.
    partial_lots: float = 0.

    @property
    def risk(self):
        # Add limits, trailing distance and unit results stay anchored to the first stop.
        return abs(self.entry - self.original_sl)


class ManagedBook(SizedBook):
    manage_group = False

    def __init__(self, rules, slots, cost, initial, risk_pct, leverage, trail, partial):
        super().__init__(rules, slots, cost, initial, risk_pct)
        if not math.isfinite(leverage) or leverage <= 0:
            raise ValueError("Invalid leverage")
        self.leverage, self.trail, self.partial = leverage, trail, partial
        self.peak_margin = self.peak_usage = 0.
        self.partials = self.trail_updates = self.trailing_exits = 0

    def margin(self):
        return sum(p.margin_per_lot * p.lots for p in self.active)

    def mark(self, values):
        super().mark(values)
        used = self.margin()
        if used > 0:
            equity = float(np.min(values))
            if equity <= .20 * used:
                raise ValueError("Potential 20% stop-out, replay cannot assume continued execution")
            self.peak_margin = max(self.peak_margin, used)
            self.peak_usage = max(self.peak_usage, 100 * used / equity)

    def equity(self, bid, ask, *, bound_stop=False):
        value = self.balance
        for p in self.active:
            price = bid if p.side == 1 else ask
            gross = np.minimum(p.side * (price - p.entry), p.side * (p.target - p.entry))
            if bound_stop:
                gross = max(gross, p.side * (p.stop - p.entry))
            value = value + (gross - self.slip - self.fee) * p.lots
        return value

    def enter(self, minute, plan, close, bid, ask):
        self.through(self.attempt)
        equity = self.equity(bid, ask)
        basis = min(self.balance, equity)
        available = equity - self.margin()
        previous = self.last_entry
        reason = Book.enter(self, minute, plan, close, bid, ask)
        if reason:
            return reason
        pos = self.active.pop()
        unit_loss = pos.risk + self.slip + self.fee
        lots = min(MAX_LOT, math.floor(max(0., basis) * self.risk_pct / 100 / unit_loss / STEP + 1e-10) / 100)
        per_lot = (ask if pos.side == 1 else bid) / self.leverage
        # Charge the immediate marked loss as well as the new ticket's margin.
        required = lots * (per_lot + ask - bid + 2 * self.slip + self.fee)
        if lots < MIN_LOT or required > available + 1e-9:
            self.entries -= 1
            self.last_entry = previous
            return "volume" if lots < MIN_LOT else "margin"
        p = Ticket(pos.side, pos.entry, pos.stop, pos.target, minute, pos.added,
                   pos.stop, lots, lots, per_lot)
        p.period = plan.period
        self.active.append(p)
        self.max_stop_budget_pct = max(self.max_stop_budget_pct, 100 * unit_loss * lots / basis)
        self.mark(self.equity(bid, ask))

    def realize(self, amount):
        self.balance += amount
        self.closed_peak = max(self.closed_peak, self.balance)
        self.closed_drawdown = max(self.closed_drawdown, (self.closed_peak - self.balance) / self.closed_peak)

    def finish(self, minute, event):
        index, price, reason, p = event
        self.through(index)
        remainder = (p.side * (price - p.entry) - self.slip - self.fee) * p.lots
        self.realize(remainder)
        net = p.partial_usd + remainder
        self.ledger.append(dict(opened=p.opened, closed=minute, side=p.side, added=p.added,
                                entry=p.entry, sl=p.stop, tp=p.target, exit=price-p.side*self.slip,
                                reason=reason, r=net/(p.risk*p.original_lots), original_sl=p.original_sl,
                                lots=p.original_lots, usd=net, period=p.period,
                                partial_lots=p.partial_lots, partial_usd=p.partial_usd))
        self.trailing_exits += int(reason in ("stop", "tie_stop") and p.stop != p.original_sl)
        self.losses += int(net < 0)
        self.active.remove(p)
        self.last_exit = minute

    def manage(self, minute, bid, ask):
        # Called exactly once, at the first quote of a later minute. Do not
        # use any information from a still-forming candle to ratchet the stop.
        for p in self.active:
            mark = bid if p.side == 1 else ask
            if minute <= p.opened or p.side * (mark - p.entry) + 1e-9 < p.risk:
                continue
            if self.partial and not p.partial_lots:
                cut = (round(p.original_lots * 100) // 2) / 100
                if cut >= MIN_LOT and p.lots - cut >= MIN_LOT - 1e-9:
                    p.partial_lots = cut
                    p.partial_usd = cut * (p.side * (mark - p.entry) - self.slip - self.fee)
                    self.realize(p.partial_usd)
                    p.lots = round(p.lots - cut, 2)
                    self.partials += 1
                    self.last_exit = minute
            if self.trail:
                stop = p.side * math.floor((p.side * mark - p.risk) * 100 + 1e-9) / 100
                # The tester preflights both prices in a stop modification,
                # including an unchanged TP inside the minimum distance.
                room = min(p.side * (mark - stop), p.side * (p.target - mark))
                if p.side * (stop - p.stop) > 1e-9 and room >= .20 - 1e-9:
                    p.stop = stop
                    self.trail_updates += 1

    def step(self, minute, bid, ask, plan, close, *, low=None, high=None, attempt=0):
        if self.active and (self.partial or self.trail or self.manage_group):
            if self.day != minute // 86400:
                raise ValueError("Unexpected overnight position")
            b, a = (bid, ask) if low is not None else (float(bid[0]), float(ask[0]))
            self.bid, self.ask, self.low, self.high = bid, ask, low, high
            self.cursor = 0
            self.through(0)
            for p in self.active[:]:
                due = minute >= p.opened + 60*self.rules.minutes or minute % 86400 >= 19*3600 + 1800
                result = first_exit(p, b, a, due, b, b)
                if result:
                    self.finish(minute, (*result, p))
            self.manage(minute, b, a)
        # The original book processes the entry attempt and subsequent SL/TP
        # hits at their actual tick indices, or conservatively on M1 extrema.
        super().step(minute, bid, ask, plan, close, low=low, high=high, attempt=attempt)


def simulate(m, plans, rules, start, end, *, cost=1, slots=2, ticks=None, delay=0,
             spread=.22, initial=1000, risk_pct=.10, ledger=None, leverage=500, trail=False, partial=False):
    book = ManagedBook(rules, slots, cost, initial, risk_pct, leverage, trail, partial)
    results = replay(book, m, plans, start, end, ticks=ticks, delay=delay, spread=spread, ledger=ledger)
    # New entries do not all correspond to the two historical signal categories.
    results.pop("branches")
    return dict(results, leverage=leverage, trail=trail, partial=partial,
                peak_margin_usd=round(book.peak_margin, 6), peak_usage_pct=round(book.peak_usage, 6),
                margin_skips=book.skips["margin"], partials=book.partials,
                trail_updates=book.trail_updates, trailing_exits=book.trailing_exits)
