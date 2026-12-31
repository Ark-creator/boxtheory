# Selecting U04 trades under sudden adverse price moves

Each gap column shows the largest loss relative to equity immediately before a hypothetical jump. The research limit is a 10% loss on the 2% move.

| Account | Fills | U04 overrides | Peak at order | Peak held | 0.5% gap | 1% gap | 2% gap |
|---|---:|---:|---:|---:|---:|---:|---:|
| E03Q-P35 | 296 | 0 | 4.00× | 4.04× | 2.02% | 4.04% | 8.08% |
| UE48-P35 | 292 | 0 | 4.80× | 4.85× | 2.42% | 4.85% | 9.70% |
| EOnly-P35 | 84 | 0 | 4.00× | 4.04× | 2.02% | 4.04% | 8.09% |
| UOnly-P35 | 84 | 0 | 4.80× | 4.85× | 2.42% | 4.85% | 9.69% |
| EFixed-P35 | 300 | 79 | 4.00× | 4.05× | 2.03% | 4.05% | 8.10% |
| UFixed-P35 | 295 | 76 | 4.80× | 4.83× | 2.42% | 4.83% | 9.66% |
| ESwitch-P35 | 285 | 60 | 4.00× | 4.07× | 2.04% | 4.07% | 8.15% |
| USwitch-P35 | 288 | 46 | 4.80× | 4.88× | 2.44% | 4.89% | 9.77% |
| ECap-P35 | 273 | 273 | 4.00× | 4.08× | 2.04% | 4.08% | 8.16% |
| UCap-P35 | 262 | 262 | 4.80× | 4.88× | 2.44% | 4.88% | 9.76% |

Overrides count entries using the new U04 rule. A parent may already use fixed exits. Order exposure divides total ask value by the smaller of balance and equity. Held exposure divides bid value by net liquidation equity.

- ESwitch had 5,237 exposed minutes, including 295 in the midday break. The largest loss on a 2% jump was 8.148% versus 8.082% for E03Q.
- USwitch had 5,098 exposed minutes, including 308 in the midday break. The largest loss on a 2% jump was 9.770% versus 9.695% for UE48.

## Strong setups

Excluding 12:00–14:59 broker time left 895 proposals in 2026. 357 qualified as strong, including 344 original signals and 13 EMA pullbacks. The split was 28 buys and 329 sells. These counts precede order checks.

We rebuilt the flag from the completed H1 and H4 trend, aligned M5, M15 and M30 bodies and the last closed M1 body of at least half an ATR in the proposed direction. All flags matched for 2025, 2026 and the overlapping quote sample. Unused timestamps in the original flag set cannot trigger orders without a corresponding proposal.

## Method

Each account started at $1,000 with 1:500 leverage over 231 MT5 sessions from February 2 to December 22, 2026. We matched fills and stop changes to the standard-cost ledger and checked selected trades, lot sizes, daily and combined risk, open quantities and both prior controls.

Each exposed minute received a separate shock after opening fills and stop updates, before the high and low. Bids moved against the position, rounded outward to cents. The spread stayed at $0.22, slippage at $0.10 per fill and round-trip fees at $0.07 per ounce. A jump may cross a stop. Adjacent observations overlap. These hypothetical losses measure sensitivity, without estimating odds or actual liquidation prices.

[Summary](summary.csv) · [Strong signals](signals.csv) · [Worst observations](extremes.csv) · [Margin warnings](incidents.csv)

Reproduce with the saved archives, history, trades and stop ledgers by running `mt5_bridge\.venv\Scripts\python.exe -B scripts\research\m1_u04select_gaps.py` from the project root.
