"""strat-pool's simulator (quant round, research/quant/BRIEF.md): strategies around the graduation and pump.fun's
buyback agent, the last seconds of the curve and the pool's first 15 minutes.

Everything goes through qlab (the loader, the costs, the fills, the lock). Honesty rules kept here:
- a decision at t fills LATENCY_S (2 s) later: on the curve at the last trade's price (qlab.fill_curve: None if the
  curve completed first, so the buy is missed), in the pool at the last swap's price;
- an entry is never before the scanner first sees the coin (qlab.check_entry);
- before g nothing knows that g will come; g is used only as the moment the completion is seen;
- every pool decision reads swaps with ts <= the decision time only, and the agent is found causally (its own buys
  so far: a wallet that only buys, in the agent's size band, at its rhythm), never from the whole 15 minutes;
- no pool price past g + 900 s (qlab.pool_px_at raises).

A coin here is a dict: its coins() row ('row'), curve arrays (cts, cpx, csol, cbuy), pool arrays (pts, ppx, psol,
pbuy, pwal: wallet codes per coin), cached per day under cache/.
"""

from __future__ import annotations

import math
import pickle
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import qlab  # noqa: E402

CACHE = HERE / "cache"
CACHE_V = 3                           # bump when qlab's loaders change (v3: pools() without the doubled swaps)
G = qlab.G
LAT = qlab.LATENCY_S
POOL_END = qlab.POOL_AFTER_S          # pool known to g + 900 s
AGENT_BUDGET = 17.5845                # SOL a coin (V: research/PUMP_CHANGES_NOV15.md, Ideas #246/#263)
AGENT_SOL = (0.40, 0.90)              # the median of its buys (sizes 0.35-1.4 SOL; median 0.61)
AGENT_GAP = (10.0, 14.0)              # median s between its buys (11.7 s in Aug-Sep; p5-p95 6.6-12.7)
NIGHT = set(range(0, 6))              # the certification's night skip (entry hour UTC)
WAIT_S = 7200.0                       # the bot's 2 h buy wait from the trigger
CURVE_STOP_S = 7200.0                 # today's curve time stop


# ------------------------------------------------------------------ the universe and the loader

def day_rows(day: str, lab=qlab):
    """The day's coins() rows, as the exam gets them (qlab.day_coins: one day, through the lock)."""
    return lab.day_coins(day)


def scanner_universe(df):
    """The coins the scanner would watch (its trigger checks that aren't strategy choices): seen at 60%+ on its curve,
    a standard curve (not Mayhem), creator fee at most 1%, not older than 12 h at the look. The 97% / 15%-under-high
    trigger skips are BOOST's own choices and are kept as columns (past97, under15) for a rule to use."""
    seen = df["seen_ts"].notna()
    created = df["created"].fillna(df["t60"])
    age_ok = (df["seen_ts"] - created) <= 12 * 3600
    cfee_ok = df["cfee60"].fillna(0) <= 100
    out = df[seen & df["standard"].astype(bool) & cfee_ok & age_ok & df["t85"].notna()].copy()
    out["past97"] = out["seen_px"] / G > 0.97
    out["under15"] = (1 - out["seen_px"] / out["seen_high"]) * 100 > 15
    return out


def _isnan(x) -> bool:
    return x is None or (isinstance(x, float) and math.isnan(x))


def data_complete(lab=qlab) -> bool:
    """Every file MANIFEST.json lists is on disk, outcomes too: never cache a day while the data is still landing."""
    import json

    root = Path(lab.DATA)
    try:
        files = json.loads((root / "MANIFEST.json").read_text())["files"]
    except (OSError, ValueError, KeyError):
        return False
    return (root / "outcomes_discovery.parquet").exists() and all((root / f).exists() for f in files)


def load_day(day: str, lab=qlab, cache: bool = True) -> list[dict]:
    """The day's universe coins with their curve trades and (graduates) pool swaps. The rows come fresh from
    qlab.day_coins every time; only the trade arrays are cached (discovery only, and only once the data is whole)."""
    df = scanner_universe(day_rows(day, lab))
    if df.empty:
        return []
    CACHE.mkdir(parents=True, exist_ok=True)
    p = CACHE / f"arr{CACHE_V}_{day}_{Path(str(lab.DATA)).name}.pkl"
    rows = df.to_dict("records")
    if cache and not lab.unlocked() and p.exists():
        blob = pickle.loads(p.read_bytes())
        arr = {(c["mint"], c["row"]["t60"]): c for c in blob["coins"]}
        if all((r["mint"], r["t60"]) in blob["keys"] for r in rows):
            out = []
            for r in rows:
                c = arr.get((r["mint"], r["t60"]))
                if c is None:
                    continue
                c = {k: v for k, v in c.items() if not k.startswith("_")}
                c["row"] = r
                out.append(c)
            return out
    out = _build(day, df, rows, lab)
    if cache and data_complete(lab) and not lab.unlocked():
        blob = {"keys": {(r["mint"], r["t60"]) for r in rows}, "coins": out}
        p.write_bytes(pickle.dumps(blob, protocol=pickle.HIGHEST_PROTOCOL))
    return out


def prefetch(ds: list[str], lab=qlab, every: int = 6) -> None:
    """Build the discovery caches a few days at a time: one pools() scan for each group of days (it reads every pool
    file whatever the coins), instead of one a day."""
    for i in range(0, len(ds), every):
        group = [d for d in ds[i:i + every]
                 if not (CACHE / f"arr{CACHE_V}_{d}_{Path(str(lab.DATA)).name}.pkl").exists()]
        if not group:
            continue
        frames = {d: scanner_universe(day_rows(d, lab)) for d in group}
        grads = sorted({m for f in frames.values() for m in f.loc[f["g"].notna(), "mint"]})
        c = lab.con()
        c.sql("SET enable_progress_bar = false")
        pl = lab.pools(grads, c=c) if grads else None
        c.close()
        for d, f in frames.items():
            if f.empty:
                continue
            rows = f.to_dict("records")
            sub = pl[pl["mint"].isin(set(f["mint"]))] if pl is not None else None
            out = _build(d, f, rows, lab, pl=sub)
            if data_complete(lab) and not lab.unlocked():
                blob = {"keys": {(r["mint"], r["t60"]) for r in rows}, "coins": out}
                CACHE.mkdir(parents=True, exist_ok=True)
                (CACHE / f"arr{CACHE_V}_{d}_{Path(str(lab.DATA)).name}.pkl").write_bytes(
                    pickle.dumps(blob, protocol=pickle.HIGHEST_PROTOCOL))
        del pl
        print(f"  cached {group[0]}..{group[-1]}", flush=True)


def _build(day, df, rows, lab, pl=False) -> list[dict]:
    c = lab.con()
    c.sql("SET enable_progress_bar = false")
    cv = lab.curve(day, list(df["mint"]), c=c)
    if pl is False:
        grads = list(df.loc[df["g"].notna(), "mint"])
        pl = lab.pools(grads, c=c) if grads else None
    c.close()
    out = []
    cvg = {m: g for m, g in cv.groupby("mint", sort=False)}
    plg = {m: g for m, g in pl.groupby("mint", sort=False)} if pl is not None and len(pl) else {}
    for r in rows:
        m = r["mint"]
        t = cvg.get(m)
        if t is None or not len(t):
            continue
        coin = {"mint": m, "day": day, "row": r,
                "cts": t["ts"].to_numpy(float), "cpx": t["px"].to_numpy(float),
                "csol": t["sol"].to_numpy(float), "cbuy": t["is_buy"].to_numpy(bool)}
        g = r["g"]
        coin["g"] = None if _isnan(g) else float(g)
        s = plg.get(m)
        if coin["g"] is not None and s is not None and len(s):
            s = s.sort_values(["ts", "slot", "tx_index"])
            codes, uniq = s["wallet"].factorize()
            coin.update(pts=s["ts"].to_numpy(float), ppx=s["px"].to_numpy(float), psol=s["sol"].to_numpy(float),
                        pbuy=s["is_buy"].fillna(False).to_numpy(bool), pwal=np.asarray(codes, dtype=np.int64))
        else:
            coin.update(pts=None)
        out.append(coin)
    return out


# ------------------------------------------------------------------ the agent, causally

def agent_index(coin: dict, t: float | None = None) -> np.ndarray:
    """Indices of the pool swaps that are the buyback agent's buys made by time t (None: all of them). The agent
    is a fresh wallet per coin that only buys, ~29 times ~11.7 s apart, 17.585 SOL in all (calibrated on Aug 12/18,
    Sep 3/9: sizes 0.35-1.4 SOL, median gap 11.7 s). Live, each of its buys is tagged at once by its signer (the
    BOOST authority, research/PUMP_CHANGES_NOV15.md); the data has no signer, so the wallet is found by that rhythm
    (not by its total, which would know the buyback ran to the end), and only its buys up to t are ever used."""
    if coin.get("pts") is None:
        return np.empty(0, dtype=np.int64)
    key = "_agent_full"
    if key not in coin:
        coin[key] = _agent_full(coin)
    idx = coin[key]
    if t is None or not len(idx):
        return idx
    k = int(np.searchsorted(coin["pts"][idx], t, side="right"))
    return idx[:k]


def _agent_full(coin: dict) -> np.ndarray:
    pts, psol, pbuy, pwal = coin["pts"], coin["psol"], coin["pbuy"], coin["pwal"]
    g = coin["g"]
    best, best_key = None, None
    for w in np.unique(pwal):
        m = pwal == w
        n = int(m.sum())
        if n < 3 or not pbuy[m].all():
            continue
        sol = psol[m]
        if np.median(sol) < AGENT_SOL[0] or np.median(sol) > AGENT_SOL[1]:
            continue
        ts = pts[m]
        if ts[0] > g + 120:
            continue
        gap = float(np.median(np.diff(ts)))
        if not AGENT_GAP[0] <= gap <= AGENT_GAP[1]:
            continue
        k = (n, float(sol.sum()))
        if best_key is None or k > best_key:
            best, best_key = w, k
    if best is None:
        return np.empty(0, dtype=np.int64)
    return np.nonzero(pwal == best)[0]


def agent_spent(coin: dict, t: float) -> tuple[int, float, float | None]:
    """(agent buys seen by t, SOL they spent, time of the last one) from swaps with ts <= t."""
    idx = agent_index(coin, t)
    if not len(idx):
        return 0, 0.0, None
    return len(idx), float(coin["psol"][idx].sum()), float(coin["pts"][idx[-1]])


# ------------------------------------------------------------------ prices

def pool_px(coin: dict, t: float) -> float | None:
    """The pool's price at t (last swap at or before it; LATENCY already in t). Raises past g + 900 s."""
    if coin.get("pts") is None:
        return None
    return qlab.pool_px_at(coin["pts"], coin["ppx"], coin["g"], t)


def pool_fill(coin: dict, decision_ts: float) -> tuple[float, float] | None:
    """(fill time, price) of a pool trade decided at decision_ts; None if no swap yet by the fill (no price to
    take) or past the data."""
    t = decision_ts + LAT
    if t > coin["g"] + POOL_END:
        return None
    px = pool_px(coin, t)
    return None if px is None else (t, px)


def curve_fill(coin: dict, decision_ts: float) -> tuple[float, float] | None:
    t = decision_ts + LAT
    px = qlab.fill_curve(coin["cts"], coin["cpx"], decision_ts, coin["g"])
    return None if px is None else (t, px)


def window_pool(coin: dict, t0: float, t1: float) -> slice:
    pts = coin["pts"]
    return slice(int(np.searchsorted(pts, t0, side="left")), int(np.searchsorted(pts, t1, side="right")))


# ------------------------------------------------------------------ pool exits
# An exit spec is a dict. Each returns (fill ts, price, extra_sells) for a position opened before the decision,
# priced in the pool, or None if it can't be priced (no swaps).

def pool_exit(coin: dict, spec: dict, entry_px: float, entry_ts: float) -> tuple[float, float, int] | None:
    g = coin["g"]
    k = spec["kind"]
    if k == "fixed":
        dec = max(g + spec["T"], entry_ts)
        f = pool_fill(coin, min(dec, g + POOL_END - LAT))
        return None if f is None else (f[0], f[1], 0)
    if k == "agent":
        # sell on the agent's first buy seen at/after g+from (decision at its ts), at the latest at g+until
        lo, hi = g + spec.get("from", 294.0), g + spec.get("until", 306.0)
        lo = max(lo, entry_ts)
        idx = agent_index(coin)
        dec = hi
        if len(idx):
            ats = coin["pts"][idx]
            j = int(np.searchsorted(ats, lo, side="left"))
            if j < len(ats) and ats[j] <= hi:
                dec = float(ats[j])
        f = pool_fill(coin, min(max(dec, entry_ts), g + POOL_END - LAT))
        return None if f is None else (f[0], f[1], 0)
    if k == "left":
        # sell on the agent buy after which at most `k` buys' worth of its budget is left (knowable: the budget is
        # fixed); at the latest at g+until
        left_sol = spec["k"] * 0.606
        hi = g + spec.get("until", 400.0)
        idx = agent_index(coin)
        dec = hi
        if len(idx) >= 2:
            ats, cum = coin["pts"][idx], np.cumsum(coin["psol"][idx])
            ok = np.nonzero((AGENT_BUDGET - cum <= left_sol + 1e-9) & (ats >= entry_ts))[0]
            if len(ok) and ats[ok[0]] <= hi:
                dec = float(ats[ok[0]])
        f = pool_fill(coin, min(max(dec, entry_ts), g + POOL_END - LAT))
        return None if f is None else (f[0], f[1], 0)
    if k == "hybrid":
        # today's hybrid: at g+call, under `bar` x the graduation price (ref "grad", the bot's HYBRID_HOLD_X,
        # memebot/strategy/boost.py) or x the entry (ref "entry", a variant): sell now; else the `then` exit
        call = g + spec.get("call", 30.0)
        if entry_ts <= call:
            px = pool_px(coin, call)
            ref = G if spec.get("ref", "grad") == "grad" else entry_px
            if px is None or px / ref < spec.get("bar", 1.1):
                f = pool_fill(coin, call)
                return None if f is None else (f[0], f[1], 0)
        return pool_exit(coin, spec["then"], entry_px, entry_ts)
    if k == "tp":
        # take profit at x the entry (decision on the first swap at/after entry at or above it), else `then`.
        # Nov 15 audit: if `then` can't be priced (a pool data gap at its time), the trade is unpriced: a take-profit
        # firing later would keep a gap coin only when it spikes after the gap (survivorship)
        then = pool_exit(coin, spec["then"], entry_px, entry_ts)
        if then is None:
            return None
        x, until = spec["x"], g + spec.get("until", 880.0)
        sl = window_pool(coin, entry_ts, min(until, g + POOL_END - LAT))
        px = coin["ppx"][sl]
        hit = np.nonzero(px >= x * entry_px)[0]
        stop = spec.get("stop")
        dec = None
        if stop is not None:
            sh = np.nonzero(px <= stop * entry_px)[0]
            if len(sh) and (not len(hit) or sh[0] < hit[0]):
                dec = float(coin["pts"][sl][sh[0]])
        if dec is None and len(hit):
            dec = float(coin["pts"][sl][hit[0]])
        if dec is not None:
            if then[0] - LAT <= dec:
                return then
            f = pool_fill(coin, dec)
            return None if f is None else (f[0], f[1], 0)
        return then
    if k == "trail":
        # sell when the pool falls `drop` under its high since entry (after arming at `arm` x the entry), else then
        # (unpriced if `then` is: the same rule as the take-profit's)
        drop, arm = spec["drop"], spec.get("arm", 0.0)
        then = pool_exit(coin, spec["then"], entry_px, entry_ts)
        if then is None:
            return None
        end = then[0] - LAT
        sl = window_pool(coin, entry_ts, end)
        px = coin["ppx"][sl]
        if not len(px):
            return then
        hi = np.maximum.accumulate(px)
        armed = hi >= arm * entry_px
        hit = np.nonzero(armed & (px <= hi * (1 - drop)))[0]
        if len(hit):
            f = pool_fill(coin, float(coin["pts"][sl][hit[0]]))
            return None if f is None else (f[0], f[1], 0)
        return then
    if k == "split":
        # sell `frac` with exit a and the rest with exit b: one price (size-weighted), one more sale's fee
        a = pool_exit(coin, spec["a"], entry_px, entry_ts)
        b = pool_exit(coin, spec["b"], entry_px, entry_ts)
        if a is None or b is None:
            return None
        fr = spec["frac"]
        return (max(a[0], b[0]), fr * a[1] + (1 - fr) * b[1], 1)
    raise ValueError(k)


def position_exit(coin: dict, spec: dict, entry_ts: float, entry_px: float, dec_ts: float,
                  stop_s: float = CURVE_STOP_S, curve_drop: float | None = None) -> dict | None:
    """Exit of a position bought on the curve (fill entry_ts at entry_px, decided at dec_ts): if the coin completes
    before the curve stop, the pool exit `spec`; else a curve sale stop_s after the decision. curve_drop: while
    still on the curve, sell at the first curve trade at or under (1 - curve_drop) x the entry (decided at that
    trade, filled 2 s later; if the curve completes in those 2 s, the pool exit instead). None: unpriceable."""
    g = coin["g"]
    stop_dec = dec_ts + stop_s
    if curve_drop is not None:
        cts, cpx = coin["cts"], coin["cpx"]
        end = min(stop_dec, g) if g is not None else stop_dec
        i0 = int(np.searchsorted(cts, entry_ts, side="right"))
        i1 = int(np.searchsorted(cts, end, side="left"))
        hit = np.nonzero(cpx[i0:i1] <= (1 - curve_drop) * entry_px)[0]
        if len(hit):
            f = curve_fill(coin, float(cts[i0 + hit[0]]))
            if f is not None:
                return {"exit_ts": f[0], "exit_px": f[1], "venue": "curve", "extra": 0}
    if g is None or g > stop_dec + LAT:
        f = curve_fill(coin, stop_dec)
        if f is None:   # completed in the latency: a pool sale then
            if g is None or coin.get("pts") is None:
                return None
        else:
            return {"exit_ts": f[0], "exit_px": f[1], "venue": "curve", "extra": 0}
    if coin.get("pts") is None:
        return None
    r = pool_exit(coin, spec, entry_px, max(entry_ts, g))
    if r is None:
        return None
    return {"exit_ts": r[0], "exit_px": r[1], "venue": "amm", "extra": r[2]}


def trade(coin: dict, entry_ts: float, entry_px: float, ex: dict, size: float = 1.0, **kw) -> dict:
    ret = qlab.net(entry_px, ex["exit_px"], ex["venue"], extra_sells=ex["extra"])
    d = {"mint": coin["mint"], "day": coin["day"], "entry_ts": entry_ts, "exit_ts": ex["exit_ts"], "ret": ret,
         "size": size, "venue": ex["venue"], "grad": coin["g"] is not None}
    d.update(kw)
    return d


def night(ts: float) -> bool:
    return int((ts % 86400) // 3600) in NIGHT


# ------------------------------------------------------------------ entries

def eoc_entry(coin: dict, x: float, react: float = 0.0, max_x: float = 1.01, window_s: float = WAIT_S,
              need: dict | None = None) -> tuple[float, float, float] | None:
    """End-of-curve buy: the first curve trade at or above x of the graduation price, from the scanner's first look
    on and within the bot's 2 h wait from the trigger; decided at that trade (+react), filled LATENCY later on the
    curve. `need` adds conditions on the climb to it (from trades up to the decision only):
      fast_s: reached x within this many s of first being at 85%+ (the last time it went from under 85% to 85%+)
      buys_60: at least this many SOL of buys in the 60 s up to the decision.
    Returns (decision ts, fill ts, fill px) or None (never there, or the curve completed in the latency)."""
    r = coin["row"]
    cts, cpx = coin["cts"], coin["cpx"]
    t0 = float(r["seen_ts"])
    t1 = min(float(r["t60"]), t0) + window_s
    i0 = int(np.searchsorted(cts, t0, side="left"))
    i1 = int(np.searchsorted(cts, t1, side="right"))
    if i0 >= i1:
        return None
    seg = cpx[i0:i1]
    hit = np.nonzero((seg >= x * G) & (seg <= max_x * G))[0]
    if not len(hit):
        return None
    for h in hit[:50]:
        i = i0 + int(h)
        dec = float(cts[i]) + react
        if need:
            if not _climb_ok(coin, i, dec, need):
                continue
        qlab.check_entry(r, dec)
        f = curve_fill(coin, dec)
        if f is None:
            return None
        return dec, f[0], f[1]
    return None


def _climb_ok(coin: dict, i: int, dec: float, need: dict) -> bool:
    cts, cpx, csol, cbuy = coin["cts"], coin["cpx"], coin["csol"], coin["cbuy"]
    if "fast_s" in need:
        below = np.nonzero(cpx[:i + 1] < 0.85 * G)[0]
        start = cts[below[-1] + 1] if len(below) and below[-1] + 1 <= i else cts[0]
        if dec - start > need["fast_s"]:
            return False
    if "buys_60" in need:
        j = int(np.searchsorted(cts, dec - 60, side="left"))
        k = int(np.searchsorted(cts, dec, side="right"))
        if csol[j:k][cbuy[j:k]].sum() < need["buys_60"]:
            return False
    if "net_60" in need:
        j = int(np.searchsorted(cts, dec - 60, side="left"))
        k = int(np.searchsorted(cts, dec, side="right"))
        s, b = csol[j:k], cbuy[j:k]
        if s[b].sum() - s[~b].sum() < need["net_60"]:
            return False
    return True


def pool_state(coin: dict, t: float) -> dict:
    """What a live reader knows of the pool at t (swaps ts <= t): price, its ratio to the graduation price, the
    high, the agent's buys so far, the other wallets' net SOL in the last 30 s."""
    g = coin["g"]
    pts = coin["pts"]
    k = int(np.searchsorted(pts, t, side="right"))
    if k == 0:
        return {"n": 0}
    px = coin["ppx"][:k]
    n_a, spent, last_a = agent_spent(coin, t)
    aidx = set(agent_index(coin, t).tolist())
    j = int(np.searchsorted(pts, t - 30, side="left"))
    flow = 0.0
    for q in range(j, k):
        if q in aidx:
            continue
        flow += coin["psol"][q] if coin["pbuy"][q] else -coin["psol"][q]
    return {"n": k, "px": float(px[-1]), "x": float(px[-1]) / G, "hi": float(px.max()), "open": float(px[0]) / G,
            "agent_n": n_a, "agent_sol": spent, "agent_last": last_a, "flow30": flow, "age": t - g}


# ------------------------------------------------------------------ the score helpers

def concurrency(trades: list[dict]) -> int:
    ev = sorted([(t["entry_ts"], 1) for t in trades] + [(t["exit_ts"], -1) for t in trades], key=lambda e: (e[0], e[1]))
    cur = best = 0
    for _, d in ev:
        cur += d
        best = max(best, cur)
    return best


def cap_positions(trades: list[dict], cap: int) -> list[dict]:
    """Keep trades in entry order while fewer than `cap` are open (the bot's slots)."""
    out, open_ = [], []
    for t in sorted(trades, key=lambda t: t["entry_ts"]):
        open_ = [x for x in open_ if x > t["entry_ts"]]
        if len(open_) < cap:
            out.append(t)
            open_.append(t["exit_ts"])
    return out


def split_days(ds: list[str]) -> tuple[list[str], list[str]]:
    """Discovery's walk-forward halves: choose on the earlier weeks, check on the later ones."""
    weeks = sorted({qlab.week_of(d) for d in ds})
    cut = weeks[len(weeks) // 2]
    return [d for d in ds if qlab.week_of(d) < cut], [d for d in ds if qlab.week_of(d) >= cut]


if __name__ == "__main__":
    import time

    t0 = time.time()
    prefetch(qlab.days("discovery"))
    print(f"done in {time.time() - t0:.0f} s")
