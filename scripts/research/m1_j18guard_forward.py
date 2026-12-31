"""Validate saved demo archives and compare four frozen P35 accounts offline."""
import argparse
import ast
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys


def offline(event, args):
    if ((event == "import" and args[0].split(".")[0] == "MetaTrader5")
            or event.startswith("socket.") or event in {"subprocess.Popen", "os.system"}):
        raise RuntimeError("Only local, saved demo data can be used")


if __name__ == "__main__":
    sys.addaudithook(offline)

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import numpy as np
import m1_forward as forward
import m1_j18guard as model
from m1_lab import DAY, QuoteClock, engine, label, require

LOCK = model.DOC / "forward-lock.json"
LAST_RECORDED = "2026-12-24"
FREEZE_DAY = "2026-12-27"
HORIZONS = (21, 42)
SEED = 2026122791
TIMINGS = 64


def digest(data):
    return sha256(json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def source_hashes():
    """Fingerprint the local import chain, independent of modules loaded by a test runner."""
    todo, hashes = [Path(__file__).resolve()], {}
    fit = HERE / "m1_j18guard_fit.py"
    hashes[fit.name] = sha256(fit.read_text(encoding="utf-8-sig").encode()).hexdigest()
    while todo:
        path = todo.pop()
        if path.name in hashes:
            continue
        source = path.read_text(encoding="utf-8-sig")
        hashes[path.name] = sha256(source.encode()).hexdigest()
        for node in ast.parse(source).body:
            if isinstance(node, ast.ImportFrom):
                imports = [node.module]
            elif isinstance(node, ast.Import):
                imports = [n.name for n in node.names]
            else:
                continue
            for name in imports:
                dependency = HERE / (str(name) + ".py")
                if dependency.is_file():
                    todo.append(dependency)
    return dict(sorted(hashes.items()))


def configuration():
    pick = model.chosen()
    codes = ["J18-P35", "J12D1-P35", "G15D4-P35", pick+"-P35"]
    require(len(set(codes)) == 4 and sorted(codes) == sorted(model.panel()), "Unexpected comparison panel")
    return dict(codes=codes, selected_rule=vars(model.RULES[pick]),
                selection_sha256=forward.observer.digest(model.DOC/"selection.csv"),
                symbol=forward.observer.SPEC, historical_through=LAST_RECORDED,
                initial_usd=1000, leverage=500, ticket_pct=3.5, combined_pct=4, daily_pct=4, gross_limit=4,
                checkpoints=list(HORIZONS), spread="recorded bid/ask", slippage_usd_per_fill=[.10,.20],
                round_trip_fee_usd=[.07,.14], main_ms=[150,250], refresh_ms=0,
                variable_ms=[[50,300],[100,500]], schedules=TIMINGS, seed=SEED,
                numpy=np.__version__, python=list(sys.version_info[:2]), sources=source_hashes())


def freeze_or_verify(create=False):
    if create:
        settings = configuration()
        now = datetime.now(timezone.utc)
        cutoff = max(date.fromisoformat(FREEZE_DAY), now.date(), date.fromisoformat(LAST_RECORDED))
        record = dict(version=1, frozen_utc=now.isoformat(), first_broker_date=str(cutoff+timedelta(days=1)),
                      settings=settings, settings_sha256=digest(settings))
        record["lock_sha256"] = digest(record)
        with LOCK.open("x", encoding="utf8", newline="\n") as stream:
            json.dump(record, stream, indent=2, allow_nan=False)
            stream.write("\n")
    record = json.loads(LOCK.read_text(encoding="utf8"))
    require(record["lock_sha256"]==digest({k:v for k,v in record.items() if k!="lock_sha256"}),
            "Forward lock checksum changed")
    frozen = datetime.fromisoformat(record["frozen_utc"])
    require(frozen.utcoffset() == timedelta(0) and frozen <= datetime.now(timezone.utc), "Invalid freeze clock")
    first = max(date.fromisoformat(FREEZE_DAY), frozen.date(), date.fromisoformat(LAST_RECORDED))+timedelta(days=1)
    require(record["version"] == 1 and record["first_broker_date"] == str(first)
            and digest(record["settings"]) == record["settings_sha256"] == digest(configuration()),
            "Frozen source, selection, profile or runtime changed")
    return record


def load_saved(lock, folders=None, now=None):
    """Apply the stricter cutoff before invoking the existing archive and continuity checks."""
    explicit = folders is not None
    if not explicit:
        folders = [p.parent for p in sorted(forward.observer.OUTPUT.glob("*/manifest.json"))]
    chosen, fingerprints = [], []
    first = lock["first_broker_date"]
    now = now or datetime.now(timezone.utc)
    for folder in folders:
        require(not str(folder).startswith(("//","\\\\")), "Expected local demo files")
        raw = (folder/"manifest.json").read_bytes()
        manifest = json.loads(raw)
        days = manifest["days"]
        require(days and all(str(date.fromisoformat(d)) == d for d in days), "Invalid broker dates")
        if not explicit and max(days) < first:
            continue
        require(min(days) >= first, "Capture includes pre-freeze dates")
        captured = datetime.fromisoformat(manifest["captured_utc"])
        require(manifest["clock"] == "Broker calendar labels, no UTC shift"
                and captured.utcoffset() == timedelta(0)
                and datetime.fromisoformat(lock["frozen_utc"]) < captured <= now,
                "Capture must be recorded after the freeze with a valid UTC timestamp")
        require(date.fromisoformat(max(days)) < date.fromisoformat(manifest["latest_d1"])
                <= captured.date()+timedelta(days=1), "Invalid completed broker day")
        fingerprints.append(sha256(raw).hexdigest())
        chosen.append(folder)
    if not chosen:
        return None, []
    data = forward.load_captures(chosen)
    require([forward.observer.digest(p/"manifest.json") for p in chosen] == fingerprints,
            "Manifest changed during validation")
    return data, sorted(fingerprints)


def delays(minutes, draw):
    """Same delay pairs for each account. Appending future sessions preserves all earlier pairs."""
    rng = np.random.default_rng([SEED,draw])
    pairs = rng.integers([50,100], [301,501], size=(len(minutes),2))
    return dict(zip(map(int,minutes),map(tuple,pairs.tolist())))


def simulate(bundle, codes, sessions, draws=TIMINGS):
    bars, tape, coverage, start, _ = bundle
    require(0 < sessions <= len(coverage), "Insufficient sessions")
    end = label(coverage[sessions-1]["date"])+DAY
    market = model.prepare(engine(bars,end))
    clock = QuoteClock(tape[:np.searchsorted(tape["time_msc"],end*1000)])
    cut = label(coverage[min(21,sessions)-1]["date"])+DAY
    rows, prefix = [], {}
    for draw in range(draws+1):
        schedule = delays(market[0]["time"],draw) if draw else None
        for cost in (1,2):
            for code in codes:
                r,b = model.run(*market,code,start,end,clock=clock,pre=150,wire=250,extra=0,
                                cost=cost,schedule=schedule)
                require(r["code"]==code and r["sessions"]==sessions and r["trades"]==len(b.ledger)
                        and b.initial==1000 and b.leverage==500 and b.limit==4 and not b.active
                        and (r["ticket"],r["book"],r["daily"])==(3.5,4,4)
                        and abs(sum(t["usd"] for t in b.ledger)-r["net"])<1e-5
                        and abs(1000+r["net"]-r["balance"])<1e-5, "Unreconciled checkpoint")
                early = [t for t in b.ledger if t["closed"]<cut]
                prefix[code,cost,draw] = [(t["opened"],t["closed"],t["side"],t["lots"],t["entry"],
                                           t["exit"],t["usd"]) for t in early]
                net1 = round(sum(t["usd"] for t in early),6)
                net2 = round(r["net"]-net1,6) if sessions>21 else None
                rows.append(dict(code=code,cost=cost,draw=draw,net=r["net"],dd_pct=r["dd_pct"],
                                 trades=r["trades"],active_days=len({t["opened"]//DAY for t in b.ledger}),
                                 first_net=net1,second_net=net2,peak_gross=r["peak_gross"],
                                 worst_ticket_pct=r["worst_trade_pct"],peak_flat=r["peak_flat"]))
    result = []
    for row in rows:
        if row["draw"]:
            continue
        group = [x for x in rows if x["code"]==row["code"] and x["cost"]==row["cost"] and x["draw"]]
        result.append(dict(main=row,variable=dict(runs=len(group),median_net=median(x["net"] for x in group),
            positive=sum(x["net"]>0 for x in group),worst_net=min(x["net"] for x in group),
            inactive=sum(x["trades"]==0 for x in group),max_dd_pct=max(x["dd_pct"] for x in group),
            both_positive=(sum(min(x["first_net"],x["second_net"])>0 for x in group) if sessions>21 else None))))
    return result,prefix


def checkpoint(lock, folders=None, replay=False):
    bundle, hashes = load_saved(lock,folders)
    days = [r["date"] for r in bundle[2]] if bundle else []
    reached = [n for n in HORIZONS if n<=len(days)]
    status = "ready" if reached else "collecting" if days else "pending"
    out = dict(status=status,mode="offline demo quote simulation",lock_sha256=lock["lock_sha256"],
               first_eligible=lock["first_broker_date"],models=lock["settings"]["codes"],
               sessions=len(days),broker_days=days,manifest_sha256=hashes,checkpoints_reached=reached)
    if replay and reached:
        results, previous = {}, None
        for n in reached:
            summary, prefix = simulate(bundle,out["models"],n)
            require(previous is None or prefix==previous,"Later data changed the first 21 sessions")
            results[str(n)] = summary
            previous = prefix
        out.update(status="replayed",results=results)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze",action="store_true",help="Create the one-time settings lock")
    parser.add_argument("--demo",type=Path,nargs="+",help="Local, completed demo capture folders")
    parser.add_argument("--replay",action="store_true",help="Score completed 21/42-session checkpoints")
    args = parser.parse_args()
    if args.freeze and (args.demo or args.replay):
        parser.error("Freeze before considering observations")
    lock = freeze_or_verify(args.freeze)
    data = (dict(status="frozen",lock_sha256=lock["lock_sha256"],models=lock["settings"]["codes"])
            if args.freeze else checkpoint(lock,args.demo,args.replay))
    print(json.dumps(data,indent=2,allow_nan=False))


if __name__=="__main__":
    try:
        main()
    except (OSError, KeyError, TypeError, ValueError, RuntimeError) as error:
        raise SystemExit(f"Forward check failed: {error}") from None
