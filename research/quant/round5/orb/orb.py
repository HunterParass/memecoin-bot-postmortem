"""The opening-range study's analysis (PLAN.md sections 4-9).

  python -I orb.py --work WORK --stage train   --out DIR   # training days only; freezes the filters
  python -I orb.py --work WORK --stage holdout --out DIR   # scores the holdout once, plus the second reading

Trades are at 1x: a trade's notional equals the account, returns are fractions of it. Everything is net of the
PLAN.md costs unless named gross.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

INSTS = ["SPY", "QQQ", "BTC", "SOL"]
ETF = {"SPY", "QQQ"}
HOLD_FROM, HOLD_TO = "2024-12-01", "2026-11-27"
PAPER_A = ("2016-01-01", "2023-02-17")
PUB_A = "2023-04-10"
K = 54
BAR = 0.05 / K
B = 20_000
SEED = 20261130

COSTS = {
    # per side: slip (fraction), extra slip on stop exits, commission $/share (ETFs) or fee fraction (crypto)
    "paper": {"slip": 0.0, "stop_extra": 0.0, "comm": 0.0005, "fee": 0.0, "funding": False},
    "base": {"slip": 1e-4, "stop_extra": 1e-4, "comm": 0.0035, "fee": 0.0, "funding": True},
    "double": {"slip": 2e-4, "stop_extra": 2e-4, "comm": 0.007, "fee": 0.0, "funding": True},
}
CRYPTO_COSTS = {
    "gross": {"slip": 0.0, "stop_extra": 0.0, "fee": 0.0, "funding": False},
    "base": {"slip": None, "slip_mult": 1, "stop_extra": 1e-4, "fee": 5e-4, "funding": True},
    "double": {"slip": None, "slip_mult": 2, "stop_extra": 2e-4, "fee": 10e-4, "funding": True},
}
CRYPTO_SLIP = {"BTC": 1e-4, "SOL": 2e-4}


# ---------------------------------------------------------------- data

def load(work: Path, inst: str) -> dict:
    z = np.load(work / f"{inst}.npz")
    d = {k: z[k] for k in z.files}
    d["f"] = pd.read_parquet(work / f"{inst}_days.parquet")
    d["dates"] = d["dates"].astype(str)
    assert (d["f"]["date"].to_numpy() == d["dates"]).all()
    return d


def direction(d: dict, inst: str) -> np.ndarray:
    f = d["f"]
    o, c = f["o"].to_numpy(), f["c5"].to_numpy()
    if inst in ETF:
        o, c = np.round(o, 2), np.round(c, 2)
    return np.sign(c - o).astype(int)


# ---------------------------------------------------------------- the trade engine

def simulate(d: dict, s: np.ndarray, stop: np.ndarray, target: np.ndarray | None) -> dict:
    """Entry at the 9:35 open in direction s (+1/-1); stop and optional target levels; else the close."""
    O, H, L, C = d["O"][:, 5:], d["H"][:, 5:], d["L"][:, 5:], d["C"][:, 5:]
    E = d["O"][:, 5]
    n, m = O.shape
    lng = s > 0
    with np.errstate(invalid="ignore"):
        st_hit = np.where(lng[:, None], L <= stop[:, None], H >= stop[:, None])
        if target is not None:
            tg_hit = np.where(lng[:, None], H >= target[:, None], L <= target[:, None])
        else:
            tg_hit = np.zeros_like(st_hit)
    big = m + 10
    js = np.where(st_hit.any(1), st_hit.argmax(1), big)
    jt = np.where(tg_hit.any(1), tg_hit.argmax(1), big)
    last = np.array([np.flatnonzero(np.isfinite(r))[-1] if np.isfinite(r).any() else 0 for r in C])
    close = C[np.arange(n), last]
    X = close.copy()
    kind = np.zeros(n, dtype=int)            # 0 close, 1 stop, 2 target
    exit_bar = last + 5
    stop_first = (js <= jt) & (js < big)
    tgt_first = (jt < js) & (jt < big)
    r = np.arange(n)
    o_s = O[r, np.clip(js, 0, m - 1)]
    o_t = O[r, np.clip(jt, 0, m - 1)]
    fs = np.where(lng, np.fmin(stop, np.where(np.isfinite(o_s), o_s, stop)),
                  np.fmax(stop, np.where(np.isfinite(o_s), o_s, stop)))
    if target is not None:
        ft = np.where(lng, np.fmax(target, np.where(np.isfinite(o_t), o_t, target)),
                      np.fmin(target, np.where(np.isfinite(o_t), o_t, target)))
        X = np.where(tgt_first, ft, X)
        kind = np.where(tgt_first, 2, kind)
        exit_bar = np.where(tgt_first, jt + 5, exit_bar)
    X = np.where(stop_first, fs, X)
    kind = np.where(stop_first, 1, kind)
    exit_bar = np.where(stop_first, js + 5, exit_bar)
    gross = s * (X - E) / E
    return {"E": E, "X": X, "kind": kind, "exit_bar": exit_bar, "gross": gross}


def costs(d: dict, inst: str, sim: dict, s: np.ndarray, level: str) -> np.ndarray:
    E, X, kind = sim["E"], sim["X"], sim["kind"]
    if inst in ETF:
        c = COSTS[level]
        cost = c["slip"] * 2 + c["stop_extra"] * (kind == 1) + c["comm"] / E + c["comm"] / X
        return cost
    c = CRYPTO_COSTS[level]
    slip = CRYPTO_SLIP[inst] * c["slip_mult"] if c["slip"] is None else c["slip"]
    cost = 2 * (c["fee"] + slip) + c["stop_extra"] * (kind == 1)
    if c["funding"]:
        fi, fr = d["fidx"], d["frate"]
        held = (fi > 5) & (fi <= sim["exit_bar"][:, None])
        cost = cost + s * (fr * held).sum(1)        # longs pay a positive rate, shorts receive it
    return cost


def run_rule(d: dict, inst: str, rule: str, level: str = "base", s: np.ndarray | None = None) -> pd.DataFrame:
    """P1 / P2 / P3 (PLAN.md section 4); s overrides the direction (used by the random-direction null)."""
    f = d["f"]
    E = d["O"][:, 5]
    s0 = direction(d, inst)
    if rule in ("P1", "P2"):
        stop0 = np.where(s0 > 0, f["l5"].to_numpy(), f["h5"].to_numpy())
        dist = s0 * (E - stop0)                      # R in price, from the first candle's own direction
    else:
        dist = 0.05 * f["atr14"].to_numpy()
    valid = (s0 != 0) & np.isfinite(dist) & (dist > 0) & np.isfinite(E)
    s = s0 if s is None else s
    stop = E - s * dist
    target = E + s * 10 * dist if rule == "P1" else None
    sim = simulate(d, s, stop, target)
    net = sim["gross"] - costs(d, inst, sim, s, level)
    out = pd.DataFrame({"date": d["dates"], "s": s, "E": E, "X": sim["X"], "kind": sim["kind"],
                        "gross": sim["gross"], "net": net, "rfrac": dist / E})
    out["R"] = out["net"] / out["rfrac"]
    return out[valid].reset_index(drop=True)


def both_directions(d: dict, inst: str, rule: str, level: str = "base") -> tuple[pd.DataFrame, np.ndarray]:
    """Net returns for long and short on each traded day with the rule's own stop distance (for N1)."""
    real = run_rule(d, inst, rule, level)
    n = len(d["dates"])
    lo = run_rule(d, inst, rule, level, s=np.ones(n, dtype=int)).set_index("date")["net"]
    sh = run_rule(d, inst, rule, level, s=-np.ones(n, dtype=int)).set_index("date")["net"]
    two = np.c_[lo.reindex(real["date"]).to_numpy(), sh.reindex(real["date"]).to_numpy()]
    return real, two


def hold_same_hours(d: dict, inst: str, level: str = "base") -> pd.DataFrame:
    n = len(d["dates"])
    s = np.ones(n, dtype=int)
    E = d["O"][:, 5]
    sim = simulate(d, s, np.full(n, -np.inf), None)
    net = sim["gross"] - costs(d, inst, sim, s, level)
    out = pd.DataFrame({"date": d["dates"], "net": net, "gross": sim["gross"]})
    return out[np.isfinite(E)].reset_index(drop=True)


# ---------------------------------------------------------------- statistics

def boot_p_le0(x: np.ndarray, rng) -> float:
    n = len(x)
    if n < 2:
        return float("nan")
    cnt = 0
    for _ in range(B // 1000):
        idx = rng.integers(0, n, size=(1000, n))
        cnt += int((x[idx].mean(1) <= 0).sum())
    return (cnt + 1) / (B + 1)


def boot_ci(x: np.ndarray, rng, q=(0.025, 0.975)) -> tuple[float, float]:
    n = len(x)
    if n < 2:
        return (float("nan"), float("nan"))
    ms = []
    for _ in range(5):
        idx = rng.integers(0, n, size=(1000, n))
        ms.append(x[idx].mean(1))
    ms = np.concatenate(ms)
    return tuple(float(v) for v in np.quantile(ms, q))


def null_p(two: np.ndarray, obs: float, rng) -> float:
    n = len(two)
    cnt = 0
    for _ in range(B // 1000):
        pick = rng.integers(0, 2, size=(1000, n))
        cnt += int((np.where(pick == 0, two[:, 0], two[:, 1]).mean(1) >= obs).sum())
    return (cnt + 1) / (B + 1)


def subset_p(x_all: np.ndarray, k: int, obs: float, rng) -> float:
    n = len(x_all)
    if k == 0 or k >= n:
        return float("nan")
    cnt = 0
    for _ in range(B // 1000):
        idx = np.argsort(rng.random((1000, n)), axis=1)[:, :k]
        cnt += int((x_all[idx].mean(1) >= obs).sum())
    return (cnt + 1) / (B + 1)


def max_dd(x: np.ndarray) -> float:
    if not len(x):
        return float("nan")
    c = np.cumsum(x)
    return float(np.max(np.maximum.accumulate(np.r_[0, c])[1:] - c))


def describe(t: pd.DataFrame, rng, with_p=True) -> dict:
    x = t["net"].to_numpy()
    n = len(x)
    if n == 0:
        return {"n": 0}
    srt = np.sort(x)
    drop = int(np.ceil(0.01 * n))
    w = x[x > 0]
    lo = x[x <= 0]
    out = {"n": n, "mean_bps": x.mean() * 1e4, "median_bps": float(np.median(x)) * 1e4,
           "mean_wo_top1_bps": srt[:n - drop].mean() * 1e4 if n > drop else float("nan"),
           "win_rate": (x > 0).mean(), "avg_win_bps": w.mean() * 1e4 if len(w) else float("nan"),
           "avg_loss_bps": lo.mean() * 1e4 if len(lo) else float("nan"), "sum_pct": x.sum() * 100,
           "max_dd_pct": max_dd(x) * 100, "gross_mean_bps": t["gross"].mean() * 1e4}
    if "R" in t:
        out["mean_R"] = float(t["R"].mean())
        out["median_rfrac_bps"] = float(t["rfrac"].median() * 1e4)
        out["share_long"] = float((t["s"] > 0).mean())
        out["stops"] = float((t["kind"] == 1).mean())
        out["targets"] = float((t["kind"] == 2).mean())
    if with_p:
        out["p_mean_le0"] = boot_p_le0(x, rng)
        out["ci95_bps"] = [v * 1e4 for v in boot_ci(x, rng)]
    return out


def yearly(t: pd.DataFrame) -> dict:
    y = pd.to_datetime(t["date"]).dt.year
    g = t.groupby(y)["net"]
    return {int(k): {"n": int(v.size), "mean_bps": v.mean() * 1e4, "sum_pct": v.sum() * 100,
                     "win_rate": float((v > 0).mean())} for k, v in g}


def plain_prediction(d: dict, inst: str, mask: np.ndarray, rng) -> dict:
    f = d["f"]
    s = direction(d, inst)
    rest = d["f"]["close"].to_numpy() / d["O"][:, 5] - 1
    g = np.sign(np.round(rest, 10))
    ok = mask & (s != 0) & (g != 0) & np.isfinite(rest)
    s, g, rest = s[ok], g[ok], rest[ok]
    agree = float((s == g).mean())
    pf, pg = (s > 0).mean(), (g > 0).mean()
    chance = pf * pg + (1 - pf) * (1 - pg)
    n = len(s)
    cnt = 0
    for _ in range(B // 1000):
        perm = np.argsort(rng.random((1000, n)), axis=1)
        cnt += int(((s[perm] == g).mean(1) >= agree).sum())
    first_ret = (f["c5"].to_numpy() / f["o"].to_numpy() - 1)[ok]
    rho = pd.Series(first_ret).rank().corr(pd.Series(rest).rank())
    return {"n": n, "agree": agree, "chance": chance, "edge_pp": (agree - chance) * 100,
            "p_perm": (cnt + 1) / (B + 1), "share_up_first": pf, "share_up_rest": pg,
            "rest_after_up_bps": rest[s > 0].mean() * 1e4, "rest_after_down_bps": rest[s < 0].mean() * 1e4,
            "follow_gross_bps": (s * rest).mean() * 1e4, "spearman": rho}


# ---------------------------------------------------------------- filters

def filter_features(d: dict, trades: pd.DataFrame) -> pd.DataFrame:
    f = d["f"].set_index("date").reindex(trades["date"])
    out = pd.DataFrame({"date": trades["date"].to_numpy()})
    out["F1"] = ((f["h5"] - f["l5"]) / f["atr14"]).to_numpy()
    out["F2"] = (f["gap"].to_numpy() * trades["s"].to_numpy())
    out["F3"] = f["weekday"].to_numpy()
    out["F4"] = f["vix_prev"].to_numpy()
    out["F5"] = f["relvol"].to_numpy()
    return out


def fit_filter(name: str, x: np.ndarray, r: np.ndarray) -> dict:
    ok = np.isfinite(x)
    x, r = x[ok], r[ok]
    if name == "F3":
        means = {int(k): float(r[x == k].mean()) for k in range(5) if (x == k).any()}
        keep = [k for k, v in means.items() if v > 0]
        if not keep:
            keep = [max(means, key=means.get)]
        return {"keep_weekdays": sorted(keep), "train_means_bps": {k: v * 1e4 for k, v in means.items()}}
    q1, q2 = np.quantile(x, [1 / 3, 2 / 3])
    opts = {"low2": x <= q2, "high2": x > q1, "low": x <= q1, "high": x > q2}   # larger sets first (ties)
    best, bm = None, -np.inf
    res = {}
    for k, msk in opts.items():
        mval = r[msk].mean() if msk.any() else -np.inf
        res[k] = float(mval * 1e4)
        if mval > bm + 1e-15:
            best, bm = k, mval
    return {"option": best, "q1": float(q1), "q2": float(q2), "train_means_bps": res,
            "train_all_bps": float(r.mean() * 1e4)}


def apply_filter(name: str, rule: dict, x: np.ndarray) -> np.ndarray:
    if name == "F3":
        return np.isin(x, rule["keep_weekdays"])
    q1, q2 = rule["q1"], rule["q2"]
    with np.errstate(invalid="ignore"):
        return {"low2": x <= q2, "high2": x > q1, "low": x <= q1, "high": x > q2}[rule["option"]] & np.isfinite(x)


# ---------------------------------------------------------------- the papers' sizing

def paper_equity(t: pd.DataFrame, d: dict, inst: str, level: str, cap=4.0, risk=0.01, lev3=False,
                 start=25_000.0) -> dict:
    """Paper A's sizing: shares = int(min(risk*A/R$, cap*A/P)). lev3: a 3x daily-reset leg (TQQQ-like)."""
    f = d["f"].set_index("date")
    prev_close = f["close"].shift(1).reindex(t["date"]).to_numpy()
    A = start
    eq, dates, rets = [], [], []
    c = COSTS[level]
    for i, row in enumerate(t.itertuples(index=False)):
        E, X, s, rf = row.E, row.X, row.s, row.rfrac
        if lev3:
            pc = prev_close[i]
            if not np.isfinite(pc):
                continue
            r_e, r_x = E / pc - 1, X / pc - 1
            unit = (1 + 3 * r_x) / (1 + 3 * r_e) - 1          # the 3x leg's move from entry
            notional = min(risk * A / (3 * rf), cap * A)
            comm_bps = c["comm"] / 50.0                       # a $50 share price assumed for the 3x leg
            pnl = notional * (s * unit) - notional * (2 * c["slip"] + c["stop_extra"] * (row.kind == 1) + 2 * comm_bps)
        else:
            Rd = rf * E
            sh = np.floor(min(risk * A / Rd, cap * A / E)) if cap else np.floor(risk * A / Rd)
            pnl = sh * s * (X - E) - sh * 2 * c["comm"] - sh * E * c["slip"] - sh * X * (c["slip"] + c["stop_extra"] * (row.kind == 1))
        rets.append(pnl / A)
        A += pnl
        eq.append(A)
        dates.append(row.date)
    eq = np.array(eq)
    if not len(eq):
        return {}
    peak = np.maximum.accumulate(np.r_[start, eq])[1:]
    yrs = (pd.Timestamp(dates[-1]) - pd.Timestamp(dates[0])).days / 365.25
    return {"start": start, "end": float(A), "total_pct": (A / start - 1) * 100,
            "cagr_pct": ((A / start) ** (1 / yrs) - 1) * 100 if yrs > 0 else float("nan"),
            "max_dd_pct": float(np.max(1 - eq / peak) * 100), "worst_trade_pct": float(np.min(rets) * 100),
            "best_trade_pct": float(np.max(rets) * 100), "n": len(eq),
            "sharpe": float(np.mean(rets) / np.std(rets) * np.sqrt(252)) if np.std(rets) > 0 else float("nan")}


# ---------------------------------------------------------------- stages

def masks(dates: np.ndarray, inst: str) -> dict:
    d = pd.to_datetime(dates)
    hold = (d >= HOLD_FROM) & (d <= HOLD_TO)
    out = {"train": d < HOLD_FROM, "holdout": hold}
    if inst in ETF:
        out["second"] = (d < PAPER_A[0]) | (d > PAPER_A[1])
        out["pre_paper"] = d < PAPER_A[0]
        out["paper_sample"] = (d >= PAPER_A[0]) & (d <= PAPER_A[1])
        out["post_pub"] = d >= PUB_A
    else:
        out["second"] = np.ones(len(d), dtype=bool)
    out["all"] = np.ones(len(d), dtype=bool)
    return {k: np.asarray(v) for k, v in out.items()}


def stage_train(work: Path, out: Path) -> None:
    rng = np.random.default_rng(SEED)
    res = {"stage": "train", "hold_from": HOLD_FROM}
    frozen = {}
    for inst in INSTS:
        d = load(work, inst)
        mk = masks(d["dates"], inst)
        r = {"days": int(mk["train"].sum()), "first": str(d["dates"][0])}
        r["plain"] = plain_prediction(d, inst, mk["train"], rng)
        for rule in ("P1", "P2", "P3"):
            t = run_rule(d, inst, rule)
            tm = t[pd.to_datetime(t["date"]) < HOLD_FROM]
            r[rule] = describe(tm, rng)
            r[rule + "_yearly"] = yearly(tm)
        hh = hold_same_hours(d, inst)
        r["hold_same_hours"] = describe(hh[pd.to_datetime(hh["date"]) < HOLD_FROM], rng, with_p=False)
        # filters on P1, base costs, training trades
        t = run_rule(d, inst, "P1")
        tm = t[pd.to_datetime(t["date"]) < HOLD_FROM].reset_index(drop=True)
        ff = filter_features(d, tm)
        frozen[inst] = {}
        for name in ("F1", "F2", "F3", "F4", "F5"):
            frozen[inst][name] = fit_filter(name, ff[name].to_numpy(), tm["net"].to_numpy())
        res[inst] = r
        print(inst, "train days", r["days"], flush=True)
    (out / "results_train.json").write_text(json.dumps(res, indent=1, default=float))
    (out / "filters_frozen.json").write_text(json.dumps(frozen, indent=1, default=float))


def stage_holdout(work: Path, out: Path) -> None:
    rng = np.random.default_rng(SEED + 1)
    frozen = json.loads((out / "filters_frozen.json").read_text())
    res = {"stage": "holdout", "hold": [HOLD_FROM, HOLD_TO], "k": K, "bar": BAR}
    for inst in INSTS:
        d = load(work, inst)
        mk = masks(d["dates"], inst)
        r = {"days": {k: int(v.sum()) for k, v in mk.items()}}
        r["plain"] = {rd: plain_prediction(d, inst, mk[rd], rng) for rd in ("holdout", "all")}
        for rule in ("P1", "P2", "P3"):
            real, two = both_directions(d, inst, rule)
            dd = pd.to_datetime(real["date"])
            tmk = masks(real["date"].to_numpy(), inst)
            r[rule] = {}
            for rd in ("holdout", "second", "train", "all") + (("pre_paper", "paper_sample", "post_pub")
                                                               if inst in ETF else ()):
                sel = tmk[rd]
                t = real[sel]
                desc = describe(t, rng)
                if rd in ("holdout", "second"):
                    desc["p_null_random_dir"] = null_p(two[sel], t["net"].mean(), rng)
                    desc["passes"] = bool(desc["p_mean_le0"] < BAR and desc["p_null_random_dir"] < BAR
                                          and desc["mean_wo_top1_bps"] > 0)
                    desc["long"] = describe(t[t["s"] > 0], rng, with_p=False)
                    desc["short"] = describe(t[t["s"] < 0], rng, with_p=False)
                    desc["yearly"] = yearly(t)
                r[rule][rd] = desc
            for lv in ("paper", "double") if inst in ETF else ("gross", "double"):
                t2 = run_rule(d, inst, rule, lv)
                r[rule]["holdout_" + lv] = describe(t2[masks(t2["date"].to_numpy(), inst)["holdout"]], rng,
                                                    with_p=False)
                r[rule]["second_" + lv] = describe(t2[masks(t2["date"].to_numpy(), inst)["second"]], rng,
                                                   with_p=False)
            del dd
        hh = hold_same_hours(d, inst)
        hmk = masks(hh["date"].to_numpy(), inst)
        r["hold_same_hours"] = {rd: describe(hh[hmk[rd]], rng, with_p=False) for rd in ("holdout", "second", "all")}
        r["hold_same_hours"]["holdout_yearly"] = yearly(hh[hmk["holdout"]])
        # filters, holdout only
        real, two = both_directions(d, inst, "P1")
        hm = masks(real["date"].to_numpy(), inst)["holdout"]
        th, twoh = real[hm].reset_index(drop=True), two[hm]
        ff = filter_features(d, th)
        r["filters"] = {}
        for name, rule in frozen[inst].items():
            keep = apply_filter(name, rule, ff[name].to_numpy())
            t = th[keep]
            desc = describe(t, rng)
            desc["kept_share"] = float(keep.mean())
            desc["p_null_random_dir"] = null_p(twoh[keep], t["net"].mean(), rng) if len(t) else float("nan")
            desc["p_helps"] = subset_p(th["net"].to_numpy(), int(keep.sum()), t["net"].mean(), rng)
            desc["passes"] = bool(len(t) and desc["p_mean_le0"] < BAR and desc["p_null_random_dir"] < BAR
                                  and desc["mean_wo_top1_bps"] > 0)
            desc["helps"] = bool(desc["passes"] and desc["p_helps"] < BAR)
            desc["rule"] = rule
            r["filters"][name] = desc
        res[inst] = r
        print(inst, "done", flush=True)
    # the papers' sizing on QQQ and SPY
    sizing = {}
    for inst in ("QQQ", "SPY"):
        d = load(work, inst)
        t = run_rule(d, inst, "P1", "paper")
        tb = run_rule(d, inst, "P1", "base")
        dd = pd.to_datetime(t["date"])
        ddb = pd.to_datetime(tb["date"])
        ps = (dd >= PAPER_A[0]) & (dd <= PAPER_A[1])
        sz = {"replication_paper_costs": paper_equity(t[ps], d, inst, "paper"),
              "replication_uncapped": paper_equity(t[ps], d, inst, "paper", cap=None),
              "replication_3x_leg": paper_equity(t[ps], d, inst, "paper", lev3=True),
              "replication_trades": int(ps.sum()), "replication_win_rate": float((t[ps]["net"] > 0).mean()),
              "replication_mean_R": float(t[ps]["R"].mean()),
              "replication_share_long": float((t[ps]["s"] > 0).mean())}
        for name, sel in (("holdout", (ddb >= HOLD_FROM) & (ddb <= HOLD_TO)), ("post_pub", ddb >= PUB_A),
                          ("pre_paper", ddb < PAPER_A[0]), ("paper_sample", (ddb >= PAPER_A[0]) & (ddb <= PAPER_A[1]))):
            sz[name + "_4x_base"] = paper_equity(tb[sel], d, inst, "base")
            sz[name + "_3x_leg_base"] = paper_equity(tb[sel], d, inst, "base", lev3=True)
        sizing[inst] = sz
    res["sizing"] = sizing
    (out / "results.json").write_text(json.dumps(res, indent=1, default=float))


def stage_source(work: Path, out: Path) -> None:
    """Descriptive: P1 on the two QQQ sources over the same days of paper A's window (training days only)."""
    rng = np.random.default_rng(SEED + 2)
    res = {}
    a, b = load(work, "QQQ"), load(work, "QQQM")
    for lv in ("paper", "base"):
        ta = run_rule(a, "QQQ", "P1", lv).set_index("date")
        tb = run_rule(b, "QQQ", "P1", lv).set_index("date")
        common = sorted(set(ta.index) & set(tb.index))
        common = [x for x in common if PAPER_A[0] <= x <= PAPER_A[1]]
        for name, t in (("finnhub", ta), ("maxim37", tb)):
            x = t.loc[common].reset_index()
            dsc = describe(x, rng, with_p=False)
            dsc["gross_mean_R"] = float((x["gross"] / x["rfrac"]).mean())
            res[f"{name}_{lv}"] = dsc
        res["days"] = len(common)
        res["same_direction"] = float((ta.loc[common, "s"] == tb.loc[common, "s"]).mean())
    (out / "results_source.json").write_text(json.dumps(res, indent=1, default=float))
    for k, v in res.items():
        if isinstance(v, dict):
            print(k, {kk: round(v[kk], 3) for kk in ("n", "mean_bps", "gross_mean_bps", "mean_R", "gross_mean_R",
                                                      "win_rate", "median_rfrac_bps", "stops", "targets")})
        else:
            print(k, v)


def stage_posthoc(work: Path, out: Path) -> None:
    """POST-HOC, added after the holdout was scored (not in k, not a test): follow the first candle with no stop,
    out at the close, at our costs. Asked because the candle predicts QQQ's direction while P1-P3 lose."""
    rng = np.random.default_rng(SEED + 3)
    res = {"note": "post-hoc, descriptive only; added after the holdout was scored"}
    for inst in INSTS:
        d = load(work, inst)
        s = direction(d, inst)
        ok = s != 0
        n = len(s)
        far = np.where(s > 0, -np.inf, np.inf)
        sim = simulate(d, np.where(ok, s, 1), far, None)
        net = sim["gross"] - costs(d, inst, sim, np.where(ok, s, 1), "base")
        t = pd.DataFrame({"date": d["dates"], "s": s, "gross": sim["gross"], "net": net})[ok & np.isfinite(net)]
        mk = masks(t["date"].to_numpy(), inst)
        res[inst] = {}
        for rd in ("holdout", "second", "all"):
            x = t[mk[rd]]
            dsc = describe(x, rng)
            dsc["year_pct_at_1x"] = dsc["mean_bps"] / 1e4 * 252 * 100
            res[inst][rd] = dsc
        del n
    (out / "results_posthoc.json").write_text(json.dumps(res, indent=1, default=float))
    for inst in INSTS:
        for rd in ("holdout", "all"):
            v = res[inst][rd]
            print(inst, rd, v["n"], round(v["mean_bps"], 2), [round(c, 2) for c in v["ci95_bps"]],
                  round(v["gross_mean_bps"], 2), round(v["p_mean_le0"], 4), round(v["year_pct_at_1x"], 1))


def stage_buyhold(work: Path, out: Path) -> None:
    """PLAN.md section 6, context: plain buy-and-hold (overnight included), price only (no dividends), by year,
    from each kept day's close; plus the same-hours hold (9:35 to the close) gross, for the split."""
    res = {}
    for inst in INSTS:
        d = load(work, inst)
        f = d["f"]
        c = f["close"].to_numpy()
        e = d["O"][:, 5]
        y = pd.to_datetime(f["date"]).dt.year.to_numpy()
        r = {}
        for yr in sorted(set(y)):
            m = y == yr
            idx = np.flatnonzero(m)
            prev = idx[0] - 1
            base = c[prev] if prev >= 0 else e[idx[0]]
            day = np.log(c[idx] / e[idx])
            r[int(yr)] = {"buy_hold_pct": (c[idx[-1]] / base - 1) * 100,
                          "same_hours_gross_pct": (np.exp(np.nansum(day)) - 1) * 100}
        hm = masks(d["dates"], inst)["holdout"]
        idx = np.flatnonzero(hm)
        r["holdout"] = {"buy_hold_pct": (c[idx[-1]] / c[idx[0] - 1] - 1) * 100,
                        "same_hours_gross_pct": (np.exp(np.nansum(np.log(c[idx] / e[idx]))) - 1) * 100}
        res[inst] = r
    (out / "results_buyhold.json").write_text(json.dumps(res, indent=1, default=float))
    for inst in INSTS:
        print(inst, {k: (round(v["buy_hold_pct"], 1), round(v["same_hours_gross_pct"], 1)) for k, v in res[inst].items()})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True)
    ap.add_argument("--stage", choices=["train", "holdout", "srccheck", "posthoc", "buyhold"], required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    {"train": stage_train, "holdout": stage_holdout, "srccheck": stage_source, "posthoc": stage_posthoc, "buyhold": stage_buyhold}[a.stage](Path(a.work), out)


if __name__ == "__main__":
    main()
