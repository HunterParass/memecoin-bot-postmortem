"""Can the bot tell the coins that will never graduate apart AT THE BUY? (Oct 11, after #306)

The laggard study (research/laggard_exit_study.py, #306) found that no exit rule saves the never-graduates: they lose
most of their value in the first minutes, looking just like the late graduates that include our best trades. What
could help is not buying them. A never-graduate costs ~70-90% of the stake and is ~10-15% of the buys, so on its own it
costs ~8-12 points a trade, more than the whole edge. Twenty-odd entry signals were tested on Jul-Sep history and came
out at chance (#83, #104, #105, #180, #183, #185, #197, #198, #205, #256, #275); the leads that looked real were left
"recording" for our own shadow book to judge (#172, #185, #198, #203, #208, #285). This reads them on our own data.

DATA
  S  research/shadow_oct2.csv, the home PC's shadow book Sept 25 - Oct 2: the buys the rule made (bought_by_rule) and
     closed, 169, of which 16 never graduated. Features as the bot recorded them at the trigger. Result: ret_pct, the
     book's own result after its (conservative) costs. Holder data covers 134 buys (10 never-graduates), the trigger
     tape 165 (15); climb_* and crowd_* started Sept 30 and cover no never-graduate here.
  W  the live watches Oct 6-11 (research/nongrad_study.py; research/stop_loss_study.watches()): 55 buys, each coin
     once, 9 never graduated; the bot's own climb features (memebot.strategy.boost.climb_features) and the hour.
     Result: the paper bot's exit on 1-second prices, minus a realistic 4.6-point round trip (research/COSTS.md).
  O  October graduates the rule buys with their climbs (research/skip_oct_study.py): graduates only, so only the
     cost side of a skip (what the flagged graduates make). Same costs as W.
  F  LATER: a fresh export of the home PC's shadow book (`memebot export-shadow`), buys after S's last one (Oct 2,
     02:09 UTC). The real test: `python research/nevergrad_entry_study.py --fresh shadow_oct11.csv`.

PRE-REGISTERED LEADS (written before any result below; direction and cut from the earlier finding, never from S, W or F)
  L1 tape_top1_share >= 0.08    the top wallet holds 8%+ of the tokens bought so far (#172: 71% graduated vs 100%)
  L2 tape_sell_share top third  more of the volume so far was selling (#179's entry flags)
  L3 holders_top1_pct top third the biggest holder on chain, top third of S's own values (#172, on-chain version)
  L4 hour 00-05 UTC             night (#285: graduation share 78% vs 86% on the watches)
  L5 climb_top1_pct >= 40       one wallet did 40%+ of the climb's buying (#198)
  L6 climb_start_sol >= 20      a one-buy launch: one 20+ SOL buy did most of the climb (#208)
  L7 climb_avg_buy < 0.3        a climb of small buys (#203; Jul-Sep said worse, October's graduates said better)
  L8 climb_buyers top third     a crowded climb (#185: 40+ buyers in the last 30 s went with worse trades)
  "Top third" cuts come from each set's own values, labels unseen. Each lead is read where its feature exists: L1-L3 on
  S, L4 on S and W, L5-L8 on W (and their cost on O).

TESTS
  never-graduate share, flagged vs the rest: one-sided Fisher exact p (flagged worse)
  skip value: points a trade over ALL buys if the flagged coins are skipped = -(sum of the flagged results) / buys,
  with a bootstrap 90% interval (buys resampled). Positive = skipping them would have made money.
  Exploratory, S only: every other numeric feature with 8+ never-graduates covered, two-sided AUC for never
  graduating, permutation p (4,000 shuffles), Benjamini-Hochberg at q 0.10 across them. Anything that survives is a
  new lead for F, not a finding.
VERDICT RULES (fixed now)
  screen (S/W)  a lead passes if Fisher p < 0.05 AND its skip value > 0 on every set it is read on
  F             a lead becomes a shadow-variant skip only if, on F alone, Fisher p < 0.05 / 8 (Bonferroni across the
                eight leads) AND the skip value's 90% interval is above 0; "plausible, keep measuring" if p < 0.05
                and the skip value > 0. F is read once; no cut is re-tuned on it.
ADDED AFTER THE S/W RUN, BEFORE F EXISTS (a lead from S, so F is its test)
  V90  the shadow book's own "buy at 90%" variant against the rule, on the same triggers: total points per day (sum
       of each one's results), its never-graduate share, and a day-block bootstrap 90% interval of the mean daily
       difference (variant - rule). On S it bought 106 coins (6% never graduated) for +24.2 a trade, the rule 169 (9%)
       for +14.9: the same total (+2,565 vs +2,518 points) from fewer buys. October's replay pointed the other way
       (#247: buys under 90% made more, mostly because the sale is tied to the graduation price). On F: "worth a paper
       switch" only if the interval is above 0; otherwise the rule stays at 85%.
ADDED OCT 16, BEFORE F EXISTS (an outside review of the pre-registrations, research/REVIEW_OCT15.md; nothing of F seen)
  F's population: the export's triggers whose rule replay bought them (bought_by_rule True), whatever today's night or
     small-buy skip says (so L4 and L7 have their night and small-climb coins), closed with a result. Result ret_pct,
     as registered; the same under the bot's exits (policy_ret_pct, the 30 s hybrid, where scored) is reported only.
  F's window: triggers after S_LAST whose mint isn't in S, up to 8 h before the export's newest trigger (a trigger's buy
     comes within the 2 h wait, its sale within 6 h). Unresolved rule buys in it (no result yet, or the replay hasn't
     decided whether the rule bought) are left out and counted; over 5% of the window and F is NOT READ: export again
     later. The first --fresh run that is read is F's verdict; no later export re-reads it.
  L4 is the hour of the BUY (buy_time_utc, else trigger + minutes_to_buy, else the trigger's hour), as the bot's own
     night skip reads it; W already used the fill's hour. On S this moves a few buys between hours (rerun Oct 16).
  The skip value is over ALL the set's buys: a buy without the feature isn't flagged (not skipped), so it adds 0; Fisher
     stays on the buys that have the feature.
  V90 is read on a fixed cohort: the window's triggers where BOTH sides are settled (the rule: bought and closed, or
     never bought = 0; the variant: a result, or "no trade" = 0); a trigger with either side unresolved is left out and
     counted (over 5%: not read). Days are trigger days for both. Its never-graduate share uses the variant's own
     "graduated while held" (recorded from Oct 16; the export's `graduated` is the rule's hold); reported only.

PRE-REGISTERED OCT 16, BEFORE ANY OF ITS DATA EXISTS: E, wallet clusters at the buy (Ideas #320)
  F's never-graduates were mostly not slow failures: 57 of 191 had their curve drained to under 15% of the price within
  two minutes of the buy (a cluster selling everything at once), and F's L3 (a big single holder) was plausible. From
  the pull of Oct 16 the bot records at every buy point the top 10 holders grouped into entities (shared funder,
  funded by each other, or tied to the creator: ShadowBook.entities_at_buy). Three leads, the same tests as F:
    E1 ent_largest_pct top third         the biggest group of 2+ linked wallets
    E2 ent_linked_pct top third          everything held by groups of 2+ linked wallets
    E3 ent_creator_linked_pct > 0        the creator, or a wallet tied to the creator, among the top 10
  Top-third cuts from E's own values (if the cut is 0: flagged means > 0). Population as F's (the rule's buys, closed,
  whatever the night or small-buy skip says), from the first trigger that carries the recording to 8 h before the
  export's newest trigger; over 5% unresolved, or fewer than 400 buys: not read yet. A lead becomes a shadow-variant
  skip only if Fisher p < 0.05 / 3 AND the skip value's 90% interval (over all buys) is above 0; "plausible, keep
  measuring" if p < 0.05 and the skip value > 0. Read once:
    python research/nevergrad_entry_study.py --entities path/to/export.csv
  AMENDED OCT 19, before E is read (outside review: the snapshot runs beside the buy, not before it): from this
  version each snapshot records ent_read_s, how long after the buy point the holders were read; a read more than
  10 s after counts as missing. Rows recorded before the amendment have no ent_read_s and are kept (their read began
  at the buy point and takes a few seconds).
  AMENDED OCT 19 AGAIN, before E is read (a second outside review: ent_read_s timed the holder lookup only, from
  inside the background task, so it couldn't show a snapshot was known at the buy; a late snapshot still moved the
  cuts; a wallet whose funder lookup failed reads as unlinked). From this version each snapshot records the bot's
  buy decision (ent_decided_at), when after it the holders were read, waiting included (ent_seen_s), when the
  features were complete (ent_done_s), and the share of the top 10's holding whose first funder was found
  (ent_found_pct). A snapshot COUNTS only if all hold: timed; read within 10 s of the decision; read no later than 10 s
  after the rule's buy in the replay (buy_time_utc); funders found for 50%+ of the top 10's holding. Any other
  snapshot is missing: never flagged, adding 0 to the skip value over all buys, left out of Fisher and of the cuts
  (the top-third cuts come from the counting snapshots alone). E's window starts at the first TIMED recording; the
  untimed rows before it are counted and kept out of the test. A failed funder lookup is no longer kept as "no
  funder" (it is tried again at the next buy); a funder of 30+ wallets still links no one, and what its wallets hold
  is recorded (ent_public_pct, reported only).
  AMENDED OCT 20, before E is read (a third outside review): the coverage share counts the top 10's holders whose
  owner couldn't be resolved as untraced (they were left out of it); a snapshot read more than 60 s BEFORE the
  replay's buy describes another moment and is missing too; E reads only with 200+ snapshots that count (400 buys
  could otherwise pass with ten usable rows). What E tests: whether the clusters a delayed snapshot shows go with
  never graduating (an association). A deployable skip also needs the funder lookups done before the decision
  (ent_done_s, recorded, not gated): if E passes, that is measured before any trading change.
  AMENDED OCT 20 AGAIN, before E is read (a fourth review): a snapshot didn't say which method made it, so one made
  before the coverage fix could count as the new measure. Each snapshot now records ent_v (the method; 3 from this
  version); only ent_v 3 snapshots count, and E's window starts at the first of them.
  READ ONCE, enforced (same review): E's and T's first decisive verdicts are written to entities_verdict.json next
  to the journal with their window, buys, the export's SHA-256 and where the results came from; a later run prints
  them first and its own numbers as reported only. E and T read independently: each on the first export where IT
  has enough buys.

PRE-REGISTERED OCT 19, BEFORE ANY OF ITS DATA EXISTS: T, a thin crowd on the trigger's tape (exploratory on F)
  An exploratory scan of every recorded feature on F (rank AUC for never graduating, 2,000 shuffles, BH at q 0.10:
  8 of 48 survive, the strongest AUC 0.59) points one way: the never-graduates had fewer distinct buyers on the curve
  tape before the trigger, a bigger average buy and more churn per wallet (a few wallets pushing the coin). On F, cuts
  taken from F itself: tape_buyers <= 123 flagged 387 buys, 22% never graduated vs 13%, -9.4% a trade vs +3.3%;
  tape_avg_buy_sol >= 0.544 flagged 379, 23% vs 13%. Chosen on F, so F can't test them. Two leads, cuts frozen:
    T1 tape_buyers <= 123          T2 tape_avg_buy_sol >= 0.544
  Population as F's, triggers after 2026-10-16 22:18:24 UTC (the last in F's export) to 8 h before the export's
  newest; 400+ buys and at most 5% unresolved, else not read yet. The exploratory population: research/shadow_oct16.csv,
  3,914 trades, SHA-256 647e836449ea7c8e..., newest trigger 2026-10-16 22:18:24 (checked Oct 19, second review).
  A lead becomes a shadow-variant skip only if Fisher
  p < 0.05 / 2 AND the skip value's 90% interval (over all buys) is above 0; "plausible" if p < 0.05 and the skip
  value > 0. Read once, with E: python research/nevergrad_entry_study.py --entities path/to/export.csv

PRE-REGISTERED OCT 20, BEFORE ANY OF ITS DATA IS SEEN: M, a frozen model's riskiest fifth (Ideas #327)
  research/ngrad_ceiling_study.py (exploratory, on F only) fitted boosted trees on the 43 features known at the buy and
  scored later F buys it hadn't seen: AUC 0.57-0.60, and skipping its riskiest 20% beat skipping a random 20% by +2.4 to
  +4.9 points a buy in all 18 settings tried (fit on the first 2/3 or 1/2 of F, score the rest). The bot's own weekly
  model (linear, early fits on the old rule's trades) scored F at AUC 0.49. One model is now frozen, fitted on all of
  F's 1,340 buys with the settings used before any of those runs: research/ngrad_model_oct20.json (200 trees, the
  features in order, cut 0.2224 = F's 80th percentile of risk), scored by research/ngrad_model.py (plain Python).
    M1 the frozen model's risk >= its frozen cut (a missing feature goes the way the tree learned)
  Population and window as T's (triggers after 2026-10-16 22:18:24 to 8 h before the export's newest; 400+ buys, at
  most 5% unresolved). PRIMARY: kept buys' mean ret_pct minus flagged buys' mean ret_pct (the filter beating a random
  one), its 90% interval from 4,000 bootstrap draws of the buys (seed 7). A shadow-variant skip only if that interval
  is above 0 AND Fisher p < 0.05 (never-graduate share flagged vs kept); "plausible" if the difference > 0 and p < 0.05.
  Reported only: the skip value over all buys and a random fifth's, under the bot's exits too. M is read on the same
  buys as T (its trees use T's features among others): three readings of one export, each at its own bar, and said so.
  Read once, as E and T: python research/nevergrad_entry_study.py --entities path/to/export.csv
  AMENDED OCT 20, before M is read (a fourth review): nothing said when the features recorded after the trigger
  (holders, the climb, the crowd, the time held at the buy level) were observed, and some describe the paper bot's
  moment, which can come after the replay's buy. From this version each such group records when it was observed
  (*_obs_at); for M a group observed after the replay's buy is missing. Buys recorded before that are read as
  recorded, and both counts are printed.

AMENDED NOV 9, BEFORE T AND M ARE READ (REVIEW15 TM-1, research/REVIEW15_STATS_NOV08.md section 4, the owner's yes;
EXPOSURE_LOG.md, Amendments): T's window now holds two regimes, pump.fun's list tapes on board-found triggers and
chain tapes on chain-found triggers (from Oct 30). T's and M's single read also prints each call's numbers split by
the tape's source (the feature tape_src) and by the trigger's era (before or from TM1_SWITCH), REPORTED ONLY: no cut,
bar or call changes, and a call is made on all the buys as registered.

AMENDED OCT 20, BEFORE ANY OF E's, T's OR M's DATA IS READ (B.2 of the fourth outside review; research/power_study.py,
simulated on F alone): at 400 buys each of T1, T2 and M1 passes its bar only 27-29% of the time even if its effect is
as big as on F (T's cuts were chosen on F, so that is its most it can be; M's is its out-of-sample size), and 7-9%
at half that; at 1,200 buys 52-74% and 19-25%. With no effect each passes ~1% of the time at any size. E at 200
counting snapshots passes 3% of the time if its clusters are like F's biggest-holder lead (L3), and 13% even if they
were as telling as T1 (40% at 600). So, numbers changed, bars unchanged: T and M read only with 1,200+ buys in their
window (TM_MIN_BUYS), E only with 800+ snapshots that count (E_MIN_COUNTING; 600 at first, 800 after the fourth
review's own estimate the same day: 52% power if as telling as T1). Waiting costs nothing (none of them
changes a trade until it has also held as a shadow skip); reading early mostly wastes the one read.

POWER: with 9-16 never-graduates a set, only a lead that flags most of them while flagging few graduates can pass. A
fail here means "not big", not "nothing".

  python research/nevergrad_entry_study.py [--fresh path/to/export.csv]

RESULTS (Oct 11, S and W; F not yet)
  What the never-graduates cost: S 16 of 169 buys (9%) averaged -82 after costs, so a perfect filter would add +7.8
  points a trade (the rule made +14.9); W 9 of 55 (16%), -72, +11.8 points. The biggest single lever, if visible.
  Pre-registered leads: none passes. Never-graduate share flagged vs the rest, and the skip value:
    L1 top wallet 8%+ of the tape          S  10% vs 8%    p 0.38   skip +1.0 [-5.1, +7.3]
    L2 selling share, top third            S   9% vs 9%    p 0.60   skip -0.2
    L3 biggest on-chain holder, top third  S   9% vs 7%    p 0.45   skip -9.8 (the flagged coins made +29 a trade)
    L4 night 00-05 UTC                     S  12% vs 7%    p 0.17   skip -0.3;  W 21% vs 14%, p 0.37, skip +4.7
                                           [+0.8, +9.1]: the same way on both, not enough on either (#285 measures it)
    L5 one-wallet climb                    W  13% vs 18%   p 0.78   (wrong way)
    L6 one-buy launch                      W  no such buy in the watches
    L7 small-buy climb                     W   0% vs 22%   (0 of 14 never graduated, +49 a trade: the skip, off since
                                           Oct 8, would have cost 12.6 points a trade; October's graduates agree)
    L8 crowded climb                       W  11% vs 19%   (wrong way: crowded climbs did better)
  Exploratory, S, 26 features: the smallest permutation p is 0.14 (flipper share, AUC 0.39), what 26 coin flips give;
  nothing near BH. The holder and tape numbers in S are read at the TRIGGER (median 2.4 min before the buy, 10% over
  27 min), not at the buy; the at-buy climb and crowd numbers exist only from Sept 30, so F is where they count.
  S's variant table (the bot's own side-by-side rules on the same triggers): "buy at 90%" bought 106 coins, 6% never
  graduated, +24.2 a trade, against the rule's 169, 9%, +14.9: the same total (+6 points a day [-131, +168]). That's V90.
  RERUN Oct 16 (the ADDED OCT 16 rules: L4 on the buy's hour, the skip value over all buys, V90 on triggers settled on
  both sides): L4 S 10/83 (12%) vs 6/86 (7%), p 0.19, skip -0.1 [-6.7, +6.3]; L1 S skip +1.0 [-5.1, +6.8]; L3 S -7.8
  [-27.1, +4.3]; W unchanged; V90 S unchanged (448 triggers settled on both sides, 13 left out; +6 points a day [-131,
  +168]). The screen's verdict is the same: none passes.
RESULTS F (Oct 16, read once): research/shadow_oct16.csv, the home PC's export (its own run stopped at the W screen,
  whose files only the research machine has, before reading F; F was then run there, unchanged). 1,147 rule buys in
  the window, 0 unresolved; 189 never graduated (16%) at -83.9 after the book's costs, graduates +13.6, all -2.4 a
  trade (ret_pct, the fixed 300 s sale): a perfect filter would add +13.8 points. Leads (Bonferroni bar p < 0.00625):
    L1 top wallet 8%+ of the tape     17% vs 16%  p 0.39   skip +5.1 [+2.6, +7.5]  no (its skip value comes from
                                      losing graduates, not never-graduates: not what L1 tests; reported only)
    L2 selling share, top third       17% vs 16%  p 0.40   skip +3.4 [+1.2, +5.4]  no
    L3 biggest holder, top third      20% vs 15%  p 0.013  skip +0.7 [-2.2, +3.3]  PLAUSIBLE, KEEP MEASURING
    L4 buy hour 00-05 UTC             22% vs 15%  p 0.017  skip +3.6 [+2.5, +4.9]  PLAUSIBLE, KEEP MEASURING (the
                                      night skip, on since the pull, already leaves these out; #285's test decides it)
    L5 one-wallet climb               17% vs 15%  p 0.29                            no
    L6 one-buy launch                 2 of 4      p 0.12                            no (4 such buys)
    L7 small-buy climb                15% vs 16%  p 0.67   skip -3.5 [-5.1, -2.0]  no: they did better (+20 a trade)
    L8 crowded climb                  15% vs 16%  p 0.67   skip -3.3 [-4.8, -1.9]  no: they did better
  V90 on 3,351 triggers settled on both sides: buy at 90% +141 points a day [-46, +344] -> no: keep 85%.
  Under the bot's exits (the hybrid, reported only) the same signs.
ANSWER: no shadow skip. No lead reaches the bar; L3 (a big top holder) and L4 (night) are plausible and stay
  measured. A never-graduate filter is still the biggest lever, and nothing we record at the buy finds it.
ANSWER (Oct 11, before F): no. At the trigger and at the buy, the coins that won't graduate look like the ones that will on
  every number we record, as the Jul-Sep studies found and the dumper census explained (#218: the dumpers look like
  ordinary farmers until they sell). Nothing to build. F, the home PC's shadow book since Oct 2 (~2-3x the
  never-graduates, with the at-buy numbers), is the real test of the same eight leads and V90:
    memebot export-shadow shadow_oct11.csv     (on the home PC; then send the file or commit it under research/)
    python research/nevergrad_entry_study.py --fresh research/shadow_oct11.csv
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import random
import statistics as st
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import registry  # noqa: E402
import stop_loss_study as sl  # noqa: E402

S_CSV = ROOT / "research/shadow_oct2.csv"
S_LAST = "2026-10-02 02:09:17"
COST_PTS = 4.6          # realistic round trip, points (research/COSTS.md), for W and O (S carries the book's own)
LEADS = ("L1", "L2", "L3", "L4", "L5", "L6", "L7", "L8")
E_LEADS = ("E1", "E2", "E3")
E_MIN_BUYS = 400
E_MAX_READ_S = 10.0     # AMENDED OCT 19: a holder snapshot read later than this after the buy point is missing
E_MIN_FOUND_PCT = 50.0  # AMENDED OCT 19 again: funders found for less of the top 10's holding: the snapshot is missing
E_MAX_EARLY_S = 60.0    # AMENDED OCT 20: a snapshot read more than this BEFORE the replay's buy describes another moment
E_MIN_COUNTING = 800    # AMENDED OCT 20 (three times): E reads only with this many snapshots that count
                        # (200, 600, then 800: research/power_study.py and the fourth review)
TM_MIN_BUYS = 1200      # AMENDED OCT 20: T and M read only with this many buys in their window (400 before)
TM1_SWITCH = "2026-10-30 00:00:00"   # AMENDED NOV 9 (TM-1): chain-found triggers from here, reported split only
E_MIN_VERSION = 3       # AMENDED OCT 20 (fourth review): only snapshots of this method (ent_v, memebot ENT_VERSION) count
VERDICT_FILE = "entities_verdict.json"
T_LEADS = ("T1", "T2")
T_AFTER = "2026-10-16 22:18:24"     # the last trigger in F's export (research/shadow_oct16.csv)
T1_MAX_BUYERS, T2_MIN_AVG_BUY = 123.0, 0.544
WINDOW_END_S = 8 * 3600.0   # F stops this long before the export's newest trigger: the 2 h buy wait + the 6 h settle
MAX_UNRESOLVED = 0.05       # over this share of F's window unresolved: not read


def num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


# ---- the sets --------------------------------------------------------------------------------------------------------

def stamp_ts(s: str) -> float:
    return datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp()


def buy_ts(r: dict) -> float | None:
    """The rule's buy: buy_time_utc (exported from Oct 16), else the trigger + minutes_to_buy, else None."""
    if r.get("buy_time_utc"):
        return stamp_ts(r["buy_time_utc"])
    m = num(r.get("minutes_to_buy"))
    return None if m is None else stamp_ts(r["time_utc"]) + m * 60


def window(path: Path, after: str | None, until_end: bool, skip_mints: set | None):
    """The export's rows in the window: trigger after `after`, mint not in `skip_mints`, and with `until_end` up to
    WINDOW_END_S before the export's newest trigger."""
    rows = list(csv.DictReader(open(path, encoding="utf-8-sig")))
    until = max(stamp_ts(r["time_utc"]) for r in rows) - WINDOW_END_S if until_end and rows else None
    return [r for r in rows if not (after and r["time_utc"] <= after) and not (skip_mints and r["mint"] in skip_mints)
            and not (until is not None and stamp_ts(r["time_utc"]) > until)]


def shadow_rows(path: Path, after: str | None = None, until_end: bool = False, skip_mints: set | None = None,
                counts: dict | None = None) -> list[dict]:
    """Closed buys the rule made, one per row: {ng, ret (points, after the book's costs), ret_h (the same under the
    bot's exits where scored), bh (the buy's UTC hour), feats}. `counts` gets the window's unresolved rule buys."""
    out, unresolved, n = [], 0, 0
    for r in window(path, after, until_end, skip_mints):
        if r.get("bought_by_rule") == "False":
            continue                       # the rule never bought it
        n += 1
        if r.get("bought_by_rule") != "True" or r.get("closed") != "True" or num(r.get("ret_pct")) is None:
            unresolved += 1                # no result yet, or not yet known whether the rule bought it
            continue
        feats = {k: v for k, v in r.items() if not k.startswith("variant")}
        b = buy_ts(r)
        ret = num(r["ret_pct"])
        h = num(r.get("policy_ret_pct"))
        out.append({"ng": r["graduated"] != "True", "ret": ret, "ret_h": ret if h is None else h, "f": feats,
                    "t": r["time_utc"], "bh": None if b is None else int(b // 3600 % 24), "mint": r["mint"]})
    if counts is not None:
        counts.update(window=n, unresolved=unresolved)
    return out


def watch_rows() -> list[dict]:
    """W: the live watches' buys with the bot's climb features, result after a realistic round trip."""
    trades = sl.watches()
    rep = [json.loads(x) for x in open(ROOT / "data/nongrad/replay.jsonl")]
    by_fill = {(r["fill_ts"], r["fill"]): r for r in rep if r.get("why") == "bought" and r.get("fill_ts")}
    out = []
    for t in trades:
        r = by_fill.get((t["fill_t"], t["entry"]))
        if r is None:
            continue
        d = json.loads((Path(r["watch"]) / "coins" / f"{r['mint']}.json").read_text())
        climb = d.get("climb") or {}
        f = {k: climb.get(k) for k in ("climb_seen", "climb_top1_pct", "climb_start_sol", "climb_avg_buy",
                                        "climb_buyers", "climb_bundle", "climb_s", "climb_sell_pct")}
        f["hour"] = int(t["fill_t"] // 3600 % 24)
        out.append({"ng": not t["grad"], "ret": t["ret"] * 100 - COST_PTS, "f": f, "sym": t["sym"], "bh": f["hour"]})
    return out


def october_rows() -> list[dict]:
    """O: October graduates the rule buys, with their climbs (graduates only: the cost side of a skip)."""
    import skip_oct_study as so

    out = []
    for c, r in so.bought():
        p = so.OUT / f"{c.mint}.json"
        if not p.exists():
            continue
        climb = json.loads(p.read_text()).get("climb") or {}
        if not climb.get("climb_seen"):
            continue
        out.append({"ng": False, "ret": (r["ret"] - 1) * 100 - COST_PTS, "f": climb})
    return out


# ---- the leads ---------------------------------------------------------------------------------------------------------

def third_cut(rows, key):
    vals = sorted(v for v in (num(r["f"].get(key)) for r in rows) if v is not None)
    return vals[int(len(vals) * 2 / 3)] if len(vals) >= 6 else None


def lead_flag(name: str, rows: list[dict]):
    """(feature, description, flag(row) -> True/False/None) for a lead on a set; cuts from the set's own values."""
    if name == "L1":
        return "tape_top1_share >= 0.08", lambda r: _ge(r, "tape_top1_share", 0.08)
    if name == "L2":
        cut = third_cut(rows, "tape_sell_share")
        return f"tape_sell_share >= {cut} (top third)", lambda r: _ge(r, "tape_sell_share", cut)
    if name == "L3":
        cut = third_cut(rows, "holders_top1_pct")
        return f"holders_top1_pct >= {cut} (top third)", lambda r: _ge(r, "holders_top1_pct", cut)
    if name == "L4":
        return "buy hour 00-05 UTC", lambda r: None if buy_hour(r) is None else buy_hour(r) < 6
    if name == "L5":
        return "climb_top1_pct >= 40", lambda r: _ge(r, "climb_top1_pct", 40, climb=True)
    if name == "L6":
        return "climb_start_sol >= 20", lambda r: _ge(r, "climb_start_sol", 20, climb=True)
    if name == "L7":
        return "climb_avg_buy < 0.3", lambda r: (None if _climb_missing(r, "climb_avg_buy")
                                                 else num(r["f"]["climb_avg_buy"]) < 0.3)
    if name == "L8":
        cut = third_cut([r for r in rows if not _climb_missing(r, "climb_buyers")], "climb_buyers")
        return f"climb_buyers >= {cut} (top third)", lambda r: _ge(r, "climb_buyers", cut, climb=True)
    if name in ("E1", "E2", "E3"):   # AMENDED OCT 19 twice: only snapshots that count, for the cuts and the flags
        desc, flag = _e_flag(name, [r for r in rows if e_counts(r)])
        return desc, lambda r: flag(r) if e_counts(r) else None
    if name == "T1":
        return f"tape_buyers <= {T1_MAX_BUYERS:g}", lambda r: (None if num(r["f"].get("tape_buyers")) is None
                                                             else num(r["f"]["tape_buyers"]) <= T1_MAX_BUYERS)
    if name == "T2":
        return f"tape_avg_buy_sol >= {T2_MIN_AVG_BUY:g}", lambda r: (
            None if num(r["f"].get("tape_avg_buy_sol")) is None else num(r["f"]["tape_avg_buy_sol"]) >= T2_MIN_AVG_BUY)
    raise KeyError(name)


def e_counts(r) -> bool:
    """E's snapshot counts (AMENDED OCT 19 again): timed, read within E_MAX_READ_S of the bot's buy decision and of the
    rule's buy in the replay, and funders found for E_MIN_FOUND_PCT+ of the top 10's holding."""
    f = r["f"]
    if (num(f.get("ent_v")) or 0) < E_MIN_VERSION:   # an earlier method's coverage: not E's measure (fourth review)
        return False
    dec, seen, found, b = num(f.get("ent_decided_at")), num(f.get("ent_seen_s")), num(f.get("ent_found_pct")), buy_ts(f)
    return (None not in (dec, seen, found, b) and seen <= E_MAX_READ_S and dec + seen <= b + E_MAX_READ_S
            and dec + seen >= b - E_MAX_EARLY_S and found >= E_MIN_FOUND_PCT)


def _e_flag(name: str, rows: list[dict]):
    if name in ("E1", "E2"):
        key = "ent_largest_pct" if name == "E1" else "ent_linked_pct"
        cut = third_cut(rows, key)
        if cut is not None and cut <= 0:
            return f"{key} > 0 (the top-third cut is 0)", lambda r: None if num(r["f"].get(key)) is None \
                else num(r["f"][key]) > 0
        return f"{key} >= {cut} (top third)", lambda r: _ge(r, key, cut)
    if name == "E3":
        return "ent_creator_linked_pct > 0", lambda r: (None if num(r["f"].get("ent_creator_linked_pct")) is None
                                                      else num(r["f"]["ent_creator_linked_pct"]) > 0)
    raise KeyError(name)


def buy_hour(r):
    """The buy's UTC hour (Oct 16), else the trigger's (a set without buy times)."""
    return r["bh"] if r.get("bh") is not None else num(r["f"].get("hour"))


def _climb_missing(r, key):
    seen = r["f"].get("climb_seen")
    return seen in (False, "False", None, "") or num(r["f"].get(key)) is None


def _ge(r, key, cut, climb=False):
    if cut is None or (climb and _climb_missing(r, key)):
        return None
    v = num(r["f"].get(key))
    return None if v is None else v >= cut


# ---- statistics --------------------------------------------------------------------------------------------------------

def fisher_greater(a, b, c, d):
    """One-sided Fisher p that the flagged group (a never-graduates of a+b) has the higher share (c of c+d the rest)."""
    n1, k, n = a + b, a + c, a + b + c + d
    total = math.comb(n, k)
    return sum(math.comb(n1, x) * math.comb(n - n1, k - x) for x in range(a, min(n1, k) + 1)) / total


def skip_value(rows, flags, key="ret"):
    """Points a trade over ALL `rows` if the flagged ones are skipped (a row without the feature: flag False)."""
    return -sum(r[key] for r, f in zip(rows, flags) if f) / len(rows)


def boot_ci(rows, flags, n=4000, seed=7, key="ret"):
    rng = random.Random(seed)
    pairs = list(zip(rows, flags))
    vals = sorted(skip_value(*zip(*[rng.choice(pairs) for _ in pairs]), key=key) for _ in range(n))
    return vals[int(0.05 * n)], vals[int(0.95 * n)]


def auc(pos, neg):
    """P(a never-graduate's value > a graduate's), ties half."""
    if not pos or not neg:
        return None
    s = 0.0
    for p in pos:
        for q in neg:
            s += 1.0 if p > q else 0.5 if p == q else 0.0
    return s / (len(pos) * len(neg))


def tm1_split(rows: list[dict], flags: list, label: str) -> list[str]:
    """TM-1 (Nov 9), REPORTED ONLY: a call's flagged and kept buys by the tape's source and the trigger's era."""
    groups: dict[str, list] = {}
    for r, f in zip(rows, flags):
        era = "board-era triggers" if r["t"] < TM1_SWITCH else "chain-era triggers"
        for key in (f"tape from {r['f'].get('tape_src') or 'nowhere'}", era):
            groups.setdefault(key, []).append((r, f))

    def ng(xs):
        return f"{sum(r['ng'] for r in xs)}/{len(xs)}"

    def mean(xs):
        return f"{st.mean(r['ret'] for r in xs):+.1f}%" if xs else "-"

    out = [f"     TM-1, reported only ({label}; the call above is on all {len(rows)} buys):"]
    for key in sorted(groups):
        fl = [r for r, f in groups[key] if f]
        kept = [r for r, f in groups[key] if f is not None and not f]
        out.append(f"       {key}: {len(groups[key])} buys; flagged {len(fl)} never graduated {ng(fl)}, kept "
                   f"{ng(kept)}; a buy flagged {mean(fl)}, kept {mean(kept)}")
    return out


def read_lead(name, rows, label, hybrid=False):
    """Fisher on the buys that have the feature; the skip value and its interval over ALL buys (Oct 16)."""
    desc, flag = lead_flag(name, rows)
    flags = [flag(r) for r in rows]
    use = [(r, f) for r, f in zip(rows, flags) if f is not None]
    if len(use) < 10:
        return None
    a = sum(r["ng"] and f for r, f in use)
    b = sum((not r["ng"]) and f for r, f in use)
    c = sum(r["ng"] and not f for r, f in use)
    d = sum((not r["ng"]) and not f for r, f in use)
    p = fisher_greater(a, b, c, d)
    skip = [bool(f) for f in flags]           # missing feature: not flagged, so not skipped
    v = skip_value(rows, skip)
    lo, hi = boot_ci(rows, skip)
    fl = [r["ret"] for r, f in use if f]
    print(f"  {name} {label:2s} {desc:38s} flagged {a + b:3d} of {len(use):3d} with it ({len(rows)} buys): never"
          f" graduated {a}/{a + b} ({a / max(1, a + b):.0%}) vs {c}/{c + d} ({c / max(1, c + d):.0%})  Fisher p {p:.3f}"
          f"  flagged avg {st.mean(fl) if fl else float('nan'):+.1f}  skip value {v:+.1f} [{lo:+.1f}, {hi:+.1f}]")
    if hybrid:
        hv = skip_value(rows, skip, key="ret_h")
        hlo, hhi = boot_ci(rows, skip, key="ret_h")
        print(f"       reported only, under the bot's exits (the hybrid where scored): skip value {hv:+.1f}"
              f" [{hlo:+.1f}, {hhi:+.1f}]")
    return {"p": p, "v": v, "lo": lo, "hi": hi, "n": len(use), "a": a, "b": b}


def exploratory(rows, label, min_ng=8, shuffles=4000, seed=11):
    rng = random.Random(seed)
    skip = {"frac", "minutes_to_graduation", "tick_ret_pct", "ret_pct", "creator", "mint", "symbol", "time_utc"}
    keys = [k for k in rows[0]["f"] if k not in skip]
    res = []
    for k in keys:
        pts = [(num(r["f"].get(k)), r["ng"]) for r in rows]
        pts = [(x, y) for x, y in pts if x is not None]
        if sum(y for _, y in pts) < min_ng or len({x for x, _ in pts}) < 3:
            continue
        xs, ys = [x for x, _ in pts], [y for _, y in pts]
        a0 = auc([x for x, y in pts if y], [x for x, y in pts if not y])
        dev = abs(a0 - 0.5)
        hits = 0
        for _ in range(shuffles):
            sh = ys[:]
            rng.shuffle(sh)
            if abs(auc([x for x, y in zip(xs, sh) if y], [x for x, y in zip(xs, sh) if not y]) - 0.5) >= dev - 1e-12:
                hits += 1
        res.append((k, a0, (hits + 1) / (shuffles + 1), len(pts), sum(ys)))
    res.sort(key=lambda x: x[2])
    m = len(res)
    print(f"\n== exploratory, {label}: {m} features with {min_ng}+ never-graduates covered (AUC > 0.5: higher values"
          f" go with never graduating; BH q 0.10)")
    passed = []
    for i, (k, a0, p, n, npos) in enumerate(res, 1):
        bh = p <= 0.10 * i / m
        passed.append(bh)
        print(f"  {k:26s} AUC {a0:.2f}  perm p {p:.3f}  n {n} ({npos} never)  {'BH: survives' if bh else ''}")
    keep = [res[i][0] for i in range(m) if any(passed[i:])] if any(passed) else []
    return keep


V90 = "variant: buy at 90%"


V90_GRAD = "variant graduated: buy at 90%"


def rule_side(r: dict):
    """The rule on this trigger: its result, 0.0 if it never bought, None while unresolved."""
    if r.get("bought_by_rule") == "False":
        return 0.0
    if r.get("bought_by_rule") == "True" and r.get("closed") == "True":
        return num(r.get("ret_pct"))
    return None


def variant_side(r: dict):
    """The 90% variant on this trigger: its result, 0.0 for a confirmed "no trade", None while unresolved."""
    v = r.get(V90)
    return 0.0 if v == "no trade" else num(v)


def variant_vs_rule(path: Path, after: str | None, label: str, until_end: bool = False, skip_mints: set | None = None,
                    n=4000, seed=5) -> str | None:
    """V90: the 90% variant's daily total against the rule's on the same settled triggers (Oct 16: a trigger counts only
    when both sides are settled), with a day-block bootstrap of the mean difference. Returns the call on F."""
    from collections import defaultdict

    days = defaultdict(lambda: [0.0, 0.0, 0, 0, 0, 0, 0])   # rule sum, var sum, rule n, var n, rule ng, var ng, known
    rows = window(path, after, until_end, skip_mints)
    left = 0
    for r in rows:
        a, b = rule_side(r), variant_side(r)
        if a is None or b is None:
            left += 1
            continue
        d = days[r["time_utc"][:10]]
        d[0] += a
        d[1] += b
        if r.get("bought_by_rule") == "True":
            d[2] += 1
            d[4] += r["graduated"] != "True"
        if r.get(V90) != "no trade":
            d[3] += 1
            g = r.get(V90_GRAD)
            if g in ("True", "False"):
                d[5] += g == "False"
                d[6] += 1
    print(f"  V90 {label}: {len(rows) - left} triggers with both sides settled, {left} left out (either unresolved)")
    if label == "F" and rows and left / len(rows) > MAX_UNRESOLVED:
        print(f"  V90 F: NOT READ, {left} of {len(rows)} triggers unresolved (over {MAX_UNRESOLVED:.0%}): export again later")
        return "not read"
    keys = sorted(days)
    if len(keys) < 3:
        print(f"  V90 {label}: fewer than 3 days")
        return None
    diffs = [days[k][1] - days[k][0] for k in keys]
    rng = random.Random(seed)
    boot = sorted(st.mean(rng.choice(diffs) for _ in diffs) for _ in range(n))
    lo, hi = boot[int(0.05 * n)], boot[int(0.95 * n)]
    rn, vn = sum(days[k][2] for k in keys), sum(days[k][3] for k in keys)
    rs, vs = sum(days[k][0] for k in keys), sum(days[k][1] for k in keys)
    known = sum(days[k][6] for k in keys)
    vng = (f"{sum(days[k][5] for k in keys) / known:.0%} of the {known} with the variant's own record" if known
           else "n/a (the variant's own record starts Oct 16)")
    call = "WORTH A PAPER SWITCH" if lo > 0 else "no: keep 85%"
    print(f"  V90 {label}: {len(keys)} days; rule {rn} buys avg {rs / max(1, rn):+.1f} sum {rs:+.0f}, never graduated"
          f" {sum(days[k][4] for k in keys) / max(1, rn):.0%}; buy at 90% {vn} buys avg {vs / max(1, vn):+.1f} sum"
          f" {vs:+.0f}, never graduated while held {vng}; daily difference"
          f" {st.mean(diffs):+.0f} points [{lo:+.0f}, {hi:+.0f}]" + ("" if label != "F" else f"  -> {call}"))
    return call


def decomposition(rows, label):
    n = len(rows)
    if not n:
        print(f"  {label}: no buys")
        return
    ng = [r for r in rows if r["ng"]]
    gr = [r for r in rows if not r["ng"]]
    m = lambda xs: st.mean(xs) if xs else float("nan")  # noqa: E731
    print(f"  {label}: {n} buys, {len(ng)} never graduated ({len(ng) / n:.0%}), avg {m([r['ret'] for r in rows]):+.1f}"
          f" a trade after costs; never-graduates avg {m([r['ret'] for r in ng]):+.1f}, graduates"
          f" {m([r['ret'] for r in gr]):+.1f}; a perfect never-graduate filter would add"
          f" {-sum(r['ret'] for r in ng) / n:+.1f} points a trade")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fresh", help="a newer `memebot export-shadow` CSV: the out-of-sample test F")
    ap.add_argument("--entities", help="an export with the wallet-cluster recording: the test E (Ideas #320)")
    ap.add_argument("--config", help="the bot's config.yaml (where the verdict record lives; default: the repo's)")
    args = ap.parse_args()
    if args.entities:
        export = Path(args.entities)
        record = verdict_record(args.config)
        if record is None:
            return
        try:   # one reading at a time, on a record that reads cleanly (fourth review, Oct 20)
            with registry.lock(record):
                registry.read(record)
                run_e(export, record)
                run_t(export, record)
                run_m(export, record)
        except registry.RegistryError as exc:
            print(f"NOT READ: {exc}")
        return
    if not (ROOT / "data/nongrad/replay.jsonl").exists():
        # the screen's sets W and O live in data/, which only the research machine has (the home PC: F alone)
        print("The screen's data (W, O) isn't on this PC: it ran Oct 11 and Oct 16 (RESULTS above). F only.")
        if args.fresh:
            run_f(Path(args.fresh))
        return
    S = shadow_rows(S_CSV)
    W = watch_rows()
    O = october_rows()
    print("== what the never-graduates cost")
    decomposition(S, "S")
    decomposition(W, "W")
    print(f"  O: {len(O)} graduates with climbs, avg {st.mean(r['ret'] for r in O):+.1f} a trade after costs")
    print("\n== pre-registered leads (screen: Fisher p < 0.05 and skip value > 0 on every set read)")
    sets = {"L1": [("S", S)], "L2": [("S", S)], "L3": [("S", S)], "L4": [("S", S), ("W", W)],
            "L5": [("W", W)], "L6": [("W", W)], "L7": [("W", W)], "L8": [("W", W)]}
    verdict = {}
    for name in LEADS:
        reads = [read_lead(name, rows, lab) for lab, rows in sets[name]]
        if name in ("L5", "L6", "L7", "L8"):
            desc, flag = lead_flag(name, O)
            fl = [r["ret"] for r in O if flag(r)]
            rest = [r["ret"] for r in O if flag(r) is False]
            if fl and rest:
                print(f"     O  cost side on graduates: flagged {len(fl)} avg {st.mean(fl):+.1f} vs rest {len(rest)}"
                      f" avg {st.mean(rest):+.1f} (skipping them gives up {sum(fl) / (len(fl) + len(rest)):+.1f}"
                      f" points a graduate)")
        ok = [x for x in reads if x]
        verdict[name] = bool(ok) and all(x["p"] < 0.05 and x["v"] > 0 for x in ok)
    print("  screen passed: " + (", ".join(k for k, v in verdict.items() if v) or "none"))
    exploratory(S, "S")
    print("\n== V90 (the lead from S's variant table; S is where it was found)")
    variant_vs_rule(S_CSV, None, "S")
    if args.fresh:
        run_f(Path(args.fresh))


def preflight(names, rows) -> str | None:
    """Why a test can't be read (a lead with fewer than 10 buys carrying its feature), checked before any result is
    printed (third review, Oct 20: a lead read and shown, then a later one missing, left nothing recorded)."""
    for name in names:
        _, flag = lead_flag(name, rows)
        if sum(flag(r) is not None for r in rows) < 10:
            return f"{name} has fewer than 10 buys with its feature"
    return None


def run_e(path: Path, record: Path | None = None) -> dict:
    """E, read once (PRE-REGISTERED OCT 16 and its amendments in the docstring). Returns {lead: call} (the recorded
    first verdict, once there is one) or {"E": why not read}."""
    first = recorded(record, "E")
    rows = list(csv.DictReader(open(path, encoding="utf-8-sig")))
    started = sorted(r["time_utc"] for r in rows if (num(r.get("ent_v")) or 0) >= E_MIN_VERSION)
    untimed = sum(1 for r in rows if r.get("ent_traced") not in (None, "") and (num(r.get("ent_v")) or 0) < E_MIN_VERSION)
    if not started:
        print(f"E: the export has no wallet-cluster recording of method {E_MIN_VERSION} yet (from the Oct 20 fourth-"
              f"review version)" + (f"; {untimed} earlier recordings are kept out of the test" if untimed else ""))
        return first["calls"] if first else {"E": "no recording"}
    after = datetime.fromtimestamp(stamp_ts(started[0]) - 1, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    counts: dict = {}
    E = shadow_rows(path, after=after, until_end=True, counts=counts)
    print(f"== E: wallet clusters at the buy, triggers from {started[0]} UTC (the first of method {E_MIN_VERSION}) to "
          f"{WINDOW_END_S / 3600:g} h before the newest; {counts['window']} rule buys, {counts['unresolved']} unresolved, "
          f"{sum(1 for r in E if num(r['f'].get('ent_decided_at')) is not None)} with a timed snapshot, "
          f"{sum(1 for r in E if e_counts(r))} that count (timely and traced); {untimed} recordings of earlier methods, "
          f"kept out")
    if counts["window"] and counts["unresolved"] / counts["window"] > MAX_UNRESOLVED:
        print(f"  E: NOT READ, over {MAX_UNRESOLVED:.0%} unresolved: export again once the replays have caught up")
        return first["calls"] if first else {"E": "not read"}
    if len(E) < E_MIN_BUYS:
        print(f"  E: NOT READ YET, {len(E)} of {E_MIN_BUYS} buys: export again later")
        return first["calls"] if first else {"E": "not enough"}
    counting = sum(1 for r in E if e_counts(r))
    if counting < E_MIN_COUNTING:
        print(f"  E: NOT READ YET, {counting} of {E_MIN_COUNTING} snapshots that count: export again later")
        return first["calls"] if first else {"E": "not enough snapshots"}
    if (why := preflight(E_LEADS, E)):
        print(f"  E: not read yet ({why})")
        return first["calls"] if first else {"E": "not enough rows with the feature"}
    decomposition(E, "E")
    calls = {}
    for name in E_LEADS:
        x = read_lead(name, E, "E", hybrid=True)
        calls[name] = ("ADOPT AS A SHADOW SKIP" if x["p"] < 0.05 / len(E_LEADS) and x["lo"] > 0
                       else "plausible, keep measuring" if x["p"] < 0.05 and x["v"] > 0 else "no")
        print(f"     -> {calls[name]}" + (" (after the verdict: reported only)" if first else ""))
    return keep(record, "E", first, calls, E, path)


def run_t(path: Path, record: Path | None = None) -> dict:
    """T, read once (PRE-REGISTERED OCT 19 in the docstring), on E's export but on its own first read."""
    first = recorded(record, "T")
    counts: dict = {}
    T = shadow_rows(path, after=T_AFTER, until_end=True, counts=counts)
    print(f"\n== T: a thin crowd on the trigger's tape, triggers after {T_AFTER} UTC; {counts['window']} rule buys, "
          f"{counts['unresolved']} unresolved")
    if counts["window"] and counts["unresolved"] / counts["window"] > MAX_UNRESOLVED:
        print(f"  T: NOT READ, over {MAX_UNRESOLVED:.0%} unresolved: export again once the replays have caught up")
        return first["calls"] if first else {"T": "not read"}
    if len(T) < TM_MIN_BUYS:
        print(f"  T: NOT READ YET, {len(T)} of {TM_MIN_BUYS} buys: export again later")
        return first["calls"] if first else {"T": "not enough"}
    if (why := preflight(T_LEADS, T)):
        print(f"  T: not read yet ({why})")
        return first["calls"] if first else {"T": "not enough rows with the feature"}
    decomposition(T, "T")
    calls = {}
    for name in T_LEADS:
        x = read_lead(name, T, "T", hybrid=True)
        calls[name] = ("ADOPT AS A SHADOW SKIP" if x["p"] < 0.05 / len(T_LEADS) and x["lo"] > 0
                       else "plausible, keep measuring" if x["p"] < 0.05 and x["v"] > 0 else "no")
        print(f"     -> {calls[name]}" + (" (after the verdict: reported only)" if first else ""))
        _, flag = lead_flag(name, T)
        print("\n".join(tm1_split(T, [flag(r) for r in T], name)))
    return keep(record, "T", first, calls, T, path)


def run_m(path: Path, record: Path | None = None) -> dict:
    """M, read once (PRE-REGISTERED OCT 20 in the docstring), on T's window of the export."""
    import ngrad_model

    first = recorded(record, "M")
    model = ngrad_model.load()
    counts: dict = {}
    M = shadow_rows(path, after=T_AFTER, until_end=True, counts=counts)
    print(f"\n== M: the frozen model's riskiest fifth (cut {model['cut']:.4f}), triggers after {T_AFTER} UTC; "
          f"{counts['window']} rule buys, {counts['unresolved']} unresolved")
    if counts["window"] and counts["unresolved"] / counts["window"] > MAX_UNRESOLVED:
        print(f"  M: NOT READ, over {MAX_UNRESOLVED:.0%} unresolved: export again once the replays have caught up")
        return first["calls"] if first else {"M": "not read"}
    if len(M) < TM_MIN_BUYS:
        print(f"  M: NOT READ YET, {len(M)} of {TM_MIN_BUYS} buys: export again later")
        return first["calls"] if first else {"M": "not enough"}

    seen = [as_of_buy(r["f"]) for r in M]   # AMENDED OCT 20: a group observed after the replay's buy is missing
    late, unstamped = sum(1 for _, n, _ in seen if n), sum(1 for _, _, s_ in seen if not s_)
    print(f"  {late} buys had a feature group observed after the replay's buy (read as missing); {unstamped} were "
          f"recorded before observation times existed (read as recorded)")

    def val(f, k):
        return num(f.get(k)) if f.get(k) not in ("True", "False") else float(f[k] == "True")
    flags = [ngrad_model.risk(model, [val(f, k) for k in model["features"]]) >= model["cut"] for f, _, _ in seen]
    missing = sum(all(val(f, k) is None for k in model["features"] if k.startswith("tape_")) for f, _, _ in seen)
    a = sum(r["ng"] and f for r, f in zip(M, flags))
    b = sum((not r["ng"]) and f for r, f in zip(M, flags))
    c = sum(r["ng"] and not f for r, f in zip(M, flags))
    d = sum((not r["ng"]) and not f for r, f in zip(M, flags))
    if a + b < 10 or c + d < 10:
        print(f"  M: {a + b} flagged of {len(M)}: too few on one side, not read yet")
        return first["calls"] if first else {"M": "too few flagged"}
    p = fisher_greater(a, b, c, d)
    diff, lo, hi = kept_minus_flagged(M, flags)
    hdiff, hlo, hhi = kept_minus_flagged(M, flags, key="ret_h")
    v = skip_value(M, flags)
    rnd = -sum(1 for f in flags if f) / len(M) * st.mean(r["ret"] for r in M)
    print(f"  M1 flagged {a + b} of {len(M)} ({(a + b) / len(M):.0%}; {missing} without the trigger's tape): never "
          f"graduated {a}/{a + b} ({a / (a + b):.0%}) vs {c}/{c + d} ({c / (c + d):.0%})  Fisher p {p:.3f}")
    print(f"     PRIMARY kept minus flagged {diff:+.1f}% a buy [{lo:+.1f}, {hi:+.1f}]; reported: skip value {v:+.1f} vs a "
          f"random share's {rnd:+.1f}; under the bot's exits kept minus flagged {hdiff:+.1f} [{hlo:+.1f}, {hhi:+.1f}]")
    call = ("ADOPT AS A SHADOW SKIP" if lo > 0 and p < 0.05 else
            "plausible, keep measuring" if diff > 0 and p < 0.05 else "no")
    print(f"     -> {call}" + (" (after the verdict: reported only)" if first else ""))
    print("\n".join(tm1_split(M, flags, "M1")))
    return keep(record, "M", first, {"M1": call}, M, path)


# AMENDED OCT 20 (fourth review): the feature groups recorded after the trigger, each with when it was observed; for M a
# group observed after the replay's buy is missing (its trees route a missing value the way they learned)
M_OBSERVED = (("holders_", "holders_obs_at"), ("climb_", "climb_obs_at"), ("crowd_", "crowd_obs_at"),
              ("farm_share", "crowd_obs_at"), ("held_buy_level_s", "held_obs_at"))


def as_of_buy(f: dict) -> tuple[dict, int, bool]:
    """(the features with every group observed after the replay's buy blanked, how many groups were, whether any
    group carried its observation time)."""
    b = buy_ts(f)
    out, late, stamped = dict(f), 0, False
    for prefix, stamp in M_OBSERVED:
        obs = num(f.get(stamp))
        if obs is None:
            continue
        stamped = True
        if b is not None and obs > b:
            late += 1
            for k in out:
                if k.startswith(prefix) and k != stamp:
                    out[k] = None
    return out, late, stamped


def kept_minus_flagged(rows, flags, key="ret", n=4000, seed=7):
    """Mean result of the kept buys minus the flagged ones', and its bootstrap 90% interval (buys resampled)."""
    def d(pairs):
        k = [r[key] for r, f in pairs if not f]
        g = [r[key] for r, f in pairs if f]
        return (st.mean(k) - st.mean(g)) if k and g else None
    pairs = list(zip(rows, flags))
    rng = random.Random(seed)
    vals = sorted(x for x in (d([rng.choice(pairs) for _ in pairs]) for _ in range(n)) if x is not None)
    return d(pairs), vals[int(0.05 * len(vals))], vals[int(0.95 * len(vals)) - 1]


def recorded(record: Path | None, test: str) -> dict | None:
    """`test`'s first decisive verdict from the record (read once, Oct 19), printed first."""
    first = registry.first(record, test)
    if first:
        print(f"THE {test} VERDICT (first decisive read, {first['run_utc']}, triggers {first['window'][0]} to "
              f"{first['window'][1]}, {first['buys']} buys, export {first['export_sha256'][:16]}): {first['calls']}")
        print("The numbers below are after the verdict: reported only.")
    return first


def keep(record: Path | None, test: str, first: dict | None, calls: dict, rows: list[dict], export: Path) -> dict:
    """Write `test`'s first decisive verdict with what it was read on; return the verdict that stands."""
    if first:
        return first["calls"]
    if record is not None:
        srcs: dict[str, int] = {}
        for r in rows:
            k = r["f"].get("policy_src") or "not scored under the bot's exits"
            srcs[k] = srcs.get(k, 0) + 1
        registry.save(record, test, {
            "calls": calls, "window": [min(r["t"] for r in rows), max(r["t"] for r in rows)], "buys": len(rows),
            "export": str(export), "export_sha256": hashlib.sha256(export.read_bytes()).hexdigest(),
            "result": "ret_pct (the fixed sale, the registered result)", "reported_hybrid_sources": srcs,
            "run_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")})
        print(f"  {test}'s verdict written to {record}: later runs repeat it")
    return calls


def verdict_record(config: str | None) -> Path | None:
    """Where E's, T's and M's verdicts live: next to the journal of the bot's config (as the other studies keep
    theirs). None when the config can't be read: the tests then aren't read at all (third review, Oct 20: a fallback
    next to the export meant a fresh record wherever the export happened to be)."""
    try:   # fourth review, Oct 20: the config must exist (load_config falls back to the defaults without one)
        cfg = registry.config_file(config, ROOT / "config.yaml")
        from memebot.config import load_config
        return Path(load_config(str(cfg)).storage.db_path).resolve().parent / VERDICT_FILE
    except Exception as exc:
        print(f"can't use the config ({exc}): the verdict record's place is unknown, so nothing is read")
        return None


def run_f(path: Path) -> dict:
    """F, read once (the window and the rules in the docstring's ADDED OCT 16). Returns {lead: call, "V90": call}."""
    s_mints = {r["mint"] for r in csv.DictReader(open(S_CSV, encoding="utf-8-sig"))} if S_CSV.exists() else set()
    counts: dict = {}
    F = shadow_rows(path, after=S_LAST, until_end=True, skip_mints=s_mints, counts=counts)
    print(f"\n== F: the fresh export, triggers after {S_LAST} UTC to {WINDOW_END_S / 3600:g} h before its newest; "
          f"{counts['window']} rule buys in the window, {counts['unresolved']} unresolved")
    if counts["window"] and counts["unresolved"] / counts["window"] > MAX_UNRESOLVED:
        print(f"  F: NOT READ, over {MAX_UNRESOLVED:.0%} unresolved: export again once the replays have caught up")
        return {"F": "not read"}
    decomposition(F, "F")
    calls = {}
    for name in LEADS:
        x = read_lead(name, F, "F", hybrid=True)
        if not x:
            print(f"  {name} F  not enough rows with the feature")
            calls[name] = "no"
            continue
        calls[name] = ("ADOPT AS A SHADOW SKIP" if x["p"] < 0.05 / len(LEADS) and x["lo"] > 0
                       else "plausible, keep measuring" if x["p"] < 0.05 and x["v"] > 0 else "no")
        print(f"     -> {calls[name]}")
    calls["V90"] = variant_vs_rule(path, S_LAST, "F", until_end=True, skip_mints=s_mints)
    return calls


if __name__ == "__main__":
    main()
