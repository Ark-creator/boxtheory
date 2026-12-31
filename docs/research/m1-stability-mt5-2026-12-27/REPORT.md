# Gold M1 | Did the changes improve profit and drawdown?

**Keep T01A and U01B as research benchmarks. No new model met all the checks.** K06 increased profit and reduced drawdown on the 2026 candle archive, but it lost on December quotes. F2 earned a small quote profit, which disappeared when entries on one day were omitted. No one- or two-month test reached the $4,000 goal from $1,000. No terminal settings changed and no orders were sent.

[Interactive comparison](index.html) · [Test plan](PLAN.md) · [Execution analysis](bridge/BRIDGE.md) · [Data audit](data/DATA.md) · [Earlier pause](pause/PAUSE.md)

## What changed

The first round tested 12 refinements against each of two approaches to trading XAUUSD-STDc on M1. T01A checks prices more strictly and pauses entries once flat and up 0.50% for the day. U01B pauses at 0.75%. Both limit gross exposure at sizing to six times the smaller of balance and equity. The strategy allows buying and selling, with no opposing tickets at the same time. S06, P12 and U04 were included as higher-exposure benchmarks.

All accounts started at $1,000 with modeled 1:500 leverage. Figures are net USD after modeled costs. Drawdown includes open trades. The full 2026 account covers 231 sessions from February 2 to December 22. The July column restarts with $1,000. The older account covers 80 eligible sessions from August 25 through December 31, 2025. The December column replays bid/ask quotes for 15 sessions from December 4 to 24, 2026. The periods overlap. Their profits cannot be added.

| Model | 2026 net | Max equity drawdown | July restart | Older net | December quote net |
|---|---:|---:|---:|---:|---:|
| S06 | +$1,038.45 | 13.55% | +$428.78 | +$158.50 | −$46.82 |
| P12 | +$1,086.46 | 11.36% | +$542.42 | +$159.43 | −$37.81 |
| U04 | +$1,567.58 | 8.80% | +$658.52 | +$91.10 | −$46.82 |
| T01A | +$964.01 | 6.06% | +$428.88 | +$36.38 | −$3.99 |
| J12 | +$572.88 | 6.52% | +$154.84 | +$24.13 | +$9.35 |
| U01B | +$821.89 | 7.23% | +$302.77 | +$55.43 | −$19.47 |
| K11 | +$728.21 | 7.86% | +$226.74 | +$54.19 | −$9.95 |
| K06 | +$835.31 | 6.78% | +$332.86 | +$48.79 | −$19.47 |
| F2 | +$666.53 | 6.43% | +$238.20 | +$0.30 | +$9.42 |

**J12 and K11 won the earlier screen.** Fifteen of the 24 changes qualified using only 2025 and February–June 2026 at two cost settings. J12 halves planned size when spread plus $0.27 exceeds 20% of ATR14. K11 requires at least 1.5 times the planned loss in net target profit after a loss. Both earned less and had higher drawdown than their starting models on the full 2026 archive. The ranking emphasized the two weakest half-period changes. Both scores were negative. [Development data](development.csv) · [Ranking](selection.csv) · [History](history.csv) · [Pass criteria](gates.csv)

**K06 was the only one of the 24 to improve both measures on full 2026 candles.** It waits for a complete five-minute bar after the minute of a losing exit. Versus U01B, net increased $13.42 and drawdown fell 0.45 percentage point. K06 traded 272 times, with 82 buys and 190 sells. We examined it further after seeing those results. Its two-month median net declined from $110.87 to $98.70. All 64 standard timing replays lost money. [Trade records](trades.csv) · [Matched tests](summary.csv)

## The December result is concentrated

The [audit](data/DATA.md) matched the timestamps, bid prices and volumes of all 20,474 minutes against 6,416,280 recorded quotes. The 45 previous models lost on the common 13 December sessions even on candles. On all 15 sessions T01A earned $1.34 before $5.33 in modeled fees and slippage at the main timing, with spread already included. Its six range trades lost $23.17. Excluding range trades improved the main result to +$14.18, but lost money at both other speeds and reduced the 2026 result by $450.42. [Range follow-up](range/RANGE.md)

The largest main quote net of the initial changes, +$22.71 for J05 and K05, came from a single December 23 buy. The slower check admitted zero trades for both. None of the 24 earned positive net at all three fixed check speeds. [Order settings and results](quotes.csv) · [Main quote trades](quote-trades.csv)

**F2 is an exploratory version of J12 with a 0.25% daily pause.** The main timing produced +$9.42 on 13 trades. Excluding new entries on December 23 reduced it to −$13.04 on 12. Across 64 different simulated delays, F2 went from 58 profitable runs to zero when those entries were blocked. The median changed from +$8.21 to −$13.18. Only 26/64 were profitable after adding a 150 ms check to repriced orders with all dates available. [Pause comparison](pause/PAUSE.md) · [Matched omissions](pause/removed-summary.csv)

## Short-window consistency

The 2026 two-month windows overlap. Only five back-to-back windows fit. T01A earned $82.54 to $226.90 over those five runs. Older windows cover 42 eligible sessions and can span a longer calendar period. The best historical finish in the main two-month panel was $1,369.24.

| Model | Profitable 2026 starts | Two-month median net | Higher-cost wins | Older wins | First 256 simulated markets profitable |
|---|---:|---:|---:|---:|---:|
| T01A | 189/189 | +$121.55 | 168/189 | 10/39 | 118 |
| J12 | 172/189 | +$65.96 | 140/189 | 21/39 | 123 |
| U01B | 189/189 | +$110.87 | 189/189 | 30/39 | 115 |
| K11 | 186/189 | +$107.97 | 184/189 | 27/39 | 122 |
| K06 | 189/189 | +$98.70 | 187/189 | 30/39 | 107 |
| F2 | 189/189 | +$71.03 | 140/189 | 3/39 | 123 |

Across two batches of 256 transformed candle markets, F2 earned money on 254 of 512 at ordinary costs. Its median net was −$0.62, mean +$12.28 and worst equity drawdown 15.92%. At higher costs it earned money on 250, with a median of −$1.59. F2 was designed after the first batch. Positive returns in a few environments pulled the mean up. A separate 2% gap at the most exposed F2 minute cut modeled equity by 12.06%. [Windows](windows.csv) · [Nonoverlapping windows](disjoint.csv) · [Both simulation batches](pause/repeat.csv) · [Gap stress](pause/gaps.csv)

We also resampled actual bid/ask days into 32 mock 42-session quote sequences. Each draw reused December 23 at least once. Replacing that day with either of the other sampled Wednesdays left J12 profitable in all three versions on 20 of 32 draws, and F2 on 17. This differs from blocking entries on a day while preserving prices and indicators. [Quote resampling](blocks/BLOCKS.md)

## Decision and limitations

Keep the original comparisons frozen. Further fitting to these same 15 days cannot demonstrate reliability on future quotes. The most useful next evidence would be a separate demo recording spanning different volatility conditions, with the same fixed order rules. No new live or demo feed was used here.

The simulator uses actual December bid/ask quotes and a $0.22 spread on ordinary candles. Each modeled ounce incurs $0.10 adverse slippage per fill and a $0.07 round-trip fee. Higher-cost candles use a $0.32 spread and double those charges. The main price check takes 150 ms with 250 ms transmission. This is an offline Python simulation. The [MT5 testing guide](https://www.metatrader5.com/en/terminal/help/algotrading/testing) describes the distinction between real tick inputs and modeled delays. Actual orders can receive different fills. Planned 2% ticket and 3% portfolio and daily budgets do not cap losses through gaps.

Each set of 256 artificial markets uses 32 resampled price sequences with eight transformations. Neither paired prices, repeated delay schedules nor overlapping windows provide independent observations of future success. No short-window simulation in this study doubled or quadrupled the starting balance. [Reproduction and quality checks](REPRODUCE.md)
