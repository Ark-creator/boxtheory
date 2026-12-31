# Round 19 · Hedge, add and group exit comparison

Run the following ten changes alongside Covered, Independent and SwingOverlap. Each uses the same Round 19 signal priority, 3R target cap, $1,000 initial balance, 1:500 leverage, 0.50% planned stop risk per ticket, ten total slots and daily entries, and a three-loss entry cutoff. Keep the original individual stops, targets and expiries. There is no automatic pair placement or volume escalation.

| Test | Entry rule | Group target |
|---|---|---:|
| 1 | Covered | 0.25R |
| 2 | SwingOverlap | 0.25R |
| 3 | Allow one opposing entry against a one-sided book, cost-covered regular adds | Off |
| 4 | As 3, require each position to be down at least 0.50R before hedging | Off |
| 5 | As 4 | 0.25R |
| 6 | As 3, require each position to be up at least 0.50R before hedging (Selective) | Off |
| 7 | Selective | 0.25R |
| 8 | Selective | 0.50R |
| 9 | Selective | 1.00R |
| 10 | Selective plus 0.50R open net gain on every same-side ticket before adding | 0.25R |

For tests 3–10, allow regular same-side adds only once every existing trade covers its remaining execution costs. Block all adds while both directions are already present. Each opposite entry needs a regular signal or the existing two-candle reversal against an open trade. Test 10 tightens the same-side rule. No new timing or price thresholds will be selected after seeing these comparisons.

The group is all currently open tickets on this strategy and symbol, with at least two required. R is planned stop loss in dollars including modeled costs, summed for the group. At the first quote of each new minute, apply opening stops, targets and expiry first. Then compare executable open net profit against the group target using bid for buys and ask for sells at that same instant. Use no later highs, lows or prior realized profits for the decision. Each individual losing exit still counts toward the daily limit.

Compare February 2 through December 22 broker history, cost shocks, early and late subperiods, January, recorded ticks and matched July–August broker and Twelve Data prices. Keep the Covered and SwingOverlap controls visible and check their full-period results against version 1.05. Review drawdown, trades per day, number of actual opposite entries, mixed group closes, and net after costs. Favor an improvement only if it increases base net over Covered without increasing drawdown and remains profitable on cost shocks, both chronological subperiods and the second feed at both spreads. These are reused research samples, so even a pass would require independent validation.
