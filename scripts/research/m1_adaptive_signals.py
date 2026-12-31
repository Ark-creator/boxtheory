"""Closed-candle entry variants for an already selected L21 or WF1 stream."""
import numpy as np

DAY = 86400
EPS = 1.e-9


def classify(study, base):
    """Return (confirmed, retest, strong, hot) on the original broker clock.

    Plan dictionaries use absolute M1 indices. Sets use integer decision times
    in seconds. The two entry variants are independent. A replacement can only
    be a buy and cannot displace any original regular or sell signal, so no
    minute has conflicting sides across the variants.
    """
    f, body = study.f, study.model.body
    t = f.m["time"]
    width = f.hi - f.lo
    valid = ((t[f.i] - t[f.i-1] == 60) & (f.atr > 0) & np.isfinite(f.atr)
             & (f.lo > 0) & (f.lo <= np.minimum(f.o, f.c))
             & (f.hi >= np.maximum(f.o, f.c)) & (width > 0) & (width <= 2.5*f.atr))
    # The selected stream already enforces these conditions for breakouts.
    aligned = (f.trend == 1) & (body[5] == 1) & (body[15] == 1)
    retained = {i: p for i, p in base.items() if p.period != 1 or p.side != 1}
    confirmed = retained.copy()
    sides = np.zeros(len(f.i), dtype=int)
    levels = np.zeros(len(f.i))
    for i, p in base.items():
        if i in retained:
            continue
        x = study.idx[i]
        if not (valid[x] and aligned[x] and np.isfinite(p.level) and p.level > 0):
            continue
        if body[30][x] == 1:
            confirmed[i] = p

        # The breakout closed at i. Only the candle ending at i+1 may
        # retest its original edge. A gap or a session boundary expires it.
        j = i+1
        if j in retained or j not in study.idx or t[j]-t[i] != 60 or t[j]//DAY != t[i]//DAY:
            continue
        y = study.idx[j]
        if (valid[y] and f.trend[y] == 1 and f.c[y] > max(f.o[y], p.level)
                and abs(f.lo[y]-p.level) <= .35*f.atr[y]+EPS):
            sides[y], levels[y] = 1, p.level

    # Recompute the bracket against the newly closed swing, ATR and obstacles.
    retest = f.build(sides, levels, period=1) | retained
    strong = set()
    for i, p in (base | retest).items():
        x, s = study.idx[i], p.side
        if (valid[x] and f.trend[x] == s and body[5][x] == body[15][x] == body[30][x] == s
                and s*(f.c[x]-f.o[x])+EPS >= .5*f.atr[x]):
            strong.add(int(t[i]))

    # Include all eligible decision minutes, even ones absent from the
    # original stream, so a retest always gets its own volatility test.
    hot = set(map(int, t[f.i[valid & (width+EPS >= 1.5*f.atr)]]))
    return confirmed, retest, strong, hot
