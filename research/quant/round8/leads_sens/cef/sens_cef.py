"""POST-HOC sensitivities of round8/cef's rule 3 (each month, the 10 widest-discount CEFs). None of this changes its
frozen verdict; it informs the owner's paper-test decision. Writes cef_sens.json here.

  - rebuild: the panel from fresh downloads with round8/cef's own scripts (copied here unchanged), and rule 3 as
    scored, to show the data match;
  - AS-TRADED $2 price screen: Nasdaq's prices are adjusted backwards for later share splits (all reverse splits
    here), so a fund that traded at $1.19 can show $5.95. The price used by the screen is rebuilt as traded:
    panel price x the product of the ratios of every later split, from the price data's split events (Yahoo's
    chart "splits", the same events round8/cef's prepare.py uses; rights-offering "splits" under 1.2x ignored, as
    there). Everything else (discount, liquidity, costs, returns) is unchanged. The screen applies to the rule, the
    basket and the random portfolios alike (one eligibility rule, as in the plan);
  - with the as-traded screen: without energy / infrastructure funds (robust.py's list), without the 5 top
    contributors, double costs, both, and trading a day later;
  - paper-test length for 80% power (beat the basket and own NAV, each P < 0.05, same 6-month block bootstrap).

Usage: python -I -B sens_cef.py <scratch-root>
"""
import bisect
import csv
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core  # noqa: E402  (round8/cef's core.py, copied unchanged)
import robust  # noqa: E402  (round8/cef's robust.py, copied unchanged)
from prepare import load_yahoo  # noqa: E402  (round8/cef's prepare.py, copied unchanged)

HERE = os.path.dirname(os.path.abspath(__file__))
REF = os.path.join(HERE, "..", "..", "cef")
REVIEW_TOP5 = ["EMO", "TYG", "KF", "SRV", "NML"]  # cef/inspect.json's top 5 contributors (named in the review)


def split_scale(p, root):
    """SF[i, t]: as-traded price / panel price on day t = product of the ratios (new shares per old) of the fund's
    splits after day t. Also returns the split events used."""
    SF = np.ones((p.N, p.T))
    events = []
    for i, t in enumerate(p.tickers):
        y = load_yahoo(root, t)
        for d, ratio in sorted((y or {}).get("split", {}).items()):
            if abs(np.log(ratio)) <= np.log(1.2):  # rights offerings booked as small splits (prepare.py ignores them)
                continue
            j = bisect.bisect_left(p.days, d)
            if j >= p.T:
                continue
            SF[i, :j] *= ratio
            events.append([t, d, round(ratio, 4)])
    return SF, events


def eligibility(p, scale):
    """core.Panel._monthly's eligibility, with the $2 screen on P x scale (scale = 1 gives the original)."""
    K = len(p.dec)
    out = np.zeros((K, p.N), bool)
    for k, d in enumerate(p.dec):
        j = d - 1
        dl = p.delta[k]
        lo = max(0, j - 62)
        dv = p.DV[:, lo:j + 1]
        with np.errstate(all="ignore"):
            med = np.nanmedian(np.where(dv > 0, dv, 0.0), axis=1)
        traded = np.sum(dv > 0, axis=1)
        px = p.P[:, j] * scale[:, j]
        age = j - p.first_px
        sa = p.start_after
        out[k] = (~np.isnan(dl) & (px >= core.MIN_PRICE) & (p.first_px >= 0) & (age >= core.MIN_AGE_DAYS)
                  & (med >= core.MIN_DV) & (traded >= core.MIN_TRADED_DAYS)
                  & ~((sa >= 0) & (j < sa + core.JUMP_BAN_DAYS)))
    return out


def picks_excluding(p, K, drop, n=core.TOPN):
    out = []
    for k in range(K):
        pl = np.array([i for i in core.pool(p, k) if i not in drop], dtype=int)
        out.append(pl[np.argsort(p.delta[k, pl], kind="stable")[:n]])
    return out


def contributions(p, picks, ew, k0, k1):
    """Each fund's summed contribution to the gap over the basket (inspect_rule3.py's measure)."""
    byf = {}
    for k in range(k0, k1):
        ewr = np.nanmean(p.ret[k, ew[k]])
        for i in picks[k]:
            byf[p.tickers[i]] = byf.get(p.tickers[i], 0.0) + float((p.ret[k, i] - ewr) / len(picks[k]))
    tot = sum(byf.values())
    top = sorted(byf.items(), key=lambda x: -x[1])
    return {"total": tot, "top10": [[f, round(v, 4)] for f, v in top[:10]],
            "share_top5": sum(v for _, v in top[:5]) / tot}


def full_score(p, picks, ew, k0, k1, rand=False):
    s = robust.score(p, picks, ew, k0, k1)
    o = core.simulate(p, picks, k0, k1)
    spy = p.bench["SPY"][k0:k1]
    tb = p.tbm[k0:k1]
    s.update({"worst_fall": core.summary(o["net"], tb)["worst_fall"],
              "own_nav_a_year": core.summary(o["nav"], tb)["a_year"]})
    if not np.isnan(spy).any():
        s.update({"vs_spy_a_year": float((o["net"] - spy).mean() * 12), "p_spy": core.boot_p(o["net"] - spy),
                  "spy_a_year": core.summary(spy, tb)["a_year"]})
    if rand:
        pools = [core.pool(p, k) for k in range(len(p.dec))]
        rnd = core.random_null(p, picks, pools, k0, k1)
        s["p_random"] = float((1 + np.sum(rnd >= np.mean(o["net"]))) / (len(rnd) + 1))
        s["random_mean_a_year"] = float(rnd.mean() * 12)
    return s


def series(p, picks, ew, k0, k1):
    o = core.simulate(p, picks, k0, k1)
    e = core.simulate(p, ew, k0, k1)
    return o["net"] - e["net"], o["net"] - o["nav"]


def power(db, dn, months, sims=2000, draws=2000, alpha=0.05, block=core.BLOCK, seed=11):
    """Share of simulated paper tests of `months` months that pass (each P < alpha, both checks, and each one
    alone). Paths are circular 6-month blocks of the observed monthly gaps (both gaps from the same months), so the
    edge, spread and month-to-month clumping are the observed ones; each path is tested with core.boot_p."""
    rng = np.random.default_rng(seed)
    M = len(db)
    both = b_only = n_only = 0
    for s in range(sims):
        nb = -(-months // block)
        st = rng.integers(0, M, size=nb)
        idx = ((st[:, None] + np.arange(block)) % M).reshape(-1)[:months]
        pb = core.boot_p(db[idx], n=draws, seed=seed + s)
        pn = core.boot_p(dn[idx], n=draws, seed=seed + 10_000 + s)
        b_only += pb < alpha
        n_only += pn < alpha
        both += (pb < alpha) and (pn < alpha)
    return {"both": both / sims, "basket": b_only / sims, "own_nav": n_only / sims}


def main(root):
    p = core.Panel(root)
    K = len(p.dec)
    k0, k1 = core.k_index(p, core.TEST_FIRST_DECISION), K - 1
    out = {"note": "POST-HOC sensitivities of round8/cef rule 3; not part of its bar (see ../RESULTS.md)",
           "months": k1 - k0, "first_decision": p.dec_dates[k0], "last_hold_end": p.dec_dates[k1]}
    uni = {r["ticker"]: r["nav_name"] + " " + r["listed_name"] for r in csv.DictReader(open(os.path.join(HERE,
                                                                                                           "universe.csv")))}
    energy = {i for i, t in enumerate(p.tickers) if robust.ENERGY.search(uni[t])}
    out["energy_funds"] = sorted(p.tickers[i] for i in energy)

    # round8/cefjan's data fault (Nasdaq's NAV equal to the price on some days, so the discount reads 0): does any
    # test-period signal day (the day before a decision) or holding-month end fall on such a day?
    used = {p.days[p.dec[k] - 1] for k in range(k0, k1 + 1)} | {p.dec_dates[k] for k in range(k0, k1 + 1)}
    both = ~np.isnan(p.P) & ~np.isnan(p.NAV)
    same = both & (np.abs(p.P - p.NAV) < 1e-9)
    share = same.sum(0) / np.maximum(both.sum(0), 1)
    bad_days = [p.days[t] for t in range(p.T) if share[t] >= 0.05]
    out["nav_equals_price_days"] = {"days_with_5pct_or_more_of_funds": len(bad_days),
                                    "first_last": [bad_days[0], bad_days[-1]] if bad_days else None,
                                    "in_test_years": [d for d in bad_days if d >= "2016-12-01"],
                                    "test_signal_or_month_end_days_hit": sorted(set(bad_days) & used)}
    print("nav=price days", out["nav_equals_price_days"], flush=True)

    # 1. the rebuild: rule 3 exactly as scored (split-adjusted screen)
    ref = json.load(open(os.path.join(REF, "results.json")))["rules"]["3_all_abs"]
    base = [core.sel_abs(p, k) for k in range(K)]
    ew = [core.sel_ew(p, k) for k in range(K)]
    out["as_scored"] = full_score(p, base, ew, k0, k1)
    out["as_scored_reference"] = {"vs_basket_a_year": ref["excess_vs_basket_a_year"], "p_basket": ref["p_basket"],
                                  "vs_nav_a_year": ref["excess_vs_own_nav_a_year"], "p_nav": ref["p_nav"]}
    print("as scored", out["as_scored"], flush=True)

    # 2. the as-traded screen
    SF, events = split_scale(p, root)
    out["split_events_used"] = [e for e in events if e[1] >= "2016-06-01"]
    # cross-check: each split should show as a jump in the NAV as published (prepare.py's 'nav' split fixes)
    fixes = json.load(open(os.path.join(HERE, "checks.json")))["split_fixes"]
    navfix = {(t, d) for t, kind, d, _f in fixes if kind == "nav"}
    out["split_events_confirmed_by_nav_jump"] = {
        f"{t} {d}": any(t == ft and abs(p.days.index(fd) - bisect.bisect_left(p.days, d)) <= 5
                        for ft, fd in navfix if fd in p.days)
        for t, d, _r in out["split_events_used"]}
    # the review's hand checks (as traded on Mar 30, 2020: EMO $1.19, TYG $2.27)
    j = p.days.index("2020-03-30")
    out["hand_check_2020_03_30"] = {t: {"panel": round(float(p.P[p.tickers.index(t), j]), 4),
                                        "as_traded": round(float(p.P[p.tickers.index(t), j] *
                                                                 SF[p.tickers.index(t), j]), 4)}
                                    for t in ("EMO", "TYG", "SRV", "NML", "KYN")}
    print("hand check", out["hand_check_2020_03_30"], flush=True)
    # is the dollar volume (panel price x Nasdaq volume) on one scale across each split? Median of the 20 trading
    # days before over the 20 after; near 1 means the volume was adjusted along with the price (no fix needed)
    dvr = {}
    for t, d, _r in out["split_events_used"]:
        i, js = p.tickers.index(t), bisect.bisect_left(p.days, d)
        a, b = p.DV[i, max(0, js - 20):js], p.DV[i, js:js + 20]
        if np.sum(a > 0) >= 10 and np.sum(b > 0) >= 10:
            dvr[f"{t} {d}"] = round(float(np.nanmedian(a[a > 0]) / np.nanmedian(b[b > 0])), 2)
    out["dollar_volume_before_over_after_split"] = dvr
    assert (eligibility(p, np.ones_like(SF)) == p.elig).all()  # the copy of the screen matches core's
    elig_adj = p.elig.copy()
    p.elig = eligibility(p, SF)
    changed = []
    for k in range(k0, k1):
        j = p.dec[k] - 1
        for i in np.where(elig_adj[k] != p.elig[k])[0]:
            changed.append([p.dec_dates[k], p.tickers[i], round(float(p.P[i, j]), 2),
                            round(float(p.P[i, j] * SF[i, j]), 2), "out" if elig_adj[k, i] else "in"])
    out["eligibility_changes"] = {"fund_months": len(changed), "funds": sorted({c[1] for c in changed}),
                                  "list": changed}
    trad = [core.sel_abs(p, k) for k in range(K)]
    ew_t = [core.sel_ew(p, k) for k in range(K)]
    swapped = []
    for k in range(k0, k1):
        a, b = {p.tickers[i] for i in base[k]}, {p.tickers[i] for i in trad[k]}
        if a != b:
            swapped.append([p.dec_dates[k], sorted(a - b), sorted(b - a)])
    out["rule3_pick_changes"] = {"months": len(swapped), "list": swapped}
    out["as_traded"] = full_score(p, trad, ew_t, k0, k1, rand=True)
    out["as_traded_contributions"] = contributions(p, trad, ew_t, k0, k1)
    print("as traded", out["as_traded"], flush=True)

    # 3. variants with the as-traded screen
    noen = picks_excluding(p, K, energy)
    ew_noen = [np.array([i for i in ew_t[k] if i not in energy], dtype=int) for k in range(K)]
    out["as_traded_no_energy"] = full_score(p, noen, ew_noen, k0, k1, rand=False)
    out["as_traded_no_energy_contributions"] = contributions(p, noen, ew_noen, k0, k1)
    drop5 = {p.tickers.index(t) for t in REVIEW_TOP5}
    out["as_traded_without_review_top5"] = full_score(p, picks_excluding(p, K, drop5), ew_t, k0, k1)
    own5 = [f for f, _ in out["as_traded_contributions"]["top10"][:5]]
    out["as_traded_top5_names"] = own5
    if set(own5) != set(REVIEW_TOP5):
        out["as_traded_without_own_top5"] = full_score(
            p, picks_excluding(p, K, {p.tickers.index(t) for t in own5}), ew_t, k0, k1)
    noen5 = [f for f, _ in out["as_traded_no_energy_contributions"]["top10"][:5]]
    out["as_traded_no_energy_top5_names"] = noen5
    out["as_traded_no_energy_without_its_top5"] = full_score(
        p, picks_excluding(p, K, energy | {p.tickers.index(t) for t in noen5}), ew_noen, k0, k1)
    cost = p.cost.copy()
    p.cost = 2 * cost
    out["as_traded_double_costs"] = full_score(p, trad, ew_t, k0, k1)
    out["as_traded_no_energy_double_costs"] = full_score(p, noen, ew_noen, k0, k1)
    p.cost = cost
    for nm in ("as_traded", "as_traded_no_energy", "as_traded_without_review_top5", "as_traded_double_costs",
               "as_traded_no_energy_double_costs", "as_traded_no_energy_without_its_top5"):
        print(nm, {a: round(b, 4) for a, b in out[nm].items()}, flush=True)

    # 4. paper-test length: 80% power at the ex-energy edge (and the full as-traded rule, for reference)
    pw = {}
    for nm, (pk, e) in (("as_traded_no_energy", (noen, ew_noen)), ("as_traded", (trad, ew_t))):
        db, dn = series(p, pk, e, k0, k1)
        pw[nm] = {"edge_vs_basket_a_year": float(db.mean() * 12), "edge_vs_nav_a_year": float(dn.mean() * 12),
                  "by_months": {m: power(db, dn, m) for m in (12, 24, 36, 48, 60, 84, 120, 180)}}
        print("power", nm, pw[nm], flush=True)
    out["power_p05"] = pw

    # 5. last (it shifts the panel's returns): as-traded, trading one day later
    robust.shift_returns(p, 1)
    out["as_traded_trade_one_day_later"] = full_score(p, trad, ew_t, k0, k1)
    out["as_traded_no_energy_trade_one_day_later"] = full_score(p, noen, ew_noen, k0, k1)
    json.dump(out, open(os.path.join(HERE, "cef_sens.json"), "w"), indent=1)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
