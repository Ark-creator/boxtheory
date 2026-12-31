# Gold M1 · Combined risk and daily loss budgets

**Keep WF1 with both 2% limits for further offline testing.** It reduced the largest equity drawdown from 19.00% to 15.50% and earned $429.70 on $1,000 over 231 sessions. It gave up $122.46 in profit versus the 1% version without the extra limits. It also lost money on the delayed quote check. There is no evidence here for raising live exposure.

[Interactive comparison](index.html) · [All results](summary.csv) · [Rolling periods](window-summary.csv)

## Main comparison

The full run uses the broker's XAUUSD-STDc one-minute bars from February 2 through December 22, 2026. Each configuration starts with $1,000 and 1:500 modeled leverage. Base already has individual stops and a three-loss entry halt. Both adds the 2% combined risk and 2% daily loss budgets. All figures include modeled trading costs.

| Measure | L21 Base | L21 Both | WF1 Base | WF1 Both |
|---|---:|---:|---:|---:|
| Ending balance | $1,695.08 | $1,303.19 | $1,552.16 | $1,429.70 |
| Maximum equity drawdown | 18.94% | 19.41% | 19.00% | 15.50% |
| Trades | 432 | 376 | 355 | 317 |
| Peak simultaneous positions | 5 | 2 | 4 | 2 |
| Peak combined planned risk | 4.98% | 2.00% | 3.99% | 2.00% |
| Worst daily close versus start | −3.72% | −2.00% | −3.73% | −2.00% |
| Days losing over 2% | 21 | 0 | 14 | 0 |
| Net with wider spread | +$595.63 | +$178.72 | +$350.36 | +$196.94 |
| Net with doubled slippage and fees | +$341.52 | +$88.01 | +$248.75 | +$212.03 |
| Drawdown with doubled slippage and fees | 29.86% | 24.97% | 21.49% | 19.03% |

WF1 Both took 133 buys and 184 sells, averaging 1.37 trades per session. The daily budget did most of the work. Applying only the daily limit gave the same base-period results as Both on each strategy. The combined cap separately constrains simultaneous exposure even after profitable trades.

## Rules tested

The original entry and exit rules, 60-minute time limit and WF1 monthly selections stay fixed. Every new ticket needs an eligible signal. Positions can be long or short, with additions only to same-direction winners. All tests keep ten entries and ten open positions as upper limits and stop new entries after three losing exits.

- **Base** plans up to 1% of the lower of balance and equity for each ticket. Position sizes round down in steps of 0.01 modeled lots.
- **Combined** skips an entry if the new ticket and all open tickets would risk over 2% of that same capital base. The reserve for each existing ticket uses the larger of its original planned loss or the loss at its stop using its actual entry fill, including modeled costs.
- **Daily** skips an entry if the balance after settling every open and proposed trade at its stop would fall below 98% of the broker day's opening balance. Realized gains can create room. The calculation resets each broker day.
- **Both** applies Combined and Daily. It skips any full-sized trade that fails either check. These are entry rules. Existing trades retain their brackets, and the system does not automatically flatten at a daily equity threshold.
- **Flex** keeps the combined check and reduces a new ticket if necessary to fit the remaining daily budget. **Buffer** also reduces the ticket but reserves a 0.2 percentage point cushion by using a 1.8% daily budget.

L21 benefited from allowing smaller orders. Flex reduced 41 tickets, earned $486.35, lowered drawdown to 16.97% and lost $39.22 with the simulated quote check. WF1 Flex earned $429.12 with 15.79% drawdown. Its checked quote run lost $28.60, compared with $19.23 for WF1 Both. WF1 Buffer had the lowest base drawdown at 15.12%, with $384.95 net and 86 losing two-month periods.

## Two-month target

Each rule was replayed from scratch on 210 one-month and 189 two-month starts. None of the 4,788 simulations reached $2,000 in closed balance. The windows overlap and share many trades.

| Two-month result | L21 Base | L21 Both | WF1 Base | WF1 Both |
|---|---:|---:|---:|---:|
| Worst finish | $857.63 | $886.21 | $850.93 | $887.66 |
| Median finish | $1,025.24 | $1,018.37 | $1,041.26 | $1,020.01 |
| Best finish | $1,420.13 | $1,420.56 | $1,436.93 | $1,394.71 |
| Losing periods | 65 | 76 | 46 | 69 |

WF1 Both finished ahead of its Base version on 83 of 189 matched starts. Its smaller worst losses came with more frequent losing periods.

## Recorded quotes and limits

A separate offline replay used 6,416,280 broker ticks from December 4–24, covering 15 sessions. At immediate fills, WF1 Both earned $31.73 on 11 trades, while L21 Both lost $13.38 on 19 trades. L21 lost 2.09% on its worst day despite the 2% entry budget. Realized losses can exceed the amount reserved when prices move past the stop.

Requiring an unchanged bid and ask after 150 ms, then simulating a 250 ms transmission, produced losses of $19.23 on four WF1 trades and $28.90 on five L21 trades. All 12 strategy and policy combinations lost money under this check. These timing assumptions have not been measured with a broker. The [MT5 tester documentation](https://www.metatrader5.com/en/terminal/help/algotrading/testing) describes how trade request delay can affect prices. This study used the project's offline Python engine.

The candle spread is $0.22 per ounce, with $0.10 adverse movement per fill and $0.07 round-trip fee per ounce. Wider spread uses $0.32. Recorded quotes supply their own spreads. The simulations include open equity in drawdown and conservative candle extremes. These histories have been reused for tuning, and the quote dates overlap the candle period. WF1 used the older archive for selection. On the separate 80-session 2025 sample L21 Both lost $129.30.

**Next check.** Keep the rules frozen and compare WF1 Both against its 1% Base and the original 0.5% reference on previously unused MT5 quotes. No expert settings, live orders or account configuration changed.

## Audit files

[Candle tests](candles.csv) · [Base-period trades](trades.csv) · [L21 restarts](windows-L21.csv) · [WF1 restarts](windows-WF1.csv) · [Quote tests](ticks.csv) · [Quote trades](tick-trades.csv) · [Simulated requests](requests.csv)

With the prior monthly schedule, exposure results and local archives available, run `mt5_bridge/.venv/Scripts/python.exe -B scripts/research/m1_limits.py` from the project root to reproduce the comparison.
