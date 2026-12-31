"""Score the frozen directional gold comparison on local, verified MT5 demo captures only."""
import argparse
import ast
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import m1_j18guard_forward as archive
if __name__=="__main__":
    sys.addaudithook(archive.offline)

from m1_lab import engine, label, QuoteClock
from m1_robust_quotes import settings
import m1_directional as primary
from m1_directional import DOC, prepare, require, DAY

LIMITS = dict(primary.LIMITS,BearRisk=4.)


def panel():
    return tuple(k+"-P35" for k in LIMITS)


def run(m,data,code,*args,**opts):
    if code=="BearRisk-P35":
        result,b = primary.run(m,dict(data,BuyRisk=data["Bear"]),"BuyRisk-P35",*args,**opts)
        return dict(result,model="BearRisk",code=code),b
    return primary.run(m,data,code,*args,**opts)


LOCK = DOC/"forward-lock.json"


def sources():
    todo = [Path(__file__).resolve()]
    seen = {}
    while todo:
        p = todo.pop()
        if p.name in seen:
            continue
        text = p.read_text(encoding="utf-8-sig")
        seen[p.name] = sha256(text.encode()).hexdigest()
        for node in ast.walk(ast.parse(text)):
            deps = [m.name for m in node.names] if isinstance(node, ast.Import) else (
                [node.module] if isinstance(node, ast.ImportFrom) else [])
            todo.extend(HERE/(k+".py") for k in deps if k and (HERE/(k+".py")).is_file())
    return dict(sorted(seen.items()))


def baseline(create):
    settings_now = dict(codes=list(panel()), limits=LIMITS, checkpoints=[21,42],
                        sample_draws=64, seed=archive.SEED, source_sha256=sources(),
                        plan_sha256=[sha256((folder/"PLAN.md").read_bytes()).hexdigest()
                                     for folder in (DOC,DOC/"combo")])
    now = datetime.now(timezone.utc)
    if create:
        record = dict(frozen_utc=now.isoformat(), first_broker_date=str(now.date()+timedelta(days=1)),
                      settings=settings_now)
        record["lock_sha256"] = archive.digest(record)
        with LOCK.open("x",encoding="utf8") as out:
            json.dump(record,out,indent=2)
            out.write("\n")
    record = json.loads(LOCK.read_text(encoding="utf8"))
    frozen = datetime.fromisoformat(record["frozen_utc"])
    require(record["settings"]==settings_now and frozen<=now and
            record["first_broker_date"]==str(frozen.date()+timedelta(days=1)) and
            record["lock_sha256"]==archive.digest({k:v for k,v in record.items() if k!="lock_sha256"}),
            "Frozen comparison changed")
    return record


def simulate(bundle, n, draws):
    bars, tape, coverage, start, _ = bundle
    end = label(coverage[n-1]["date"])+DAY
    cut = label(coverage[min(n,21)-1]["date"])+DAY
    data = prepare(engine({k:v[v["time"]<end] for k,v in bars.items()}, end))
    clock = QuoteClock(tape[:tape["time_msc"].searchsorted(end*1000)])
    results, prefix = {}, {}
    for draw in range(draws+1):
        delays = archive.delays(data[0]["time"],draw) if draw else None
        for cost in ("main","stress"):
            for code in panel():
                key = code+"-"+cost
                r,b = run(*data,code,start,end,clock=clock,schedule=delays,**settings(cost))
                require(r["sessions"]==n and abs(sum(t["usd"] for t in b.ledger)-r["net"])<1.e-5,
                        "Missing session or unreconciled balance")
                prefix[key,draw] = archive.digest([[int(t["opened"]),int(t["closed"]),int(t["side"]),
                        float(t["entry"]),float(t["exit"]),float(t["lots"]),float(t["usd"]),
                        bool(t["selected"])] for t in b.ledger if t["closed"]<cut])
                if draw==0:
                    results[key] = dict(net=r["net"],dd_pct=r["dd_pct"],trades=r["trades"],buy_net=r["buy_net"],
                                       sell_net=r["sell_net"],delays=[])
                else:
                    results[key]["delays"].append(r["net"])
    for r in results.values():
        values = r.pop("delays")
        r.update(median_net=median(values),positive=sum(v>0 for v in values),schedules=len(values))
    return results,prefix


def rehearse():
    bundle = archive.forward._assemble(archive.forward.rehearsal_parts())
    results,_ = simulate(bundle,15,1)
    ref = primary.read("quotes/fixed")+[r for r in primary.read("combo/quotes") if not r["sample"]]
    require(len(ref)==len(results)==42,"Incomplete check")
    for r in ref:
        actual = results[r["code"]+"-"+r["scenario"]]
        require(all(abs(float(r[k])-actual[k])<1.e-5 for k in ("net","dd_pct","trades","buy_net","sell_net")),
                "Different rehearsal result")
    return dict(status="Rehearsal only", matched_fixed_accounts=len(ref), demo_sessions=0)


def check(folders, create):
    lock = baseline(create)
    bundle,ids = archive.load_saved(lock, folders)
    sessions = len(bundle[2]) if bundle else 0
    status = dict(first_eligible=lock["first_broker_date"],demo_sessions=sessions,
                  manifests=ids,completed={},lock=lock["lock_sha256"])
    first = None
    for n in lock["settings"]["checkpoints"]:
        if n<=sessions:
            result,prefix = simulate(bundle,n,lock["settings"]["sample_draws"])
            require(first is None or first==prefix,"Later observations changed an earlier trade")
            status["completed"][n] = result
            first = prefix
    return status


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--freeze", action="store_true",help="Create a one-time lock for this comparison")
    mode.add_argument("--rehearse",action="store_true",help="Use old quotes to check the replay plumbing")
    mode.add_argument("--demo",nargs="+",type=Path,help="Local verified demo archives in chronological order")
    args = parser.parse_args()
    result = rehearse() if args.rehearse else check(args.demo,args.freeze)
    print(json.dumps(result,indent=2,allow_nan=False))
