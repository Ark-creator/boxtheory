"""Offline Round 19 capacity controls and matched-price-source comparisons."""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_overlap import (DOC as PREVIOUS, ROOT, EXT_START, EXT_END, TRANSFER_START, TRANSFER_END,
                        TRANSFER_SPREAD, POLICIES, engine, run, load_transfer, load_extension,
                        load_inputs, TICK_START, END, stamp, swing_plans)

DOC = ROOT/"docs/research/m1-ten-2026-12-26"


def table(name, rows):
    with (DOC/name).open("w", newline="", encoding="utf-8") as f:
        csv_out = csv.DictWriter(f, fieldnames=rows[0].keys())
        csv_out.writeheader()
        csv_out.writerows(rows)


def main():
    broker = engine(load_extension()[0], EXT_END)
    alternate, metadata = load_transfer()
    feed = engine(alternate, TRANSFER_END)
    _, tape, _ = load_inputs()
    full = {e:swing_plans(e.f) | e.base for e in (broker,feed)}
    archived = json.loads((PREVIOUS/"results.json").read_bytes())["results"]
    counts, matched, ledger = [], [], []

    def replay_case(e, cap, policy, slots, daily, a, b, **opts):
        plans = full[e] if policy=="swing" else e.base
        r, book = run(e.f.m,plans,a,b,cap,policy,slots=slots,daily_limit=daily,**opts)
        daily_opens = Counter(t["opened"]//86400 for t in book.ledger)
        assert max(daily_opens.values(), default=0) <= daily
        return dict(policy=policy, target=cap, slots=slots, daily_limit=daily,
                    peak_daily=max(daily_opens.values(), default=0),
                    **{k:r[k] for k in ("days","closed","peak_open","combined","same","opposite","net_usd",
                                        "equity_drawdown_pct","balance","margin_skips")}), book

    for cap in (3,2):
        for policy in POLICIES:
            for slots,daily in ((4,8),(4,10),(10,8),(10,10)):
                key = f"round19_{cap}R_{policy}"
                for scenario,a,b,options in [
                        ("base",EXT_START,EXT_END,{}), ("wide",EXT_START,EXT_END,dict(spread=.32)),
                        ("stress",EXT_START,EXT_END,dict(cost=2)), ("ticks",TICK_START,END,dict(ticks=tape))]:
                    if slots != daily and (slots,daily)!=(4,8) and scenario!="base":
                        continue
                    metrics, book = replay_case(broker,cap,policy,slots,daily,a,b,**options)
                    if (slots,daily)==(4,8):
                        old = archived[key][scenario]
                        assert all(metrics[k]==old[k] for k in
                                   ("net_usd","peak_open","closed","equity_drawdown_pct","opposite"))
                    counts.append(dict(scenario=scenario,**metrics))
                    if scenario=="base" and slots==daily==10:
                        for t in book.ledger:
                            ledger.append(dict(policy=policy,target=cap,opened=stamp(t["opened"]),
                                closed=stamp(t["closed"]),context=t["context"],side=t["side"],reason=t["reason"],
                                **{k:round(t[k],8) for k in ("basis","lots","planned","combined_pct",
                                                             "entry","sl","tp","exit","usd")}))
                        print(cap,policy,metrics["closed"], metrics["peak_open"], metrics["peak_daily"],
                              metrics["net_usd"], metrics["equity_drawdown_pct"])
            for slots,daily in ((4,8),(10,10)):
                for name,e in [("broker",broker),("Twelve Data",feed)]:
                    for spread in (.22,TRANSFER_SPREAD):
                        metrics, _ = replay_case(e, cap,policy,slots,daily,TRANSFER_START,TRANSFER_END,spread=spread)
                        assert metrics["days"]==metadata["weekdays"]
                        if name=="Twelve Data" and spread==TRANSFER_SPREAD and slots==4:
                            assert metrics["net_usd"]==archived[key]["transfer"]["net_usd"]
                        matched.append(dict(feed=name,spread=spread,**metrics))
                        if cap==3 and policy in ("covered","swing") and slots==10:
                            print(name,spread,policy,metrics["closed"],metrics["peak_open"],metrics["net_usd"])
    DOC.mkdir(exist_ok=True,parents=True)
    table("capacity.csv",counts)
    table("matched-feeds.csv",matched)
    table("trades.csv",ledger)
    print("Checked",len(counts),"capacity and",len(matched),"feed replays")


if __name__ == "__main__":
    main()
