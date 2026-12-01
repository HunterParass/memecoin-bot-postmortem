"""Self-test on synthetic prices only (PLAN.md section 7): unit checks of the search code against plain loops, the
false-alarm rate of T1/T2 on random walks, detection of a planted round-number effect, and the trading pipeline on
a null market. Writes selftest.json.

  python -I selftest.py [n_null]
"""
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import engine as E  # noqa: E402
import prepare  # noqa: E402
import study as S  # noqa: E402

T0 = np.datetime64("2021-01-01T00:00")


def synth(n_days, sigma_d, p0, seed, crypto=True, planted=0.0, spacing=1000.0):
    rng = np.random.default_rng(seed)
    if crypto:
        bpd, sub = 288, 5
    else:
        bpd, sub = 1, 8
    n = n_days * bpd
    s = sigma_d / np.sqrt(bpd * sub)
    if planted <= 0:
        x = np.log(p0) + np.cumsum(rng.normal(0, s, n * sub))
        path = np.exp(x).reshape(n, sub)
        c = path[:, -1]
        o = np.r_[p0, c[:-1]]
        h = np.maximum(path.max(axis=1), o)
        lo = np.minimum(path.min(axis=1), o)
    else:
        # Osler's take-profit story: the first touch of a round level after a real approach (the plan's arming,
        # with X = 0.5 sigma) turns the price back with probability `planted`; the path is then pushed away until
        # it is X back on the approach side.
        sb = sigma_d / np.sqrt(bpd)
        X = 0.5 * sigma_d
        inc = rng.normal(0, sb, n)
        u = rng.uniform(size=n)
        wick = np.abs(rng.normal(0, sb * 0.5, (n, 2)))
        K = int(p0 * 50 / spacing) + 10
        armed_up = np.zeros(K, bool)
        armed_dn = np.zeros(K, bool)
        c = np.empty(n)
        h = np.empty(n)
        lo = np.empty(n)
        prev, forced, target = p0, 0, 0.0
        for i in range(n):
            touched = None
            if forced:
                new = prev * np.exp(forced * abs(inc[i]))
                if (forced < 0 and new <= target) or (forced > 0 and new >= target):
                    forced = 0
            else:
                new = prev * np.exp(inc[i])
                a, b = int(np.floor(prev / spacing)), int(np.floor(new / spacing))
                if a != b and 0 < max(a, b) < K:
                    k = max(a, b)
                    L = spacing * k
                    d = 1 if new > prev else -1
                    arm = armed_up if d == 1 else armed_dn
                    if arm[k]:
                        arm[k] = False
                        if u[i] < planted:
                            new = L * L / new
                            touched = L
                            forced, target = -d, L * (1 - d * X)
            c[i] = new
            kmin = int(np.ceil(new / (spacing * (1 - X))))
            kmax = int(np.floor(new / (spacing * (1 + X))))
            armed_up[max(kmin, 0):] = True
            armed_dn[:max(min(kmax + 1, K), 0)] = True
            hi_, lo_ = max(prev, new) * np.exp(wick[i, 0]), min(prev, new) * np.exp(-wick[i, 1])
            if touched is not None:
                hi_, lo_ = max(hi_, touched), min(lo_, touched)
            h[i], lo[i] = hi_, lo_
            prev = new
        o = np.r_[p0, c[:-1]]
    step = np.timedelta64(5, "m") if crypto else np.timedelta64(1, "D")
    t = T0 + np.arange(n) * step
    if not crypto:
        t = t.astype("datetime64[m]")
    sig, _, _ = prepare.sigma_per_bar(t.astype("datetime64[D]"), c)
    return t, o, h, lo, c, sig


def unit_checks(rng):
    out = {}
    x = rng.normal(size=5000).cumsum()
    tmin, tmax = E.build(x, "min"), E.build(x, "max")
    st = rng.integers(0, 5000, 400)
    th = rng.normal(size=400) * 20
    got_le, got_ge = E.next_le(tmin, st, th), E.next_ge(tmax, st, th)
    bad = 0
    for k in range(400):
        w = np.flatnonzero(x[st[k]:] <= np.float32(th[k]))
        ref = st[k] + w[0] if len(w) else 5000
        bad += (min(got_le[k], 5000) != ref)
        w = np.flatnonzero(x[st[k]:] >= np.float32(th[k]))
        ref = st[k] + w[0] if len(w) else 5000
        bad += (min(got_ge[k], 5000) != ref)
    out["next_index_mismatches"] = int(bad)
    # touches and races against plain loops
    t, o, h, lo, c, sig = synth(120, 0.03, 30000.0, 7)
    A = E.Asset("SYN", t, o, h, lo, c, sig, crypto=True)
    kappa = 0.5
    tab = S.event_tables(A, kappa, {"R": (1000.0, 0.0)})["R"]
    X = kappa * sig
    ref = []
    for L in E.grid_levels(A, 1000.0, 0.0):
        for d in (1, -1):
            armed = False
            for i in range(A.n):
                if not np.isfinite(X[i]):
                    continue
                if armed:
                    hit = h[i] >= L * (1 - X[i] / 10) if d == 1 else lo[i] <= L * (1 + X[i] / 10)
                    if hit:
                        armed = False
                        if i >= A.first_event:
                            ref.append((i, L, d))
                        continue
                else:
                    armed = c[i] <= L * (1 - X[i]) if d == 1 else c[i] >= L * (1 + X[i])
    ref.sort()
    got = sorted(zip(tab["touch"]["bar"].tolist(), tab["touch"]["lev"].tolist(), tab["touch"]["dir"].tolist()))
    out["touch_events_loop"] = len(ref)
    out["touch_events_engine"] = len(got)
    out["touch_events_match"] = bool([(a, round(b, 6), int(cc)) for a, b, cc in ref] ==
                                     [(a, round(b, 6), int(cc)) for a, b, cc in got])
    bad = 0
    for (i, L, d), res in zip(got, tab["touch"]["out"][np.lexsort((tab["touch"]["lev"], tab["touch"]["bar"]))]):
        Xe = X[i]
        r = -1
        for j in range(i, A.hz[i] + 1):
            if c[j] >= L * (1 + Xe):
                r = 0 if d == 1 else 1
                break
            if c[j] <= L * (1 - Xe):
                r = 1 if d == 1 else 0
                break
        if r == -1 and A.t[-1] < A.t[i] + 3 * E.DAY:
            r = -2
        bad += (r != res)
    out["race_mismatches"] = int(bad)
    return out


def t12(A, days, starts):
    tab = S.event_tables(A, 0.5, S.fine_grids("BTC"))
    a1 = {"SYN": S.t1_arrays(tab, days, ["R"], list(S.CTRL))}
    a2 = {"SYN": S.t2_arrays(tab, days, ["R"], list(S.CTRL), 60)}
    p1 = E.pvals(S.t1_stat(a1), S.t1_boot(a1, starts))
    p2 = E.pvals(S.t2_stat(a2), S.t2_boot(a2, starts))
    nt = int(sum(((tab[g]["touch"]["out"] >= 0).sum()) for g in ["R"]))
    return p1, p2, nt


def main():
    n_null = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    rng = np.random.default_rng(1)
    res = {"unit": unit_checks(rng)}
    print(res["unit"], flush=True)
    n_days = 1095
    days = S.period_days(str(T0)[:10], str(T0 + (n_days - 1) * E.DAY)[:10])
    starts = E.boot_starts(len(days), n_boot=2000)
    nulls = []
    t_start = time.time()
    for k in range(n_null):
        t, o, h, lo, c, sig = synth(n_days, 0.03, 30000.0, 100 + k)
        A = E.Asset("SYN", t, o, h, lo, c, sig, crypto=True)
        p1, p2, nt = t12(A, days, starts)
        nulls.append({"t1": p1["stat"], "t1_p": p1["p_centred"], "t2": p2["stat"], "t2_p": p2["p_centred"],
                      "round_touches": nt})
        print(k, round(p1["stat"], 4), round(p1["p_centred"], 3), round(p2["stat"], 4), round(p2["p_centred"], 3),
              nt, f"{time.time() - t_start:.0f}s", flush=True)
    t1p = np.array([r["t1_p"] for r in nulls])
    t2p = np.array([r["t2_p"] for r in nulls])
    res["null"] = {"n": n_null, "t1_mean": float(np.mean([r["t1"] for r in nulls])),
                   "t1_sd": float(np.std([r["t1"] for r in nulls])),
                   "t2_mean": float(np.mean([r["t2"] for r in nulls])),
                   "t2_sd": float(np.std([r["t2"] for r in nulls])),
                   "t1_reject_05": int((t1p < 0.05).sum()), "t1_reject_01": int((t1p < 0.01).sum()),
                   "t2_reject_05": int((t2p < 0.05).sum()), "t2_reject_01": int((t2p < 0.01).sum()),
                   "runs": nulls}
    t, o, h, lo, c, sig = synth(n_days, 0.03, 30000.0, 999, planted=0.2)
    A = E.Asset("SYN", t, o, h, lo, c, sig, crypto=True)
    p1, p2, nt = t12(A, days, starts)
    res["planted"] = {"t1": p1, "t2": p2, "round_touches": nt, "detected": bool(p1["p_centred"] < 0.01)}
    print("planted", p1, flush=True)
    # trading pipeline on a null market: 3 crypto-like and 2 ETF-like random walks
    assets = {}
    for j, (a, cr, sd, p0) in enumerate((("BTC", True, 0.03, 30000.0), ("ETH", True, 0.04, 2000.0),
                                          ("SOL", True, 0.05, 100.0), ("SPY", False, 0.01, 400.0),
                                          ("QQQ", False, 0.013, 300.0))):
        t, o, h, lo, c, sig = synth(n_days if cr else 750, sd, p0, 500 + j, crypto=cr)
        assets[a] = E.Asset(a, t, o, h, lo, c, sig, crypto=cr)
    rf = np.zeros(len(days))
    trade = {}
    for rule in ("R1", "R2"):
        ports = {}
        for g in ("R",) + S.CTRL:
            sl = []
            for a, A in assets.items():
                tab = S.event_tables(A, 0.5, {g: S.fine_grids(a)[g]})
                sl.append(S.sleeve(A, 0.5, S.rule_entries(tab[g], rule), days, rf, common.COST[a],
                                   np.datetime64(T0))[0])
            ports[g] = E.portfolio(sl)
        ctrl = np.mean([ports[g] for g in S.CTRL], axis=0)
        sa = E.pvals(ports["R"].mean(), E.boot_sum(ports["R"], starts) / E.boot_days(starts))
        sb = E.pvals((ports["R"] - ctrl).mean(), E.boot_sum(ports["R"] - ctrl, starts) / E.boot_days(starts))
        trade[rule] = {"a": sa, "b": sb, "passes": bool(sa["p_centred"] < 0.01 and sb["p_centred"] < 0.01
                                                        and sa["stat"] > 0 and sb["stat"] > 0),
                       "round_perf": E.perf(ports["R"], rf)}
        print(rule, trade[rule]["passes"], round(sa["stat"] * 365, 4), round(sb["stat"] * 365, 4), flush=True)
    res["trading_null"] = trade
    u = res["unit"]
    res["ok"] = bool(u["next_index_mismatches"] == 0 and u["touch_events_match"] and u["race_mismatches"] == 0
                     and res["null"]["t1_reject_05"] <= 3 and res["null"]["t2_reject_05"] <= 3
                     and res["planted"]["detected"] and not any(v["passes"] for v in trade.values()))
    with open(os.path.join(common.HERE, "selftest.json"), "w") as f:
        json.dump(res, f, indent=1)
    print("ok", res["ok"])


if __name__ == "__main__":
    main()
