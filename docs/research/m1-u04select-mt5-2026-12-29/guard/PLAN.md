# Additional cost check for ESwitch

In the first batch, ESwitch improved historical profit but increased drawdown and reduced the number of scenarios profitable at both costs. The December quote records showed ESwitch enlarging stopped trades at higher costs. This prompted a separate follow-up that reuses those quotes. Their results are exploratory.

Freeze both follow-ups before generating the second batch. Compare E03Q and ESwitch with two variants using the same 4× maximum gross entry exposure and midday break.

1. EGuard preserves the original E03Q entry checks. Allow the U04 switch only when the existing strong signal is present, drawdown is below 2%, ATR covers at least three modeled round trips, the existing volatility ratio is at most 1.5, and the last completed candle's true range is below 2.4 ATR. Use the original U04 fixed exit and capped U04 size where these conditions hold. Otherwise follow E03Q.
2. EHalf has the same checks and exits. On selected trades restore only half the difference between the original E03Q sizing factor and full U04 size, applying the same fraction to the gross ceiling.

Check 576 more 42-session paths using draws starting at 350000 and 351000 with both costs. Compare all four accounts on those same prices, including the original benchmarks. Apply the prior research screens against E03Q. The two path batches share historical inputs. No test uses live execution.
