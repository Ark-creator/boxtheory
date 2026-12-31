# Gold M1 | Test plan for the five requested changes

Use only the existing MT5 XAUUSD-STDc archive. All accounts begin at $1,000 with modeled 1:500 leverage. Preserve both daily loss-streak policies and the 1% daily profit pause once flat, 2% risk ceiling per order, 3% planned open and daily budgets, protective stops, targets, time exits and margin checks. S06 carries consecutive losses forward. P12 carries at most one each day. No live orders, risk increases or change to the fixed forward roster.

## Rules set before scoring

- V1 removes extreme signals from S06. Extreme means ATR14 at least 1.8 times mean true range over the preceding nonoverlapping 60 minutes, a signal candle spanning 2.4 ATR or more, or an invalid volatility estimate. Use completed bars only.
- V2 routes S06 by market conditions. After removing extreme signals, measure 30-minute efficiency as absolute net change divided by total absolute changes. Trending requires efficiency at least 0.20 and aligned higher-timeframe direction. Keep original entries and add same-day EMA25 recrosses with M5 and M15 agreement, body at least 0.30 ATR and outer-quarter close. At efficiency up to 0.15 replace entries with one-sided sweeps of the prior 30 bars by at least 0.10 ATR followed by a close back inside. Require a directional body of 0.20 ATR, rejection wick of 35% and outer-third close without opposing aligned trend. Keep original signals in neutral conditions.
- V3 uses S06 entries. Multiply the ordinary risk tier by 0.75 at volatility ratios from 1.25 to below 1.50 and 0.50 above that or under extreme conditions. No increase in calm markets.
- V4 takes profit once on half the initial volume rounded down to 0.01 lots, first executable quote of a later minute at a gain of at least 1.5 times the initial price risk. The rest retains its original stop, target and expiry. Apply adverse slippage and fees proportionally. The entry budget continues reserving the original commitment.
- V5 requires spread at most the smaller of $0.40 or 0.18 ATR and bid displacement from the signal close no more than 0.15 ATR. Apply the prior E3 tighter quote refresh where quotes exist.
- V6 combines the rules on S06. V7 combines them on P12. Include S06 and P12 as unchanged benchmarks and P12E3 as a quote reference. V2 includes V1 because the classification is required to route trades.

## Measurements

Compare original and higher costs, wider spreads, a July restart, an older archive, actual December quotes and delays. For S06, P12, V6 and V7 independently replay every complete historical calendar month and two-month start, plus 21 and 42 sessions on newly drawn price paths. Use 32 new five-session block samples per each of eight existing market designs, replicate IDs 64–95. Simulate 16 additional quote paths with new draws. Preserve pairings across strategies. No pooling, tuning or ranking the scenarios as equally likely outcomes.

Measure realized $4,000 hits, ending balances, profitable starts, equity drawdown, contribution of each entry type, sizes, partial closes and quote rejections. Qualifying for further research requires improvement in profitable starts and median at both horizons over the corresponding parent, no larger full-history drawdown, positive stressed net and positive quote results at 50, 150 and 300 ms checks. Simulation alone cannot qualify any strategy for real money.
