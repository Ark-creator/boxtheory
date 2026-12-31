"""Independent tests of climate quote schedules and paired path counts."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_climate_quotes import DAY, SESSIONS, FOCUS, TICK_START, PATH_TESTS, draws, paired, settings, summarize


class ClimateQuoteTests(unittest.TestCase):
    def test_draws(self):
        days = [TICK_START+i*DAY for i in range(21) if (TICK_START//DAY+i+3)%7<5]
        batch = list(draws(days))
        self.assertEqual(len(batch),16)
        self.assertEqual(batch,list(draws(days)))
        self.assertEqual(sum(key.startswith("D3") for key,_ in batch),8)
        self.assertEqual(len({tuple(picks[:21]) for _,picks in batch}),16)
        for _, picks in batch:
            self.assertEqual(len(picks),42)
            for dest, idx in zip(SESSIONS,picks):
                self.assertEqual((dest-days[idx])%(7*DAY),0)

    def test_sensitivity(self):
        self.assertEqual(settings("instant"),dict(pre=0,wire=0,extra=0,cost=1))
        self.assertEqual(settings("stress"),settings("main")|dict(cost=2))
        self.assertEqual(settings("recheck"),settings("main")|dict(extra=150))
        self.assertEqual(settings("slow"),settings("main")|dict(pre=300))
        self.assertEqual(settings("fast"),settings("main")|dict(pre=50))

    def test_equal_weight(self):
        rows = [dict(code=code,sessions=n,scenario=scenario,path=i,balance=995+i,
                     peak_closed=4000 if i>9 else 1500,peak_flat=4000 if i>11 else 1100,
                     dd_pct=i,trades=i+1)
                for n,tests in PATH_TESTS.items() for scenario in tests
                for code in FOCUS for i in range(16)]
        result = summarize(rows)
        self.assertEqual(len(result),25)
        for r in result:
            self.assertEqual((r["flat"],r["negative"],r["positive"]),(1,5,10))
            self.assertEqual((r["median"],r["worst_dd_pct"]),(1002.5,15))
            self.assertEqual((r["touched_4x"],r["flat_4x"],r["finished_4x"]),(6,4,0))
        self.assertTrue(all(r["tied"]==16 for r in paired(rows)))
        rows[0] = rows[1]
        with self.assertRaises(ValueError):
            summarize(rows)
        with self.assertRaises(ValueError):
            paired(rows)


if __name__=="__main__":
    unittest.main()
