# Gold M1 | Test plan for entry quality and repeated losses

Each model starts with $1,000 and modeled 1:500 leverage. The J family starts from T01A, with a 0.50% daily profit pause and stricter quote checks. K starts from U01B, with a 0.75% pause. Both limit gross gold exposure to six times the smaller of equity and balance at order sizing. S06, P12 and U04 are unchanged comparisons. The 2% ticket, 3% combined and 3% daily loss budgets are planning limits. A price jump or order delay can push actual losses past them.

## Changes paired with each starting model

| Suffix | One modification |
|---|---|
| 01 | Remove added EMA25 pullbacks. |
| 02 | Require the existing strong confirmation on EMA25 pullbacks. |
| 03 | Require planned net reward of at least 1.5 times planned net loss. |
| 04 | Raise that minimum to 2.0 times. |
| 05 | Skip if spread plus $0.27 exceeds 20% of M1 ATR14. |
| 06 | After a loss, wait until a complete five-minute bar has finished following its exit minute. |
| 07 | After two losing exits in the session, admit only strong confirmations. |
| 08 | Avoid chasing a signal if the previous close extends over 2.5 ATR beyond SMA25 in the trade direction. |
| 09 | Require new breakouts to have advanced in the entry direction by at least 20% of the total absolute close-to-close movement over the last 15 minutes. |
| 10 | Require spread plus $0.27 to be at most one eighth of entry-to-stop distance. |
| 11 | Apply the 1.5 reward rule only after a losing streak has begun. |
| 12 | Halve planned size on expensive signals from test 05 after the ordinary exposure cap. |

Reward and loss use the proposed bracket, less or plus $0.27 for the ordinary two fills and round-trip fee. Entry quotes already include the relevant side of spread. These estimates remain fixed when testing worse fills. A price check that is allowed to reprice may reconsider the fresh bracket. Quantity stays fixed after dispatch. All signal features use completed bars. Test 06 conservatively waits for the next full M5 interval after the loss minute. No extra trades or leverage are introduced by design.

## Selection before checking the later comparisons

Use only 80 eligible 2025 sessions and 106 from February to June 2026. Test each at the ordinary cost and at $0.32 spread with doubled slippage and fees. Split each period into two consecutive halves by eligible session count and start each half at $1,000. Use these eight smaller accounts for ranking. Also replay the two periods uninterrupted under both cost settings.

Eligible models must make at least 30 trades in each uninterrupted run, finish above $1,000 at standard costs in both periods, and keep maximum equity drawdown below 15% in all four uninterrupted runs. In each half measure the change against the corresponding unchanged model in net return minus drawdown, both in percentage points. Rank by the average of the two smallest changes, then the median change, then smaller worst uninterrupted drawdown and code. Select one per family. If none qualify, evaluate the leader as ineligible. Exclude candidates identical to the parent in trade count, net and drawdown across all twelve development runs.

## Checks

Replay July–December from a fresh account and all 231 sessions from February 2 to December 22, 2026. Report the combined higher-cost case. Run six settings on 15 December broker quote sessions, varying speed, cost and a recheck. For both selections and five controls replay one- and two-month calendar starts, the older 42-session starts, paired variable order delays with and without the extra refresh check, and single-day entry omissions. Generate 32 additional resamples (IDs 192–223) under eight transformations at 21 and 42 sessions. Compare ordinary and higher costs. The selection cannot use these results.

Require higher net and smaller maximum equity drawdown than the parent in the 2026 full, July restart and older replays, positive combined-cost net, positive net across the three fixed quote speeds and median variable delay, plus a profitable majority of 42-session simulated markets at both costs. Even passing would call for independent forward testing. All historical archives informed earlier work. Any further checks chosen after seeing performance are exploratory. Synthetic outcomes, timing draws and overlapping starts cannot be treated as independent observations of live performance.
