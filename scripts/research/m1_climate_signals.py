"""Closed M1 context and two alternatives to the existing S06 retest stream."""
from dataclasses import dataclass

import numpy as np


DAY = 86400
EPS = 1.e-9
PULLBACK, SWEEP = 21, 22


@dataclass(frozen=True)
class Context:
    regime: str
    ratio: float
    kind: str
    atr: float


def _ema25(m):
    """Same-session EMA at each close. Seed each day with its first 25 closes."""
    c = m["close"]
    ema = np.full(len(m), np.nan)
    bounds = np.r_[0, np.flatnonzero(np.diff(m["time"] // DAY)) + 1, len(c)]
    for a, z in zip(bounds, bounds[1:]):
        if z - a < 25:
            continue
        current = ema[a+24] = float(c[a:a+25].mean())
        for j in range(a+25, z):
            current += (float(c[j]) - current) / 13.
            ema[j] = current
    return ema


def _classify(f):
    """Return regime and volatility ratio at each decision, before its bar opens."""
    m, i = f.m, f.i
    times, close = m["time"], m["close"]
    if np.any(i < 75) or np.any(times[i]-times[i-75] != 75*60):
        raise ValueError("Missing closed M1 history")
    roll = np.lib.stride_tricks.sliding_window_view
    # TR[k] belongs to candle k+1. Bars i-74 through i-15 precede ATR14.
    tr = np.maximum(m["high"][1:], close[:-1]) - np.minimum(m["low"][1:], close[:-1])
    prior = roll(tr, 60).mean(axis=1)[i-75]
    ratio = np.divide(f.atr, prior, out=np.full(len(i), np.inf), where=prior > 0)
    path = roll(np.abs(np.diff(close)), 30).sum(axis=1)[i-31]
    efficiency = np.divide(abs(close[i-1]-close[i-31]), path,
                           out=np.zeros(len(i)), where=path > 0)
    extreme = ((f.atr <= 0) | ~np.isfinite(ratio) | (ratio+EPS >= 1.8)
               | (f.hi-f.lo+EPS >= 2.4*f.atr))
    trend = (f.trend != 0) & (efficiency+EPS >= .20)
    regime = np.select([extreme, trend, efficiency <= .15+EPS],
                       ["extreme", "trend", "range"], default="neutral")
    return regime, ratio


def features(study, base):
    """Use the already transformed L21 BUY retest and unchanged SELL signal stream.

    Plans use M1 indices. Context and strong flags use decision timestamps.
    Context.kind identifies the adaptive trade when a range setup replaces
    an existing signal at the same decision. Original-only keys stay available.
    """
    f, idx, body = study.f, study.idx, study.model.body
    i, m, s, atr = f.i, f.m, f.trend, f.atr
    t = m["time"][i]
    regime, ratio = _classify(f)
    gated = {j:p for j,p in base.items() if regime[idx[j]] != "extreme"}
    kept = {j:p for j,p in gated.items() if regime[idx[j]] != "range"}
    width = f.hi - f.lo
    valid = ((t-m["time"][i-1] == 60) & (atr > 0) & np.isfinite(atr) & (f.lo > 0)
             & (f.lo <= np.minimum(f.o, f.c)) & (f.hi >= np.maximum(f.o, f.c))
             & (width > 0) & (width <= 2.5*atr))

    ema = _ema25(m)
    tail = np.where(s == 1, f.hi-f.c, f.c-f.lo)
    crossed = ((s*(f.pc-ema[i-2]) <= EPS) & (s*(f.c-ema[i-1]) > EPS))
    pull = (valid & (regime == "trend") & (body[5] == s) & (body[15] == s)
            & crossed & (s*(f.c-f.o)+EPS >= .30*atr) & (tail <= .25*width+EPS))
    pulls = f.build(np.where(pull, s, 0), ema[i-1], period=PULLBACK)

    # Prior 30 bars exclude the rejection candle. A sweep of both edges is ambiguous.
    low, high = f.bounds(m, i-1, 30)
    buy = (low-f.lo+EPS >= .10*atr) & (f.hi <= high)
    sell = (f.hi-high+EPS >= .10*atr) & (f.lo >= low)
    direction = buy.astype(int)-sell.astype(int)
    wick = np.where(buy, f.o-f.lo, f.hi-f.o)
    tail = np.where(buy, f.hi-f.c, f.c-f.lo)
    sweep = (valid & (regime == "range") & (direction != 0) & (s != -direction)
             & (f.c > low) & (f.c < high) & (direction*(f.c-f.o)+EPS >= .20*atr)
             & (wick+EPS >= .35*width) & (tail <= width/3+EPS))
    sweeps = f.build(np.where(sweep, direction, 0), np.where(buy, low, high), period=SWEEP)
    adaptive = pulls | sweeps | kept
    strong, info = set(), {}
    for j, p in (base | adaptive).items():
        x, side = idx[j], p.side
        when = int(t[x])
        kind = "sweep" if j in sweeps else "pullback" if j in pulls and j not in kept else "original"
        info[when] = Context(str(regime[x]), float(ratio[x]), kind, float(atr[x]))
        if (j in adaptive and valid[x] and s[x] == side
                and body[5][x] == body[15][x] == body[30][x] == side
                and side*(f.c[x]-f.o[x])+EPS >= .5*atr[x]):
            strong.add(when)
    return gated, adaptive, info, strong
