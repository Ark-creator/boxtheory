"""Matched comparison of earlier defensive strategies on the latest 576 paths."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_matched import (init,sim,original_draw,REGIMES,market,require,prepare,engine,
                        END,paths,COSTS,switch,save,ProcessPoolExecutor)
from m1_u04adaptive_markets import Guarded
import m1_u04adaptive as v
from m1_j18guard_markets import Watched
import m1_j18guard as g


def fill_extra(manifest):
    src = sim.SOURCE
    rep = int(manifest["draw"])
    ix = REGIMES.index(manifest["regime"])
    plan = src.draw(rep) if manifest["design"]=="short" else original_draw(src,manifest["dates"])
    m,_ = market(src,plan,rep,ix)
    require(sim.fingerprint(m)==manifest["sha256"],"Unmatched path")
    data = prepare(engine(src.frames(m),END))
    rows = []
    for name in ("V04","G15D4","K03","J12D1"):
        runner,book = (v.run,Guarded) if name=="V04" else (g.run,Watched)
        for cost in COSTS:
            t,_,_ = paths.replay(data,"P35",cost,runner=runner,model=name,book_type=book)
            rows.append(dict(sha256=manifest["sha256"],design=manifest["design"],
                       draw=manifest["draw"],regime=manifest["regime"],code=name+"-P35",**t))
    return rows


if __name__=="__main__":
    rows=[]
    for design,setup in (("short",sim.init),("long",init)):
        jobs=[x for x in switch.read("prices") if x["design"]==design]
        with ProcessPoolExecutor(3,initializer=setup)as pool:
            for i,out in enumerate(pool.map(fill_extra,jobs),1):
                rows.extend(out)
                if i%96==0:
                    print(i,design,flush=True)
    require(len(rows)==4608,"Latest coverage")
    save("defensive",rows)
