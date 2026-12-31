# Why W6 lost money on the older gold sample

**W6 earned less on shared trades, missed four winners during extreme moves and lost money on extra pullbacks.** Its tighter spread check helped in the older replay.

The same $1,000 simulated account at 1:500 ran independently on 80 eligible broker sessions from August 25 through December 31, 2025 and 231 from February 2 through December 22, 2026. The older archive excludes damaged sessions and their next two sessions. All results below include modeled costs. These histories differ in length and market conditions.

| Account | 2025 net | 2025 drawdown | 2026 net | 2026 drawdown |
|---|---:|---:|---:|---:|
| S06 | +$158.50 | 9.89% | +$1,038.45 | 13.55% |
| P12 | +$159.43 | 9.61% | +$1,086.46 | 11.36% |
| W6 | −$41.43 | 14.89% | +$876.18 | 7.93% |

## Where the difference came from

W6 trailed S06 by $199.93 in 2025. The 72 shared trades had identical sides, entry times and prices, stops, targets and final exits. Different lot sizes contributed −$66.82, including the effects of earlier outcomes on balance and risk. Taking partial profits contributed −$31.30 on those trades. The 33 S06 trades absent from W6 earned $60.95. W6’s 16 extra trades lost $40.86. [Matched trades and reasons for omissions](matched.csv) also reconciles P12 and both 2026 comparisons.

Five missing extreme signals earned S06 $76.15 combined, with four winners. On S06’s three best 2025 days it made $201.98 while W6 earned $26.96. Replaying without those days left S06 at −$26.34 and P12 at −$30.13. In 2026 all three accounts retained over $630 profit after omitting their own three best days. [Concentration checks](concentration.csv)

W6 shorts lost $64.99 on 42 trades in 2025 and earned $709.40 on 203 in 2026. Its added EMA25 pullbacks won 3/9 for −$40.59 and 9/16 for +$176.89, respectively. The best three 2026 pullbacks made $126.91. These are small samples. [Trade mix](mix.csv) uses 1 for buys and −1 for sells.

## Replaying one change at a time

| W6 change | 2025 net | 2026 net |
|---|---:|---:|
| Omit EMA25 additions | +$0.42 | +$637.09 |
| Hold full size to the original exit | −$6.40 | +$1,170.24 |
| Permit extreme signals at half risk | −$3.02 | +$877.32 |
| Remove the extra spread-to-ATR check | −$57.62 | +$861.10 |
| Remove both extra spread and price drift checks | −$57.62 | +$818.18 |

At a $0.22 spread, W6’s 18% spread limit requires ATR14 of about $1.22 or higher. The 18 S06 trades blocked by that check in 2025 had median ATR of $0.99 and lost $18.54. W6 took 19 partial exits that year. Five helped and 14 hurt. Holding those exact lots to their final exits would have improved profit by $21.36 before subsequent account changes. Each replay above re-sizes and re-evaluates eligibility from scratch. The effects overlap.

Base costs total $0.49 per ounce including $0.10 adverse movement per fill and $0.07 round-trip fee. In 2025 the smallest W6 ticket cost $0.11 and the median cost $0.84. With spread at $0.32 and both slippage and fees doubled, all three 2025 accounts lost money. W6 lost $135.30. [Portfolio checks](portfolios.csv) include costs already deducted from net.

These are historical explanations only. Candle tests cannot assess E3 quote refresh timing. No settings were selected here. Reproduce with `scripts/research/m1_robust_diagnosis.py` and the existing private archives.
