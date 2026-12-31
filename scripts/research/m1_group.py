"""Selective hedges and common-quote exits. Offline M1 and recorded ticks only."""
import csv
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_overlap import (OverlapBook, EXT_START, EXT_END, TRANSFER_START, TRANSFER_END,
                        TRANSFER_SPREAD, engine, swing_plans, load_extension,
                        load_inputs, load_transfer, TICK_START, END, ROOT, stamp, replay)
from m1_quality import january, JAN, JULY

DOC = ROOT / "docs/research/m1-group-2026-12-26"
CONTROL = ROOT / "docs/research/m1-ten-2026-12-26"
EPS = 1.e-9
BASE = ("independent", "covered", "swing")
MODES = BASE + ("single", "drawdown", "selective", "strong")
CASES = [
    ("Independent", "independent", 0.), ("Covered", "covered", 0.), ("SwingOverlap", "swing", 0.),
    ("01", "covered", .25), ("02", "swing", .25), ("03", "single", 0.),
    ("04", "drawdown", 0.), ("05", "drawdown", .25), ("06", "selective", 0.),
    ("07", "selective", .25), ("08", "selective", .50), ("09", "selective", 1.),
    ("10", "strong", .25)
]


class GroupBook(OverlapBook):
    def __init__(self, mode="selective", group_r=0., cost=1):
        if mode not in MODES or group_r not in (0., .25, .50, 1.):
            raise ValueError((mode, group_r))
        super().__init__(3, mode if mode in BASE else "swing", cost, slots=10)
        self.mode, self.group_r = mode, group_r
        self.manage_group = group_r > 0.
        self.groups = []

    def entry_guard(self, minute, plan, bid, ask):
        block = super().entry_guard(minute, plan, bid, ask)
        if block or self.mode in BASE or not self.active:
            return block
        if len({p.side for p in self.active}) > 1:
            return "mixed"
        for p in self.active:
            mark = bid if p.side == 1 else ask
            net = (p.side * (mark - p.entry) - self.slip - self.fee) * p.lots
            if p.side == plan.side:
                floor = .5 * p.planned if self.mode == "strong" else 0.
                if net + EPS < floor:
                    return "add_profit"
            elif self.mode == "drawdown":
                if net > -.5 * p.planned + EPS:
                    return "hedge_loss"
            elif self.mode != "single" and net + EPS < .5 * p.planned:
                return "hedge_profit"

    def manage(self, minute, bid, ask):
        # ManagedBook already settled opening SL/TP and expiries. The following
        # decision sees one executable bid/ask pair before any entry or extrema.
        if not self.manage_group or len(self.active) < 2:
            return
        net = float(self.equity(bid, ask) - self.balance)
        risk = sum(p.planned for p in self.active)
        if net + EPS < self.group_r * risk:
            return
        start = len(self.ledger)
        buys = sum(p.side == 1 for p in self.active)
        for p in self.active[:]:
            self.finish(minute, (0, bid if p.side == 1 else ask, "group", p))
        rows = self.ledger[start:]
        if abs(sum(t["usd"] for t in rows) - net) > 1.e-7 or net <= 0:
            raise ValueError("Group settlement mismatch")
        self.groups.append(dict(minute=stamp(minute), buys=buys, sells=len(rows)-buys,
                                bid=bid, ask=ask, planned=round(risk, 8),
                                threshold=round(self.group_r * risk, 8), net_usd=round(net, 8),
                                losses=sum(t["usd"] < 0 for t in rows)))

    def step(self, minute, bid, ask, plan, close, *, low=None, high=None, attempt=0):
        if low is None and not len(bid):
            if plan:
                self.skips["expired"] += 1
            return
        super().step(minute, bid, ask, plan, close, low=low, high=high, attempt=attempt)


def evaluate(study, plans, a, b, mode, group_r, *, cost=1, **options):
    book = GroupBook(mode, group_r, cost)
    r = replay(book, study.f.m, plans, a, b, **options)
    trades = book.ledger
    by_day = Counter(t["opened"] // 86400 for t in trades)
    sides = Counter(t["context"] for t in trades)
    group_n = sum(g["buys"] + g["sells"] for g in book.groups)
    if (abs(sum(t["usd"] for t in trades) - r["net_usd"]) > 1.e-5
            or group_n != r["exits"].get("group", 0) or r["max_stop_budget_pct"] > .5000001
            or len(set(t["opened"] for t in trades)) != len(trades)
            or max(by_day.values(), default=0) > 10 or book.peak_open > 10
            or any(t["period"] < 0 and t["context"] != "opposite" for t in trades)):
        raise ValueError("Position or risk discrepancy")
    if mode not in BASE and any(t["context"] == "opposite" and
                               any(u["side"] == t["side"] and u["opened"] < t["opened"] <= u["closed"]
                                   for u in trades) for t in trades):
        raise ValueError("Unexpected mixed add")
    metrics = {k:r[k] for k in ("days","closed","active_days","net_usd","equity_drawdown_pct",
                              "wins","profit_factor_usd","max_stop_budget_pct","worst_day_usd")}
    metrics.update(per_day=round(r["closed"] / r["days"], 5), peak_open=book.peak_open,
                   peak_daily=max(by_day.values(), default=0), peak_risk_pct=round(max(
                   (t["combined_pct"] for t in trades), default=0), 6),
                   buys=r["buy"]["n"], sells=r["sell"]["n"], same=sides["same"],
                   opposite=sides["opposite"], opposite_net=round(sum(t["usd"] for t in trades
                   if t["context"] == "opposite"), 6), groups=len(book.groups),
                   mixed_groups=sum(bool(g["buys"] and g["sells"]) for g in book.groups),
                   group_trades=group_n, group_net=round(sum(g["net_usd"] for g in book.groups), 6),
                   margin_skips=book.skips["margin"], spread=r["spread"], cost_multiplier=cost)
    return metrics, book, r["month_usd"]


def save(name, records):
    with (DOC/name).open("w", newline="", encoding="utf8") as f:
        out = csv.DictWriter(f, fieldnames=records[0].keys())
        out.writeheader()
        out.writerows(records)


def compare_sequences(ledger):
    """Reconcile all trades from first entry until flat and match by minute and side."""
    sequences, differences = [], []

    def key(t):
        return t["opened"], t["side"]

    def dollars(trades):
        return round(sum(float(t["usd"]) for t in trades), 8)

    covered = {key(t):t for t in ledger if t["test"] == "Covered"}
    for name, _, _ in CASES:
        current = {key(t):t for t in ledger if t["test"] == name}
        pieces = []
        for t in sorted(current.values(), key=key):
            if t["context"] == "flat":
                pieces.append([])
            pieces[-1].append(t)
        for part in pieces:
            first = part[0]
            reverse = [t for t in part if t["context"] == "opposite"]
            sequences.append(dict(test=name, opened=first["opened"],
                                  closed=max(t["closed"] for t in part), tickets=len(part),
                                  opposite=len(reverse), opposite_net=dollars(reverse),
                                  net_usd=dollars(part), group_tickets=sum(t["reason"] == "group" for t in part),
                                  covered_first_usd=covered.get(key(first), {}).get("usd", "")))
        common = current.keys() & covered.keys()
        extra, absent = current.keys() - common, covered.keys() - common
        added = dollars(current[i] for i in extra)
        missing = dollars(covered[i] for i in absent)
        changed = round(dollars(current[i] for i in common) - dollars(covered[i] for i in common), 8)
        effect = round(added - missing + changed, 8)
        if abs(effect - dollars(current.values()) + dollars(covered.values())) > 1.e-6:
            raise ValueError("Comparison did not reconcile")
        differences.append(dict(test=name, added=len(extra), added_usd=added, absent=len(absent),
                                absent_usd=missing, common=len(common), common_change_usd=changed,
                                total_change_usd=effect))
    save("sequences.csv", sequences)
    save("versus-covered.csv", differences)


def main():
    bars, _ = load_extension()
    broker, prior = engine(bars, EXT_END), january(bars)
    feed = engine(load_transfer()[0], TRANSFER_END)
    _, tape, _ = load_inputs()
    # A regular setup always has priority, including when its order is rejected.
    full = {e:swing_plans(e.f) | e.base for e in (broker, prior, feed)}
    scenarios = [
        ("base", broker, EXT_START, EXT_END, {}),
        ("wide", broker, EXT_START, EXT_END, dict(spread=.32)),
        ("stress", broker, EXT_START, EXT_END, dict(cost=2)),
        ("early", broker, EXT_START, JULY, {}),
        ("later", broker, JULY, EXT_END, {}),
        ("january", prior, JAN, EXT_START, {}),
        ("broker22", broker, TRANSFER_START, TRANSFER_END, {}),
        ("broker37", broker, TRANSFER_START, TRANSFER_END, dict(spread=TRANSFER_SPREAD)),
        ("twelve22", feed, TRANSFER_START, TRANSFER_END, {}),
        ("twelve37", feed, TRANSFER_START, TRANSFER_END, dict(spread=TRANSFER_SPREAD)),
        ("ticks", broker, TICK_START, END, dict(ticks=tape)),
        ("delay", broker, TICK_START, END, dict(ticks=tape, delay=1))]
    with (CONTROL/"capacity.csv").open(encoding="utf8") as f:
        previous = {(r["policy"], r["scenario"]):r for r in csv.DictReader(f)
                    if r["target"] == "3" and r["slots"] == r["daily_limit"] == "10"}
    table, groups, ledger, months, checks = [], [], [], [], []
    benchmark = previous["covered", "base"]
    for name, mode, group_r in CASES:
        case = dict(test=name, mode=mode, group_r=group_r)
        runs = {}
        for scenario, e, start, end, opts in scenarios:
            plans = e.base if mode in ("covered", "independent") else full[e]
            r, book, monthly = evaluate(e, plans, start, end, mode, group_r, **opts)
            runs[scenario] = r
            if not group_r and (mode, scenario) in previous:
                old = previous[mode, scenario]
                for key in ("peak_open","net_usd","closed","opposite","equity_drawdown_pct"):
                    if r[key] != float(old[key]):
                        raise ValueError((case, scenario, key, r[key], old[key]))
            table.append(dict(**case, scenario=scenario, **r))
            groups.extend(dict(**case, scenario=scenario, **g) for g in book.groups)
            if scenario == "base":
                months.extend(dict(**case, month=k, net_usd=v) for k,v in sorted(monthly.items()))
                for t in sorted(book.ledger, key=lambda x:x["opened"]):
                    ledger.append(dict(**case, opened=stamp(t["opened"]), closed=stamp(t["closed"]),
                                       source="swing" if t["period"] < 0 else "regular",
                                       context=t["context"], side=t["side"], reason=t["reason"],
                                       **{k:round(t[k], 8) for k in ("entry","sl","tp","exit","lots",
                                         "usd","basis","planned","combined_pct")}))
        b = runs["base"]
        gains = b["net_usd"] > float(benchmark["net_usd"])
        dd = b["equity_drawdown_pct"] <= float(benchmark["equity_drawdown_pct"])
        flags = {s:runs[s]["net_usd"] > 0 for s in ("early","later","wide","stress","twelve22","twelve37")}
        checks.append(dict(**case, beats_covered=gains, drawdown_ok=dd, **flags,
                           passed=gains and dd and all(flags.values())))
        print(name, *(b[k] for k in ("closed","peak_open","opposite","groups","mixed_groups",
                                    "net_usd","equity_drawdown_pct")), checks[-1]["passed"], flush=True)
    DOC.mkdir(parents=True, exist_ok=True)
    compare_sequences(ledger)
    for path, rows in (("comparison.csv", table), ("groups.csv", groups), ("trades.csv", ledger),
                       ("months.csv", months), ("checks.csv", checks)):
        save(path, rows)


if __name__ == "__main__":
    main()
