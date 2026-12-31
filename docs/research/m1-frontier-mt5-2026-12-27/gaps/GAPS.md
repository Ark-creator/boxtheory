# Gold M1 | Exposure to a sudden price gap

**These shocks measure exposure.** Each row takes the largest simulated percentage loss from a separate adverse price jump at every minute open with positions. The table gives neither historical drawdown nor the probability of a future gap.

Each account starts at $1,000 on February 2, 2026. The underlying MT5 candle replay ends December 22 after 231 sessions. The last two columns describe the 2% shock. The worst dollar loss and lowest equity can occur at different times.

| Code | Held minutes | Peak exposure | 0.5% gap | 1% gap | 2% gap | Largest dollar loss | Lowest equity |
|---|---:|---:|---:|---:|---:|---:|---:|
| S06 | 4,837 | 27.39× | 13.70% | 27.39% | 54.78% | $977.78 | $688.12 |
| P12 | 4,761 | 27.40× | 13.70% | 27.40% | 54.80% | $997.94 | $652.54 |
| W6 | 5,207 | 30.89× | 15.45% | 30.90% | 61.79% | $990.21 | $559.68 |
| B02 | 4,794 | 39.93× | 19.97% | 39.93% | 79.86% | $1,288.29 | $312.49 |
| B18 | 5,109 | 30.90× | 15.46% | 30.91% | 61.81% | $1,259.92 | $661.02 |
| U04 | 4,801 | 30.90× | 15.46% | 30.91% | 61.81% | $1,295.00 | $693.02 |
| U01 | 5,542 | 6.05× | 3.03% | 6.05% | 12.10% | $213.93 | $892.52 |
| T01 | 5,634 | 6.06× | 3.03% | 6.06% | 12.11% | $224.09 | $892.52 |

At 2026-06-15 10:34 broker time, B02 held 14.36 lots. A sudden move in the bid from $4,314.58 to $4,228.28 would have reduced net liquidation equity from $1,551.76 to $312.49. The modeled stop was crossed. A stop budget relies on the price available at execution.

U01 and T01 cap order-time exposure at six times the sizing basis for B02 and B18, respectively. The table measures current bid value of all remaining lots divided by net liquidation equity. Price changes and immediate trading costs can move this ratio above an order-time limit.

## How to read the results

- We took each snapshot after opening exits, expiry, partial sales and new orders, before intraminute highs and lows. Every fill, remaining quantity and held minute reconciles with a separate replay of the original ledger.
- Each independent shock moves the bid down for buys or up for sells, rounding the move up to a whole cent. The ask stays $0.22 above the bid. We value every open ticket as if liquidated at the first available bid for longs or ask for shorts, including $0.10 adverse movement per fill and a $0.07 round-trip fee per ounce. The entry already includes its fill cost. Both marks include the exit costs, so the difference isolates the price move.
- A jump can cross a protective stop. No execution at skipped prices is assumed. Positions whose stops remain intact are also marked at the stressed quote. No shock carries forward. The model does not simulate spread widening, delayed fills or a broker liquidation sequence.
- Margin uses original executable entry quotes and remaining lots at 1:500. The warning count flags stressed net equity at or below 20% of held margin before liquidation. This is a model diagnostic. Adjacent observations often represent the same tickets.

[Exposure counts and extrema](summary.csv) · [Individual worst cases](extremes.csv)

In the CSV files, lost_pct uses pre-shock equity as the denominator, post_net is stressed equity less $1,000, and remaining_pnl is the net result of liquidating only the open quantities. Reproduce with scripts/research/m1_frontier_gap.py after freezing the candidate selection.
