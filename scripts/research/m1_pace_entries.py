"""Six independent M1 signals using the broker clock and closed candles."""
import numpy as np


EPS = 1.e-9


def entries(study):
    """Map each code to absolute M1 indices and the existing structural Setup.

    At decision index i the signal candle is i-1. Rolling references stop at
    i-2, except for the retest whose channel ends before the break at i-2.
    Periods 11 through 16 identify these signals separately from inherited ones.
    """
    f = study.f
    m, i, s, atr = f.m, f.i, f.trend, f.atr
    t = m["time"][i]
    width = f.hi-f.lo
    body = s*(f.c-f.o)
    valid = ((t % 86400 >= 9*3600) & (t % 86400 < 19*3600)
             & (t-m["time"][i-100] == 6000) & (np.abs(s) == 1)
             & np.isfinite(atr) & (atr > 0) & (f.lo > 0)
             & (f.lo <= np.minimum(f.o, f.c)) & (f.hi >= np.maximum(f.o, f.c))
             & (width > 0) & (width <= 2.5*atr) & (body > 0))
    out = {}

    def add(n, level, mask, minimum):
        ok = valid & mask & (body+EPS >= minimum*atr) & np.isfinite(level) & (level > 0)
        out[f"P{n:02}"] = f.build(np.where(ok, s, 0), level, period=10+n)

    def reclaim(level):
        return (s*(f.pc-level) <= EPS) & (s*(f.c-level) > EPS)

    # P01. Bid update counts proxy activity, not exchange trade volume.
    roll = np.lib.stride_tricks.sliding_window_view
    typical = (m["high"]+m["low"]+m["close"])/3.
    volume = m["tick_volume"].astype(float)
    weight = roll(volume, 60).sum(axis=1)[i-61]
    total = roll(volume*typical, 60).sum(axis=1)[i-61]
    vwap = np.divide(total, weight, out=np.zeros_like(total), where=weight > 0)
    add(1, vwap, reclaim(vwap), .60)

    # P02. Close outside the near band, then return inside the same envelope.
    sample = roll(m["close"], 20)[i-21]
    mean, radius = sample.mean(axis=1), 2*sample.std(axis=1)
    band = mean-s*radius
    add(2, band, (s*(f.pc-band) < -EPS) & (abs(f.c-mean) < radius-EPS), .35)

    # P03. A smaller inside bar followed by a close beyond the mother bar.
    high, low = m["high"][i-3], m["low"][i-3]
    edge = np.where(s == 1, high, low)
    inside = ((f.ph <= high) & (f.pl >= low) & (f.ph > f.pl)
              & (f.ph-f.pl <= .8*(high-low)+EPS))
    add(3, edge, inside & (s*(f.c-edge) > EPS), .45)

    # P04. Exactly one bar to retest the broken edge of a 12-bar channel.
    low, high = f.bounds(m, i-2, 12)
    edge = np.where(s == 1, high, low)
    touch = np.where(s == 1, f.lo, f.hi)
    broken = ((high > low) & (high-low <= 3.75*atr+EPS)
              & (s*(f.pc-f.po)+EPS >= .5*atr) & (s*(f.pc-edge) > EPS))
    add(4, edge, broken & (abs(touch-edge) <= .30*atr+EPS) & (s*(f.c-edge) > EPS), 0.)

    # P05. At the top of the hour the just-closed H1 includes the signal,
    # so use the hour already complete when the signal candle opened.
    prior = f.j-1-(t % 3600 == 0)
    low, high = f.h["low"][prior], f.h["high"][prior]
    edge = np.where(s == 1, low, high)
    sweep = s*(edge-touch)
    add(5, edge, ((sweep+EPS >= .05*atr) & (sweep <= .50*atr+EPS)
                  & (f.c > low) & (f.c < high)), .25)

    # P06. Seed with the oldest of 100 closes and apply EMA20 to the next 99.
    alpha = 2./21.
    weights = alpha*(1.-alpha)**np.arange(99, -1, -1)
    weights[0] = (1.-alpha)**99
    ema = np.correlate(m["close"], weights, mode="valid")[i-101]
    aligned = (study.model.body[5] == s) & (study.model.body[15] == s)
    add(6, ema, aligned & reclaim(ema), .35)
    return out
