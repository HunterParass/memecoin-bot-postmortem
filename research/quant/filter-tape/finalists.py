"""filter-tape's finalists (the quant round, Ideas #404): today's rule with some of its eligible buys skipped, from
the coin's own curve trading before the buy. Frozen: every threshold below is a number written here, chosen on the
discovery days only; nothing is fitted at exam time.

FINALISTS = {"name": fn}; fn(lab, day) returns the day's trades as the rule makes them (its own `ret`, at the
audited costs, from the outcomes the lab joins: the filter never changes a trade, only drops it), minus the buys the
filter skips. A filter only drops buys, so it never holds more at once than the rule's own outcomes do (on
discovery those reach 8 at once, the shadow book's count, not the bot's 2; the finalists 8 and 6).

At the decision (qlab's `decision_ts`: the bot's look, or the priced entry less 2 s if earlier) the features read
only curve trades with ts <= decision - 1 (the seconds the look sees) and the coin's trigger columns
(tape_features.coin_features).
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import tape_features as F  # noqa: E402

# A skip rule: a list of OR-groups; a buy is skipped when every condition of any group holds. A condition is
# (feature, '>' or '<', number). A missing feature (NaN) never skips.
#
# Both finalists are one idea, "the coin's sellers have gone quiet at the look": a coin at 85%+ with no sell in the
# seconds before the bot's look graduates less often (discovery: 75% against 87%; the graduation AUC of the time
# since the last sell is 0.42, every week under 0.5, beyond the 76-feature shuffle's 99th percentile). A coin whose
# visible window holds no trade at all (NaN features: the decision before its data) is never skipped.
#   tape_quiet_10s: no sell trade in the 10 s before the decision (ts in [D-10, D-1]); a round window, no tuning.
#   tape_quiet_5s:  no sell in the 5 s before it (time since the last sell > 4 s), the threshold the walk-forward
#                   chose on Aug 10-23 alone and again on every later expanding window (4, 4, 3 s).
FROZEN: dict[str, list[list[tuple[str, str, float]]]] = {
    "tape_quiet_10s": [[("nsell_10", "<", 0.5)]],
    "tape_quiet_5s": [[("nsell_5", "<", 0.5)]],
}

def skips(groups, feats: dict) -> bool:
    for conds in groups:
        ok = True
        for f, op, x in conds:
            v = feats.get(f)
            if v is None or v != v:
                ok = False
                break
            if not ((v > x) if op == ">" else (v < x)):
                ok = False
                break
        if ok:
            return True
    return False


def run(lab, day: str, groups) -> list[dict]:
    cs = lab.day_coins(day)
    sub = cs[(cs["day"] == day) & cs["eligible"]]
    if sub.empty:
        return []
    feats = F.day_features(day, sub, lab=lab)
    fmap = {r["mint"]: r for r in feats.to_dict("records")}
    out = []
    for r in sub.to_dict("records"):
        if groups and skips(groups, fmap.get(r["mint"], {})):
            continue
        rl = r.get("ret_look")      # the same trade bought 2 s after the bot's own look (qlab, Nov 15); None if unknown
        out.append({"mint": r["mint"], "day": day, "entry_ts": r["entry_ts"], "exit_ts": r["exit_ts"],
                    "ret": float(r["ret"]), "ret_look": None if rl is None or rl != rl else float(rl), "size": 1})
    return out


def _make(groups):
    return lambda lab, day: run(lab, day, groups)


FINALISTS = {name: _make(g) for name, g in FROZEN.items()}
