# Bear and BuyRisk on 384 additional simulated gold paths

**BearRisk finished ahead of its $1,000 starting balance at both costs on 203 of 384 paths.** It had the lowest worst equity drawdown at 7.27%. Bear had the highest median under higher costs and the most paths profitable in both halves. No replay reached $4,000. BearRisk recorded the highest balance with all positions closed at $1,258.58.

| Account | Profitable at both costs | Both halves at both costs | Median net, standard | Median net, higher costs | Worst drawdown | Worst net |
|---|---:|---:|---:|---:|---:|---:|
| E03Q | 185 | 88 | +$6.10 | +$4.88 | 7.83% | −$76.59 |
| Bear | 197 | 90 | +$7.26 | +$5.34 | 7.68% | −$74.75 |
| BuyRisk | 191 | 78 | +$6.61 | +$3.53 | 8.00% | −$68.23 |
| BearRisk | 203 | 82 | +$7.52 | +$3.63 | 7.27% | −$63.94 |

Each replay covered 42 sessions. The second 21-session half inherited the first half's closing balance. The last two columns cover both cost assumptions.

## Where the combination helped

BearRisk used Bear's confirmed sells and original buys, then halved the buy risk budget and buy gross exposure limit using BuyRisk's existing rules. The median standard-cost buy contribution improved from −$2.05 for Bear to −$0.94 for BearRisk. Each traded a median 17 buys and 21 sells across 20 active days.

| BearRisk compared with | Higher net at both costs | Lower net at both costs | Higher net and lower drawdown at both costs |
|---|---:|---:|---:|
| E03Q | 204 | 98 | 174 |
| Bear | 173 | 130 | 141 |
| BuyRisk | 224 | 91 | 142 |

The comparisons use identical prices. A smaller loss counts as a higher net. Each strategy's median was positive at both costs in nine of the twelve market conditions. In quiet ranges and in random-direction markets, BearRisk had only seven profitable paths out of 32 in each condition.

## Scope

This exploratory combination followed the [initial directional study](../SCENARIOS.md). The 32 new sequences used five-session blocks trimmed to 42 days, starting at draw 354000. Each supplied twelve price transformations. No earlier sequence or price fingerprint recurred. The draws reuse 230 historical days and omit the longer-block design, so the counts cannot establish live success probabilities.

The 3,072 replays kept the midday break, existing exits and both cost settings. Standard per-ounce costs were $0.22 spread, $0.10 slippage per fill and $0.07 round-trip fee. Higher costs were $0.32, $0.20 and $0.14 respectively. Every price path covered 600 decision minutes per session before excluding midday entries. All accounts traded and none triggered stop-out. Removing the last half of the prices left first-half trades and balances unchanged in 96 checks across all twelve conditions.

[Price fingerprints and source days](prices.csv) · [Account replays](results.csv) · [Results by market condition](summary.csv)
