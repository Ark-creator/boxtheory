"""Closed-bar predictors for 05:00–18:59 on the MT5 broker clock.

The early, London and New York labels denote fixed broker-hour windows.
No timezone conversion or daylight-saving adjustment is applied. The three
Boolean masks index feature arrays. Use f.i[mask] for indices into f.m.

A full day has 240 early, 300 London and 300 New York minutes. Late opens
and gaps reduce those counts until the 201-minute warmup is complete. All
80 accepted 2025 sessions and 233 sessions through December 24, 2026 have
full windows, including the 15 sessions with historical bid/ask quotes.
Inherited confirmation signals can use an 08:59 rejection at 09:00. Use
the unchanged Features class for the original 09:00-only control.
"""
import sys
from dataclasses import replace
from functools import cached_property
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_m1_history import DAY, PERIOD, require
from m1_trials import Features, window


def lab_indices(bars):
    """Keep only decision minutes with sufficient, already completed history."""
    for frame, minimum in (("M1", 202), ("H1", 50), ("H4", 25), ("D1", 1)):
        t = bars[frame]["time"]
        require(len(t) >= minimum and t.dtype.kind == "i" and np.all(np.diff(t) > 0)
                and np.all(t % PERIOD[frame] == 0), f"Insufficient or misaligned {frame} history")
    t = bars["M1"]["time"]
    weekday = (t // DAY + 3) % 7 < 5
    i = np.flatnonzero(weekday & (t % DAY >= 5 * 3600) & (t % DAY < 19 * 3600))
    # On a strictly increasing minute grid the endpoint check proves continuity.
    # Late opens and missing minutes postpone eligibility without filling prices.
    i = i[i >= 201]
    i = i[t[i] - t[i - 201] == 201 * 60]
    h, four, daily = (bars[tf]["time"] for tf in ("H1", "H4", "D1"))
    j, k, d = (np.searchsorted(times + seconds, t[i], side="right")
               for times, seconds in ((h, 3600), (four, 14400), (daily, DAY)))
    ready = (j >= 50) & (k >= 25) & (d >= 1)
    i, j, k, d = (a[ready] for a in (i, j, k, d))
    current = ((h[j-1] == (t[i] // 3600 - 1) * 3600)
               & (four[k-1] == (t[i] // 14400 - 1) * 14400)
               & (t[i] // DAY - daily[d-1] // DAY <= 4))
    return tuple(a[current] for a in (i, j, k, d))


class LabFeatures(Features):
    """Reuse the study's price windows and structural stops on a longer session.

    The original constructor fixes its own 09:00 clock. Only its index-dependent
    calculations and rejection scan need a different starting window here.
    """
    def __init__(self, bars):
        self.bars = bars
        self.m, self.h, self.f, daily = (bars[tf] for tf in ("M1", "H1", "H4", "D1"))
        self.i, self.j, self.k, self.d = lab_indices(bars)
        m, h, four = self.m, self.h, self.f
        i, j, k = self.i, self.j, self.k
        hour = m["time"][i] % DAY // 3600
        self.early = hour < 9
        self.london = (hour >= 9) & (hour < 14)
        self.new_york = hour >= 14
        fields = ("open", "high", "low", "close")
        self.o, self.hi, self.lo, self.c = (m[key][i-1] for key in fields)
        self.po, self.ph, self.pl, self.pc = (m[key][i-2] for key in fields)
        tr = np.maximum(m["high"][1:], m["close"][:-1]) - np.minimum(m["low"][1:], m["close"][:-1])
        self.atr = np.round(window(tr, 14).mean(axis=1)[i-15], 8)
        fast, slow = self.avg(h, j, 25), self.avg(h, j, 50)
        self.hour = np.where((h["close"][j-1] > fast) & (fast > slow), 1,
                             np.where((h["close"][j-1] < fast) & (fast < slow), -1, 0))
        self.four = np.sign(four["close"][k-1] - self.avg(four, k, 25)).astype(int)
        self.trend = np.where(self.hour == self.four, self.hour, 0)
        self.swing = self.bounds(m, i, 5)
        self.zones = [self.bounds(m, i-1, 60), self.bounds(h, j, 6), self.bounds(daily, self.d, 1)]

    @cached_property
    def old(self):
        """Provide the original MA/level rejection inputs for inherited signals()."""
        side, atr = self.trend, self.atr
        touch = np.where(side == 1, self.lo, self.hi)
        tail = np.where(side == 1, self.hi - self.c, self.c - self.lo)
        valid = (side * (self.c - self.o) > 0) & (tail <= .35 * (self.hi - self.lo))
        level = np.zeros(len(side))
        period = np.zeros(len(side), dtype=int)
        horizontal = np.zeros(len(side), dtype=bool)

        def rejects(price):
            distance = side * (touch - price)
            return ((side * (self.pc - price) >= 0) & (side * (self.c - price) > 0)
                    & (distance >= -.5 * atr) & (distance <= .2 * atr))

        for n in (200, 100, 50, 25):
            ma = self.avg(self.m, self.i, n)
            hit = (level == 0) & rejects(ma)
            level[hit], period[hit] = ma[hit], n
        for low, high in self.zones:
            price = np.where(side == 1, low, high)
            hit = rejects(price)
            horizontal |= hit
            first = hit & (level == 0)
            level[first] = price[first]
        plans = self.build(np.where(valid & (level > 0), side, 0), level, period)
        return {idx: replace(plan, confluence=int(horizontal[self.i.searchsorted(idx)]))
                for idx, plan in plans.items()}
