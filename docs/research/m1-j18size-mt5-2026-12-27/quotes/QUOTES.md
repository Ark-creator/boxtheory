# J18 exposure on recorded XAUUSD-STDc quotes

**All three adaptive limits lost money on the 15 recorded sessions in every timing test at both cost levels.** At standard costs, higher exposure magnified the losses. At higher costs, none of the adaptive versions qualified for exposure above four times the sizing basis, so their results matched.

The latest verified local export ends December 24, 2026 at 20:44:59.931 broker time. The offline test reused 6,416,280 bid and ask quotes from December 4–24. The 64 paired schedules changed the execution delays on the same prices. They cannot establish the odds of future profitability.

## Results on $1,000

All models used P35, 1:500 modeled leverage, 3.5% maximum planned ticket risk, and 4% combined and daily budgets. U04 kept its original sizing. JU used that sizing with J18 exits. J18 limited gross position value to four times the smaller of balance and equity. F48, F80 and F120 had fixed limits of 4.8, 8 and 12 times that basis. The adaptive models used these as their maxima. See the [study plan](../PLAN.md) for the rules.

Main timing used a 150 ms check and 250 ms transit. Variable schedules paired the same 50–300 ms checks and 100–500 ms transit times by minute across every model and both costs. Standard slippage was $0.10 per fill and the round-trip fee was $0.07 per ounce. The higher-cost scenario doubled both while retaining the recorded spreads. All net figures are in US dollars. Drawdown measures the decline from peak equity.

| Cost | Model | Main trades | Main net | Main drawdown | Variable positive / 64 | Variable median net | Worst variable drawdown |
|---|---|---:|---:|---:|---:|---:|---:|
| Standard | U04 | 12 | 50.91 | 10.79% | 25 | -23.07 | 14.17% |
| Standard | J18 | 17 | -9.62 | 3.50% | 0 | -9.92 | 3.96% |
| Standard | JU | 12 | 50.91 | 10.79% | 25 | -23.07 | 14.17% |
| Standard | F48 | 17 | -11.70 | 4.19% | 0 | -15.21 | 5.52% |
| Standard | F80 | 17 | -21.99 | 6.81% | 0 | -27.17 | 9.00% |
| Standard | F120 | 14 | -21.77 | 6.81% | 20 | -22.21 | 9.62% |
| Standard | A48 | 18 | -22.23 | 4.06% | 0 | -24.04 | 5.03% |
| Standard | A80 | 18 | -40.47 | 5.91% | 0 | -44.14 | 6.41% |
| Standard | A120 | 18 | -45.56 | 7.48% | 0 | -52.10 | 7.67% |
| Higher | U04 | 16 | -127.84 | 14.72% | 0 | -127.57 | 16.84% |
| Higher | J18 | 17 | -14.62 | 3.70% | 0 | -17.16 | 4.87% |
| Higher | JU | 16 | -127.84 | 14.72% | 0 | -127.57 | 16.84% |
| Higher | F48 | 17 | -17.57 | 4.43% | 0 | -18.04 | 5.12% |
| Higher | F80 | 17 | -32.26 | 7.10% | 0 | -37.24 | 9.48% |
| Higher | F120 | 17 | -55.56 | 9.50% | 0 | -58.72 | 12.96% |
| Higher | A48 | 18 | -22.27 | 3.71% | 0 | -22.73 | 4.11% |
| Higher | A80 | 18 | -22.27 | 3.71% | 0 | -22.73 | 4.11% |
| Higher | A120 | 18 | -22.27 | 3.71% | 0 | -22.73 | 4.11% |

U04 and JU matched in net and drawdown in all 130 paired tests. Their $50.91 gain at standard costs and main timing turned into a median loss of $23.07 when timing varied. Both lost in all 64 higher-cost schedules.

## What changed with adaptive exposure

The first three count columns group main-timing trades by the limit assigned at submission. The final three count the 64 variable schedules in which the adaptive model improved on the fixed model with the same maximum. A relative improvement can still leave a loss.

| Cost | Model | 2x trades | 4x trades | Higher limit trades | Higher net | Lower drawdown | Both |
|---|---|---:|---:|---:|---:|---:|---:|
| Standard | A48 | 4 | 7 | 7 | 6 | 54 | 6 |
| Standard | A80 | 7 | 5 | 6 | 5 | 64 | 5 |
| Standard | A120 | 10 | 3 | 5 | 3 | 12 | 3 |
| Higher | A48 | 5 | 13 | 0 | 6 | 64 | 6 |
| Higher | A80 | 5 | 13 | 0 | 54 | 64 | 54 |
| Higher | A120 | 5 | 13 | 0 | 58 | 64 | 58 |

At standard costs and main timing, trades assigned the highest limit lost $17.10 in A48, $41.82 in A80 and $50.58 in A120. Four of A120's five such trades hit stops. Under higher costs, all 3,600 adaptive trades across the variable timing replays used the 2× or 4× limit. Much of the improvement versus F80 and F120 therefore came from avoiding their larger positions.

## Planned and realized risk

The submitted orders respected the planned risk limits. For each of U04 and JU, 87 trades across 84 of the 130 replays lost more than 3.5%, reaching 3.56%. Cumulative closed losses for December 22 exceeded 4% of the day's opening balance in three higher-cost schedules, peaking at 4.023%. The same historical trades recur across schedules. The largest single realized loss among the adaptive models was 1.89%. The recorded sample is too short to bound losses in a new market.

The replay checked lot sizes, decision quotes, exposure ceilings, stops and targets, fill prices, costs, trailing updates and account totals. All 261 available comparisons with earlier studies matched. The overrun file includes higher risk at fill even when the trade later closed at a profit.

[Main runs](fixed.csv) · [Variable schedules](delay.csv) · [Summary](historical-summary.csv) · [Matched comparisons](matched.csv) · [Main trades](trades.csv) · [Decisions](decisions.csv) · [Risk by account](risk.csv) · [Overruns](overruns.csv)
