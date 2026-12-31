"""Compare frozen U04 and the exposure study using identical offline MT5 inputs."""
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from statistics import median
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import m1_g15exit as old
import m1_g15exit_history as hist
import m1_qexposure as recent
import m1_qexposure_markets as fresh
import m1_qualitysize_markets as prior
from m1_qexposure_markets import sim, paths, long_init, REGIMES, market, engine, END
from m1_g15exit import require, j

DOC = old.ROOT/"docs/research/m1-u04matched-mt5-2026-12-29"
CAPS = {"U04": None, "U04x4": 4., "U04x48": 4.8, "U04x8": 8.}
OTHERS = ("E03Q", "E03QX48", "G15D4QX80")
BATCHES = (("", fresh), ("previous-", prior))


def save(name, rows):
    j.f.pace.save(name, rows, DOC)


class Control(old.Book):
    def __init__(self, code, *args, cap=None, **kwargs):
        super().__init__(code, *args, **kwargs)
        require(self.name == "U04" and not self.trail and self.limit is None, "Control changed")
        self.limit = cap

    def sizing(self, minute, side, quote, ask, spread, stop, basis, positions):
        if self.limit is None:
            return super().sizing(minute, side, quote, ask, spread, stop, basis, positions)
        if basis <= 0:
            return 0.
        # Apply the gross ceiling after P35 scaling, as in the J12D1 control.
        ctx = self.info[minute]
        raw = j.f.old.RobustBook.budget(self, minute)
        tier = raw*j.base.scale(self.profile, raw)
        if ctx.kind == "pullback" and ctx.atr+j.f.EPS < 8*spread:
            tier *= .5
        free = max(0., self.limit*basis/ask - sum(p.lots for p in positions))
        unit = abs(quote + side*self.slip - stop) + self.slip + self.fee
        return min(tier, 100*free*unit/basis)


class Watched(paths.Monitored, Control):
    pass


def history():
    sim.init()
    data = hist.full()
    rows = []
    fields = "sessions trades buys sells net balance dd_pct median_gross peak_gross peak_risk peak_book median_lot max_lot peak_margin_pct".split()
    archived = {(t["model"], t["cost"]): t for t in old.read("history")+recent.read("history")
                if t["phase"] == "base"}
    for cost, opts in sim.COSTS.items():
        for name, cap in CAPS.items():
            r, b = old.run(*data, "U04-P35", hist.EXT_START, hist.EXT_END,
                           book_type=Control, cap=cap, **opts)
            require(b.trail_updates == 0, "Changed exits")
            if cap is None:
                require(all(abs(float(archived[name, cost][f])-r[f]) < .000001 for f in fields),
                        "U04 history mismatch")
            rows.append(dict(model=name, cost=cost, **{f:r[f] for f in fields}))
        for name in OTHERS:
            rows.append(dict(model=name, cost=cost, **{f:archived[name, cost][f] for f in fields}))
    return rows


def play(job):
    batch, manifest = job
    draw = int(manifest["draw"])
    src = sim.SOURCE
    k = REGIMES.index(manifest["regime"])
    plan = BATCHES[batch][1].draw(src, draw) if manifest["design"]=="long" else src.draw(draw)
    m, _ = market(src, plan, draw, k)
    require(sim.fingerprint(m)==manifest["sha256"], "Different synthetic price series")
    data = old.prepare(engine(src.frames(m), END))
    tag = {f:manifest[f] for f in ("design", "draw", "regime", "sha256")}
    rows = []
    for name, cap in CAPS.items():
        for cost in sim.COSTS:
            r, _, trades = paths.replay(data, "P35", cost, runner=partial(old.run, cap=cap),
                                        model="U04", book_type=Watched)
            require(cap is None or r["gross_max"] <= cap+.000001, "Exposure mismatch")
            require(all(t["sl"]==t["original_sl"] for t in trades), "Exit mismatch")
            rows.append(dict(**tag, model=name, **r))
    return rows


def simulate():
    jobs = [(i, m) for i, (prefix, _) in enumerate(BATCHES)
            for m in recent.read(prefix+"prices")]
    require(len({m["sha256"] for _, m in jobs}) == len(jobs) == 1152, "Price count")
    rows = []
    for design, init in (("short", sim.init), ("long", long_init)):
        part = [job for job in jobs if job[1]["design"]==design]
        with ProcessPoolExecutor(6, initializer=init) as pool:
            for n, group in enumerate(pool.map(play, part), 1):
                rows.extend(group)
                if n % 96 == 0:
                    print(design, n, "/", len(part), flush=True)
    return rows


if __name__ == "__main__":
    DOC.mkdir(exist_ok=True)
    save("history", history())
    save("results", simulate())
