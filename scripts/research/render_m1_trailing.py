"""Build a portable HTML report from the verified offline trailing-stop ledgers."""
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / "docs/research/m1-trailing-2026-12-26"
data = json.loads((DOC / "validation.json").read_bytes())
for f, digest in data["hashes"].items():
    if hashlib.sha256((DOC / f).read_bytes()).hexdigest() != digest:
        raise ValueError("Changed input " + f)
results, paired = data["results"], data["matched"]
modes = {"fixed": "Fixed", "immediate": "Immediate", "delayed": "Delayed"}
tiers = {"original": "Original signals", **{"atr"+str(t): "Add reversals at ATR ≥ $" + str(t)
                                           for t in (6, 5, 4, 3)}}
colors = ["#006961", "#ac3b17", "#4746a6"]


def amount(v):
    return ("−" if v < 0 else "+" if v > 0 else "") + f"${abs(v):,.2f}"


def table(rows, paired_only=False):
    columns = ["Exit", "Trades", "Per day", "Win rate", "Net", "Max drawdown", "Final balance"]
    if paired_only:
        columns[2] = "Target hits"
    out = '<div class="scroll" tabindex="0"><table><thead><tr>'
    out += "".join(f'<th scope="col">{k}</th>' for k in columns)
    out += '</tr></thead><tbody>'
    for i, (mode, label) in enumerate(modes.items()):
        r = rows[mode]
        net = r["net_usd"]
        freq = r["exits"].get("target", 0) if paired_only else f'{r["per_day"]:.2f}'
        shade = "#006961" if net > 0 else "#a73212"
        out += f"""<tr><th scope="row" style="color:{colors[i]}">{label}</th>
          <td>{r['closed']}</td><td>{freq}</td><td>{r['win_pct']:.1f}%</td>
          <td style="color:{shade}"><b>{amount(net)}</b></td>
          <td>{r['equity_drawdown_pct']:.2f}%</td><td>${r['balance']:,.2f}</td></tr>"""
    return out + '</tbody></table></div>'


def rows(tier, case):
    return {k: results[tier + "_" + k][case] for k in modes}


def chart():
    daily = ROOT / "docs/research/m1-evidence-2026-12-26/daily.csv"
    with daily.open() as f:
        dates = [r["date"] for r in csv.DictReader(f)]
    balances = {mode: dict.fromkeys(dates, 0.) for mode in modes}
    with (DOC / "trades.csv").open() as f:
        for row in csv.DictReader(f):
            key = row["strategy"]
            if key.startswith("original_"):
                balances[key[9:]][row["closed"][:10]] += float(row["usd"])
    svg = ['<svg viewBox="0 0 840 267" role="img" aria-label="End-of-day balances with original signals. The immediate stop finishes lowest.">']
    x = lambda i: 60 + i * 758 / len(dates)
    y = lambda v: 12 + (1020 - v) * 3.6
    for v in (960, 970, 980, 990, 1000, 1010, 1020):
        color = "#819296" if v == 1000 else "#dce4e4"
        svg.append(f'<path d="M60 {y(v)}H818" stroke="{color}"/><text x="3" y="{y(v)+4}">${v:,}</text>')
    for i, d in enumerate(dates):
        if not i or d[:7] != dates[i-1][:7]:
            month = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()[int(d[5:7])-1]
            svg.append(f'<text x="{x(i):.2f}" y="253">{month}</text>')
    for (mode, changes), color in zip(balances.items(), colors):
        pts, value = [f"60,{y(1000)}"], 1000.
        for i, usd in enumerate(changes.values(), 1):
            value += usd
            if not 960 <= value <= 1020:
                raise ValueError("Plot range needs updating")
            pts.append(f"{x(i):.2f},{y(value):.2f}")
        if abs(value - rows("original", "full")[mode]["balance"]) > .00001:
            raise ValueError("Chart did not reconcile")
        svg.append(f'<polyline fill="none" stroke="{color}" stroke-width="2" points="{" ".join(pts)}"/>')
    return "".join(svg) + "</svg>"


def compare():
    labels = dict(full="231 sessions • base costs", wide="Wider spread • $0.32", stress="Double fees and slippage",
                  feb_aug="February through August", sep_nov="September through November",
                  dec="December 1–22", ticks="Eight days of recorded quotes", delay="Quotes with one-second entry delay",
                  transfer="Alternate feed • July and August")
    out = []
    for condition, label in labels.items():
        out.append(f'<details {"open" if condition == "full" else ""}><summary>{label}</summary>')
        for tier, name in tiers.items():
            out.append(f"<h3>{name}</h3>" + table(rows(tier, condition)))
        out.append("</details>")
    return "".join(out)


report = f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Round 19 · Gold M1 exit tests</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#f3f6f5;color:#193238;font:16px/1.55 system-ui,sans-serif}}
main{{margin:auto;max-width:960px;padding:24px 15px 50px}}header,section{{padding:clamp(16px,4vw,36px);border-radius:14px;margin-bottom:18px;background:white}}
header{{background:#102f37;color:#fff}}header p{{color:#d6e6e7;margin-bottom:0}}small{{color:#a6e0cf;letter-spacing:1px;font-weight:650}}
h1,h2,h3{{line-height:1.18;letter-spacing:-.02em;margin:0 0 14px}}h1{{margin-top:16px;font-size:clamp(28px,4vw,40px)}}h3{{margin-top:22px;font-size:16px}}
svg{{width:100%;font-size:12px;fill:#4c666b;min-width:570px}}.scroll{{overflow:auto}}table{{width:100%;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums}}
th,td{{white-space:nowrap;text-align:right;border-bottom:1px solid #dde6e6;padding:9px}}thead{{background:#edf3f2;color:#384e54}}th:first-child{{text-align:left}}
summary{{cursor:pointer;padding:12px 2px;color:#006961;font-weight:650}}details{{border-top:1px solid #dee8e5;padding-bottom:8px}}
p:last-child{{margin-bottom:0}}.note{{color:#51656b;font-size:14px}}@media print{{body{{background:white}}table{{break-inside:avoid}}}}
</style><main><header><small>XAUUSD · 1 MINUTE · 2 FEB – 22 DEC 2026</small>
<h1>Round 19 earned more with its original exits</h1>
<p>Starting from $1,000, fixed stops and targets made $12.96. Delaying the trailing stop made $7.63. Moving it as soon as possible lost $25.06. All three lost money with wider spreads or doubled fees and slippage.</p></header>
<section><h2>Same signals, normal account rules</h2>
<p>Positions can close earlier with trailing stops, which changes later entry eligibility and lot sizes. The chart tracks end-of-day balances. Maximum drawdown includes open positions.</p>
<div class="scroll" tabindex="0">{chart()}</div>{table(rows("original","full"))}
<p><b>Immediate</b> aims to protect half the open net profit when the stop is legal. <b>Delayed</b> waits until net open profit covers the trade’s initial planned loss. Both check at the first quote of each later minute. A price gap can still produce a loss.</p></section>
<section><h2>What changed on the same 314 trades?</h2>
<p>These replays hold opening times, direction, fill prices, initial stops, targets and lot sizes fixed. This isolates the exit effect. Each replay includes $35.04 in estimated costs.</p>
{table(paired, True)}
<p>The immediate stop turned 93 losses into wins but cut 85 of the original 110 target hits short. It gained $100.93 on the trades it improved and gave up $128.10 on the trades it worsened.</p></section>
<section><h2>Gradually increasing activity</h2>
<p>Each step adds failed breakouts of the previous 15-minute range, confirmed by closed candles. Lowering the minimum 14-minute average true range (ATR) admits more setups. All 12 expanded versions lost money at base costs.</p>
<p class="note">Expand any check below. Each scenario starts at $1,000. The periods overlap and cannot be added together.</p>
{compare()}</section>
<section><h2>Scope and limits</h2>
<p>Offline replays using 1:500 margin, 0.10% planned risk per trade, one ounce per lot, at most two positions, up to eight entries and a three-loss cutoff per day. The initial target is capped at twice risk, with a 30-minute expiry. No volume multiplier or 60% loss cap was used.</p>
<p>Broker M1 costs assume a $0.22 spread, $0.10 slippage per side and $0.07 fees per ounce. The alternate feed uses $0.37 spread. Recorded quotes use observed spreads. The original rule had only five trades on recorded quotes. Bar simulations assume the stop hits first in ambiguous minutes.</p>
<p>All historical samples have been examined before. No version passed all checks. Live and demo accounts were unchanged.</p></section></main></html>"""
(DOC / "comparison.html").write_text(report, encoding="utf-8")
