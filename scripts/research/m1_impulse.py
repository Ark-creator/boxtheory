"""Additional M1 setups from closed candles only. Keys are decision-minute indices."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_activity import variants
from m1_setups import window


def signals(model):
    """Build six independent signal maps from a m1_refine.Refine instance."""
    existing = variants(model)
    control, local = existing["round19"], existing["local15"]
    f = model.feat
    m, i, s = f.m, f.i, f.trend
    # The breakout bar is i-2. Its size must be judged against volatility
    # through i-3. True range index 0 corresponds to M1 bar index 1.
    tr = np.maximum(m["high"][1:], m["close"][:-1]) - np.minimum(m["low"][1:], m["close"][:-1])
    before = np.round(window(tr, 14).mean(axis=1)[i - 17], 8)
    low, high = f.bounds(m, i - 2, 20)
    edge = np.where(s == 1, high, low)
    width = f.ph - f.pl
    previous = s * (f.pc - f.po)
    body = s * (f.c - f.o)

    # Tolerate only floating point noise at inclusive size thresholds.
    # Breaks, directional bodies and confirming closes remain strict.
    breakout = ((s != 0) & (previous > 0) & (s * (f.pc - edge) > 0)
                & (width + 1e-9 >= 1.5 * before) & (previous + 1e-9 >= .60 * width)
                & (body > 0) & (s * (f.c - f.pc) > 0))
    breaks = f.build(np.where(breakout, s, 0), edge)

    wick = np.where(s == 1, f.ph, f.pl)
    momentum = ((s != 0) & (model.body[5] == s) & (model.body[15] == s)
                & (previous < 0) & (body > 0) & (body + 1e-9 >= .5 * f.atr)
                & (s * (f.c - wick) > 0))
    moves = f.build(np.where(momentum, s, 0), wick)

    # Opposite signs on the first candle make the two additions disjoint.
    # Earlier models keep priority, including when a later order is skipped.
    return {
        "round19": control,
        "local15": local,
        "breakout": breaks | control,
        "momentum": moves | control,
        "both": breaks | moves | control,
        "active": breaks | moves | local,
    }
