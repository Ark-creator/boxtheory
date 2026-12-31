# GoldLogic M1 execution study · December 26, 2026

**Keep the scalper out of live trading.** None of the ten changes or two controls passed the [qualification checks](checks.csv). Every one lost money in the seven most recent recorded sessions at all four entry offsets, including under the lower of the two modeled cost settings. This small sample warrants more testing. It cannot tell us how often a future month will be profitable.

[Interactive timing comparison](index.html) · [Test rules](PLAN.md) · [Data coverage](coverage.csv) · [Native and demo checks](VALIDATION.md)

## What changed with more quotes

The broker's MT5 terminal returned December 4, 2026 as the first XAUUSD-STDc quote from five [tick requests](https://www.mql5.com/en/docs/python_metatrader5/mt5copyticksfrom_py) starting as early as January 2. This is the earliest available through this session. The additional 2,706,248 bid and ask updates cover December 16–24. With the earlier eight sessions there are 6,416,280 quotes over 15 sessions. The bid path reproduces all 20,474 M1 candles and their tick volumes. The overlapping December 4 quotes matched exactly, as did 22,045 overlapping minute candles. [Data audit](history.json)

Each period starts at $1,000. The combined run reinvests through all 15 sessions, so its net can differ slightly from adding two fresh starts. The 231-session M1 research had already used some of the later dates. These results are retrospective. There are no broker statements or demo fills here.

### Net USD after modeled costs

| Strategy | Dec 4–15 at first quote | Dec 16–24 at first quote | All 15 at first quote | All 15 at 250 ms | All 15 at 500 ms | All 15 at 1 s |
|---|---:|---:|---:|---:|---:|---:|
| Trial 07 | +7.48 | -12.44 | -5.08 | -13.08 | -27.51 | -13.25 |
| Momentum 09 | +9.33 | -15.83 | -6.69 | -22.78 | -37.05 | -44.06 |
| E01 Retest | +2.52 | -17.42 | -15.07 | -23.14 | -37.33 | -28.13 |
| E02 Breakout limits | +21.03 | -27.07 | -6.66 | -27.47 | -41.50 | -32.84 |
| E03 All flat limits | +28.57 | -16.91 | +11.14 | -16.86 | -26.92 | -17.22 |
| E04 Spread filter | +10.26 | -1.22 | +9.21 | -15.33 | -22.35 | -30.47 |
| E05 Quote retry | +9.33 | -32.11 | -23.06 | -33.91 | -43.12 | -48.54 |
| E06 Adaptive bracket | +10.96 | -16.35 | -5.47 | -0.52 | -19.83 | -26.88 |
| E07 Trailing stop | +0.29 | -13.02 | -12.75 | -28.43 | -36.29 | -39.08 |
| E08 Earlier band | -20.97 | -29.73 | -50.07 | -58.58 | -58.56 | -49.76 |
| E09 Later band | +30.91 | -11.36 | +19.45 | +11.93 | -2.87 | -3.31 |
| E10 Combined | +8.36 | -22.34 | -14.18 | -14.35 | -28.22 | -23.15 |

These offsets select the first quote available at or after each minute boundary plus the specified time. The strategy can reject that price. The simulation reruns spread, drift, sizing and portfolio checks at the chosen quote. [MT5 execution delay](https://www.metatrader5.com/en/terminal/help/algotrading/testing) instead models the processing of a submitted order. That native test remains pending.

## What each change taught us

- **E01** replaced immediate breakouts with a one-minute retest. It reduced the 15-session count from 26 to 16 and reduced first-quote net by $8.38.
- **E02 and E03** tested simulated limits from a flat account. E02 filled seven limit entries and six expired. E03 filled 16 and 13 expired. E03 gained $11.14 at first quote, then lost $16.86 at 250 ms. The fills assume full size after the opposite quote crosses by one cent. Real queue position, partial fills, rejection and cancellation latency are unknown.
- **E04** rejected quotes wider than the prior minute's median. It came closest to breaking even on the newer dates with a $1.22 loss at first quote. Its 15-session net dropped $39.68 with a one-second offset.
- **E05** let a flat account wait briefly for the bracket to become valid. One retry opened a trade in the first-quote run. Changed positions and daily limits can also affect later entries. Net fell to −$23.06.
- **E06** widened the stop by 0.15 ATR and reduced the target cap from 4R to 3R when the previous minute spanned at least 1.5 ATR. The 2026 candle result was the strongest. Its advantage did not persist in 2025 or the newest tick sample.
- **E07** moved trailing stops 610 times in the longer M1 study. Net fell to $20.51 and drawdown rose to 17.32%. Moving a stop can protect a trade but also end a profitable run prematurely.
- **E08 and E09** separated 09:00–13:59 and 14:00–18:59 on the broker clock. The earlier band lost $50.07 at first quote. The later band earned $19.45, driven by three winning trades on December 4 and 15. It lost $11.36 in the new seven sessions. These are approximate London and New York bands. An exact timezone and daylight-saving mapping was unavailable.
- **E10** combined the retest, spread filter, quote retry and adaptive bracket. Its nine successful retries in the first-quote run did not produce a net profit.

[288 tick runs](ticks.csv) · [Trade ledger](tick-trades.csv) · [Entry decisions](decisions.csv) · [Timing attribution](timing.csv)

## Why E06 did not qualify

For the same 15 dates, E06 lost $3.75 on M1 candles at a fixed 0.22 spread, $5.34 on ordered bid ticks with the same spread, and $5.47 on actual bid and ask quotes. Changing to recorded spreads accounted for about $0.13 of the deterioration in that sequence. The dates themselves were already unprofitable in the candle model. [Matched dates](matched-dates.csv)

Waiting one second increased the loss by $21.41 to $26.88. Five omitted entries had contributed +$5.74. Three new entries lost $15.46. P&L on 18 entries matching by minute and direction fell by $0.20. The biggest change came from which signals qualified. Figures are independently rounded.

At first quote, E06 executed 23 trades, 11 buys and 12 sells. It averaged 1.53 trades per session and held two simultaneously at most. The 0.50% planned loss budget used the lower of balance and equity with 1:500 margin modeling. The combined planned risk peaked at 1.00%. Twelve realized losses exceeded 0.50% because the first executable quote could cross the stop. The worst was 0.5492%, about $5.50. Modeled total costs were $15.41. The worst day lost $15.68.

## Longer MT5 candle checks

The main model spans February 2 through December 22, 2026. It assumes a 0.22 spread, $0.10 adverse movement per market fill and $0.07 per ounce round trip. Drawdown includes intrabar open losses under conservative price ordering. Entries from limits, observed-spread filters and quote retries require actual quote sequences. Their candle results are left blank in [the checks](checks.csv).

| Model | 231-session net | Equity drawdown | Trades | Median two-month end | Losing two-month starts |
|---|---:|---:|---:|---:|---:|
| Trial 07 | +$228.29 | 13.98% | 318 | $992.13 | 103 of 189 |
| Momentum 09 | +$188.47 | 9.58% | 438 | $1,020.17 | 65 of 189 |
| E01 | +$156.08 | 11.29% | 331 | $1,004.66 | 89 of 189 |
| E06 | +$252.00 | 9.77% | 423 | $1,015.32 | 65 of 189 |
| E07 | +$20.51 | 17.32% | 457 | $977.50 | 134 of 189 |
| E08 | −$39.39 | 7.76% | 201 | $990.44 | 113 of 189 |
| E09 | +$230.77 | 14.57% | 317 | $983.86 | 111 of 189 |

E06 made 191 buys and 232 sells, averaging 1.83 trades per session with up to three simultaneous positions. Widening the spread to 0.32 reduced net to $201.59 and increased drawdown to 10.53%. Doubling slippage and fees at the base spread reduced net to $115.96 and increased drawdown to 15.70%. No one- or two-month simulation doubled the starting capital. The best two-month finish across these seven configurations was $1,232.45 for E09. E06's best was $1,175.91. The windows overlap, so their counts do not represent independent probabilities.

[35 candle runs](candles.csv) · [Candle trades](candle-trades.csv) · [Window summary](window-summary.csv) · [Restarts](windows.csv) · [Direct replay checks](window-audit.csv)

### Additional 2025 check

After reviewing the 2026 results, we kept the two controls and E06 fixed and checked 80 earlier MT5 sessions from August 25 through December 31, 2025. We excluded four sessions with gaps and the next two sessions after each. One uncertain H4 close fell within some longer lookbacks. Setting it to either recorded daily extreme left the signals unchanged. No 2025 tick replay was possible.

| Strategy | Net | Equity drawdown | Wider spread net | Double slippage and fees net |
|---|---:|---:|---:|---:|
| Trial 07 | +$10.38 | 6.15% | −$38.18 | −$20.80 |
| Momentum 09 | −$72.47 | 11.90% | −$129.73 | −$118.64 |
| E06 | −$77.09 | 12.13% | −$145.84 | −$120.38 |

[Earlier runs](older/results.csv) · [2025 coverage and exclusions](older/coverage.json)

**Next step** is to freeze these settings and collect new broker sessions on a separate demo terminal. Compare the controls and both experimental presets under native real-tick execution with broker costs. Keep the $1,000 simulation and 0.50% budget fixed. The results do not support increasing risk or relying on a one- or two-month doubling target.
