"""Reconcile the exposure study, U04 and its fixed-cap replays. Offline only."""
from pathlib import Path
from statistics import median
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_u04matched import DOC, CAPS, OTHERS, REGIMES, BATCHES, save, require, old, recent, j


def entries(module, name):
    rows = [r for r in module.read("trades") if r["code"] == name+"-P35"
            and r["phase"] == r["cost"] == "base"]
    by_entry = {(r["opened"], r["side"], float(r["entry"])):r for r in rows}
    require(len(rows)==len(by_entry), "Duplicate entry")
    return by_entry


def attribution():
    a, b = entries(old, "U04"), entries(recent, "E03QX48")
    rows = []
    for key in sorted(a.keys() | b.keys()):
        x, y = a.get(key, {}), b.get(key, {})
        u, v = float(x.get("usd", 0)), float(y.get("usd", 0))
        l, m = float(x.get("lots", 0)), float(y.get("lots", 0))
        # Exact symmetric decomposition of lots times net profit per lot.
        size = (l-m)*(u/l + v/m)/2 if x and y else 0.
        exit_effect = (l+m)*(u/l - v/m)/2 if x and y else 0.
        unique = 0. if x and y else u-v
        require(abs(size + exit_effect + unique - (u-v)) < 1.e-7, "Unreconciled trade")
        rows.append(dict(opened=key[0], side=key[1], entry=key[2],
                         u_lots=l, e_lots=m, u_net=round(u, 7), e_net=round(v, 7),
                         u_exit=x.get("exit"), e_exit=y.get("exit"),
                         same_exit=int(x.get("closed")==y.get("closed") and x.get("exit")==y.get("exit")),
                         size=round(size, 9), exits=round(exit_effect, 9), unmatched=round(unique, 9)))
    return rows


def combine():
    prices = {}
    accounts = {}
    def put(model, record):
        key = record["design"], record["draw"], record["regime"]
        require(prices[key] == record.get("sha256", prices[key]), "Price mismatch")
        idx = model, record["cost"], key
        require(idx not in accounts, "Duplicate result")
        accounts[idx] = {k:float(record[k]) for k in
                         ("net","dd_pct","first_net","second_net","peak_flat","stopout")}
    for prefix, _ in BATCHES:
        for r in recent.read(prefix+"prices"):
            prices[r["design"], r["draw"], r["regime"]] = r["sha256"]
        for r in recent.read(prefix+"results"):
            model = r["code"].split("-")[0]
            if model in OTHERS:
                put(model, r)
    for r in j.f.pace.read("results", DOC):
        put(r["model"], r)
    require(len(prices)==len(set(prices.values()))==1152 and
            len(accounts)==1152*2*(len(CAPS)+len(OTHERS)), "Unpaired results")
    reference = {r["model"]:r for r in recent.read("stability") if int(r["runs"])==1152}
    rows = []
    for regime in ("All", *REGIMES):
        keys = [k for k in prices if regime in ("All", k[2])]
        require(regime=="All" or len(keys)==96, "Missing regime")
        for model in (*CAPS, *OTHERS):
            a, b = [[accounts[model,cost,k] for k in keys] for cost in ("base", "stress")]
            values = [r["net"] for r in a]
            high = [r["net"] for r in b]
            s = dict(model=model, regime=regime, runs=len(keys),
                     positive=sum(x>0 for x in values), high_positive=sum(x>0 for x in high),
                     both_costs=sum(min(x,y)>0 for x,y in zip(values, high)),
                     halves_both_costs=sum(min(r[f] for r in pair for f in ("first_net","second_net"))>0
                                           for pair in zip(a,b)),
                     median=round(median(values),6), high_median=round(median(high),6),
                     worst_dd=max(r["dd_pct"] for r in a+b), worst_net=min(values+high),
                     min_base=min(values), best_base=max(values), max_flat=max(r["peak_flat"] for r in a+b),
                     hits=sum(r["peak_flat"]>=4000 for r in a+b),
                     stopouts=sum(int(r["stopout"]) for r in a+b))
            if regime=="All" and model in OTHERS:
                for field in reference[model].keys() & s.keys() - {"model", "regime"}:
                    require(abs(float(reference[model][field])-s[field])<.000002, field)
            rows.append(s)
    return rows


if __name__=="__main__":
    rows = attribution()
    save("attribution", rows)
    print({k:round(sum(r[k] for r in rows), 4) for k in
           ("u_net", "e_net", "same_exit", "size", "exits", "unmatched")})
    save("summary", combine())
