"""Where did the gain or loss from skipping an order come from?"""
from collections import defaultdict
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_entryguard import NEW,REASONS,RULES,read,save,parent,require


def main():
    ledgers = defaultdict(dict)
    for t in read("trades"):
        g = ledgers[t["phase"],t["cost"],t["code"].split("-")[0]]
        require(t["opened"] not in g,"Duplicate entry minute")
        g[t["opened"]] = t
    totals = {(t["phase"],t["cost"],t["model"]):t for t in read("history")}
    changes,details = [],[]
    for phase in ("older","early","late","base"):
        for cost in ("base","stress"):
            for model in NEW:
                ref = parent(model)
                tag = dict(phase=phase,cost=cost,model=model,reference=ref)
                a,b = (ledgers[phase,cost,k]for k in (model,ref))
                current,prior = (totals[phase,cost,k]for k in (model,ref))
                diff = float(current["net"])-float(prior["net"])
                direct,added,removed,sized = [],[],[],[]
                shared = 0
                for when in sorted(a.keys()|b.keys()):
                    target,old = a.get(when),b.get(when)
                    t = old or target
                    flags = t["flags"].split()
                    cause = next((f for f in RULES[model]if f in flags),None)
                    if target:
                        require(not cause,"Forbidden fill")
                    if old and target:
                        require(all(old[k]==target[k] for k in ("side","kind","entry","original_sl",
                             "tp","closed","exit","reason","flags")),"Unexpected entry or exit change")
                        sized.append(float(target["usd"])-float(old["usd"]))
                        shared+=1
                        continue
                    money = float(t["usd"])*(1 if target else -1)
                    if cause:
                        direct.append(money)
                    elif target:
                        added.append(money)
                    else:
                        removed.append(money)
                    details.append(dict(**tag,opened=when,side=t["side"],reason=cause or (
                        "new_trade" if target else "other_missing_trade"),flags=t["flags"],
                        lots=t["lots"],impact=round(money,6)))
                total = sum(map(sum,(direct,removed,added,sized)))
                require(abs(total-diff)<1e-5,"Changed profit not explained")
                n = sum(int(current[x])for x in REASONS)
                require(len(direct)<=n,"More direct rejections than proposal vetoes")
                changes.append(dict(**tag,delta=round(diff,6),shared=shared,vetoed_proposals=n,
                    blocked_trades=len(direct),avoided_losses=sum(x>0 for x in direct),
                    missed_wins=sum(x<0 for x in direct),saved=round(sum(x for x in direct if x>0),6),
                    forgone=round(-sum(x for x in direct if x<0),6),direct=round(sum(direct),6),
                    size_change=round(sum(sized),6),extra_trades=len(added),other_removals=len(removed),
                    other_trades=round(sum(added)+sum(removed),6),indirect=round(diff-sum(direct),6)))
    require(len(changes)==40,"Account pair missing")
    save("effects",changes)
    save("unique-trades",details)
    print(len(changes),"verified comparisons,",len(details),"unmatched entries")


if __name__=="__main__":
    main()
