# L21 entry contributions before tuning

Breakouts before 14:00 lost money in all four samples. The 2025 loss was $19.98 over 37 trades, January lost $30.58 over 15, the 2026 base run lost $64.82 over 128, and the quote replay lost $11.87 over six. Later breakouts earned $190.63 in the base run but lost $29.89 in 2025 and $6.21 in the quote replay.

Regular signals from 14:00 onward were positive in all four samples, though the quote result came from one trade. The direction of the overall gains also changed. Sells contributed $388.19 during the base run but lost $66.40 in 2025 and $26.63 on the quote sample.

The [table](contributions.csv) partitions trades already taken by L21. Each group separately reconciles to the original [candle](../../m1-adds-mt5-2026-12-26/candles.csv) or [instant quote](../../m1-adds-mt5-2026-12-26/ticks.csv) totals for trades, wins, net profit and friction. Do not sum different groups. These figures cannot show what would have happened if a signal had been disabled. Changing a trade can change later eligibility, sizing and costs.

Each replay starts at $1,000. Older covers 80 accepted sessions from August 25 through December 31, 2025. Jan covers 17 sessions from January 8 through January 30, 2026. Base covers 231 from February 2 through December 22, 2026. Quotes uses the first bid and ask on 15 sessions from December 4 through December 24, 2026. It overlaps the base dates and is a separate execution check. All prices come from the pinned XAUUSD-STDc MT5 archive.

* A breakout is the confirmed momentum signal. Regular means the original signal, which takes priority when both trigger. An add joins an existing position. A fresh trade starts from flat.
* Earlier covers broker times 09:00–13:59. Later covers 14:00–18:59. The range row compares the last closed M1 candle's high minus low with 1.5 times ATR14.
* Relative ATR compares the mean of the last 14 completed M1 true ranges with the mean of the 60 immediately before those 14.
* Entry cost divided by ATR uses the entry spread plus $0.10 estimated slippage per fill and $0.07 in fees per ounce for a round trip. The candle spread is $0.22. The middle band includes 20% and excludes 40%. These fixed labels describe the entries.
* Cost in dollars is the realized model attribution across lots. The bid-based model attributes spread at entry on buys and exit on sells, so quote costs may differ from the entry estimate. Net profit already includes those costs.

Sparse groups and changing price conditions limit comparisons. Candle fills assume an intraminute price path. No new rules or simulated orders were added.
