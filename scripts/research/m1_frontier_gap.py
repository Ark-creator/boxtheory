"""Independent adverse bid jump at every held M1 open, using offline fills only."""
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
from m1_lab import EXT_START, EXT_END, ROOT, engine, require, stamp
from m1_history_extension import load_extension
from m1_sizing import replay

DEST = ROOT/"docs/research/m1-frontier-mt5-2026-12-27/gaps"
BPS = (50,100,200)
EPS = 1e-7


@dataclass(frozen=True)
class Holding:
    opened: int
    entry: float
    lots: float
    stop: float


@dataclass(frozen=True)
class Snapshot:
    minute: int
    bid: float
    ask: float
    side: int
    holdings: tuple
    cash: float
    equity: float
    margin: float
    slip: float
    fee: float


class Observe:
    """Observe the unaltered candle engine immediately before high/low processing."""
    def __init__(self,*args,**kwargs):
        self.snapshots = {}
        self.exit_index = {}
        super().__init__(*args,**kwargs)

    def step(self,minute,*args,**kwargs):
        self.at = minute
        super().step(minute,*args,**kwargs)

    def finish(self,minute,event):
        self.exit_index[event[-1].opened] = event[0]
        super().finish(minute,event)

    def through(self,index):
        # The first advance to index 1 happens before the first intrabar exit
        # or, if none, at bar end. Index 0 exits and partials have settled.
        if self.active and index==1 and self.cursor<=1:
            require(self.low is not None and self.at not in self.snapshots and
                    len({p.side for p in self.active})==1,"Unexpected M1 portfolio")
            snapshot = Snapshot(self.at,self.bid,self.ask,self.active[0].side,
                                tuple(Holding(p.opened,p.entry,p.lots,p.stop) for p in self.active),
                                self.balance,float(self.equity(self.bid,self.ask)),self.margin(),
                                self.slip,self.fee)
            self.snapshots[self.at] = snapshot
        return super().through(index)


def verify(tickets,snapshots,exit_index):
    """Check every observed ticket-minute and remaining size against cash flows."""
    sizes = defaultdict(dict)
    for t in tickets:
        opened,closed = t["opened"],t["closed"]
        which = exit_index[opened]
        require(which in (0,1),"Wrong execution model")
        for minute in range(opened,closed+which*60,60):
            reduced = t["cut_at"] is not None and t["cut_at"]<=minute
            sizes[minute][opened] = t["remaining"] if reduced else t["lots"]
    require(sizes.keys()==snapshots.keys() and sizes,"Missing active minutes")
    for minute,expected in sizes.items():
        at = snapshots[minute]
        actual = {p.opened:p.lots for p in at.holdings}
        require(actual==expected,"Wrong open quantity")
        margin = sum(p.lots*(p.entry-at.side*at.slip)/500 for p in at.holdings)
        require(abs(at.margin-margin)<EPS and abs(at.ask-at.bid-.22)<EPS and
                at.slip==.10 and at.fee==.07,"Unexpected base costs or margin")


def shock(at,bps):
    """Shift the bid by whole cents, keeping the spread constant."""
    side = at.side
    cents = round(at.bid*100)
    require(side in (1,-1) and 0<=bps<10000 and abs(cents-at.bid*100)<EPS,"Bad quote or jump")
    jump = (cents*bps+9999)//10000
    bid = (cents-side*jump)/100
    executable = bid if side>0 else round(bid+at.ask-at.bid,8)
    lots = sum(p.lots for p in at.holdings)
    marked = sum(p.lots*(side*(executable-p.entry)-at.slip-at.fee) for p in at.holdings)
    after = at.cash+marked
    loss = at.equity-after
    require(at.equity>0 and abs(loss-lots*jump/100)<EPS,"Unreconciled gap")
    return dict(minute=stamp(at.minute),side="BUY" if side>0 else "SELL",
                tickets=len(at.holdings),lots=round(lots,2),bid=at.bid,shock_bid=bid,
                crossed=sum(side*(executable-p.stop)<=EPS for p in at.holdings),
                cash=at.cash,equity=at.equity,margin=at.margin,post_equity=after,
                post_net=after-1000,remaining_pnl=marked,
                lost_usd=loss,lost_pct=100*loss/at.equity,
                bid_exposure=at.bid*lots/at.equity,margin_level_pct=100*after/at.margin)


def rounded(row):
    return {k:round(float(v),6) if isinstance(v,(float,np.floating)) else v for k,v in row.items()}


def summarize(code,bps,views,trades):
    results = [shock(at,bps) for at in views]
    largest = max(results,key=lambda r:r["lost_pct"])
    most = max(results,key=lambda r:r["lost_usd"])
    lowest = min(results,key=lambda r:r["post_equity"])
    peak = max(r["bid_exposure"] for r in results)
    n = sum(r["post_equity"]<=0 for r in results)
    count = sum(r["margin_level_pct"]<=20 for r in results)
    summary = dict(code=code,jump_pct=bps/100,trades=trades,held_minutes=len(results),
                   max_bid_exposure=peak,max_loss_pct=largest["lost_pct"],max_loss_usd=most["lost_usd"],
                   min_equity=lowest["post_equity"],min_net=lowest["post_net"],
                   crossed_any=sum(r["crossed"]>0 for r in results),
                   crossed_all=sum(r["crossed"]==r["tickets"] for r in results),
                   over_10pct=sum(r["lost_pct"]>=10 for r in results),
                   over_20pct=sum(r["lost_pct"]>=20 for r in results),
                   margin_warning=count,nonpositive=n)
    details = [rounded(dict(code=code,jump_pct=bps/100,measure=k,**t))
               for k,t in (("max_loss_pct",largest),("max_loss_usd",most),("min_equity",lowest))]
    return rounded(summary),details


def inspect(m,data,run,code):
    """Run the account twice and require every observed fill to match the original."""
    baseline,original = run(m,data,code,EXT_START,EXT_END)
    args,plans,info = data[code]

    class ObservedBook(Observe,type(original)):
        pass

    b = ObservedBook(code,info,*args)
    checked = replay(b,m,plans,EXT_START,EXT_END,spread=.22)
    require(len(b.ledger)>0 and checked["days"]==baseline["sessions"]==231 and
            original.ledger==b.ledger and checked["balance"]==baseline["balance"]
            and checked["equity_drawdown_pct"]==baseline["dd_pct"],"Changed executions")
    verify(b.ledger,b.snapshots,b.exit_index)
    minutes = np.array(list(b.snapshots))
    indices = np.searchsorted(m["time"],minutes)
    require(np.all(np.diff(minutes)>0) and np.array_equal(m["time"][indices],minutes) and
            np.array_equal(m["open"][indices],[x.bid for x in b.snapshots.values()]),
            "Snapshots do not match archived bid opens")
    return b.snapshots.values(),len(b.ledger)


def report(codes,rows,examples):
    by = {(r["code"],r["jump_pct"]):r for r in rows}
    out = ["# Gold M1 | Exposure to a sudden price gap","",
           "**These shocks measure exposure.** Each row takes the largest simulated percentage loss "
           "from a separate adverse price jump at every minute open with positions. The table gives "
           "neither historical drawdown nor the probability of a future gap.","",
           "Each account starts at $1,000 on February 2, 2026. The underlying MT5 candle replay "
           "ends December 22 after 231 sessions. The last two columns describe the 2% shock. "
           "The worst dollar loss and lowest equity can occur at different times.","",
           "| Code | Held minutes | Peak exposure | 0.5% gap | 1% gap | 2% gap | Largest dollar loss | Lowest equity |",
           "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for code in codes:
        a,b,c = [by[code,q/100] for q in BPS]
        out.append(f'| {code} | {c["held_minutes"]:,} | {c["max_bid_exposure"]:.2f}× | '
                   f'{a["max_loss_pct"]:.2f}% | {b["max_loss_pct"]:.2f}% | {c["max_loss_pct"]:.2f}% | '
                   f'${c["max_loss_usd"]:,.2f} | ${c["min_equity"]:,.2f} |')
    sample = next(r for r in examples if r["code"]=="B02" and r["measure"]=="max_loss_pct"
                  and r["jump_pct"]==2)
    out += ["",f'At {sample["minute"]} broker time, B02 held {sample["lots"]:.2f} lots. '
            f'A sudden move in the bid from ${sample["bid"]:,.2f} to ${sample["shock_bid"]:,.2f} '
            f'would have reduced net liquidation equity from ${sample["equity"]:,.2f} '
            f'to ${sample["post_equity"]:,.2f}. The modeled stop was crossed. '
            'A stop budget relies on the price available at execution.',
            "",
            "U01 and T01 cap order-time exposure at six times the sizing basis for B02 and B18, respectively. "
            "The table measures current bid value of all remaining lots divided by net liquidation equity. "
            "Price changes and immediate trading costs can move this ratio above an order-time limit.",
            "","## How to read the results","",
            "- We took each snapshot after opening exits, expiry, partial sales and new orders, before intraminute highs and lows. "
            "Every fill, remaining quantity and held minute reconciles with a separate replay of the original ledger.",
            "- Each independent shock moves the bid down for buys or up for sells, rounding the move up to a whole cent. "
            "The ask stays $0.22 above the bid. We value every open ticket as if liquidated at the first available bid for longs or ask for shorts, "
            "including $0.10 adverse movement per fill and a $0.07 round-trip fee per ounce. "
            "The entry already includes its fill cost. Both marks include the exit costs, so the difference isolates the price move.",
            "- A jump can cross a protective stop. No execution at skipped prices is assumed. Positions whose stops remain intact are also marked "
            "at the stressed quote. No shock carries forward. The model does not simulate spread widening, delayed fills or a broker liquidation sequence.",
            "- Margin uses original executable entry quotes and remaining lots at 1:500. The warning count flags stressed net equity "
            "at or below 20% of held margin before liquidation. This is a model diagnostic. Adjacent observations often represent the same tickets.",
            "",
            "[Exposure counts and extrema](summary.csv) · [Individual worst cases](extremes.csv)",
            "",
            "In the CSV files, lost_pct uses pre-shock equity as the denominator, post_net is stressed equity less $1,000, "
            "and remaining_pnl is the net result of liquidating only the open quantities. "
            "Reproduce with scripts/research/m1_frontier_gap.py after freezing the candidate selection.",""]
    (DEST/"GAPS.md").write_text("\n".join(out),encoding="utf8")


def main():
    from m1_frontier import CODES,focus,prepare,run
    from m1_pace import save
    codes = list(dict.fromkeys((*focus(),"U01","T01")))
    require(set(codes)<=set(CODES) and {"S06","P12","W6","B02","B18"}<=set(codes),"Missing controls")
    m,data = prepare(engine(load_extension()[0],EXT_END))
    rows,details = [],[]
    for code in codes:
        views,n = inspect(m,data,run,code)
        for bps in BPS:
            r,x = summarize(code,bps,views,n)
            rows.append(r)
            details.extend(x)
        print(code,len(views),rows[-1]["max_loss_pct"],rows[-1]["min_equity"],flush=True)
    save("summary",rows,DEST)
    save("extremes",details,DEST)
    report(codes,rows,details)


if __name__=="__main__":
    main()
