"""Check directional sizing and stops and stress every exposed 2026 M1 open offline."""
from math import floor
from pathlib import Path
import csv
import sys

if __name__ == "__main__":
    def offline(event, args):
        if event == "socket.connect" or (event == "import" and args[0].split(".")[0] == "MetaTrader5"):
            raise RuntimeError("Offline archive only")
    sys.addaudithook(offline)

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
import m1_directional as model
import m1_u04select_guard as prior
from m1_u04select_gaps import is_strong
from m1_ueadaptive_gaps import (EPS, bracket, budget, compare, gap, require, route, summarize,
                                verify_branch)

REFERENCE = ("E03Q", "EGuard")
BUY_PERIOD = {31: "reversal", 32: "retest", 33: "trend"}


def policy(name, side):
    """Independent scale, activation in R and trail distance in ATR."""
    if side > 0:
        reduced = name in ("BuyRisk", "RiskPair", "Split")
        early = name in ("BuyEarly", "TrailPair", "Split")
        late = name == "BuyLate"
        scale = .5 if reduced else 1.
    else:
        reduced = name in ("SellRisk", "RiskPair", "Split")
        early = name == "SellEarly"
        late = name in ("SellLate", "TrailPair", "Split")
        scale = .75 if reduced else 1.
    trail = (1., 1.25) if early else (2.25, 2.5) if late else (1.75, 2.)
    return scale, trail


def check_stops(book, m, tickets, settings):
    """Rebuild active stops at every minute open using only preceding ranges."""
    stops = {minute: t["original_sl"] for minute, t in tickets.items()}
    log = {(q["opened"], q["moved"]): q for q in book.moves}
    require(len(log) == len(book.moves) == book.trail_updates, "Duplicate or missing stop updates")
    moved = set()
    for minute, at in book.snapshots.items():
        side = at.side
        price = at.bid if side == 1 else at.ask
        for p in at.holdings:
            t = tickets[p.opened]
            require(side == t["side"] and p.entry == t["entry"] and
                    min(side*(price-p.stop), side*(t["tp"]-price)) > 0, "Open bracket mismatch")
            before = expected = stops[p.opened]
            if p.opened in settings and p.opened < minute:
                trigger, distance = settings[p.opened]
                if side*(price-p.entry)+EPS >= trigger*abs(p.entry-t["original_sl"]):
                    i = int(m["time"].searchsorted(minute))
                    require(i >= 15 and minute-m["time"][i-15] == 900, "Missing trailing history")
                    atr = round(sum(max(m["high"][j], m["close"][j-1])-
                                    min(m["low"][j], m["close"][j-1]) for j in range(i-14, i))/14, 8)
                    candidate = side*floor((side*price-distance*atr)*100+1.e-9)/100
                    if (side*(candidate-before) > EPS and side*(candidate-p.entry)+EPS >= at.slip+at.fee
                            and min(side*(price-candidate), side*(t["tp"]-price)) >= .20-EPS):
                        expected = candidate
                        q = log.pop((model.stamp(p.opened), model.stamp(minute)))
                        require((q["side"], q["old"], q["new"], q["price"], q["atr"]) ==
                                (side, before, expected, price, atr), "Stop differs from archived quote")
                        moved.add(p.opened)
            require(p.stop == expected, "Unexpected stop")
            stops[p.opened] = expected
    require(not log and moved <= settings.keys() and all(t["sl"] == stops[o] for o, t in tickets.items()),
            "Unmatched final stops")
    return dict(trail_updates=book.trail_updates, eligible_tickets=len(settings),
                trailed_tickets=len(moved), buy_updates=sum(q["side"] == 1 for q in book.moves),
                sell_updates=sum(q["side"] == -1 for q in book.moves))


def orders(book, m, plans):
    name = book.test_name
    require(book.limit == 4. and book.profile.ticket == 3.5
            and book.profile.book == book.profile.daily == 4, "Unexpected risk settings")
    cash = peak = 1000.
    streak = cursor = constrained = 0
    settings = {}
    by_open = {t["opened"]: t for t in book.ledger}
    require(len(by_open) == len(book.ledger), "Nonunique opening times")
    for minute, t in sorted(by_open.items()):
        while cursor < len(book.ledger) and book.ledger[cursor]["closed"] < minute:
            pnl = book.ledger[cursor]["usd"]
            cash += pnl
            peak = max(peak, cash)
            if pnl:
                streak = streak+1 if pnl < 0 else 0
            cursor += 1
        at = book.snapshots[minute]
        positions = [p for p in at.holdings if p.opened != minute]
        mark = at.bid if at.side == 1 else at.ask
        basis = min(cash, cash+sum(p.lots*(at.side*(mark-p.entry)-.17) for p in positions))
        day_open = 1000.+sum(p["usd"] for p in book.ledger[:cursor]
                             if p["closed"]//86400 < minute//86400)
        require(abs(cash-at.cash) < EPS and abs(peak-t["order_peak"]) < EPS
                and abs(basis-t["basis"]) < EPS and abs(day_open-t["day_open"]) < EPS
                and streak == t["streak"], "Pre-entry account mismatch")
        i = int(m["time"].searchsorted(minute))
        unit = bracket(m, i, plans[i], at, t)
        verify_branch(m, i, t, basis, peak)
        ctx = book.info[minute]
        require(t["signal_side"] == t["side"] == at.side and t["period"] == plans[i].period
                and t["strong"] == (minute in book.strong) and (ctx.kind == "pullback") == (t["period"] == 21),
                "Wrong period, side or pullback tier")
        if t["period"] in BUY_PERIOD:
            require(at.side == 1 and ctx.kind == t["setup_type"] == BUY_PERIOD[t["period"]],
                    "Wrong new buy classification")
        _, _, raw, _ = route("E03Q", m, i, ctx, t, basis, peak)
        scale, trail = policy(name, at.side)
        selected = (name == "EGuard" and t["strong"] and 1-basis/peak+EPS < .02
                    and ctx.atr+EPS >= 3*.49 and ctx.ratio <= 1.5+EPS and ctx.last_tr+EPS < 2.4*ctx.atr)
        factor = 1. if selected else raw*scale
        ceiling = 4.*factor
        require((selected, scale, ceiling, factor) == (t["selected"], t["side_scale"], t["ceiling"], t["factor"])
                and (not selected) == book.wants_trail(minute) == t["trail_eligible"]
                and t["route"] == ("attack" if selected else "defend"), "Unexpected submission policy")
        if not selected:
            require(trail == (t["trail_trigger"], t["trail_distance"]), "Directional trailing mismatch")
            settings[minute] = trail
        tier = budget(streak, t["strong"])
        require(tier == t["original_tier"], "Risk tier changed")
        if t["period"] == 21 and t["entry_atr"]+EPS < 8*.22:
            tier *= .5
        used = sum(p.lots for p in positions)
        free = max(0., ceiling*basis/at.ask-used)
        risk = basis*tier*factor/100/unit
        gross = at.ask*(used+t["lots"])/basis
        require(t["lots"] == min(1000., floor(100*min(free, risk)+1.e-10)/100)
                and abs(t["gross_at_order"]-gross) < EPS and gross <= ceiling+EPS and ceiling <= 4.+EPS
                and abs(unit*t["lots"]-t["planned"]) < EPS
                and abs(t["tier"]-100*min(free, risk)*unit/basis) < EPS, "Volume or gross mismatch")
        constrained += int(free < risk-EPS)
        total = sum(by_open[p.opened]["planned"] for p in at.holdings)
        require(total <= basis*.04+EPS and cash-total >= .96*day_open-EPS
                and abs(100*total/basis-t["portfolio_pct"]) < EPS
                and abs(100*((cash-total)/day_open-1)-t["projected_day_pct"]) < EPS, "Book or day budget")
    audit = check_stops(book, m, by_open, settings)
    return dict(**audit, peak_gross=round(max(t["gross_at_order"] for t in book.ledger), 8),
                cap_reductions=constrained, buys=sum(t["side"] == 1 for t in book.ledger),
                sells=sum(t["side"] == -1 for t in book.ledger),
                new_buys=sum(t["period"] in BUY_PERIOD for t in book.ledger),
                scaled=sum(t["side_scale"] < 1. for t in book.ledger))


def inspect(series, code, ledgers, study):
    class Observed(gap.Observe, model.Book):
        pass

    r, b = model.run(*series, code, gap.EXT_START, gap.EXT_END, book_type=Observed)
    name = code.split("-")[0]
    require(r["sessions"] == 231 and r["code"] == code and r["model"] == name == b.test_name
            and b.name == "E03Q", "Coverage or model mismatch")
    fills = [dict(t, opened=model.stamp(t["opened"]), closed=model.stamp(t["closed"])) for t in b.ledger]
    for label, observed in (("history", [r]), ("trades", fills), ("stops", b.moves)):
        compare(observed, [x for x in ledgers[label] if x["code"] == code], label+" "+code)
    gap.verify(b.ledger, b.snapshots, b.exit_index)
    m, data = series
    times = np.array(list(b.snapshots))
    ix = m["time"].searchsorted(times)
    require(np.all(np.diff(times) > 0) and np.array_equal(m["time"][ix], times)
            and np.array_equal(m["open"][ix], [at.bid for at in b.snapshots.values()]),
            "Missing minute or bid mismatch")
    args, plans, _ = model.inputs(data, name)["U04"]
    require(all(9 <= t["opened"]//3600 % 24 < 12 or 15 <= t["opened"]//3600 % 24 < 19
                for t in b.ledger), "Wrong entry hours")
    require(all((int(m["time"][i]) in args[3]) == is_strong(study, i, p.side)
                for i, p in plans.items() if p.period in BUY_PERIOD), "Wrong new buy risk tier")
    audit = orders(b, m, plans)
    require(all(r[k] == audit[k] for k in ("buys", "sells", "peak_gross", "trail_updates")),
            "Exposure or trailing count changed")
    return b.snapshots.values(), len(b.ledger), audit


def reconcile(rows):
    checks = {(r["code"], float(r["jump_pct"])): r for r in prior.read("gaps")
              if r["code"].split("-")[0] in REFERENCE}
    require(len(checks) == 6, "Missing E03Q or EGuard stress records")
    for (code, jump), previous in checks.items():
        row = next(r for r in rows if (r["code"], r["jump_pct"]) == (code, jump))
        require(all(row[k] == float(v) for k, v in previous.items() if k != "code"),
                f"Control gap result changed for {code}")


def main():
    codes = model.panel()
    require(len(codes) == len(set(codes)) == 20 and tuple(model.BENCH) == REFERENCE, "Unexpected panel")
    ledgers = {k: [r for r in model.read(k) if r.get("phase", "base") == r["cost"] == "base"]
               for k in ("history", "trades", "stops")}
    study = gap.engine(gap.load_extension()[0], gap.EXT_END)
    series = model.prepare(study)
    rows, examples, incidents = [], [], []
    for code in codes:
        views, trades, audit = inspect(series, code, ledgers, study)
        prev = None
        for q in gap.BPS:
            row, details, flags = summarize(code, q, views, trades)
            require(row["margin_warning"] == len(flags) == row["nonpositive"]+row["margin_only"],
                    "Incorrect incident count")
            require(not prev or all(row[k] >= prev[k] for k in
                    ("max_loss_pct", "max_loss_usd", "margin_warning", "nonpositive")),
                    "Non-monotonic stress severity")
            losses = [(gap.shock(at, q)["lost_pct"], at.side) for at in views]
            exposed = sum(loss > 10+EPS for loss, _ in losses)
            sides = {}
            for side, label in ((1, "buy"), (-1, "sell")):
                side_losses = [loss for loss, s in losses if s == side]
                sides[label+"_minutes"] = len(side_losses)
                sides[label+"_max_loss_pct"] = round(max(side_losses), 6) if side_losses else None
            require(max(sides[k] or 0. for k in ("buy_max_loss_pct", "sell_max_loss_pct"))
                    == row["max_loss_pct"], "Worst loss attribution")
            rows.append(dict(**row, **audit, **sides, over_ten=exposed))
            examples.extend(details)
            incidents.extend(flags)
            prev = row
        print(code, trades, len(views), row["max_loss_pct"], row["nonpositive"], exposed, flush=True)
    reconcile(rows)
    require(len(rows) == 60 and len(examples) == 180, "Incomplete stress tests")
    folder = model.DOC/"gaps"
    folder.mkdir(parents=True, exist_ok=True)
    for name, items in (("summary", rows), ("extremes", examples), ("incidents", incidents)):
        fields = list(items[0]) if items else [k for k in examples[0] if k != "measure"]
        with (folder/(name+".csv")).open("w", encoding="utf8", newline="") as stream:
            writer = csv.DictWriter(stream, fields)
            writer.writeheader()
            writer.writerows(items)
    (folder/"GAPS.md").write_text(report(codes, rows), encoding="utf8")


def report(codes, rows):
    idx = {(r["code"], r["jump_pct"]): r for r in rows}
    def percentage(value):
        return "—" if value is None else f"{value:.2f}%"
    a, s = idx["E03Q-P35", 2.], idx["Split-P35", 2.]
    out = ["# Sudden adverse gold moves by trade direction", "",
           f'The largest equity loss on a 2% jump was {percentage(s["max_loss_pct"])} for Split '
           f'and {percentage(a["max_loss_pct"])} for E03Q. The research limit is 10%.', "",
           "Each column gives the largest immediate loss as a share of equity just before a "
           "hypothetical move. The last two columns split the 2% test by the side held. A dash "
           "indicates no open position on that side.", "",
           "| Account | Buys | Sells | Peak held | 0.5% gap | 1% gap | 2% gap | Buy at 2% | Sell at 2% |",
           "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for code in codes:
        x, y, z = (idx[code, q/100] for q in gap.BPS)
        out.append(f'| {code} | {z["buys"]} | {z["sells"]} | {z["peak_exposure"]:.2f}× | '
                   f'{x["max_loss_pct"]:.2f}% | {y["max_loss_pct"]:.2f}% | {z["max_loss_pct"]:.2f}% | '
                   f'{percentage(z["buy_max_loss_pct"])} | {percentage(z["sell_max_loss_pct"])} |')
    out += ["", "## Position and stop checks", "",
            "Split halves the buy risk budget and gross ceiling and uses 75% of both limits for "
            "sells. The corresponding maximums at entry are 2× and 3×. While held, exposure uses "
            "bid value divided by net liquidation equity and can exceed the initial limit.", "",
            f'Split changed buy stops {s["buy_updates"]} times and sell stops {s["sell_updates"]} times. '
            "Its buy stops can tighten at 1R using a 1.25 ATR gap. Sell stops can tighten at 2.25R "
            "using 2.5 ATR. One R is the initial stop distance.", "",
            "We checked every initial bracket, lot size, combined and daily budget, open quantity "
            "and stop change against the standard-cost replay. Both controls matched all three "
            "earlier tests.", "",
            "## Method", "",
            "Each account started at $1,000 with 1:500 leverage over 231 MT5 sessions from "
            "February 2 to December 22, 2026. Positions remained under management during the "
            "midday entry break.", "",
            "After opening fills and stop updates, we shocked each exposed minute separately before "
            "the high and low. Bids moved against the position, rounded outward to cents. The spread "
            "stayed at $0.22, slippage at $0.10 per fill and fees at $0.07 per ounce round trip. "
            "A jump may cross a stop. Adjacent observations overlap. These hypothetical losses "
            "measure exposure without estimating odds or actual liquidation prices.", "",
            "[Summary](summary.csv) · [Worst observations](extremes.csv) · [Margin warnings](incidents.csv)", "",
            "Reproduce with the saved archives, history, trades and stops by running "
            "`mt5_bridge\\.venv\\Scripts\\python.exe -B scripts\\research\\m1_directional_gaps.py` "
            "from the project root.", ""]
    return "\n".join(out)


if __name__ == "__main__":
    main()
