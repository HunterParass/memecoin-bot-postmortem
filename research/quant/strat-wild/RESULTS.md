# strat-wild: machine pattern recognition on the curve (quant round, Ideas #404)

**In one breath:** I let machines read the coins' price-and-flow paths in every way I could think of (nearest
neighbours, time-warped matching, climb-shape clusters, gradient-boosted path models, regime switching, market
waves, model sizing and model exits, ensembles), and, once wallets() landed, the early universe (every trigger
coin, decided 60-120 s after the scanner first sees it at 60%, before anyone knows whether it reaches 85%). 45
variants, all walk-forward on discovery only. **None passes the bar** (P(mean<=0) under 0.05/45 = 0.0011). Two
pattern readers *at the bot's own look* come closest and beat today's rule on the same days by 4-8 points a trade,
and a small GBM in the early universe turns a -11%-a-trade universe into +5.5%; those three are my finalists. The
model that picks *when* to buy among all moments on the curve loses money after 85% (and is jackpot-driven before
it).

## The setup (what every number below means)

- **Universe.** A coin that has shown 85%+ by the decision: its 85% trade's second is over and the scanner has
  seen it (`seen_ts`). curve() holds only coins that got to 85%, so a decision before that would pick coins that
  later get there. The scanner's own checks that need no outcome: a standard curve, a creator fee of 1% or less, 12 h
  old at most. Each coin once, at its first trigger row (qlab's Nov 15 fix).
- **Decisions.** On the scanner's 5 s poll grid from that first moment: every 5 s for 2 minutes, then every 15 s to
  30 minutes (343,173 decisions on 7,869 coins). A decision at q sees only trades of the seconds over by then
  (ts <= q - 1, as the scanner does), fills 2 s later at the curve's last price (`qlab.fill_curve`), and is never
  before `seen_ts` (`qlab.check_entry`, run on every finalist trade).
- **"The look."** The decision 15 s after the first one: the bot's own 15 s look at 85% (5,856 coins have one; a coin
  that graduates in the first 17 s doesn't). The look-based strategies buy only at 85-97% there, as the bot does.
- **Exit (every strategy, the label of every decision).** Hold. If the coin graduates: the bot's hybrid, judged on
  the pool's 1-second candles closed by g+30 s (under 1.1x the graduation price: sell, filled at g+32 s; else sell
  at g+302 s). If not by 2 h after the buy: sell on the curve then (the bot's time stop). `qlab.net` at the audited
  costs. 639 decisions (0.2%) on graduates with no pool price are left out, as the rule's NO_POOL coins are.
- **Calibration of my exit** (`check_exit.py`, the rule's own 531 buys on 6 days, from its entry time and price):
  median difference 0.00 points, mean +0.16 points; 43% within 1 point, 81% within 5. The rest is the sale time: the
  rule sells on the agent's buy / when its boost is done (g+241-332 s), I sell at g+302 s. Unbiased, noisier.
- **Walk-forward.** The first 10 discovery days (Aug 10-20) only train. Every model for day d was fitted on days
  before d only (the path GBMs refit every 2nd day, the look GBM and the neighbours every day; clusters by week). All
  numbers are on the 19 walk-forward days, Aug 21 - Sep 13 (4 weeks), next to the rule on the same days.
- **Positions.** "max open" is the most positions held at once; the `_cap2` variants hold at most the bot's 2 (a
  signal that finds both slots full is skipped, the coin can still be bought at a later signal).

## The baselines

```
BASELINE (today's rule, the walk-forward days): 907 trades on 19 days, mean -0.15% (90% -3.29 to +3.25), median +3.52%, without the top 1% -4.22%, weeks up 2/4, -1.3 stakes; P(mean<=0) 0.538 vs 0.0500 for 1 tries -> not yet
BASELINE (today's rule, all discovery): 1547 trades on 29 days, mean -1.71% (90% -4.23 to +0.97), median +1.74%, without the top 1% -5.02%, weeks up 1/5, -26.4 stakes; P(mean<=0) 0.855 vs 0.0500 for 1 tries -> not yet
replica: every look at 85-97%, my exit, walk-forward days: 1269 trades on 19 days, mean +1.28% (90% -2.09 to +4.62), median +1.14%, without the top 1% -3.47%, weeks up 2/4, +16.3 stakes; max open 7
replica, 2 slots: 986 trades on 19 days, mean +2.20% (90% -1.25 to +5.63), median +1.77%, without the top 1% -2.98%, weeks up 3/4, +21.6 stakes; max open 2
```

The replica (my look and my exit, all hours) is the apples-to-apples line for the look strategies: they choose
among exactly these buys.

## Everything I tried: 45 variants (every line scored against all 45)

Sections 1-7 (35 variants) came first; section 8 (10, the early universe) was set before any of its results were
read, once the wallets landed.

### 1. Nearest-neighbour path matching at the look (8 + 3 diagnostics)

Each look is a 67-number picture: the last 2 minutes of price (24 points, 5 s apart) and net order flow (24), the
climb's shape from the scanner's first look (16 time-normalized points), the price now, the time since the first
look, the climb's time. Standardized on the library; the 25 nearest looks **of earlier days**; buy when their mean
(clipped) outcome is above the bar.

```
knn/knn25>0: 518 trades on 19 days, mean +8.11% (90% +1.80 to +14.71), median +1.87%, without the top 1% +1.78%, weeks up 3/4, +42.0 stakes; P(mean<=0) 0.016 vs 0.0011 for 45 tries -> not yet; max open 5
knn/knn25>10: 201 trades on 19 days, mean +8.31% (90% -1.26 to +19.92), median +1.49%, without the top 1% +1.90%, weeks up 4/4, +16.7 stakes; P(mean<=0) 0.085 vs 0.0011 for 45 tries -> not yet; max open 3
knn/knn25>0_cap2: 490 trades on 19 days, mean +9.09% (90% +2.53 to +15.65), median +1.87%, without the top 1% +3.19%, weeks up 3/4, +44.6 stakes; P(mean<=0) 0.009 vs 0.0011 for 45 tries -> not yet; max open 2
knn/knn_dtw25>0: 493 trades on 19 days, mean +6.95% (90% +0.04 to +13.61), median +1.86%, without the top 1% +2.32%, weeks up 2/4, +34.3 stakes; P(mean<=0) 0.049 vs 0.0011 for 45 tries -> not yet; max open 4
knn/knn_dtw25>10: 225 trades on 19 days, mean +6.27% (90% -0.40 to +12.76), median +1.87%, without the top 1% +3.06%, weeks up 3/4, +14.1 stakes; P(mean<=0) 0.062 vs 0.0011 for 45 tries -> not yet; max open 3
knn/knn25_inrange>0: 496 trades on 19 days, mean +2.75% (90% -2.25 to +8.47), median -0.53%, without the top 1% -1.28%, weeks up 2/4, +13.6 stakes; P(mean<=0) 0.197 vs 0.0011 for 45 tries -> not yet; max open 4
knn_diag/knn50>0: 477 trades on 19 days, mean +5.85% (90% -0.71 to +12.66), median +1.32%, without the top 1% -0.02%, weeks up 2/4, +27.9 stakes; P(mean<=0) 0.070 vs 0.0011 for 45 tries -> not yet; max open 4
knn_diag/knn25_path_only>0: 559 trades on 19 days, mean +2.06% (90% -3.01 to +7.40), median +0.68%, without the top 1% -2.02%, weeks up 3/4, +11.5 stakes; P(mean<=0) 0.247 vs 0.0011 for 45 tries -> not yet; max open 5
knn_diag/knn25_climb_only>0: 514 trades on 19 days, mean +3.41% (90% -1.78 to +8.51), median +3.26%, without the top 1% -1.05%, weeks up 2/4, +17.5 stakes; P(mean<=0) 0.144 vs 0.0011 for 45 tries -> not yet; max open 5
```

DTW: the price path matched with a time warp (a Sakoe-Chiba band of 3 steps) among the 200 nearest by plain
distance. `inrange`: library and queries both only the looks at 85-97%. The neighbours buy faster climbs (318 s
from the first look vs 540 s for the looks they skip), at the same price (0.89x) and the same graduation rate (86%):
they pick better pool outcomes, not more graduates. Scored with **the rule's own results** instead of my exit, the
rule's buys they pick made +8.47% a trade (317 buys) and the ones they skip -4.83% (587): the effect isn't my exit.
But it is fragile: 50 neighbours instead of 25 halve it, and either half of the picture alone (the last 2 minutes,
or the climb) gives +2-3%.

### 2. A small GBM at the look (4)

The same ~130 features (price returns over 5 s - 10 min, buy/sell SOL and counts, the high and the range, the path
vector, the climb's shape, age, the scanner's first sight, the market: triggers, 85% sightings and graduations in
the last 15/60 min, coins live at 85%+, and the rule's last 10/30 closed trades), one row a coin, fitted on earlier
days' looks (LightGBM, 200 trees of 15 leaves).

```
look_gbm/look_gbm_huber>0: 424 trades on 19 days, mean +5.99% (90% +0.00 to +11.72), median +5.00%, without the top 1% +2.59%, weeks up 3/4, +25.4 stakes; P(mean<=0) 0.050 vs 0.0011 for 45 tries -> not yet; max open 4
look_gbm/look_gbm_huber>0_cap2: 413 trades on 19 days, mean +6.17% (90% +0.19 to +11.76), median +5.06%, without the top 1% +2.68%, weeks up 4/4, +25.5 stakes; P(mean<=0) 0.045 vs 0.0011 for 45 tries -> not yet; max open 2
look_gbm/look_gbm_l2>0: 558 trades on 19 days, mean +5.60% (90% -0.18 to +11.01), median +2.58%, without the top 1% +1.58%, weeks up 3/4, +31.2 stakes; P(mean<=0) 0.053 vs 0.0011 for 45 tries -> not yet; max open 5
look_gbm/look_knn+gbm_rank>0.5: 798 trades on 18 days, mean +4.28% (90% -0.10 to +8.81), median +3.16%, without the top 1% +0.36%, weeks up 2/4, +34.1 stakes; P(mean<=0) 0.055 vs 0.0011 for 45 tries -> not yet; max open 6
```

Its biggest features (gain): the price now, how far under its 5-minute and all-time high, the coin's age, how far
over its 5-minute low, the largest buy of the last minute, the 5-minute net flow and buy share. Added after the
all-moments models failed (below). The least jackpot-driven line I have: median +5%, every week up with 2 slots.
Scored with the rule's own results instead of my exit, the rule's buys it picks made +3.57% (349) and the ones it
skips -2.51% (555): a 6-point gap, smaller than under my exit.

### 3. The path model: WHEN to buy, among every moment on the curve (11)

The wildest one: a GBM over all 343k decisions (refitted every 2nd day on the days before) forecasts the net outcome
of buying right now; buy a coin at the first moment the forecast clears the bar. Variants: the bar, 2 slots, a model
exit (sell on the curve when the forecast for buying now falls under -10% / -5%), sizing by the forecast (0.5x-2x a
stake, scored per stake), and the Huber fit vs. a plain mean (L2) fit.

```
gbm/gbm_enter>5: 1748 trades on 19 days, mean -1.70% (90% -3.64 to +0.34), median +3.52%, without the top 1% -6.18%, weeks up 0/4, -29.8 stakes; P(mean<=0) 0.920 vs 0.0011 for 45 tries -> not yet; max open 11
gbm/gbm_enter>10: 1052 trades on 19 days, mean -2.72% (90% -6.16 to +1.00), median +5.53%, without the top 1% -7.52%, weeks up 1/4, -28.6 stakes; P(mean<=0) 0.887 vs 0.0011 for 45 tries -> not yet; max open 8
gbm/gbm_enter>20: 242 trades on 19 days, mean +1.19% (90% -3.62 to +7.02), median +16.77%, without the top 1% -0.76%, weeks up 3/4, +2.9 stakes; P(mean<=0) 0.337 vs 0.0011 for 45 tries -> not yet; max open 3
gbm/gbm_enter>10_cap2: 672 trades on 19 days, mean -5.31% (90% -10.23 to +0.01), median +2.35%, without the top 1% -10.42%, weeks up 1/4, -35.6 stakes; P(mean<=0) 0.950 vs 0.0011 for 45 tries -> not yet; max open 2
gbm/gbm_enter>10_exit<-10: 1052 trades on 19 days, mean -1.45% (90% -4.14 to +1.06), median -3.82%, without the top 1% -5.82%, weeks up 1/4, -15.2 stakes; P(mean<=0) 0.822 vs 0.0011 for 45 tries -> not yet; max open 5
gbm/gbm_enter>10_sized: 1052 trades on 19 days, mean -2.38% (90% -5.99 to +1.42), median +5.02%, without the top 1% -6.84%, weeks up 0/4, -25.0 stakes; P(mean<=0) 0.847 vs 0.0011 for 45 tries -> not yet; max open 8
gbm_l2/gbm_l2>5: 2644 trades on 19 days, mean -1.93% (90% -4.36 to +0.73), median -2.77%, without the top 1% -7.28%, weeks up 0/4, -51.0 stakes; P(mean<=0) 0.893 vs 0.0011 for 45 tries -> not yet; max open 19
gbm_l2/gbm_l2>10: 1918 trades on 19 days, mean -2.03% (90% -4.70 to +0.60), median -1.99%, without the top 1% -7.35%, weeks up 1/4, -38.9 stakes; P(mean<=0) 0.893 vs 0.0011 for 45 tries -> not yet; max open 17
gbm_l2/gbm_l2>20: 800 trades on 19 days, mean -6.45% (90% -9.95 to -2.70), median -2.66%, without the top 1% -10.87%, weeks up 1/4, -51.6 stakes; P(mean<=0) 0.998 vs 0.0011 for 45 tries -> not yet; max open 10
gbm_l2/gbm_l2>10_cap2: 963 trades on 19 days, mean -2.18% (90% -5.96 to +1.49), median -0.93%, without the top 1% -6.27%, weeks up 1/4, -21.0 stakes; P(mean<=0) 0.840 vs 0.0011 for 45 tries -> not yet; max open 2
gbm_l2/gbm_l2>10_exit<-5: 1918 trades on 19 days, mean -0.72% (90% -2.87 to +1.56), median -3.03%, without the top 1% -5.67%, weeks up 3/4, -13.9 stakes; P(mean<=0) 0.700 vs 0.0011 for 45 tries -> not yet; max open 12
```

Why it fails: a coin that sits on the curve offers the model 100+ chances to look good, and the first chance that
clears the bar is the luckiest-looking one: the forecasts of the moments it buys are biased upward (a forecast over
+20% realized -6.45%). The dying coins (fallen back under 70% after showing 85%) are two thirds of all moments.
The Huber fit learned the typical coin (its buys' median +16.8%) and not the weight of the -85% non-graduates; the
mean (L2) fit is no better. The model exit helps a little (the losers leave earlier) but not enough. Sizing by the
forecast changes nothing: the forecast's size carries no information out of sample.

### 4. Climb-shape clusters (2)

k-means (8 clusters) of the climb from the scanner's first look to the look (16 time-normalized prices, its time),
fitted on the weeks before; buy the clusters whose earlier looks paid.

```
shape/shape8_all_events>0: no trades (clustered over every look, most of them under 85%: no cluster paid)
shape/shape8_inrange>0: 217 trades on 16 days, mean +4.56% (90% -4.42 to +13.65), median +4.27%, without the top 1% +1.90%, weeks up 3/3, +9.9 stakes; P(mean<=0) 0.200 vs 0.0011 for 45 tries -> not yet; max open 5
```

### 5. Regime switching on the rule's own closed trades (4)

Today's rule, trading only while its own trades closed a minute or more before the decision were winning (features
at `decision_ts`).

```
regime/regime_mean10>0: 455 trades on 19 days, mean -5.67% (90% -10.01 to -1.72), median +3.31%, without the top 1% -7.98%, weeks up 1/4, -25.8 stakes; P(mean<=0) 0.989 vs 0.0011 for 45 tries -> not yet; max open 5
regime/regime_mean30>0: 453 trades on 18 days, mean -3.74% (90% -8.71 to +0.53), median +2.53%, without the top 1% -7.29%, weeks up 1/4, -17.0 stakes; P(mean<=0) 0.914 vs 0.0011 for 45 tries -> not yet; max open 6
regime/regime_win10>=0.5: 664 trades on 19 days, mean -0.27% (90% -4.35 to +3.47), median +3.91%, without the top 1% -4.55%, weeks up 2/4, -1.8 stakes; P(mean<=0) 0.541 vs 0.0011 for 45 tries -> not yet; max open 6
regime/regime_mean10<=0_posthoc: 452 trades on 19 days, mean +5.41% (90% -1.39 to +13.97), median +3.58%, without the top 1% +0.41%, weeks up 3/4, +24.5 stakes; P(mean<=0) 0.095 vs 0.0011 for 45 tries -> not yet; max open 8
```

The opposite of momentum: after a good run (often a jackpot among the last 10), the next buys were worse. The flip
(trade only after a losing run) was added after seeing that, so it is post hoc and counted.

### 6. Cross-coin contagion: graduation waves (2)

Today's rule only when the last hour's graduations (or the coins live at 85%+) are at or over the median of the
days before.

```
contagion/wave_m_grad60>=median_before: 374 trades on 14 days, mean -3.52% (90% -10.17 to +2.33), median +2.16%, without the top 1% -5.91%, weeks up 1/3, -13.2 stakes; P(mean<=0) 0.826 vs 0.0011 for 45 tries -> not yet; max open 8
contagion/wave_m_active>=median_before: 411 trades on 19 days, mean -4.03% (90% -8.13 to -0.17), median +2.36%, without the top 1% -7.53%, weeks up 1/4, -16.6 stakes; P(mean<=0) 0.959 vs 0.0011 for 45 tries -> not yet; max open 7
```

Busy markets were worse for the rule, not better.

### 7. Ensembles at the look (3)

Each reader's score ranked against the earlier days' scores only, averaged: the all-moments GBM's forecast at the
look, the neighbours, the clusters.

```
ensemble/ens_rank>0.6: 465 trades on 18 days, mean +3.49% (90% -2.28 to +9.21), median +2.36%, without the top 1% -1.29%, weeks up 2/4, +16.2 stakes; P(mean<=0) 0.153 vs 0.0011 for 45 tries -> not yet; max open 5
ensemble/ens_rank>0.7: 170 trades on 18 days, mean -0.02% (90% -8.39 to +8.47), median +4.39%, without the top 1% -2.44%, weeks up 2/4, -0.0 stakes; P(mean<=0) 0.481 vs 0.0011 for 45 tries -> not yet; max open 4
ensemble/gbm_at_look>10: 85 trades on 18 days, mean +4.83% (90% -6.47 to +15.34), median +10.40%, without the top 1% +4.83%, weeks up 3/4, +4.1 stakes; P(mean<=0) 0.226 vs 0.0011 for 45 tries -> not yet; max open 2
```

Combining weak readers diluted the best one.

### 8. The early universe: every trigger coin, before it shows 85% (10)

`wallets()` holds every trigger coin's trades to 1 h after its trigger, whether or not it ever reaches 85%, so a
decision can come before 85% without survivorship. Decisions from the scanner's first look at 60%+ (`seen_ts`), every
5 s for 2 minutes then every 15 s, to 25 minutes after it (1,010,708 decisions on 14,649 coins). Exit: hold to the
graduation (then the hybrid), or sell on the curve 2 h after the buy and at the latest 59 min after the trigger (the
data ends at 1 h). Buys at 97% or under. The references (not variants): buying every coin at that moment.

```
early_events/early_reference_every_coin_at60_cap2: 1234 trades on 19 days, mean -11.90% (90% -16.70 to -7.32), median -19.14%, without the top 1% -17.31%, weeks up 0/4, -146.8 stakes; max open 2
early_events/early_reference_every_coin_at120_cap2: 1164 trades on 19 days, mean -11.31% (90% -14.81 to -7.81), median -12.40%, without the top 1% -16.18%, weeks up 0/4, -131.7 stakes; max open 2
early_events/early_knn25_at60>10: 596 trades on 19 days, mean -4.67% (90% -9.44 to +0.26), median -12.25%, without the top 1% -8.72%, weeks up 1/4, -27.8 stakes; P(mean<=0) 0.936 vs 0.0011 for 45 tries -> not yet; max open 6
early_events/early_knn25_at60>0: 1478 trades on 19 days, mean -6.59% (90% -10.32 to -2.55), median -17.30%, without the top 1% -11.52%, weeks up 0/4, -97.4 stakes; P(mean<=0) 0.995 vs 0.0011 for 45 tries -> not yet; max open 8
early_events/early_knn25_at60>0_cap2: 911 trades on 19 days, mean -8.03% (90% -14.03 to -1.57), median -20.41%, without the top 1% -13.36%, weeks up 1/4, -73.2 stakes; P(mean<=0) 0.982 vs 0.0011 for 45 tries -> not yet; max open 2
early_events/early_knn25_at120>0_cap2: 730 trades on 19 days, mean -15.21% (90% -21.94 to -8.47), median -37.75%, without the top 1% -20.32%, weeks up 0/4, -111.0 stakes; P(mean<=0) 1.000 vs 0.0011 for 45 tries -> not yet; max open 2
early_events/early_look_gbm_at60>0: 631 trades on 19 days, mean +4.56% (90% -0.38 to +9.97), median +12.41%, without the top 1% +0.99%, weeks up 3/4, +28.8 stakes; P(mean<=0) 0.058 vs 0.0011 for 45 tries -> not yet; max open 6
early_events/early_look_gbm_at60>0_cap2: 553 trades on 19 days, mean +4.30% (90% -1.39 to +10.52), median +12.00%, without the top 1% +1.48%, weeks up 2/4, +23.8 stakes; P(mean<=0) 0.105 vs 0.0011 for 45 tries -> not yet; max open 2
early_events/early_look_gbm_at120>0_cap2: 515 trades on 19 days, mean +5.47% (90% +0.04 to +11.02), median +12.98%, without the top 1% +2.23%, weeks up 3/4, +28.2 stakes; P(mean<=0) 0.049 vs 0.0011 for 45 tries -> not yet; max open 2
early/early_gbm>10: 3019 trades on 19 days, mean -2.25% (90% -5.41 to +0.83), median -8.41%, without the top 1% -7.42%, weeks up 1/4, -67.8 stakes; P(mean<=0) 0.892 vs 0.0011 for 45 tries -> not yet; max open 14
early/early_gbm>20: 725 trades on 19 days, mean +6.07% (90% -1.14 to +13.13), median +14.26%, without the top 1% -0.02%, weeks up 4/4, +44.0 stakes; P(mean<=0) 0.087 vs 0.0011 for 45 tries -> not yet; max open 6
early/early_gbm>20_cap2: 594 trades on 19 days, mean +6.87% (90% -0.38 to +13.68), median +17.37%, without the top 1% +1.19%, weeks up 3/4, +40.8 stakes; P(mean<=0) 0.061 vs 0.0011 for 45 tries -> not yet; max open 2
```

- **Nearest neighbours fail here** (-5% to -15%): before 85% the look-alike coins of earlier days are mostly ones
  that died, and their average says little about which of today's will graduate.
- **A small GBM, one decision a coin (as the look finalist), works best:** at 120 s after the first sight it buys 515
  coins (57% of the rule's buy count) at +5.47% a trade, against -11.31% for buying every coin then with the same 2
  slots; its weeks: +5.3, -3.4, +18.8, +14.8 (the reference's: -6.2, -12.8, -10.3, -13.3), 14 of 19 days up, and
  +2.23% without its best 1%. It sells on the curve in 29% of its trades (the reference: 67%): it finds the coins
  that will graduate. At 60 s it is weaker (+4.30% with 2 slots). Only 91 of its 515 coins are also the look GBM's.
- **The path model over every early moment** (refitted every 4th day, on 300k of its rows) is positive only at the
  high bar and there it is jackpot-driven (+6.87% with 2 slots, +1.19% without the top 1%).

## What worked and what didn't, in plain words

- **Reading the path at the bot's own buy moment helps a little.** Two different readers (look-alike coins from
  earlier days, and a small boosted-tree model) each pick about 40% of the look's buys, and those made +6 to +9% a
  trade on the walk-forward days, against +1 to +2% for every look on the same days and -0.15% for the rule's own
  buys. Both are up in 3-4 of 4 weeks. But neither clears the bar for 45 tries, both lean on jackpots (without their
  best 1% of trades they are +2.7 to +3.2%), and the neighbour one halves when you ask 50 neighbours instead of 25.
- **Before 85%, a model can sort the coins that will graduate from the ones that won't.** Buying every trigger coin
  2 minutes after the scanner sees it loses 11% a trade; the early GBM's half of them made +5.5%, every week far over
  that reference. Still short of the bar, and it is the youngest result (added at the end, 10 more tries).
- **Letting a model choose the moment to buy loses** after 85%. Many chances per coin make any forecast look best
  exactly where it is most wrong.
- **"Trade while it's hot" (regime, graduation waves) loses.** If anything the market mean-reverts after hot runs.
- **Sizing by a forecast and combining readers add nothing.**

## The finalists (frozen; `finalists.py`, models in `models/`)

| finalist | what it does | walk-forward line (discovery, 19 days) | max open |
|---|---|---|---|
| `wild_knn_look` | at the bot's 15 s look at 85%: the 25 most alike looks of earlier days (price and flow of the last 2 minutes, the climb); buy at 85-97% when their mean outcome is above 0; 2 slots | knn/knn25>0_cap2 above: 490 trades, +9.09%, P 0.009 | 2 |
| `wild_look_gbm` | at the same look: a small GBM of earlier days' looks forecasts the outcome; buy at 85-97% when it forecasts a gain; 2 slots | look_gbm/look_gbm_huber>0_cap2 above: 413 trades, +6.17%, P 0.045 | 2 |
| `wild_early_gbm` | every trigger coin, 120 s after the scanner first sees it at 60%+: a small GBM of earlier days' such moments forecasts the outcome; buy at 97% or under when it forecasts a gain; 2 slots; out by the hybrid or on the curve by 59 min after the trigger | early_events/early_look_gbm_at120>0_cap2 above: 515 trades, +5.47%, P 0.049 | 2 |

All three exit by the hybrid (or the curve stop) exactly as the walk-forward did. To make the exam's discovery run
the walk-forward itself (not an in-sample fit): on a discovery day the neighbours come only from earlier days, and the
GBMs load that day's walk-forward model (fitted on the days before it, 19 of each saved); the burn-in days (Aug
10-20) trade nothing. On a holdout day: the whole discovery library, and the model fitted on every discovery day.
Each finalist reads the day and the two days before it through `qlab.day_coins` (the market state and the rule's
closed trades need the last hour or two), and only what each decision's time allows.

Run exactly as exam.py runs them (`fn(qlab, day)` on all 29 discovery days, `check_finalists.py`), they reproduce
the walk-forward: the neighbours trade for trade (490 of 490, the same returns), the look GBM 412 of its 413 and the
early GBM 516 for 515 (one coin's 2-slot call differs where a position crossed midnight; the walk-forward ran the
days as one stream; the same returns on every shared coin). These are the
discovery lines the exam should show (scored against my 45 tries):

```
wild_knn_look: 490 trades on 19 days, mean +9.09% (90% +2.53 to +15.65), median +1.87%, without the top 1% +3.19%, weeks up 3/4, +44.6 stakes; P(mean<=0) 0.009 vs 0.0011 for 45 tries -> not yet; max open 2
wild_look_gbm: 412 trades on 19 days, mean +6.16% (90% +0.16 to +11.76), median +5.00%, without the top 1% +2.66%, weeks up 4/4, +25.4 stakes; P(mean<=0) 0.046 vs 0.0011 for 45 tries -> not yet; max open 2
wild_early_gbm: 516 trades on 19 days, mean +5.53% (90% +0.10 to +11.08), median +13.24%, without the top 1% +2.30%, weeks up 3/4, +28.5 stakes; P(mean<=0) 0.048 vs 0.0011 for 45 tries -> not yet; max open 2
BASELINE (today's rule, the same 19 days): 907 trades, mean -0.15%, without the top 1% -4.22%
```

The holdout branch (the final model, the whole library) was run once on a discovery day with the last discovery day
moved back by one, to check it loads and trades (it did: 8 trades).

**How likely they are to hold up:** low. The honest reading: the 90% intervals of all three start near zero, 45
tries were made, and the neighbour finalist is fragile to its own setting. If one holds, a GBM is the likelier (less
jackpot-driven): the look GBM (every week up), or the early GBM, whose lift over its own universe (+17 points a
trade, every week) is the largest effect I found, though its absolute mean is no bigger.

## Files

- `wild.py`: the decision grid, the features (every one from trades of the seconds over by then), the exits, the
  market state, the samples and the trade simulator (one entry a coin, slots).
- `build.py`: builds and caches every day's decisions (`--relabel` redoes the pool exits); `check_exit.py`: the exit's
  calibration against the rule; `wf.py`: every walk-forward family (`python wf.py <family>`), results in
  `results/<family>.json` (every variant's trades); `report.py`: the lines above (all 45 against `tried=45`);
  `freeze.py` + `finalist_config.json`: the frozen models; `finalists.py`; `check_finalists.py`: the finalists run as
  the exam runs them.
