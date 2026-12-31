"""Export sparse momentum references from the pinned MT5 broker history."""
import json
import sys
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_momentum import breakouts
from m1_target import EXT_END, engine, load_extension, ROOT

PRIVATE = ROOT / "storage/app/private/signal-research/m1-momentum-mt5-2026-12-26"


def reference(study):
    # Each complete broker session has 600 decision minutes starting at 09:00.
    # The JS verifier checks the session labels against the old OHLC fixtures.
    times = study.f.m["time"][study.f.i]
    days = [int(t) for t in times[::600]]
    if len(days)*600 != len(times) or any(t != days[i//600] + i%600*60 for i,t in enumerate(times)):
        raise ValueError("Incomplete decision minutes")
    result = {}
    for mode in range(1, 7):
        plans = breakouts(study, mode)
        entries = {int(study.f.m["time"][i]): asdict(p) for i, p in plans.items()}
        if mode in (2, 5):
            if entries != result[1]:
                raise ValueError("Breakout modes 1, 2 and 5 must share their pure signal")
        else:
            result[mode] = entries
    return dict(days=days, plans=result)


if __name__ == "__main__":
    fixtures = dict(broker=reference(engine(load_extension()[0], EXT_END)))
    PRIVATE.mkdir(exist_ok=True, parents=True)
    (PRIVATE/"signals.json").write_text(json.dumps(fixtures, allow_nan=False, separators=(",", ":")),
                                        encoding="utf8")
