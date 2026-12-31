# Gold M1 · Ten strategy experiments

**No variant passed every historical check. Keep real-money trading off.** The strongest two results answer different questions. L21 R02 earned the highest simulated profit but suffered a 39.61% equity drawdown. WF1 R10 brought drawdown below 20% under ordinary candle costs, then exceeded 20% under doubled fees and slippage. The signal and execution changes need independent validation.

[Interactive comparison](index.html) · [Test plan](PLAN.md) · [All results and failed checks](summary.csv)

## Main results

Each simulation started with $1,000 and modeled 1:500 leverage on archived MT5 XAUUSD-STDc data. Candle results cover 231 sessions from February 2 through December 22, 2026. The final column is a separate $1,000 replay on 15 sessions of recorded quotes from December 4–24. It applies a 150 ms price check followed by 250 ms of simulated transmission. The dates overlap. Do not add the results.

| Strategy and change | Candle net | Max equity drawdown | Drawdown with doubled fees and slippage | Winning weeks / 47 | Quote net |
|---|---:|---:|---:|---:|---:|
| L21 original at 2% | +$1,520.54 | 37.82% | 53.20% | 22 | −$115.29 |
| L21 R02 · Retest BUY breakouts | +$1,705.94 | 39.61% | 49.94% | 21 | −$96.65 |
| L21 R05 · Adaptive sizing and both 3% limits | +$611.07 | 17.84% | 21.43% | 23 | −$44.56 |
| WF1 original at 2% | +$1,192.49 | 34.81% | 40.56% | 23 | −$77.58 |
| WF1 R08 · Risk controls, quote refresh and trailing | +$766.18 | 20.81% | 21.53% | 22 | +$16.81 |
| WF1 R10 · R08 with BUY retest | +$691.30 | 17.67% | 20.72% | 20 | −$5.71 |

WF1 R10 was the primary combined test. It made 344 trades, 129 buys and 215 sells. It had 20 positive weeks, 26 negative weeks and one flat week. Its median week lost $1.54. It earned $424.02 under doubled slippage and fees. Its highest combined planned exposure was 2.99% of the sizing balance, and the worst day closed down 2.79%. These limits apply to new entries. Gaps and slippage can increase actual losses.

## What changed

1. **BUY confirmation.** L21's original 80 breakout buys lost $347.72 in aggregate. R01 required an additional bullish M30 close. Its 49 breakout buys lost $523.75. R02 waited one minute for a bullish retest of resistance. Its 10 breakout buys earned $227.81. This change looked stronger on L21 candles than on recorded quotes. The small trade count limits what can be inferred.
2. **Sizing.** R03 risked 1% normally and 2% on signals with aligned closed candles across timeframes. R04 reduced risk to 0.75% after one losing exit and 0.50% after two or more, until a profitable exit. R05 added the 3% portfolio and daily budgets. WF1 R05 earned $446.27 and had 19.18% drawdown, but its median week was negative and higher-cost drawdown reached 20.09%. Under R10 the WF1 account used the full 2% tier on only 23 of 344 trades.
3. **Execution.** R06 permitted one small quote change on a flat book. It recomputed the lot size, stop and target before submission. On the same 15-session quote test this lifted WF1 from −$77.58 to +$0.33. An additional check erased the gain. Candle results for R06 match the control because candles cannot reveal these subsecond changes.
4. **Trailing stops.** R07 tightened stops once trades moved 1.5 times their initial stop distance in favor. It used two completed ATR14 units of distance. It raised WF1 profit to $1,414.66 but drawdown rose to 36.89%. For L21, profit fell to $664.72 and drawdown rose to 50.69%.
5. **Combined tests.** R08 kept the original entries. R09 added M30 confirmation. R10 used retests. With WF1, R08 performed best among those three on the combined quote check. Its 12 trades included six fills on refreshed quotes. Its positive $16.81 became a $34.90 loss when refreshes required an additional 150 ms check. It earned $13.06 on December 4–15 and lost $4.41 on December 16–24, each restarted at $1,000.

No variant had more winning weeks than losing weeks. The extra check and the small number of completed trades were also significant obstacles. These are scenario results. The delays are assumed, and no live broker latency or fill quality was measured. The [MT5 testing guide](https://www.metatrader5.com/en/terminal/help/algotrading/testing) describes the distinction between historical optimization and forward testing.

## Chronological selection and short holding periods

The choice made from February–June using median weekly return selected L21 R05 and WF1 R03. The July 1–December 22 restarts earned $187.21 and $127.35 respectively. Both fell short of the overall screen. The early choices differ from R08 and R10. These dates have already been used for strategy design and are not an independent holdout.

A secondary test restarted the two early choices and R08 and R10 for each family from every complete calendar start. Each run recomputed signals, position sizes, streaks and daily controls from a flat $1,000 account with the historical monthly choices fixed. None of the 2,394 one- and two-month runs reached $2,000 in closed balance.

| Two-month test | Worst finish | Median finish | Best finish | Losing periods / 189 |
|---|---:|---:|---:|---:|
| L21 R05 | $855.42 | $1,060.88 | $1,357.09 | 50 |
| L21 R08 | $794.95 | $1,034.32 | $1,388.04 | 65 |
| L21 R10 | $819.05 | $1,056.62 | $1,336.16 | 54 |
| WF1 R03 | $739.41 | $1,074.86 | $1,429.73 | 49 |
| WF1 R08 | $832.57 | $1,053.99 | $1,392.98 | 51 |
| WF1 R10 | $839.16 | $1,053.99 | $1,359.44 | 59 |

These overlapping periods share trades. Their counts do not establish the probability of future profit.

## Fresh validation remains pending

The last verified quote archive contains 6,416,280 MT5 ticks through December 24. No later verified broker capture was available. Earlier 2025 and January 2026 data had previously been studied and informed WF1 selection. We did not count them as new validation. On the separate 80-session 2025 check, L21 R02 earned $203.15, R05 lost $119.42 and R10 earned $117.76.

The offline demo replay accepts a checksum-verified XAUUSD-STDc capture from the existing demo observer. It rejects overlap, uses the earlier 60-session rule selection process for new months, and saves fresh results separately. It compares the original, the two early picks in their respective families, R08 and R10. The ranking logic reproduced all seven previously checked June–December choices. The complete new-data path still needs a matching capture with continuous history.

The project commands are `mt5_bridge/.venv/Scripts/python.exe -B scripts/research/m1_adaptive.py` to repeat historical runs and `mt5_bridge/.venv/Scripts/python.exe -B scripts/research/m1_adaptive.py --demo <verified-capture-folder>` to evaluate a later demo archive. These scripts run locally. No expert, account configuration or order was modified.

## Audit files

[Early choices](selection.csv) · [Candle runs](candles.csv) · [Weekly results](weekly.csv) · [Candle trades](trades.csv) · [Quote runs](ticks.csv) · [Order requests](requests.csv) · [Quote trades](tick-trades.csv) · [Rolling summaries](window-summary.csv) · [L21 restarts](windows-L21.csv) · [WF1 restarts](windows-WF1.csv)
