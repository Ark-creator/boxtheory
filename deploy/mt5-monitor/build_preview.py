"""Generate a self-contained offline UI preview from the archived Bear ledger and MT5 bars."""
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts" / "research"))


def offline(event, args):
    if event == "socket.connect" or (event == "import" and args[0].split(".")[0] == "MetaTrader5"):
        raise RuntimeError("Offline archive only")


sys.addaudithook(offline)
from m1_directional import read, require, stamp
from m1_directional_history import sim

SCENES = [
    ("2026-09-01 12:03", "Sep 1 · Three sells", "Select any of the three positions to see its entry, stop and target."),
    ("2026-12-03 12:12", "Dec 3 · Buy with a trailing stop", "The buy stop has moved above the original entry price."),
    ("2026-12-16 18:07", "Dec 16 · Sell in loss", "The current ask is above the sell entry. This position is losing money."),
    ("2026-12-22 18:23", "Dec 22 · Trailing sell", "The sell stop has moved below entry. A gap can still change the fill."),
    ("2026-12-22 18:45", "Dec 22 · No positions", "All positions have closed. The balance includes 214 simulated trades."),
]


def load(kind):
    return [r for r in read(kind) if r["code"] == "Bear-P35" and r["cost"] == "base"
            and r.get("phase", "base") == "base"]


def build():
    sim.init()
    m = sim.SOURCE.bars["M1"]
    trades = load("trades")
    stops = sorted(load("stops"), key=lambda r: r["moved"])
    spread = sim.COSTS["base"]["spread"]
    require(len(trades) == 214 and spread == .22, "Historical source changed")
    examples = []
    for minute, label, detail in SCENES:
        t = int(datetime.fromisoformat(minute).replace(tzinfo=timezone.utc).timestamp())
        i = int(m["time"].searchsorted(t))
        require(stamp(m["time"][i]) == minute and t-m["time"][i-90] == 5400, "Missing candle")
        bid = round(float(m["open"][i]), 2)
        ask = round(bid+spread, 2)
        bars = [[stamp(m["time"][j]), *[float(m[k][j]) for k in ("open","high","low","close")]]
                for j in range(i-90, i)]
        require(not any(r["closed"] == minute for r in trades), "Ambiguous intrabar exit")
        balance = 1000 + sum(float(r["usd"]) for r in trades if r["closed"] < minute)
        positions = []
        for r in trades:
            start = r["opened"]
            if not start <= minute < r["closed"]:
                continue
            initial = float(r["original_sl"])
            moves = [v for v in stops if v["opened"] == start and v["moved"] <= minute]
            stop = float(moves[-1]["new"]) if moves else initial
            side, entry, lots = int(r["side"]), float(r["entry"]), float(r["lots"])
            mark = bid if side == 1 else ask
            # Recorded entry already contains entry slippage. Reserve exit slippage and round-trip fee.
            pnl = (side*(mark-entry)-.10-.07)*lots
            positions.append(dict(side="buy" if side == 1 else "sell", lots=lots,
                                  entry=round(entry,2), initialStop=initial, sl=stop, tp=float(r["tp"]),
                                  pnl=round(pnl,6), opened=start+":00"))
        equity = balance + sum(p["pnl"] for p in positions)
        example = dict(mode="replay", currency="USD", quoteTime=minute+":00", bid=bid, ask=ask,
                       balance=round(balance,6), equity=round(equity,6), positions=positions, bars=bars)
        examples.append(dict(label=label,detail=detail,snapshot=example))
    require([len(x["snapshot"]["positions"]) for x in examples] == [3,1,1,1,0] and
            examples[2]["snapshot"]["equity"] < examples[2]["snapshot"]["balance"] and
            examples[-1]["snapshot"]["balance"] == 1332.7752, "Ledger changed")
    return examples


if __name__ == "__main__":
    def asset(name):
        return (HERE / "public" / name).read_text(encoding="utf8")
    data = json.dumps(build(), ensure_ascii=True, allow_nan=False, separators=(",",":")).replace("<",r"\u003c")
    page = asset("index.html").replace('<link rel="stylesheet" href="/style.css">',
        '''<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'none'">
        <style>''' + asset("style.css") + '</style>').replace('<script src="/app.js"></script>',
        '<script>window.BEAR_REPLAY='+data+';\n'+asset("app.js")+'</script>')
    (HERE / "preview.html").write_text(page, encoding="utf8")
    print("Wrote five offline Bear examples.")
