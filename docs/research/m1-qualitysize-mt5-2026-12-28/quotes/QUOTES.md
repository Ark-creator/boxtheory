# Trade size on recorded MT5 gold quotes

**All 1,560 accounts lost money.** With standard costs, a uniform 25% cut produced smaller losses and lower drawdown than either quality-based version across all three entry families and every timing schedule. At higher costs, the quality rules halved the budget on most trades and saved a further $0.42–$0.63 per account in the median paired comparison with the uniform cut.

The latest verified local XAUUSD-STDc export ends December 24, 2026 at 20:44:59.931 broker time. This offline study replayed 6,416,280 recorded quotes from 15 sessions beginning December 4. Changing the delays reuses the same prices. It tests sensitivity to execution and cannot establish the probability of future profit.

## Account results

The [study plan](../PLAN.md) specifies P35 accounts with $1,000 each, modeled leverage of 1:500, planned risk up to 3.5% per ticket, 4% combined and daily budgets, and gross position value up to four times the smaller of balance and equity. G15D4, E02 and E03 keep their original entry rules and trailing stops. U reduces both the protected ticket budget and the gross limit by 25% on every entry. Q cuts these amounts based on the setup score and adverse conditions. R can restore some size when weak confirmation caused the original cut.

Main timing used a 150 ms check and 250 ms transit. Variable schedules paired the same 50–300 ms checks and 100–500 ms transit times by minute across models and costs. Both cost levels retained the observed spread. The higher-cost case doubled standard slippage of $0.10 per fill and the round-trip fee of $0.07 per ounce. Net amounts are US dollars. Drawdown measures the decline from peak equity.

| Cost | Model | Main trades | Main net | Main drawdown | Variable positive / 64 | Variable median net | Worst variable drawdown |
|---|---|---:|---:|---:|---:|---:|---:|
| Standard | G15D4 | 18 | -12.06 | 2.79% | 0 | -13.91 | 2.85% |
| Standard | G15D4U | 18 | -9.03 | 2.10% | 0 | -10.31 | 2.14% |
| Standard | G15D4Q | 18 | -15.07 | 2.65% | 0 | -17.12 | 2.66% |
| Standard | G15D4R | 18 | -14.33 | 2.71% | 0 | -16.80 | 2.92% |
| Standard | E02 | 15 | -20.71 | 3.13% | 0 | -22.83 | 4.07% |
| Standard | E02U | 15 | -15.48 | 2.35% | 0 | -16.92 | 2.83% |
| Standard | E02Q | 15 | -23.19 | 3.00% | 0 | -25.14 | 3.36% |
| Standard | E02R | 15 | -22.41 | 2.92% | 0 | -24.86 | 3.48% |
| Standard | E03 | 17 | -13.64 | 2.80% | 0 | -14.20 | 2.84% |
| Standard | E03U | 17 | -10.13 | 2.10% | 0 | -10.50 | 2.15% |
| Standard | E03Q | 17 | -16.28 | 2.65% | 0 | -18.11 | 2.76% |
| Standard | E03R | 17 | -15.50 | 2.72% | 0 | -17.90 | 2.93% |
| Higher | G15D4 | 12 | -17.53 | 1.91% | 0 | -18.67 | 2.79% |
| Higher | G15D4U | 12 | -13.19 | 1.44% | 0 | -13.94 | 2.11% |
| Higher | G15D4Q | 12 | -12.78 | 1.34% | 0 | -13.29 | 1.79% |
| Higher | G15D4R | 12 | -12.78 | 1.34% | 0 | -13.29 | 1.79% |
| Higher | E02 | 10 | -17.05 | 1.99% | 0 | -18.06 | 2.73% |
| Higher | E02U | 10 | -12.73 | 1.49% | 0 | -13.48 | 2.06% |
| Higher | E02Q | 10 | -12.48 | 1.31% | 0 | -12.99 | 1.77% |
| Higher | E02R | 10 | -12.48 | 1.31% | 0 | -12.99 | 1.77% |
| Higher | E03 | 10 | -16.79 | 1.92% | 0 | -17.89 | 2.66% |
| Higher | E03U | 10 | -12.64 | 1.44% | 0 | -13.37 | 2.00% |
| Higher | E03Q | 10 | -12.43 | 1.27% | 0 | -12.93 | 1.73% |
| Higher | E03R | 10 | -12.43 | 1.27% | 0 | -12.93 | 1.73% |

## Effects of changing size

Each row compares 64 variable schedules against the version of the same entry family without a suffix. A positive difference means a smaller loss. The last two columns cover the subset with identical entry and exit times, direction, prices, initial stops, targets and exit reasons. That subset isolates changes in quantity. Other comparisons can also reflect changes in later trade eligibility.

| Cost | Model | Higher net and lower drawdown | Median net change | Identical trades | Median change on identical trades |
|---|---|---:|---:|---:|---:|
| Standard | G15D4U | 64 | 3.62 | 61 | 3.55 |
| Standard | G15D4Q | 3 | -2.98 | 62 | -2.99 |
| Standard | G15D4R | 5 | -3.03 | 62 | -3.04 |
| Standard | E02U | 64 | 5.76 | 51 | 5.75 |
| Standard | E02Q | 11 | -2.40 | 54 | -2.46 |
| Standard | E02R | 10 | -2.62 | 54 | -2.65 |
| Standard | E03U | 64 | 3.70 | 58 | 3.61 |
| Standard | E03Q | 3 | -2.63 | 64 | -2.63 |
| Standard | E03R | 4 | -2.76 | 64 | -2.76 |
| Higher | G15D4U | 64 | 4.74 | 64 | 4.74 |
| Higher | G15D4Q | 64 | 5.38 | 64 | 5.38 |
| Higher | G15D4R | 64 | 5.38 | 64 | 5.38 |
| Higher | E02U | 64 | 4.58 | 64 | 4.58 |
| Higher | E02Q | 64 | 5.06 | 64 | 5.06 |
| Higher | E02R | 64 | 5.06 | 64 | 5.06 |
| Higher | E03U | 64 | 4.52 | 64 | 4.52 |
| Higher | E03Q | 64 | 4.94 | 64 | 4.94 |
| Higher | E03R | 64 | 4.94 | 64 | 4.94 |

At standard costs, Q and R each underperformed U on net and drawdown in all 64 variable schedules per family. R improved on Q in 34 of 64 schedules in each family. Higher costs removed every restoration opportunity, so Q and R produced identical outcomes. Their median paired advantages over U were $0.63 for G15D4, $0.47 for E02 and $0.42 for E03. All higher-cost trade lists matched within each family.

## Why the score hurt at standard costs

At main timing G15D4Q took the same 18 trades as G15D4. The six trades that kept their original sizing lost $18.89 together. The 11 trades that qualified for the strongest cut had earned $5.37 together in G15D4. The cut reduced those gains to $2.72. For example, the December 23 buy at 16:02 earned $7.48 before the cut and $3.67 after it. The remaining trade earned $1.10 instead of $1.47.

G15D4R restored some size on two sells. The December 22 trade at 17:53 gained an extra $1.64, and the December 23 trade at 18:17 lost an extra $0.90. G15D4R finished $0.74 ahead of G15D4Q and $5.30 behind G15D4U.

## Verification

All 390 archived controls matched. We checked every sizing calculation against an independent implementation, reconciled submitted and filled lots, verified recorded quotes and stops, and checked account balances. In 2,266 of the 2,340 paired comparisons the trade lists were identical apart from size. No recorded fill or realized loss breached the ticket, combined or daily limits. The largest realized ticket loss was 0.84%.

[Main runs](fixed.csv) · [Variable delays](delay.csv) · [Summary](historical-summary.csv) · [Paired effects](effects.csv) · [All comparisons](matched.csv) · [Main trades](trades.csv) · [Decisions](decisions.csv) · [Changed exits](changed-exits.csv) · [Risk](risk.csv) · [Overruns](overruns.csv)
