# The entry-rule grid (58 days, 21629 daytime triggers, 14709 reached 85% and could be priced; 40 left out: a sale the pool data can't price under some setting)

today's rule (85%, 15 s) against the data's own look column: 14732 of 14749 decisions the same; of the 5145 the data's look bought, 5137 at the same scan. The fast look against history_backtest.look: 0 of 54520 (coin, setting) pairs differ

### by points a trigger

Picks, week by week: 08-17 L85_C0, 08-24 L95_C15, 08-31 L95_C15, 09-07 L95_C45, 09-14 L95_C15, 09-21 L95_C0, 09-28 L95_C45, 10-05 L95_C45, 10-12 L95_C45

| line of the bar | read | holds |
|---|---|---|
| 1. gain a buy >= +1, 90% above 0 | -0.67 (-2.57 to +1.34) | False |
| 2. weeks up, 6 of 9 | 3 of 9 | False |
| 3. lift a buy vs a same-share random skip, p < 0.0012 | -2.23, p 0.9620 | False |
| 4. without the top 1% / with a 4 s fill | +3.33 / -0.45 | False |
| 5. keeps half of today's buys | 37% | False |
| 6. same sign, old 48 days and fresh 10 | +0.86 / -6.42 | False |

**does not clear**

### by the excess over a random skip

Picks, week by week: 08-17 L85_C0, 08-24 L85_C0, 08-31 L87.5_C15, 09-07 L87.5_C0, 09-14 L87.5_C15, 09-21 L87.5_C0, 09-28 L87.5_C0, 10-05 L95_C0, 10-12 L87.5_C15

| line of the bar | read | holds |
|---|---|---|
| 1. gain a buy >= +1, 90% above 0 | -2.58 (-4.09 to -1.04) | False |
| 2. weeks up, 6 of 9 | 3 of 9 | False |
| 3. lift a buy vs a same-share random skip, p < 0.0012 | -1.66, p nan | False |
| 4. without the top 1% / with a 4 s fill | -6.97 / -2.79 | False |
| 5. keeps half of today's buys | 121% | True |
| 6. same sign, old 48 days and fresh 10 | -1.91 / -5.10 | False |

**does not clear**

