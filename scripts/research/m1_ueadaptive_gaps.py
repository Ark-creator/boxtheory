"""Reconcile the adaptive ledgers and stress every exposed 2026 M1 open offline."""
from math import floor
from pathlib import Path
from types import SimpleNamespace
import csv
import sys

if __name__ == "__main__":
    def offline(event, args):
        if event == "socket.connect" or (event == "import" and args[0].split(".")[0] == "MetaTrader5"):
            raise RuntimeError("Offline archive only")
    sys.addaudithook(offline)

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
import m1_ueadaptive as model
import m1_g15exit as u04
import m1_qexposure as e03
from m1_g15exit_gaps import (EPS, bracket, budget, check_stops, gap, inputs, require,
                             summarize, verify_branch)
from m1_entryguard_gaps import earlier_prices
from m1_qualitysize_gaps import adjustment, market

LIMIT = dict(E03Q=4., U04=None, UEdef=4., UE48=4.8, UE80=8.)
REFERENCE = dict(E03Q=e03, U04=u04)


def compare(actual, archived, label):
    """The observer may add metadata but must leave every saved fill unchanged."""
    require(len(actual) == len(archived), f"Wrong {label} count")
    for r, saved in zip(actual, archived):
        for k, v in r.items():
            require(k in saved and ("" if v is None else str(v)) == saved[k],
                    f"Mismatch in {label} field {k} at {r.get('opened', 'summary')}")


def route(name, m, i, ctx, t, basis, peak):
    """Reconstruct the switch independently from completed bars and settled cash."""
    side = t["side"]
    veto = earlier_prices(m, i, ctx)(side)[2]
    if name != "U04":
        require(not veto and not inputs(m, i, side)[0], "Blocked entry filled")
    m5_end = i-int(m["time"][i])//60%5
    m5 = np.sign(m["close"][m5_end-1]-m["open"][m5_end-5])
    require(m5 == ctx.m5, "Wrong M5 bar")
    flip = side*ctx.earlier <= -.2+EPS
    noisy = ctx.turns >= 10 and abs(ctx.efficiency) <= .2+EPS
    edge = ctx.prior_high if side > 0 else ctx.prior_low
    mixed = side*(ctx.last_close-edge) > 0 and abs(ctx.hour) <= .2+EPS
    pattern = "turn" if flip else "oscillation" if noisy else "mixed" if mixed else "other"
    push = side*ctx.body > 0 and side*ctx.fast+EPS >= .2
    quiet = ctx.atr+EPS < 3*.49
    opposed = side*ctx.hour <= -.2+EPS
    weak = quiet or opposed or (not push and (noisy or abs(ctx.hour) <= .1+EPS))
    good = (not (quiet or opposed or veto) and (flip or noisy or mixed) and push
            and side in (m5, ctx.m15, ctx.m30) and ctx.ratio <= 1.5+EPS
            and ctx.last_tr+EPS < 2.4*ctx.atr)
    dd = max(0., 1.-basis/peak)
    require((pattern, weak, good) == (t["pattern"], t["weak"], t["opportunity"])
            and abs(t["drawdown"]-dd) < EPS, "Signal or account mismatch")
    if name == "U04" or (name in ("UE48", "UE80") and good and dd+EPS < .02):
        return "attack", LIMIT[name], 1., 1.
    factor = adjustment("E03Q", market(m, i, side), basis, peak)[1]
    brake = 1.
    if name != "E03Q":
        brake = next((b for threshold, b in ((.06, .25), (.04, .5), (.02, .75))
                      if dd+EPS >= threshold), 1.)
        factor *= brake*(.5 if weak else 1.)
    reduced = name != "E03Q" and (weak or brake < 1.)
    return "reduce" if reduced else "defend", 4.*factor, factor, brake


def orders(book, m, plans):
    name = book.name
    require(book.limit == LIMIT[name] and book.profile.ticket == 3.5
            and book.profile.book == book.profile.daily == 4, "Unexpected risk settings")
    cash = peak = 1000.
    streak = cursor = constrained = 0
    allowed = set()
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
        style, ceiling, factor, brake = route(name, m, i, book.info[minute], t, basis, peak)
        require((style, ceiling, factor, brake) == (t["route"], t["ceiling"], t["factor"], t["brake"]),
                "Unexpected decision")
        if style != "attack":
            allowed.add(minute)
        tier = budget(streak, t["strong"])
        require(tier == t["original_tier"], "Risk tier changed")
        if t["period"] == 21 and t["entry_atr"]+EPS < 8*.22:
            tier *= .5
        used = sum(p.lots for p in positions)
        free = max(0., ceiling*basis/at.ask-used) if ceiling else float("inf")
        risk = basis*tier*factor/100/unit
        gross = at.ask*(used+t["lots"])/basis
        require(t["lots"] == min(1000., floor(100*min(free, risk)+1.e-10)/100)
                and abs(t["gross_at_order"]-gross) < EPS and (ceiling is None or gross <= ceiling+EPS)
                and abs(unit*t["lots"]-t["planned"]) < EPS
                and abs(t["tier"]-100*min(free, risk)*unit/basis) < EPS, "Volume or gross mismatch")
        constrained += int(free < risk-EPS)
        total = sum(by_open[p.opened]["planned"] for p in at.holdings)
        require(total <= basis*.04+EPS and cash-total >= .96*day_open-EPS
                and abs(100*total/basis-t["portfolio_pct"]) < EPS
                and abs(100*((cash-total)/day_open-1)-t["projected_day_pct"]) < EPS, "Book or day budget")
    # The reusable stop checker assumes 6x, so check the true caps separately above.
    proxy = SimpleNamespace(ledger=book.ledger, hybrid=None, policy_rule=book.policy_rule,
                            wants_trail=allowed.__contains__, moves=book.moves, limit=None,
                            snapshots=book.snapshots, trail_updates=book.trail_updates)
    audit = check_stops(proxy, m)
    if 0 < len(allowed) < len(book.ledger):
        audit["trailing_branch"] = "defend and reduce"
    return dict(**audit, peak_gross=round(max(t["gross_at_order"] for t in book.ledger), 8),
                cap_reductions=constrained, attacks=len(book.ledger)-len(allowed),
                above_four=sum(t["gross_at_order"] > 4+EPS for t in book.ledger))


def inspect(series, code, ledgers):
    class Observed(gap.Observe, model.Book):
        pass

    r, b = model.run(*series, code, gap.EXT_START, gap.EXT_END, book_type=Observed)
    require(r["sessions"] == 231 and r["code"] == code, "Coverage mismatch")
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
    audit = orders(b, m, data["U04"][1])
    require(all(r[k] == audit[k] for k in ("peak_gross", "attacks", "above_four", "trail_updates")),
            "Exposure or trailing count changed")
    return b.snapshots.values(), {t["opened"]: t["route"] for t in b.ledger}, audit


def reconcile(rows):
    checks = {(r["code"], float(r["jump_pct"])): r for name, src in REFERENCE.items()
              for r in src.read("gaps/summary") if r["code"] == name+"-P35"}
    require(len(checks) == 6, "Missing earlier controls")
    for (code, jump), previous in checks.items():
        row = next(r for r in rows if (r["code"], r["jump_pct"]) == (code, jump))
        require(all(row[k] == float(previous[k]) for k in row if k in previous
                    and k not in ("code", "trailing_branch")), "Control gap result changed")


def main():
    codes = model.panel()
    require(set(codes) == {name+"-P35" for name in LIMIT} and len(codes) == 5, "Unexpected panel")
    ledgers = {k: [r for r in model.read(k) if r.get("phase", "base") == r["cost"] == "base"]
               for k in ("history", "trades", "stops")}
    series = model.prepare(gap.engine(gap.load_extension()[0], gap.EXT_END))
    rows, examples, incidents = [], [], []
    for code in codes:
        views, routes, audit = inspect(series, code, ledgers)
        prev = None
        for q in gap.BPS:
            row, details, flags = summarize(code, q, views, len(routes))
            require(row["margin_warning"] == len(flags) == row["nonpositive"]+row["margin_only"],
                    "Incorrect incident count")
            require(not prev or all(row[k] >= prev[k] for k in
                    ("max_loss_pct", "max_loss_usd", "margin_warning", "nonpositive")),
                    "Non-monotonic stress severity")
            losses = [(gap.shock(at, q)["lost_pct"], any(routes[p.opened] == "attack"
                       for p in at.holdings)) for at in views]
            exposed = sum(loss > 10+EPS for loss, _ in losses)
            aggressive = sum(flag for _, flag in losses)
            rows.append(dict(**row, **audit, over_ten=exposed, attack_minutes=aggressive,
                             over_ten_with_attack=sum(loss > 10+EPS and flag for loss, flag in losses)))
            examples.extend(details)
            incidents.extend(flags)
            prev = row
        print(code, len(routes), len(views), row["max_loss_pct"], row["nonpositive"], exposed, flush=True)
    reconcile(rows)
    require(len(rows) == 15 and len(examples) == 45, "Incomplete stress tests")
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
    out = ["# Exposure to a sudden adverse move in gold", "",
           "Each gap column shows the largest drop from equity just before a hypothetical jump. "
           "The study allows up to a 10% loss in the 2% jump.", "",
           "| Strategy | Fills | Peak at order | Peak while held | 0.5% gap | 1% gap | 2% gap | Over 10% | Equity ≤ $0 |",
           "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for c in codes:
        a, b, d = (idx[c, q/100] for q in gap.BPS)
        out.append(f'| {c} | {d["trades"]} | {d["peak_gross"]:.2f}× | {d["peak_exposure"]:.2f}× | '
                   f'{a["max_loss_pct"]:.2f}% | {b["max_loss_pct"]:.2f}% | '
                   f'{d["max_loss_pct"]:.2f}% | {d["over_ten"]:,} | {d["nonpositive"]:,} |')
    out += ["", "The last two columns count exposed minute opens in the 2% test. A loss above "
            "100% indicates possible account exhaustion. No account was continued at a stressed "
            "value. Adjacent minutes can involve the same trades, so counts cannot estimate odds.", ""]
    for code in ("UE48-P35", "UE80-P35"):
        r = idx[code, 2.]
        out.append(f'- {code} used aggressive sizing on {r["attacks"]} fills. '
                   f'Of {r["held_minutes"]:,} exposed minutes, {r["attack_minutes"]:,} included an '
                   f'aggressive trade. In those minutes, {r["over_ten_with_attack"]:,} shocks '
                   'cost more than 10% of equity.')
    out += ["", "## Method", "",
            "The replay uses 231 archived MT5 sessions from February 2 through December 22, 2026, "
            "starting at $1,000 with 1:500 leverage. Order exposure divides total ask value by the "
            "smaller of equity and balance. While held, exposure uses bid value divided by net "
            "liquidation equity.", "",
            "After opening fills, exits and stop updates, we shocked a fresh copy of each exposed "
            "minute before processing its high and low. Bids fell for buys and rose for sells, rounded "
            "outward to cents. The spread stayed at $0.22. The marks include $0.10 slippage per fill "
            "and $0.07 round-trip fees per ounce. Stops can be crossed. Margin warnings use a "
            "diagnostic threshold of 20% of margin held. Actual liquidation and execution are unknown.", "",
            "We matched the standard-cost ledger, stop updates and two earlier controls, and "
            "rechecked decisions, lot sizes, risk limits and active positions from the archived bars.", "",
            "[Summary](summary.csv) · [Worst observations](extremes.csv) · [Flagged minutes](incidents.csv)", "",
            "With the local candle archives and the study’s history, trades and stops CSVs, run "
            "`mt5_bridge\\.venv\\Scripts\\python.exe -B scripts\\research\\m1_ueadaptive_gaps.py` "
            "from the project root.", ""]
    return "\n".join(out)


if __name__ == "__main__":
    main()
