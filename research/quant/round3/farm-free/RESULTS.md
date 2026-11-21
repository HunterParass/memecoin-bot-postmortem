# farm-free (round 3): can a free-plan farmer record keep candidate B's farmer half?

Old history only: Aug 10 - Oct 6 2026, `QLAB_HOLDOUT_FROM=2099-12-31`. Nothing after Oct 6 was read, so there is no
exposure to log. No secret was read.

## The short answer

1. **No.** None of the three free farmer records keeps the farmer half's signal.
   - Each one is built only from what the bot already reads: the decision-path recorder's pool windows, the crowd
     read's late-buyer store, and SD300's 300-trade lists.
   - On top of (e), the full record's farmer half adds **+1.8 points a buy** at the live density. Its gain over a
     random skip of the same size is clear (p 0.005-0.05 on the three seeds).
   - The free records add **+0.3 to +1.0 points more than a random skip would**. That is noise: p 0.03-0.63 on
     `ret`, and only one of nine seed-and-record pairs is under 0.05.
2. **Why.**
   - The recorder reads the pool only at g+28..g+44 and g+292..g+322: 46 of the buyback's 330 seconds. That catches
     19% of the sellers a coin's full window has.
   - The crowd store and SD300's lists see buyers *before* the look. They don't see who sells into the buyback.
     Under half of the wallets they flag are buyback sellers.
3. **B' = (e) or a free farmer rule doesn't clear the bar.**
   - Its lift looks big: +3.8 to +5.5 points a buy. But that is (e)'s lift, plus the extra skips.
   - At the live density every B' keeps under 50% of the buys on most seeds. That is true even with the full
     record: (e) alone skips 36-38% there, not 30%.
   - One free version (the SD300 lists) clears the bar on 1 seed of 3, and misses on the other two.
4. **What would keep the signal.** Read the whole buyback window (g..g+330 s), but only for the bot's own ~40-45
   graduates a day.
   - At the live density this keeps the full record's gain: +1.8 points over (e), p 0.01-0.19.
   - It costs **~0.13-0.30M Helius credits a month**. The free plan has ~0.1M left, so this needs the $49 plan.
5. **A paper test beside SD300?**
   - **Not for a free version.** It would add 14-27% more skips for a gain the old data can't tell from a random
     skip.
   - The bot could *record* the free farmer shares at each SD300 look, at 0 credits, as mechanism data. That is
     optional.
   - The version worth a test is the whole-window one, on the paid plan, beside A.
6. **Caveat.** The farmer half is round 1's crowd-farmer survivor. Its choice was made on the weeks it is scored on,
   so it is **not feature-level out of sample**.

## 1. What was built

### The free sources, exactly as the bot reads them

| Source | Code | What it holds | When a fact is public |
|---|---|---|---|
| **Fa**: the decision-path recorder v4 | `memebot/data/chain_paths.py`; `boost.chain_windows`, `CHAIN_GRAD_WINDOW` (28, 44) and `CHAIN_SALE_WINDOW` (292, 322) | For every coin the rule passed (bought or not) that graduated within the 2 h stop: the pool's trades with their wallets in g+28..g+44 and g+292..g+322. Raw rows go in `decision_raw` and are kept 120 days. The agent's wallet comes from its vault read. | When the record is read: the pass + 2.2 h (`dpath_due`: the stop, its margin, the 420 s graduation window, +120 s). Never before g+322. |
| **Fb**: the crowd read's store | `boost.crowd_at_buy`; `store.late_buyers_put` and `late_buyer_counts` | At each look: the latest 100 curve trades of a `finalized` read (the last ~13 s are missing), and the wallets that bought in its last 180 s. A farmer is a late buyer of 3+ other coins before now. There is no 7-day window. | At the look (+15 s) |
| **Fc**: SD300's lists | `research/PAPER_TEST_SD300_NOV21.md` | At each rule buy: the last 300 curve trades before the look, summed by wallet. A farmer fact here is a wallet still holding in that list (it bought more than it sold) on a coin that then graduated. | g + 330 s |

Two references are not free:
- **F0**, the full record: r2-nevergrad's `ng_farm` facts. Every graduated trigger coin's pool sellers in g..g+330,
  the agent left out, ~800 graduates a day.
- **Fa'**: Fa's coins read over the whole g..g+330 window.

### Holdings at the look

The feature is B's: the share of the coin's held tokens that farmers hold. B's own version counts every holder since
creation (`f0_all`). Every other version counts only the **top 19 holders**:
- that is getTokenLargestAccounts' 20 accounts less the curve's;
- the bot already reads it at the look (`entities_at_buy`), so it is free;
- it is emulated by net curve tokens at D - 1;
- r2-live found r 0.98 against all holders.

### The live density

- Live, the bot passes ~50-60 looks a day (SCORER v4: ~50 rule passes; SD300: ~58).
- This data has 149 "bought" looks a day.
- Each source is built from a random **40%** of the looks (~60 a day; 40 graduates a day, 85% of the standard
  ones). Three seeds.
- 40% is the generous end: 50 a day would be 34%.
- (e)'s own record is rebuilt from the same 40%, so B' is the bot's at the live density.
- All 7,123 rows are scored, the same as before; only the records behind the lookups are thinner.

### Checks against the earlier work (full density)

- My `f0_all` equals r2-nevergrad's `f_farm_held` on 6,985 of 6,985 rows, exactly.
- My (e) record has 941,209 rows, the same as r2-audit's `fix_tape.py`.
- Its x_ features equal the audit's on 99.7%+ of rows in 28 of 29 columns. The 29th is the known tie-sensitive
  `x_overlap_top5_dead`, at 84%.
- (e) at full density: +4.29 / +4.40, 6/8, look universe +4.41. The audit had +4.27 / +4.32 / +4.28.
- The farmer rule alone: +0.73 / +0.55. r2-nevergrad had +0.74 / +0.56.

## 2. How well each free record matches the full one (live density, 3 seeds)

| | Fa (recorder windows) | Fb (crowd store) | Fc (SD300 lists) | Fa' (own graduates, whole window) |
|---|---|---|---|---|
| facts a day | ~2,500 | ~2,200 rows | ~4,100 | ~13,000 (F0: ~162,000) |
| a coin's full-window sellers it catches | 19% of wallets (31% of their SOL) | 6% | 14% | 100% |
| its flagged wallets that are buyback sellers of that coin | ~100% | 46% | 45% | 100% |
| at the decisions: farmer tokens (top 19) caught | 21-23% | 12-13% | 35-36% | 53-55% |
| Spearman with B's `f_farm_held` | 0.64-0.66 | 0.46-0.47 | 0.62-0.65 | 0.77-0.79 |
| the farmer rule's skips that B's rule also skips | 44-47% | 47-49% | 41-42% | 56-61% |

In plain words:
- Fa is the right kind of fact (real buyback sellers) but far too few of them.
- Fb and Fc see the right crowd, but they can't tell a farmer from any other late buyer.
- Fb's all-time store also grows, so its rule skips 28% of the test weeks' buys, not the 20% it was set to.

## 3. The farmer rule alone (skip the top fifth, the cut from earlier weeks)

Lift on `ret`. The interval resamples whole days. p is the within-day shuffle, 10,000 times.

| Record | seed 1 | seed 2 | seed 3 | look universe (seeds) |
|---|---|---|---|---|
| F0, all holders (B's farmer half) | +0.73 (-0.28 to +1.71), 6/8, p 0.07 | same | same | -0.24 |
| F0, top 19 | +0.79 (-0.21 to +1.72), p 0.04 | same | same | -0.04 |
| Fa' | +0.72, p 0.08 | +0.07 | +0.54 | +0.04 / -0.57 / +0.11 |
| **Fa** | -0.73, 3/8 | -0.13, 4/8 | -0.32, 3/8 | -1.14 / -0.22 / -0.15 |
| **Fb** | -0.68, 4/8 | -0.07, 4/8 | -0.88, 4/8 | -1.65 / -0.10 / -0.53 |
| **Fc** | +0.38, 5/8 | -0.21, 4/8 | -0.34, 4/8 | -0.15 / -1.07 / -0.89 |

- **The farmer rule is weak alone, even on the full record.** Its interval holds zero, and on the look universe it
  is about 0.
- Its value is only as an add-on to a sudden-death filter. (e) removes the low-farmer coins that die, and what is
  left is the "farmers take the graduate's gain" effect (section 5).

## 4. B' = (e) or the farmer rule, against the amended bar

The bar's lines:
- lift +2 or more, on `ret` and `ret_look`;
- its 90% interval above zero;
- 6 of 8 folds positive;
- 50% of buys kept;
- the shuffle null at p < 0.05 / variants: 0.0038 for this lane's 13, or 0.00044 with r2-nevergrad's 101 behind (e).

The null shuffles outcomes and the training label within each day, refits (e) every time and keeps the farmer flags
(which use no outcome): 10,000 shuffles a seed.

| Rule (live density) | seed | lift ret (90%) | lift ret_look | folds ret/look | kept | kept mean ret | look universe | null p ret / look | bar |
|---|---|---|---|---|---|---|---|---|---|
| (e) alone | 1 | +3.97 (+1.91 to +6.38) | +4.52 | 6/6 | 63.9% | -0.07% | +4.47 | 0.0002 / 0.0001 | clears |
| | 2 | +2.97 (+0.47 to +5.39) | +3.25 | 5/5 | 61.9% | -1.08% | +3.14 | 0.0033 / 0.0020 | no (folds) |
| | 3 | +3.90 (+1.22 to +6.74) | +3.65 | 6/6 | 62.5% | -0.15% | +4.23 | 0.0010 / 0.0022 | no (p at 114) |
| **B'(a)**: (e) or Fa | 1 | +4.12 (+1.73 to +6.80) | +4.58 | 6/6 | **44.8%** | +0.08% | +4.45 | 0.0017 / 0.0005 | no (kept) |
| | 2 | +3.84 (+0.42 to +7.13) | +4.08 | 5/5 | **43.3%** | -0.21% | +4.20 | 0.0043 / 0.0025 | no |
| | 3 | +5.14 (+1.91 to +8.74) | +4.68 | 5/5 | **45.4%** | +1.09% | +5.93 | 0.0002 / 0.0009 | no |
| **B'(b)**: (e) or Fb | 1 | +5.40 (+2.21 to +8.74) | +6.07 | 7/7 | **37.4%** | +1.35% | +4.89 | 0.0004 / 0.0001 | no (kept) |
| | 2 | +4.39 (+0.72 to +7.77) | +4.69 | 5/4 | **36.1%** | +0.34% | +5.04 | 0.0019 / 0.0012 | no |
| | 3 | +5.40 (+1.70 to +9.49) | +4.91 | 6/6 | **37.4%** | +1.35% | +6.99 | 0.0003 / 0.0016 | no |
| **B'(c)**: (e) or Fc | 1 | +5.49 (+3.11 to +8.13) | +6.11 | 7/6 | 50.3% | +1.44% | +6.40 | 0.0001 / 0.0001 | **clears** |
| | 2 | +3.77 (+0.84 to +6.79) | +3.98 | 5/5 | 46.2% | -0.28% | +3.43 | 0.0024 / 0.0015 | no |
| | 3 | +4.48 (+1.39 to +7.63) | +4.57 | 6/6 | 47.9% | +0.44% | +4.26 | 0.0011 / 0.0014 | no (kept) |
| reference: (e) or F0 (not free) | 1 / 2 / 3 | +5.72 / +4.38 / +6.17 | +6.18 / +4.46 / +5.60 | 7, 6, 6 | 49.3 / 47.8 / 48.0% | +1.67 / +0.34 / +2.13% | +5.78 / +4.30 / +5.47 | ≤ 0.0008 | no (kept) |
| reference: (e) or Fa' (not free) | 1 / 2 / 3 | +6.03 / +3.95 / +6.32 | +6.55 / +4.18 / +5.87 | 7, 5, 6 | 47.7 / 43.9 / 46.9% | +1.99 / -0.10 / +2.27% | +6.02 / +3.30 / +6.43 | ≤ 0.0016 | no (kept) |

The same rules at full density (149 looks a day, the old data as it is) are references:
- (e) or F0: +6.79 / +6.67, 7/8, kept 50.0%;
- (e) or Fa: +5.98, kept 46.7%;
- (e) or Fb: +5.43, kept 38.3%;
- (e) or Fc: +5.11 / +5.14, 7/8, kept 50.9%.
- B itself (A or F0, the audit): +6.47 / +6.19, 8/8, 57% kept.

Folds, the stitched-lift weeks Aug 17 ... Oct 5, `ret`:
- (e) or Fc, seed 1: +6.5 +0.7 -0.7 +17.0 +8.7 +10.0 +5.4 +0.2;
- seed 2: +3.4 +2.8 -5.4 -4.7 +4.1 +13.9 -1.8 +7.8;
- (e) or Fa, seed 1: +1.2 +0.9 -3.9 +11.9 +7.1 +11.4 +2.6 -0.4.

The rest are in `cache/report.txt`.

Read:
- **Every B' passes its own shuffle null easily, and that says nothing about the farmer half.** (e) alone already
  beats random at p 0.0001-0.003, and the farmer flags ride on it. The question here is what the farmer half adds:
  section 5.
- **The 50% line fails for the recipe, not the record.** At the live density (e)'s cut, set on earlier weeks, skips
  36-38% of a test week. Add a fifth more and fewer than half the buys are left, even with the full record.
  Re-tuning the two shares to keep 50% would be a new variant. It was not tried.
- **(e) itself at the live density** (refitted on the thinner record; this is not SD300's frozen-model density
  check):
  - +3.97 / +2.97 / +3.90 against +4.29 at full density;
  - seed 2 is positive in only 5 of 8 folds;
  - the kept buys make about 0% (-1.1% to -0.1%).
  - It stays above +2 on all three seeds, SD300's stated line. The lead may want this beside SD300's own density
    check.

## 5. What the farmer half adds over (e): the costing question's real answer

- **Added lift:** B' minus (e) on the same buys. The interval resamples days.
- **Excess:** the added lift minus what moving the farmer's extra skips at random among (e)'s kept buys of the same
  day gives. Its p comes from 5,000 such moves.

The "random" part is not 0 when a record's extra skips bunch up on bad days. Fa's do: +0.4 to +0.6 points (+0.7 at
full density).

| Record (live density) | added lift, ret: seed 1 / 2 / 3 | excess over random | p (within day) | ret_look excess | look universe excess | extra skips |
|---|---|---|---|---|---|---|
| F0, all holders (B's) | +1.75 / +1.42 / +2.28 | +1.57 / +1.46 / +2.22 | 0.032 / 0.046 / 0.005 | +1.48 / +1.18 / +1.85 | +0.92 / +1.00 / +1.07 | 14-15% |
| F0, top 19 | +1.34 / +1.09 / +2.03 | +1.22 / +1.14 / +1.93 | 0.061 / 0.084 / 0.011 | +1.11 / +0.85 / +1.53 | +0.87 / +0.83 / +1.10 | 14% |
| Fa' (own graduates, whole window) | +2.06 / +0.98 / +2.42 | +1.79 / +0.94 / +1.99 | 0.019 / 0.188 / 0.012 | +1.81 / +0.79 / +1.78 | +1.18 / -0.10 / +1.89 | 16-18% |
| **Fa (recorder windows)** | +0.15 / +0.88 / +1.24 | **-0.29 / +0.52 / +0.68** | 0.63 / 0.32 / 0.25 | -0.31 / +0.44 / +0.49 | -0.47 / +0.72 / +1.36 | 17-19% |
| **Fb (crowd store)** | +1.43 / +1.42 / +1.50 | **+0.93 / +1.06 / +0.96** | 0.27 / 0.23 / 0.25 | +0.90 / +0.97 / +0.46 | -0.04 / +1.68 / +2.24 | 25-27% |
| **Fc (SD300 lists)** | +1.52 / +0.80 / +0.59 | **+1.51 / +0.59 / +0.44** | 0.027 / 0.28 / 0.33 | +1.67 / +0.53 / +0.72 | +1.76 / +0.16 / -0.23 | 14-16% |

At full density, for comparison:
- F0 adds +2.50 (p 0.0006);
- Fa' adds +2.98 (p 0.001);
- Fa +1.70 (p 0.15);
- Fb +1.15 (p 0.27);
- Fc +0.83 (p 0.19).

So Fa fails at full density too: the windows are the problem, not the density.

In plain words:
- **The bot's own graduates are enough, if the whole buyback window is read.** Fa' at 40 coins a day does as well as
  the full record of ~800: +1.82 mean added lift, the same as F0's +1.81. The farmers that matter trade the coins
  the bot looks at.
- **The recorder's two short windows lose it.** They hold 14% of the window's swaps. What's left of the farmer signal
  is about a random skip.
- **Fb and Fc are a different fact.** "Bought late" is not "sold into the buyback", and each catches only a third or
  less of the farmer tokens at the decision. Fc's seed 1 (p 0.03) is the only cell under 0.05. With 3 free records x
  3 seeds tried, one such cell is about what chance gives.

## 6. Costs in Helius credits a month (live rate), and what the bot would record

The budget: the free plan is 1M a month, ~0.9M is committed (with SD300), so ~0.1M is left.

| Record | Extra credits a month | What the bot would need |
|---|---|---|
| Fa (recorder windows) | **0.** The recorder already spends ~80-110 credits a graduate, ≤5,000 a day (~0.13-0.15M a month), and keeps the raw rows with wallets for 120 days. | A pass that turns each v4 record's pool sells in its `hybrid` and `sale` raw windows (not the agent's wallet, which the vault read names) into (wallet, coin, public at) rows. The facts arrive 2.2 h+ after the pass, later if the recorder's pacing backs up. |
| Fb (crowd store) | **0.** `late_buyers` exists; the crowd read already runs at each look (10 credits). | Only the lookup over the top 19 holders. |
| Fc (SD300 lists) | **0** beyond SD300's own ~40-55k. | SD300's per-look wallet sums kept with each coin's graduation time (its registry already holds them). |
| Top-19 holders at the look (all of the above) | **0.** `entities_at_buy` already reads getTokenLargestAccounts and the accounts. | Keep the 19 owners and balances (today only summaries are kept), and await the read before a buy if it ever filters (latency, not credits). |
| **Fa'** (own graduates, whole g..g+330) | **~0.13-0.30M.** A looked-at graduate has a median 978 / mean 1,299 pool swaps in the window: ~100-135 credits on swaps alone at 10 per 100 transactions. The chain adds the MEV bots' trade-less probes (chain_paths.py: a busy pool's first 7 minutes cost ~300+), so ~240 for 330 s. Less the ~23 the windows already read, that is ~110-220 more a graduate, x ~40-45 graduates a day x 30. | One getTransactionsForAddress walk of the pool over g..g+330 for each own graduate, sellers kept (not the agent). Its own daily allowance: the recorder's 5,000 cap would not hold it. Needs the $49 plan (10M). |
| F0 (full record) | ~2.4M (r2-live) | The whole market's ~800 graduates a day. $49 plan. |

One more free source exists but is too small to matter. Crowding watch D follows the top 10 late buyers of 10 own
coins a day through the buyback: ~100 facts a day against F0's ~160,000.

## 7. Does it deserve a registered paper test beside SD300?

**Not a free version.** Three reasons:
1. On the old data, the free farmer halves add nothing a random skip doesn't (section 5). A test of B' would mostly
   re-test (e), which SD300 already does, while skipping 14-27% more buys.
2. Any B' as specified keeps under 50% of buys at the live density.
3. Power. Even the full record's +1.8 points has a 90% interval of about ±1.4 on 2,446 buys. On SD300's 1,500 it
   would be about ±1.8, so a test would likely read "can't tell".

What could be done at no cost, if the lead and owner want it:
- record `fa`, `fb` and `fc` shares and the top-19 holder list at each SD300 look, as mechanism columns (no
  outcome);
- this is beside SD300, never inside its frozen rule or files;
- a later study would then have the live values.

The version worth a test is **Fa'** (the bot's own graduates, the whole buyback window). It keeps the farmer half on
the old data at 40 coins a day. It needs the $49 plan, so it belongs with A's full record if the owner buys it. It is
then a fresh registered test, still with the caveat below.

## 8. Variants, caveats, blinding

**Variants: 13 procedures.**
- 6 farmer rules alone (F0 all holders, F0 top 19, Fa', Fa, Fb, Fc);
- (e) alone;
- the 6 ORs.

Each was scored at the live density on 3 seeds and once at full density. All were fixed before any was scored.
- 3 are the free-plan candidates: B'(a), B'(b), B'(c).
- The rest are references and the decomposition.
- The section-5 increments and section-2 agreements are tests of these same rules. They choose nothing.
- The p lines: 0.05/13 = 0.0038 for this lane; 0.05/114 = 0.00044 counting r2-nevergrad's 101 behind (e).
- Nothing was tuned: the shares (30%, a fifth), the 7-day window, 3+ coins for Fb, the 40% density and the seeds
  were set from the earlier work and the bot's code.

**Caveats.**
- **Not feature-level out of sample.** The farmer half is round 1's crowd-farmer survivor, chosen with the Sep 14 -
  Oct 6 weeks in view. (e) is r2-nevergrad's (101 variants).
- **The density is a random 40%.** The live scanner's looks are not a random part of the market (r2-live: its
  triggers are ~a quarter of the data's), and the bot buys only by day. A real record could be patchier.
- **The recorder emulation is generous.** It counts every window as read. Live, the v4 has coverage holes and pacing,
  so Fa would be weaker, not stronger.
- **Holdings are emulated.** They are net curve trades: transfers are not seen (r2-live: r 0.92 with live
  holder reads).
- **The data's wallets end at t60 + 1 h** (`w_stale`): 3.6% of buys see a truncated coin.
- **The market has moved.** The crowding watch counted 76% of boosted coins farmed by mid-November, against 54% on
  Nov 6 (its own measure, not this one). The crowd's make-up in Aug-Oct may not be today's.

**Blinding.** Old history only (Aug 10 - Oct 6). The other agents' caches were read, never written:
- r2-nevergrad's `feats_all`, `farm` and `farm_feats`;
- r2-audit's labels, (e) table and look-universe returns.

SD300's files and rule were not touched. Nothing goes to `research/EXPOSURE_LOG.md`.

## Files

Python is `.venv/bin/python`, run from this folder. Caches go to `cache/` (git-ignored). The run takes ~25 minutes on
2 threads, most of it the nulls.
- `ff_common.py`: paths, constants (the bot's windows, lags and thresholds, each with its code reference), the look
  sample, the fact lookup, the lift numbers.
- `ff_build.py`: the raw pieces, built once:
  - the looks keyed by (mint, day);
  - SD300's lists and the crowd reads at each look;
  - the pool facts of every looked-at graduate (whole window and the v4 windows);
  - the holdings at each decision.
- `ff_feats.py SEED|full`: the registries at a seed's density, the farmer shares (all holders and top 19), the
  fact-level agreement, (e)'s x_ features on the same looks.
- `ff_score.py TAG [--null N]`:
  - the walk-forward (e), the farmer rules and the ORs;
  - eligible buys and the look universe;
  - the added-lift test and the agreement at the decisions;
  - the shuffle null with (e) refitted.
- `ff_report.py`: the tables above (`cache/report.txt`).
