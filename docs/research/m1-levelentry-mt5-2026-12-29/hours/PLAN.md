# Exploratory time-of-day check

The 12:00–14:59 broker-time trades in the E03Q July restart were weak. To test whether the clock alone was useful, rerun both original parents three times, skipping entries in just one of the existing blocks each time. Keep every position's normal exit logic and re-evaluate account state at each decision. Use both costs and the same prices as the main tests for paired comparison. The historical and quote samples were already examined. Treat all three exclusions as exploratory regardless of their scores and keep them out of the six-filter ranking.
