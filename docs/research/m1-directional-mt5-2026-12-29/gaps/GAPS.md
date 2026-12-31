# Sudden adverse gold moves by trade direction

The largest equity loss on a 2% jump was 6.03% for Split and 8.08% for E03Q. The research limit is 10%.

Each column gives the largest immediate loss as a share of equity just before a hypothetical move. The last two columns split the 2% test by the side held. A dash indicates no open position on that side.

| Account | Buys | Sells | Peak held | 0.5% gap | 1% gap | 2% gap | Buy at 2% | Sell at 2% |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| E03Q-P35 | 96 | 200 | 4.04× | 2.02% | 4.04% | 8.08% | 8.02% | 8.08% |
| EGuard-P35 | 93 | 200 | 4.05× | 2.02% | 4.05% | 8.10% | 7.99% | 8.10% |
| BuyOnly-P35 | 152 | 0 | 4.01× | 2.00% | 4.01% | 8.02% | 8.02% | — |
| SellOnly-P35 | 0 | 216 | 4.06× | 2.03% | 4.06% | 8.12% | — | 8.12% |
| Reversal-P35 | 344 | 201 | 4.04× | 2.02% | 4.04% | 8.08% | 5.96% | 8.08% |
| Retest-P35 | 94 | 207 | 4.05× | 2.03% | 4.05% | 8.10% | 8.02% | 8.10% |
| Trend-P35 | 103 | 182 | 4.07× | 2.03% | 4.07% | 8.14% | 8.03% | 8.14% |
| BuyMix-P35 | 481 | 173 | 4.02× | 2.01% | 4.02% | 8.03% | 8.03% | 8.00% |
| AddBuys-P35 | 558 | 162 | 4.02× | 2.01% | 4.03% | 8.05% | 8.05% | 7.97% |
| Bear-P35 | 101 | 113 | 4.04× | 2.02% | 4.04% | 8.08% | 8.02% | 8.08% |
| EntryPair-P35 | 495 | 128 | 4.03× | 2.01% | 4.03% | 8.05% | 8.05% | 7.97% |
| BuyEarly-P35 | 98 | 206 | 4.05× | 2.02% | 4.05% | 8.10% | 8.01% | 8.10% |
| BuyLate-P35 | 93 | 201 | 4.03× | 2.01% | 4.03% | 8.05% | 8.00% | 8.05% |
| SellEarly-P35 | 105 | 201 | 4.04× | 2.02% | 4.04% | 8.07% | 8.03% | 8.07% |
| SellLate-P35 | 96 | 201 | 4.04× | 2.02% | 4.04% | 8.09% | 8.01% | 8.09% |
| TrailPair-P35 | 98 | 206 | 4.03× | 2.02% | 4.03% | 8.07% | 8.00% | 8.07% |
| BuyRisk-P35 | 98 | 199 | 4.05× | 2.02% | 4.05% | 8.09% | 4.00% | 8.09% |
| SellRisk-P35 | 98 | 204 | 4.00× | 2.00% | 4.00% | 7.99% | 7.99% | 6.05% |
| RiskPair-P35 | 100 | 203 | 3.03× | 1.51% | 3.03% | 6.05% | 4.00% | 6.05% |
| Split-P35 | 523 | 123 | 3.01× | 1.51% | 3.01% | 6.03% | 4.00% | 6.03% |

## Position and stop checks

Split halves the buy risk budget and gross ceiling and uses 75% of both limits for sells. The corresponding maximums at entry are 2× and 3×. While held, exposure uses bid value divided by net liquidation equity and can exceed the initial limit.

Split changed buy stops 436 times and sell stops 61 times. Its buy stops can tighten at 1R using a 1.25 ATR gap. Sell stops can tighten at 2.25R using 2.5 ATR. One R is the initial stop distance.

We checked every initial bracket, lot size, combined and daily budget, open quantity and stop change against the standard-cost replay. Both controls matched all three earlier tests.

## Method

Each account started at $1,000 with 1:500 leverage over 231 MT5 sessions from February 2 to December 22, 2026. Positions remained under management during the midday entry break.

After opening fills and stop updates, we shocked each exposed minute separately before the high and low. Bids moved against the position, rounded outward to cents. The spread stayed at $0.22, slippage at $0.10 per fill and fees at $0.07 per ounce round trip. A jump may cross a stop. Adjacent observations overlap. These hypothetical losses measure exposure without estimating odds or actual liquidation prices.

[Summary](summary.csv) · [Worst observations](extremes.csv) · [Margin warnings](incidents.csv)

Reproduce with the saved archives, history, trades and stops by running `mt5_bridge\.venv\Scripts\python.exe -B scripts\research\m1_directional_gaps.py` from the project root.
