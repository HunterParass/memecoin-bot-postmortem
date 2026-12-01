"""The five frozen tests (PLAN.md section 6), their nulls and the bar.

  python -I study.py fit      -> results_fit.json, frozen.json   (fit weeks only: relation report + choices)
  python -I study.py score    -> results_scored.json             (scored weeks, once; needs frozen.json committed)

Weekly portfolio engine: target weights each Monday (signed for long-short), costs on the change from the drifted
weights, forced exits at the last close (fee + 0.50%), cash earning a given weekly rate.
"""
import json
import math
import os
import subprocess
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I leaves the script's folder off the path
from common import HERE, SCRATCH, dump, load  # noqa: E402

PANEL = SCRATCH / "panel" / "panel.npz"
SCORE_START = "2024-01-01"     # first scored decision; fit = decisions before it
FEE_SPOT, FEE_PERP, FORCED_SLIP = 0.0010, 0.0005, 0.0050
K = 5
ALPHA = 0.05 / K
NBOOT, NRAND, BLOCK = 10_000, 10_000, 4
SEED = 20261201
WPY = 365.25 / 7
MIN_XS = 6


def slip(vol):
    return np.where(vol >= 1e8, 0.0005, np.where(vol >= 2e7, 0.0010, 0.0025))


def load_panel():
    P = dict(np.load(PANEL))
    P["coins"] = [str(c) for c in P["coins"]]
    P["decs"] = [str(d) for d in P["decs"]]
    return P


# ---------------------------------------------------------------- engine

def run(w, r, forced, side, fee, cash, mode="long", funding=None):
    """Net weekly returns for target weights w (T x N). mode 'long': 1 - sum(w) is cash earning `cash`;
    'ls': w are signed notionals on capital held as margin earning `cash`. Returns (R, turnover, new_names)."""
    T, N = w.shape
    h = np.zeros(N)
    R, turn, new = np.zeros(T), np.zeros(T), np.zeros(T, int)
    for t in range(T):
        wt = w[t]
        tr = np.abs(wt - h)
        c = float((tr * side[t]).sum())
        rt = np.nan_to_num(r[t])
        ft = forced[t] & (wt != 0)
        fc = float((np.abs(wt) * ft * (fee + FORCED_SLIP)).sum())
        if mode == "long":
            g = float((wt * rt).sum() + (1 - wt.sum()) * cash[t])
        else:
            g = float((wt * rt).sum() - (wt * np.nan_to_num(funding[t])).sum() + cash[t])
        R[t] = (1 - c) * (1 + g - fc) - 1
        turn[t] = tr.sum()
        new[t] = int(((wt != 0) & (h == 0)).sum())
        h = np.where(ft, 0.0, wt * (1 + rt) / (1 + g)) if (1 + g) > 0 else np.zeros(N)
    return R, turn, new


def logg(R):
    return np.log1p(R)


def stats(R, tb):
    lg = logg(R)
    v = np.exp(np.cumsum(lg))
    dd = float((v / np.maximum.accumulate(np.r_[1.0, v])[1:] - 1).min())
    ex = R - tb
    sd = ex.std(ddof=1)
    return {"weeks": int(len(R)), "growth_total": float(np.exp(lg.sum()) - 1),
            "yearly": float(np.exp(lg.mean() * WPY) - 1), "worst_fall": dd,
            "sharpe": float(ex.mean() / sd * math.sqrt(WPY)) if sd > 0 else None,
            "usd_2000": float(2000 * np.exp(lg.sum()))}


# ---------------------------------------------------------------- rules

def m_of(n, q):
    return max(1, int(math.floor(n * q + 0.5)))


def rank_order(score, idx):
    """idx sorted by score ascending, ties by coin index (coins are alphabetical)."""
    return idx[np.lexsort((idx, score[idx]))]


def w_btc_timing(P, s, ratio, btc):
    J = P["J8"][:, btc]
    out = J >= math.log(ratio) if s > 0 else J <= -math.log(ratio)
    w = np.zeros_like(P["J8"])
    w[:, btc] = np.where(out, 0.0, 1.0)
    return w


def w_hold(P, n_idx):
    w = np.zeros_like(P["J8"])
    w[:, n_idx] = 1.0
    return w


def w_ew(P):
    U = P["universe"]
    n = U.sum(1, keepdims=True)
    return np.where(U, 1.0 / np.maximum(n, 1), 0.0)


def w_xs(P, s, q, base):
    J, U = P[f"J{base}"], P["universe"]
    w = np.zeros_like(J)
    for t in range(len(J)):
        idx = np.nonzero(U[t])[0]
        if len(idx) < MIN_XS:
            w[t, idx] = 1.0 / max(len(idx), 1)
            continue
        o = rank_order(s * J[t], idx)
        m = m_of(len(idx), q)
        w[t, o[:m]] = 1.0 / m
    return w


def perp_universe(P):
    return (P["universe"] & P["ok_perp"] & ~np.isnan(P["funding"]) & ~np.isnan(P["r_perp"]))


def w_ls(P, s, q=1 / 3, base=8):
    J, PU = P[f"J{base}"], perp_universe(P)
    w = np.zeros_like(J)
    for t in range(len(J)):
        idx = np.nonzero(PU[t])[0]
        if len(idx) < MIN_XS:
            continue
        o = rank_order(s * J[t], idx)
        m = m_of(len(idx), q)
        w[t, o[:m]] = 0.5 / m
        w[t, o[-m:]] = -0.5 / m
    return w


def spot_run(P, w, sl, cash, mult=1.0):
    side = (FEE_SPOT + slip(P["vol28"][sl])) * mult
    return run(w[sl], P["r_spot"][sl], P["forced"][sl], side, FEE_SPOT * mult, cash)


def perp_run(P, w, sl, mult=1.0):
    side = (FEE_PERP + slip(P["vol28"][sl])) * mult
    zero = np.zeros(sl.stop - sl.start)
    r = np.where(w[sl] != 0, P["r_perp"][sl], 0.0)
    return run(w[sl], r, P["forced_perp"][sl], side, FEE_PERP * mult, zero, mode="ls", funding=P["funding"][sl])


# ---------------------------------------------------------------- tests

def build(P, test, sl, mult=1.0):
    """Rule and benchmark weekly returns for one test with its parameters over slice sl."""
    btc = P["coins"].index("BTC")
    tb = P["tbill"][sl]
    kind = test["kind"]
    if kind == "btc":
        w = w_btc_timing(P, test["s"], test["ratio"], btc)
        R = spot_run(P, w, sl, tb, mult)
        B = spot_run(P, w_hold(P, btc), sl, tb, mult)
    elif kind == "xs":
        w = w_xs(P, test["s"], test["q"], test["base"])
        R = spot_run(P, w, sl, np.zeros(len(tb)), mult)
        B = spot_run(P, w_ew(P), sl, np.zeros(len(tb)), mult)
    elif kind == "ls":
        w = w_ls(P, test["s"])
        R = perp_run(P, w, sl, mult)
        B = (tb.copy(), np.zeros(len(tb)), np.zeros(len(tb), int))
    return w, R, B


def score_diff(R, B):
    return float((logg(R[0]) - logg(B[0])).mean())


TEST_NAMES = {
    "T1": "BTC timing, fixed spike level (2x)",
    "T2": "BTC timing, fitted spike level",
    "T3": "Cross-section long-only, fixed (a third, 8-week baseline)",
    "T4": "Long-short perpetuals (thirds), funding paid",
    "T5": "Cross-section long-only, fitted (baseline, share, sign)",
}


def grids():
    return {
        "T1": [{"kind": "btc", "s": s, "ratio": 2.0} for s in (1, -1)],
        "T2": [{"kind": "btc", "s": s, "ratio": r} for s in (1, -1) for r in (2.0, 1.25, 1.5, 3.0)],
        "T3": [{"kind": "xs", "s": s, "q": 1 / 3, "base": 8} for s in (1, -1)],
        "T4": [{"kind": "ls", "s": s} for s in (1, -1)],
        "T5": [{"kind": "xs", "s": s, "q": q, "base": b} for s in (1, -1) for b in (8, 4, 13)
               for q in (1 / 3, 1 / 5, 1 / 2)],
    }


def ls_start(P, sl_end):
    PU = perp_universe(P)
    ok = np.nonzero(PU[:sl_end].sum(1) >= MIN_XS)[0]
    return int(ok[0]) if len(ok) else sl_end


# ---------------------------------------------------------------- fit-period relation

def spearman(a, b):
    ra, rb = np.argsort(np.argsort(a)), np.argsort(np.argsort(b))
    return float(np.corrcoef(ra, rb)[0, 1])


def nw_t(x, lags=4):
    x = np.asarray(x, float)
    x = x[~np.isnan(x)]
    n, m = len(x), x.mean()
    e = x - m
    v = (e @ e) / n
    for k in range(1, lags + 1):
        v += 2 * (1 - k / (lags + 1)) * (e[k:] @ e[:-k]) / n
    return float(m / math.sqrt(v / n)) if v > 0 else None


def relation(P, sl):
    btc = P["coins"].index("BTC")
    J, r, U = P["J8"][sl], P["r_spot"][sl], P["universe"][sl]
    out = {}
    jb, rb = J[:, btc], r[:, btc]
    edges = [-np.inf, -math.log(2), -math.log(1.25), math.log(1.25), math.log(2), np.inf]
    names = ["J <= -ln2 (views halved)", "-ln2 < J <= -ln1.25", "-ln1.25 < J < ln1.25 (steady)",
             "ln1.25 <= J < ln2", "J >= ln2 (views doubled)"]
    rows = []
    for i, nm in enumerate(names):
        lo, hi = edges[i], edges[i + 1]
        mk = (jb > lo) & (jb <= hi) if i < 2 else ((jb > lo) & (jb < hi) if i == 2 else (jb >= lo) & (jb < hi))
        x = rb[mk]
        rows.append({"bucket": nm, "weeks": int(mk.sum()), "mean_next_week": float(x.mean()) if len(x) else None,
                     "median_next_week": float(np.median(x)) if len(x) else None,
                     "share_up": float((x > 0).mean()) if len(x) else None})
    out["btc_buckets"] = rows
    out["btc_corr_J_next"] = spearman(jb, rb)
    terc, quin, ic, ic_past, ic_abs = [], [], [], [], []
    for t in range(J.shape[0]):
        idx = np.nonzero(U[t])[0]
        if len(idx) < MIN_XS:
            continue
        o = rank_order(J[t], idx)
        ew = r[t, idx].mean()
        m = m_of(len(idx), 1 / 3)
        terc.append([r[t, o[:m]].mean() - ew, r[t, o[m:-m]].mean() - ew if len(idx) > 2 * m else np.nan,
                     r[t, o[-m:]].mean() - ew])
        if len(idx) >= 10:
            g = np.array_split(o, 5)
            quin.append([r[t, gg].mean() - ew for gg in g])
        ic.append(spearman(J[t, idx], r[t, idx]))
        pst = P["past1"][sl][t, idx]
        ok = ~np.isnan(pst)
        if ok.sum() >= MIN_XS:
            ic_past.append(spearman(J[t, idx][ok], pst[ok]))
            ic_abs.append(spearman(J[t, idx][ok], np.abs(pst[ok])))
    terc, quin = np.array(terc), np.array(quin)
    out["xs_weeks"] = int(len(terc))
    out["xs_terciles"] = [{"group": g, "mean_vs_universe": float(np.nanmean(terc[:, i])),
                           "nw_t": nw_t(terc[:, i])} for i, g in enumerate(["lowest J", "middle", "highest J"])]
    lmh = terc[:, 0] - terc[:, 2]
    out["xs_low_minus_high"] = {"mean": float(np.nanmean(lmh)), "nw_t": nw_t(lmh)}
    out["xs_quintile_weeks"] = int(len(quin))
    qn = ["Q1 lowest J", "Q2", "Q3", "Q4", "Q5 highest J"]
    out["xs_quintiles"] = [{"group": qn[i], "mean_vs_universe": float(quin[:, i].mean()), "nw_t": nw_t(quin[:, i])}
                           for i in range(5)] if len(quin) else []
    out["xs_rank_corr_J_next_week"] = {"mean": float(np.mean(ic)), "nw_t": nw_t(ic)}
    out["xs_rank_corr_J_past_week_return"] = float(np.mean(ic_past))
    out["xs_rank_corr_J_abs_past_week_return"] = float(np.mean(ic_abs))
    out["btc_rank_corr_J_past_week_return"] = spearman(jb[~np.isnan(P["past1"][sl][:, btc])],
                                                       P["past1"][sl][:, btc][~np.isnan(P["past1"][sl][:, btc])])
    return out


def fit():
    P = load_panel()
    ts = P["decs"].index(SCORE_START)
    sl = slice(0, ts)
    res = {"fit_weeks": [P["decs"][0], P["decs"][ts - 1]], "relation": relation(P, sl), "grids": {}}
    frozen = {}
    for name, grid in grids().items():
        s0 = ls_start(P, ts) if name == "T4" else 0
        ssl = slice(s0, ts)
        rows = []
        for test in grid:
            w, R, B = build(P, test, ssl)
            rows.append({"test": test, "mean_weekly_log_diff": score_diff(R, B), "rule": stats(R[0], P["tbill"][ssl]),
                         "benchmark": stats(B[0], P["tbill"][ssl]),
                         "weeks_out_of_btc": int((w[ssl, P["coins"].index("BTC")] == 0).sum())
                         if test["kind"] == "btc" else None})
        best = max(range(len(rows)), key=lambda i: (rows[i]["mean_weekly_log_diff"], -i))  # ties: listed order
        res["grids"][name] = {"from": P["decs"][s0], "rows": rows}
        frozen[name] = dict(rows[best]["test"], name=TEST_NAMES[name])
    res["universe_size_fit"] = {"median": float(np.median(P["universe"][sl].sum(1))),
                                "min": int(P["universe"][sl].sum(1).min()),
                                "max": int(P["universe"][sl].sum(1).max())}
    dump(res, HERE / "results_fit.json")
    dump({"note": "Chosen on the fit weeks only (best mean weekly log return against each test's benchmark; ties go "
                  "to the order listed: reversal first, then the fixed values). k = 5; bar P < 0.01.",
          "score_start": SCORE_START, "last_decision": P["decs"][-1], "tests": frozen}, HERE / "frozen.json")
    print(json.dumps(frozen, indent=1))


# ---------------------------------------------------------------- nulls and bootstrap

def block_boot(d, rng, n=NBOOT, block=BLOCK):
    """Circular block bootstrap of the mean of d: (P that the mean is <= 0, recentred P)."""
    T = len(d)
    nb = int(math.ceil(T / block))
    starts = rng.integers(0, T, size=(n, nb))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]).reshape(n, -1)[:, :T] % T
    means = d[idx].mean(1)
    cen = (d - d.mean())[idx].mean(1)
    return float((means <= 0).mean()), float((cen >= d.mean()).mean())


def runs_of(o):
    out, cur, n = [], o[0], 0
    for x in o:
        if x == cur:
            n += 1
        else:
            out.append((cur, n))
            cur, n = x, 1
    out.append((cur, n))
    return out


def random_timing(o, rb, tb, rng, n=NRAND, cost=FEE_SPOT + 0.0005):
    """Spell-shuffled out-of-BTC paths: same spells, lengths, starting state and switches. Log growth each."""
    rs = runs_of(list(o))
    ins = [L for s, L in rs if not s]
    outs = [L for s, L in rs if s]
    states = [s for s, L in rs]
    res = np.empty(n)
    nsw = len(rs) - 1 + (0 if o[0] else 1)  # switches incl. the first buy when starting in BTC
    c = nsw * math.log(1 - cost)
    for k in range(n):
        pi, po = list(rng.permutation(ins)), list(rng.permutation(outs))
        path = np.concatenate([np.full(pi.pop() if not s else po.pop(), s) for s in states])
        res[k] = np.log1p(np.where(path, tb, rb)).sum() + c
    return res


def random_sets(held, U, rng, n=NRAND, exclude=None):
    """Random holdings matching the rule's count and new names each week. held, U: T x N bool.
    exclude: optional (n x T x N) bool array of names not allowed (e.g. the other leg). Returns n x T x N bool."""
    T, N = held.shape
    H = np.zeros((n, T, N), bool)
    prev = np.zeros((n, N), bool)
    prev_rule = np.zeros(N, bool)
    for t in range(T):
        m = int(held[t].sum())
        s = int((held[t] & ~prev_rule).sum())
        prev_rule = held[t]
        avail = np.broadcast_to(U[t], (n, N)).copy()
        if exclude is not None:
            avail &= ~exclude[:, t, :]
        keep = prev & avail
        nk = keep.sum(1)
        add = np.full(n, s)
        drop = nk + add - m
        neg = drop < 0
        add[neg] = m - nk[neg]
        drop[neg] = 0
        over = drop > nk
        drop[over] = nk[over]
        add[over] = m
        key = rng.random((n, N))
        kk = np.where(keep, key, np.inf)
        rk = np.argsort(np.argsort(kk, axis=1), axis=1)
        keep2 = keep & (rk >= drop[:, None])
        cand = avail & ~prev
        key2 = np.where(cand, rng.random((n, N)), np.inf)
        rk2 = np.argsort(np.argsort(key2, axis=1), axis=1)
        need = m - keep2.sum(1)
        new = cand & (rk2 < need[:, None])
        cur = keep2 | new
        short = m - cur.sum(1)  # not enough new names: refill from dropped ones
        if (short > 0).any():
            cand3 = avail & ~cur
            key3 = np.where(cand3, rng.random((n, N)), np.inf)
            rk3 = np.argsort(np.argsort(key3, axis=1), axis=1)
            cur |= cand3 & (rk3 < short[:, None])
        H[:, t, :] = cur
        prev = cur
    return H


def run_many(Wp, r, forced, side, fee, cash, mode="long", funding=None):
    """The engine across many paths at once: Wp is n x T x N. Returns n log growths."""
    n, T, N = Wp.shape
    h = np.zeros((n, N))
    lg = np.zeros(n)
    for t in range(T):
        wt = Wp[:, t, :]
        c = (np.abs(wt - h) * side[t][None, :]).sum(1)
        rt = np.nan_to_num(r[t])[None, :]
        ft = forced[t][None, :] & (wt != 0)
        fc = (np.abs(wt) * ft * (fee + FORCED_SLIP)).sum(1)
        if mode == "long":
            g = (wt * rt).sum(1) + (1 - wt.sum(1)) * cash[t]
        else:
            g = (wt * rt).sum(1) - (wt * np.nan_to_num(funding[t])[None, :]).sum(1) + cash[t]
        lg += np.log((1 - c) * (1 + g - fc))
        h = np.where(ft, 0.0, wt * (1 + rt) / (1 + g)[:, None])
    return lg


def null_paths(P, test, w, sl, rng, n=NRAND, chunk=1000):
    """Log growth of n random paths (in chunks, to stay well under the memory limit)."""
    tb = P["tbill"][sl]
    if test["kind"] == "btc":
        btc = P["coins"].index("BTC")
        o = w[sl, btc] == 0
        return random_timing(o, P["r_spot"][sl, btc], tb, rng, n)
    return np.concatenate([null_chunk(P, test, w, sl, rng, min(chunk, n - i)) for i in range(0, n, chunk)])


def null_chunk(P, test, w, sl, rng, n):
    tb = P["tbill"][sl]
    if test["kind"] == "xs":
        held = w[sl] > 0
        H = random_sets(held, P["universe"][sl], rng, n)
        cnt = H.sum(2, keepdims=True)
        Wp = np.where(H, 1.0 / np.maximum(cnt, 1), 0.0)
        side = FEE_SPOT + slip(P["vol28"][sl])
        return run_many(Wp, P["r_spot"][sl], P["forced"][sl], side, FEE_SPOT, np.zeros(len(tb)))
    PU = perp_universe(P)[sl]
    L = random_sets(w[sl] > 0, PU, rng, n)
    S = random_sets(w[sl] < 0, PU, rng, n, exclude=L)
    Wp = np.where(L, 0.5 / np.maximum(L.sum(2, keepdims=True), 1), 0.0) - \
        np.where(S, 0.5 / np.maximum(S.sum(2, keepdims=True), 1), 0.0)
    side = FEE_PERP + slip(P["vol28"][sl])
    r = np.nan_to_num(P["r_perp"][sl])
    return run_many(Wp, r, P["forced_perp"][sl], side, FEE_PERP, np.zeros(len(tb)), mode="ls",
                    funding=P["funding"][sl])


def plain_trades(test, w, sl, P, R):
    """Average coins bought or sold a week (names in or out), and turnover."""
    ww = w[sl]
    prev = np.vstack([np.zeros((1, ww.shape[1])), ww[:-1]])
    changes = ((ww != 0) != (prev != 0)).sum(1)
    return {"names_in_or_out_per_week": float(changes.mean()), "turnover_per_week": float(R[1].mean()),
            "weeks_with_any_change": float((changes > 0).mean())}


def frozen_is_committed():
    try:
        st = subprocess.run(["git", "-C", str(HERE), "status", "--porcelain", "frozen.json"], capture_output=True,
                            text=True, check=True).stdout.strip()
        tracked = subprocess.run(["git", "-C", str(HERE), "ls-files", "frozen.json"], capture_output=True,
                                 text=True, check=True).stdout.strip()
        return st == "" and tracked != ""
    except Exception:
        return False


def score():
    if not frozen_is_committed():
        sys.exit("frozen.json must be committed (and unchanged) before the scored run")
    P = load_panel()
    fz = load(HERE / "frozen.json")["tests"]
    ts = P["decs"].index(SCORE_START)
    T = len(P["decs"])
    sl = slice(ts, T)
    tb = P["tbill"][sl]
    rng = np.random.default_rng(SEED)
    btc = P["coins"].index("BTC")
    out = {"scored_weeks": [P["decs"][ts], P["decs"][-1]], "n_weeks": T - ts, "tests": {}}
    sl_all = sl
    for name, test in fz.items():
        # T4 ends with the last week the funding archive covers (PLAN Amendments)
        sl = slice(ts, int(P["fund_last_t"]) + 1) if test["kind"] == "ls" else sl_all
        tb = P["tbill"][sl]
        w, R, B = build(P, test, sl)
        d = logg(R[0]) - logg(B[0])
        pb, prc = block_boot(d, rng)
        sens = {f"block_{b}": block_boot(d, rng, block=b)[0] for b in (2, 8)}
        w2, R2, B2 = build(P, test, sl, mult=2.0)
        sens["costs_doubled_mean_weekly_log_diff"] = score_diff(R2, B2)
        sens["costs_doubled_P"] = block_boot(logg(R2[0]) - logg(B2[0]), rng)[0]
        best2 = np.argsort(logg(R[0]))[-2:]
        keep = np.setdiff1d(np.arange(len(d)), best2)
        sens["without_best_2_weeks"] = {"rule_growth": float(np.exp(logg(R[0])[keep].sum()) - 1),
                                        "benchmark_growth": float(np.exp(logg(B[0])[keep].sum()) - 1)}
        if test["kind"] == "xs":
            Bb = spot_run(P, w_hold(P, btc), sl, tb)
            sens["vs_btc"] = {"mean_weekly_log_diff": float((logg(R[0]) - logg(Bb[0])).mean()),
                              "P": block_boot(logg(R[0]) - logg(Bb[0]), rng)[0], "btc": stats(Bb[0], tb)}
        nul = null_paths(P, test, w, sl, rng)
        own = float(logg(R[0]).sum())
        p_rand = float((nul >= own - 1e-12).mean())
        passed = (pb < ALPHA) and (p_rand < ALPHA) and d.mean() > 0
        extra = {}
        if test["kind"] == "btc":
            o = w[sl, btc] == 0
            extra = {"weeks_out": int(o.sum()), "switches": int(np.abs(np.diff(o.astype(int))).sum())}
        if test["kind"] == "ls":
            PU = perp_universe(P)[sl]
            extra = {"weeks_trading": int((np.abs(w[sl]).sum(1) > 0).sum()),
                     "perp_universe_median": float(np.median(PU.sum(1))),
                     "funding_paid_total": float((w[sl] * np.nan_to_num(P["funding"][sl])).sum())}
        out["tests"][name] = {
            "test": test, "decisions": [P["decs"][sl.start], P["decs"][sl.stop - 1]],
            "rule": stats(R[0], tb), "benchmark": stats(B[0], tb),
            "mean_weekly_log_diff": float(d.mean()), "P_bootstrap": pb, "P_bootstrap_recentred": prc,
            "random_null": {"P_share_at_least_as_good": p_rand, "median_growth": float(np.exp(np.median(nul)) - 1),
                            "p05_growth": float(np.exp(np.quantile(nul, 0.05)) - 1),
                            "p95_growth": float(np.exp(np.quantile(nul, 0.95)) - 1)},
            "passes": bool(passed), "trades": plain_trades(test, w, sl, P, R), "sensitivity": sens, **extra}
        print(name, "rule", round(out["tests"][name]["rule"]["growth_total"], 4), "bench",
              round(out["tests"][name]["benchmark"]["growth_total"], 4), "P", round(pb, 4), "Prand", round(p_rand, 4),
              "PASS" if passed else "no", flush=True)
    # the owner's other options over the same weeks
    sl = sl_all
    tb = P["tbill"][sl]
    sol = P["coins"].index("SOL")
    opts = {"T-bills": stats(tb, tb), "hold BTC": stats(spot_run(P, w_hold(P, btc), sl, tb)[0], tb),
            "equal-weight universe": stats(spot_run(P, w_ew(P), sl, np.zeros(len(tb)))[0], tb)}
    Rs = spot_run(P, w_hold(P, sol), sl, tb)[0]
    opts["hold SOL"] = stats(Rs, tb)
    opts["SOL staked (~5% a year added)"] = stats((1 + Rs) * (1.05 ** (1 / WPY)) - 1, tb)
    out["options"] = opts
    out["spy"] = spy_stats(P["decs"][ts], P["decs"][-1])
    dump(out, HERE / "results_scored.json")


def spy_stats(first_dec, last_dec):
    """SPY with dividends (Yahoo's adjusted close) from the last close before the first scored Monday to the last
    close before the week after the last decision (comparison only)."""
    from datetime import date, datetime, timedelta, timezone
    f = SCRATCH / "spy" / "spy.json"
    if not f.exists():
        return None
    j = json.loads(f.read_text())["chart"]["result"][0]
    days = [datetime.fromtimestamp(t, tz=timezone.utc).date() for t in j["timestamp"]]
    adj = np.array(j["indicators"]["adjclose"][0]["adjclose"], float)
    a, b = date.fromisoformat(first_dec), date.fromisoformat(last_dec) + timedelta(days=7)
    idx = [i for i, d in enumerate(days) if d < b and not np.isnan(adj[i])]
    i0 = max(i for i in idx if days[i] < a)
    path = adj[[i for i in idx if i >= i0]]
    g = path[-1] / path[0]
    yrs = (b - a).days / 365.25
    return {"from_close": str(days[i0]), "to_close": str(days[idx[-1]]), "usd_2000": float(2000 * g),
            "yearly": float(g ** (1 / yrs) - 1), "worst_fall": float((path / np.maximum.accumulate(path) - 1).min())}


if __name__ == "__main__":
    {"fit": fit, "score": score}[sys.argv[1]]()
