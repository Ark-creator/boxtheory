"""Direct effect of the tightened stop on each affected M1 candle ticket.

The alternative keeps the recorded entry, side, lots, TP and expiry. It cannot
change later signals, account sizing, margin or pauses. The sums measure only
the direct exit difference on the affected trades, not a portfolio replay.
"""
import hashlib
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_history_extension import CACHE, M1_SHA256
from m1_lab import DAY, ROOT, label, read, require, stamp, write
from m1_ratchet_rules import CASES
from replay_m1_swing import Position, first_exit


DOC = ROOT/"docs/research/m1-ratchet-mt5-2026-12-27"
SPREAD, SLIP, FEE = .22, .10, .07
EPS = 1.e-7


def original_exit(m, row, times=None):
    """Reprice with the original stop, including the entry bar's extrema."""
    start = label(row["opened"])
    i = int((m["time"] if times is None else times).searchsorted(start))
    side, entry, lots = int(row["side"]), float(row["entry"]), float(row["lots"])
    ticket = Position(side, entry, float(row["original_sl"]), float(row["tp"]),
                      start, str(row["added"]) == "True")
    require(side in (1, -1) and 0 < lots and side*(entry-ticket.stop) > 0
            and side*(ticket.target-entry) > 0, "Invalid ticket")
    require(not float(row["partial_lots"]) and not float(row["partial_usd"]),
            "Expected a single full exit")
    expiry = min(start+3600, start//DAY*DAY+19*3600+1800)
    require(start < expiry, "Entry after the session cutoff")
    for minute in range(start, expiry+1, 60):
        require(i < len(m) and m["time"][i] == minute, "Missing M1 at "+stamp(minute))
        bid = float(m["open"][i])
        ask = round(bid+SPREAD, 8)
        if minute == start:
            expected = (ask if side == 1 else bid)+side*SLIP
            require(abs(expected-entry) < EPS, "Unexpected entry price at "+row["opened"])
        event = first_exit(ticket, bid, ask, minute == expiry,
                           float(m["low"][i]), float(m["high"][i]))
        if event:
            _, price, reason = event
            usd = (side*(price-entry)-SLIP-FEE)*lots
            return dict(untrailed_closed=stamp(minute), untrailed_reason=reason,
                        untrailed_exit=price-side*SLIP, untrailed_usd=0. if abs(usd)<1.e-8 else usd)
        i += 1
    raise ValueError("Missing time exit for "+row["opened"])


def attribute(m, trades, cases=CASES):
    """Check the full ledger and summarize stopped tickets by frozen case."""
    summaries = {}
    for model, entry_rule, trail in cases:
        code = "-".join((model, entry_rule, trail))
        summaries[code] = dict(model=model, entry_rule=entry_rule, trail=trail, code=code,
                               trades=0, moved=0, stop_exits=0, helped=0, hurt=0, unchanged=0,
                               rescued_from_loss=0, missed_target=0, actual_usd=0.,
                               untrailed_usd=0., direct_change_usd=0.)
    seen, effects = set(), []
    times = np.ascontiguousarray(m["time"])
    for r in trades:
        code = r["code"]
        key = (code, r["opened"])
        require(key not in seen and code in summaries, f"Unknown or duplicate ticket {key}")
        seen.add(key)
        group = summaries[code]
        require(all(r[k] == group[k] for k in ("model", "entry_rule", "trail")),
                f"Inconsistent case {key}")
        group["trades"] += 1
        change = int(r["side"])*(float(r["sl"])-float(r["original_sl"]))
        require(change >= -EPS and (r["trail"] != "T0" or change < EPS),
                f"Invalid stop movement {key}")
        moved = change > EPS
        group["moved"] += int(moved)
        alt = original_exit(m, r, times)
        actual, original = float(r["usd"]), alt["untrailed_usd"]
        marked = (int(r["side"])*(float(r["exit"])-float(r["entry"]))-FEE)*float(r["lots"])
        require(abs(marked-actual)<EPS, f"Recorded P&L mismatch {key}")
        if not moved or r["reason"] not in ("stop", "tie_stop"):
            require(alt["untrailed_closed"] == r["closed"] and alt["untrailed_reason"] == r["reason"]
                    and abs(alt["untrailed_exit"]-float(r["exit"])) < EPS
                    and abs(original-actual) < EPS, f"Original exit mismatch {key}")
            continue
        require(alt["untrailed_closed"] >= r["closed"], f"Original exit predates new stop {key}")
        delta = actual-original
        outcome = "helped" if delta > EPS else "hurt" if delta < -EPS else "unchanged"
        # A modeled break-even counts as saving a loss but is never a winning trade.
        saved = original < -EPS and actual >= -EPS
        missed = alt["untrailed_reason"] == "target"
        effect = {k: r[k] for k in ("model", "entry_rule", "trail", "code", "opened", "closed",
                                  "side", "added", "entry", "original_sl", "sl", "tp",
                                  "lots", "reason", "exit")}
        effect.update(actual_usd=actual, **alt, direct_change_usd=delta, outcome=outcome,
                      rescued_from_loss=saved, missed_target=missed)
        effects.append(effect)
        group["stop_exits"] += 1
        group[outcome] += 1
        group["rescued_from_loss"] += int(saved)
        group["missed_target"] += int(missed)
        group["actual_usd"] += actual
        group["untrailed_usd"] += original
        group["direct_change_usd"] += delta
    for group in summaries.values():
        require(group["stop_exits"] == group["helped"]+group["hurt"]+group["unchanged"]
                and abs(group["actual_usd"]-group["untrailed_usd"]-group["direct_change_usd"]) < EPS,
                "Exit summary mismatch")
    return effects, list(summaries.values())


def main():
    m = np.load(CACHE, allow_pickle=False)
    require(hashlib.sha256(m.tobytes()).hexdigest() == M1_SHA256, "Changed M1 archive")
    trades = read("trades", DOC)
    effects, summary = attribute(m, trades)
    require(len(summary) == 60 and effects and all(r["trades"] for r in summary),
            "Expected all 60 cases and tightened-stop exits")
    write("stop-effects.csv", effects, DOC)
    write("stop-summary.csv", summary, DOC)
    print(f"Reconstructed {len(trades)} tickets, {len(effects)} tightened-stop exits, {len(summary)} cases")


if __name__ == "__main__":
    main()
