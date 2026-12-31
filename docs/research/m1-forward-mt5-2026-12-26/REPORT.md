# MT5 gold | Continuous account validation

**Fresh validation is pending.** There was no separate demo terminal or new capture when this report was prepared on December 26, 2026. The results below are an engineering check on the same 15 broker sessions from December 4–24. No new trading evidence was added.

[Explore daily balances](index.html) · [Four simulated accounts](historical-check.csv) · [Daily breakdown](continuous-days.csv)

## Why daily results must carry over

Each of the four fixed setups starts at $1,000 with 1:500 modeled leverage and keeps its balance and loss streak across days. The daily trading pause resets at the start of each broker day. Replaying each day independently also clears the loss streak and resets the balance, changing the strategy. The last column illustrates the effect of that mistake.

| Setup | Trades | Continuous net | Ending balance | Equity drawdown | Sum of daily reset tests |
|---|---:|---:|---:|---:|---:|
| S06 / E0 · Daily pause | 17 | −$46.82 | $953.18 | 8.47% | +$12.92 |
| F04 / E2 · Skip large candles, refresh at equal or better price | 13 | −$46.09 | $953.91 | 5.34% | −$33.98 |
| S06 / E3 · Daily pause, tighter quote refresh | 14 | −$28.15 | $971.85 | 5.49% | +$32.48 |
| F02 / E3 · Avoid choppy moves, tighter quote refresh | 10 | +$41.74 | $1,041.74 | 3.59% | +$33.55 |

The earlier study used continuous accounts. Its results remain unchanged. On December 14 the S06 / E0 account brought forward two losing exits. It risked 0.50% on the next trade and earned $13.38. A fresh account on that day earned $54.68. This is why a daily export must be combined with previous exports before measuring returns.

F02 / E3 was profitable in the main replay, then lost $32.69 when a refreshed request required an extra check. In the prior sensitivity study it lost $12.34 when December 14 entries were omitted. No case reached the study minimum of 20 main fills. The 15 sessions are too few to establish consistent profitability.

## What was verified

The rehearsal split the historical 6,416,280 quotes into daily pieces in memory and reassembled them. It retained the first 35 calendar days of indicator warmup and checked overlapping histories. Across four setups and four timing or cost scenarios the 197 simulated fills and 407 request records matched the previous study exactly. Each of the 15 successive replays preserved every earlier fill and request. These counts include repeated market events across simulations.

Main timing uses 150 ms for the price check and 250 ms in transit. A separate recheck adds 150 ms for refreshed requests. The cost stress doubles slippage and fees. All results include modeled costs. Actual broker execution speed was not measured. No account was connected and no orders were placed.

## How the next observation works

The four setups are fixed. Only completed verified XAUUSD-STDc demo sessions dated after December 26 enter the new comparison. Scan all completed captures from the existing project observer with the following command from the project root.

```powershell
& mt5_bridge/.venv/Scripts/python.exe -B scripts/research/m1_forward.py
```

The command is offline. With no eligible data it reports pending. With captures it checks the archive manifests, quotes, broker calendar and overlapping candle history, then replays the entire series once per setup and scenario. Duplicate dates, missing broker sessions and inconsistent prior history stop the comparison. An incomplete capture without a manifest is ignored. Days without trades stay in the daily series.

For captures stored elsewhere use `--demo` followed by all consecutive folder paths. The project saves each comparison in a separate private results folder with an HTML chart, daily balances, scenario results and available trade records. The option `--rehearse` reproduces the historical engineering check separately. No automatic collection, live trading or scheduled job was enabled.

Review continuous net profit, equity drawdown, nonoverlapping five-session blocks, timing and higher costs once fresh data exists. Reaching the sample floor alone is insufficient evidence for live trading.
