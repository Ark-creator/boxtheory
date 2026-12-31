# J18 and K03 on archived MT5 quotes

**K03 lost money in all 134 tests of the recorded sequence and in all 24 resampled accounts.** It underperformed J18 in 58 of 64 paired timing tests at both cost levels. A filter designed to avoid trades against recent momentum blocked a winning buy on December 23.

The latest verified local XAUUSD-STDc export ends December 24, 2026 at 20:44:59.931 broker time. These tests use 6,416,280 recorded quotes from 15 sessions beginning December 4. The study ran offline. All accounts started with $1,000, modeled leverage of 1:500, a maximum planned risk of 3.5% per trade, 4% combined and daily budgets and gross exposure capped at four times the sizing basis. See the [frozen study plan](../PLAN.md). All amounts below are net USD. Drawdown is the peak-to-trough equity decline.

## Recorded prices

The main test allowed 150 ms to check the price and 250 ms for transit. The 64 paired schedules used different delays by minute, with 50–300 ms for checks and 100–500 ms for transit. Both cost levels kept the recorded bid and ask. Standard slippage was $0.10 per fill and the round-trip fee was $0.07 per ounce. The higher-cost tests doubled both. The higher-cost candle tests in the wider study also changed their assumed spread.

| Cost | Model | Main trades | Main net | Main drawdown | Positive / 64 | Variable median net | Worst variable drawdown |
|---|---|---:|---:|---:|---:|---:|---:|
| Standard | J12D1 | 17 | -9.62 | 3.50% | 0 | -9.92 | 3.96% |
| Standard | G15D4 | 18 | -12.06 | 2.79% | 0 | -13.91 | 2.85% |
| Standard | J18 | 17 | -9.62 | 3.50% | 0 | -9.92 | 3.96% |
| Standard | K03 | 17 | -27.91 | 3.92% | 0 | -27.95 | 3.96% |
| Higher | J12D1 | 17 | -14.62 | 3.70% | 0 | -17.16 | 4.87% |
| Higher | G15D4 | 12 | -17.53 | 1.91% | 0 | -18.67 | 2.79% |
| Higher | J18 | 17 | -14.62 | 3.70% | 0 | -17.16 | 4.87% |
| Higher | K03 | 17 | -28.47 | 3.80% | 0 | -31.14 | 4.45% |

Four additional fixed tests allowed 50 or 300 ms checks, a 150 ms recheck on refreshed requests, or zero latency. K03 lost in all four. With standard costs, it tied J18 in six of 64 variable schedules and lost more in the other 58. With higher costs, K03 produced a higher net and lower drawdown in six schedules, still losing money each time.

### Why K03 did worse

At standard costs and main timing, both strategies placed 17 trades. The [trade ledger](trades.csv) and [signal decisions](decisions.csv) show how the $18.29 gap developed.

- All three checks opposed the December 23 buy at 16:02. K03 skipped it. J18 tightened its stop and hit its profit target for a $14.96 gain.
- At 18:17 J18 was paused. K03 sold and lost $3.52.
- Across 16 shared entries K03 retained $0.19 more than J18. No K03 position triggered a trailing stop update on any recorded replay.

At main timing K03 rejected five signals for opposition. With standard costs it never halved the size of a filled order. With higher costs, it blocked four signals for insufficient ATR and halved nine filled orders. Use `quote_gate_atr` and `quote_gate_side` for rejection counts. Earlier `skipped_*` counters omit checks that occurred before arrival.

## Resampled quotes

Each model used the same 12 resampled 42-session paths and main timing at both costs. “Both halves” counts accounts with positive net in each consecutive 21-session period. Account balances carried forward at the midpoint.

| Cost | Model | Positive / 12 | Both halves | Median net | Worst net | Median drawdown | Worst drawdown |
|---|---|---:|---:|---:|---:|---:|---:|
| Standard | J12D1 | 2 | 1 | -40.23 | -91.16 | 6.88% | 10.70% |
| Standard | G15D4 | 1 | 0 | -22.06 | -45.04 | 4.67% | 5.80% |
| Standard | J18 | 3 | 2 | -18.98 | -73.83 | 5.77% | 9.57% |
| Standard | K03 | 0 | 0 | -71.43 | -104.07 | 8.48% | 12.39% |
| Higher | J12D1 | 1 | 0 | -58.89 | -106.09 | 8.03% | 13.01% |
| Higher | G15D4 | 5 | 0 | -2.63 | -39.36 | 3.26% | 4.62% |
| Higher | J18 | 2 | 1 | -31.64 | -85.76 | 6.62% | 12.57% |
| Higher | K03 | 0 | 0 | -64.83 | -84.41 | 7.80% | 10.11% |

K03 achieved both higher net and lower drawdown than J18 on one standard-cost path and two higher-cost paths. No account reached a $4,000 closed balance. Costs can affect which trades qualify and how much capital each trade uses. A smaller loss under higher fees can therefore reflect different trades.

The 12 distinct sequences reuse the same 15 dates. Each date appears one to five times per path. We used blocks of up to two or four sessions matching the weekday, rotated across three source weeks for equal weekday coverage. Recorded opening gaps, spreads, intraday quote movements and timing were retained. Indicators were rebuilt after 35 calendar days of warmup. The seed was 2026122773. Repeating dates can magnify the same missed trade. These replays cannot estimate the probability of future profit.

All 195 prior benchmark outcomes matched. The first path produced the same first-half ledgers when the second half was withheld. We checked order quantities, costs, decision and fill prices, vetoes, exposure limits, trailing stops and balances.

[Fixed settings](fixed.csv) · [Variable delays](delay.csv) · [Recorded summary](historical-summary.csv) · [Resampled results](paths.csv) · [Resampled summary](summary.csv) · [Date sequences](schedule.csv)
