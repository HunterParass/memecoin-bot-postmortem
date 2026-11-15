"""strat-wild's core (quant round, Ideas #404): decision grids, honest features, executable labels and exits.

Everything here goes through qlab. The rules it keeps (BRIEF.md):
- a decision at poll time q sees only trades of the seconds that are over (ts <= q - LOOK_LAG_S), as the scanner does;
- it fills LATENCY_S later on the curve (qlab.fill_curve) and is refused before seen_ts (qlab.check_entry);
- the curve universe is the coins that have shown 85%+ by the decision (t85 + 1 s <= q): curve() holds only those, so
  a decision before that would pick coins that later get there (survivorship);
- the early universe (wallets(), every trigger coin to 1 h after its trigger) decides from seen_ts on and always
  exits by t60 + 59 min unless the coin has graduated;
- exits: the bot's hybrid (at g+30 s sell if the pool is under 1.1x the graduation price, else sell at g+300 s), or a
  curve sale (a time stop or a model's call), every one through qlab.net at the audited costs.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import qlab  # noqa: E402

REAL = qlab.DATA.name == "ClaudeBot-data"
CACHE = HERE / "cache" / ("real" if REAL else qlab.DATA.name)   # a test folder never mixes with the real data
G = qlab.G
POLL, LAG, LAT = 5.0, 1.0, qlab.LATENCY_S
HYB_AT, HYB_X, SALE_S = 30.0, 1.1, 300.0          # the bot's hybrid exit (boost.py HYBRID_AT_S, HYBRID_HOLD_X; g+300)
STOP_S = 7200.0                                    # the bot's 2 h curve time stop
SPAN_S = 1800.0                                    # decisions from the first 85% sighting to 30 min after it
EARLY_SPAN_S, EARLY_END_S = 1500.0, 3540.0         # early: decisions to seen+25 min; out by t60+59 min
CURVE_END_S = 245 * 60.0 - 60                      # curve() reaches t85 + 245 min
MAX_AGE_S = 12 * 3600.0
WINDOWS = (5, 15, 30, 60, 120, 300, 600)
FLOW_W = (10, 30, 60, 120, 300)
PATH_K, PATH_STEP = 24, 5                          # the path vector: 24 points 5 s apart (the last 2 minutes)
SHAPE_K = 16


def grid_times(first: float, end: float) -> np.ndarray:
    """Every 5 s for the first 2 minutes, then every 15 s, on the scanner's 5 s poll grid."""
    a = np.arange(first, min(end, first + 120.0), POLL)
    b = np.arange(first + 120.0, end, 15.0)
    return np.concatenate([a, b])


def universe(cdf: pd.DataFrame) -> pd.Series:
    """The scanner's own checks that need no outcome: seen at 60%+, a standard curve, the creator fee, the age."""
    age = cdf["seen_ts"] - cdf["created"].fillna(cdf["t60"])
    return (cdf["seen_ts"].notna() & cdf["standard"] & (cdf["cfee60"].fillna(0) <= 100) & (age <= MAX_AGE_S))


# ------------------------------------------------------------------ trades and pools of a day


def coin_arrays(df: pd.DataFrame) -> dict:
    """mint -> (ts, px, sol, is_buy) numpy arrays in trade order."""
    out = {}
    if df.empty:
        return out
    df = df.sort_values(["mint", "ord"], kind="stable")
    m = df["mint"].to_numpy()
    cuts = np.flatnonzero(m[1:] != m[:-1]) + 1
    starts = np.concatenate([[0], cuts])
    ends = np.concatenate([cuts, [len(m)]])
    ts, px = df["ts"].to_numpy(float), df["px"].to_numpy(float)
    sol, isb = df["sol"].to_numpy(float), df["is_buy"].astype("boolean").fillna(False).to_numpy(bool)
    for s, e in zip(starts, ends):
        out[m[s]] = (ts[s:e], px[s:e], sol[s:e], isb[s:e])
    return out


def pool_arrays(df: pd.DataFrame) -> dict:
    out = {}
    for mint, g in df.groupby("mint", sort=False):
        g = g.sort_values(["ts", "slot", "tx_index"], kind="stable")
        out[mint] = (g["ts"].to_numpy(float), g["px"].to_numpy(float))
    return out


def merge_trades(a, b):
    """wallets() and curve() rows of one coin, as one tape (curve rows from where wallets' end)."""
    if a is None:
        return b
    if b is None:
        return a
    end = a[0][-1]
    k = b[0] > end
    return tuple(np.concatenate([x, y[k]]) for x, y in zip(a, b))


# ------------------------------------------------------------------ exits


def pool_exit(entry_px: float, g: float, pool) -> tuple[float, float, str] | None:
    """The bot's hybrid after graduation: (exit_ts, net %, tag), or None with no pool price."""
    if pool is None or len(pool[0]) == 0:
        return None
    pts, ppx = pool

    def px_at(t):
        v = qlab.pool_px_at(pts, ppx, g, t)
        return v if v is not None else (float(ppx[0]) if pts[0] <= t + 15 else None)

    # the bot judges on the 1-second candles closed by g+30 (pool swaps carry sub-second times: ts < g+30)
    seen = px_at(g + HYB_AT - 1e-6)
    if seen is not None and seen < HYB_X * G:
        fill, ts, tag = px_at(g + HYB_AT + LAT), g + HYB_AT + LAT, "hybrid30"
    else:
        fill, ts, tag = px_at(g + SALE_S + LAT), g + SALE_S + LAT, "sale300"
    if fill is None:
        return None
    return ts, qlab.net(entry_px, fill, "amm"), tag, fill


def hold_exit(entry_ts: float, entry_px: float, coin: dict, tape, pool, stop_at: float):
    """Hold to the graduation (then the hybrid) or sell on the curve at `stop_at` (decision time; fills LAT later)."""
    g = coin["g"]
    if g is not None and not math.isnan(g) and entry_ts < g <= stop_at + LAT:
        r = pool_exit(entry_px, g, pool)
        return None if r is None else (r[0], r[1], r[2], "amm", r[3])
    px = qlab.price_at(tape[0], tape[1], stop_at + LAT)
    if px is None:
        return None
    return stop_at + LAT, qlab.net(entry_px, px, "curve"), "stop", "curve", px


def curve_sale(entry_px: float, tape, q: float, g: float | None):
    """A model's sale on the curve at decision q: (exit_ts, net %), or None if the curve completed first."""
    px = qlab.fill_curve(tape[0], tape[1], q, g)
    if px is None:
        return None
    return q + LAT, qlab.net(entry_px, px, "curve")


# ------------------------------------------------------------------ features


class Grid:
    """One coin's tape as 1-second series from s0: the last price, buy and sell SOL, counts, the largest buy."""

    def __init__(self, tape, s0: float, s1: float):
        ts, px, sol, isb = tape
        self.s0 = int(math.floor(s0))
        n = int(math.ceil(s1)) - self.s0 + 2
        k = np.floor(ts).astype(np.int64) - self.s0
        ok = (k >= 0) & (k < n)
        k, pxk, solk, isbk = k[ok], px[ok], sol[ok], isb[ok]
        last = np.full(n, np.nan)
        last[k] = pxk                                 # trades in order: the last of each second wins
        before = ts < self.s0
        if before.any():
            last[0] = px[before][-1] if np.isnan(last[0]) else last[0]
        self.p = pd.Series(last).ffill().to_numpy()
        self.bv = np.bincount(k, weights=solk * isbk, minlength=n)
        self.sv = np.bincount(k, weights=solk * ~isbk, minlength=n)
        self.nb = np.bincount(k, weights=isbk.astype(float), minlength=n)
        self.ns = np.bincount(k, weights=(~isbk).astype(float), minlength=n)
        mb = np.zeros(n)
        np.maximum.at(mb, k, solk * isbk)
        self.mb = mb
        self.cbv, self.csv = np.cumsum(self.bv), np.cumsum(self.sv)
        self.cnb, self.cns = np.cumsum(self.nb), np.cumsum(self.ns)
        lp = np.log(np.where(self.p > 0, self.p, np.nan))
        r = np.diff(lp, prepend=lp[0])
        r = np.nan_to_num(r)
        self.cr, self.cr2 = np.cumsum(r), np.cumsum(r * r)
        self.n = n

    def idx(self, t):
        return np.clip(np.asarray(t, dtype=np.int64) - self.s0, 0, self.n - 1)

    def win(self, c, i, w):
        j = i - w
        return c[i] - np.where(j >= 0, c[np.clip(j, 0, None)], 0.0)


def coin_features(coin: dict, grid: Grid, qs: np.ndarray, hi_from: float) -> dict:
    """Features at decision times qs (each sees the seconds over by then: index q - 1)."""
    i = grid.idx(qs - LAG)
    p = grid.p[i]
    f = {"x": p / G}
    for w in WINDOWS:
        pw = grid.p[np.clip(i - w, 0, None)]
        f[f"lr{w}"] = np.log(p / pw)
    for w in FLOW_W:
        bv, sv = grid.win(grid.cbv, i, w), grid.win(grid.csv, i, w)
        nb, ns = grid.win(grid.cnb, i, w), grid.win(grid.cns, i, w)
        f[f"bv{w}"], f[f"sv{w}"], f[f"net{w}"] = bv, sv, bv - sv
        f[f"nb{w}"], f[f"ns{w}"] = nb, ns
        f[f"bshare{w}"] = bv / np.maximum(bv + sv, 1e-9)
    f["avgbuy300"] = f["bv300"] / np.maximum(f["nb300"], 1)
    for w in (60, 300):
        s1, s2 = grid.win(grid.cr, i, w), grid.win(grid.cr2, i, w)
        f[f"vol{w}"] = np.sqrt(np.maximum(s2 / w - (s1 / w) ** 2, 0))
    # the high since the trigger and the range of the last 5 minutes (running max/min on the grid)
    h0 = grid.idx(hi_from)
    pm = pd.Series(grid.p)
    runmax = np.fmax.accumulate(np.where(np.arange(grid.n) >= h0, grid.p, -np.inf))
    f["dd_hi"] = np.log(p / runmax[i])
    mx300 = pm.rolling(300, min_periods=1).max().to_numpy()[i]
    mn300 = pm.rolling(300, min_periods=1).min().to_numpy()[i]
    f["up_from_lo300"], f["dn_from_hi300"] = np.log(p / mn300), np.log(mx300 / p)
    f["maxbuy60"] = pd.Series(grid.mb).rolling(60, min_periods=1).max().to_numpy()[i]
    f["since_t60"] = qs - coin["t60"]
    # t85 only once it has happened (the early universe decides before it: then it's the future)
    t85 = coin.get("t85")
    t85 = np.nan if t85 is None else float(t85)
    known85 = (t85 + LAG <= qs) if not math.isnan(t85) else np.zeros(len(qs), bool)
    f["since_t85"] = np.where(known85, qs - t85, np.nan)
    f["climb_s"] = np.where(known85, t85 - coin["t60"], np.nan)
    f["since_seen"] = qs - coin["seen_ts"]
    f["age"] = qs - (coin["created"] if not math.isnan(coin["created"]) else coin["t60"])
    f["tape_vol"] = np.full(len(qs), coin["tape_vol"])
    f["tape_n"] = np.full(len(qs), float(coin["tape_n"]))
    f["seen_x"] = np.full(len(qs), coin["seen_px"] / G)
    f["seen_below"] = np.full(len(qs), 1 - coin["seen_px"] / coin["seen_high"] if coin["seen_high"] else 0.0)
    for k in range(1, PATH_K + 1):                   # the last two minutes, 5 s apart, relative to now
        f[f"p{k}"] = np.log(grid.p[np.clip(i - k * PATH_STEP, 0, None)] / p)
        j = np.clip(i - (k - 1) * PATH_STEP, 0, None)
        f[f"f{k}"] = grid.win(grid.cbv, j, PATH_STEP) - grid.win(grid.csv, j, PATH_STEP)
    # the climb's shape: the price at 16 points evenly spread from the scanner's first look to now (time-normalized)
    t0 = coin["seen_ts"]
    for k, phi in enumerate(np.linspace(0.0, 1.0, SHAPE_K, endpoint=False)):
        f[f"s{k}"] = np.log(grid.p[grid.idx(t0 - LAG + phi * (qs - t0))] / G)
    f["hour"] = (qs // 3600) % 24
    f["dow"] = ((qs // 86400) + 3) % 7               # 1970-01-01 was a Thursday: 0 = Monday
    return f


class Market:
    """Cross-coin state known at any time: triggers, sightings at 85%, graduations, and the rule's closed trades."""

    def __init__(self, cdf: pd.DataFrame):
        u = cdf[universe(cdf)]
        self.t60 = np.sort(u["t60"].to_numpy(float))
        t85 = u["t85"].dropna().to_numpy(float) + LAG
        self.t85 = np.sort(t85)
        g = u["g"].dropna().to_numpy(float)
        self.g = np.sort(g)
        sub = u[u["t85"].notna()]
        st = sub["t85"].to_numpy(float) + LAG
        en = np.fmin(sub["g"].fillna(np.inf).to_numpy(float), st + 1800.0)
        self.act_s, self.act_e = np.sort(st), np.sort(en)
        if "ret" in cdf:
            o = cdf[cdf["bought"] & cdf["ret"].notna() & cdf["exit_ts"].notna()].sort_values("exit_ts")
            self.ox = o["exit_ts"].to_numpy(float)
            r = o["ret"].to_numpy(float)
            self.ocr = np.concatenate([[0.0], np.cumsum(np.clip(r, -100, 300))])
            self.ocw = np.concatenate([[0.0], np.cumsum(r > 0)])
            self.ocj = np.concatenate([[0.0], np.cumsum(r >= 100)])
        else:
            self.ox = np.zeros(0)

    @staticmethod
    def _count(arr, lo, hi):
        return np.searchsorted(arr, hi, "right") - np.searchsorted(arr, lo, "right")

    def features(self, qs: np.ndarray, regime: bool = True) -> dict:
        f = {"m_trig60": self._count(self.t60, qs - 3600, qs - LAG),
             "m_trig15": self._count(self.t60, qs - 900, qs - LAG),
             "m_85_60": self._count(self.t85, qs - 3600, qs - LAG),
             "m_grad15": self._count(self.g, qs - 900, qs - LAG),
             "m_grad60": self._count(self.g, qs - 3600, qs - LAG),
             "m_active": (np.searchsorted(self.act_s, qs - LAG, "right")
                          - np.searchsorted(self.act_e, qs - LAG, "right"))}
        f = {k: v.astype(float) for k, v in f.items()}
        f["m_gradrate"] = f["m_grad60"] / np.maximum(f["m_85_60"], 1)
        if regime:
            f.update(self.regime(qs))
        return f

    def regime(self, qs: np.ndarray) -> dict:
        """The rule's own closed trades before each moment (closed a minute before it): mean, wins, jackpots."""
        f = {}
        for n in (10, 30):
            if len(self.ox):
                k = np.searchsorted(self.ox, qs - 60, "right")
                lo = np.maximum(k - n, 0)
                cnt = np.maximum(k - lo, 1)
                f[f"r_mean{n}"] = np.where(k > 0, (self.ocr[k] - self.ocr[lo]) / cnt, np.nan)
                f[f"r_win{n}"] = np.where(k > 0, (self.ocw[k] - self.ocw[lo]) / cnt, np.nan)
                f[f"r_jack{n}"] = np.where(k > 0, (self.ocj[k] - self.ocj[lo]) / cnt, np.nan)
            else:
                f[f"r_mean{n}"] = f[f"r_win{n}"] = f[f"r_jack{n}"] = np.full(len(qs), np.nan)
        return f


# ------------------------------------------------------------------ samples: every decision with its outcome


def first_85(coin: dict) -> float | None:
    """The first poll that may act on the coin as one that has shown 85%: after its 85% trade's second is over and
    not before the scanner first saw it."""
    t85 = coin.get("t85")
    if t85 is None or math.isnan(t85):
        return None
    return math.ceil(max(t85 + LAG, coin["seen_ts"]) / POLL) * POLL


def coin_samples(coin: dict, tape, pool, mkt: Market, early: bool = False, stop_s: float = STOP_S):
    """The decision grid of one coin, with features and the hold-to-hybrid outcome of buying at each point."""
    g = coin["g"] if coin["g"] is not None and not math.isnan(coin["g"]) else None
    if early:
        first = math.ceil(coin["seen_ts"] / POLL) * POLL
        end = min(first + EARLY_SPAN_S, coin["t60"] + EARLY_END_S - 600)
    else:
        first = first_85(coin)
        if first is None:
            return None
        end = min(first + SPAN_S, coin["t60"] + qlab.hb.WAIT_S)
    if g is not None:
        end = min(end, g - LAT)
    qs = grid_times(first, end)
    if len(qs) == 0 or tape is None or len(tape[0]) == 0:
        return None
    grid = Grid(tape, coin["t60"] - 900, qs[-1])
    f = coin_features(coin, grid, qs, coin["t60"])
    f.update(mkt.features(qs, regime=False))
    df = pd.DataFrame(f)
    df.insert(0, "q", qs)
    df.insert(0, "mint", coin["mint"])
    ent, ret, ex, tag, ven, xpx = [], [], [], [], [], []
    for q in qs:
        px = qlab.fill_curve(tape[0], tape[1], q, g)
        if px is None:
            ent.append(np.nan); ret.append(np.nan); ex.append(np.nan); tag.append(""); ven.append("")
            xpx.append(np.nan)
            continue
        stop_at = q + stop_s
        if early:
            stop_at = min(stop_at, coin["t60"] + EARLY_END_S)
        else:
            stop_at = min(stop_at, coin["t85"] + CURVE_END_S)
        r = hold_exit(q + LAT, px, coin, tape, pool, stop_at)
        ent.append(px)
        if r is None:
            ret.append(np.nan); ex.append(np.nan); tag.append("unpriced"); ven.append(""); xpx.append(np.nan)
        else:
            ex.append(r[0]); ret.append(r[1]); tag.append(r[2]); ven.append(r[3]); xpx.append(r[4])
    df["entry_px"], df["ret"], df["exit_ts"], df["exit_tag"], df["venue"] = ent, ret, ex, tag, ven
    df["exit_px"] = xpx
    df["grad"] = g is not None
    return df


def disc_coins() -> pd.DataFrame:
    """qlab.coins('discovery'), cached for the research runs (it reads every day file; slow)."""
    path = CACHE / "coins.parquet"
    if path.exists():
        return pd.read_parquet(path)
    df = qlab.coins("discovery")
    CACHE.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)
    return df


def baseline_rows(cdf: pd.DataFrame, days=None) -> list[dict]:
    """qlab.baseline() from a coins frame: the certification's buys and their results."""
    b = cdf[cdf["eligible"]]
    if days is not None:
        b = b[b["day"].isin(set(days))]
    return [{"day": d, "ret": float(r), "mint": m, "entry_ts": float(e), "exit_ts": float(x), "decision_ts": float(t)}
            for d, r, m, e, x, t in zip(b["day"], b["ret"], b["mint"], b["entry_ts"], b["exit_ts"],
                                        b["decision_ts"])]


def lab_coins(lab, day: str, back: int = 2) -> pd.DataFrame:
    """The coins a decision on `day` may know: that day's and the `back` days before it (qlab.day_coins, the one
    loader that works on an exam day); the market state and the rule's closed trades come from these."""
    from datetime import datetime, timedelta

    d0 = datetime.strptime(day, "%Y-%m-%d")
    parts = []
    for k in range(back, -1, -1):
        d = (d0 - timedelta(days=k)).strftime("%Y-%m-%d")
        try:
            c = lab.day_coins(d)
        except lab.HoldoutLocked:
            continue
        if c is not None and len(c):
            parts.append(c)
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()


def day_samples(day: str, cdf: pd.DataFrame, early: bool = False, lab=qlab, cache: bool = True,
                stop_s: float = STOP_S) -> pd.DataFrame:
    """Every decision of the day's coins with features and the outcome (cached under cache/)."""
    tag = "early" if early else "s85"
    if stop_s != STOP_S:
        tag += f"_stop{int(stop_s)}"
    path = CACHE / f"{tag}_{day}.parquet"
    if cache and path.exists():
        return finish(pd.read_parquet(path), cdf)
    # only what is known by the day's end goes into the market state; outcomes only once closed (Market keeps that)
    known = cdf[cdf["day"] <= day]
    mkt = Market(known)
    today = known[(known["day"] == day) & universe(known)]
    # each coin judged once, at its first trigger row (a coin seen on an earlier day in the frame is skipped)
    earlier = set(known.loc[(known["day"] < day) & universe(known), "mint"])
    today = today.sort_values("t60").drop_duplicates("mint")
    today = today[~today["mint"].isin(earlier)]
    if not early:
        today = today[today["t85"].notna()]
    c = lab.con()
    tapes = coin_arrays(lab.curve(day, c=c))
    if early:
        w = lab.wallets(day, c=c)
        if w.empty:
            return pd.DataFrame()
        wt = coin_arrays(w)
        tapes = {m: merge_trades(wt.get(m), tapes.get(m)) for m in set(wt) | set(tapes)}
    grads = today[today["g"].notna()]["mint"].tolist()
    pools = pool_arrays(lab.pools(grads, c=c)) if grads else {}
    c.close()
    parts = []
    for coin in today.to_dict("records"):
        s = coin_samples(coin, tapes.get(coin["mint"]), pools.get(coin["mint"]), mkt, early, stop_s)
        if s is not None and len(s):
            s.insert(1, "day", day)
            parts.append(s)
    out = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
    for col in out.columns:
        if out[col].dtype == np.float64 and col not in ("q", "entry_px", "exit_ts", "ret", "exit_px"):
            out[col] = out[col].astype(np.float32)
    if cache:
        CACHE.mkdir(parents=True, exist_ok=True)
        out.to_parquet(path, index=False)
    return finish(out, cdf)


def relabel(day: str, cdf: pd.DataFrame, early: bool = False, lab=qlab) -> tuple[int, int]:
    """The pool exits of a cached day again, from the pools as they are now (they landed after the curve did):
    every row whose hold ends in the pool. Returns (rows redone, rows still unpriced)."""
    tag = "early" if early else "s85"
    path = CACHE / f"{tag}_{day}.parquet"
    df = pd.read_parquet(path)
    if df.empty:
        return 0, 0
    redo = ((df["venue"] == "amm") | (df["exit_tag"] == "unpriced")).to_numpy()
    if not redo.any():
        return 0, 0
    gmap = cdf[cdf["day"] == day].sort_values("t60").drop_duplicates("mint").set_index("mint")["g"]
    mints = sorted(set(df.loc[redo, "mint"]))
    pools = pool_arrays(lab.pools(mints))
    xts, xpx, xtag, xven = (df["exit_ts"].to_numpy(float).copy(), df["exit_px"].to_numpy(float).copy(),
                            df["exit_tag"].to_numpy(object).copy(), df["venue"].to_numpy(object).copy())
    epx, mint = df["entry_px"].to_numpy(float), df["mint"].to_numpy()
    for i in np.flatnonzero(redo):
        r = pool_exit(epx[i], float(gmap[mint[i]]), pools.get(mint[i]))
        if r is None:
            xts[i], xpx[i], xtag[i], xven[i] = np.nan, np.nan, "unpriced", ""
        else:
            xts[i], xpx[i], xtag[i], xven[i] = r[0], r[3], r[2], "amm"
    df["exit_ts"], df["exit_px"], df["exit_tag"], df["venue"] = xts, xpx, xtag, xven
    df.to_parquet(path, index=False)
    return int(redo.sum()), int((xtag == "unpriced").sum())


def finish(df: pd.DataFrame, cdf: pd.DataFrame) -> pd.DataFrame:
    """At load: the net return at today's audited costs (from the cached prices) and the rule's closed trades."""
    if df.empty:
        return df
    c = qlab.costs()
    gross = df["exit_px"].to_numpy(float) / df["entry_px"].to_numpy(float)
    sell = np.where(df["venue"].to_numpy() == "amm", c["sell_amm_pct"], c["sell_curve_pct"])
    df["ret"] = (gross * (1 - c["buy_pct"] / 100) * (1 - sell / 100) - c["fixed_pct"] / 100 - 1) * 100
    reg = Market(cdf).regime(df["q"].to_numpy(float))
    reg = pd.DataFrame({k: np.asarray(v, dtype=np.float32) for k, v in reg.items()}, index=df.index)
    return pd.concat([df.drop(columns=[c for c in reg.columns if c in df.columns]), reg], axis=1)


META = ["mint", "day", "q", "entry_px", "ret", "exit_ts", "exit_tag", "venue", "grad", "exit_px"]


def feature_cols(df: pd.DataFrame, path_only: bool = False) -> list[str]:
    cols = [c for c in df.columns if c not in META]
    if path_only:
        cols = [c for c in cols if c[0] in "pfs" and c[1:].isdigit()]
    return cols


def tape_of(day: str, mint: str, lab=qlab):
    return coin_arrays(lab.curve(day, [mint])).get(mint)


# ------------------------------------------------------------------ simulation of a signal into trades


def simulate(samples: pd.DataFrame, enter: np.ndarray, size: np.ndarray | None = None, cap: int | None = None,
             exit_sig: np.ndarray | None = None, tapes: dict | None = None, gs: dict | None = None) -> list[dict]:
    """Trades from a boolean entry signal over decision rows (one entry a coin, at its first signal in time order).
    `cap`: at most that many positions open at once (a later signal of the coin may still take a freed slot).
    `exit_sig` (with `tapes` mint -> tape and `gs` mint -> graduation or NaN): a model's sale on the curve at the
    first later row of the coin where it's set, before its graduation (else the hold's own exit)."""
    ok = samples["entry_px"].notna().to_numpy() & samples["ret"].notna().to_numpy()
    enter = np.asarray(enter, bool) & ok
    size = np.ones(len(samples)) if size is None else np.asarray(size, float)
    mint, day, q = samples["mint"].to_numpy(), samples["day"].to_numpy(), samples["q"].to_numpy(float)
    epx, ret, ex = samples["entry_px"].to_numpy(float), samples["ret"].to_numpy(float), samples["exit_ts"].to_numpy(float)
    tag = samples["exit_tag"].to_numpy()
    xs = {}
    if exit_sig is not None:
        xi = np.flatnonzero(np.asarray(exit_sig, bool))
        for k in xi:
            xs.setdefault(mint[k], []).append(q[k])
    order = np.flatnonzero(enter)
    order = order[np.argsort(q[order], kind="stable")]
    taken, opened, rows = set(), [], []
    for k in order:
        m = mint[k]
        if m in taken:
            continue
        if cap is not None:
            opened = [x for x in opened if x > q[k]]
            if len(opened) >= cap:
                continue
        e_ts, r, t = ex[k], ret[k], tag[k]
        if m in xs:
            g = gs.get(m, np.nan)
            g = None if g is None or math.isnan(g) else g
            later = [x for x in xs[m] if x > q[k] and x + LAT < e_ts and (g is None or x + LAT < g)]
            if later:
                cs = curve_sale(epx[k], tapes[m], later[0], g)
                if cs is not None:
                    e_ts, r, t = cs[0], cs[1], "model"
        taken.add(m)
        opened.append(e_ts)
        rows.append({"mint": m, "day": day[k], "entry_ts": float(q[k] + LAT), "exit_ts": float(e_ts),
                     "ret": float(r), "size": float(size[k]), "tag": t})
    return rows


def max_open(rows: list[dict]) -> int:
    ev = sorted([(r["entry_ts"], 1) for r in rows] + [(r["exit_ts"], -1) for r in rows], key=lambda x: (x[0], x[1]))
    n = best = 0
    for _, d in ev:
        n += d
        best = max(best, n)
    return best


def sized(rows: list[dict]) -> list[dict]:
    """Rows scored by stakes: each row's ret times its size (for the sizing variants; evaluate() is one stake each)."""
    return [{**r, "ret": r["ret"] * r.get("size", 1.0)} for r in rows]


# ------------------------------------------------------------------ the look and its picture


def events(S: pd.DataFrame, at_s: float = 15.0) -> pd.DataFrame:
    """One row a coin: the decision `at_s` after its first decision (s85: the bot's 15 s look at 85%)."""
    first = S.groupby("mint")["q"].transform("min")
    return S[(S["q"] - first).round(1) == at_s].copy()


def knn_space(E: pd.DataFrame) -> np.ndarray:
    p = E[[f"p{k}" for k in range(1, PATH_K + 1)]].to_numpy(float)
    f = E[[f"f{k}" for k in range(1, PATH_K + 1)]].to_numpy(float)
    s = E[[f"s{k}" for k in range(SHAPE_K)]].to_numpy(float)
    f = np.sign(f) * np.log1p(np.abs(f))
    extra = np.column_stack([E["x"], np.log1p(E["since_seen"].clip(lower=0)), np.log1p(E["climb_s"].fillna(0))])
    return np.nan_to_num(np.column_stack([p * 10, f, s * 3, extra]))
