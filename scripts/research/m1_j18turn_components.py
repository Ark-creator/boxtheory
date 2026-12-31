"""Post-selection diagnostic only. Replay component removals with account feedback."""
from dataclasses import replace
from itertools import product
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_u04blend_quotes as q
if __name__=="__main__":
    sys.addaudithook(q.offline)
from m1_j18turn import Book,ADAPT,EPS,chosen,enrich,prepare,read,save,run,require
from m1_u04blend_history import periods,sim
from m1_j18turn_quotes import source,build,TICK_START,FINAL,engine,settings

# An entry that is ineligible for a raise always stays ineligible, even if a
# particular reduction to 2x is disabled. W07 assigns overlaps to spike first.
GUARDS = ("both","market","drawdown","none")
SIGNALS = ("none","spike","break","break+spike","turn","turn+spike","turn+break","turn+break+spike")


class SplitBook(Book):
    def __init__(self,*args,guards,signals,**kwargs):
        super().__init__(*args,**kwargs)
        self.guards = guards
        self.signals = signals.split("+")
        mode = "both" if "turn" in self.signals and "break" in self.signals else (
            "turn" if "turn" in self.signals else "break")
        self.rule = replace(self.rule,mode=mode)

    def decision(self,minute,side,cost,basis,peak):
        cap,label = super().decision(minute,side,cost,basis,peak)
        if label=="protect":
            ctx = self.info[minute]
            market = ctx.atr+EPS<1.5*cost or ctx.ratio>1.5+EPS or ctx.last_tr+EPS>=2.4*ctx.atr
            loss = basis<=.96*peak+EPS
            if (market and self.guards in ("both","market")) or (loss and self.guards in ("both","drawdown")):
                return cap,label
        elif label in self.signals:
            return cap,label
        return 4.,"normal"


def panel_rows(phase,data,a,z,cost,opts,refs):
    for model in ADAPT:
        code = model+"-P35"
        base = float(refs["C04-P35"]["net"])
        for guards,signals in product(GUARDS,SIGNALS):
            if guards!="both" and signals not in ("none","break+spike"):
                continue
            r,b = run(*data,code,a,z,book_type=SplitBook,guards=guards,signals=signals,**opts)
            ref = {("none","none"):"J18-P35",("both","none"):"C04-P35",("both","break+spike"):code}.get((guards,signals))
            if ref:
                require(all(r[k]==float(refs[ref][k]) for k in ("net","dd_pct","trades","peak_gross")),"Split control")
            counts = {k:sum(t["pattern"]==k for t in b.ledger)for k in ("break","turn","spike")}
            require(sum(counts.values())==r["boosted"],"Count mismatch")
            yield dict(phase=phase,cost=cost,code=code,guards=guards,signals=signals,
                       change_c04=round(r["net"]-base,6),**counts,
                       **{k:r[k] for k in ("sessions","trades","net","dd_pct","low","boosted","above_four","peak_gross")})


def main():
    require(chosen().mode=="break","Unexpected selection")
    sim.init()
    rows = []
    for phase,raw,a,z in periods():
        if phase not in ("late","base"):
            continue
        data = enrich(raw)
        for cost,opts in sim.COSTS.items():
            refs = {r["code"]:r for r in read("history")if r["phase"]==phase and r["cost"]==cost}
            rows.extend(panel_rows(phase,data,a,z,cost,opts,refs))
    raw = source()
    bars,clock = build(*raw,range(15),raw[2],TICK_START)
    data = prepare(engine(bars,FINAL))
    for cost,mode in (("base","main"),("stress","stress")):
        opts = dict(clock=clock,**settings(mode))
        refs = {r["code"]:r for r in read("quotes/fixed") if r["scenario"]==mode}
        rows.extend(panel_rows("quotes",data,TICK_START,FINAL,cost,opts,refs))
    require(len(rows)==168,"Coverage")
    save("components",rows)
    print("Verified",len(rows),"component replays")


if __name__=="__main__":
    main()
