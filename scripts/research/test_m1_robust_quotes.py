"""Paired quote sensitivity checks independent of broker files."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_robust_quotes import COUNT, Schedule, schedules, summarize, stamp


class RobustQuoteTests(unittest.TestCase):
    def test_schedules(self):
        minutes = tuple(range(1200,5000,60))
        batch = list(schedules(minutes))
        self.assertEqual(batch,list(schedules(minutes)))
        self.assertEqual(len({tuple(s.values()) for _,s in batch}),COUNT)
        for _,s in batch:
            clock = Schedule(s,{t:stamp(t) for t in minutes})
            self.assertEqual(tuple(clock.keys()),minutes)
            for t,(a,b) in clock.items():
                self.assertTrue(50<=a<=300 and 100<=b<=500)
                self.assertEqual(clock.by_label[stamp(t)],(a,b))
        with self.assertRaises(ValueError):
            next(schedules([1,1]))

    def test_pairs(self):
        rows = [dict(scenario=mode,code=c,sample=i,net=i-3+(c=="v"),dd_pct=1,trades=2)
                for mode in ("jitter","extra","omit") for c in ("W6","v")
                for i in range(15 if mode=="omit" else COUNT)]
        ranks = summarize(rows,("W6","v"))
        self.assertEqual(len(ranks),6)
        self.assertEqual(ranks[0]["tied_w6"],COUNT)
        self.assertEqual(ranks[1]["ahead_w6"],COUNT)
        self.assertEqual(ranks[-1]["median_delta_w6"],1)
        self.assertEqual(ranks[-1]["negative"],2)
        self.assertEqual(ranks[-1]["flat"],1)
        self.assertEqual(ranks[-1]["positive"],12)
        rows[-1]["sample"] += 1
        with self.assertRaises(ValueError):
            summarize(rows,("W6","v"))


if __name__=="__main__":
    unittest.main()
