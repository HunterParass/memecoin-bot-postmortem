"""Every variant strat-curve ran, by set. TRIED is the honest count of variants run on discovery so far (all sets,
thresholds included; the rule's own re-pricing for validation not counted). Raise it whenever a set grows."""

from __future__ import annotations

from functools import partial as P

import scurve_entries as S
from scurve_sim import Exit

TP95 = Exit(tp=0.95)
TP95F = Exit(tp=0.95, floor=0.60)


def base() -> dict:
    V = {"rule_bot": (S.rule_bot, False), "rule_mine": (S.rule_mine, False)}
    for d in (0.05, 0.10, 0.15, 0.20):
        V[f"dip{d:g}"] = (P(S.dip, d=d), True)
    for d in (0.10, 0.20):
        V[f"dip{d:g}_tp95"] = (P(S.dip, d=d, ex=TP95), True)
    V["dip0.15_mr"] = (P(S.dip, d=0.15, floor=0.60, ex=TP95F), True)
    for n, big, win in ((3, 1.0, 10.0), (5, 1.0, 20.0), (3, 2.0, 10.0), (2, 3.0, 10.0)):
        V[f"ignite{n}x{big:g}in{win:g}"] = (P(S.ignite, n=n, big=big, win=win), True)
    for span, band in ((60.0, 0.03), (120.0, 0.05), (300.0, 0.05)):
        V[f"breakout{span:g}s{band:g}"] = (P(S.breakout, span=span, band=band), True)
    for low in (0.75, 0.65):
        V[f"wave{low:g}"] = (P(S.second_wave, low=low), True)
    V["ladder_extra"] = (P(S.ladder, steps=(0.10, 0.20), legs="extra"), True)
    V["ladder_all"] = (P(S.ladder, steps=(0.10, 0.20), legs="all"), True)
    for win, net in ((20.0, 2.0), (30.0, 4.0), (60.0, 6.0)):
        V[f"flow{win:g}s{net:g}"] = (P(S.flow85, win=win, net=net), True)
    for win, secs in ((30.0, 60.0), (30.0, 120.0), (60.0, 120.0)):
        V[f"eta{win:g}s{secs:g}"] = (P(S.eta, win=win, secs=secs), True)
    for big, drop in ((2.0, 0.05), (3.0, 0.08)):
        V[f"shock{big:g}x{drop:g}"] = (P(S.shock, big=big, drop=drop), True)
    for stop in (20.0, 30.0):
        V[f"reentry_stop{stop:g}"] = (P(S.stop_reentry, stop=stop, again=1), True)
    for d, back in ((0.10, 0.03), (0.15, 0.05)):
        V[f"reclaim{d:g}b{back:g}"] = (P(S.reclaim, d=d, back=back), True)
    for span, band in ((60.0, 0.02), (120.0, 0.03)):
        V[f"calm{span:g}s{band:g}"] = (P(S.calm, span=span, band=band), True)
    return V


def early() -> dict:
    """Before 85% too, on every trigger (wallets(): the coins that never reach 85% included). Exits: a take-profit at
    85% (where the rule would buy) or 95%, a floor at 50%, the hybrid if it graduates, 30 min at most."""
    V = {}
    tp85, tp95 = Exit(tp=0.85, floor=0.50, tstop=1800.0), Exit(tp=0.95, floor=0.50, tstop=1800.0)
    hold = Exit(floor=0.50, tstop=1800.0)
    V["etrig_tp85"] = (P(S.early_trigger, ex=tp85), True)
    V["etrig_tp95"] = (P(S.early_trigger, ex=tp95), True)
    V["etrig_hold"] = (P(S.early_trigger, ex=hold), True)
    for d in (0.10, 0.20):
        V[f"edip{d:g}_tp85"] = (P(S.early_dip, d=d, ex=tp85), True)
        V[f"edip{d:g}_tp95"] = (P(S.early_dip, d=d, ex=tp95), True)
    for win, net in ((30.0, 3.0), (60.0, 6.0)):
        V[f"eflow{win:g}s{net:g}_tp85"] = (P(S.early_flow, win=win, net=net, ex=tp85), True)
        V[f"eflow{win:g}s{net:g}_tp95"] = (P(S.early_flow, win=win, net=net, ex=tp95), True)
    # mean reversion low on the curve: a 10% dip at 60-75%, out at 80%
    V["edip0.1_low_tp80"] = (P(S.early_dip, d=0.10, lo=0.60, hi=0.75,
                                ex=Exit(tp=0.80, floor=0.50, tstop=1800.0)), True)
    return V


def late() -> dict:
    """The late buy (statemap.py on the tuning weeks: entries 10+ min after the first 85% were the only positive
    region of ~87 states looked at)."""
    V = {"rule_bot": (S.rule_bot, False)}
    for after in (600.0, 900.0):
        V[f"late{after:g}"] = (P(S.late, after=after), True)
        V[f"late{after:g}_look"] = (P(S.late, after=after, check_s=15.0), True)
    V["rule+late900"] = (S.union(S.rule_bot, P(S.late, after=900.0)), True)
    V["rule+late900_look"] = (S.union(S.rule_bot, P(S.late, after=900.0, check_s=15.0)), True)
    return V


def late2() -> dict:
    """The late buy with the exits that might belong to it: a floor under the graduation price (its 2 h time stops
    were a fifth of its trades)."""
    V = {}
    for f in (0.70, 0.60):
        V[f"late900_floor{f:g}"] = (P(S.late, after=900.0, ex=Exit(floor=f)), True)
    return V


def organic() -> dict:
    """The organic first sight (firstsight.py on the tuning weeks: 8-19 buys in the last 30 s, the biggest 1-3 SOL)."""
    return {"organic": (S.organic, True), "organic_else_rule": (P(S.organic, fallback=True), True)}


def checks() -> dict:
    """Today's look with another wait before its second look (0 = first sight)."""
    return {f"look{c:g}s": (P(S.rule_mine, check_s=c), True) for c in (0.0, 5.0, 10.0, 30.0)}


SETS = {"base": base, "early": early, "late": late, "late2": late2, "organic": organic, "checks": checks}
NEEDS_WALLETS = {"early"}
TRIED = 164   # 32 (base) + 87 states in statemap.py + 15 in firstsight.py (tuning weeks) + 6 (late)
#               + 4 slot counts (run.slots, a finding for the filter lane) + 2 (late2) + 2 (organic) + 4 (checks)
#               + 12 (early, with wallets)


def get(name: str) -> dict:
    return SETS[name]()
