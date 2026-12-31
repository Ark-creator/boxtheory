# Round 19 · Opening a new trade while another is open

**The tester now allows simultaneous buys and sells.** The default SwingOverlap experiment used all four slots and lost $36.12. Covered had the best full-period net among the tested policies, but its original signals never produced an opposing entry in that sample.

[Experiment rules](PLAN.md) · [All 96 scenarios](comparison.csv) · [Entry decisions](decisions.csv) · [Individual trades](trades.csv) · [Detailed results](results.json)

## What previously blocked entries

The original tester rejected opposite positions outright. Each existing trade also needed at least 0.25 times its initial risk in open gain before adding, and new entries were three minutes apart. Only 23 of 538 Round 19 signals arrived during an open position at 3R, all in the same direction. Fourteen hit the spacing rule first, six failed the open-gain test, two failed price checks and one entered. Four of the 14 would also have failed price checks.

The main signal is selective. Quiet markets require a confirmed rejection from the 100- or 200-period average with higher-timeframe trend support. In faster markets the strategy looks for a failed breakout after 14:00 with completed M15 and M30 confirmation. Removing the opposing-position restriction cannot create a missing signal.

## 231-session replay

Broker gold M1, February 2 through December 22, 2026. Each run starts with $1,000 equivalent, 1:500 leverage, four total slots and 0.50% planned risk per ticket. The primary table uses the 3R target cap, shortened near obstacles. Overlapping entries count trades opened while at least one position is active. The opposite column counts any new ticket with at least one active opposing ticket. Each entry counts once.

| Policy | Trades | Overlapping | Opposite | Peak open | Net | Max equity drawdown | Wider spread | Doubled fees and slippage |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Classic | 311 | 1 | 0 | 2 | +$82.54 | 14.37% | −$17.04 | −$14.96 |
| Independent | 324 | 17 | 0 | 3 | +$138.04 | 12.45% | +$20.52 | +$28.94 |
| Covered | 320 | 11 | 0 | 2 | +$146.84 | 11.28% | +$28.41 | +$38.49 |
| SwingOverlap | 451 | 191 | 179 | 4 | −$36.12 | 18.02% | −$102.89 | −$151.09 |

Independent and Covered accept regular signals in either direction. In the LocalRange15 test each opened eight opposite trades, and in Study9 each opened six. Neither additional signal model was profitable on the full base-cost history. SwingOverlap adds an opposite two-candle reversal when there is no regular setup. It counts 170 such entries and nine regular entries that encountered an opposing ticket on the changed trade path. The 179 opposite entries together lost $162.39.

An example occurred February 5. A buy opened at 17:30 broker time. A confirmed sell opened at 17:41 and closed for +$8.75 at 17:44. The buy remained open until 17:46 and lost $5.06. The two trades netted +$3.69. The full replay includes the unsuccessful sequences too.

With the 2R cap, net results were +$65.25 Classic, +$100.12 Independent, +$108.42 Covered and −$36.15 SwingOverlap.

## Where the Covered improvement came from

Matching entries by minute to Classic, the ten additional overlapping trades together lost $0.98. Four new trades begun while flat added $31.82. Five Classic losses were absent, adding $24.95 to the difference. Changes in lot sizes on the 306 shared trades added $8.52. Together these changes explain the $64.30 improvement before rounding individual components. Daily limits, spacing and equity-based sizing make the effect of one altered entry persist.

These dates have been used in earlier research. The Covered result includes $117.05 from November alone. Restarting the account separately, it lost $42.81 in February–June, $7.84 on the earlier January window, and $47.11 on the July–August alternate feed. Eight days of recorded quotes produced only five trades for +$2.85. A one-second entry delay produced three for −$5.98. These checks overlap and should not be added. The results do not establish reliable profitability.

## How to read the files

The comparison uses one ounce per lot with a $0.22 spread per ounce, $0.10 adverse execution per side and $0.07 round-trip fee. The wide case uses $0.32 spread. Recorded quotes use observed spreads and the other feed uses a $0.37 proxy. The eight-opening cutoff, three losing exits, stop, target, price checks and 30-minute limit remain. All tickets consume margin. Mixed positions are marked together at the same bid and ask. For M1, drawdown uses a conservative range over both possible orders of the extremes and counts ambiguous exits as stops. Bar data cannot establish the actual quote sequence.

The CSV ledgers cover Round 19 at base costs and both target caps. The first failing guard is in `decision` and price eligibility is in `price_test`. Flat minutes without a regular setup or applicable opposite signal are excluded. In the scenario IDs, `9` means Study9 and `swing` means SwingOverlap. Run `python -B scripts/research/m1_overlap.py` with the local archived data to reproduce these Python simulations. No native MT5 backtest or deployment took place.
