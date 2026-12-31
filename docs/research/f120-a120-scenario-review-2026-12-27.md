# F120 and A120 across 12 gold market conditions

**Neither strategy was consistently profitable.** F120 made money more frequently. A120 reduced drawdown on 1,087 of 1,152 matched paths at standard costs. Both lost money on the same 518 paths at standard costs and on 624 at higher costs.

## What the two studies tested

We checked the existing [first study](m1-j18size-mt5-2026-12-27/REPORT.md) and [second study](m1-j18turn-mt5-2026-12-27/REPORT.md). The two sets of 576 simulated histories had distinct price fingerprints, with each strategy and cost setting paired on identical prices. All accounts started with $1,000 and used modeled 1:500 leverage on MT5 XAUUSD-STDc. F120 kept a 12× gross exposure ceiling. A120 varied its ceiling up to 12×.

Each path covers 42 sessions. The studies reused 96 underlying sequences of archived dates in 12 transformations. For each condition, 64 paths reshuffled short blocks and 32 joined pairs of 21-session blocks. Pooled results count each path once per strategy and cost. The market conditions and their frequencies were chosen for testing, so these percentages cannot estimate future odds.

| Result across 1,152 paths | F120 | A120 |
|---|---:|---:|
| Profitable at standard costs | 555 (48.2%) | 445 (38.6%) |
| Profitable at higher costs | 432 (37.5%) | 391 (33.9%) |
| Profitable on the same path at both costs | 393 (34.1%) | 312 (27.1%) |
| Both 21-session halves profitable at standard costs | 290 (25.2%) | 205 (17.8%) |
| Median net at standard costs | −$6.50 | −$19.81 |
| Median net at higher costs | −$38.31 | −$20.81 |
| Worst ending loss across both cost settings | −$335.11 | −$124.14 |
| Worst peak-to-trough equity drawdown across both settings | 36.83% | 17.66% |
| Highest balance observed with all positions closed | $1,920.74 | $1,700.35 |

F120's worst drawdown came in a rally followed by a decline. A120's came after a simulated jump and recoil. Neither strategy reached $2,000 with all positions closed on these paths. The historical 231-session net profits of $2,424.68 and $1,027.80 are from a much longer period.

## Median net profit per 42-session account in US dollars

| Price movement | F120 standard | F120 higher | A120 standard | A120 higher |
|---|---:|---:|---:|---:|
| Mixed blocks | +106.10 | +29.79 | +14.62 | -9.78 |
| Upward pressure | -34.41 | -63.93 | -15.18 | -30.97 |
| Downward pressure | -31.59 | -64.87 | -24.51 | -34.29 |
| Rally then decline | -38.14 | -73.82 | -37.21 | -34.41 |
| Decline then rally | -64.83 | -98.57 | -34.61 | -35.99 |
| Quiet range | -64.79 | -29.71 | -36.61 | -5.59 |
| Fast whipsaw | +57.02 | +51.17 | +2.42 | +0.92 |
| Alternating volatility | +13.69 | +3.48 | +0.23 | -11.21 |
| Jump and recoil | +79.32 | +5.99 | -1.44 | -15.15 |
| Jump and continuation | +51.02 | -15.83 | -3.34 | -16.85 |
| Quiet then breakout | +19.31 | -16.10 | -12.31 | -26.70 |
| Random direction | -81.67 | -108.56 | -47.05 | -45.99 |

The pooled median was positive at both cost settings in four conditions for F120 and one for A120. Splitting the short and long blocks and requiring a positive median in each at both costs left only fast whipsaws for F120 and no conditions for A120. A positive median still allows losing accounts.

The assumed spread, slippage per fill and round-trip fee per ounce were $0.22, $0.10 and $0.07 at standard costs, and $0.32, $0.20 and $0.14 at higher costs.

## Separate checks on execution and sudden jumps

On [15 recorded MT5 quote sessions](m1-j18turn-mt5-2026-12-27/quotes/QUOTES.md) from December 4–24, F120 lost $21.77 and A120 lost $45.56 with the main execution delay at standard costs. With 64 alternate delays F120 made a profit 20 times and A120 made a profit zero times. Neither made a profit at higher costs in any delay test. All timing tests reused the same quotes.

An [isolated adverse 2% jump](m1-j18turn-mt5-2026-12-27/gaps/GAPS.md) applied to the historical positions cost up to 24.43% of equity for F120 and 24.76% for A120. These losses measure the impact of skipping over stops. They are separate from the drawdowns above.

These replays cannot cover every possible sequence of prices, spreads, delayed fills or gaps. [NFA's guidance on hypothetical performance](https://www.nfa.futures.org/rulebooksql/rules.aspx?RuleID=9025&Section=9) explains why actual execution can differ. Neither strategy has demonstrated reliable results on fresh demo quotes in this review.

[First price manifest](m1-j18size-mt5-2026-12-27/prices.csv) · [First results](m1-j18size-mt5-2026-12-27/results.csv) · [Second price manifest](m1-j18turn-mt5-2026-12-27/prices.csv) · [Second results](m1-j18turn-mt5-2026-12-27/results.csv)
