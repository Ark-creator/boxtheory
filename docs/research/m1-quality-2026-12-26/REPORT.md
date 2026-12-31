# Round 19 · Stricter entries and higher profit targets

**Keep the existing tester default.** Across 231 sessions, the best historical net profit was $16.65 with unchanged entries and a 3R target cap. That is a $3.69 improvement over Round 19. It depended on the cost assumptions and on November. All 24 variants lost money in each of the two higher-cost tests. No rule passed the [predefined checks](PLAN.md).

[All 224 scenario results](comparison.csv) · [5,177 simulated trades](trades.csv) · [Initial selection](selection.json) · [Validation results](validation.json)

## February 2 – December 22, 2026

Each continuous simulation starts at $1,000 USD equivalent with 1:500 margin, 0.10% planned risk per ticket, the original structural stop and a 30-minute time limit. Entries are drawn only from the Round 19 signals. The 2R, 2.5R and 3R settings cap the target at the corresponding multiple of the initial quote-to-stop distance. A nearby support or resistance level can shorten the target. The original daily limits and two-ticket maximum apply. No trailing stop, lot multiplier or 60% loss cap is used.

| Entry rule and target | Trades | Win rate | Mean winner | Net profit | Max equity drawdown | Doubled slippage and fees | Wider spread |
|---|---:|---:|---:|---:|---:|---:|---:|
| Round 19, 2R | 314 | 40.45% | $1.50 | +$12.96 | 3.21% | −$6.12 | −$7.20 |
| Round 19, 2.5R | 311 | 37.30% | $1.62 | +$3.93 | 3.22% | −$13.92 | −$13.21 |
| Round 19, 3R | 311 | 36.66% | $1.78 | +$16.65 | 2.91% | −$2.44 | −$3.14 |
| Room filter, 3R | 273 | 34.80% | $1.92 | +$14.28 | 2.72% | −$1.23 | −$4.92 |
| All filters, 2.5R | 156 | 33.97% | $1.66 | −$8.48 | 1.64% | −$15.54 | −$10.47 |

Mean winner includes only trades with positive net dollars after modeled costs. The original target was reached 110 times, compared with 82 at 3R. The larger average win offset the reduced win rate in the full replay. The 3R version was profitable in five of 11 months and earned $21.43 in November. The other months together contributed **−$4.79**. Changing exit times can affect later entry eligibility even with identical signals.

## What happened to the preselected candidate?

The three entry tests required a close in the directional outer quarter of the last completed candle, a body of at least half the 14-minute ATR in the trade direction, and enough room to earn 1.5 times the planned loss after modeled costs on the original bracket. We tested all eight filter combinations against all three target caps.

Every combination lost money in February–June. Following the plan, the comparison candidate was the adequately sampled version with the smallest worst loss across cost settings. It used all three filters and 2.5R. The choice was saved before testing the other periods. The full-period 3R leader was identified afterward and did not replace that candidate.

| Separate simulation | Round 19 trades | Round 19 net | Candidate trades | Candidate net |
|---|---:|---:|---:|---:|
| February–June selection | 137 | −$14.95 | 75 | −$3.70 |
| July 1–December 22 | 177 | +$28.97 | 81 | −$4.58 |
| January 8–30 broker history | 33 | −$4.77 | 16 | +$2.05 |
| December 4–15 recorded quotes | 5 | +$0.52 | 1 | +$0.74 |
| Same quotes, one-second entry delay | 3 | −$1.18 | 1 | −$0.99 |
| July–August alternate feed | 31 | −$11.88 | 13 | −$4.92 |

Each window resets the account and some overlap. Their returns cannot be added together. January was earlier history used to initialize indicators in the main study. The recorded-quote sample was too small to support a profitability claim. The other periods had already appeared in earlier research.

## Execution assumptions and reproduction

The M1 simulations use the archived one-ounce XAUUSD-STDc contract and $0.22 spread per ounce, $0.10 slippage each way and $0.07 round-trip fees. The wider-spread check uses $0.32. The other stress doubles fees and slippage. The room filter always uses the pre-trade base reserve and actual simulated entry quote. The alternate-provider replay uses a $0.37 spread and assumed UTC+3 labels. Recorded quotes use observed bid and ask. Gaps may exceed planned loss. Ambiguous candle exits count the stop first.

Run `python -B scripts/research/m1_quality.py` with the local research environment and archived data to verify the frozen selection and regenerate the results. The trade ledger covers the 24 continuous base-cost runs. These are offline Python simulations. No native MT5 backtest or deployment was performed.

For an optional historical comparison in Strategy Tester, use [GoldLogic M1 Impulse](../../releases/goldlogic-m1-impulse-mt5-2026-12-17.zip) and load [Round19Fixed3R.set](Round19Fixed3R.set) under Inputs. This preset is for **GoldLogic_M1_Impulse** only. Check for Round 19 and Fixed, 3R cap. The [tester guide](../../../mt5/GoldLogic_M1_Impulse/README.md) covers symbol and account settings. The expert remains tester-only.
