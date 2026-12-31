"""Post hoc sensitivity of the seven fixed entry variants to candle spreads."""
from pathlib import Path
import sys


def offline(event,args):
    if ((event=="import" and args[0].split(".")[0]=="MetaTrader5")
            or event in ("socket.connect","socket.sendto","subprocess.Popen","os.system","os.startfile")):
        raise RuntimeError("Offline spread replay attempted external access")


if __name__=="__main__":
    sys.addaudithook(offline)

sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_entryguard import read,require,run,save,parent,panel as accounts
from m1_entryguard_history import sim,full,EXT_START,EXT_END,JULY

CODES = accounts()
PHASES = {"base":(EXT_START,231),"late":(JULY,125)}
FIELDS = ("sessions","trades","net","dd_pct","cost_usd","trail_updates","peak_gross",
          "above_four","discounted","eligible","drives")


def main():
    sim.init()
    data = full()
    reference = {(r["phase"],r["cost"],r["code"]):r for r in read("history")
                 if r["phase"] in PHASES and r["code"] in CODES}
    require(len(reference)==28 and set(sim.COSTS)=={"base","stress"},"Missing reference")
    rows = []
    for phase,(start,days) in PHASES.items():
        for cost,options in sim.COSTS.items():
            shifts = []
            for cents in range(-2,3):
                spread = round(options["spread"]+cents/100,2)
                opts = dict(options,spread=spread)
                panel = {}
                for code in CODES:
                    r,b = run(*data,code,start,EXT_END,**opts)
                    require(r["sessions"]==days and r["trades"]==len(b.ledger),"Replay coverage")
                    require(abs(sum(t["usd"] for t in b.ledger)-r["net"])<1e-5,"Ledger net")
                    scale = 1 if cost=="base" else 2
                    require((b.slip,b.fee)==(.10*scale,.07*scale),"Other costs changed")
                    if cents==0:
                        ref = reference.pop((phase,cost,code))
                        require(all(r[k]==float(ref[k]) for k in FIELDS),"Center replay changed")
                    panel[r["model"]] = dict(phase=phase,cost=cost,change_cents=cents,spread=spread,
                        slip=b.slip,fee=b.fee,code=code,model=r["model"],**{k:r[k] for k in FIELDS})
                for name,row in panel.items():
                    control = parent(name)
                    row["control"] = control+"-P35"
                    row["change_net"] = round(row["net"]-panel[control]["net"],6)
                    row["change_dd_pp"] = round(row["dd_pct"]-panel[control]["dd_pct"],6)
                    rows.append(row)
                shifts.append([r["change_net"]for r in panel.values()])
            print(phase,cost,"entry changes in cents order -2 through +2",list(zip(*shifts)),flush=True)
    require(not reference and len(rows)==140,"Missing center or spread runs")
    require("MetaTrader5" not in sys.modules,"Unexpected trading SDK")
    save("spread",rows)
    require(len(read("spread"))==140,"Incomplete export")


if __name__=="__main__":
    main()
