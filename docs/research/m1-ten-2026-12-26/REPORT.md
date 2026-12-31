# Round 19 · Ten simultaneous gold positions

**Raising the position limit increased losses for SwingOverlap.** It took nine more trades over 231 sessions, lost an additional $33.77 and had a larger drawdown. Covered had the highest simulated net profit of the four policies on the broker history. It never needed more than two slots and did poorly on a second source of prices.

[Capacity controls](capacity.csv) · [Same-date comparison](matched-feeds.csv) · [Trade ledger](trades.csv)

## What changed

Version 1.05 allows up to ten open tickets in total across buys and sells. The new presets also allow ten entries per day so that the previous eight-entry cutoff cannot prevent the ninth and tenth tickets. A closed trade frees a slot but still counts toward the day's entries. Three losing exits halt new entries for that day. Open tickets keep their individual stops, targets and expiries. The expert accepts at most one new signal per minute.

The replay started with $1,000 equivalent and used 1:500 leverage, one ounce per lot and 0.01 lot increments. Each trade risks up to 0.50% of the lower of current balance and equity at sizing. Ten equal $5 risk budgets would sum to $50. This sum describes planned risk. Changing equity, offsetting trades, gaps and execution costs can change the actual loss. The largest total planned risk at entry in the 3R SwingOverlap base replay was about 4.00%.

## Broker history, February 2 through December 22, 2026

The table uses XAUUSD-STDc one-minute bars over 231 sessions and a 3R target cap, shortened near support or resistance. The base model uses a $0.22 spread per ounce, $0.10 adverse slippage per side and a $0.07 round-trip fee per ounce. Each row starts fresh. Drawdown is the largest simulated percentage decline from an equity peak.

| Policy | Closed trades | Trades per session | Entries against an open trade | Peak open | Net after costs | Max equity drawdown |
|---|---:|---:|---:|---:|---:|---:|
| Classic | 311 | 1.35 | 0 | 2 | +$82.54 | 14.37% |
| Independent | 324 | 1.40 | 0 | 3 | +$138.04 | 12.45% |
| Covered | 320 | 1.39 | 0 | 2 | +$146.84 | 11.28% |
| SwingOverlap | 460 | 1.99 | 188 | 8 | −$69.89 | 21.10% |

Covered took 179 buys and 141 sells. All 11 entries made while another trade was open were in the same direction. SwingOverlap took 234 buys and 226 sells. It also looked for a two-candle reversal against an open position. The extra capacity changed only SwingOverlap among these four policies.

A new ticket counts once in the opposite column if at least one opposing ticket was active at entry. The 188 such trades together lost $191.58. This is their contribution to the recorded result. Removing them would change subsequent signals, lot sizes and daily limits, so the difference between two complete runs is the better measure of a rule change.

### Which limit mattered for SwingOverlap?

| Open limit | Entries allowed per day | Trades | Peak open | Net | Max equity drawdown |
|---:|---:|---:|---:|---:|---:|
| 4 | 8 | 451 | 4 | −$36.12 | 18.02% |
| 4 | 10 | 451 | 4 | −$36.12 | 18.02% |
| 10 | 8 | 457 | 7 | −$63.84 | 20.53% |
| 10 | 10 | 460 | 8 | −$69.89 | 21.10% |

The busiest day had nine entries in the last row. Increasing the daily limit alone left the four-slot result unchanged. At ten slots a $0.32 spread reduced SwingOverlap net to −$128.87 and Covered net to +$28.41. Doubling fees and slippage separately at the original spread gave −$177.84 and +$38.49 respectively.

## What an alternative historical data feed means

Twelve Data supplied a second archive of XAU/USD one-minute prices. A strategy can react differently if one provider records a slightly higher high, lower low or different close. That can change a moving average, whether a reversal qualifies, or whether a stop is hit. These are two histories of gold prices. Neither replay is a record of trades placed on an account.

The earlier +$146.84 and −$47.11 for Covered used different dates, sources and spread assumptions. To isolate the source comparison, each row below uses the same July 1 through August 31, 2026 window, 44 sessions, ten slots, ten daily entries, 3R cap, starting funds, fees, slippage and indicated spread for both sources. Each cell gives net profit or loss and trade count.

| Policy | Assumed spread per ounce | Broker history | Twelve Data |
|---|---:|---:|---:|
| Covered | $0.22 | +$1.23 (67) | −$123.33 (55) |
| Covered | $0.37 | −$33.90 (52) | −$47.11 (31) |
| SwingOverlap | $0.22 | +$11.24 (82) | −$133.03 (69) |
| SwingOverlap | $0.37 | −$28.24 (59) | −$47.04 (40) |

The comparison shows sensitivity to the price history even with equal modeled costs. A different spread can exclude setups and change later trades, so a wider spread can sometimes produce a smaller total loss. The Twelve Data archive has no historical bid/ask ticks. Its minute prices served as a bid proxy, with a modeled spread, June indicator warmup and UTC+3 as a proxy for broker time. The quote basis, session boundaries and holiday treatment may differ from the broker's. One-minute bars also leave the sequence of intraminute prices uncertain.

## Verification and limits

The offline replay in `scripts/research/m1_ten.py` checked the earlier four-slot results before comparing the new settings. The capacity file includes 2R and 3R caps, the cost variations and a separate eight-session sample of recorded quotes. The trade ledger contains the ten-slot base runs at both caps. Filter by policy and target before adding up profit. Side 1 means buy and −1 means sell. If a new entry shares a minute with an exit, the simulator entered first and the stop or target was hit later within that bar. An exit at the opening quote blocks entry for that minute. These tests reuse historical data and overlap in time.

The compiled expert is restricted to Strategy Tester. A mock execution test opened five buys and five sells, rejected an eleventh order and verified individual exits. That checks capacity. The performance figures come from Python simulations. Native MT5 tick testing and independent forward validation remain outstanding. The results do not establish dependable real-money profitability.
