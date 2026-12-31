# Directional gold trading over 42 simulated sessions

**Split, the primary experiment, lost a median $7.97 at standard costs and $3.08 at higher costs.** It gained money in 179 of 576 paths at both costs, compared with 322 for E03Q. The largest balance with all positions closed was $1,282.78 for EGuard. No account reached $4,000 or triggered a stop-out.

Bear and BuyRisk were the only variants to increase the number of profitable paths, keep both medians positive and reduce worst equity drawdown versus E03Q. Each improved the count in only one sampling design. Bear scored 215 versus 216 in the short blocks and 120 versus 106 in the long blocks. BuyRisk scored 227 and 102 respectively. The median paired gain for Bear was $1.73 under standard costs and $0.78 under higher costs. Even Bear turned a profit at both costs in only 12 of 48 quiet ranges.

## Same prices for every account

Profitable paths had positive net under both cost assumptions. The halves column requires a gain in each consecutive 21-session half under both costs, carrying the balance forward. Median net shows standard / higher costs in USD. Buy and sell counts and active days are standard-cost medians. Worst equity drawdown covers both costs.

The final two columns compare each account with E03Q on the same paths. Ahead requires higher net at both costs. Joint also requires lower drawdown under each cost assumption. A smaller loss can count as an improvement.

| Account | Profitable | Both halves | Median net | Worst drawdown | Buys / sells | Active days | Ahead | Joint |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| E03Q | 322 | 140 | +8.64 / +8.52 | 8.20% | 17 / 34 | 23 | — | — |
| EGuard | 297 | 125 | +7.25 / +5.90 | 9.27% | 17 / 34 | 23 | 163 | 32 |
| BuyOnly | 273 | 141 | +0.75 / +1.10 | 6.64% | 26 / 0 | 15 | 180 | 176 |
| SellOnly | 299 | 99 | +4.80 / +5.03 | 6.75% | 0 / 36 | 18 | 206 | 136 |
| Reversal | 240 | 91 | −1.50 / +2.37 | 8.62% | 56 / 33 | 38 | 126 | 55 |
| Retest | 161 | 35 | −12.62 / −5.39 | 9.53% | 16 / 34 | 28 | 68 | 18 |
| Trend | 237 | 75 | −0.08 / −0.48 | 8.62% | 17 / 31 | 24 | 140 | 36 |
| BuyMix | 135 | 36 | −21.65 / −10.76 | 10.21% | 80 / 28 | 40 | 70 | 13 |
| AddBuys | 162 | 41 | −14.17 / −6.70 | 11.35% | 92 / 27 | 40 | 79 | 9 |
| Bear | 335 | 159 | +10.34 / +9.45 | 7.76% | 18 / 20 | 20 | 270 | 137 |
| EntryPair | 155 | 50 | −18.40 / −9.07 | 10.59% | 82 / 21 | 39 | 80 | 13 |
| BuyEarly | 320 | 138 | +7.73 / +7.85 | 8.23% | 17 / 34 | 23 | 216 | 119 |
| BuyLate | 317 | 137 | +8.27 / +8.09 | 8.20% | 17 / 34 | 23 | 135 | 64 |
| SellEarly | 287 | 120 | +4.48 / +5.06 | 9.25% | 18 / 34 | 23 | 124 | 99 |
| SellLate | 313 | 128 | +8.09 / +7.51 | 8.20% | 17 / 34 | 23 | 202 | 49 |
| TrailPair | 312 | 132 | +7.75 / +8.11 | 8.23% | 17 / 34 | 23 | 226 | 85 |
| BuyRisk | 329 | 124 | +8.24 / +7.32 | 7.74% | 17 / 34 | 23 | 243 | 201 |
| SellRisk | 316 | 137 | +6.70 / +6.88 | 7.85% | 18 / 34 | 23 | 168 | 166 |
| RiskPair | 319 | 127 | +6.31 / +5.20 | 7.81% | 18 / 34 | 23 | 163 | 163 |
| Split | 179 | 41 | −7.97 / −3.08 | 7.36% | 86 / 21 | 39 | 75 | 53 |

All standard-cost replays traded. At higher costs 16 accounts made no trades. BuyOnly and Bear each had two inactive paths. E03Q, EGuard, SellOnly, Trend, all five trailing-stop variants and all three risk variants each had one. Inactive paths stayed in the sample with zero net.

## Buy and sell contributions

At standard costs the median buy and sell contributions were −$1.15 and +$7.80 for E03Q, −$0.43 and +$8.86 for Bear, and −$11.97 and +$3.39 for Split. The separate medians need not sum to the median total. Trading one side alone also changes which orders can fill and how much capital remains for each trade.

## Sample and checks

- Every account began at $1,000 with 1:500 margin. New orders were permitted from 09:00 to 11:59 and 15:00 to 18:59 broker time. Open positions remained under management through the break. At standard costs the spread was $0.22 per ounce, slippage $0.10 per fill and fees $0.07 per round trip. At higher costs these increased to $0.32, $0.20 and $0.14. Each cost setting reran the entry and sizing rules.
- Each of 48 new sequences produced 12 related price paths, covering trends, reversals, ranges, volatility shifts and jumps. We drew 32 sequences in five-session blocks trimmed to 42 sessions. Another 16 used disjoint pairs of 21-session blocks from July onward. These sequences reuse 230 archived trading days. The resulting counts cannot establish the probability of future profits.
- All 576 price fingerprints were unique. We excluded earlier sequences and fingerprints including both U04 selection studies. For longer blocks we shifted the pre-July hourly, four-hour and daily warmup timestamps forward 25 weeks while retaining weekdays and prices. Every path had 600 eligible minutes in each of 42 sessions before applying the midday break.
- On the first draw of each design in all 12 conditions, 96 control replays matched the prior E03Q and EGuard implementations. In 960 replays, removing the last 21 sessions left the first-half trades and balances unchanged. Buy and sell P&L reconciled to the account total.

[Price fingerprints and source dates](prices.csv) · [23,040 account replays](results.csv) · [Combined totals and 12 conditions](summary.csv)
