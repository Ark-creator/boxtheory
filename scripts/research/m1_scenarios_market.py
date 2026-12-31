"""Synthetic XAUUSD-STDc price paths. Offline only, no terminal calls."""
from pathlib import Path
import hashlib
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import m1_pace as pace
from m1_history_extension import aggregate, load_extension
from m1_lab import DAY, EXT_END, require

REGIMES = ("Mixed blocks", "Upward drift", "Downward drift", "Trend reversal",
           "Quiet range", "Whipsaw", "Shock and recoil", "Random direction")
SEED, REPS, LENGTH = 20261227, 64, 42
START = EXT_END
DAYS = np.array([d for d in range(START//DAY,START//DAY+72) if (d+3)%7<5][:LENGTH])
FRAMES = dict(H1=3600,H4=14400,D1=DAY)
PRICES = ("open","high","low","close")


class Source:
    def __init__(self):
        self.bars, _ = load_extension()
        m = self.bars["M1"]
        days, first = np.unique(m["time"]//DAY, return_index=True)
        require(len(days)==231 and days[-1]==START//DAY-1,"Source changed")
        self.slices = np.split(m, first[1:])
        self.last = float(m["close"][-1])
        self.before = np.r_[np.nan,m["close"][first[1:]-1]]

    def frames(self, m):
        frames = {"M1":m}
        for key, n in FRAMES.items():
            h = self.bars[key]
            require(h["time"][-1]+n<=START,"Future warmup")
            frames[key] = np.concatenate([h,aggregate(m,n)])
        return frames

    def draw(self, rep):
        rng = np.random.default_rng([SEED,rep,0])
        # Exclude the first day as a block start because its prior close is absent.
        starts = rng.integers(1,len(self.slices)-4,(LENGTH+4)//5)
        ix = (starts[:,None]+np.arange(5)).ravel()[:LENGTH]
        chunks = [self.slices[i] for i in ix]
        m = np.concatenate(chunks)
        size = np.array(list(map(len,chunks)))
        group = np.repeat(np.arange(LENGTH),size)
        first = np.cumsum(size)-size
        prev = np.r_[0.,m["close"][:-1]]
        prev[first] = self.before[ix]
        # Work in relative price space. Retain the actual close-to-open gap
        # of each sampled session, even at the boundary of a five-day block.
        r = np.log(np.stack([m[k] for k in PRICES])/prev)
        m["time"] = DAYS[group]*DAY + m["time"]%DAY
        return m,r,group,size,first,ix


def prices(source, draw, rep, regime):
    m, r, group, size, first, _ = draw
    m = m.copy()
    rng = np.random.default_rng([SEED,rep,REGIMES.index(regime)+1])
    n = len(group)
    if regime in ("Upward drift","Downward drift","Trend reversal"):
        if regime=="Trend reversal":
            drift = rng.choice([-1,1])*np.where(group<21,1,-1)
            x = .70*r
        else:
            drift = 1 if regime=="Upward drift" else -1
            x = drift*.70*r
        # A smooth intrabar slope changes the close, leaving the open intact.
        x[3] += .006*drift/size[group]
    elif regime in ("Quiet range","Whipsaw"):
        # Subtract the lagging rolling mean of log prices to impose reversion.
        # Apply the correction gradually to the close, referenced to the prior
        # minute. A length of 35 removes momentum faster than 240.
        quiet = regime=="Quiet range"
        window = 240 if quiet else 35
        x = r*(.48 if quiet else 1.35)
        walk = np.r_[0.,x[3].cumsum()]
        lag = np.zeros(n)
        lag[window:] = (walk[window:-1]-walk[:n-window])/window
        x[3] -= lag
    elif regime=="Shock and recoil":
        x = r.copy()
        # Simulated jumps BEFORE opening quotes, with a later partial retrace.
        for d in range(0,LENGTH,5):
            j = rng.integers(d,min(LENGTH,d+5))
            when = DAYS[j]*DAY + rng.integers(10*60,18*60)*60
            i = int(m["time"].searchsorted(when))
            require(m["time"][i]==when and group[i+29]==j,"Missing shock window")
            jump = rng.choice([-1,1])*rng.uniform(.007,.020)
            x[:,i] += jump
            x[:,i+rng.integers(5,30)] -= .65*jump
    elif regime=="Random direction":
        x = r*rng.choice([-1.,1.],size=n)
    else:
        require(regime=="Mixed blocks","Unknown scenario")
        x = r.copy()
    base = np.r_[0., np.cumsum(x[3][:-1])]
    y = np.round(source.last*np.exp(base+x),2)
    m["open"],m["close"] = y[0],y[3]
    m["high"],m["low"] = y.max(axis=0), y.min(axis=0)
    validate(m)
    return m


def validate(m):
    t = m["time"]
    require(np.array_equal(np.unique(t//DAY),DAYS) and np.all(np.diff(t)>0)
            and np.all((np.diff(t)==60)|(np.diff(t//DAY)>0)), "Bad clock")
    require(all(np.isfinite(m[k]).all() and (m[k]>=m["low"]).all()
                and (m[k]<=m["high"]).all() for k in PRICES)
            and np.min(m["low"])>0, "Invalid synthetic candle")


def fingerprint(m):
    return hashlib.sha256(m.tobytes()).hexdigest()
