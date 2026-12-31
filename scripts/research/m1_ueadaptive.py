"""Offline, order-time switch between capped U04 and E03Q. No live API."""
from pathlib import Path
import sys
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import m1_g15exit as original
import m1_qualitysize as quality
import m1_entryguard as entry
from m1_qexposure import j, prepare, DAY, EPS, ROOT, stamp, require

DOC = ROOT/"docs/research/m1-ueadaptive-mt5-2026-12-29"
BENCH = ("E03Q", "U04")
NEW = ("UEdef", "UE48", "UE80")
LIMITS = dict(E03Q=4., U04=None, UEdef=4., UE48=4.8, UE80=8.)
SWITCH = ("UE48", "UE80")


def panel():
    return tuple(name+"-P35" for name in (*BENCH, *NEW))


def save(name, rows):
    j.f.pace.save(name, rows, DOC)


def read(name):
    return j.f.pace.read(name, DOC)


class Decision(NamedTuple):
    route: str
    factor: float
    ceiling: float | None
    brake: float
    weak: bool
    opportunity: bool
    pattern: str
    drawdown: float


def classify(ctx, side, cost):
    """Classify the market using completed candles. Never read a scenario label."""
    turn = side*ctx.earlier <= -.20+EPS
    noisy = ctx.turns >= 10 and abs(ctx.efficiency) <= .20+EPS
    through = ctx.last_close > ctx.prior_high if side == 1 else ctx.last_close < ctx.prior_low
    mixed = through and abs(ctx.hour) <= .20+EPS
    pattern = "turn" if turn else "oscillation" if noisy else "mixed" if mixed else "other"
    quiet = ctx.atr+EPS < 3*cost
    opposed = side*ctx.hour <= -.20+EPS
    impulse = side*ctx.fast+EPS >= .20 and side*ctx.body > 0
    aligned = side in (ctx.m5, ctx.m15, ctx.m30)
    stable = ctx.ratio <= 1.5+EPS and ctx.last_tr+EPS < 2.4*ctx.atr
    opportunity = (pattern!="other" and impulse and aligned and not quiet and
                   not opposed and stable and not entry.veto("E03", ctx, side))
    weak = quiet or opposed or (not impulse and (noisy or abs(ctx.hour) <= .10+EPS))
    return pattern, bool(opportunity), bool(weak)


def decide(name, ctx, side, cost, basis, peak):
    require(name in LIMITS and basis>0 and peak>0 and cost>0, "Bad order input")
    pattern, good, weak = classify(ctx, side, cost)
    dd = max(0., 1-basis/peak)
    if name=="U04" or (name in SWITCH and dd+EPS < .02 and good):
        return Decision("attack", 1., LIMITS[name], 1., weak, good, pattern, dd)
    factor = quality.size("E03Q", ctx, side, cost, basis, peak).factor
    brake = 1.
    if name in NEW:
        brake = .25 if dd+EPS>=.06 else .5 if dd+EPS>=.04 else .75 if dd+EPS>=.02 else 1.
        factor *= brake*(.5 if weak else 1.)
    route = "reduce" if name in NEW and (brake<1 or weak) else "defend"
    return Decision(route, factor, 4.*factor, brake, weak, good, pattern, dd)


class Book(original.Book):
    @staticmethod
    def parse(code):
        require(code in panel(), "Unexpected account")
        return j.Book.parse("U04-P35")

    def __init__(self, code, *args, **opts):
        self.parse(code)
        super().__init__("U04-P35", *args, **opts)
        self.name = self.model = code.split("-")[0]
        self.limit = LIMITS[self.name]
        self.trail = self.name != "U04"
        self.policy_rule = quality.BASE_RULE if self.trail else None
        self.tickets = {}
        self.rejected = {}

    def entry_guard(self, minute, plan, bid, ask):
        if self.name != "U04":
            ctx = self.info[minute]
            cost = ask-bid+2*self.slip+self.fee
            # An attack also satisfies these two tests by construction.
            why = j.prior.gate(quality.BASE_RULE, ctx, plan.side, cost) or entry.veto("E03",ctx,plan.side)
            if why:
                self.rejected[minute] = why
                return why
        return j.base.Book.entry_guard(self, minute, plan, bid, ask)

    def sizing(self, minute, side, quote, ask, spread, stop, basis, positions):
        if basis<=0:
            return 0.
        ctx = self.info[minute]
        decision = decide(self.name, ctx, side, spread+2*self.slip+self.fee, basis, self.closed_peak)
        raw = j.f.old.RobustBook.budget(self, minute)
        tier = raw*j.base.scale(self.profile, raw)
        if ctx.kind=="pullback" and ctx.atr+j.f.EPS < 8*spread:
            tier *= .5
        if decision.ceiling is None:
            return tier
        free = max(0., decision.ceiling*basis/ask-sum(p.lots for p in positions))
        unit = abs(quote + side*self.slip - stop) + self.slip + self.fee
        return min(tier*decision.factor, 100*free*unit/basis)

    def annotate(self, minute, p, prior):
        j.base.Book.annotate(self, minute, p, prior)
        ctx = self.info[minute]
        cost = p.entry_spread+2*self.slip+self.fee
        p.order_peak = self.closed_peak
        d = decide(self.name, ctx, p.side, cost, p.basis, p.order_peak)
        self.tickets[minute] = d
        self.routes[minute] = j.branch(original.EXIT, ctx, p.side, cost)
        p.factor, p.ceiling = d.factor, d.ceiling
        if self.name != "U04":
            require(not j.prior.gate(quality.BASE_RULE, ctx, p.side, cost)
                    and not entry.veto("E03", ctx, p.side), "Rejected entry")
            require(p.gross <= p.ceiling+EPS and p.ceiling<=self.limit+EPS, "Gross overrun")
        require(0<d.factor<=1 and p.tier<=p.original_tier*d.factor+EPS, "Risk overrun")

    def wants_trail(self, opened):
        return self.tickets[opened].route != "attack"

    def finish(self, minute, event):
        super().finish(minute, event)
        t = self.ledger[-1]
        ctx = self.info[t["opened"]]
        d = self.tickets[t["opened"]]
        t.update(**d._asdict(), hour=ctx.hour, body=ctx.body, last_close=ctx.last_close,
                 prior_high=ctx.prior_high, prior_low=ctx.prior_low,
                 flags=" ".join(entry.tags(ctx,t["side"])))


def run(m, data, code, a, z, *, book_type=Book, **opts):
    r,b = original.old.run(m, data, code, a, z, book_type=book_type, **opts)
    tr = b.ledger
    require(b.name==r["model"] and len(b.moves)==b.trail_updates, "Replay mismatch")
    require(all(t["trail_eligible"]==(t["route"]!="attack") and
                (t["route"]!="attack" or b.name=="U04" or
                 (b.name in SWITCH and t["drawdown"]<.02 and t["opportunity"]))
                for t in tr), "Wrong route or trail")
    r.update(attacks=sum(t["route"]=="attack" for t in tr),
             attack_net=round(sum(t["usd"] for t in tr if t["route"]=="attack"),6),
             reduced_route=sum(t["route"]=="reduce" for t in tr),
             braked=sum(t["brake"]<1 for t in tr),
             discounted=sum(t["factor"]<1. for t in tr),
             eligible=sum(t["trail_eligible"] for t in tr),
             drives=sum(t["branch"]=="drive" for t in tr))
    return r,b
