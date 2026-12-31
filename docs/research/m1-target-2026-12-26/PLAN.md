# XAU/USD M1 · The $2,000 target

Start each account at $1,000 equivalent with 1:500 leverage. Preserve the 0.50% planned stop budget per entry, individual stops, maximum of ten open positions, ten entries per day and halt on three losing exits. Keep both buys and sells. The aim is to test how often a balance can reach $2,000 over one or two months without increasing risk. No deposits, withdrawals, doubling of lot sizes after losses or automatic hedge pairs.

Use the previous Covered benchmark and LossHedge comparison. Predefine ten changes against Covered. All use completed bars, the original stop and support/resistance target adjustment. A 60-minute maximum still closes positions by 19:30 broker time.

| Test | Extra entry condition | Maximum minutes | Target cap |
|---|---|---:|---:|
| 01 | Directional M1 body at least half ATR, close in outer quarter | 30 | 3R |
| 02 | Last completed M5 candle in trade direction | 30 | 3R |
| 03 | M1 SMA25 above SMA50 for buys, below for sells | 30 | 3R |
| 04 | All-in estimated cost ≤12% of planned stop loss | 30 | 3R |
| 05 | Net room to target at least twice planned loss | 30 | 3R |
| 06 | Unchanged | 60 | 3R |
| 07 | Unchanged | 60 | 4R |
| 08 | Test 04 cost condition | 60 | 4R |
| 09 | Test 05 room condition | 60 | 4R |
| 10 | Both tests 02 and 04 | 60 | 4R |

The quote filters reserve $0.27 per ounce for both fills and fees. Stop risk and target room use the executable entry quote, so the spread is already represented in the bracket. The cost share numerator includes the spread, both adverse fills and fee. Keep the quote filters fixed under simulated fee shocks. Base spread is $0.22. Test a hypothetical cheaper $0.16 spread, $0.24 and $0.32 spreads, doubled fees and slippage, and a causal spread proxy based on the prior completed minute. The proxy is a sensitivity test. No cheaper broker or execution is assumed available.

Measure complete rolling calendar months starting at every broker session (start inclusive, anniversary exclusive, clipped at month end). Each fresh simulation compounds with 0.01 lot increments. Include sessions with no trades. Report both whether the balance ever reaches the target and the distribution of ending balances. Overlapping windows are dependent. Verify extreme and median windows by replaying original minutes.

Compare net profit, hit rate, trade count, average winner, costs and equity drawdown over February 2 through December 22, 2026. Check early and late subperiods, January, eight sessions of recorded quotes, and matched July–August broker and Twelve Data bars. Include every test. For a potential research replacement require higher base net and no worse drawdown than Covered, both directions traded, at least 100 trades and positive net under $0.32 spread, doubled costs, both chronological subperiods and both alternate feed spreads. All dates have been used before, so even passing is insufficient evidence for live deployment.
