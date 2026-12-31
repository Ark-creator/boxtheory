# Adaptive gold scalper on archived MT5 prices

**Keep E03Q as the comparison for future testing. Leave increased exposure off.** The 4.8× adaptive version improved profit and drawdown in the full historical replay. The improvement disappeared when the account started in July and when we varied the sequence of gold prices. Every new model lost money on the December bid and ask quotes across all execution schedules. None passed the [research checks](checks.csv).

All results are offline simulations of XAUUSD-STDc starting at $1,000 equivalent with 1:500 leverage. Dollars are net of modeled costs. The [plan](PLAN.md) records the rules chosen before running the accounts. No broker connection, order submission or change to an existing trading setup was made.

## Did switching to U04 help?

UEdef uses E03Q with additional reductions for weak markets and drawdowns. UE48 and UE80 use those same defensive rules. They switch to U04 sizing and fixed exits when recent price movement and a confirming candle favor the proposed direction. The gross position limit in that mode is 4.8× or 8× the smaller of balance and equity. The switch is disabled when the account is at least 2% below its highest closed balance. A trade keeps its exit policy until it closes.

| Model | 231-session net | Max drawdown | Net at higher costs | July restart net | 2025 net |
|---|---:|---:|---:|---:|---:|
| E03Q | +$206.42 | 5.72% | +$203.10 | +$5.49 | −$6.84 |
| U04 | +$3,564.24 | 13.41% | +$2,171.52 | +$1,507.67 | +$166.77 |
| UEdef | +$212.07 | 4.67% | +$203.30 | +$6.48 | −$3.16 |
| UE48 | +$304.20 | 5.20% | +$269.19 | −$10.38 | −$13.24 |
| UE80 | +$292.23 | 5.85% | +$343.97 | −$18.21 | −$8.90 |

The full period was February 2 to December 22, 2026. The July 1 restart covered 125 sessions and the 2025 comparison covered 80 sessions. Each started separately at $1,000. All columns use standard costs except the explicitly higher-cost full replay. Entry filters and position sizes respond to trading costs, so a higher spread can exclude losing trades.

**When the gain occurred.** UE48 earned $320.63 through June. The same account lost $16.44 after June. Only 4 of its 34 aggressive trades came after June. A separate July restart took 20 aggressive trades and those trades lost $30.58 combined. It also trailed E03Q at every standard spread tested from $0.20 through $0.24. UE80 took just 26 aggressive trades in the full replay as the increased exposure triggered more drawdown reductions.

**What the signal actually selected.** We labeled original U04 trades using only the price conditions available before entry, without the account drawdown rule. For each trade we divided net profit by the original planned dollar loss. The table gives equal weight to every trade. It helps separate the signal's selection from compounding. These are small historical samples, and the actual adaptive portfolios can take different trades.

| Standard costs | Flagged trades | Average profit per $1 of planned loss | Other trades | Average profit per $1 of planned loss |
|---|---:|---:|---:|---:|
| 2025 | 14 | −$0.53 | 81 | +$0.25 |
| February–June 2026 | 27 | +$0.34 | 95 | +$0.29 |
| July–December 2026 restart | 26 | −$0.10 | 93 | +$0.66 |

Of 84 overlapping historical 42-session restarts, UEdef was profitable at both costs on 41, E03Q on 36, UE48 on 35 and UE80 on 29. U04 was positive on all 84 in this particular history. Only two 42-session periods fit consecutively without overlap.

[Accounts](history.csv) · [Signal selection](signal-check.csv) · [Trades](trades.csv) · [Stop changes](stops.csv) · [Nearby spreads](spread.csv) · [Restarts](window-summary.csv)

## How the models handled changing prices

The [scenario study](SCENARIOS.md) compares 576 new 42-session paths built from 48 sequences and 12 price conditions. We verified 42 decision days per path after aligning the dates of the pre-July warmup candles for the long sequences. This fixes an inactive first day in the earlier simulation design. Use the controls from this batch for direct comparisons. The synthetic paths share historical data and do not establish future odds.

| Model | Positive at both cost levels | Median net at standard costs | Worst drawdown across both costs | Worst loss from a separate 2% jump |
|---|---:|---:|---:|---:|
| E03Q | 230 / 576 | −$0.13 | 7.57% | 8.07% |
| U04 | 196 / 576 | −$9.48 | 45.85% | 108.50% |
| UEdef | 214 / 576 | −$1.11 | 6.88% | 8.10% |
| UE48 | 202 / 576 | −$1.94 | 8.44% | 9.67% |
| UE80 | 184 / 576 | −$4.69 | 10.80% | 16.15% |

UE48 earned more than UEdef at both cost levels on only 126 paths. Its standard-cost median was +$8.07 under upward pressure, −$11.69 in fast whipsaws and −$19.70 with random direction changes. No account reached $4,000 with all positions closed. U04 had the largest such balance at $1,842.29. Its [separate jump test](gaps/GAPS.md) shows that a 2% adverse move at peak exposure could exhaust the account before any modeled liquidation.

## Recorded prices and the next independent check

The [quote replay](quotes/QUOTES.md) used 6,416,280 bid and ask quotes from 15 sessions, December 4–24, 2026. At standard fixed timing UE48 increased three trades and all three hit their stops. It reduced the two trades that together earned U04 $161.63. With 64 delay schedules its median was −$24.91. UE80's was −$28.10 and UEdef's was −$20.30. Each schedule used the same prices. The [NFA discussion of hypothetical performance](https://www.nfa.futures.org/rulebooksql/rules.aspx?RuleID=9025&Section=9) explains why liquidity and slippage can differ in real trading.

No unused real MT5 sample was available. The [frozen settings](forward-lock.json) allow verified demo captures starting December 30, 2026. The [offline checker](../../../scripts/research/m1_ueadaptive_forward.py) matched ten fixed historical accounts in rehearsal and found zero eligible demo sessions. It scores the first 21 and 42 complete sessions when run on saved archives. It does not connect to MT5 or collect data automatically.

## Reproduction

Run the [history](../../../scripts/research/m1_ueadaptive_history.py), [market simulations](../../../scripts/research/m1_ueadaptive_markets.py), [quotes](../../../scripts/research/m1_ueadaptive_quotes.py), [jumps](../../../scripts/research/m1_ueadaptive_gaps.py) and [audit](../../../scripts/research/m1_ueadaptive_audit.py) scripts in that order with the project Python environment and archived MT5 inputs. The [strategy implementation](../../../scripts/research/m1_ueadaptive.py) is shared by all replays. To verify the existing lock and check for saved demo sessions, run the offline checker without arguments.
