# Short-period tests for the M1 gold retest

The aim is to improve the share of profitable five-session starts while limiting risk and preserving net profit. Use the existing XAUUSD-STDc MT5 archives only. This plan fixes the comparisons before the new runs. The history informed earlier tuning and is exploratory.

## Controls

R02 is the unchanged L21 retest with 2% planned stop risk per trade. L10 is the existing L21 R10, with the same entry signals as R02 and all management changes. W10 is the existing WF1 R10 with monthly rule selection held at its historical schedule. All start with $1,000 and 1:500 modeled leverage. Keep the original time, daily trade and losing exit limits.

## Ten L21 retest variants

All S variants reserve at most 3% combined planned risk, protect a daily budget of 3% of opening balance including open stops and permit one bounded quote refresh while flat. S01–S08 and S10 keep the initial stop until exit. S09 alone tests a move to cover costs. L10 is the control with full ATR trailing.

| Code | Rule |
|---|---|
| S01 | Keep 2% planned risk per entry with the new limits. |
| S02 | S01, but reduce risk to 0.75% after one consecutive loss and 0.50% after two or more, until a win. |
| S03 | L10 without trailing. Use 1% normally, 2% with strong confirmation and the same reductions after losses as S02. |
| S04 | S03 with normal risk of 1.50%, leaving its other tiers unchanged. |
| S05 | S03 with a fresh loss streak each broker day. |
| S06 | S03, pausing entries for the rest of a day once flat with a realized gain of at least 1% for that day. |
| S07 | S03, pausing entries for the rest of a broker week once flat with a weekly gain of at least 1.5%. |
| S08 | S07 with the same pause after a weekly loss of at least 2%. |
| S09 | S03, moving stops to cover modeled exit costs after 1R at the first quote of a later minute. |
| S10 | S03, limiting the target to twice the initial quoted stop distance, with earlier structural obstacles still respected. |

Rules use completed candles. Loss streaks carry across sessions except for S05. Pause decisions use settled results when flat, with no forced exits. Week boundaries are Monday through Sunday on broker labels. Signal history before each restart stays available for indicators.

## Selection and evaluation

Every possible 5-, 10- and 20-session period begins flat at $1,000 with no prior streak. Flat finishes count in the denominator. Compare ending balances on matched dates, including days without trades. Also report ordinary weekly results on the continuous account and nonoverlapping groups starting at the first available session. These distinguish a fresh start from continued trading.

Select only among S01–S10 using February 2–June 30, 2026. Require positive net at base and doubled slippage plus fees, at least 60 trades and a base maximum equity drawdown under 20%. Rank by number of profitable five-session starts, then median five-session balance and net profit. Freeze that selection before scoring July 1–December 22 starts. Exclude windows crossing July 1 from either split. Report all alternatives.

For a research pass, require a majority of profitable starts at each horizon in the later split, beating R02's later five-session count. Require more winning than losing weeks in the full continuous account, positive July restart, wider spread and doubled-cost net, positive full-period net with March 18–19 entries omitted, and full-period equity drawdown below 20% at both base and doubled cost. Require positive immediate, combined check-and-transmission, and second-check quote results, both combined subperiods positive and at least 20 combined fills. Assess retention of R02's total net separately. None of these conditions would establish future returns.

Base spread is $0.22 per ounce, with $0.10 adverse movement per fill and a $0.07 round-trip fee per ounce. Wider spread uses $0.32. The 15 December 4–24 quote sessions use recorded spreads and overlap the candle history. The combined check takes 150 ms before a simulated 250 ms transmission. The second-check scenario adds 150 ms to any refreshed request. Profits include modeled trading costs. No orders or live account changes.
