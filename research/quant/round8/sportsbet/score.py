"""Score the 5 frozen tests once on the scored seasons 2020/21 - 2025/26 (PLAN.md sections 3, 5 and 6).

Usage: python -I score.py <fd-folder>
Reads frozen.json (committed before this ran), writes results.json.
"""
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C  # noqa: E402

KAUNITZ_REAL_BETS = 265  # real-money bets Kaunitz et al. placed before limits stopped them (about 5 months)


def summary(m, b, price, verdict=True, null=True):
    """Every number PLAN.md section 6 asks for, for one set of bets."""
    out = {"bets": int(len(b))}
    if len(b) == 0:
        return out
    r, p, lo, hi = C.week_bootstrap(b)
    out.update({"roi": r, "P": p, "ci90": [lo, hi], "units": float(b["profit"].sum()),
                "staked": float(b["stake"].sum()), "hit": float(b["won"].mean()),
                "mean_odds": float(b["odds"].mean()), "median_odds": float(b["odds"].median()),
                "worst_losing_run": C.worst_losing_run(b), "max_drawdown_units": C.max_drawdown_units(b)})
    if "pfair" in b:
        ok = b["pfair"].notna()
        out["pinnacle_expected_roi"] = float((b["stake"][ok] * (b["pfair"][ok] * b["odds"][ok] - 1)).sum()
                                             / b["stake"][ok].sum()) if ok.any() else None
    seasons = sorted(b["season"].unique())
    out["by_season"] = {s: {"bets": int((b["season"] == s).sum()), "roi": C.roi(b[b["season"] == s]),
                            "units": float(b.loc[b["season"] == s, "profit"].sum())} for s in seasons}
    if null:
        nl = C.random_null(m, b, price)
        out["null_mean"] = float(nl.mean())
        out["null_p95"] = float(np.percentile(nl, 95))
        out["P_null"] = C.null_p(r, nl)
    if verdict:
        out["passes"] = bool(r > 0 and p < 0.05 / 5 and out.get("P_null", 1) < 0.05)
    return out


def at_price(m, b, price):
    """The same bets (same stakes) priced at another column; bets whose price is missing are dropped."""
    nb = b.copy()
    nb["odds"] = price[nb["mi"].to_numpy(), nb["oi"].to_numpy()]
    nb = nb[np.isfinite(nb["odds"]) & (nb["odds"] > 1)].copy()
    nb["profit"] = nb["stake"] * np.where(nb["won"], nb["odds"] - 1.0, -1.0)
    return nb


def money(b, n_seasons):
    u = float(b["profit"].sum())
    return {f"flat_{bank}": {"stake": bank / 100, "profit": u * bank / 100,
                             "profit_a_season": u * bank / 100 / n_seasons,
                             "worst_drawdown": C.max_drawdown_units(b) * bank / 100,
                             "first_265_bets_profit": float(b["profit"].iloc[:KAUNITZ_REAL_BETS].sum()) * bank / 100}
            for bank in (700, 2000)}


def main(root):
    fz = json.load(open(os.path.join(HERE, "frozen.json")))
    X, T = fz["X"], fz["T"]
    m = C.load(root, C.TEST_SEASONS + ["1920"])
    fit = m[m["season"] == "1920"].reset_index(drop=True)
    m = m[m["season"].isin(C.TEST_SEASONS)].reset_index(drop=True)
    res = {"frozen": fz, "matches": {s: int((m["season"] == s).sum()) for s in C.TEST_SEASONS}}
    weeks = m["week"].nunique()
    res["weeks_with_matches"] = int(weeks)
    nseas = len(C.TEST_SEASONS)

    def build(mm, cap=C.EDGE_CAP):
        """The 5 tests' bets on a match table (closing snapshot)."""
        mx, pin = C.triple(mm, "close", "max"), C.triple(mm, "close", "pin")
        pok = C.pin_ok(pin)
        pf = np.where(pok[:, None], C.fair_probs(np.where(pok[:, None], pin, 2.0)), np.nan)
        out = {}
        out["1_kaunitz"] = (C.bets_from_mask(mm, C.rule_kaunitz(mm, "close", cap=cap), mx, extra={"pfair": pf}), mx)
        mask, _ = C.rule_pinnacle(mm, "close", X, cap=cap)
        b2 = C.bets_from_mask(mm, mask, mx, extra={"pfair": pf})
        out["2_pinnacle_all"] = (b2, mx)
        top = mm["league"].isin(C.TOP5).to_numpy()[:, None]
        out["3_pinnacle_top5"] = (C.bets_from_mask(mm, mask & top, mx, extra={"pfair": pf}), mx)
        kf = C.kelly_fraction(np.nan_to_num(pf), mx)
        b4 = C.bets_from_mask(mm, mask, mx, stake=kf, extra={"pfair": pf, "kf": kf})
        out["4_kelly"] = (b4, mx)
        out["5_favourites"] = (C.bets_from_mask(mm, C.rule_favourite(mm, T, "close"), pin, extra={"pfair": pf}), pin)
        return out

    tests = build(m)
    avg_c = C.triple(m, "close", "avg")
    # the pace counts only weeks in which a test could bet (Pinnacle's odds stop during 2025/26)
    pin_weeks = m.loc[C.pin_ok(C.triple(m, "close", "pin")), "week"].nunique()
    k_ok = C.valid_triple(C.triple(m, "close", "max")) & C.valid_triple(avg_c)
    active = {"1_kaunitz": m.loc[k_ok, "week"].nunique()}
    res["active_weeks"] = {"kaunitz": int(active["1_kaunitz"]), "pinnacle": int(pin_weeks)}
    res["tests"] = {}
    for name, (b, price) in tests.items():
        s = summary(m, b, price)
        s["bets_a_season"] = len(b) / nseas
        s["bets_a_week"] = len(b) / active.get(name, pin_weeks)
        s["weeks_to_kaunitz_265"] = KAUNITZ_REAL_BETS / s["bets_a_week"] if len(b) else None
        s["at_average_odds"] = summary(m, at_price(m, b, avg_c), avg_c, verdict=False, null=False)
        if name != "4_kelly":
            s["money"] = money(b, nseas)
        res["tests"][name] = s
        print(f"{name}: bets {s['bets']} roi {s.get('roi', float('nan')):+.4f} P {s.get('P')} "
              f"P_null {s.get('P_null')} passes {s.get('passes')}")

    # test 4: the compounding bankroll
    b4 = tests["4_kelly"][0]
    res["tests"]["4_kelly"]["kelly_path"] = {}
    for start in (700, 2000):
        final, low, fall = C.kelly_path(b4, start)
        res["tests"]["4_kelly"]["kelly_path"][str(start)] = {"final": final, "low": low, "worst_fall": fall}
    res["tests"]["4_kelly"]["flat_same_bets_roi"] = C.roi(tests["2_pinnacle_all"][0])
    res["tests"]["4_kelly"]["mean_stake_pct_bankroll"] = float(b4["kf"].mean() * 100)

    # fit-season context (closing snapshot exists in 2019/20 only for tests 1-4)
    ft = build(fit)
    res["fit_1920_closing_context"] = {k: summary(fit, b, p, verdict=False, null=False) for k, (b, p) in ft.items()}

    # ---- descriptive extras (no verdicts) ----
    ex = {}
    nocap = build(m, cap=None)
    ex["no_cap"] = {k: summary(m, b, p, verdict=False, null=False)
                    for k, (b, p) in nocap.items() if k != "5_favourites"}
    b5 = tests["5_favourites"][0]
    ex["favourites_at_best_odds"] = summary(m, at_price(m, b5, C.triple(m, "close", "max")), None, False, False)
    ex["favourites_at_average_odds"] = summary(m, at_price(m, b5, avg_c), None, False, False)

    # pre-closing (Friday / Tuesday) versions of tests 1-3 with closing-line value
    pre_max = C.triple(m, "pre", "max")
    pin_c = C.triple(m, "close", "pin")
    pok = C.pin_ok(pin_c)
    pfc = np.where(pok[:, None], C.fair_probs(np.where(pok[:, None], pin_c, 2.0)), np.nan)
    mask_pre, _ = C.rule_pinnacle(m, "pre", X)
    top = m["league"].isin(C.TOP5).to_numpy()[:, None]
    pre = {"1_kaunitz_pre": C.rule_kaunitz(m, "pre"), "2_pinnacle_all_pre": mask_pre,
           "3_pinnacle_top5_pre": mask_pre & top}
    ex["pre_closing"] = {}
    for k, mask in pre.items():
        b = C.bets_from_mask(m, mask, pre_max, extra={"pfair": pfc})
        s = summary(m, b, pre_max, verdict=False, null=False)
        s["closing_line_value"] = s.pop("pinnacle_expected_roi", None)
        s["bets_a_season"] = len(b) / nseas
        ex["pre_closing"][k] = s

    # each league's return, test 2
    b2 = tests["2_pinnacle_all"][0]
    ex["by_league_test2"] = {lg: {"bets": int((b2["league"] == lg).sum()), "roi": C.roi(b2[b2["league"] == lg])}
                             for lg in C.LEAGUES if (b2["league"] == lg).any()}

    # exchange check, test 2: best price = the Betfair Exchange's and above every named book -> 5% commission
    bfe = C.triple(m, "close", "bfe")
    named = np.stack([m[[f"named_{n[:-2]}_{o}" for o in C.OUT]].to_numpy(float) for n in C.NAMED_CLOSE], axis=2)
    named_max = np.where(np.isfinite(named), named, -np.inf).max(axis=2)
    i, j = b2["mi"].to_numpy(), b2["oi"].to_numpy()
    has = np.isfinite(bfe[i, j])
    is_ex = has & (np.abs(bfe[i, j] - b2["odds"].to_numpy()) < 0.005) & (b2["odds"].to_numpy() > named_max[i, j])
    bx = b2.copy()
    bx["profit"] = np.where(is_ex & bx["won"], (bx["odds"] - 1) * 0.95, bx["profit"])
    ex["exchange_check_test2"] = {"bets_with_exchange_column": int(has.sum()), "best_is_exchange": int(is_ex.sum()),
                                  "roi_as_scored_where_column": C.roi(b2[has]) if has.any() else None,
                                  "roi_after_commission_where_column": C.roi(bx[has]) if has.any() else None,
                                  "roi_after_commission_all": C.roi(bx)}
    res["extras"] = ex
    res["window"] = {"first": str(m["date"].min().date()), "last": str(m["date"].max().date())}
    with open(os.path.join(HERE, "results.json"), "w") as fh:
        json.dump(res, fh, indent=1, default=float)
    print("window", res["window"], "weeks", weeks)


if __name__ == "__main__":
    pd.options.mode.chained_assignment = None
    main(sys.argv[1])
