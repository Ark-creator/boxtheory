# Gold M1 | Stopping earlier after a profitable session

**Keep the strategies in offline testing.** The clearest improvement came from ending entries earlier on profitable days under a 6× exposure limit. In the 2026 candle replay, T01A earned $162.86 more than T01 and cut maximum equity drawdown by 1.59 percentage points. The same change hurt on the older archive. All versions lost money in the main December quote replay. No one- or two-month test reached $4,000 from $1,000.

[Interactive comparison](index.html) · [First test plan](PLAN.md) · [Follow-up plan](FOLLOWUP.md) · [Quote execution](quotes/QUOTES.md) · [Gap exposure](gaps/GAPS.md)

## What changed

Each independent account started with $1,000. The table shows **net USD after modeled costs**. The main candle sample spans February 2 to December 22, 2026, or 231 trading sessions. The July column starts over with $1,000 on July 1. The 80 eligible 2025 sessions span August 25 to December 31 with unreliable sessions and the two following sessions excluded. The quote replay uses 6,416,280 recorded MT5 quotes over 15 sessions from December 4 to 24, 2026. The samples overlap and their profits cannot be added.

| Model | 2026 net | Max equity drawdown | July restart | 2025 net | December quotes |
|---|---:|---:|---:|---:|---:|
| B02 | +$1,553.81 | 8.80% | +$658.52 | +$92.24 | −$46.82 |
| U04 | +$1,567.58 | 8.80% | +$658.52 | +$91.10 | −$46.82 |
| B18 | +$1,498.80 | 8.79% | +$636.15 | +$36.99 | −$28.37 |
| U01 | +$720.79 | 8.50% | +$236.64 | +$49.18 | −$19.47 |
| U01B | +$821.89 | 7.23% | +$302.77 | +$55.43 | −$19.47 |
| U01A | +$899.41 | 6.06% | +$382.07 | +$38.33 | −$9.40 |
| T01 | +$801.15 | 7.65% | +$302.58 | +$50.14 | −$4.26 |
| **T01A** | **+$964.01** | **6.06%** | **+$428.88** | **+$36.38** | **−$3.99** |

**First round.** B02 adds confirmed EMA25 pullbacks to the S06 retest strategy. B18 adds execution filters. We tried 14 changes on each, with S06, P12 and W6 as additional controls. Nineteen of 28 met the development criteria. U04 ranked first using only 2025 and February–June 2026, each with two cost levels. It halves B02 risk on pullbacks when ATR14 is below eight times spread. It was the only change to increase full 2026 net and decrease drawdown at the same time, but the decrease was just 0.000080 percentage point. It resized one trade, on June 15, and made no improvement on the July restart. With wider spread alone it earned $88.24 less than B02. [Ranking](selection.csv) · [All histories](candles.csv) · [Paired changes](effects.csv)

**Exposure limits.** U01 and T01 cap gross gold exposure at six times the smaller of equity and balance at the sizing quote. Both sacrificed profit relative to B02 and B18. In a separate comparison a 12× limit on B02 retained $1,410.92 of net profit with 8.05% drawdown, but it lost $42.23 on the main quotes. None of the additional limits improved 2026 sample profit and drawdown together against the uncapped starting strategy. [Limit comparison](limits-summary.csv)

A 2% adverse price jump applied separately at each minute with positions produced a worst immediate equity loss of **79.86% on B02, 61.81% on U04, 12.11% on T01 and 12.10% on T01A**. These are deliberately extreme hypothetical marks at unchanged spreads. They measure the damage a jump past a protective stop could cause. They are separate from the historical equity drawdown and do not bound the maximum possible loss. [Baseline shocks](gaps/summary.csv) · [Exit rule shocks](exits/gaps.csv)

## What the daily pause changed

The original strategy blocks new entries once all trades are closed and the day has earned at least 1%. We tested 0.50% (A), 0.75% (B), three cost-covering stops and one ATR trailing stop on each 6× model. The pause never forces a winning trade to close. All eight moving-stop variations reduced net and increased drawdown on 2026 candles relative to their capped parents.

**U01B won the second development screen.** It improved profit and drawdown on the older sample, the 2026 archive and the July restart versus U01. It still lost on every one of the 64 December delay schedules. **U01A and T01A were singled out after seeing the 2026 results.** Their performance on that history is exploratory. [Second ranking](exits/selection.csv) · [Development runs](exits/development.csv) · [All 14 comparisons](exits/recheck.csv)

T01 traded again on 21 days after the account was flat and up at least 0.50% in 2026. Those 41 later trades lost $141.56 overall. On the older sample, ten later trades earned $30.47. A full replay changes future position sizing and eligibility, so the effect differs from deleting trades. T01A completed 253 trades, 77 buys and 176 sells, averaging 1.10 trades per 2026 session with up to four positions open. Its combined higher-cost replay earned $644.02 at 6.54% drawdown versus T01's $548.81 at 8.74%. [Later trade analysis](exits/later-summary.csv) · [Daily records](exits/later-entries.csv) · [Trade ledger](exits/trades.csv)

## Can $1,000 become $4,000 in one or two months?

No tested short window reached even $2,000 in realized balance. Across the main panel the best historical two-month finish was $1,407.77. For T01A it was $1,281.44. The strongest T01A one-month finish was $1,196.41. The 0.50% pause sets an entry limit. Actual daily returns vary.

| Model | Profitable 2026 two-month starts | Median finish | Higher-cost wins | Older 42-session wins | Profitable simulated markets | Simulated median finish | Profitable delay tests |
|---|---:|---:|---:|---:|---:|---:|---:|
| U01 | 183/189 | $1,092.27 | 182/189 | 27/39 | 88/256 | $972.31 | 0/64 |
| U01B | 189/189 | $1,110.87 | 189/189 | 30/39 | 83/256 | $976.63 | 0/64 |
| U01A | 189/189 | $1,114.22 | 189/189 | 17/39 | 86/256 | $978.54 | 20/64 |
| T01 | 186/189 | $1,100.45 | 168/189 | 18/39 | 111/256 | $989.40 | 20/64 |
| T01A | 189/189 | $1,121.55 | 168/189 | 10/39 | 108/256 | $988.57 | 25/64 |

Only **five nonoverlapping two-month periods** fit in 2026. T01A finished these between $1,082.54 and $1,226.90. It both earned more and drew down less than T01 on 99 of 189 overlapping 2026 starts, zero of 39 older starts, 89 of 256 artificial markets and 55 of 64 timing schedules. The median timing result remained a $5.79 loss. [Window summaries](exits/windows-summary.csv) · [Nonoverlapping periods](exits/disjoint.csv) · [Delay results](exits/timing-summary.csv)

## How much confidence to place in the tests

- The [first simulated set](scenarios-summary.csv) used draws 128–159. U04 finished ahead of starting capital in 82 of 256 standard-cost 42-session cases. The table above uses **a different set** of draws 160–191 for all five models. Each set transforms 32 resampled price sequences into eight environments, including drift, reversals, ranges and jumps. Reused price blocks and paired transformations make counts dependent. They are stress tests with no inferred probability for the future. [Second set](exits/summary.csv) · [Paired follow-ups](exits/additional-summary.csv)
- T01A profited in 23 of 32 mixed-block cases but only 5 of 32 upward-drift cases. Its worst 42-session drawdown was 16.34% at ordinary costs and 18.35% under cost stress. The loss of consistency across samples outweighs the attractive 2026 result.
- These are offline Python replays of archived XAUUSD-STDc data. The model uses 1:500 leverage, one ounce per modeled lot, 0.01-lot steps, a 2% maximum planned ticket budget, 3% combined and daily entry limits, and a one-hour holding limit. It allows buys and sells, with no opposing positions at the same time. The ten-minute cooldown variant counts broker minute labels. Stops, costs and fills are simulated.
- Base candles use $0.22 spread, $0.10 adverse slippage per fill and $0.07 round-trip fee per ounce. Combined stress uses $0.32 spread and doubles slippage and fees. Quotes use recorded spreads and a main 150 ms price check plus 250 ms transit. The random delays vary order timing on the same 15 sessions. The model applies stop edits at minute opens without a separate transmission delay. For comparison, the [official MT5 testing guide](https://www.metatrader5.com/en/terminal/help/algotrading/testing) describes delay simulation for order and stop requests.
- Earlier studies used the same historical data. Repeated selection increases the chance of finding a rule that happened to suit these prices. No independent forward demo was available. Retain the original models. Freeze U01B and T01A for comparison on fresh broker quotes before any real-money decision. No live trading settings or terminal files were changed.

[Reproduction and checks](REPRODUCE.md)
