# r2-nevergrad: what tells a never-graduate apart, and the filter built on it (filter round 2, Ideas #405)

All 48 days, Aug 10 - Oct 6 2026 (`QLAB_HOLDOUT_FROM=2099-12-31`), 2,835 eligible buys. Scored by the amended bar in
`FILTER_ROUND2.md`: the lift (kept buys' mean minus all buys' mean) over the 8 out-of-sample ISO weeks Aug 17 -
Oct 5, everything chosen on earlier weeks only. Nothing after Oct 6 was read except F (`research/shadow_oct16.csv`,
allowed, already read). No exposure to log.

## The short version

1. **There are two kinds of never-graduate, and they look opposite.** Half of them (249 of 490) are *sudden
   deaths*: the curve is emptied within 5 minutes of the bot's decision (median price 5 min later: 8% of the
   decision price; -90% a buy). The other half (241) are *slow deaths*: the coin just stalls (median price 5 min
   later: 90%; -72% a buy). Round 1 looked for one signature of "never graduates" and found AUCs of 0.53-0.61
   because the two cancel each other in most features.
2. **Sudden deaths can be seen in who holds the coin.** Few sells so far (low churn), the big early buyers still
   sitting on their whole bags, few wallets with a winning record in the crowd, a young coin. A score for "sudden
   death" alone separates them from graduates with an out-of-sample AUC of 0.59-0.75 in every one of the 8 weeks
   (mean 0.69). Slow deaths are seen on the tape instead (an old coin, few buys and few new buyers in the last 2-5
   minutes; out-of-sample AUC 0.55-0.80), but skipping them costs as much in lost graduates as it saves.
3. **Candidate A, the sudden-death score (skip the top 30%), clears every line of the amended bar:** stitched lift
   **+4.83 points a buy** on `ret` (90% +2.76 to +7.20) and **+4.70** on `ret_look` (+2.54 to +6.91), positive in
   7 of 8 weeks on both, 70% of buys kept, 0 of 4,000 day-shuffles reach it (p 0.00025 against 0.00055 for the 91
   variants tried). The kept buys make +0.78% / +0.41% a buy (the rule: -4.05% / -4.29% on these 8 weeks).
4. **Candidate B = A or "farmer-held" (round 1's farmer rule) is stronger:** lift **+6.49** on `ret` (+4.07 to
   +9.23) and **+6.20** on `ret_look` (+3.83 to +8.64), positive in **8 of 8 weeks** on both, 57% kept; the kept
   buys make **+2.44% / +1.91%** a buy. The farmer part is a round-1 survivor: **not feature-level out of sample**.
5. **How far from the wish** (half the never-graduates removed, 90% of graduates kept): A removes 46% of them (58%
   of the sudden ones, 33% of the slow ones) and keeps 74% of the graduates. Better than round 1, not the clean
   separation hoped for.
6. **The cost: A needs wallet history the bot doesn't keep today** (every trade of the coin since its creation,
   and a 7-day record of every wallet's trades on every coin that crossed 60%).

## 1. What separates never-graduates

### The mechanism, read with hindsight (`ng_mech.py`; research only, never a feature)

On the eligible buys, who sells in the 5 minutes after the decision (median SOL):

| | graduates | never-graduates |
|---|---|---|
| sold by wallets that held at the decision | 20 SOL | 79 SOL |
| share of the selling done by the top holder / holders 2-10 / the creator | 4% / 14% / 1% | 8% / 21% / 4% |
| share done by holders (anyone) | 83% | 79% |
| first 3-SOL sale comes from a top-10 holder | 40% | 56% |

A never-graduate is not one rugger: it is the holders leaving together, with the top-10 bags leading more often.
The creator and the launch bundle matter little (creator still holding over 1%: 19.7% never graduate against
15.6%; a creator whose earlier coins mostly failed: 19.8% against 14.6%, on 106 buys).

### Two kinds of death (eligible buys; "sudden" = never graduated and under half the decision price 5 min later)

| week | buys | never-grad | sudden | slow | rule's mean |
|---|---|---|---|---|---|
| Aug 10 | 389 | 15.2% | 5.9% | 9.3% | -1.46 |
| Aug 17 | 433 | 14.3% | 7.2% | 7.2% | -2.42 |
| Aug 24 | 396 | 15.9% | 9.1% | 6.8% | -2.36 |
| Aug 31 | 198 | 15.2% | 7.1% | 8.1% | -5.19 |
| Sep 7 | 131 | 18.3% | 9.2% | 9.2% | +7.16 |
| Sep 14 | 191 | 27.2% | 15.7% | 11.5% | -14.93 |
| Sep 21 | 448 | 25.0% | 12.1% | 12.9% | -12.24 |
| Sep 28 | 469 | 13.2% | 7.0% | 6.2% | -1.70 |
| Oct 5 | 180 | 14.4% | 8.9% | 5.6% | +7.27 |

### The features, by week (AUC against the graduates; 0.50 = no information; under 0.50 = a low value warns)

Each feature at `decision_ts - 1 s`. t_ = the tape, w_ = the coin's own wallets, x_ = those wallets' record on
earlier coins of the last 7 days, f_ = the farmers. The 9 numbers are the weeks Aug 10 ... Oct 5.

| feature | sudden: all | by week | slow: all | by week | any death |
|---|---|---|---|---|---|
| x_smart_n (buyers with 5+ earlier coins and a winning record) | 0.35 | 0.37 0.26 0.41 0.31 0.42 0.25 0.33 0.48 0.46 | 0.43 | 0.48 0.39 0.39 0.47 0.35 0.29 0.42 0.58 0.43 | 0.39 |
| x_smart_held (their share of the tokens held) | 0.36 | 0.36 0.28 0.41 0.37 0.44 0.18 0.33 0.56 0.52 | 0.42 | 0.45 0.39 0.33 0.55 0.34 0.26 0.41 0.63 0.37 | 0.39 |
| w_churn (tokens sold / tokens bought so far) | 0.36 | 0.34 0.25 0.41 0.32 0.47 0.26 0.36 0.48 0.43 | 0.48 | 0.49 0.47 0.49 0.49 0.35 0.35 0.47 0.57 0.57 | 0.42 |
| w_top10b_kept (the 10 biggest buyers: share still held) | 0.61 | 0.68 0.73 0.59 0.64 0.58 0.69 0.55 0.54 0.57 | 0.53 | 0.51 0.55 0.50 0.53 0.62 0.70 0.51 0.50 0.51 | 0.57 |
| w_top10b_bought (their share of all buying) | 0.62 | 0.63 0.74 0.55 0.70 0.57 0.68 0.56 0.58 0.57 | 0.53 | 0.54 0.52 0.52 0.50 0.64 0.56 0.50 0.50 0.63 | 0.57 |
| w_out_share (buyers already out) | 0.38 | 0.44 0.34 0.42 0.36 0.48 0.38 0.28 0.46 0.47 | 0.51 | 0.47 0.51 0.53 0.51 0.34 0.43 0.47 0.64 0.70 | 0.44 |
| x_holder_held (held by wallets that held earlier coins to the end) | 0.38 | 0.38 0.34 0.42 0.26 0.34 0.27 0.41 0.52 0.47 | 0.42 | 0.47 0.44 0.43 0.52 0.30 0.38 0.45 0.39 0.47 | 0.40 |
| f_farm_held (held by farmers) | 0.42 | 0.38 0.31 0.54 0.42 0.54 0.28 0.39 0.57 0.50 | 0.38 | 0.44 0.34 0.32 0.44 0.40 0.21 0.37 0.50 0.32 | 0.40 |
| w_buyers | 0.42 | 0.37 0.26 0.45 0.33 0.38 0.38 0.51 0.44 0.33 | 0.44 | 0.49 0.42 0.47 0.47 0.40 0.47 0.49 0.33 0.29 | 0.43 |
| t_age (seconds since creation) | 0.39 | 0.30 0.29 0.31 0.45 0.48 0.54 0.41 0.43 0.42 | 0.65 | 0.60 0.65 0.67 0.60 0.59 0.73 0.63 0.68 0.76 | 0.51 |
| t_buysol_300 (SOL bought in the last 5 min) | 0.51 | 0.64 0.52 0.61 0.39 0.53 0.34 0.46 0.55 0.57 | 0.32 | 0.35 0.34 0.31 0.39 0.36 0.19 0.30 0.36 0.26 | 0.42 |
| w_new_buyers_120 (new wallets in the last 2 min) | 0.47 | 0.57 0.56 0.60 0.47 0.41 0.32 0.42 0.46 0.39 | 0.33 | 0.34 0.35 0.32 0.46 0.44 0.27 0.32 0.27 0.20 | 0.40 |
| t_nsell_60 (sells in the last minute) | 0.47 | 0.54 0.42 0.56 0.39 0.46 0.32 0.45 0.53 0.49 | 0.35 | 0.35 0.35 0.37 0.46 0.37 0.29 0.33 0.37 0.21 | 0.41 |
| t_last10_s (seconds the last 10 trades took) | 0.51 | 0.45 0.55 0.39 0.61 0.62 0.68 0.49 0.45 0.50 | 0.66 | 0.64 0.65 0.66 0.53 0.69 0.72 0.64 0.71 0.85 | 0.58 |
| t_since_sell (round 1's tape survivor) | 0.53 | 0.47 0.63 0.49 0.67 0.54 0.61 0.49 0.46 0.57 | 0.62 | 0.58 0.62 0.65 0.54 0.68 0.69 0.63 0.56 0.75 | 0.58 |
| w_top10 (top 10 bags' share) | 0.53 | 0.59 0.69 0.53 0.59 0.49 0.58 0.39 0.52 0.56 | 0.55 | 0.51 0.56 0.58 0.47 0.58 0.56 0.49 0.68 0.75 | 0.54 |
| x_dead_held (holders' earlier coins: share that died) | 0.57 | 0.55 0.57 0.49 0.55 0.46 0.62 0.68 0.41 0.52 | 0.62 | 0.62 0.65 0.60 0.55 0.52 0.70 0.63 0.50 0.77 | 0.60 |

In plain words:

- **Sudden death = unsold bags and no proven money.** Few holders have taken profit, the biggest early buyers
  still hold, few wallets with a winning record are in. The tape (pace, sells, flow) says nothing about it
  (0.47-0.53). It is the picture of a pump by a few connected wallets who then leave together.
- **Slow death = no demand.** An older coin with a quiet last 2-5 minutes. This is what round 1's quiet and
  no-recent-sell rules caught. Who holds the coin says little about it.
- **Why round 1's survivors worked.** "Quiet last minute" is the slow death. "Smart / known wallets' share" is the
  sudden death. "Farmer-held" is neither: see section 4.
- **What did not help** (walk-forward or by week): the market's recent death rate (AUC 0.52-0.57, the sign flips by
  week), the creator's past launches (too few have a record: 23% of buys), the launch bundle's and the snipers'
  bags, the paper gain of the bags, a recurring cohort of wallets seen together on an earlier coin (the nearest
  thing to funding links this data allows: there are no transfers in it), sell pressure in the last 30-120 s.

Full screens: `out_univariate.txt` (150 features x week), `out_fast_slow_univariate.csv`, `out_separators.md`.

## 2. The candidates against the amended bar

| | A: sudden-death score, skip top 30% | B: A or farmer-held (top fifth) |
|---|---|---|
| stitched lift, `ret` (90%, days resampled) | **+4.83** (+2.76 to +7.20) | **+6.49** (+4.07 to +9.23) |
| stitched lift, `ret_look` | **+4.70** (+2.54 to +6.91) | **+6.20** (+3.83 to +8.64) |
| folds with a positive lift, `ret` / `ret_look` | 7/8, 7/8 | 8/8, 8/8 |
| share of buys kept | 70% | 57% |
| random-skip test (outcomes shuffled within each day, the whole fit re-run, 4,000 times) | 0 reach it; p 0.00025; shuffles' mean +0.40, largest +3.97 | 0 reach it; p 0.00025; shuffles' mean +0.24, largest +5.30 |
| needed for 91 variants | p < 0.00055 | p < 0.00055 |
| **kept buys' own mean**, `ret` / `ret_look` (all buys: -4.05 / -4.29) | **+0.78 / +0.41** | **+2.44 / +1.91** |
| never-graduates skipped / graduates kept | 46% / 74% | 56% / 60% |
| sudden / slow deaths skipped | 58% / 33% | 72% / 40% |
| lift without the top 1% of buys | +4.89 | +5.95 |
| graduates' mean return, skipped / kept | +12.3 / +12.8 | +10.3 / +14.3 |
| lift on Sep 25 - Oct 6 (where round 1's survivors faded) | +3.13 | +3.46 |
| night buys (654, never in the bar): lift | +3.0 | +4.3 |
| feature-level out of sample? | yes, with one caveat (below) | **no**: the farmer rule is round 1's survivor |

The shuffle test keeps each day's buys and features and moves the outcomes among that day's buys, so a filter that
only picks good days scores in the shuffles too (their mean is +0.2 to +0.4, not 0). The same test on the best
"never graduates" variant (logistic, the coin's own wallets, eligible buys, skip 30%: +4.58 / +5.06): 0 of 4,000.
Outputs: `out_null_*.txt`.

By fold (A, then B):

| week | buys | A kept | never-grad: all / A skipped / A kept | A lift ret / look | B kept | B lift ret / look | B kept mean ret |
|---|---|---|---|---|---|---|---|
| Aug 17 | 433 | 79% | 14.3 / 23.1 / 12.0 | +1.7 / +1.6 | 54% | +3.6 / +3.8 | +1.2 |
| Aug 24 | 396 | 76% | 15.9 / 27.1 / 12.3 | +6.1 / +5.8 | 54% | +10.3 / +9.4 | +7.9 |
| Aug 31 | 198 | 72% | 15.2 / 16.4 / 14.7 | -2.1 / -2.5 | 54% | +0.9 / +0.5 | -4.3 |
| Sep 7 | 131 | 57% | 18.3 / 30.4 / 9.3 | +2.7 / +3.2 | 55% | +4.8 / +5.4 | +12.0 |
| Sep 14 | 191 | 68% | 27.2 / 37.7 / 22.3 | +5.3 / +5.6 | 57% | +4.5 / +4.5 | -10.5 |
| Sep 21 | 448 | 50% | 25.0 / 30.9 / 19.1 | +14.2 / +12.8 | 45% | +13.5 / +11.8 | +1.2 |
| Sep 28 | 469 | 81% | 13.2 / 23.9 / 10.8 | +1.0 / +1.1 | 76% | +2.0 / +1.7 | +0.3 |
| Oct 5 | 180 | 66% | 14.4 / 22.6 / 10.2 | +8.3 / +8.4 | 55% | +10.9 / +11.3 | +18.1 |

- A's skipped buys hold more never-graduates than its kept buys in **8 of 8 weeks**. The one negative week
  (Aug 31) is graduates' returns, not a failure to find the dead coins.
- The lift is biggest in the bad weeks (Sep 14, Sep 21) and small in the calm ones (+1 to +2 on Aug 17 and
  Sep 28). That is how a never-graduate filter should behave, and it means a calm month shows little.
- **Timing check:** A skips 30% both where the book priced the buy before the look (lift +5.68 / +5.22) and where
  the decision is the look itself (+3.93 / +4.18). It is not picking the book's early-priced buys.
- **Skip-share sensitivity** (not new candidates, counted): 10% +2.45, 20% +3.62, 30% +4.83, 40% +4.82, 50% +5.42
  (49% kept). The gain grows smoothly with the share skipped.
- **Purged check:** dropping training looks from the 6 hours before each test week: +4.72 / +4.59, 7/8.

### What A is

- **Target:** "never graduated and under half the decision price 5 minutes later", a label from the future used for
  training only.
- **Model:** a ridge logistic (C 0.05) on all 75 `w_*` and `x_*` features (median-filled, scaled by the IQR, clipped
  at +-3). No feature was hand-picked.
- **Training rows:** every standard-curve look that said "bought" in the earlier weeks: the eligible buys, the
  night buys and the looks the book had no room for (5,794 over the 48 days, 2x the eligible buys).
- **Threshold:** the 70th percentile of the training weeks' eligible buys' scores.
- **Largest weights in the frozen fit** (+ = more sudden deaths): smart buyers' share -0.39, sellers in the last
  2 min +0.36, churn -0.34, tokens held by wallets with any record -0.28, new wallets' share of the last 2 min's
  buying -0.26, the first minute's buyers' share held +0.25, big early buyers already out -0.21.

**The caveat on "feature-level out of sample":** the smart-wallet share is round 1's copy-trade survivor, and it is
among the strongest of A's 75 features. A was not built from it (the in-fold rank rule picked `x_smart_n`,
`w_churn` and `w_top10b_*` by itself in every fold, including the folds before Sep 14), and A also clears on the
weeks before round 1's holdout (Aug 17 - Sep 13: lift +2.46 / +2.26) and after Sep 25 (+3.13 / +3.31). But the
decision to try wallet records at all came after round 1 was read.

### Simpler rules (few features), for comparison

| rule | kept | lift ret (90%) | folds | lift ret_look | folds |
|---|---|---|---|---|---|
| in-fold rank rule, 5 features with the steadiest train AUC for sudden death (it picks churn, smart buyers, the top-10 buyers' bags) | 60% | +2.80 (+0.57 to +5.25) | 7/8 | +3.42 (+1.07 to +5.95) | 7/8 |
| in-fold top-6 logistic | 59% | +2.76 (+0.42 to +5.32) | 6/8 | +2.89 | 6/8 |
| A without the cross-coin record (the coin's own wallets only), skip 20% | 72% | +2.66 (+0.96 to +4.61) | 7/8 | +3.11 | 7/8 |
| farmer rule alone | 82% | +0.74 (-0.28 to +1.72) | 6/8 | +0.56 | 6/8 |

Five features give a bit over half of A's lift. The full model is better here, but the simple ones are what I
would trust more if the wallet record can't be built well live.

## 3. Computable live? (bar item 3)

- **`w_*` (the coin's own wallets):** every curve trade of the coin from its first trade to the decision, with
  the wallet, side, SOL and tokens. The bot's tape today holds the last 300 trades (F: `tape_n_trades` <= 300), and
  the median coin has ~700 trades by the decision. So this needs either a full back-fill at the trigger or a
  standing record of pump.fun's trade events.
- **`x_*` (the 7-day record):** for every coin that crossed 60%, each wallet's buys and sells on its curve up to
  1 h after the trigger, and the coin's outcome. About 1,360 trigger coins a day and ~840,000 trades a day.
- **`f_farm_held` (B):** each graduated trigger coin's pool sales in its first 330 s (the bot already watches these
  for its own exit and the crowding watch).
- **RPC credits:** I did not measure them. Back-filling by transaction would be ~25 million `getTransaction` calls
  a month, which is not cheap on any plan. A websocket subscription to the pump.fun program's trade events (every
  event carries the wallet) costs no per-call credits but must run all day and store ~1 million events a day for
  7 days. This is a build, not a setting. r2-live should price it.
- **A data oddity to check live:** from Sep 26 on, coins bought in the 12:00-24:00 UTC half of the day have far
  fewer wallets with a record (share of buyers with 10+ earlier coins: ~0.1-0.3 against ~0.6 in the other half and
  before). A still worked there (lift +2.8 on those buys), but it shows the crowd's make-up can shift within days,
  and the record must be continuous (this data has gaps: Aug 13, Sep 4-8, Sep 19-20, Oct 2-3).

## 4. Agreement with F (bar item 4) and the farmers

F holds none of A's features exactly (its tape is the last 300 trades, at the scanner's look). The nearest ones,
as AUC for never-graduating on the rule's buys:

| F's feature | F | nearest old-data feature | old data | side |
|---|---|---|---|---|
| tape_buyers | 0.41 | w_buyers | 0.43 | same |
| tape_top10_share / holders_top10_pct | 0.56 / 0.54 | w_top10 | 0.54 | same |
| tape_top1_share | 0.55 | w_top1 | 0.55 | same |
| tape_sell_share | 0.47 | w_churn | 0.42 | same |
| tape_flipper_share | 0.47 | w_out_share | 0.44 | same |
| tape_churn_per_wallet | 0.59 | w_trades_per_wallet | 0.51 | same |
| crowd_known (646 buys) | 0.51 | x_known_b | 0.43 | **opposite** (both weak) |
| farm_share (646 buys) | 0.50 | f_farm_held | 0.40 | same (F: nothing) |

- F agrees in direction on 7 of 8, weakly. **F cannot confirm A's core** (smart buyers, churn of the whole coin,
  the big early buyers' bags): it never recorded them. That is what a forward test must record.
- **The farmers** (after the coordinator's note on r2-live's finding):
  - Farmers are most of the crowd: the median eligible buy has 62% of its held tokens with wallets that sold into
    a buyback in the last 7 days (75-82% in August, ~40% from Sep 21).
  - **Too few farmers is a death sign.** The bottom fifth by farmers' share (median 2.5% held by farmers) never
    graduates 33% of the time (11-16% elsewhere) and makes -18% a buy. A already captures this through the
    smart / known wallets.
  - **Too many farmers costs the graduates their gain.** In the top fifth (93% farmer-held) the never-graduate
    share is ordinary (15.7%), but a graduate makes +6.4% against +12 to +20% elsewhere: the farmers sell into the
    buyback first. F agrees strongly: its top fifth by `farm_share` made -6.5% a buy against +9.9% for the rest
    (graduates +7.8% against +25.7%).
  - So the farmer rule and A are about different things (A: will it die; farmers: what a graduate pays), they
    overlap little (118 buys skipped by both, 614 by A only, 321 by the farmer rule only), and together they give B.
  - Whether farmers are "still in" adds nothing to never-graduating beyond that (`f_farm_in` AUC 0.46; their sold
    share 0.56, a slow-death sign like any quiet coin).
  - Adding the farmer features inside A's model: +5.16 / +4.98, 7/8: no better than the plain OR.

## 5. Variants tried: 91 walk-forward filters, all counted

| batch | what | variants |
|---|---|---|
| 1 (`ng_batch1.py`) | "never graduates": boosted trees and logistic x 5 feature sets x 3 training populations, skip 30% (the "looks" population there still held non-standard curves: 10 of these were wasted) | 30 |
| 2 (`ng_batch2.py`) | features v2: logistic x 5 sets x 2 populations x skip 30/40%; the in-fold rank rule (k 5/10 x 2 pools x skip 30/40%) | 28 |
| 3 (`ng_batch3.py`) | **sudden death as the target**: logistic x 3 sets x 2 populations x skip 20/30% (A is one of these) | 12 |
| 4 (`ng_batch4.py`) | two models, P(sudden) + P(slow): logistic and trees | 10 |
| 5 (`ng_batch5.py`) | few features: top-6 / top-10 logistic, the rank rule for sudden death | 3 |
| sensitivity | A at skip 10/20/40/50% (20% is also in batch 3), and A purged | 5 |
| farmers (`ng_farm_study.py`) | the farmer rule, A or the farmer rule (B), A with farmer features | 3 |
| **total** | | **91** |

Also read, not filters: the feature screens (150 features by week, against any / sudden / slow death), 7 market-state
features (nothing), the hindsight mechanism table. Every line of every batch is in `out_all_variants.md`.

How the whole family did (the 83 variants of batches 1-5): the lift on `ret` is positive in 83 of 83 and its 90%
interval is above zero in 73 of 83; 28 of the 83 meet every lift line of the bar before the shuffle test. So "some filter on who holds the coin helps" does not hang on the choice
of A. What A adds is the target: of the 12 sudden-death variants, all 12 have both intervals above +0.4 and 10 are
positive in 6+ of 8 folds on both returns; of the 58 "never graduates" variants, 12 reach 6 of 8.

## 6. How likely is it to hold up

- **For it:** a named mechanism seen in every week; the never-graduate share is higher among A's skipped buys in
  8 of 8 weeks; the lift is smooth in the skip share, the same on both returns, not carried by jackpots, present
  before and after round 1's holdout, on the night buys and in the last 12 days where round 1's survivors faded.
- **Against it:**
  - 8 weeks, and two of them (Sep 14, Sep 21) carry most of the lift. In a calm week A is worth +1 to +2 points.
  - 91 variants were tried on the same 8 weeks. The shuffle test accounts for the count but not for my having
    looked at the folds between batches.
  - The market has changed since (pump.fun's Oct 8 change, the buyback's Nov 4 change, farmed coins at 76% by
    mid-November). Who holds a coin at 85% may look different now, and A's weights are from Aug-Oct.
  - The live build is the real risk: A needs a complete wallet record, and the old data's record has gaps.
- **My estimate:** the direction (unsold bags and no proven wallets mean more sudden deaths) is more likely than
  not to hold live, perhaps 60%. The size will be smaller than +4.8: I would expect +1 to +3 points a buy forward,
  which alone does not make today's rule pay; B's farmer half has the better live evidence (F).

## 7. Follow-up: A on the wallet record alone, from cheaper registries (variants 92-101)

Asked by the coordinator after r2-live's costing (the full registry is ~2.5M credits a month; the free headroom is
~0.14M). Same walk-forward as A, refitted in every fold: a ridge logistic for "sudden death" on the `x_*` features
only (no `w_*`, no `w_stale`), every standard look of the earlier weeks, skip the top 30%. Only the registry behind
the lookup changes. The looked-at coin's own wallet list comes from all its trades up to the decision, except in
(e), where it too comes from the tape. `ng_reg2.py`, `ng_x2.py`, `ng_tape.py`, `ng_cuts.py`; `out_cuts.txt`.

Credits = trades fetched / 100 x 10 a page x 30 days (r2-live's figure). "In the data" is at this data's 145 looks
a day; "live" scales the look-based cuts to r2-live's ~58 looks a day.

| registry built from | lift `ret` (90%) | folds | lift `ret_look` (90%) | folds | kept | trades fetched a day | credits a month: in the data / live | shuffle test (6,000), `ret` / `ret_look` |
|---|---|---|---|---|---|---|---|---|
| every coin that crossed 60% (A's registry) | +4.62 (+2.45 to +7.25) | 7/8 | +4.38 (+2.14 to +6.86) | 7/8 | 70% | 833,858 | 2,501,574 | 0.00017 / 0.00017 |
| (a) the coins the bot looked at, to 1 h after the trigger | +4.59 (+2.36 to +7.16) | 7/8 | +4.25 (+1.93 to +6.70) | 7/8 | 71% | 196,054 | 588,163 / ~235,000 | not run |
| (a') every coin that reached 85% | +4.23 (+1.96 to +6.94) | 5/8 | +3.95 (+1.59 to +6.43) | 5/8 | 70% | 506,129 | 1,518,386 | not run |
| (b) every coin that reached 75% | +4.64 (+2.38 to +7.34) | 6/8 | +4.33 (+1.96 to +6.78) | 6/8 | 70% | 624,892 | 1,874,676 | not run |
| (c) every coin, its 20 biggest buyers only | +2.64 (+1.05 to +4.31) | 7/8 | +2.83 (+1.09 to +4.57) | 7/8 | 67% | 833,858 (stores 163,429) | 2,501,574 | not run |
| (c') looked-at coins, 20 biggest buyers | +4.15 (+1.86 to +6.53) | 6/8 | +3.86 (+1.68 to +6.06) | 6/8 | 64% | 196,054 (stores 27,177) | 588,163 / ~235,000 | not run |
| (d) looked-at coins, only the trades up to the look | +4.33 (+2.04 to +6.77) | 7/8 | +4.31 (+1.78 to +6.91) | 7/8 | 68% | 159,951 | 479,852 / ~192,000 | 0.00033 / 0.0015 |
| (d') the same, 20 biggest buyers | +4.49 (+2.32 to +6.88) | 7/8 | +4.22 (+2.00 to +6.42) | 7/8 | 65% | 159,951 (stores 21,266) | 479,852 / ~192,000 | not run |
| **(e) looked-at coins, the last 300 trades before the look (the bot's tape)** | **+4.14 (+2.03 to +6.41)** | 6/8 | **+4.26 (+1.99 to +6.76)** | 6/8 | 66% | 36,555 | **109,666 / ~44,000** | 0.00050 / 0.00067 |
| (e') the same, the last 600 trades | +3.58 (+1.67 to +5.82) | 6/8 | +4.12 (+1.93 to +6.51) | 6/8 | 67% | 65,591 | 196,772 / ~79,000 | not run |

- **The registry keeps its meaning when it is built only from the coins the bot looks at.** Those are the coins
  that reach 85%, which is where the wallets that matter trade. Cutting the coin set from 1,328 a day to 145 costs
  nothing measurable (+4.62 to +4.59).
- **A wallet cut saves storage, not credits** (the page fetch returns every trade of the coin), and on the full coin
  set it loses the signal (c: +2.64).
- **(e) fits the free plan**: ~110,000 credits a month at this data's look rate, ~44,000 at the live rate, and
  nothing at all if the 300-trade tape the bot already fetches at its look is the one stored. It keeps the lift
  lines of the bar (+4.14 / +4.26, intervals above zero, 6 of 8 folds on both, 66% kept), and the kept buys make
  +0.10% / -0.04% a buy.
- **But (e) does not clear the count-adjusted shuffle test:** with 101 variants the line is p < 0.000495; (e) has
  0.00050 on `ret` and 0.00067 on `ret_look` (2 and 3 of 6,000 shuffles reach it). (d) misses on `ret_look`
  (0.0015). Only the full registry clears it here. A registry made of the bot's own looks also follows the day's
  mood more (the shuffles' mean rises from +0.5 to +0.9 for (d)), which is why its test is harder.
- (e) is weaker in the last 12 days than A was (Sep 25 - Oct 6: +2.33; full x-only +1.09; A +3.13), and (e') with
  twice the tape is not better than (e), so the 300 is not a tuned number but it is not a stable one either.
- **Read:** (e) is the version to put in a forward paper test on the free plan: same mechanism, ~1/20 of the
  credits, about 85-90% of the lift in this data, the bar's lift lines met and its shuffle line missed by a hair.
  Paying for the full registry buys the last half point and the cleaner statistics, not a different filter.

## Files

- `ng_registry.py`: the (wallet, coin) record with the time each coin's outcome became public.
- `ng_feats.py`: the features at the decision (t_ tape, w_ wallets, x_ record). `ng_farm.py`: the farmers (f_).
- `ng_labels.py`: the price 1-15 min after the decision (training labels only).
- `ng_wf.py`: the folds, the lift, the day-resampled interval, the shuffle. `ng_models.py`: the procedures.
- `ng_null.py`: the random-skip test (re-fits all 8 folds on each shuffle).
- `ng_batch1-5.py`, `ng_farm_study.py`, `ng_candidate.py`, `ng_final.py`, `ng_mech.py`, `ng_uni.py`: the runs
  behind every table; their outputs are the `out_*` files.
- `candidate.json`: A frozen on all 48 days (medians, IQRs, weights, threshold) and B's farmer threshold, with the
  data each needs at the decision.
- `cache/` (git-ignored): the registry, features and labels; rebuilt by the scripts in the order above (~15 min).
