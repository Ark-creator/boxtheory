"""Planned stability check on the preceding study's unchanged price histories."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_entryguard_markets as old
from m1_qualitysize import BENCH,control,read,save,panel,require
from m1_qualitysize_markets import sim,long_init,play_batch,summaries


def play(job):
    return play_batch(job,old.FIRST,old.SECOND,old.draw)


def key(r):
    return (r["design"],int(r["draw"]),r["regime"])


def ticket(r):
    return (*key(r),r["cost"],r["code"])


def main():
    reference = {key(t):t for t in control.read("prices")}
    prior = {ticket(t):t for t in control.read("results") if t["code"].split("-")[0] in BENCH}
    require(len(reference)==576 and len(prior)==3456,"Reference coverage")
    require(not {t["sha256"] for t in reference.values()} & {t["sha256"] for t in read("prices")},"Duplicate path")
    out,prices = [],[]
    for first,n,init in ((old.FIRST,32,sim.init),(old.SECOND,16,long_init)):
        jobs = [(rep,k,panel())for rep in range(first,first+n)for k in range(12)]
        with ProcessPoolExecutor(6,initializer=init) as pool:
            for m,results in pool.map(play,jobs):
                prev = reference.pop(key(m))
                require(prev["sha256"]==m["sha256"] and prev["dates"]==m["dates"],"Archive mismatch")
                prices.append(m)
                for r in results:
                    if r["code"].split("-")[0] in BENCH:
                        before = prior.pop(ticket(r))
                        for k in ("trades","net","first_net","second_net","peak_flat","dd_pct","gross_max","buys","sells"):
                            require(float(before[k])==r[k],"Changed reference "+k)
                    out.append(r)
                if len(prices)%96==0:
                    print(len(prices),"verified prices",flush=True)
    require(not (reference or prior) and len(out)==13824,"Coverage mismatch")
    save("previous-prices",prices)
    save("previous-results",out)
    save("previous-summary",summaries(out))


if __name__=="__main__":
    main()
