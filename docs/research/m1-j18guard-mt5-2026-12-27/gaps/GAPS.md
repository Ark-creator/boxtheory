# J18 entry and exposure study | Sudden gaps

**K03-P35 met the 10% gap-loss threshold.** A 2% adverse jump erased up to 8.09% of pre-jump equity in the model. The J18 reference lost up to 8.10%. These are independent shocks to the original holdings. The figures measure exposure separately from historical drawdown.

| Strategy | Trades | Peak at order | Peak while held | 0.5% gap | 1% gap | 2% gap | Warnings at 2% | Nonpositive at 2% |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| J12D1-P35 | 321 | 4.00× | 4.06× | 2.03% | 4.06% | 8.11% | 0 | 0 |
| G15D4-P35 | 371 | 4.00× | 4.03× | 2.02% | 4.03% | 8.06% | 0 | 0 |
| J18-P35 | 325 | 4.00× | 4.05× | 2.03% | 4.05% | 8.10% | 0 | 0 |
| K03-P35 | 237 | 4.00× | 4.05× | 2.02% | 4.05% | 8.09% | 0 | 0 |

The gap columns give the largest immediate loss for each shock size. Warnings count minutes when stressed equity reaches or falls below 20% of held margin, including nonpositive marks. Consecutive minutes can involve the same positions.

At submission the gross multiple divides total ask value including the new order by the smaller of balance and equity. While held it divides current bid value by net liquidation equity. Costs and price movements can lift the second measure above the order limit.

## Risk checks at submission

| Strategy | 4× cap | 2× cap | 1× cap | 0.5× cap | Orders constrained by cap | Trades tightened | Stop changes |
|---|---:|---:|---:|---:|---:|---:|---:|
| J12D1-P35 | 321 | 0 | 0 | 0 | 312 of 321 | 0 | 0 |
| G15D4-P35 | 83 | 208 | 75 | 5 | 362 of 371 | 91 | 289 |
| J18-P35 | 325 | 0 | 0 | 0 | 317 of 325 | 69 | 228 |
| K03-P35 | 237 | 0 | 0 | 0 | 232 of 237 | 35 | 131 |

The four cap columns count fills by the ceiling applied at submission. We count an order as constrained when the ceiling reduces the quantity before rounding down to 0.01 lots. Under the 2% jump, every active stop was crossed at 4,794 of 4,796 exposed minute opens for K03-P35. The test assumes no fill at a price skipped by a jump.

## Method and checks

The base candle replay covers 231 MT5 sessions from February 2 to December 22, 2026. Each account starts at $1,000 with 1:500 margin on entry quotes. After opening exits, stop changes and new fills, before each minute’s high and low, we record the entire open portfolio. For each test we start from a fresh copy and jump the bid down for buys or up for sells, rounded outward to cents. The ask stays $0.22 higher. Equity marks before and after the jump use each ticket’s executable side, with $0.10 adverse movement per fill and a $0.07 round-trip fee per ounce.

We checked the selected filter on all 1,279 proposed entries against closed prices. It excluded 0 for insufficient range and 272 for opposition. We rebuilt sizing and stop decisions from completed candles and the pre-order account. The three reference ledgers matched their original engine. All nine reference gap summaries matched prior results. Larger gaps, wider spreads and delayed fills could cause larger losses. These tests estimate neither probabilities nor broker liquidation outcomes.

[Summary](summary.csv) · [Worst observations](extremes.csv) · [Flagged minutes](incidents.csv)

Reproduce with the private archives and `scripts/research/m1_j18guard_gaps.py`.
