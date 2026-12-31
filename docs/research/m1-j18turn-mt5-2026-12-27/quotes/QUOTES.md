# J18 breakout and spike sizing on recorded gold quotes

**Allowing larger positions hurt both net and drawdown in all 65 standard-cost tests.** At higher costs, no filled trade qualified for a larger position. C04, T48 and T120 each lost money in every replay.

The latest verified local XAUUSD-STDc export ended December 24, 2026 at 20:44:59.931 broker time. We replayed 6,416,280 quotes across 15 sessions from December 4–24. The 64 variable schedules reuse the same prices and can repeat many trades, so the counts below measure sensitivity to timing. They cannot establish future probabilities.

## Matched accounts

The [study plan](../PLAN.md) fixed the comparison before fitting. Each P35 account starts with $1,000 and modeled leverage of 1:500. Planned risk is limited to 3.5% per trade and 4% across open trades and per day. Gross limits are multiples of the smaller of balance and equity when the order is submitted. J18 uses 4×, F48 uses 4.8×, F120 uses 12× and A120 uses an earlier adaptive rule up to 12×.

All three new variants can reduce the limit to 2×. C04 otherwise holds it at 4×. T48 and T120 can raise it to 4.8× and 12× respectively. The selected W07 rule allows confirmed breakouts and resolved volatility spikes. It requires ATR of at least three times trading cost and a directional candle closing at least 60% through the recent range. The selection excluded standalone reversals.

Main timing allowed 150 ms for checks and 250 ms in transit. Variable schedules paired the same 50–300 ms checks and 100–500 ms transit times across all accounts by minute. Both cost levels used recorded spreads. The higher-cost test doubled standard slippage of $0.10 per fill and the round-trip fee of $0.07 per ounce. Net figures are US dollars. Drawdown measures the decline from peak equity.

| Cost | Model | Main trades | Main net | Main drawdown | Variable positive / 64 | Variable median net | Worst variable drawdown |
|---|---|---:|---:|---:|---:|---:|---:|
| Standard | J18 | 17 | -9.62 | 3.50% | 0 | -9.92 | 3.96% |
| Standard | F48 | 17 | -11.70 | 4.19% | 0 | -15.21 | 5.52% |
| Standard | A120 | 18 | -45.56 | 7.48% | 0 | -52.10 | 7.67% |
| Standard | F120 | 14 | -21.77 | 6.81% | 20 | -22.21 | 9.62% |
| Standard | C04 | 17 | -6.27 | 3.17% | 0 | -6.55 | 3.64% |
| Standard | T48 | 17 | -8.96 | 3.68% | 0 | -9.91 | 4.04% |
| Standard | T120 | 18 | -52.35 | 7.44% | 0 | -53.17 | 7.96% |
| Higher | J18 | 17 | -14.62 | 3.70% | 0 | -17.16 | 4.87% |
| Higher | F48 | 17 | -17.57 | 4.43% | 0 | -18.04 | 5.12% |
| Higher | A120 | 18 | -22.27 | 3.71% | 0 | -22.73 | 4.11% |
| Higher | F120 | 17 | -55.56 | 9.50% | 0 | -58.72 | 12.96% |
| Higher | C04 | 17 | -9.28 | 3.35% | 0 | -12.08 | 4.37% |
| Higher | T48 | 17 | -9.28 | 3.35% | 0 | -12.08 | 4.37% |
| Higher | T120 | 17 | -9.28 | 3.35% | 0 | -12.08 | 4.37% |

C04 improved net and drawdown relative to J18 in all 130 timing and cost combinations. The gain depended heavily on one trade. At main timing and standard costs, C04 reduced the size of only the December 22 sell at 14:55, when ATR was 1.67 times its reference. The loss fell from $6.688 to $3.344, accounting for $3.344 of the $3.3522 improvement. At higher costs, that trade and a December 24 buy accounted for $5.20 of the $5.34 improvement.

## Which trades received more exposure?

Every increase came from a breakout. No resolved spike triggered an increase. The table shows the [larger trades](exposure.csv) at standard costs and main timing. The changes against C04 compare the same direction, entry time and price, initial stop, target, exit time, price and exit reason.

| Broker date and time | Side | C04 net | T48 net | Change | T120 net | Change |
|---|---|---:|---:|---:|---:|---:|
| Dec 7 13:40 | Buy | -3.82 | -4.62 | -0.80 | -11.54 | -7.72 |
| Dec 16 17:56 | Sell | -5.61 | -6.73 | -1.12 | -16.83 | -11.22 |
| Dec 21 10:28 | Sell | -4.94 | -5.93 | -1.00 | -13.00 | -8.06 |
| Dec 22 11:39 | Sell | -6.04 | -7.25 | -1.21 | -17.68 | -11.64 |
| Dec 22 17:53 | Sell | 6.87 | 8.19 | 1.32 | Reduced to 2× | — |

The five T48 trades lost $16.35 together, $2.80 more than their C04 equivalents. Its full account finished $2.69 behind C04. The four larger T120 trades all hit their stops, losing $59.05 together, $38.64 more than their C04 equivalents. Other trades contributed a further $7.44 shortfall as balances, sizes and subsequent positions changed. By December 22 at 17:53, the T120 sizing basis was $943.98 against a $1,000 peak. Its 4% drawdown rule cut the limit to 2× on the only winning breakout in the table.

## Variable timing and risk

The counts below compare each variant with C04 over 64 [paired schedules](matched.csv) at each cost. The final column is the median of the paired net differences.

| Cost | Model | Schedules with a raise | Higher net than C04 | Lower drawdown | Both | Median net difference |
|---|---|---:|---:|---:|---:|---:|
| Standard | T48 | 64 | 0 | 0 | 0 | -2.80 |
| Standard | T120 | 64 | 0 | 0 | 0 | -46.10 |
| Higher | T48 | 0 | 0 | 0 | 0 | 0.00 |
| Higher | T120 | 0 | 0 | 0 | 0 | 0.00 |

Across standard-cost variable replays, T48 won 64 of 340 larger fills. Every winner was the December 22 sell at 17:53. All 266 larger T120 fills lost money. The schedules repeated seven distinct breakout times. The higher-cost runs matched C04 exactly on net and drawdown.

All 520 earlier control outcomes matched. We verified all 910 accounts, reconstructed the new sizing signals from closed candles and checked order quantities, fill quotes, stops, targets, costs and balances. In this sample, estimated risk at fill and realized losses stayed below the 3.5% ticket and 4% combined or daily ceilings. The largest realized ticket loss was 1.98%.

[Main runs](fixed.csv) · [Variable schedules](delay.csv) · [Summary](historical-summary.csv) · [Main trades](trades.csv) · [Decisions](decisions.csv) · [Risk by account](risk.csv) · [Overruns](overruns.csv)
