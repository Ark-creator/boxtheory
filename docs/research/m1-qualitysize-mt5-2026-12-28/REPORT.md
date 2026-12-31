# Does changing gold position size improve returns?

[Interactive comparison](index.html) · [Rules fixed before testing](PLAN.md) · [Eight criteria](checks.csv) · [Recorded quotes](quotes/QUOTES.md) · [Jump risk](gaps/GAPS.md)

**G15D4Q is the strongest candidate for further drawdown research. Keep the original strategies as benchmarks and keep live trading off.** It passed four of eight tests. In the full standard-cost history, it reduced maximum equity drawdown from 6.12% to 4.38% while giving up $50.06 of profit. At higher costs, it reduced drawdown from 4.92% to 3.50% and gave up $8.15. None of the nine sizing variants improved on its own original strategy’s full-period profit at either cost level.

## What changed

We kept the same signal proposals, hard entry filters, original stops and targets, timing, trailing and portfolio rules. G15D4 is the reference. E02 filters entries in sideways markets. E03 requires confirmation during rapid reversals. All three already reduce size when confirmation is weak, movement is unfavorable or the account is down 4% from peak closed balance.

- **U** reduces the existing risk budget and gross ceiling by 25% for all orders.
- **Q** uses completed M1, M15 and M30 candles and ten-minute direction. It halves the budget and ceiling in adverse conditions or on low scores, cuts each by a quarter on medium scores and leaves the strongest setups at their existing size.
- **R** applies Q and can partly restore an earlier reduction for weak confirmation. It requires a favorable setup and a high score. No restoration overrides a volatility or drawdown reduction.

The [exact formulas](PLAN.md) were set before testing. All figures are hypothetical US dollars after costs unless marked as percentages. Each offline Python replay began with $1,000, modeled leverage of 1:500, one ounce per lot and 0.01-lot increments. The maximum planned trade risk was 3.5%, with 4% combined and daily budgets. At order time total position value could reach four times the smaller of balance and equity. U reduces that ceiling to three times. Gaps can exceed planned loss budgets.

## Full historical comparison

The sample covers 231 archived MT5 XAUUSD-STDc sessions from February 2 to December 22, 2026. Standard spread, adverse movement per fill and round-trip fee per ounce were $0.22, $0.10 and $0.07. Higher-cost assumptions were $0.32, $0.20 and $0.14. Costs affect entry eligibility and order size as well as net profit.

| Strategy | Standard trades | Median lots | Standard net | Max drawdown | Higher-cost net | Max drawdown at higher costs |
|---|---:|---:|---:|---:|---:|---:|
| G15D4 | 371 | 0.57 | +310.32 | 6.12% | +243.20 | 4.92% |
| G15D4U | 378 | 0.41 | +222.96 | 5.76% | +113.90 | 6.50% |
| G15D4Q | 378 | 0.29 | +260.25 | 4.38% | +235.04 | 3.50% |
| G15D4R | 376 | 0.29 | +267.39 | 4.34% | +222.20 | 3.98% |
| E02 | 338 | 0.60 | +356.48 | 4.95% | +199.85 | 5.20% |
| E02U | 353 | 0.40 | +187.79 | 5.72% | +135.63 | 6.90% |
| E02Q | 350 | 0.29 | +240.43 | 4.44% | +188.64 | 3.67% |
| E02R | 352 | 0.29 | +231.87 | 4.45% | +175.82 | 3.96% |
| E03 | 363 | 0.59 | +336.38 | 6.12% | +216.95 | 5.26% |
| E03U | 373 | 0.41 | +252.03 | 5.73% | +124.91 | 6.29% |
| E03Q | 370 | 0.28 | +206.42 | 5.72% | +203.10 | 3.52% |
| E03R | 370 | 0.28 | +233.25 | 4.99% | +193.31 | 3.97% |

G15D4Q made 124 buys and 254 sells, averaging 1.64 trades per session. The maximum simultaneous open count was three. Median gross exposure fell from 1.98× to 0.99×. Its full-period profit and drawdown were both lower than G15D4’s at all ten tested spreads within two cents of the two original cost assumptions.

On a fresh July start, G15D4Q earned $44.45 at standard costs and $34.80 at higher costs versus $65.54 and $3.73 for G15D4. In the earlier 80-session 2025 sample, G15D4Q lost $9.84 at standard costs and earned $1.34 at higher costs.

[Historical accounts](history.csv) · [All trades](trades.csv) · [Trailing stops](stops.csv) · [Spread sensitivity](spread.csv)

## Did the score identify better trades?

In the standard-cost history, G15D4Q and G15D4 shared 365 trades. Changing quantity on those trades cost $53.83. Thirteen additional fills and six missing fills offset $3.77 of that loss. The sizing rules changed balances, available risk and later trade eligibility.

To isolate the quality score, we also held the original strategy’s fills and account state fixed. We scaled the original quantities by Q’s relative multipliers and compared that with a uniform multiplier giving the same sum of planned initial dollar risk. This calculation allows fractional quantities and excludes feedback from changed balances. It measures allocation on the original trades only.

| G15D4 trades | Q net on fixed trades | Uniform net at equal planned risk | Advantage of Q |
|---|---:|---:|---:|
| Full history, standard | +221.58 | +221.12 | +0.46 |
| Full history, higher costs | +220.23 | +160.57 | +59.66 |
| July restart, standard | +28.74 | +47.01 | −18.27 |
| July restart, higher costs | +11.24 | +2.45 | +8.79 |

The standard-cost score barely distinguished full-period winners. Per $100 of summed planned risk, G15D4 trades that Q would leave unchanged earned $23.52 and those it would halve earned $23.27. In the July restart the unchanged group lost $3.26 per $100 and the halved group earned $25.96. Higher costs changed the qualifying trades and this ranking.

[Actual changes](effects.csv) · [Fixed trades at equal risk](frozen.csv) · [Quality groups](quality.csv)

## Shorter historical periods

Of 84 overlapping 42-session restarts, G15D4Q made money at both cost levels in 43, compared with 35 for G15D4 and 45 for G15D4R. G15D4Q’s median profit was $7.00 at standard costs and $8.44 at higher costs. G15D4 earned a median $14.05 and lost a median $1.77 respectively.

Adjacent windows share 41 sessions. Only two of the 84 fit back to back without overlap. G15D4Q earned $52.71 at standard costs in the first and lost $29.42 in the second. The corresponding higher-cost results were +$9.82 and −$9.43.

[Rolling summary](window-summary.csv) · [All 2,016 restarts](windows.csv) · [Direct comparisons](comparisons.csv)

## Simulated gold prices over 42 sessions

**E03Q led with 503 of 1,152 paths profitable at both costs (43.7%).** E03 had 480 and the uniform E03U had 472. E03Q gained 69 paths and lost 46 against E03. It had a positive median at both costs, but that was just $0.69 at standard costs. E03 and E03Q each had 196 paths with positive net in both 21-session halves under both costs.

Each batch uses 32 draws of five-session blocks and 16 pairs of nonoverlapping 21-session blocks from July onward. Each draw yields 12 related conditions, including trends, whipsaws, ranges, jumps and reversals. The primary test used 576 new price paths. The second batch repeated the preceding entry study’s 576 primary paths. We matched all 3,456 original accounts in that batch. Both batches reuse historical price moves. The counts describe this test design and cannot establish future probabilities.

| Strategy | New / 576 | Repeat / 576 | Total / 1,152 | Both halves / 1,152 | Median net, standard / higher | Worst drawdown |
|---|---:|---:|---:|---:|---:|---:|
| G15D4 | 230 | 234 | 464 | 191 | −1.46 / +1.25 | 8.80% |
| G15D4U | 227 | 237 | 464 | 191 | −1.68 / +0.62 | 8.08% |
| G15D4Q | 239 | 237 | 476 | 185 | −1.05 / +1.70 | 8.33% |
| G15D4R | 232 | 234 | 466 | 183 | −1.21 / +1.67 | 8.70% |
| E02 | 239 | 236 | 475 | 194 | −1.00 / +1.46 | 9.57% |
| E02U | 228 | 239 | 467 | 205 | −1.24 / +0.61 | 8.16% |
| E02Q | 236 | 241 | 477 | 194 | −0.38 / +1.56 | 8.83% |
| E02R | 233 | 234 | 467 | 192 | −0.98 / +1.59 | 9.18% |
| E03 | 240 | 240 | 480 | 196 | ≈0.00 / +2.09 | 8.60% |
| E03U | 234 | 238 | 472 | 193 | −1.21 / +1.51 | 8.15% |
| E03Q | 247 | 256 | 503 | 196 | +0.69 / +2.98 | 8.63% |
| E03R | 245 | 251 | 496 | 199 | +0.24 / +2.69 | 8.98% |

E03Q improved net versus E03 on 638 standard-cost paths. On 403 of those it reduced a loss. Only 235 both earned a profit and beat E03. Downward pressure improved from 36 to 45 profitable paths out of 96. Quiet ranges fell from 29 to 26. In random-direction markets E03Q earned money at both costs in only 21 of 96.

E03Q passed three checks. It missed the primary requirement of more successes in each of the two block designs. On the new long-block paths it trailed E03 by one, 65 to 66. Across both batches, 22 of its 23 additional successes came from short blocks. G15D4Q improved on G15D4 in all four batch and block combinations. It passed the drawdown, jump, rolling median and paired success checks. It missed the full-history profit, July restart, quote profitability and all-condition checks.

**The $4,000 goal remains unsupported.** The highest balance with no positions open in any of these 42-session simulations was $1,263.91. The corresponding historical restart high was $1,085.89. The highest 231-session standard-cost net was $356.48 from the original E02.

[Combined results](stability.csv) · [Market conditions](conditions.csv) · [Related samples](draw-groups.csv) · [New accounts](results.csv) · [Repeated accounts](previous-results.csv)

## Recorded prices and gap risk

We replayed 6,416,280 observed bid and ask quotes from 15 sessions between December 4 and 24. One fixed timing and 64 variable schedules per cost level generated 1,560 accounts. All lost money. The schedules reuse the same dates. The recorded period overlaps the candle sample.

For G15D4, the standard-cost median loss under variable delays was $13.91. The uniform cut reduced it to $10.31, while Q lost $17.12. Among these trades, Q kept some of the largest losing positions at their original size. At higher costs its median loss was $13.29 versus $13.94 with the uniform cut. The recorded spreads and different timing highlight execution sensitivity. The [MetaTrader testing guide](https://www.metatrader5.com/en/terminal/help/algotrading/testing) explains how prices can change during order processing. The [NFA guidance on hypothetical trading](https://www.nfa.futures.org/rulebooksql/rules.aspx?RuleID=9025&Section=9) describes the limits of modeling liquidity and slippage.

A separate immediate 2% adverse price jump cost up to 8.07% of G15D4Q equity, 8.06% for G15D4 and 6.04% for G15D4U. Q lowered typical exposure and retained the 4× maximum. U reduced that maximum. These shocks test outstanding positions at each exposed minute without assuming a fill at a skipped stop. They cannot establish the largest possible live loss.

## Decision and verification

Retain G15D4Q and E03Q for research, with G15D4 and E03 as controls. No variant passed all eight criteria. Leave the locked comparison of G15D4, J18, J12D1 and K03 unchanged. No eligible new demo sessions were available on December 28. The next useful evidence is the first 21 and 42 fresh demo sessions. No broker account was accessed and no trades were placed.

Verification covered 96 historical accounts, 2,016 rolling accounts, 27,648 price-path accounts, 240 spread checks and 1,560 recorded-quote accounts. All 184,176 independent sizing checks matched. Removing later prices preserved earlier decisions, fills and trailing changes. All 476 M1 automated tests passed.

The package contains the dashboard, reports and tables. To reproduce the study in the original workspace with the private archives, use the scripts in `scripts/research` beginning with `m1_qualitysize_`. Run `history`, `markets`, `quotes` and `gaps`, followed by `spread`, `effects`, `verify`, `recheck`, `stability`, `pairs` and `view`. Raw private price archives are excluded.
