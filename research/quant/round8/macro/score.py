"""Scored period, run once with the frozen settings (PLAN.md sections 5-9). Writes results.json and signals.csv.

Usage: python -I score.py <scratch-root>
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

HERE = Path(__file__).resolve().parent
N = 10_000
RULES = ["YC3M", "YC2Y", "SAHM", "GT", "ANY2"]


def _b(s):
    assert s.notna().all(), "the rule cannot run on every month asked"
    return s.astype(bool).to_numpy()


def window(dm, first, last):
    return (dm.index >= first) & (dm.index <= last)


def pvals(r_rule, r_hold, rf, out, mkt, block, rng, n=N):
    """P_boot (centred, one-sided), the uncentred bootstrap share, and P_rand, for Sharpe and mean log growth."""
    res = {}
    idx = C.block_indices(len(r_rule), n, block, rng)
    stats = {"sharpe": lambda r, f: C.sharpe(r, f), "mlog": lambda r, f: C.mean_log(r)}
    for k, fn in stats.items():
        d = float(fn(r_rule, rf) - fn(r_hold, rf))
        ds = fn(r_rule[idx], rf[idx]) - fn(r_hold[idx], rf[idx])
        res[k] = {"diff": d, "p_boot": float((1 + ((ds - d) >= d).sum()) / (n + 1)),
                  "share_boot_not_better": float((ds <= 0).mean())}
    if out is not None:
        paths = C.random_placements(out, n, rng)
        rr = C.run_matrix(paths, mkt, rf)
        for k, fn in stats.items():
            obs = float(fn(r_rule, rf))
            sim = fn(rr, rf[None, :])
            res[k]["p_rand"] = float((1 + (sim >= obs - 1e-15).sum()) / (n + 1))
            res[k]["random_median"] = float(np.median(sim))
    return res


def daily_path(daily, dm, out, months):
    """Daily value of the rule (1 at the start) and of holding, over the decision months given."""
    sel = dm.loc[months]
    start, end = sel.exec_day.iloc[0], sel.end_day.iloc[-1]
    d = daily[(daily.index > start) & (daily.index <= end)]
    k = np.searchsorted(sel.exec_day.to_numpy(), d.index.to_numpy(), side="left") - 1
    o = np.asarray(out, dtype=bool)[k]
    r = np.where(o, d.rf.to_numpy(), d.mkt.to_numpy())
    # the switch is made at the close of each execution day: charge it on that day
    sw = np.zeros(len(months), dtype=bool)
    sw[1:] = np.asarray(out, dtype=bool)[1:] != np.asarray(out, dtype=bool)[:-1]
    cost = np.ones(len(d))
    exec_pos = np.searchsorted(d.index.to_numpy(), sel.exec_day.to_numpy()[1:], side="left")
    for j, p in enumerate(exec_pos, start=1):
        if sw[j] and p < len(cost):
            cost[p] *= 1 - C.COST  # charged at the execution close (the last day of the previous decision month)
    v = np.cumprod((1 + r) * cost)
    h = np.cumprod(1 + d.mkt.to_numpy())
    return pd.DataFrame({"rule": v, "hold": h}, index=d.index)


def dd(v):
    v = np.concatenate([[1.0], np.asarray(v)])
    return float((v / np.maximum.accumulate(v) - 1).min())


def stats_block(r, rf, out, months):
    s = C.summarize(r, rf, out)
    yr = pd.Series(np.log1p(r), index=months).groupby([m.year for m in months]).sum()
    s["worst_year"] = [int(yr.idxmin()), float(np.expm1(yr.min()))]
    return s, yr


def bear_markets(daily, start="1950-01-01", depth=0.20):
    lv = (1 + daily.mkt).cumprod()
    lv = lv[lv.index >= pd.Timestamp(start) - pd.Timedelta(days=400)]
    res = []
    peak_v, peak_d, in_bear, trough_v, trough_d = lv.iloc[0], lv.index[0], False, None, None
    for d, v in lv.items():
        if v >= peak_v:
            if in_bear:
                res.append((peak_d, trough_d, trough_v / peak_v - 1, d))
                in_bear = False
            peak_v, peak_d = v, d
            continue
        if not in_bear and v / peak_v - 1 <= -depth:
            in_bear, trough_v, trough_d = True, v, d
        if in_bear and v < trough_v:
            trough_v, trough_d = v, d
    if in_bear:
        res.append((peak_d, trough_d, trough_v / peak_v - 1, None))
    return [b for b in res if b[0] >= pd.Timestamp(start)]


def episodes(flag, merge_gap=3):
    """On-episodes (start, end) of a monthly bool series, merging gaps of up to merge_gap off-months."""
    on = [m for m, v in flag.items() if v is True or v == 1]
    eps = []
    for m in on:
        if eps and (m - eps[-1][1]).n <= merge_gap + 1:
            eps[-1][1] = m
        else:
            eps.append([m, m])
    return eps


def _window_hit(f, a, b, ref):
    """First month on in [a, b]; the first off-to-on switch in it (its lead before `ref`); whether the signal was
    already on when the window opened (left over from an earlier episode)."""
    w = f[(f.index >= a) & (f.index <= b)].astype(bool)
    hit = w[w]
    prev_on = bool(f.get(a - 1, False)) if (a - 1) in f.index else False
    switch = [m for m in w.index if w[m] and not (bool(f.get(m - 1, False)) if (m - 1) in f.index else False)]
    return {"first_on": str(hit.index[0]) if len(hit) else None,
            "lead_months": int((ref - hit.index[0]).n) if len(hit) else None,
            "already_on_at_window_start": bool(len(hit) and hit.index[0] == a and prev_on),
            "first_switch_on": str(switch[0]) if switch else None,
            "switch_lead_months": int((ref - switch[0]).n) if switch else None}


def track_record(raw, nber, bears):
    out = {}
    for name, flag in raw.items():
        f = flag.dropna()
        first_m = f.index[0]
        rec = []
        for p, t in nber:
            if p - 24 < first_m:
                continue
            rec.append({"peak": str(p), "trough": str(t), **_window_hit(f, p - 24, t, p)})
        bm = []
        for pk, tr, depth, rec_d in bears:
            pm, tm = pd.Period(pk, "M"), pd.Period(tr, "M")
            if pm - 12 < first_m:
                continue
            bm.append({"peak": str(pk.date()), "trough": str(tr.date()), "depth": depth, **_window_hit(f, pm - 12, tm, pm),
                       "on_at_trough_month": bool(f.get(tm, False)) if tm in f.index else None})
        false, late = [], []
        for s, e in episodes(f):
            ok = any((p - 24) <= s <= t for p, t in nber) or any(
                (pd.Period(pk, "M") - 12) <= s <= pd.Period(tr, "M") for pk, tr, _, _ in bears)
            if not ok:
                false.append([str(s), str(e)])
                if any(t < s <= t + 12 for _, t in nber):
                    late.append([str(s), str(e)])  # switched on only after a recession had ended
        out[name] = {"recessions": rec, "bears": bm, "false_alarms": false, "of_which_late": late,
                     "episodes": [[str(s), str(e)] for s, e in episodes(f)]}
    return out


def main(root):
    rng = np.random.default_rng(20261130)
    frozen = json.loads((HERE / "frozen.json").read_text())
    daily, last_french = C.market_daily(root, "french")
    daily_spy, _ = C.market_daily(root, "spy")
    h15 = C.load_h15(root)
    vint = C.load_philly(root)
    nber = C.load_nber(root)
    sp = C.spreads(h15)
    dm = C.decision_months(daily)
    dm = dm[dm.index <= C.SCORE_LAST]
    dms = C.decision_months(daily_spy)
    dms = dms[dms.index <= C.SCORE_LAST]
    cal = C.calendar_months(daily)
    cal = cal[cal.index <= C.SCORE_LAST]
    m48 = dm[dm.index >= pd.Period("1948-01", "M")]
    macro = C.macro_inputs(vint, m48)
    macro_rev = C.macro_inputs(vint, m48, revised=True)
    macro_spy = macro.reindex(dms.index)

    res = {"data": {"french_last_day": str(last_french.date()), "last_day": str(daily.index[-1].date()),
                    "h15_last": str(h15.index[-1]), "vintage_last": str(vint.columns[-1].date()),
                    "score": [str(C.SCORE_FIRST), str(C.SCORE_LAST)]}, "frozen": frozen, "rules": {}}
    W = window(dm, C.SCORE_FIRST, C.SCORE_LAST)
    months = dm.index[W]
    mkt, rf = dm.mkt[W].to_numpy(), dm.rf[W].to_numpy()
    hold_s, hold_yr = stats_block(mkt, rf, np.zeros(len(mkt), bool), months)
    hp = daily_path(daily, dm, np.zeros(len(months), bool), months)
    hold_s["maxdd_daily"] = dd(hp.hold)
    hold_s["yearly"] = {int(k): float(np.expm1(v)) for k, v in hold_yr.items()}
    res["hold"] = hold_s
    sig = pd.DataFrame({"mkt": dm.mkt, "rf": dm.rf, "s3m_prev": [sp.s3m.get(m - 1, np.nan) for m in dm.index],
                        "s2y_prev": [sp.s2y.get(m - 1, np.nan) for m in dm.index],
                        "sahm": macro.sahm.reindex(dm.index), "u_last": macro.u_last.reindex(dm.index)})
    sub_periods = {"2000-2021": (C.SCORE_FIRST, pd.Period("2021-12", "M")),
                   "2022-2026": (pd.Period("2022-01", "M"), C.SCORE_LAST)}
    for name in RULES + ["TREND"]:
        setting = frozen.get(name, {"p": 10})
        out_all = C.rule_out(name, setting, dm, sp, macro, frozen=frozen)
        sig[name] = out_all
        o = _b(out_all[W])
        r, _ = C.run(o, mkt, rf)
        s, yr = stats_block(r, rf, o, months)
        path = daily_path(daily, dm, o, months)
        s["maxdd_daily"] = dd(path.rule)
        s["years_beating_hold"] = [int((yr > hold_yr + 1e-12).sum()), int(len(yr))]
        s["yearly"] = {int(k): float(np.expm1(v)) for k, v in yr.items()}
        entry = {"setting": setting, "scored": s}
        if name != "TREND":
            entry["p"] = pvals(r, mkt, rf, o, mkt, 12, rng)
            entry["p_block6"] = pvals(r, mkt, rf, None, mkt, 6, rng)
            pa, pb = entry["p"]["sharpe"], entry["p"]["mlog"]
            route_a = (pa["diff"] > 0 and pa["p_boot"] < C.LEVEL and pa["p_rand"] < C.LEVEL
                       and s["cagr"] >= 0.85 * hold_s["cagr"])
            route_b = pb["diff"] > 0 and pb["p_boot"] < C.LEVEL and pb["p_rand"] < C.LEVEL
            entry["verdict"] = "pass" if (route_a or route_b) else "no evidence"
            entry["route_a"], entry["route_b"] = bool(route_a), bool(route_b)
            entry["keeps_share_of_growth"] = s["cagr"] / hold_s["cagr"]
        # fixed mix with the same time in stocks (no costs)
        w_in = 1 - o.mean()
        mix = w_in * mkt + (1 - w_in) * rf
        entry["fixed_mix"] = {"weight_in": float(w_in), **C.summarize(mix, rf)}
        # sub-periods
        entry["sub"] = {}
        for lab, (a, b) in sub_periods.items():
            ww = (months >= a) & (months <= b)
            rr, _ = C.run(o[ww], mkt[ww], rf[ww])
            entry["sub"][lab] = {"rule": C.summarize(rr, rf[ww], o[ww]), "hold": C.summarize(mkt[ww], rf[ww])}
        # sensitivities (shown, not tested)
        sens = {}
        oc = _b(out_all.reindex(cal.index)[window(cal, C.SCORE_FIRST, C.SCORE_LAST)])
        cm, cr = cal.mkt[window(cal, C.SCORE_FIRST, C.SCORE_LAST)].to_numpy(), cal.rf[window(cal, C.SCORE_FIRST, C.SCORE_LAST)].to_numpy()
        rr, _ = C.run(oc, cm, cr)
        sens["same_close"] = {"rule": C.summarize(rr, cr, oc), "hold": C.summarize(cm, cr)}
        if name in ("SAHM", "GT", "ANY2"):
            orv = _b(C.rule_out(name, setting, dm, sp, macro_rev, frozen=frozen)[W])
            rr, _ = C.run(orv, mkt, rf)
            sens["revised_data"] = {"rule": C.summarize(rr, rf, orv),
                                    "months_differ_from_realtime": int((orv != o).sum())}
        Ws = window(dms, C.SCORE_FIRST, C.SCORE_LAST)
        os_ = _b(C.rule_out(name, setting, dms, sp, macro_spy, frozen=frozen)[Ws])
        sm_, sr_ = dms.mkt[Ws].to_numpy(), dms.rf[Ws].to_numpy()
        rr, _ = C.run(os_, sm_, sr_)
        rs = C.summarize(rr, sr_, os_)
        hs = C.summarize(sm_, sr_)
        sens["spy"] = {"rule": rs, "hold": hs}
        if name != "TREND":
            sens["spy"]["confirmed_route_a_point"] = bool(rs["sharpe"] > hs["sharpe"] and rs["cagr"] >= 0.85 * hs["cagr"])
            sens["spy"]["confirmed_route_b_point"] = bool(rs["cagr"] > hs["cagr"])
        entry["sens"] = sens
        res["rules"][name] = entry
        print(name, setting, "CAGR %.4f vs %.4f | Sharpe %.3f vs %.3f | out %.2f sw %d | maxDD %.3f vs %.3f" % (
            s["cagr"], hold_s["cagr"], s["sharpe"], hold_s["sharpe"], s["share_out"], s["switches"],
            s["maxdd_daily"], hold_s["maxdd_daily"]), entry.get("verdict", ""))
        if name != "TREND":
            print("    P sharpe boot %.4f rand %.4f | P growth boot %.4f rand %.4f" % (
                entry["p"]["sharpe"]["p_boot"], entry["p"]["sharpe"]["p_rand"], entry["p"]["mlog"]["p_boot"],
                entry["p"]["mlog"]["p_rand"]))

    # bear markets and recessions: the frozen rules' falls and the raw signals' track record
    bears = bear_markets(daily)
    res["bears"] = [{"peak": str(a.date()), "trough": str(b.date()), "depth": c,
                     "recovered": str(d.date()) if d is not None else None} for a, b, c, d in bears]
    falls = []
    for a, b, c, _ in bears:
        if a < pd.Timestamp("1953-06-01"):
            continue
        row = {"peak": str(a.date()), "trough": str(b.date()), "market": c}
        for name in RULES:
            o_all = sig[name]
            mm = dm.index[(dm.exec_day < b) & (dm.end_day >= a)]
            if o_all[mm].isna().any():
                row[name] = None  # the rule cannot run yet (e.g. 10y-2y before 1976)
                continue
            p = daily_path(daily, dm, _b(o_all[mm]), mm)
            seg = p[(p.index >= a) & (p.index <= b)]
            row[name] = float(seg.rule.iloc[-1] / seg.rule.iloc[0] - 1)
        falls.append(row)
    res["bear_falls"] = falls
    raw = {
        "YC3M raw (10y-3m < 0)": C.curve_out(sp.s3m, dm.index, 0, 0),
        "YC2Y raw (10y-2y < 0)": C.curve_out(sp.s2y, dm.index, 0, 0),
        "SAHM raw (>= 0.5)": C.rule_out("SAHM", {"theta": 0.5}, dm, sp, macro),
        "GT (default)": C.rule_out("GT", {"p": 10, "n": 12}, dm, sp, macro),
        "YC3M frozen": sig["YC3M"], "SAHM frozen (0.3)": sig["SAHM"], "ANY2": sig["ANY2"],
    }
    raw = {k: v[v.index >= pd.Period("1950-01", "M")] for k, v in raw.items()}
    res["track_record"] = track_record(raw, nber, bears)
    # the 2022-2024 inversion
    w22 = (months >= pd.Period("2022-01", "M"))
    inv = {}
    for name in ("YC3M", "YC2Y", "ANY2"):
        o = _b(sig[name][W])
        rr, _ = C.run(o[w22], mkt[w22], rf[w22])
        inv[name] = {"months_out_2022_on": int(o[w22].sum()), "months": int(w22.sum()),
                     "out_months": [str(m) for m in months[w22][o[w22]]],
                     "rule_2000_end": 2000 * float(np.prod(1 + rr)), "hold_2000_end": 2000 * float(np.prod(1 + mkt[w22]))}
    res["inversion_2022"] = inv
    res["nber"] = [[str(p), str(t)] for p, t in nber]
    sig.index = sig.index.astype(str)
    sig[sig.index >= "1948-01"].to_csv(HERE / "signals.csv", float_format="%.6g")
    (HERE / "results.json").write_text(json.dumps(res, indent=1, default=str) + "\n")


if __name__ == "__main__":
    main(sys.argv[1])
