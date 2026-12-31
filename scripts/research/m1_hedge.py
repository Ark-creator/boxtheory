"""Offline XAUUSD pair replay and Round 19 capacity check. No terminal access."""
import csv
import math
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_risk import RiskBook, ROOT, TICK_START, END, encode, extension, load_inputs, replay, stamp
from replay_m1_swing import prices

DOC = ROOT / "docs/research/m1-hedge-2026-12-26"
EPS = 1.e-8
DAY = 86400


def swing(m, i):
    if i < 2 or m["time"][i] - m["time"][i-2] != 120:
        return 0
    first, follow = m[i-2], m[i-1]
    direction = int(np.sign(follow["close"] - follow["open"]))
    if (direction * (first["close"] - first["open"]) < 0 and
            direction * (follow["close"] - (first["open"] + first["close"])/2) > EPS):
        return direction
    return 0


@dataclass
class Leg:
    ticket: int
    pair: int
    side: int
    opened: int
    quote: float
    sl: float
    tp: float
    lots: float
    risk: float
    basis: float
    spread: float
    replacement: bool

    def exit_quote(self, bid, ask):
        return bid if self.side == 1 else ask


class Pairs:
    def __init__(self, cap, trigger, mode, cost=1):
        if mode not in ("bank", "immediate", "fresh") or trigger not in ("swing", "half"):
            raise ValueError("Invalid pair experiment")
        self.cap, self.trigger, self.mode = cap, trigger, mode
        self.reserve = .27 * cost
        self.slip = .10 * cost
        self.balance = self.peak = 1000.
        self.dd = self.max_usage = self.max_risk = self.max_open = 0
        self.active, self.groups, self.trades, self.banks = [], {}, [], []
        self.day = self.last_exit = self.last_entry = -DAY
        self.entries = self.losses = self.n = self.reopens = 0
        self.skips = Counter()

    def net(self, p, price):
        return (p.side * (price - p.quote) - self.reserve) * p.lots

    def mark(self, bid, ask):
        eq = self.balance + sum(self.net(p, p.exit_quote(bid, ask)) for p in self.active)
        self.peak = max(self.peak, eq)
        self.dd = max(self.dd, 100 * (self.peak - eq) / self.peak)
        margin = sum(p.lots * p.quote / 500 for p in self.active)
        if eq <= max(0., .20 * margin):
            raise ValueError("Insolvent or modeled margin stop-out")
        self.max_usage = max(self.max_usage, 100 * margin / eq)
        return eq, margin

    def skip(self, reason):
        self.skips[reason] += 1
        return False

    def enter(self, minute, bid, ask, *, plan=None, close=None, pair=None, side=None):
        new = pair is None
        n = 2 if new else 1
        if not 9*3600 <= minute % DAY < 19*3600:
            return self.skip("hours")
        if self.entries + n > 8 or self.losses >= 3:
            return self.skip("daily")
        if len(self.active) + n > 4:
            return self.skip("full")
        if new:
            if minute - self.last_entry < 180 or minute == self.last_exit:
                return self.skip("spacing")
            if len({p.pair for p in self.active}) >= 2:
                return self.skip("groups")
            q = prices(plan, close, bid, ask, self.cap)
            if isinstance(q, str):
                return self.skip(q)
            d, target = round(abs(q[0] - q[1]), 8), round(abs(q[2] - q[0]), 8)
            sides = (1, -1)
            lot_limit = 1000.
        else:
            g = self.groups[pair]
            mates = [p for p in self.active if p.pair == pair]
            if (len(mates) != 1 or mates[0].side != -side or minute >= g["expires"] or
                    self.net(mates[0], mates[0].exit_quote(bid, ask)) >= -EPS):
                return self.skip("mate")
            d, target = g["d"], g["target"]
            sides = (side,)
            lot_limit = min(g["lots"], mates[0].lots)
        spread = ask - bid
        if spread < -EPS or spread > .12*d + EPS or d - spread < .20 - EPS:
            return self.skip("spread")
        eq, margin = self.mark(bid, ask)
        basis = min(eq, self.balance)
        live_risk = sum(p.risk for p in self.active)
        budget = min(.005*basis, (.02*basis - live_risk)/n)
        lots = min(lot_limit, math.floor(budget / (d+self.reserve)*100 + 1.e-10) / 100)
        if lots < .01:
            return self.skip("volume")
        quotes = [(s, ask if s == 1 else bid) for s in sides]
        required = sum(lots*(price/500 + spread + self.reserve) for _,price in quotes)
        if required + margin > eq + EPS:
            return self.skip("margin")
        if new:
            pair = len(self.groups)+1
            self.groups[pair] = dict(d=d, target=target, expires=minute+1800, lots=lots,
                                     pending=None, realized=0., opened=minute)
        else:
            self.groups[pair]["pending"] = None
            self.reopens += 1
        for s, price in quotes:
            self.n += 1
            self.active.append(Leg(self.n, pair, s, minute, price, round(price-s*d,8),
                                   round(price+s*target,8), lots, lots*(d+self.reserve), basis, spread, not new))
        self.entries += n
        self.last_entry = minute
        self.max_risk = max(self.max_risk, 100*sum(p.risk for p in self.active)/basis)
        self.max_open = max(self.max_open, len(self.active))
        self.mark(bid, ask)
        return True

    def finish(self, p, minute, price, reason):
        net = self.net(p, price)
        self.balance += net
        self.groups[p.pair]["realized"] += net
        self.losses += int(net < -EPS)
        self.last_exit = minute
        self.active.remove(p)
        self.trades.append(dict(ticket=p.ticket, pair=p.pair, side=p.side, replacement=p.replacement,
            opened=stamp(p.opened), closed=stamp(minute), lots=p.lots, planned=p.risk, basis=p.basis,
            entry=p.quote+p.side*self.slip, sl=p.sl, tp=p.tp, exit=price-p.side*self.slip,
            fee=(self.reserve-2*self.slip)*p.lots, reason=reason, net=net))
        return net

    def quote(self, minute, bid, ask):
        # Stops gap to the first executable price. Favorable target jumps are capped.
        for p in self.active[:]:
            price = p.exit_quote(bid, ask)
            if p.side*(price-p.sl) <= EPS:
                self.finish(p, minute, price, "stop")
            elif p.side*(price-p.tp) >= -EPS:
                self.finish(p, minute, p.tp, "target")
            elif minute >= self.groups[p.pair]["expires"] or minute % DAY >= 19*3600+1800:
                self.finish(p, minute, price, "time")
        self.mark(bid, ask)

    def segment(self, minute, start, end, spread):
        # Cross each SL/TP in price order and mark both sides on the same quote.
        levels = {round(v - (spread if p.side == -1 else 0.), 8)
                  for p in self.active for v in (p.sl, p.tp)}
        for bid in sorted(levels, reverse=end < start):
            if min(start, end) < bid < max(start, end):
                self.quote(minute, bid, round(bid + spread, 8))
        self.quote(minute, end, round(end + spread, 8))

    def manage(self, minute, bid, ask, direction):
        # Called only once, just after processing the minute's opening quote.
        for p in self.active[:]:
            price = p.exit_quote(bid, ask)
            net = self.net(p, price)
            if minute <= p.opened or net <= EPS:
                continue
            hit = (direction == -p.side and minute >= p.opened + 120) if self.trigger == "swing" else net + EPS >= .5*p.risk
            if not hit:
                continue
            self.finish(p, minute, price, "bank")
            g = self.groups[p.pair]
            mate = next((x for x in self.active if x.pair == p.pair), None)
            if mate is None:
                continue
            floating = self.net(mate, mate.exit_quote(bid, ask))
            if floating >= -EPS:
                continue
            self.banks.append(dict(pair=p.pair, winner=p.ticket, mate=mate.ticket, at=stamp(minute),
                                   booked=net, open_loss=floating, pair_equity=g["realized"]+floating))
            if self.mode == "immediate":
                self.enter(minute, bid, ask, pair=p.pair, side=p.side)
            elif self.mode == "fresh":
                g["pending"] = (minute, p.side)
        if self.mode == "fresh" and direction:
            for pair in sorted({p.pair for p in self.active}):
                event = self.groups[pair]["pending"]
                if event and minute >= event[0] + 120 and event[1] == direction:
                    self.enter(minute, bid, ask, pair=pair, side=direction)
        self.mark(bid, ask)

    def begin(self, minute, bid, ask, direction, plan=None, close=None):
        if self.day != minute // DAY:
            if self.active:
                raise ValueError("Overnight position")
            self.day, self.entries, self.losses = minute // DAY, 0, 0
        self.quote(minute, bid, ask)
        self.manage(minute, bid, ask, direction)
        if plan:
            self.enter(minute, bid, ask, plan=plan, close=close)


def summary(book, days):
    if book.active or len(book.trades) != book.n or book.max_risk > 2 + EPS:
        raise ValueError("Open risk or ledger mismatch")
    if abs(1000 + sum(t["net"] for t in book.trades) - book.balance) > EPS:
        raise ValueError("Balance mismatch")
    if any(t["planned"] > t["basis"]*.005 + EPS for t in book.trades):
        raise ValueError("Oversized ticket")
    closed = {t["ticket"]: t for t in book.trades}
    first = {}
    for e in book.banks:
        e["mate_net"] = closed[e["mate"]]["net"]
        e["pair_final"] = book.groups[e["pair"]]["realized"]
        first.setdefault(e["pair"], e)
    return dict(days=days, trades=book.n, per_day=book.n/days, pairs=len(book.groups),
                buys=sum(t["side"] == 1 for t in book.trades), sells=sum(t["side"] == -1 for t in book.trades),
                reopens=book.reopens, peak_open=book.max_open, net_usd=book.balance-1000,
                balance=book.balance, equity_drawdown_pct=book.dd, max_planned_pct=book.max_risk,
                peak_margin_pct=book.max_usage, winning_pairs=sum(g["realized"]>EPS for g in book.groups.values()),
                banks_with_loss=len(book.banks), first_banks=len(first),
                first_ahead=sum(e["pair_equity"] > EPS for e in first.values()),
                first_booked=sum(e["booked"] for e in first.values()),
                first_floating=sum(e["open_loss"] for e in first.values()),
                recovered=sum(e["mate_net"] > EPS for e in first.values()),
                ended_ahead=sum(e["pair_final"] > EPS for e in first.values()),
                blocked_margin=book.skips["margin"])


def hedge(m, plans, a, b, cap, trigger, mode, *, spread=.22, cost=1, low_first=False, ticks=None):
    book = Pairs(cap, trigger, mode, cost)
    lo, hi = np.searchsorted(m["time"], [a, b])
    if ticks is not None:
        bounds = np.searchsorted(ticks["time_msc"], np.r_[m["time"][lo:hi],b]*1000)
    for i in range(lo,hi):
        plan = plans.get(i)
        if not plan and not book.active:
            continue
        minute = int(m["time"][i])
        if ticks is None:
            bid = float(m["open"][i])
            ask = round(bid+spread, 8)
        else:
            chunk = ticks[bounds[i-lo]:bounds[i-lo+1]]
            if not len(chunk):
                raise ValueError("Missing quote interval")
            if chunk["time_msc"][0] >= (minute+10)*1000:
                plan = None
            bid, ask = float(chunk["bid"][0]), float(chunk["ask"][0])
        book.begin(minute, bid, ask, swing(m, i), plan, float(m["close"][i-1]))
        if not book.active:
            continue
        if ticks is not None:
            for row in chunk[1:]:
                book.quote(minute, float(row["bid"]), float(row["ask"]))
                if not book.active:
                    break
        else:
            order = ("low","high","close") if low_first else ("high","low","close")
            for key in order:
                current = float(m[key][i])
                book.segment(minute, bid, current, spread)
                bid = current
                if not book.active:
                    break
    return summary(book, len(np.unique(m["time"][lo:hi]//DAY))), book


class Single(RiskBook):
    peak_open = 0

    def enter(self, *args):
        rejected = super().enter(*args)
        self.peak_open = max(self.peak_open, len(self.active))
        return rejected


def directional(m, plans, a, b, cap, slots, *, risk=.5, cost=1, **kwargs):
    book = Single(risk, cap, cost)
    book.slots = slots
    r = replay(book, m, plans, a, b, **kwargs)
    return dict(days=r["days"],trades=r["closed"], per_day=r["closed"]/r["days"],
                buys=r["buy"]["n"], sells=r["sell"]["n"], net_usd=r["net_usd"], balance=r["balance"],
                equity_drawdown_pct=r["equity_drawdown_pct"], peak_open=book.peak_open,
                max_planned_pct=max((t["combined_pct"] for t in book.ledger),default=0.),
                peak_margin_pct=book.peak_usage, blocked_margin=book.skips["margin"]), book.ledger


def save(filename, rows):
    with (DOC/filename).open("w",newline="",encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(dict.fromkeys(k for row in rows for k in row)))
        w.writeheader()
        w.writerows({k:round(v,8) if isinstance(v,float) else v for k,v in row.items()} for row in rows)


def main():
    engine, _, start, end = extension()
    m, plans = engine.f.m, engine.base
    _, tape, _ = load_inputs()
    results, records, events = [], [], []
    scenarios = [("base",start,end,{}), ("wide",start,end,dict(spread=.32)),
                 ("stress",start,end,dict(cost=2)), ("ticks",TICK_START,END,dict(ticks=tape))]
    for cap in (2,3):
        for setting, a, b, options in scenarios:
            for risk in (.1,.5,2.):
                r, ref = directional(m, plans, a, b, cap, 2, risk=risk, **options)
                results.append(dict(mode="directional",trigger="original",cap=cap,risk=risk,
                                    slots=2,scenario=setting,**r))
                if risk == .5:
                    high, four = directional(m, plans, a, b, cap, 4, risk=risk, **options)
                    if ref != four:
                        raise ValueError("Four-slot replay changed fills")
                    results.append(dict(mode="directional",trigger="original",cap=cap,risk=risk,
                                        slots=4,scenario=setting,**high))
        for trigger in ("swing","half"):
            for mode in ("bank","immediate","fresh"):
                for setting,a,b,options in scenarios+[("low_first",start,end,dict(low_first=True))]:
                    r, book = hedge(m, plans, a, b, cap, trigger, mode, **options)
                    cfg = dict(mode=mode,trigger=trigger,cap=cap,risk=.5,slots=4,scenario=setting)
                    results.append(dict(**cfg, **r))
                    if setting == "base":
                        print(cap, trigger, mode, r["trades"], round(r["net_usd"],2),
                              round(r["equity_drawdown_pct"],2), r["peak_open"], r["reopens"],
                              r["first_banks"], r["recovered"],r["ended_ahead"],flush=True)
                    if setting in ("base","ticks"):
                        records.extend(dict(**cfg,**row) for row in book.trades)
                        events.extend(dict(**cfg,**e) for e in book.banks)
    save("comparison.csv", results)
    save("hedge-trades.csv", records)
    save("bank-events.csv", events)
    (DOC/"results.json").write_bytes(encode(results))


if __name__ == "__main__":
    main()
