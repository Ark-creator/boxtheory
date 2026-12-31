# MT5 gold | Do the candles and quotes agree?

**All 45 previous strategies lost money in the 13 sessions shared by both archives, even in the candle simulation.** Execution timing changed which trades filled. The evidence points to a weak market period as well as execution sensitivity.

Each row starts independently at $1,000. All figures are simulated net USD including modeled fees and slippage. The first two columns use a $0.22 spread. The last two use recorded bid and ask prices. Delayed orders assume a 150 ms check and 250 ms transit.

| Model and dates in December 2026 | M1 | Ordered ticks at fixed spread | Instant quotes | Delayed quotes |
|---|---:|---:|---:|---:|
| U01B, 4–22 | −$22.71 | −$23.58 | −$23.75 | −$25.95 |
| T01A, 4–22 | −$3.69 | −$4.35 | −$4.55 | −$6.69 |
| U01B, 4–24 | −$20.59 | −$21.64 | −$21.82 | −$19.47 |
| T01A, 4–24 | −$0.85 | −$1.92 | −$2.31 | −$3.99 |

Across all 15 sessions U01B filled 17 trades in both quote modes, with only 14 in common. T01A shared 10 fills, losing four and adding three with delay. Both missed the December 8 buy at 13:00 and entered twice later that day because the gain pause never triggered. [All replays](replays.csv) · [Matched entries](matched.csv) · [Changed decisions](changed.csv)

Price gaps matter even at fixed spread. On December 21, the 11:09 short in U01C and T01C closed at break-even on candles but lost $1.02 on ordered ticks. After the 12:21 trade, the tick simulation had three daily losses and blocked an entry at 14:32. [Affected tickets](repriced.csv)

## Coverage and timing checks

- Every one of 20,474 minute timestamps, bid OHLC bars and tick volumes matched the 6,416,280 archived quote records. No decision minute lacked a quote. The 71 B02 signal minutes received their first quote within 409 ms. [Coverage](coverage.csv) · [First quotes](first-quotes.csv)
- One candle spread field differed from the minimum observed spread, $0.26 versus $0.21 at 23:30 on December 11. It fell outside trading hours. Neither execution model uses that field. [Spread comparison](spread-check.csv)
- Rebuilding candles from quotes and perturbing the current bar after removing future bars preserved all tested signal decisions. Closed M5, M15, M30, H1, H4 and D1 timing and ATR14 checks passed. [Signal counts](signals.csv) · [Indicator audit](indicators.csv)
- The quote archive covers only December 4–24. It cannot verify execution in the 80 eligible 2025 sessions or the rest of 2026. The two December windows overlap and the strategies share signals. These checks provide no independent forward sample.

Reproduce with `scripts/research/m1_stability_data.py` and the private archives.
