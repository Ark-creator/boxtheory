# Which buy and sell rules held up on MT5 gold?

**Keep E03Q as the benchmark and take Bear forward for demo testing.** Bear kept the original buys, stops and sizing. It required stronger confirmation before selling. It earned $332.78 on $1,000 in the 231-session candle replay and lost a median $22.36 on the 15 recorded quote sessions. None of the strategies showed enough consistency for real money. No live MT5 account was accessed or modified.

[Compare strategies interactively](index.html) · [Test plan](PLAN.md) · [Nine checks](checks.csv) · [Recorded quotes](quotes/QUOTES.md) · [Price scenarios](SCENARIOS.md) · [Adverse jumps](gaps/GAPS.md) · [Follow-up](combo/PATHS.md)

## What the results mean for the account

- **Highest historical profit** came from EGuard at +$353.86 with 5.77% maximum equity drawdown. Bear earned $21.08 less with 3.86% drawdown. E03Q earned $289.88 with 3.75% drawdown.
- **Bear traded both ways.** Its 101 buys earned $19.37 and 113 sells earned $313.40. It averaged 0.93 trades per session, or 2.06 per active session. It held at most three simultaneous positions, all on the same side. The historical median order was 0.35 broker lots and the largest was 1.53. Modeled trading costs totaled $57.82, about $0.27 per trade, already deducted.
- **Profit depended on timing.** Bear had nine profitable months out of eleven including partial months, and made $250.81 through June. A fresh $1,000 start on July 1 made $65.46 over the next 125 sessions. These restarts reset position sizing and account state, so the two amounts need not add up to the continuous result.
- **The one-to-two-month target remains unsupported.** In the main 42-session simulations Bear's median gain was $10.34 at standard costs and $9.45 at higher costs. Its worst loss across both settings was $70.33. No simulation reached $4,000 with all positions closed. The highest such balance across both batches was $1,282.78, from EGuard in the first batch.

## What changed

All runs used archived MT5 XAUUSD-STDc, $1,000 equivalent starting capital and 1:500 modeled leverage. At entry, gross exposure was limited to four times the sizing balance or less. Planned stop budgets were at most 3.5% per order, 4% for the open portfolio and 4% per day. Bear's largest planned single-order exposure to its stop was 2.14% and its largest combined stop risk was 2.17%. In a separate adverse 2% jump test its largest immediate equity loss was 8.08%. These budgets cannot cap every realized loss.

Decisions used completed candles, with entries allowed from 09:00 to 11:59 and 15:00 to 18:59 broker time. Management continued through the break. The account could add positions in the same direction. No experiment opened opposing positions simultaneously.

1. **Separate buy and sell accounts.** E03Q buys lost $10.49 inside the shared account and made $1.77 in isolation. Sells earned $300.36 inside the shared account and $272.00 in isolation. Shared entry limits, account balances and daily pauses changed later fills. Adding the results from two isolated accounts would overstate the starting capital.
2. **Buy confirmation.** The three replacement strategies tested a bullish reversal after a support sweep, a retest of broken resistance, and an uptrend breakout. All three lost money on the buy side, including the breakout with M5, M15, H1 and H4 confirmation. Adding these signals to the original entries increased trades from 296 to 720 and turned a $289.88 gain into a $24.30 loss.
3. **Sell confirmation.** Bear required a bearish M1 and M5 close and a bearish M15 or M30 close. This retained 482 of 624 original sell proposals. Bear beat E03Q on all 20 spread comparisons across the full and July periods. However, the 91 filled standard-cost shorts it filtered out would have made $2.84. Ten additional trades contributed $42.22. Removing the three dates with the biggest relative gains leaves Bear $1.99 behind E03Q, holding all other trades fixed. [Trade-by-trade explanation](bear/BEAR.md)
4. **Trailing stops.** The original starts at 1.75 times the initial stop distance in profit with a gap of two average true ranges (ATR). Early uses 1 and 1.25 ATR, late uses 2.25 and 2.5 ATR. Stops can tighten only when the level covers modeled exit costs. TrailPair used early buy and late sell trails. It gained $10.02 over E03Q in the main replay but had higher drawdown, losses in 2025, and fewer profitable simulated paths at both costs. Keep the original settings for the next comparison.
5. **Independent limits.** BuyRisk halved the buy risk and gross exposure limits. SellRisk used 75% of the original limits on sells. BuyRisk cut historical drawdown to 3.47% but lagged E03Q on every July spread comparison. The main combined test, Split, grouped the replacement entries, Bear confirmation, TrailPair exits and both risk cuts. Its 523 buys lost $115.21. Its 123 sells gained $132.10. Split passed two of nine checks.

## All 20 prespecified accounts

The full historical period covers February 2 through December 22, 2026. The older test used 80 archived sessions in the August 25–December 31, 2025 date range. Each net pair is standard / higher cost in USD. Trade counts, buy / sell contributions and peak-to-trough equity drawdown use the full standard-cost run. The restart count is the number of 42-session windows profitable at both costs out of 84. These overlap heavily. The last column counts the [nine research criteria](PLAN.md) passed against E03Q. The score has no probability interpretation. Figures round independently.

| Model | Buys / sells | Buy / sell net | Full net | Drawdown | July restart net | 2025 net | Restarts | Checks |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| E03Q | 96 / 200 | -10.49 / +300.36 | +289.88 / +228.51 | 3.75% | +55.71 / +45.66 | +12.18 / +3.73 | 53 | — |
| EGuard | 93 / 200 | -4.52 / +358.38 | +353.86 / +294.26 | 5.77% | +71.02 / +51.01 | +2.47 / -5.70 | 45 | 4 |
| BuyOnly | 152 / 0 | +1.77 / +0.00 | +1.77 / +5.96 | 5.60% | +38.46 / +30.33 | +11.07 / -9.31 | 78 | 3 |
| SellOnly | 0 / 216 | +0.00 / +272.00 | +272.00 / +215.32 | 3.96% | +19.17 / +17.33 | -15.06 / -0.56 | 40 | 3 |
| Reversal | 344 / 201 | -76.20 / +185.18 | +108.98 / +62.96 | 6.56% | -14.66 / -28.98 | -11.97 / -2.98 | 22 | 1 |
| Retest | 94 / 207 | -85.36 / +225.73 | +140.38 / +65.33 | 6.41% | -35.14 / -32.41 | -28.65 / -10.20 | 6 | 1 |
| Trend | 103 / 182 | -96.42 / +270.57 | +174.15 / +102.77 | 6.92% | -22.45 / -23.77 | -58.26 / -50.19 | 23 | 1 |
| BuyMix | 481 / 173 | -147.22 / +99.83 | -47.40 / -52.22 | 10.08% | -60.74 / -48.26 | -66.84 / -45.55 | 3 | 1 |
| AddBuys | 558 / 162 | -136.14 / +111.84 | -24.30 / -24.74 | 9.03% | -46.14 / -27.79 | -63.80 / -34.57 | 12 | 1 |
| Bear | 101 / 113 | +19.37 / +313.40 | +332.78 / +279.97 | 3.86% | +65.46 / +59.18 | +8.45 / +2.86 | 66 | 7 |
| EntryPair | 495 / 128 | -129.64 / +97.22 | -32.42 / -27.85 | 11.22% | -61.38 / -34.59 | -73.01 / -50.65 | 9 | 1 |
| BuyEarly | 98 / 206 | -15.74 / +293.14 | +277.40 / +220.36 | 3.73% | +49.71 / +41.67 | -9.95 / -5.27 | 58 | 3 |
| BuyLate | 93 / 201 | -21.91 / +301.71 | +279.80 / +223.66 | 3.75% | +47.15 / +41.58 | +12.49 / +3.73 | 53 | 4 |
| SellEarly | 105 / 201 | -19.83 / +145.81 | +125.98 / +140.72 | 5.55% | +28.70 / +41.87 | +6.45 / -2.50 | 58 | 2 |
| SellLate | 96 / 201 | -10.42 / +302.23 | +291.81 / +248.65 | 3.77% | +57.90 / +53.19 | +9.43 / -4.75 | 57 | 4 |
| TrailPair | 98 / 206 | -15.61 / +315.50 | +299.89 / +238.98 | 4.09% | +69.60 / +49.19 | -12.71 / -7.18 | 63 | 4 |
| BuyRisk | 98 / 199 | -5.38 / +303.56 | +298.18 / +245.64 | 3.47% | +45.24 / +45.43 | +4.84 / +7.46 | 59 | 7 |
| SellRisk | 98 / 204 | -13.51 / +177.22 | +163.71 / +84.00 | 5.71% | +50.17 / +45.02 | +7.27 / -0.38 | 55 | 3 |
| RiskPair | 100 / 203 | -5.56 / +186.43 | +180.87 / +127.32 | 5.36% | +40.67 / +38.97 | -0.43 / +3.37 | 59 | 3 |
| Split | 523 / 123 | -115.21 / +132.10 | +16.89 / +1.14 | 6.16% | -33.43 / -23.73 | -44.35 / -23.14 | 18 | 2 |

**Bear and BuyRisk each passed seven checks.** Both failed the recorded quote requirement. Bear also exceeded E03Q's historical drawdown by 0.11 percentage points. BuyRisk fell short on the July restart. No strategy passed all nine.

A useful check on dependence between the 84 windows is to use only the first two nonoverlapping windows from July. Bear earned $36.36 / $23.42 in the first one and lost $5.82 / $8.00 in the second. BuyOnly led the overlapping windows with 78 wins but earned only $1.77 in the full standard replay and lost money at higher costs in the older archive.

[Account results](history.csv) · [Contributions](components.csv) · [Monthly net](monthly.csv) · [Trade effects](effects.csv) · [Rolling windows](window-summary.csv) · [Spread shifts](spread.csv) · [Signal checks](signals.csv)

## Where the strategies struggled

**Recorded quotes.** The same 6,416,280 bid and ask observations over 15 sessions from December 4–24, 2026 were replayed at fixed timing and 64 variable timings per cost. These dates partly overlap the candle sample. No account made money on the same schedule at both cost levels. Of the 2,600 main replays, 71 were positive, and each gain disappeared if we subtracted the best day without changing other trades. Every active sell stream lost money. At variable timing the standard / higher medians were −$21.24 / −$10.03 for E03Q and −$22.36 / −$10.41 for Bear. Cost changes alter which trades qualify and the sizes that fill. They can reduce losses by skipping trades.

**Alternative price paths.** The main sample used 48 sequences from archived prices, each transformed into 12 conditions. Among 23,040 account replays, 16 had no trades and were counted as zero profit. Bear was profitable at both costs on 335/576 paths, compared with 322 for E03Q, 329 for BuyRisk, 297 for EGuard and 179 for Split. Only 159/576 Bear paths earned money in both 21-session halves at both costs. Bear's count was 12/48 in quiet ranges and 13/48 with randomized direction. The gain over E03Q came from the longer blocks. The paths share historical inputs, so these frequencies cannot predict live success rates.

**Costs.** The candle tests used spreads of $0.22 / $0.32 per ounce, adverse slippage of $0.10 / $0.20 per fill and fees of $0.07 / $0.14 per ounce per round trip. The spread tests shifted each setting by up to two cents. Quote tests used recorded spreads. Modeled fills may differ from actual fills, especially when liquidity changes. [NFA guidance on hypothetical performance](https://www.nfa.futures.org/rulebooksql/rules.aspx?RuleID=9025&Section=9) explains the limits of modeling slippage and liquidity.

## One exploratory combination

After the primary tests, we combined Bear's sell confirmation with BuyRisk's reduced buy limits as BearRisk. It retained the original exits. This was selected after seeing the main results and has a [separate plan](combo/PLAN.md).

- The full replay made $326.38 / $282.60, with 4.35% standard drawdown. The July restart made $47.60 / $46.76 and 46 of 84 windows were profitable at both costs. On the 2% adverse jump the worst immediate equity loss was 8.09%. All 130 recorded-quote runs lost money. Variable timing medians were −$23.40 / −$8.12.
- On 384 additional paths from 32 new five-session-block sequences and 12 transformations, BearRisk was profitable at both costs on 203 paths, Bear on 197, BuyRisk on 191 and E03Q on 185. BearRisk had the smallest worst drawdown at 7.27%. Bear earned more under higher costs at the median ($5.34 versus $3.63) and finished both halves profitable more often (90 versus 82). This batch reused archived source days and did not include the longer-block design.

[Additional scenarios](combo/PATHS.md) · [Historical results](combo/history.csv) · [Quote replays](combo/quotes.csv) · [Jump losses](combo/gaps.csv) · [Spread tests](combo/spread.csv) · [Restarts](combo/windows.csv)

## Forward comparison and reproducibility

The [offline checker](../../../scripts/research/m1_directional_forward.py) verified the [frozen code and plans](forward-lock.json) and reproduced all 42 fixed-timing quote results. It found zero eligible independent demo sessions. The earliest eligible broker date is December 30, 2026. When run with saved and verified demo captures, it evaluates the first 21 and 42 completed sessions, checks earlier fills for changes, and reports fixed and variable timing results. It does not connect to MT5, collect prices or send orders.

Use the project Python environment with the archived inputs from the repository root. The [strategy implementation](../../../scripts/research/m1_directional.py) provides the common entry and management rules. Run scripts from `scripts/research` in this order.

1. Run `m1_directional_history.py`, `m1_directional_markets.py`, `m1_directional_quotes.py` and `m1_directional_gaps.py` for the primary data.
2. Run `m1_directional_audit.py` and `m1_directional_bear.py` for the checks and trade effects.
3. Run `m1_directional_combo.py` and `m1_directional_combo_markets.py` for the exploratory comparison. Run `m1_directional_view.py` to build the standalone dashboard.
4. Run `m1_directional_forward.py --rehearse` to reproduce the fixed controls. Run it without arguments to check eligible saved demo data against the existing lock.
