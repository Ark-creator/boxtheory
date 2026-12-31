# Entry quality and average winning trade

## Scope and fixed assumptions

Start with the restored Round 19 XAUUSD-STDc entries. Use only those signals, both directions, a fixed stop and profit target, 30-minute expiry and the original 09:00–18:59 broker-time window. Keep the spread guard, maximum two tickets, three-minute spacing, limits of eight entries or three losing exits per day, $1,000 USD equivalent, one ounce per lot, 1:500 margin and 0.10% planned risk per ticket. Do not increase lot sizes, apply the prior 60% loss limit, add signals or trail stops. Average winner is the mean net USD of strictly profitable tickets.

## Tests decided before scoring

Cross all eight subsets of three entry tests with 2R, 2.5R and 3R fixed target ceilings. This includes unchanged Round 19. Here R is the pre-fill quote-to-stop distance. Preserve the existing nearer opposing price level and its safety buffer. Raising the ceiling does not guarantee more room or a larger realized win.

- **Close** requires the last completed M1 confirmation to close in the upper quarter of its own range for buys, or lower quarter for sells.
- **Body** requires the confirmation candle's body in the proposed direction to measure at least half the 14-bar M1 average true range.
- **Room** requires at least 1.5 times the modeled loss available as net profit, using the actual entry quote, original stop and original 2R target after structural limits. Reserve the same $0.27 per ounce for both modeled fills and the fee in this decision across all scenarios. The quote already accounts for spread. Never use realized costs or future prices to decide eligibility.

Use $0.22 spread, $0.10 adverse slippage each way, $0.07 round-trip fee per ounce for broker M1. Stress doubles both slippage and fee, including sizing reserves. Wider spread is $0.32 at base slippage and fee. Use observed bid/ask on recorded quotes. Test the alternate feed at $0.37 spread on its assumed UTC+3 calendar.

## Selection and checks

Use only February 2–June 30 broker trades to choose one challenger. Require at least 40 closes, 10 buys and 10 sells in that window. Prefer configurations with improved average winner, improved net versus the control, positive dollars in all three cost settings and no worse base equity drawdown. Rank by highest worst-case net across those settings, then lower maximum drawdown across settings, then listed order. If none pass, freeze the highest-ranked adequately sampled challenger as a diagnostic only. Do not switch after viewing later results.

After saving the choice, compare the same 24 rules July 1–December 22 and over the original continuous 231 sessions. Check the frozen challenger and Round 19 alone on January 8–30 (earlier same-source warmup), the eight days of December quotes with and without a one-second entry delay, and July–August alternate-provider prices. All windows restart the account. Periods overlap and cannot be added together. All but the January entry window have appeared in earlier M1 studies. These are research checks, not clean forward data.

Require the development conditions, then improved net and mean winning trade and no worse equity drawdown versus Round 19 in both the later and continuous windows, positive net in all three cost settings for both windows, and at least ten closes and positive net in each additional check. No automatic adoption. Report negative outcomes and distinguish any retrospective leaders from the frozen selection.
