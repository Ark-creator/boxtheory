# GoldLogic M1 · 30 fixed experiments on broker history

Keep the four previous configurations as controls. Test six changes in each family and publish every outcome. Freeze the rules before judging the historical splits. The previous research has used these dates, so there is no claim of untouched data. Prices come only from the verified MT5 XAUUSD-STDc archives. The study is offline. No new orders or terminals are needed.

## Entry rules

Evaluate closed candles on the first eligible quote of a new minute. Use bid prices for candles and executable sides for fills. The earlier band is 05:00–08:59, the middle band 09:00–13:59 and the later band 14:00–18:59 in broker time. Treat these as rough proxies for Asian, London and New York activity. They allow 201 continuous prior M1 bars. A day has 840 decision minutes. Controls and management experiments use the original 09:00–18:59 interval. No overnight tickets.

Use 14-minute average true range (ATR). The H1 trend requires price above its 25-period mean above its 50-period mean for buys, reversed for sells. H4 checks price against its 25-period mean. Full trend requires both. Price obstacles come from the last 60 M1 bars preceding the signal, six H1 bars and prior D1 high or low. The default stop is beyond the latest five-bar swing by 0.25 ATR and at least 1.2 ATR from the signal close. Limit targets to 4R or the nearest opposing level less 0.05 ATR, with room for at least 1R. R here is the quoted stop distance. Keep the inherited price grid, minimum stop distance, 0.25 ATR quote drift tolerance, maximum risk distance of 3 ATR and maximum spread of 12% of risk distance.

A sweep crosses a previous extreme by at least 0.05 ATR and closes back inside by at least 0.10 ATR. Require a directional body, a rejection wick at least a quarter of the candle and a close in its favorable half. A breakout closes beyond the previous channel by at least 0.10 ATR, with a directional body of at least 0.60 ATR and a close in its outer quarter. Candles wider than 2.5 ATR are excluded. Compression compares the 10 true ranges immediately preceding the impulse with the preceding non-overlapping 40. Require the short mean to be at most 80% of the longer one. M5 and M15 agreement use fully closed bodies. E06 uses Momentum 09 entries and a 0.15 ATR extra buffer with a 3R cap after a candle spanning at least 1.5 ATR. E09 is the later band of Momentum 09.

| Trial | Variation |
|---|---|
| L01 | Sweep the prior 15-minute range in full trend. |
| L02 | Extend the sweep to 60 minutes. |
| L03 | Use the H4 direction alone for the 15-minute sweep. |
| L04 | Allow either direction on 30-minute sweeps confirmed by the last M5 body. |
| L05 | Require the next M1 candle to close beyond the 15-minute sweep candle in the full trend direction. |
| L06 | Require a 30-minute sweep near a 25, 50, 100 or 200 M1 simple moving average, within 0.30 ATR, with H4 support. |
| L07 | Break a 20-minute channel after compression in full trend. |
| L08 | Shorten the channel to ten minutes. |
| L09 | Allow H4 alone after compression on the 20-minute channel, with M5 agreement. |
| L10 | Replace compression with a breakout candle at least 1.5 times the prior ten-bar mean true range, requiring full trend and M5. |
| L11 | Require 30-minute breakout, full trend, M5 and M15 with no compression filter. |
| L12 | Buy or sell the first one-minute retest of L07 within 0.25 ATR when the candle closes beyond the level and trend still holds. |
| L13–L15 | Run the same mix in each individual band, in order. Give L01 priority over L10 for a simultaneous signal. |
| L16 | Rotate between the L04 sweep in the earlier band, L07 compression in the middle band and L11 breakout in the later band. |
| L17 | Break the first half-hour range of each band during the rest of that band. Require full trend. |
| L18 | Earlier L03, middle L10, later Momentum 09. Use the E06 adaptive brackets throughout. |
| L19 | E06 with one ticket at a time. |
| L20 | E06 with at least 1R net open profit required on every existing trade before adding. |
| L21 | E06 with the add threshold at 0.25R. |
| L22 | E06 with stops moved to cover expected exit slippage and the fee after 1.5R of favorable movement. |
| L23 | E06 with a trailing stop 1.5R behind price after a 2R move. |
| L24 | E06 with the L23 trail. Allow extra 10-minute channel breaks only as adds. Require every position to show 1R net before any add. |
| L25 | In directional conditions use L10. In ranges use L04. Skip the middle. |
| L26 | Use L11 in directional conditions, L03 in ranges and L01 in between. |
| L27 | In high volatility use L10, otherwise use L02. |
| L28 | E06 entries only when the last 30 minutes are directional. |
| L29 | E06 excludes ranges. In ranges substitute L04. Keep adaptive brackets. |
| L30 | In directional high volatility use L11, otherwise in directional conditions use L07. Use L04 in ranges and E06 entries in between. Keep adaptive brackets and the L23 trail. |

Directional efficiency is the absolute 30-minute net movement divided by summed absolute close changes. Use 0.35 or higher for directional markets and 0.15 or lower for ranges. High volatility means the latest 14-bar ATR is at least 1.25 times the mean of the preceding 60 true ranges. Added trades need all positions to face the same way and each to have at least 0.50R net profit unless explicitly changed. For additions R includes the original fill-to-stop distance plus exit cost. Stops can only tighten on later minute opens, with executable bid or ask prices and minimum distance checks for both brackets.

## Evaluation

Use $1,000 initial equity, 1:500 modeled margin and 0.50% planned risk per ticket on the lower of balance and equity. Retain up to ten simultaneous tickets and ten daily entries, at most one new ticket per minute, three realized losses to stop entries for the day, a 60-minute hold limit and a 19:30 close. No martingale or averaging down. Base candle spread is 0.22 per ounce, slippage 0.10 per fill and fee 0.07 round trip. Separately test a 0.32 spread and doubled fee plus slippage. Model gaps through stops.

1. Choose one research candidate using only February–June 2026 results among new variants with at least 40 trades and both directions. Rank by net in dollars minus $10 per percentage point of equity drawdown. Break ties in trial order. This ranking is a comparison rule, never an instruction to trade.
2. Report July–October and November–December 22 as separate fresh starts. On the full 231 sessions measure drawdown with open positions, margin, buy/sell mix, daily frequency and costs. Compare 210 overlapping one-month and 189 two-month restarts per strategy with direct replays of selected windows. Test the $2,000 goal separately.
3. Repeat on the 80 usable 2025 sessions with the same earlier exclusions. Test both 2025 and 2026 against wider spreads and doubled slippage plus fees. Use the 15 recorded December sessions at 0, 250, 500 and 1,000 ms from the minute boundary. Recheck December 4–15 and December 16–24 separately. Include a doubled-cost tick run. These measure entry timing, not native order latency.
4. For a replacement require higher 2026 net than E06, less than 10% full drawdown, 100 or more trades in both directions combined, positive median two-month net, and positive net on all three 2026 splits, both 2026 cost shocks, 2025 base and both tick splits at all four base-cost offsets. Report the weaker tests too. Passing these checks would still leave independent prospective demo and broker execution testing outstanding.
