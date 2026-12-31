# Adaptive exits only

The comparison of shared fills in [profit changes](profit-change.csv) found a positive historical contribution from changed exits in both J12 and J17. This motivated a final exploratory comparison after the other results were seen. It does not alter the 16-way selection.

J18-P35 starts with capped U04, preserves its trade and sizing logic with a 4× gross limit, and uses J12’s adaptive stops. Strong directional moves retain fixed stops. Other trades can tighten after a gain of 1.75 initial stop distances with two ATRs of spacing. Every initial order has a fixed protective stop, target and one-hour expiry. Removing the entry filters does not guarantee identical trades because a stop changes later balances and holdings.

Compare on the same archives and main and 64 variable delays. Check adverse jumps. Use 16 new draws numbered 324000–324015 at two cost levels for each of the twelve price transformations. Compare capped U04, G15D4, J12 and J18 on identical prices. Report the result even if it fails. This is the final comparison on these archives for this study.
