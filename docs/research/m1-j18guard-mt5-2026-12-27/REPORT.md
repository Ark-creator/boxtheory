# Should the gold scalper filter more entries?

**Keep J18 as the historical benchmark. K03’s direction filter missed profitable reversals, and the separate cost filter reduced some losses without establishing a reliable profit. None of the four frozen strategies is ready for real money.**

[Interactive comparison](index.html) · [Selection plan](PLAN.md) · [Bid and ask replay](quotes/QUOTES.md) · [Adverse gaps](gaps/GAPS.md) · [Prospective demo check](FORWARD.md)

## What changed

J18 retained its original long and short setups, exposure controls, initial stop, target and one-hour expiry. It uses a fixed stop for strong directional movement and permits trailing after 1.75 initial risk distances in other conditions. The twelve new variants varied how much to reduce exposure when trading costs were high, how to treat signals opposing an entry, and whether to cut exposure after a 4% equity decline relative to peak closed balance.

K03 ranked first on the older MT5 data. We froze its rules before the later comparisons.

- **Cost filter.** Skip when the last 14 completed minutes’ average true range is below 1.5 times estimated round-trip cost. From 1.5 to below 2 times cost, halve the ticket risk budget and the combined position limit.
- **Direction filter.** Skip if at least two signals oppose a trade. Check the last ten M1 returns, the twenty immediately before them and the last complete M5 candle. Each return block counts if opposing progress reaches 20% of total absolute movement. The candle counts if its body points against the order.
- **Sizing.** K03 retained J18’s loss-based sizing with no extra 4% drawdown reduction. For all four accounts we used $1,000 initial balance, 1:500 modeled leverage, 3.5% maximum planned ticket risk, 4% combined and daily budgets and at most four times the smaller of equity and balance in total position value at submission.

We ranked variants on 80 eligible sessions from August–December 2025 and 106 from February–June 2026. K03 earned money at both cost levels in six of nine non-overlapping development blocks. Over the 2025 period K03 earned $7.30 at standard costs and lost $6.45 at higher costs. From February through June it earned $508.42 at standard costs, ahead of J18’s $370.64. Earlier research had already examined these archives. New parameters and simulated prices cannot provide new observations of the market.

[All 12 variants](selection.csv) · [Development periods](development.csv) · [Evaluation checks](checks.csv)

## The early improvement faded

The following comparison uses 231 eligible sessions from February 2 through December 22, 2026. Each July restart covers the last 125 sessions from an independent $1,000 balance. All profit figures are simulated net USD. Drawdown measures the largest percentage decline in equity from a preceding peak.

| Strategy | Net | Max drawdown | July restart | Higher-cost net | Higher-cost drawdown | Higher-cost July restart |
|---|---:|---:|---:|---:|---:|---:|
| Capped U04 | +$615.55 | 8.37% | +$164.91 | +$361.65 | 9.55% | +$41.20 |
| G15D4 | +$310.32 | 6.12% | +$65.54 | +$243.20 | 4.92% | +$3.73 |
| **J18** | **+$621.94** | **7.03%** | **+$189.77** | **+$400.49** | **9.46%** | **+$67.16** |
| K03 | +$550.09 | 8.85% | +$20.51 | +$369.99 | 12.06% | −$33.11 |

K03 earned $71.85 less than J18 at standard costs and its drawdown increased by 1.83 percentage points, calculated from unrounded results. It traded 237 times across 118 active sessions, with 61 buys and 176 sells. Sells provided $500.37 of net profit. March alone contributed $248.54.

On the July restart the two strategies shared 130 entries. K03 made $4.19 more on those trades due to different position sizes. The 54 trades unique to J18 made $152.48 and the 17 trades unique to K03 lost $20.97. The gross limit reduced 232 of K03’s 237 fills in the full standard-cost replay. Portfolio history can alter later order eligibility and sizing.

The independent gap stress test estimated that an adverse 2% jump could erase 8.09% of K03 equity and 8.10% of J18 equity at their most exposed points. This small difference offers little extra protection. Planned ticket limits and stop prices cannot cap actual losses when quotes jump.

[Historical accounts](history.csv) · [Trades](trades.csv) · [Stop changes](stops.csv) · [Contributions](contributions.csv) · [Matched entries](matched.csv) · [Gap details](gaps/GAPS.md)

## Did the improvement last for 42 sessions?

Each of the 84 starts below uses an independent balance and the next 42 eligible sessions from July onward. Neighboring windows share 41 days. Only two windows fit without overlap, and each strategy was profitable in just one of the two at either cost level.

| Strategy | Positive at standard costs | Median net | Positive at higher costs | Higher-cost median |
|---|---:|---:|---:|---:|
| Capped U04 | 66/84 | +$21.43 | 40/84 | −$8.25 |
| G15D4 | 43/84 | +$14.05 | 40/84 | −$1.77 |
| J18 | 71/84 | +$23.36 | 37/84 | −$9.01 |
| K03 | 24/84 | −$16.00 | 12/84 | −$33.26 |

K03 finished both 21-session halves positive in 7 of 84 standard-cost windows. J18 did so in 53. At higher costs those counts fell to 5 and 29. The comparison gives no support for a dependable short-period return.

[Window summary](window-summary.csv) · [Starting dates and results](windows.csv)

## Recorded MT5 prices

The latest verified XAUUSD-STDc archive contains 6,416,280 bid and ask updates from 15 sessions on December 4–24. Parts of this period overlap the candle history. At standard costs and main timing J18 lost $9.62 and K03 lost $27.91, each in 17 trades. On December 23 K03 skipped a buy that earned J18 $14.96 and later entered a sell that lost $3.52. The other 16 shared entries added $0.19 for K03 relative to J18.

K03 lost in all 134 timing and cost tests of this sequence and all 24 resampled accounts. All four strategies lost under every one of the 64 variable schedules at both cost levels. The 12 resampled paths reused the same 15 days. These tests show sensitivity to execution, with no basis for a future win probability.

[Quote comparison and method](quotes/QUOTES.md) · [Entry decisions](quotes/decisions.csv) · [Recorded fills](quotes/trades.csv)

## Different price paths gave different answers

We generated 384 paths from 32 draws of five-session blocks over the 2026 sample, each transformed into 12 conditions. We also generated 192 paths using 16 separate pairs of 21-session blocks from July onward. Both the block size and the source period changed. Every strategy encountered the same prices and costs in each comparison.

| Strategy | Five-session blocks, positive | Median net | Higher-cost median | 21-session blocks, positive | Median net | Higher-cost median |
|---|---:|---:|---:|---:|---:|---:|
| Capped U04 | 176/384 | −$7.09 | −$19.53 | 93/192 | −$2.57 | −$19.20 |
| G15D4 | 188/384 | −$0.81 | +$1.50 | 93/192 | −$1.55 | −$2.40 |
| J18 | 171/384 | −$10.37 | −$20.27 | 80/192 | −$8.60 | −$26.79 |
| K03 | 194/384 | +$0.19 | −$1.99 | 55/192 | −$17.67 | −$16.95 |

At standard cost K03 improved both profit and drawdown over J18 in 217 of the first 384 paths and only 68 of the second 192. Four of 12 conditions gave K03 positive median net at both cost levels in the first group. None did in the second group. K03’s worst simulated drawdown was 14.19% at standard costs. The simulations include individual ticket losses above 4%.

None of the four strategies reached a $4,000 flat balance in the 4,608 synthetic accounts. The scenarios have equal weights chosen for comparison. Their frequencies cannot establish odds of doubling or quadrupling capital.

[Condition breakdown](summary.csv) · [Coverage](coverage.csv) · [Paired accounts](results.csv) · [Sample dates](prices.csv)

## What to keep from the experiment

After the fixed comparison we removed one filter at a time and repeated the same prices. These two checks help explain the results and remain outside the frozen four-strategy comparison.

At standard costs the cost filter alone reproduced J18’s net, drawdown and trade count for the complete 2026 period, the July restart, every rolling window, the main quote replay and all 64 variable schedules. The direction filter alone reproduced K03 in the same comparisons. The cost filter made a difference when expenses rose.

| Higher costs | Full net | Max drawdown | July restart | Rolling median | Quote net | Variable median |
|---|---:|---:|---:|---:|---:|---:|
| J18 | +$400.49 | 9.46% | +$67.16 | −$9.01 | −$14.62 | −$17.16 |
| Cost filter only | +$367.38 | 8.30% | +$46.13 | −$1.03 | −$9.83 | −$12.85 |
| Direction filter only | +$388.37 | 12.92% | −$47.30 | −$44.03 | −$32.72 | −$33.09 |
| K03 with both | +$369.99 | 12.06% | −$33.11 | −$33.26 | −$28.47 | −$31.14 |

The cost filter alone cut higher-cost historical drawdown by 1.16 percentage points while sacrificing $33.10 of net profit, calculated on unrounded balances. It reduced the median loss on longer simulated paths at higher costs from $26.79 to $9.49. It still lost in every variable-delay replay. This is a possible risk control for future research. The direction veto should stay out of J18.

[Isolated filters](diagnostic-summary.csv) · [Replays](diagnostic-history.csv) · [Paired simulations](diagnostic-results.csv)

## Next evidence and verification

K03 met 2 of the 10 planned checks, development eligibility and the isolated 2% gap threshold. **Keep J18 and G15D4 as benchmarks. Leave live execution off.** The [offline comparison](FORWARD.md) locks J18, capped U04, G15D4 and K03 for the first 21 and 42 complete demo sessions beginning no earlier than December 28. There were zero eligible sessions at the time of this report. The checker runs on demand. It does not collect quotes or send orders.

The Python candle replay uses a one-ounce lot with increments of 0.01 lot. Standard costs per ounce are $0.22 spread, $0.10 adverse movement per fill and $0.07 round trip fee. Higher costs use $0.32, $0.20 and $0.14. Recorded bid and ask replace the fixed spread in the quote replay. The main timing allows 150 ms for the price check and 250 ms transit. Candle extremes approximate intraminute execution. [MetaTrader’s testing guide](https://www.metatrader5.com/en/terminal/help/algotrading/testing) explains tick and delay simulation. [The testing report guide](https://www.metatrader5.com/en/terminal/help/algotrading/testing_report) defines relative equity drawdown.

All 428 M1 research tests passed. Checks covered order sizing, stop changes, early decisions with future data removed, trade cash flows, reference results and the saved selection. The project scripts use the prefix `scripts/research/m1_j18guard_`. Run `fit.py`, then `history.py`, `markets.py`, `quotes.py`, `gaps.py`, `diagnostic.py`, `verify.py` and `view.py` with that prefix and the original private archives. Use `forward.py --replay` for eligible saved demo data. The results package includes the settings lock and excludes private price archives and trading executables.
