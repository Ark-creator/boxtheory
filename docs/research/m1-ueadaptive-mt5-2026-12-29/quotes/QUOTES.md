# Adaptive gold sizing on recorded bid and ask prices

**Both switches lost more money and had larger drawdowns than UEdef in every paired comparison.** Each switch faced the same 65 timing schedules at two cost levels. Neither achieved a positive result.

| Model | Standard fixed net | Fixed drawdown | Standard variable median net | Profitable schedules | Higher-cost fixed net | Higher-cost variable median net | Profitable schedules |
|---|---:|---:|---:|---:|---:|---:|---:|
| E03Q | −$16.28 | 2.65% | −$18.11 | 0/64 | −$12.43 | −$12.93 | 0/64 |
| U04 | +$50.91 | 10.79% | −$23.07 | 25/64 | −$127.84 | −$127.57 | 0/64 |
| UEdef | −$19.17 | 2.62% | −$20.30 | 0/64 | −$10.14 | −$10.42 | 0/64 |
| UE48 | −$22.96 | 2.68% | −$24.91 | 0/64 | −$11.74 | −$12.03 | 0/64 |
| UE80 | −$28.25 | 3.18% | −$28.10 | 0/64 | −$18.17 | −$18.40 | 0/64 |

## What happened at the switch

UE48 increased size on a December 7 buy and December 22 and 23 sells at standard fixed timing. All three hit their stops, losing $16.01 combined. Compared with UEdef, which also traded those minutes, the account lost an additional $3.79 overall. UE80 increased size on the first two trades, losing $19.70. By the third entry its drawdown had crossed the 2% threshold for reduced size.

On the December 14 short and December 23 buy that earned U04 a combined $161.63, UE48 classified both signals as weak. Its reduced positions earned $3.16 combined. U04’s other ten trades lost $110.72. Higher costs changed trade eligibility. At the higher fixed costs UE48 increased size only on a December 24 buy that lost $9.56. UEdef had the smallest median loss under higher costs.

## Scope and checks

The latest verified local MT5 XAUUSD-STDc archive covers 6,416,280 quotes over 15 sessions, December 4–24, 2026. No later verified project capture was available. Every schedule reused those prices. The counts measure sensitivity to delays and cannot estimate the chance of future profit.

The [study plan](../PLAN.md) starts every account with $1,000 and models 1:500 leverage. Fixed timing uses a 150 ms check followed by 250 ms transit. The 64 variable schedules pair random 50–300 ms checks and 100–500 ms transit by minute across models and costs. Spreads remain as recorded. Higher costs double the standard $0.10 adverse move per fill and $0.07 round-trip fee per ounce.

The replay reproduced all 260 original control results and checked sizing and route choices against completed candles, submission prices and account state. Across 650 simulated accounts, 9,234 trades reconciled. U04’s largest ticket loss reached 3.56% and its largest session loss reached 4.02%, exceeding their planned limits. Neither adaptive switch exceeded those limits. The summary’s common dates end December 22, when the historical candle study ends. Removing a best day from recorded profit is an arithmetic check that leaves later decisions unchanged.

[Summary](summary.csv) · [Fixed runs](fixed.csv) · [Variable runs](delay.csv) · [Fixed trades](trades.csv) · [Fixed decisions](decisions.csv) · [Risk](risk.csv) · [Limit overruns](overruns.csv)
