# Can stricter swing entries improve one-minute gold trading?

**Keep H01D2 as the swing benchmark. Do not put W02 into a real account.** The new entry rules cut drawdown, but gave up more than half the profit in the 2026 candle replay at the 3.5% ceiling. They also missed the consistency target. W02 finished positive in 338 of 768 simulated markets, with a loss of $6.54 at the median. None of the three risk settings passed the [predefined checks](checks.csv).

**The apparent success on rearranged quotes is fragile.** At main timing W02-P35 earned money on 46 of 48 rearrangements. On the recorded days in their original order it placed zero trades. Changing which day came before a session accounted for most simulated entries. Three dates supplied more than the total gain after losses elsewhere.

[Explore the dashboard](index.html) · [Selection plan](PLAN.md) · [Quote analysis](quotes/QUOTES.md) · [Sudden gaps](gaps/GAPS.md)

## What changed

We compared H01, the earlier swing and trend strategy, with H01D2, its swing-only version, and W02. All used MT5 XAUUSD-STDc data and began each account with $1,000 at modeled 1:500 leverage. The research ran offline. No orders were sent and no settings were changed.

W02 adds three checks to H01D2 before submitting the order.

1. For a buy, skip a push above the high of the preceding 12 minutes if the last three completed minutes broke that level and then closed back at or below it. For a sell, mirror the rule at the low.
2. Skip a move in the trade direction of more than one 14-period average true range (ATR) over the last three completed M1 bars.
3. Skip an estimated spread, two adverse slippages and fee totaling more than 16% of the distance from the decision quote to the initial stop.

The [12 variants](selection.csv) also tested candle confirmation after a reversal, space to the previous price extreme, a 1.75-ATR threshold and a 10% cost limit. Six variants failed the activity minimum. W02 ranked first among eligible variants and earned a profit in 10 of 12 [development replays](development.csv), but its median return minus drawdown was negative. We fixed the selection using 80 sessions from 2025 and 106 from February–June 2026 before comparing later data and new draws. Earlier research used the underlying history. These later results still carry selection risk.

## Historical results

The full period includes 231 sessions from February 2 to December 22, 2026. The July 1 restart resets the account to $1,000 for the last 125 sessions. The periods overlap. All dollar amounts are net of modeled trading costs. Drawdown measures the largest peak-to-trough percentage equity decline, including open positions, following the concept of relative equity drawdown in the [MT5 reporting guide](https://www.metatrader5.com/en/terminal/help/algotrading/testing_report).

| Version | Trade risk ceiling | Full net | Max drawdown | Trades | July restart net | Full net at higher costs |
|---|---:|---:|---:|---:|---:|---:|
| H01 hybrid | 3.5% | +$325.66 | 9.79% | 229 | +$71.07 | +$146.27 |
| H01D2 swing | 3.5% | +$240.86 | 12.79% | 164 | +$106.84 | +$2.25 |
| W02 | 2% | +$69.01 | 9.65% | 112 | +$71.41 | −$41.38 |
| W02 | 3.5% | +$107.58 | 11.17% | 112 | +$66.60 | −$14.05 |
| W02 | 4% | +$114.66 | 11.78% | 112 | +$62.47 | −$5.45 |

At 3.5%, W02 averaged **0.48 trades per session**, trading on 80 of 231 days. Its 56 buys lost $5.78 in total and its 56 sells earned $113.36. The median size was 1.43 lots. The largest planned stop loss reached only 1.75% because sizing and the six-times position value limit constrained exposure. The 112 exits comprised 70 stops, 27 targets and 15 time exits. Five of the eleven months were positive. December covers only the available dates. Removing the three best days from the ledger leaves a loss of $79.84. This arithmetic does not recalculate subsequent sizing.

### Why the net fell by $133.28 at 3.5%

We matched the opening time and direction of each original swing trade to W02. Of 164 H01D2 entries, 99 stayed in the ledger. The 42 trades blocked first by the one-ATR rule had earned $146.64 combined. The 20 blocked first by the cost threshold earned another $69.36. Three failed-breakout trades lost $0.75 combined. W02 gained $35.83 from changed sizing on retained entries and $46.13 from 13 newly available entries. The [trade comparison](attribution.csv) assigns each blocked trade to the first failing test. Several checks can reject the same trade.

The modeled base cost was $0.49 per ounce, including a $0.22 spread, $0.10 slippage per fill and a $0.07 round-trip fee. W02 paid $77.69, or $0.69 per trade. **Higher charges on unchanged trades explain only part of the stress loss.** Charging an extra $0.37 per ounce on identical fills leaves +$48.92. Rerunning with a $0.32 spread, $0.20 slippage per fill and a $0.14 fee changes which trades qualify, fill, size and exit. Only 44 trades remained and net fell to −$14.05, with 15.19% drawdown.

[All accounts](history.csv) · [Trades](trades.csv) · [Costs](costs.csv) · [Monthly results](months.csv) · [Changes to H01 trend stops](stops.csv)

### Shorter runs

At 3.5% W02 beat the swing control on recent rolling results. It earned money in 76 of 84 July–December 42-session windows versus 69 for H01D2. Median net was +$48.31 versus +$24.72. Under higher costs only 23 windows remained profitable for W02 versus 35 for H01D2. The W02 median fell to −$26.41.

Adjacent windows share 41 of 42 sessions. The two complete non-overlapping windows starting July 1 and August 28 earned $5.35 and $37.58 at base costs. They lost $40.54 and $21.39 at higher costs. [Rolling results](window-summary.csv) include all three historical segments. [Individual windows](windows.csv) mark disjoint starts.

## 768 simulated price paths

Each path runs for 42 sessions. The two halves measure gains in sessions 1–21 and 22–42 of one account. Sixty-four new draws of historical five-session blocks were each transformed 12 ways. The transformations share data and receive equal weight. The resulting fractions describe this experiment and cannot establish future odds.

| Version | Ceiling | Positive | Both halves positive | Median net | Median drawdown | Worst drawdown |
|---|---:|---:|---:|---:|---:|---:|
| H01 | 3.5% | 381 | 186 | −$1.06 | 7.07% | 18.90% |
| H01D2 | 3.5% | 367 | 185 | −$2.41 | 5.92% | 19.04% |
| W02 | 2% | 316 | 137 | −$8.72 | 4.37% | 11.92% |
| W02 | 3.5% | 338 | 152 | −$6.54 | 5.36% | 16.82% |
| W02 | 4% | 344 | 156 | −$6.06 | 5.56% | 18.18% |

W02-P35 beat H01D2 in net profit on 400 paths. It had lower drawdown on 498 and improved both on 339. These paired counts measure head-to-head results on each path. W02’s own median net and count of accounts with two profitable halves were both lower. Its higher-cost median was $0 with 113 inactive paths and just 3 median trades, down from 13 median trades at base costs.

| Gold movement | W02-P35 profitable out of 64 | Both halves | Median net at base costs |
|---|---:|---:|---:|
| Mixed blocks | 24 | 7 | −$20.23 |
| Upward pressure | 27 | 6 | −$5.68 |
| Downward pressure | 15 | 6 | −$31.16 |
| Rally then decline | 18 | 7 | −$14.67 |
| Decline then rally | 19 | 10 | −$18.08 |
| Quiet range | 44 | 17 | +$19.76 |
| Fast whipsaw | 57 | 44 | +$67.10 |
| Alternating volatility | 36 | 19 | +$12.06 |
| Jump and recoil | 21 | 8 | −$23.38 |
| Jump and continuation | 21 | 4 | −$20.20 |
| Quiet then breakout | 31 | 13 | −$2.56 |
| Random direction | 25 | 11 | −$15.98 |

Only three market types had a positive median. Fast whipsaw results were strongest, while the strategy struggled with persistent declines and jumps. The simulator makes fast whipsaws by imposing reversals on historical prices. The trading system has no advance knowledge of the scenario label. No 42-session account doubled or quadrupled its capital in these market runs. The highest W02 ending balance across risk and cost settings was **$1,295.40**.

[Market summary](summary.csv) · [Matched comparisons](paired.csv) · [All simulated accounts](results.csv) · [Draw hashes](draws.csv)

## Why the recorded and rearranged quotes disagree

The archive contains 6,416,280 bid and ask updates over 15 sessions from December 4–24. No later saved capture was available. At the main delay setting of 150 ms before submission and 250 ms in transit, H01-P35 lost $37.48 on 13 trades. H01D2-P35 lost $16.45 on two trades. W02 blocked both because the preceding move exceeded one ATR. Across six fixed settings and 64 variable timing schedules on the original observations, W02 placed no trades in 38 accounts and lost money in 32 at each ceiling.

The 48 resampled 42-session paths match weekdays and preserve recorded intraday movements. Changing day order changes the prior prices available to indicators. We ran extra checks after seeing the large difference.

| W02-P35, main timing | Runs | Profitable | Inactive | Median net |
|---|---:|---:|---:|---:|
| Original sequence of 15 days | 1 | 0 | 1 | $0.00 |
| Other orders of three intact five-day blocks | 5 | 0 | 5 | $0.00 |
| Each of 15 days used once in a new weekday-matched order | 48 | 46 | 1 | +$18.65 |
| Cycle through source dates in order for 42 sessions, matching weekdays | 3 | 0 | 2 | $0.00 |
| Resample 42 sessions in one-day or up to three-day blocks | 48 | 46 | 1 | +$31.78 |
| Same 42-session paths, excluding entries from the top three dates | 48 | 16 | 9 | $0.00 |

**Reordering alone mattered.** Among 2,016 session appearances in the main 42-session resamples, 854 followed a different source day than in the archive. They generated 443 of the 461 simulated trades. Only 18 came from the 1,037 appearances with the original preceding session. No trades came from the 125 boundary cases where the prior day could not be compared. Multiple appearances of the same date and minute are dependent.

Only 11 distinct source minutes produced all 461 entries. The three largest contributors were December 17, 7 and 10. Disabling entries copied from those dates and replaying the account reduced the variable-delay median from +$21.83 to −$8.28. This is a sensitivity test chosen after reviewing results. It does not justify excluding specific dates in trading.

[Source-day continuity](continuity.csv) · [Order tests](order-summary.csv) · [Order replays](order.csv) · [Concentration](quotes/attribution-summary.csv) · [Exclusion replays](quotes/exclude-top-summary.csv)

## Which rules helped?

These diagnostics remove one rule at a time, without changing the selected model. They use the same 3.5% risk setting and paired paths.

| Rule removed | Full net | Full drawdown | Median simulated net | Both halves positive / 768 | Median resampled quote net |
|---|---:|---:|---:|---:|---:|
| None | +$107.58 | 11.17% | −$6.54 | 152 | +$31.78 |
| Failed breakout check | +$107.58 | 11.17% | −$6.54 | 151 | +$31.78 |
| One-ATR limit | +$143.29 | 11.95% | −$1.35 | 190 | +$8.98 |
| Cost limit | +$182.48 | 9.98% | −$3.97 | 155 | +$28.18 |

The extra candle or room confirmation was inactive in the selected rule, so its removal served as a control. The breakout check added little. Removing the move limit improved consistency on the wider set of price paths. Removing the cost limit improved the historical return and drawdown. Neither change delivered a positive median on simulated prices. Further tuning on these same observations would raise the risk of selecting noise.

[Historical removals](removals.csv) · [Price diagnostics](diagnostic-summary.csv) · [Quote diagnostics](diagnostic-quote-summary.csv)

## Risk and next decision

W02 and H01D2 take buys and sells, keep fixed stop losses and profit targets, and expire positions within an hour. H01 trails only trend trades. The original account rules permit additions in the same direction, with a maximum of ten entries per session. The 2% profile permits 3% combined and daily planned risk. The 3.5% and 4% profiles permit 4% combined and daily planned risk. Position value at entry cannot exceed six times the smaller of equity and balance. In the [gap test](gaps/GAPS.md), an abrupt 2% adverse price move could still cut W02-P35 equity by 12.10% before the next fill.

Keep all three models offline. Retain the frozen settings for a comparison on the next **42 consecutive previously unseen MT5 quote sessions**. Record actual arrival delays and observed spreads if available. Compare the two 21-session halves, total net, active days, fees and drawdown before making more changes. This is a proposed next sample, with no monitoring or execution enabled. The current record supplies no basis for expecting $4,000 from $1,000 within one or two months.

### Reproduction

This is a custom Python replay using saved MT5 data. Candle extrema approximate intraminute paths. The quote engine uses timestamped bid and ask prices and separates the decision from the arrival price. [MetaTrader’s testing guide](https://www.metatrader5.com/en/terminal/help/algotrading/testing) describes the distinction between minute bars and broker ticks, and the role of execution delays. Broker fills can differ from either model.

With the original private archives, run the following scripts under `scripts/research/` in the project’s Python environment. The downloadable results omit the private source quote archive.

1. `m1_swingentry_fit.py` then `m1_swingentry_history.py history` and `m1_swingentry_history.py windows`.
2. `m1_swingentry_markets.py`, `m1_swingentry_gaps.py`, `m1_swingentry_attribution.py` and `m1_swingentry_quotes.py`.
3. Run `m1_swingentry_quotes.py` again with `--attribution` and then `--exclude-top`. Run `m1_swingentry_order.py`.
4. Run `m1_swingentry_diagnostic_quotes.py`, then repeat with `--check`. Finish with `m1_swingentry_verify.py` and `m1_swingentry_view.py`.

We reconciled balances, position limits and ledgers, checked earlier trades against truncated histories and independently reconstructed the W02 rules. All 395 M1 research tests passed.
