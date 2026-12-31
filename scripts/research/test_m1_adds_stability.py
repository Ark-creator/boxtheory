"""Offline replay and hand-constructed return paths for the stability diagnostic."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import m1_adds_stability as study


class StabilityTests(unittest.TestCase):
    def test_blocks_share_dates_and_truncate_at_original_length(self):
        returns = np.arange(28).reshape(7, 4) / 1000
        starts = np.array([[0, 2], [2, 0], [1, 1]])
        nets = study.resample(returns, starts)
        for result, order in zip(nets, ([0, 1, 2, 3, 4, 2, 3], [2, 3, 4, 5, 6, 0, 1],
                                        [1, 2, 3, 4, 5, 1, 2])):
            np.testing.assert_allclose(result, study.compound(returns[order]))
        np.testing.assert_allclose(study.metrics(nets)[:, 4], nets[:, 0] - nets[:, 1])

    def test_zero_and_exact_block_multiple(self):
        returns = np.zeros((10, 4))
        starts = np.array([[0, 5]])
        np.testing.assert_array_equal(study.resample(returns, starts), np.zeros((1, 4)))
        returns[-1] = [.10, -.10, .20, -.20]
        np.testing.assert_allclose(study.resample(returns, starts), [[100, -100, 200, -200]])

    @unittest.skipUnless(study.CACHE.exists(), "Private MT5 calendar unavailable")
    def test_archive_reconciliation_and_concentration(self):
        dates, pnl, r = study.paths()
        self.assertEqual(len(dates), 231)
        np.testing.assert_array_equal((pnl == 0).sum(axis=0), [89] * 4)
        np.testing.assert_allclose(study.compound(r), [323.8433, 251.9997, 189.5576, 243.7095])
        monthly, *groups = study.months(dates, pnl, r)
        self.assertEqual(sum(row["sessions"] for row in monthly), 231)
        rows = study.concentration(dates, pnl, r, *groups)
        pair = next(row for row in rows if row["outcome"] == "L21-E06")
        self.assertEqual((pair["positive_months"], pair["negative_months"]), (4, 6))
        self.assertEqual({pair["best_day"], pair["second_best_day"]}, {"2026-03-18", "2026-03-19"})
        self.assertAlmostEqual(pair["without_top_2_net_usd"], 2.08161, places=5)


if __name__ == "__main__":
    unittest.main()
