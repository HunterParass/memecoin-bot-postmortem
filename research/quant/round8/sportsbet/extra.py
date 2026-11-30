"""Checks chosen AFTER the scored results were seen (PLAN.md amendment of 21:30): descriptive only, no verdicts.

Where does test 4's return come from (odds and edge bands, the largest stakes, likely price errors)? Does Kelly
weighting also beat flat stakes on the fit seasons and on Friday prices? What would $700 / $2,000 make before limits?
Usage: python -I extra.py <fd-folder>   (writes extra.json)
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C  # noqa: E402


def bets(m, snap, x, pf_snap=None):
    """Test 2's bets at a snapshot with flat stakes, plus each bet's quarter-Kelly fraction and edge."""
    mx, pin = C.triple(m, snap, "max"), C.triple(m, snap, "pin")
    pok = C.pin_ok(pin)
    pf = np.where(pok[:, None], C.fair_probs(np.where(pok[:, None], pin, 2.0)), np.nan)
    mask, edge = C.rule_pinnacle(m, snap, x)
    kf = C.kelly_fraction(np.nan_to_num(pf), mx)
    extra = {"kf": kf, "edge": edge, "pf": pf}
    if pf_snap:  # Pinnacle's fair probability at another snapshot (closing-line value)
        pc = C.triple(m, pf_snap, "pin")
        ok = C.pin_ok(pc)
        extra["pclose"] = np.where(ok[:, None], C.fair_probs(np.where(ok[:, None], pc, 2.0)), np.nan)
    return C.bets_from_mask(m, mask, mx, extra=extra)


def kelly(b):
    k = b.assign(stake=b["kf"], profit=b["kf"] * np.where(b["won"], b["odds"] - 1, -1.0))
    return k


def line(b):
    if len(b) == 0:
        return {"bets": 0}
    k = kelly(b)
    r, p, lo, hi = C.week_bootstrap(k, nboot=4000)
    return {"bets": int(len(b)), "flat_roi": C.roi(b), "kelly_roi": r, "kelly_P": p, "kelly_ci90": [lo, hi],
            "pinnacle_expected_flat": float((b["pf"] * b["odds"] - 1).mean()),
            "kelly_stake_sum": float(b["kf"].sum()), "hit": float(b["won"].mean())}


def bands(b, col, edges):
    out = {}
    tot = b["kf"].sum()
    for lo, hi in zip(edges[:-1], edges[1:]):
        s = b[(b[col] >= lo) & (b[col] < hi)]
        r = line(s)
        r["share_of_kelly_stake"] = float(s["kf"].sum() / tot) if len(s) else 0.0
        out[f"{lo:g}-{hi:g}"] = r
    return out


def main(root):
    fz = json.load(open(os.path.join(HERE, "frozen.json")))
    X = fz["X"]
    m_all = C.load(root, C.FIT_SEASONS + C.TEST_SEASONS)
    test = m_all[m_all["season"].isin(C.TEST_SEASONS)].reset_index(drop=True)
    fit = m_all[m_all["season"].isin(C.FIT_SEASONS)].reset_index(drop=True)
    out = {}

    b = bets(test, "close", X)
    out["scored_close_all"] = line(b)
    out["by_odds"] = bands(b, "odds", [1.0, 1.5, 2.0, 3.0, 5.0, 10.0, 1000.0])
    out["by_edge"] = bands(b, "edge", [0.005, 0.01, 0.02, 0.03, 0.05, 0.10, 0.2501])
    k = kelly(b)
    top = k["stake"] >= k["stake"].quantile(0.99)
    out["concentration"] = {
        "share_at_5pct_cap": float((b["kf"] >= C.KELLY_CAP - 1e-12).mean()),
        "top1pct_share_of_stake": float(k.loc[top, "stake"].sum() / k["stake"].sum()),
        "top1pct_share_of_profit": float(k.loc[top, "profit"].sum() / k["profit"].sum()),
        "top1pct_bets": int(top.sum()), "top1pct_hit": float(k.loc[top, "won"].mean()),
        "top1pct_mean_odds": float(k.loc[top, "odds"].mean()), "top1pct_mean_edge": float(b.loc[top, "edge"].mean()),
        "kelly_without_top1pct": line(b[~top.to_numpy()]),
        "kelly_edge_upto_10pct": line(b[b["edge"] <= 0.10]),
        "kelly_edge_upto_5pct": line(b[b["edge"] <= 0.05]),
        "short_odds_big_edge (odds<2, edge>10%)": line(b[(b["odds"] < 2) & (b["edge"] > 0.10)])}
    out["leave_one_season_out_kelly"] = {s: C.roi(kelly(b[b["season"] != s])) for s in C.TEST_SEASONS}

    # Kelly weighting elsewhere: the fit seasons (Friday prices; closing 2019/20) and Friday prices on scored seasons
    out["fit_pre"] = line(bets(fit, "pre", X))
    f20 = fit[fit["season"] == "1920"].reset_index(drop=True)
    out["fit_close_1920"] = line(bets(f20, "close", X))
    bp = bets(test, "pre", X, pf_snap="close")
    r = line(bp)
    kp = kelly(bp)
    ok = kp["pclose"].notna()
    r["kelly_clv"] = float((kp["stake"][ok] * (kp["pclose"][ok] * kp["odds"][ok] - 1)).sum() / kp["stake"][ok].sum())
    out["scored_pre"] = r

    # dollars: quarter Kelly on a fixed (not compounding) bankroll, and how much before limits
    weeks_active = test.loc[C.pin_ok(C.triple(test, "close", "pin")), "week"].unique()
    wk = k.groupby("week")["profit"].sum().reindex(weeks_active, fill_value=0.0)
    rng = np.random.default_rng(3)
    out["money_fixed_bankroll"] = {}
    for bank in (700, 2000):
        w = wk.to_numpy() * bank
        d = {"mean_stake": float(b["kf"].mean() * bank), "staked_a_week": float(k["stake"].sum() * bank / len(wk)),
             "profit_a_week": float(w.mean()), "total": float(w.sum()), "a_season": float(w.sum() / 6)}
        for n in (4, 13, 26, 52):
            sims = w[rng.integers(0, len(w), size=(20000, n))].sum(axis=1)
            d[f"after_{n}_weeks"] = {"mean": float(sims.mean()), "p5": float(np.percentile(sims, 5)),
                                     "p95": float(np.percentile(sims, 95)), "share_losing": float((sims < 0).mean())}
        out["money_fixed_bankroll"][str(bank)] = d
    out["bets_a_week"] = float(len(b) / len(weeks_active))
    with open(os.path.join(HERE, "extra.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
