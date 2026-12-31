# What changed when we separated the sizing rules?

These extra tests followed the main study. They use the same market history. We kept W07 and the [original ten checks](checks.csv) unchanged. The results help explain why the account outcomes differ. They do not qualify a new strategy for trading.

## Two reasons to cut size

The market rule cuts the cap to 2× during weak price movement relative to costs or unusually high volatility. The drawdown rule cuts it to 2× at a 4% fall from the peak closed balance. Removing a cut here leaves the cap at 4× in those conditions. We still prohibit increases in those states. The first comparison disables all increases.

| Active cuts | Full net | Max drawdown | Higher-cost full net | July net | Main quote net |
|---|---:|---:|---:|---:|---:|
| Neither, J18 | +$621.94 | 7.03% | +$400.49 | +$189.77 | −$9.62 |
| Market only | +$473.07 | 7.83% | +$333.58 | +$145.98 | −$6.27 |
| Drawdown only | +$485.31 | 6.22% | +$331.37 | +$103.54 | −$9.62 |
| Both, C04 | +$300.53 | 7.33% | +$247.56 | +$78.20 | −$6.27 |

At standard costs only the drawdown cut by itself reduced historical peak-to-trough loss relative to J18. The market cut accounted for the quote improvement. With both cuts turned off, adding W07 up to 4.8× lifted full net to $625.32 but lowered July net to $168.62 and worsened main quote net to −$12.48.

## Reversals, spikes and breakouts

The next comparison keeps both cuts and uses the 4.8× maximum. Each row restarts the whole account. We kept the original trigger priority, so an entry classified as a spike cannot fall through to the breakout rule when its increase is disabled.

| Allowed increases | Full net | July net | July at higher costs | Main quote net |
|---|---:|---:|---:|---:|
| None | +$300.53 | +$78.20 | +$50.80 | −$6.27 |
| Spike only | +$358.09 | +$78.20 | +$50.80 | −$6.27 |
| Reversal only | +$305.65 | +$83.70 | +$49.19 | −$6.27 |
| Breakout only | +$376.38 | +$87.15 | +$50.85 | −$8.96 |
| Breakout and spike, T48 | +$453.07 | +$87.15 | +$50.85 | −$8.96 |
| All three | +$387.94 | +$92.81 | +$30.59 | −$8.96 |

A standalone reversal added little. Adding reversals to W07 increased July net by $5.66 at standard costs but reduced it by $20.26 at higher costs. At the 12× ceiling, adding reversals to W07 reduced standard-cost July net from $156.33 to $19.93.

The sole T48 spike increase on the standard full replay was a February 9 sell. That trade lost $7.69, about $1.27 worse than C04. Yet allowing it changed the account's final net by **+$76.69** versus the breakout-only run. The two accounts differed in subsequent size decisions and fills. Neither T48 nor T120 raised size after a spike in the original July restart or on recorded quotes.

| Spread per ounce | T48 full net | Same rule without spike increases | Effect on final net |
|---|---:|---:|---:|
| $0.20 | +$384.85 | +$384.15 | +$0.69 |
| $0.21 | +$424.17 | +$423.35 | +$0.81 |
| $0.22 | +$453.07 | +$376.38 | +$76.69 |
| $0.23 | +$424.37 | +$429.27 | −$4.89 |
| $0.24 | +$417.83 | +$417.43 | +$0.41 |

Differences use unrounded results. The apparent spike benefit at $0.22 disappeared with a one-cent change in either direction. This sensitivity and the lack of repeated spike entries leave the case for increasing size after spikes unsupported.

[Component replays](components.csv) · [Spread sensitivity](spread.csv)

## One gradual reduction rule

We then tested a single adjustment to T48. As the lower of balance and equity falls from 98% to 96% of peak closed balance, the active ceiling moves linearly from its current 4× or 4.8× to 2×. At 97%, those limits become 3× and 3.4×. Market protection still takes priority. We made no other rule changes or changes to the original study.

| Replay | Original T48 net | Gradual net | Original drawdown | Gradual drawdown |
|---|---:|---:|---:|---:|
| Full standard | +$453.07 | +$460.48 | 6.13% | 5.45% |
| Full higher cost | +$290.24 | +$241.68 | 6.41% | 6.31% |
| July standard | +$87.15 | +$98.61 | 6.11% | 5.45% |
| July higher cost | +$50.85 | +$45.76 | 6.41% | 6.47% |
| Recorded main | −$8.96 | −$10.19 | 3.68% | 3.63% |
| Recorded higher cost | −$9.28 | −$9.88 | 3.35% | 3.33% |

Gradual sizing improved net and drawdown in four of five full-period standard spread tests and none of the five higher-cost tests. It did not fix sensitivity to the single spike. The largest effect shifted to $0.23, where it added $72.59. It reduced drawdown on all 128 variable quote replays but lost money in every one, beating T48's net in just 12.

| Matched simulated cases | Original median net | Gradual median net | Smaller drawdown | Higher net and smaller drawdown |
|---|---:|---:|---:|---:|
| Short blocks, standard | −$4.08 | −$2.00 | 310/384 | 209/384 |
| Short blocks, higher | −$15.91 | −$17.51 | 299/384 | 213/384 |
| Long blocks, standard | −$8.77 | −$9.89 | 151/192 | 94/192 |
| Long blocks, higher | −$16.80 | −$18.80 | 150/192 | 107/192 |

**The gradual rule reduced drawdown in 910 of 1,152 matched simulations.** It improved both net and drawdown in 623. A smaller loss counts as a net improvement. The median outcome remained negative in all four groups. No separate gap test or randomized timing test was performed on the gradual rule.

[Gradual spread tests](gradual-spread.csv) · [Recorded prices](gradual-quotes.csv) · [Matched simulated paths](gradual-paths.csv) · [Main report](REPORT.md)

## Reproduction in the research workspace

Use the existing Python research environment, archived price data and prior study outputs. Under `scripts/research`, run the `m1_j18turn_` scripts with suffixes `fit.py`, `history.py`, `markets.py`, `quotes.py`, `gaps.py`, `timing.py`, `components.py`, `spread.py`, `gradual.py`, `gradual.py --paths`, `verify.py` and `view.py` in that order. The downloadable results include the generated tables and offline dashboard. The private price archives stay in the workspace.
