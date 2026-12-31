# Selecting U04 trades outside the midday block

Freeze the rules before scoring. All accounts use the two existing broker-time windows from 09:00 through 11:59 and from 15:00 through 18:59. Continue managing open trades through the break. Use only archived MT5 XAUUSD-STDc. Start at $1,000 equivalent with 1:500 margin, a planned stop budget of at most 3.5% per trade, 4% combined and 4% daily. Keep the existing portfolio and execution checks. No broker connection or live orders.

## Account pairs

Controls E03Q and UE48 already skip midday. Prefix E keeps the E03Q ceiling of 4 times the smaller of equity and balance at entry. Prefix U keeps UE48's 4.8 times ceiling. Apply the original pre-entry strong flag to existing U04 proposals. The flag uses completed trend and candle information, including M5, M15 and M30 agreement and a directional M1 body of at least half an ATR. It cannot see the outcome. There is no selection using realized U04 profits.

- Only accepts flagged setups that pass all original parent rules. It preserves the parent's lot sizing and exit policy.
- Fixed uses U04 eligibility and the original fixed stop and target on flagged setups. Lot sizing still follows the parent. Other entries follow the parent.
- Switch is the primary test. It uses U04 eligibility, fixed exits and U04 position sizing, subject to the same maximum gross exposure as the parent. It requires a strong setup and less than 2% drawdown from peak closed balance at submission. All other setups follow the original parent. This can increase actual size on selected entries. It never raises the maximum gross ceiling.
- Cap applies U04 to every eligible setup under the same gross ceiling. It tests whether selecting only flagged setups adds value.

## Evidence

Replay both costs over the 80-session 2025 archive, early and July-restarted 2026 accounts, and 231 sessions in the full 2026 replay. Check 84 overlapping 42-session restarts and spreads up to two cents either side of the standard and higher assumptions. Use a single 576-path test with 48 unused sequences, seeds starting at 348000 and 349000, 12 transformations, 42 sessions and both cost settings. Recheck early fills with later prices omitted. Reuse the recorded bid and ask quotes under the fixed timing and 64 variable schedules at both costs. Test adverse gaps. Verify whether new independent demo captures exist.

Apply the same nine research checks to all eight variants against their own midday parent. Require positive net above the parent at both costs in full 2026 and separately in the July restart, nonnegative 2025 net at both costs, no higher full historical standard-cost equity drawdown, more paths profitable at both costs, positive median path net at each cost level, no higher worst simulated drawdown, positive median recorded-quote net at each cost level, and no more than 10% immediate equity loss under a simulated 2% adverse jump. Report the $4,000 flat-balance target separately. Simulated path counts are sensitivity checks, not estimates of live trading odds.
