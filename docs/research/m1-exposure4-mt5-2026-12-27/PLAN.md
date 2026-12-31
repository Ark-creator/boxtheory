# Gold M1 | Exposure test plan

Compare B02 and U04 only. Keep their existing signal definitions, directions, size reductions after losses, position addition rules, 1% daily profit pause, stops, targets, hours and $1,000 initial capital with 1:500 modeled leverage. Use only archived MT5 data and simulated prices. No orders or terminal changes.

| Profile | Max ticket | Open book | Daily loss budget | Sizing change |
|---|---:|---:|---:|---|
| P20 | 2% | 3% | 3% | Original |
| A40 | 2% | 4% | 3% | Only raise the combined exposure ceiling |
| D40 | 2% | 4% | 4% | Raise both combined and daily limits |
| P25 | 2.5% | 4% | 4% | Scale all tiers by 1.25 |
| P30 | 3% | 4% | 4% | Scale all tiers by 1.5 |
| P35 | 3.5% | 4% | 4% | Scale all tiers by 1.75 |
| P40 | 4% | 4% | 4% | Double all tiers |
| S40 | 4% | 4% | 4% | Double only the strongest 2% tier before U04's low-volatility reduction |

The original strategy plans 2% on strong entries, 1% on ordinary entries, 0.75% after one loss and 0.50% after more consecutive losses. U04 then halves risk on trend pullbacks with ATR14 below eight times spread. Planned risk uses stop distance, estimated exit slippage and round-trip fee, allowing for adverse entry slippage. The sizing basis is the smaller of balance and marked equity. Lots round down by 0.01. The daily constraint uses the session opening balance. New orders that do not fit are rejected. No profile stacks multiple 4% risks. Slippage in transit and gaps can push actual losses beyond planned amounts.

Compare continuous 2026, July restart, older 2025 and higher-cost accounts, then all complete calendar starts and two cost settings on 512 previously generated 42-session price paths. Compare $4,000 touches while flat and ending balances. Reuse December recorded quotes, six fixed settings, 64 paired delay schedules with and without rechecks, single-day omissions, and sudden gaps against actual modeled holdings. Highlight if a result depends on one day or an unusual cost assumption. Retain all results. The historical and synthetic archives were used in prior work. The windows and scenarios share data. No result qualifies a model for live trading.
