"""Vectorized reference for GoldLogic M1 Swing signal generation, on broker labels."""
import json
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Setup:
    side: int = 0
    atr: float = 0
    stop: float = 0
    obstacle: float = 0
    level: float = 0
    period: int = 0
    confluence: int = 0


def window(values, count):
    return np.lib.stride_tricks.sliding_window_view(values, count)


def candidate_indices(bars):
    m = bars["M1"]
    t = m["time"]
    # t[i] is the decision minute. No prices from m[i] enter the signal.
    i = np.flatnonzero(((t // 86400 + 3) % 7 < 5) & (t % 86400 >= 9 * 3600) & (t % 86400 < 19 * 3600))
    i = i[i >= 200]
    i = i[t[i] - t[i - 200] == 200 * 60]
    ends = [np.searchsorted(bars[tf]["time"] + seconds, t[i], side="right")
            for tf, seconds in (("H1", 3600), ("H4", 14400), ("D1", 86400))]
    h, four, day = ends
    if np.any(h < 50) or np.any(four < 25) or np.any(day < 1):
        raise ValueError("Insufficient higher timeframe warmup")
    # H1 and H4 must be the immediately preceding buckets during this session.
    valid = ((bars["H1"]["time"][h - 1] == (t[i] // 3600 - 1) * 3600)
             & (bars["H4"]["time"][four - 1] == (t[i] // 14400 - 1) * 14400)
             & (t[i] // 86400 - bars["D1"]["time"][day - 1] // 86400 <= 4))
    return tuple(x[valid] for x in (i, h, four, day))


def setups(bars, fixture_path=None):
    m, h, four, day = (bars[k] for k in ("M1", "H1", "H4", "D1"))
    i, j, k, d = candidate_indices(bars)

    def sma(rows, end, length):
        return np.round(window(rows["close"], length).mean(axis=1)[end - length], 8)

    fast, slow, trend = sma(h, j, 25), sma(h, j, 50), sma(four, k, 25)
    hc, fc = h["close"][j - 1], four["close"][k - 1]
    up = (hc > fast) & (fast > slow) & (fc > trend)
    down = (hc < fast) & (fast < slow) & (fc < trend)
    side = up.astype(int) - down.astype(int)
    tr = np.maximum(m["high"][1:], m["close"][:-1]) - np.minimum(m["low"][1:], m["close"][:-1])
    atr = np.round(window(tr, 14).mean(axis=1)[i - 15], 8)
    close, prev = m["close"][i - 1], m["close"][i - 2]
    hi, lo = m["high"][i - 1], m["low"][i - 1]
    width = hi - lo
    tail = np.where(up, hi - close, close - lo)
    valid = ((side != 0) & (atr > 0) & (width > 0) & (width <= 2.5 * atr)
             & (side * (close - m["open"][i - 1]) > 0) & (tail <= .35 * width))
    touch = np.where(up, lo, hi)
    level, obstacle = np.zeros(len(i)), np.zeros(len(i))
    period, horizontal = np.zeros(len(i), int), np.zeros(len(i), bool)

    def rejects(price):
        distance = side * (touch - price)
        return ((side * (prev - price) >= 0) & (side * (close - price) > 0)
                & (distance >= -.5 * atr) & (distance <= .2 * atr))

    for length in (200, 100, 50, 25):
        avg = sma(m, i, length)
        hit = (level == 0) & rejects(avg)
        level[hit] = avg[hit]
        period[hit] = length

    def bounds(rows, end, length):
        return (window(rows["low"], length).min(axis=1)[end - length],
                window(rows["high"], length).max(axis=1)[end - length])

    for lows, highs in [bounds(m, i - 1, 60), bounds(h, j, 6), bounds(day, d, 1)]:
        price = np.where(up, lows, highs)
        opposite = np.where(up, highs, lows)
        hit = rejects(price)
        horizontal |= hit
        first = (level == 0) & hit
        level[first] = price[first]
        closer = (side * (opposite - close) > 0) & ((obstacle == 0) | (side * (obstacle - opposite) > 0))
        obstacle[closer] = opposite[closer]

    low5, high5 = bounds(m, i, 5)
    stop = np.where(up, np.minimum(close - 1.2 * atr, low5 - .25 * atr),
                    np.maximum(close + 1.2 * atr, high5 + .25 * atr))
    plans = {int(i[a]): Setup(int(side[a]), float(atr[a]), float(stop[a]), float(obstacle[a]),
                               float(level[a]), int(period[a]), int(horizontal[a]))
             for a in np.flatnonzero(valid & (level > 0))}
    if fixture_path:
        # All accepted signals plus a systematic HOLD sample, including hour boundaries.
        def frame(rows):
            return [dict(time=int(r["time"]), **{key: float(r[key]) for key in ("open", "high", "low", "close")})
                    for r in rows]

        with fixture_path.open("w") as file:
            file.write("[")
            sep = ""
            for a, index in enumerate(i):
                if index not in plans and a % 100:
                    continue
                data = dict(m=frame(m[index - 200:index]), h=frame(h[j[a] - 50:j[a]]),
                            four=frame(four[k[a] - 25:k[a]]), day=frame(day[d[a] - 1:d[a]]),
                            expected=vars(plans.get(index, Setup())))
                file.write(sep + json.dumps(data, allow_nan=False, separators=(",", ":")))
                sep = ","
            file.write("]")
    return plans
