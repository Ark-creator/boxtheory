"""Checks for simulated MT5 bid/ask paths independent of private broker files."""
import sys
import unittest
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_scenarios_quotes import (Account, PaceBook, DispatchBook, SESSIONS, Tape,
                                  DAY, build, draws, label)
from m1_history_extension import DTYPE

QUOTE = [("time_msc","i8"),("bid","f8"),("ask","f8")]


class ScenarioTests(unittest.TestCase):
    def test_account(self):
        self.assertIs(Account.step,PaceBook.step)
        self.assertIs(Account.select,DispatchBook.select)
        self.assertLess(Account.__mro__.index(PaceBook),Account.__mro__.index(DispatchBook))

    def test_dates(self):
        days = [label("2026-12-04")+i*DAY for i in range(21)
                if (label("2026-12-04")//DAY+i+3)%7 < 5]
        pairs = list(draws(days))
        self.assertEqual(len(pairs),24)
        self.assertEqual(pairs,list(draws(days)))
        self.assertEqual(len(set(tuple(x) for _,x in pairs)),24)
        for _,indices in pairs:
            self.assertEqual(len(indices),42)
            for d,i in zip(SESSIONS,indices):
                self.assertEqual((days[i]-d)%(7*DAY),0)

    def test_tape(self):
        quotes = np.array([(1,34.32,34.52),(300,34.31,34.53)],dtype=QUOTE)
        tape = Tape([(quotes,0,0.),(quotes,DAY,-3.52)])
        np.testing.assert_array_equal(tape[2:4]["time_msc"],[DAY*1000+1,DAY*1000+300])
        np.testing.assert_array_equal(tape[2:4]["bid"],[30.8,30.79])
        np.testing.assert_array_equal(tape[2:4]["ask"],[31.,31.01])
        with self.assertRaises(ValueError):
            tape[1:3]

    def test_reanchor(self):
        m = np.zeros(3,dtype=DTYPE)
        m["time"] = np.arange(3)*DAY + 3600
        for key in ("open","high","low","close"):
            m[key] = [25.,27.50,30.25]
        quotes = [np.array([((DAY+3600)*1000+72,27.50,27.71)],dtype=QUOTE)]
        bars, clock = build(m,quotes,[DAY],[0,0],[3*DAY,4*DAY],3*DAY)
        np.testing.assert_array_equal(bars["M1"]["open"],[32.75,35.25])
        np.testing.assert_array_equal(clock.tape[1:2]["bid"],[35.25])
        np.testing.assert_array_equal(clock.tape[1:2]["ask"],[35.46])
        np.testing.assert_array_equal(m["open"],[25.,27.50,30.25])


if __name__=="__main__":
    unittest.main()
