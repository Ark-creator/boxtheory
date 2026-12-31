"""Verify U04 strong signals, actual sizing and minute-open jump exposure offline."""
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
import m1_u04select as model
import m1_ueadaptive as prior
from m1_ueadaptive_gaps import (EPS, bracket, budget, check_stops, compare, gap, inputs,
                                require, summarize, verify_branch, earlier_prices, adjustment, market)
from m1_execution_2025 import CACHE, history, START, END
from m1_execution_data import FINAL, TICK_START, history as quote_history

LIMIT = {"E03Q": 4., "UE48": 4.8}
PARENT = {**{k: k for k in LIMIT}, **{k[0]+mode: k for k in LIMIT
                                     for mode in ("Only", "Fixed", "Switch", "Cap")}}


def is_strong(study, i, side):
    """Derive a flag from candles that closed no later than the order minute."""
    m = study.f.m
    minute = int(m["time"][i])
    require(i >= 60 and minute-m["time"][i-60] == 3600, "Incomplete M1 window")
    def closes(tf, seconds, count):
        bars = study.f.bars[tf]
        end = int(np.searchsorted(bars["time"], minute-seconds, side="right"))
        require(end >= count and bars["time"][end-1]+seconds == minute//seconds*seconds,
                "Missing higher-timeframe close")
        return bars["close"][end-count:end]
    h, f = closes("H1", 3600, 50), closes("H4", 14400, 25)
    fast, slow = (round(float(sum(h[-n:]))/n, 8) for n in (25, 50))
    trend = (side*(h[-1]-fast) > 0 and side*(fast-slow) > 0
             and side*(f[-1]-round(float(sum(f))/25, 8)) > 0)
    def confirms(n):
        end = i-(minute//60 % n)
        return side*(m["close"][end-1]-m["open"][end-n]) > 0
    close, opening, low, high = (m[k][i-1] for k in ("close", "open", "low", "high"))
    tr = [max(m["high"][k], m["close"][k-1])-min(m["low"][k], m["close"][k-1])
          for k in range(i-14, i)]
    atr = round(float(sum(tr))/14, 8)
    valid = low > 0 and low <= min(close, opening) and high >= max(close, opening) and 0 < high-low <= 2.5*atr
    return bool(valid and trend and all(confirms(n) for n in (5, 15, 30))
                and side*(close-opening)+1.e-9 >= .5*atr)


def verify_strong(study, series, sample, start, end):
    """Only decision times with a matching U04 proposal can use a strong flag."""
    m, data = series
    args, plans, info = data["U04"]
    base, original, _ = prior.prepare(study)[1]["U04"]
    def eligible(t):
        hour = t//3600 % 24
        return 9 <= hour < 12 or 15 <= hour < 19
    require(plans == {i: p for i, p in original.items() if eligible(int(m["time"][i]))},
            "Expected only the midday proposals to be excluded")
    strong, checked, kept = set(), set(), set()
    counts = dict(sample=sample, checked=0, excluded=0, eligible=0, strong=0,
                  original=0, pullback=0, buys=0, sells=0)
    for i, p in original.items():
        t = int(m["time"][i])
        if not start <= t < end:
            continue
        flag = is_strong(study, i, p.side)
        require(flag == (t in base[3]) and not (flag and is_strong(study, i, -p.side)),
                f"Original signal mismatch at {model.stamp(t)}")
        checked.add(t)
        counts["checked"] += 1
        if i not in plans:
            counts["excluded"] += 1
            continue
        kind = "pullback" if p.period == 21 else "original"
        require(flag == (t in args[3]) and info[t].kind == kind, "Changed signal type or direction")
        kept.add(t)
        counts["eligible"] += 1
        if flag:
            strong.add(t)
            counts["strong"] += 1
            counts["buys" if p.side > 0 else "sells"] += 1
            counts[kind] += 1
    counts["unused_original_flags"] = sum(t not in checked for t in base[3] if start <= t < end)
    require(counts["checked"] == len(checked) and counts["eligible"] == len(kept)
            and counts["strong"] == len(strong) == counts["original"]+counts["pullback"]
            == counts["buys"]+counts["sells"], "Signal count mismatch")
    return strong, counts


def archived_signals():
    for sample, study, start, end in (
            ("2025", history(np.load(CACHE, allow_pickle=False))[0], START, END),
            ("quotes", gap.engine(quote_history()[0], FINAL), TICK_START, FINAL)):
        _, counts = verify_strong(study, model.prepare(study), sample, start, end)
        yield counts


def route(name, m, i, ctx, t, basis, peak, selected, use_u04_size):
    """Reconstruct the switch independently from completed bars and settled cash."""
    side = t["side"]
    veto = earlier_prices(m, i, ctx)(side)[2]
    if not selected:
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
    if use_u04_size or (name == "UE48" and good and dd+EPS < .02):
        return "attack", LIMIT[name], 1., 1.
    factor = adjustment("E03Q", market(m, i, side), basis, peak)[1]
    brake = 1.
    if name != "E03Q":
        brake = next((b for threshold, b in ((.06, .25), (.04, .5), (.02, .75))
                      if dd+EPS >= threshold), 1.)
        factor *= brake*(.5 if weak else 1.)
    reduced = name != "E03Q" and (weak or brake < 1.)
    style = "attack" if selected else "reduce" if reduced else "defend"
    return style, 4.*factor, factor, brake


def orders(book, m, plans, strong):
    name = book.name
    mode = book.test_name[1:] if book.test_name not in LIMIT else "control"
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
        flag = minute in strong
        require(flag == t["strong"] and (mode != "Only" or flag), "Strong flag mismatch")
        selected = mode == "Cap" or (flag and (mode == "Fixed" or
                                    (mode == "Switch" and basis > (.98+model.EPS)*peak)))
        require(selected == t["selected"], "Wrong U04 override")
        style, ceiling, factor, brake = route(name, m, i, book.info[minute], t, basis, peak,
                                              selected, selected and mode != "Fixed")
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
                and abs(t["gross_at_order"]-gross) < EPS and gross <= ceiling+EPS and ceiling <= LIMIT[name]+EPS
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
                parent=name, selected=sum(t["selected"] for t in book.ledger),
                strong_count=sum(t["opened"] in strong for t in book.ledger),
                midday_minutes=sum(12 <= t//3600 % 24 < 15 for t in book.snapshots),
                above_four=sum(t["gross_at_order"] > 4+EPS for t in book.ledger))


def inspect(series, code, ledgers, strong):
    class Observed(gap.Observe, model.Book):
        pass

    r, b = model.run(*series, code, gap.EXT_START, gap.EXT_END, book_type=Observed)
    name = code.split("-")[0]
    require(r["sessions"] == 231 and r["code"] == code and r["model"] == name == b.test_name
            and b.name == b.model == model.parent(name) == PARENT[name], "Coverage or model mismatch")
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
    plans = data["U04"][1]
    expected = {int(m["time"][i]) for i in plans}-strong if name.endswith("Only") else set()
    require(b.filtered == expected and all(not 12 <= t["opened"]//3600 % 24 < 15 for t in b.ledger),
            "Wrong session or strong-only filter")
    audit = orders(b, m, plans, strong)
    require(all(r[k] == audit[k] for k in ("peak_gross", "attacks", "selected", "strong_count", "above_four", "trail_updates")),
            "Exposure or trailing count changed")
    return b.snapshots.values(), {t["opened"]: t["selected"] for t in b.ledger}, audit


def reconcile(rows):
    checks = {(r["code"], float(r["jump_pct"])): r for r in model.levels.read("hours/gaps")
              if r["skip"] == "12-15" and r["model"] in LIMIT}
    require(len(checks) == 6, "Missing midday controls")
    for (code, jump), previous in checks.items():
        row = next(r for r in rows if (r["code"], r["jump_pct"]) == (code, jump))
        require(all(row[k] == float(v) for k, v in previous.items() if k not in ("skip", "model", "code")),
                f"Control gap result changed for {code}")


def main():
    codes = model.panel()
    require(set(codes) == {name+"-P35" for name in PARENT} and len(codes) == 10, "Unexpected panel")
    ledgers = {k: [r for r in model.read(k) if r.get("phase", "base") == r["cost"] == "base"]
               for k in ("history", "trades", "stops")}
    study = gap.engine(gap.load_extension()[0], gap.EXT_END)
    series = model.prepare(study)
    strong, full = verify_strong(study, series, "2026", gap.EXT_START, gap.EXT_END)
    signals = [full, *archived_signals()]
    rows, examples, incidents = [], [], []
    for code in codes:
        views, chosen, audit = inspect(series, code, ledgers, strong)
        prev = None
        for q in gap.BPS:
            row, details, flags = summarize(code, q, views, len(chosen))
            require(row["margin_warning"] == len(flags) == row["nonpositive"]+row["margin_only"],
                    "Incorrect incident count")
            require(not prev or all(row[k] >= prev[k] for k in
                    ("max_loss_pct", "max_loss_usd", "margin_warning", "nonpositive")),
                    "Non-monotonic stress severity")
            losses = [(gap.shock(at, q)["lost_pct"], any(chosen[p.opened]
                       for p in at.holdings)) for at in views]
            exposed = sum(loss > 10+EPS for loss, _ in losses)
            selected = [loss for loss, flag in losses if flag]
            rows.append(dict(**row, **audit, over_ten=exposed, selected_minutes=len(selected),
                             max_with_selected=round(max(selected), 6) if selected else None))
            examples.extend(details)
            incidents.extend(flags)
            prev = row
        print(code, len(chosen), len(views), row["max_loss_pct"], row["nonpositive"], exposed, flush=True)
    reconcile(rows)
    require(len(rows) == 30 and len(examples) == 90, "Incomplete stress tests")
    folder = model.DOC/"gaps"
    folder.mkdir(parents=True, exist_ok=True)
    for name, items in (("summary", rows), ("extremes", examples), ("incidents", incidents),
                        ("signals", signals)):
        fields = list(items[0]) if items else [k for k in examples[0] if k != "measure"]
        with (folder/(name+".csv")).open("w", encoding="utf8", newline="") as stream:
            writer = csv.DictWriter(stream, fields)
            writer.writeheader()
            writer.writerows(items)
    (folder/"GAPS.md").write_text(report(codes, rows, full), encoding="utf8")


def report(codes, rows, full):
    idx = {(r["code"], r["jump_pct"]): r for r in rows}
    out = ["# Selecting U04 trades under sudden adverse price moves", "",
           "Each gap column shows the largest loss relative to equity immediately before a "
           "hypothetical jump. The research limit is a 10% loss on the 2% move.", "",
           "| Account | Fills | U04 overrides | Peak at order | Peak held | 0.5% gap | 1% gap | 2% gap |",
           "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for c in codes:
        a, b, d = (idx[c, q/100] for q in gap.BPS)
        out.append(f'| {c} | {d["trades"]} | {d["selected"]} | {d["peak_gross"]:.2f}× | '
                   f'{d["peak_exposure"]:.2f}× | {a["max_loss_pct"]:.2f}% | '
                   f'{b["max_loss_pct"]:.2f}% | {d["max_loss_pct"]:.2f}% |')
    out += ["", "Overrides count entries using the new U04 rule. A parent may already use "
            "fixed exits. Order exposure divides total ask value by the smaller of balance and "
            "equity. Held exposure divides bid value by net liquidation equity.", ""]
    for code in ("ESwitch", "USwitch"):
        r, parent = idx[code+"-P35", 2.], idx[PARENT[code]+"-P35", 2.]
        out.append(f'- {code} had {r["held_minutes"]:,} exposed minutes, including '
                   f'{r["midday_minutes"]:,} in the midday break. The largest loss on a 2% jump '
                   f'was {r["max_loss_pct"]:.3f}% versus {parent["max_loss_pct"]:.3f}% for {PARENT[code]}.')
    out += ["", "## Strong setups", "",
            f'Excluding 12:00–14:59 broker time left {full["eligible"]:,} proposals in 2026. '
            f'{full["strong"]} qualified as strong, including {full["original"]} original signals '
            f'and {full["pullback"]} EMA pullbacks. The split was {full["buys"]} buys and '
            f'{full["sells"]} sells. These counts precede order checks.', "",
            "We rebuilt the flag from the completed H1 and H4 trend, aligned M5, M15 and M30 "
            "bodies and the last closed M1 body of at least half an ATR in the proposed direction. "
            "All flags matched for 2025, 2026 and the overlapping quote sample. Unused timestamps "
            "in the original flag set cannot trigger orders without a corresponding proposal.", "",
            "## Method", "",
            "Each account started at $1,000 with 1:500 leverage over 231 MT5 sessions from "
            "February 2 to December 22, 2026. We matched fills and stop changes to the standard-cost "
            "ledger and checked selected trades, lot sizes, daily and combined risk, open quantities "
            "and both prior controls.", "",
            "Each exposed minute received a separate shock after opening fills and stop updates, "
            "before the high and low. Bids moved against the position, rounded outward to cents. "
            "The spread stayed at $0.22, slippage at $0.10 per fill and round-trip fees at $0.07 per "
            "ounce. A jump may cross a stop. Adjacent observations overlap. These hypothetical losses "
            "measure sensitivity, without estimating odds or actual liquidation prices.", "",
            "[Summary](summary.csv) · [Strong signals](signals.csv) · [Worst observations](extremes.csv) "
            "· [Margin warnings](incidents.csv)", "",
            "Reproduce with the saved archives, history, trades and stop ledgers by running "
            "`mt5_bridge\\.venv\\Scripts\\python.exe -B scripts\\research\\m1_u04select_gaps.py` "
            "from the project root.", ""]
    return "\n".join(out)


if __name__ == "__main__":
    main()
