"""Offline MT5 observation only. Join verified broker sessions before replaying S06."""
import argparse
from collections import Counter
from pathlib import Path
from tempfile import mkdtemp
import json
import sys

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_dispatch as frozen
import m1_demo_observe as observer
from m1_forward_dashboard import build
from m1_execution_data import frames,coverage
from m1_lab import DAY,label,require,read
from m1_setups import candidate_indices

FIRST = label("2026-12-27")  # First broker date after the settings were frozen.
CASES = (("S06","E0"),("F04","E2"),("S06","E3"),("F02","E3"))
SCENARIOS = ("instant","both","second","stress")
DOC = frozen.ROOT/"docs/research/m1-forward-mt5-2026-12-26"


def load_captures(folders):
    """Check every file, reject historical or duplicate days, and keep the warmup only once."""
    captures = []
    for folder in folders:
        warmup,days = observer.verify_capture(Path(folder))
        require(label(min(days))>=FIRST,"Session overlaps the strategy development period")
        captures.append((warmup,days))
    return _assemble(captures)


def _assemble(captures):
    """Also used by the historical rehearsal, which is never saved as a demo observation."""
    require(len(captures)>0,"A verified demo capture is required")
    ordered = sorted(captures,key=lambda item:min(item[1]))
    start = label(min(ordered[0][1]))
    parts = [ordered[0][0]]
    tick_parts = []
    last = None
    dates = []
    for warmup,days in ordered:
        first = label(min(days))
        if last is not None:
            require(first>last,"Duplicate or overlapping broker sessions")
            # The next capture includes the preceding broker sessions, including
            # any missing weekdays. A weekend or market closure needs no fill.
            overlap = first-observer.WARMUP
            require(last>=overlap,"No overlap between consecutive warmup histories")
            prior = np.concatenate([part[part["time"]>=overlap] for part in parts
                                    if part["time"][-1]>=overlap])
            require(np.array_equal(prior["time"],warmup["time"]),
                    "Missing broker session or inconsistent warmup timestamps")
            require(np.array_equal(prior,warmup),"Inconsistent overlapping warmup candles")
        for date in sorted(days):
            parts.append(days[date]["M1"])
            tick_parts.append(days[date]["ticks"])
            dates.append(date)
            last = label(date)
    end = last+DAY
    m,tape = np.concatenate(parts),np.concatenate(tick_parts)
    require(np.all(np.diff(m["time"])>0),"Overlapping M1 data")
    report = coverage(m,tape,start,end)
    require([r["date"] for r in report]==dates,"Incomplete combined coverage")
    bars = frames(m,start)
    # Refuse silent omission of a session, including a short or unsupported trading day.
    indices = candidate_indices(bars)[0]
    counts = Counter(bars["M1"]["time"][indices]//DAY)
    require(all(counts[label(day)//DAY]==600 for day in dates),"Incomplete strategy decision hours")
    return bars,tape,report,start,end


def score(bundle):
    """Compute realized daily changes on one continuous book per scenario."""
    report = bundle[2]
    rows,trades,requests = frozen.compare_demo(*bundle)
    by_key = {(r["code"],r["policy"],r["phase"]):r for r in rows}
    require(len(rows)==len(by_key)==16 and
            set(by_key)=={(*case,key) for case in CASES for key in SCENARIOS},"Expected 16 fixed runs")
    daily,summary = [],[]
    for code,policy in CASES:
        main = by_key[code,policy,"both"]
        account = 1000.
        returns = []
        for day in report:
            date = day["date"]
            led = [t for t in trades if (t["code"],t["policy"],t["scenario"])==
                   (code,policy,"both") and t["closed"][:10]==date]
            require(all(t["opened"][:10]==date and abs(t["day_open"]-account)<1e-6 for t in led),
                    "Discontinuous opening balance")
            profit = sum(t["usd"] for t in led)
            daily.append(dict(code=code,policy=policy,date=date,trades=len(led),
                              opening=round(account,6),net=round(profit,6),ending=round(account+profit,6),
                              first_streak=led[0]["streak"] if led else "",
                              first_risk_pct=led[0]["tier"] if led else ""))
            returns.append(round(profit,6))
            account += profit
        require(abs(account-main["balance"])<1e-5 and
                sum(x["trades"] for x in daily if (x["code"],x["policy"])==(code,policy))==main["closed"],
                "Daily accounting mismatch")
        blocks = [round(sum(returns[i:i+5]),6) for i in range(0,len(returns)-4,5)]
        summary.append(dict(code=code,policy=policy,sessions=len(report),trades=main["closed"],
            net=main["net_usd"],balance=main["balance"],equity_dd_pct=main["equity_drawdown_pct"],
            wins=sum(x>0 for x in returns),losses=sum(x<0 for x in returns),flat=returns.count(0),
            positive_blocks=sum(x>0 for x in blocks),complete_blocks=len(blocks),
            instant=by_key[code,policy,"instant"]["net_usd"],
            recheck=by_key[code,policy,"second"]["net_usd"],
            stress=by_key[code,policy,"stress"]["net_usd"],
            below_20_fills=main["closed"]<20))
    return summary,daily,rows,trades,requests


def observe(folders):
    """One private, isolated result directory per cumulative observation."""
    data = load_captures(folders)
    summary,daily,rows,trades,requests = score(data)
    dest = Path(mkdtemp(prefix="m1-forward-",dir=observer.OUTPUT.parent))
    for stem,records in (("coverage",data[2]),("summary",summary),("daily",daily),("scenarios",rows),
                         ("trades",trades),("requests",requests)):
        if records:
            frozen.save(stem,records,dest)
    meta = dict(symbol=observer.SYMBOL,mode="offline simulation on demo quotes",
                source_manifests=sorted(observer.digest(Path(p)/"manifest.json") for p in folders),
                first=data[2][0]["date"],last=data[2][-1]["date"],sessions=len(data[2]),
                quotes=len(data[1]),initial_usd=1000,leverage=500,
                timings="Modeled delays. No orders submitted.")
    (dest/"run.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8")
    build(dest,summary,daily)
    print(json.dumps(dict(meta=meta,summary=summary,folder=str(dest)),indent=2))
    return dest


def rehearsal_parts():
    """Split the old MT5 archive in memory. No demo credentials, labels or files are generated."""
    bars,tape,report,meta = frozen.history()
    m = bars["M1"]
    require(len(report)==15 and len(tape)==6416280,"Changed reference archive")
    chunks = []
    for r in report:
        day = r["date"]
        start = label(day)
        warmup = m[(m["time"]>=start-observer.WARMUP)&(m["time"]<start)]
        i,j = np.searchsorted(tape["time_msc"],[start*1000,(start+DAY)*1000])
        block = m[(m["time"]>=start)&(m["time"]<start+DAY)]
        chunks.append((warmup,{day:{"M1":block,"ticks":tape[i:j]}}))
    return chunks


def crosscheck(trades,requests):
    """Verify every result against the previous dispatch run, including lot size and order state."""
    for filename,rows in (("tick-trades",trades),("requests",requests)):
        prior = [t for t in read(filename,frozen.DOC) if (t["code"],t["policy"]) in CASES and
                 t["scenario"] in SCENARIOS]
        require(len(rows)==len(prior),"Different number of "+filename)
        # Preserve within-scenario order even for multiple decisions on the same minute.
        key = lambda x:(x["code"],x["policy"],x["scenario"])
        for a,b in zip(sorted(rows,key=key),sorted(prior,key=key)):
            require(set(a)==set(b) and all(("" if v is None else str(v))==b[k] for k,v in a.items()),
                    "Different historical "+filename)


def rehearse():
    chunks = rehearsal_parts()
    data = _assemble(chunks)
    summary,daily,rows,trades,requests = score(data)
    crosscheck(trades,requests)
    resets = []
    for n,chunk in enumerate(chunks,1):
        single = _assemble([chunk])
        day = single[2][0]["date"]
        one,_,_,_,_ = score(single)
        resets.extend(dict(date=day,code=t["code"],policy=t["policy"],reset_net=t["net"],
                           reset_trades=t["trades"]) for t in one)
        # Replay prefixes from scratch as the data becomes available. No future
        # quotes or balances can change old fills, order decisions or streaks.
        if n<len(chunks):
            _,_,_,part,orders = score(_assemble(chunks[:n]))
            require(part==[t for t in trades if t["closed"][:10]<=day] and
                    orders==[t for t in requests if t["minute"][:10]<=day],
                    "A prior result changed when sessions were appended")
    for t in summary:
        g = [r for r in resets if (r["code"],r["policy"])==(t["code"],t["policy"])]
        t.update(reset_net=round(sum(x["reset_net"] for x in g),6),
                 reset_trades=sum(x["reset_trades"] for x in g))
    for name,records in (("historical-check",summary),("continuous-days",daily),
                         ("daily-reset-diagnostic",resets)):
        frozen.save(name,records,DOC)
    build(DOC,summary,daily,resets)
    print("Historical rehearsal only",len(trades),"fills,",len(requests),"requests,",len(chunks),"prefixes")
    for t in summary:
        print(t["code"],t["policy"],t["net"],t["reset_net"])


def check_saved():
    """Use completed manifests only, leaving incomplete writes out of the run."""
    folders = []
    for manifest in sorted(observer.OUTPUT.glob("*/manifest.json")):
        meta = json.loads(manifest.read_text(encoding="utf8"))
        if any(label(day)>=FIRST for day in meta["days"]):
            folders.append(manifest.parent)
    if not folders:
        print("Pending. No completed post-freeze MT5 demo capture found. No account connected.")
        return None
    return observe(folders)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--demo",nargs="+",type=Path,help="One or more complete contiguous demo archives")
    mode.add_argument("--rehearse",action="store_true",help="Verify against the prior historical run")
    opts = parser.parse_args()
    if opts.rehearse:
        rehearse()
    elif opts.demo:
        observe(opts.demo)
    else:
        check_saved()


if __name__=="__main__":
    main()
