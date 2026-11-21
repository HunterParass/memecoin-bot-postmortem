# The one-shot test on the fresh days, Oct 7 - 16 2026 (registered Nov 21, before any fresh row was read)

The plan is `PLAN.md` (this folder). The scorer is `score_fresh.py`. The owner said yes to the test on Nov 21, and
then yes to adding round 1's four frozen finalists, so k = 7. The run happens once. A bug found after the read goes
in `research/EXPOSURE_LOG.md` as an amendment, and the first numbers stay on record.

## What has been seen of the fresh days before this file

- File names, sizes, row counts and time ranges: the fresh-data agent, and the laptop's build log.
- The build's per-day counts, Oct 7 - 16:
  - triggers;
  - coins crossing 60%;
  - coins seen by a look;
  - the bot's look buys (103-201 a day);
  - graduated coins among those crossing 60%;
  - graduated coins with no pool swap.
- The blinding edge: 6 coins left out that graduated in the 15 min before the cut, and 291 still trading on their
  curve in the 2 h before it.

None of these is a price, a return, or a candidate's result. Every candidate below was frozen before any of them was
seen.

The overlap with F: the bot's own recorded buys of Sep 25 - Oct 16 (`research/shadow_oct16.csv`) include these days.
They were used for direction checks only (r2-live: A points the right way on F, not significantly). None of the
seven candidates was fitted or tuned on them.

## The read

**The base: today's rule.** Its mean a buy on the 10 days, with a 90% interval resampling whole days. No pass line.

**Filters A, B and (e).** Each **holds** when all three are true:
1. The lift on `ret` (the kept buys' mean minus all buys' mean) beats 10,000 same-share random skips. The skips are
   shuffled within each day (seed 7), and the bar is P < 0.05 / 7.
2. The lift without the top 1% is above zero.
3. The lift on `ret_look` has the same sign.

**Rules late_poll99, wild_early_gbm, instant_pool_pos and pool_scalp23.** Each **holds** when both are true:
1. Its mean a trade has P(mean <= 0) < 0.05 / 7, from 2,000 day resamples (seed 7).
2. Its mean without the top 1% is above zero.

**Reported beside each, not judged:**
- the 90% interval;
- the kept buys' or trades' own mean, against the owner's +3% goal;
- the skip share, or the number of trades;
- Oct 9 - 16 alone (after pump.fun's Oct 8 change).

The data: `/home/user/claudebot-combined`. It holds the old pack plus the fresh pack (the data repo's branch
fresh-oct07-16, the laptop's build of streppy/solana-pump-open at aa5127447b33). The CHECK on Oct 6 found the same
data.

## The registered block (as `score_fresh.py --hashes` printed it)

```
candidates: A B e late_poll99 wild_early_gbm instant_pool_pos pool_scalp23
k: 7
commit: 9d0eb891e892480b15a2bbf3a874e073acf12ad3   (for the record; not checked)
89add0886b78f25adac4414feccbf08aab1949bd9b78cabd5e68da2887708b6c  research/quant/round2/nevergrad/candidate.json
8b3dd3dac80f952175f964b543cb43b6ac6ec5e1b241712fd8d67ed6546773dd  research/quant/round2/sd300_model.json
5fb613f9bdc65908ba78f72c01a7fca7d38824653281f05dba440bb19a263e15  research/quant/auditor/finalists.py
8e8c1a24fcc18611258d11af550f0a94a0d4a0fab03273ff9b0c9cf2eb31a961  research/quant/auditor/aud_late.py
129c62847ebced03bdc535ff91c1a2149da611606927f07b07d355ae1a2cb288  research/quant/strat-wild/finalists.py
2a6755cd4cd2cb30c5acfe153ab12319dbc6a57e03fdf5771cd100147daea8ce  research/quant/strat-wild/wild.py
e437692ec3ecc9c7f6ebb87e9ed95735c078eaebb31f7c76343453e05616bdc7  research/quant/strat-wild/models/early_look_gbm.json
6e5efb3e05c9117a7054d48f8903c1deb404ae6e9a5836e2ba5376367b67b2eb  research/quant/strat-wild/models/early_look_gbm.txt
7a59a9fb768e5760c6634c56a30de326d2d72dc7168d9ff56b329da2df97ab0d  research/quant/skipped-coins/finalists.py
35045946eb2cf7f6c06ddd46a86ddf4203ba3c891764d0e19cf1bbc865e7d83a  research/quant/skipped-coins/model_meta.json
4bce79025b695f286f6802ce75e2c666bbeab96d5469af66c95a4a5f6ab2390c  research/quant/skipped-coins/model_t30.txt
0b0dbb4a9c83947e885353ebaa88e0b07b81370ccaa03a77e63086261cd06d66  research/quant/pool-lp/finalists.py
815b345b1acca217fc8e0b42990c79675833442c24e54ec1f3938f0b02bd7513  research/quant/pool-lp/mm.py
9d6ca1a8eee5b43740f2fbfa038a576fdd42ff4c3d48d76ec5c79c065d7210a3  research/quant/pool-lp/poolmodel.py
7ffde8cff0c09323dee5ef55b50c29b8536c1f49ae652b23e005c45bb9f108e0  research/quant/pool-lp/strategies.py
d7dc37d3fe3f0c9b093bae2933906ca00d7a2fc4af8a492786b540743af18fbe  research/quant/pool-lp/extract.py
cee5091d8dd69ff4fdb791dc3a28818145ffee6ce193c533872ee17b0a6b02f7  research/quant/round3/fresh-data/score_fresh.py
5a958860fd29a1af933bd0dff7e984d6ba9d27d0faf7f48aa3b2862dbd887cc1  research/quant/qlab.py
c8b84e1c80e6e69c36acc7d5bcaa984c530065ca8a9a16f6f92f8e47850aae71  research/history_backtest.py
0a50ad962158070d5f2a8d850e7dbcd4404cf3b2f21d8dba5ef2caeddc96682f  research/quant/round2/nevergrad/ng_feats.py
762b7671802ec53127c8923ad1aeb6d926ecc9f5bcf8a8588efdb1a78d2aa8cb  research/quant/round2/nevergrad/ng_x2.py
aca6e092cb701b26c39356078e5cc052e4c2269edb5adb696dc289b9386c1d8b  memebot/strategy/sd300.py
27a49fb1f4c90d3ee61b1e840c924e17f4b30bac147b3e6493d6bfacb39279e2  research/quant/exam.py
21c856a0dba20082cd9224dcf997a0843c018e14f3b082c8332ac13d1d041efc  data:MANIFEST.json
500adef64a7bf17bdafa5166818e44e8fd127a5b26c4412a36547942f59409b8  data:meta/fresh/MANIFEST.json
```
