"""Closed-candle confirmation variants of an existing M1 retest stream."""
import numpy as np


DAY = 86400
EPS = 1.e-9


def streams(study, base):
    """Return five streams indexed by the minute at which a request is possible.

    At decision i, OHLC arrays describe i-1. An existing reversal can trade
    against the H1/H4 trend, so delayed plans must retain the original trend
    sign, which may be opposite the trade side.
    """
    f, idx = study.f, study.idx
    times = f.m["time"]
    t = times[f.i]
    width = f.hi-f.lo
    session = ((t % DAY >= 9*3600) & (t % DAY < 19*3600)
               & (t-times[f.i-1] == 60))
    valid = (session & np.isfinite(f.atr) & (f.atr > 0)
             & (f.lo > 0) & (f.lo <= np.minimum(f.o, f.c))
             & (f.hi >= np.maximum(f.o, f.c)) & np.isfinite(width)
             & (width > 0))
    legal = valid & (width <= 2.5*f.atr)
    kept = {i: p for i, p in base.items() if p.side != -1 or p.period != 1}
    continuation, midpoint, sells, outer = {}, {}, {}, {}

    for i, p in sorted(base.items()):
        x = idx[i]
        if not legal[x] or f.trend[x] == 0:
            continue
        s = p.side
        edge = f.hi[x] if s == 1 else f.lo[x]
        center = (f.o[x]+f.c[x])/2.
        if s*(f.c[x]-f.o[x])+EPS >= .4*p.atr and s*(edge-f.c[x]) <= .25*width[x]+EPS:
            outer[i] = p

        for delay in range(1, 4):
            j = i+delay
            y = idx.get(j)
            if (y is None or not valid[y] or times[j] != times[i]+60*delay
                    or times[j]//DAY != times[i]//DAY):
                break
            touch = f.lo[y] if s == 1 else f.hi[y]
            confirms = (legal[y] and f.trend[y] == f.trend[x] and s*(f.c[y]-f.o[y]) > 0)
            if delay == 1 and confirms:
                if s*(f.c[y]-edge) > 0:
                    continuation[j] = p
                if (s == -1 and p.period == 1 and j not in kept
                        and abs(touch-p.level) <= .35*f.atr[y]+EPS and f.c[y] < p.level):
                    sells[j] = p

            # E2 cancels on a stop touch even if the same bar recovers.
            if s*(touch-p.stop) <= EPS:
                break
            if confirms and abs(touch-center) <= .25*p.atr+EPS and s*(f.c[y]-center) > 0:
                # Earliest source wins. Every signal expires at its first match.
                midpoint.setdefault(j, p)
                break

    def rebuild(pending):
        sides = np.zeros(len(f.i), dtype=int)
        levels = np.zeros(len(f.i))
        periods = np.zeros(len(f.i), dtype=int)
        for j, p in pending.items():
            y = idx[j]
            sides[y], levels[y], periods[y] = p.side, p.level, p.period
        return f.build(sides, levels, period=periods)

    return {"E0": base, "E1": rebuild(continuation), "E2": rebuild(midpoint),
            "E3": rebuild(sells) | kept, "E4": outer}
