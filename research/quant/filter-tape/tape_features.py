"""filter-tape (the quant round, Ideas #404): a buy's features from the coin's own curve trading before the decision.

The decision time D is the bot's look (`look_ts`), or `entry_ts - 2` where that is earlier or there is no look. A look at D sees the
seconds that are over by then (history_backtest.LOOK_LAG_S), so every feature here reads only trades with
ts <= D - 1, and the coin row's columns known at the trigger (created, t60, px60, seen_*, tape_vol, tape_n). Never g,
t85 (the 85% time is re-found from the visible trades), ret, exit or anything after D.

  build(days)        -> one row a bought coin of those days with every feature (cached per day under cache/)
  coin_features(...) -> the features of one coin at one decision time (what finalists.py calls at exam time)
"""

from __future__ import annotations

import math
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import qlab  # noqa: E402

G = qlab.G
SEE_LAG = 1.0          # a look at D sees the trades of the seconds over by then: ts <= D - 1
POLL_S = 5.0
CHECK_S = 15.0
TINY_SOL = 0.05        # a "tiny" trade (bots, dust)
WINDOWS = (30, 60, 300)
FEATURE_V = 5          # bump when a feature changes: the cache is made again

nan = float("nan")


def isnum(v) -> bool:
    return v is not None and not (isinstance(v, float) and math.isnan(v))


def decision_ts(row) -> float:
    """The bot's look, or 2 s before the rule's entry if that is earlier (the outcomes' shadow entry is 15 s or more
    before the look on 44% of the eligible buys: a feature read at the look would see the trade's own first seconds)."""
    if isnum(row.get("decision_ts")):                 # qlab's own column (Nov 15): the same rule
        return float(row["decision_ts"])
    lt, et = row.get("look_ts"), row.get("entry_ts")
    ent = float(et) - 2.0 if isnum(et) else float("inf")
    return min(float(lt), ent) if isnum(lt) else ent


def _px_at(ts, px, t):
    i = int(np.searchsorted(ts, t, side="right")) - 1
    return nan if i < 0 else float(px[i])


def _safe_div(a, b):
    return a / b if b else nan


def coin_features(ts, px, sol, isb, coin, D: float) -> dict:
    """ts, px, sol, isb: one coin's curve trades in order (numpy). coin: its coins() row (a dict or Series).
    D: the decision time. Only trades with ts <= D - SEE_LAG are read."""
    cut = int(np.searchsorted(ts, D - SEE_LAG, side="right"))
    ts, px, sol, isb = ts[:cut], px[:cut], sol[:cut], isb[:cut]
    x = px / G
    t60 = float(coin["t60"])
    seen = float(coin["seen_ts"]) if isnum(coin.get("seen_ts")) else nan
    created = float(coin["created"]) if isnum(coin.get("created")) else t60
    now = D - SEE_LAG
    f: dict = {"D": D, "n_vis": len(ts)}
    dt = datetime.fromtimestamp(D, tz=timezone.utc)
    f["hour"] = dt.hour + dt.minute / 60.0
    f["weekday"] = dt.weekday()
    f["age_seen_s"] = (seen - created) if isnum(seen) else nan
    f["age_D_min"] = (D - created) / 60.0
    f["seen_after_t60_s"] = (seen - t60) if isnum(seen) else nan
    f["tape_vol"] = float(coin.get("tape_vol", nan))
    f["tape_n"] = float(coin.get("tape_n", nan))
    f["seen_under_high"] = (1 - float(coin["seen_px"]) / float(coin["seen_high"])
                            if isnum(coin.get("seen_px")) and isnum(coin.get("seen_high")) and coin["seen_high"] else nan)
    if not len(ts):
        return f
    after = ts >= t60
    i60 = int(np.argmax(after)) if after.any() else len(ts)
    # the first visible trade at 85%+ since the trigger (re-found here: the column t85 is the whole wait's)
    hit85 = np.nonzero(after & (x >= 0.85))[0]
    hit75 = np.nonzero(after & (x >= 0.75))[0]
    t85o = float(ts[hit85[0]]) if len(hit85) else nan
    t75o = float(ts[hit75[0]]) if len(hit75) else nan
    f["climb_60_85_s"] = t85o - t60
    f["climb_75_85_s"] = t85o - t75o
    f["seen_to_85_s"] = t85o - seen if isnum(seen) else nan
    f["at85_to_D_s"] = D - t85o
    # the bot's look: scans every POLL_S from the trigger; the first one that finds it at 85%+ starts the 15 s clock
    first_scan = nan
    if isnum(seen) and isnum(t85o):
        p = seen + POLL_S
        k0 = max(0.0, math.ceil((t85o + SEE_LAG - p) / POLL_S))
        p += k0 * POLL_S
        while p <= D + 1e-6:
            if _px_at(ts, px, p - SEE_LAG) / G >= 0.85:
                first_scan = p
                break
            p += POLL_S
    f["look_wait_s"] = D - first_scan
    f["relooks"] = round((D - first_scan - CHECK_S) / 60.0) if isnum(first_scan) else nan
    xD = float(x[-1])
    f["x_D"] = xD
    xs = x[i60:]
    tss = ts[i60:]
    if len(xs):
        high = float(xs.max())
        f["high_D"] = high
        f["under_high_D"] = 1 - xD / high
        run = np.maximum.accumulate(xs)
        f["maxdd_since60"] = float((1 - xs / run).max())
        if isnum(t85o):
            j = int(np.searchsorted(tss, t85o, side="left"))
            post = xs[j:]
            above = post >= 0.85
            f["n_fall85"] = int(np.sum(above[:-1] & ~above[1:])) if len(post) > 1 else 0
            # time share at 85%+ from the first 85% to the look
            tt = np.append(tss[j:], now)
            dur = np.diff(tt)
            tot = dur.sum()
            f["frac_above85"] = float(dur[above].sum() / tot) if tot > 0 else 1.0
            run85 = np.maximum.accumulate(post)
            f["maxdd_after85"] = float((1 - post / run85).max())
            climb = xs[: j + 1]
            if len(climb) > 1:
                f["path_eff_climb"] = float((climb[-1] - climb[0]) / np.abs(np.diff(climb)).sum())
            cs, cb = sol[i60: i60 + j + 1], isb[i60: i60 + j + 1]
            bsol = cs[cb]
            f["climb_n"] = len(cs)
            f["climb_buy_sol"] = float(bsol.sum())
            f["climb_avg_buy"] = float(bsol.mean()) if len(bsol) else nan
            f["climb_top1"] = _safe_div(float(bsol.max()) if len(bsol) else 0.0, float(bsol.sum()))
            f["climb_sell_share"] = _safe_div(float(cs[~cb].sum()), float(cs.sum()))
            f["climb_tiny"] = float(np.mean(cs < TINY_SOL)) if len(cs) else nan
            f["climb_rate"] = _safe_div(len(cs), max(1.0, t85o - t60))
    for lag, name in ((15, "look_move"), (60, "move_60"), (300, "move_300")):
        x0 = _px_at(ts, px, now - lag) / G
        f[name] = xD / x0 - 1 if isnum(x0) and x0 > 0 else nan
    for W in WINDOWS:
        m = ts > now - W
        s, b = sol[m], isb[m]
        bs, ss = float(s[b].sum()), float(s[~b].sum())
        f[f"n_{W}"] = int(m.sum())
        f[f"nbuy_{W}"] = int(b.sum())
        f[f"nsell_{W}"] = int((~b).sum())
        f[f"buysol_{W}"] = bs
        f[f"sellsol_{W}"] = ss
        f[f"vol_{W}"] = bs + ss
        f[f"bshare_{W}"] = _safe_div(bs, bs + ss)
        f[f"net_{W}"] = bs - ss
        f[f"top1buy_{W}"] = _safe_div(float(s[b].max()) if b.any() else 0.0, bs)
        f[f"avgbuy_{W}"] = _safe_div(bs, int(b.sum()))
        f[f"tiny_{W}"] = float(np.mean(s < TINY_SOL)) if len(s) else nan
        f[f"medsize_{W}"] = float(np.median(s)) if len(s) else nan
    f["nsell_5"] = int(((ts > now - 5) & ~isb).sum())   # sells in the 5 s the look sees before it (ts >= D - 5)
    m10 = ts > now - 10
    f["sellsol_10"] = float(sol[m10 & ~isb].sum())
    f["nsell_10"] = int((m10 & ~isb).sum())
    f["bigsell_60"] = _safe_div(float(sol[(ts > now - 60) & ~isb].max()) if ((ts > now - 60) & ~isb).any() else 0.0,
                                f["buysol_60"])
    f["accel_60"] = f["n_60"] / max(1.0, (f["n_300"] - f["n_60"]) / 4.0)
    m60 = ts > now - 60
    lx = np.log(x[m60])
    f["volat_60"] = float(np.std(np.diff(lx))) if len(lx) > 2 else nan
    sells = np.nonzero(~isb)[0]
    f["since_sell_s"] = now - float(ts[sells[-1]]) if len(sells) else nan
    f["since_trade_s"] = now - float(ts[-1])
    return f


def day_features(day: str, coins_df: pd.DataFrame, c=None, lab=None) -> pd.DataFrame:
    """Features of the coins_df rows (one day's, each with look_ts or entry_ts) from that day's curve trades."""
    lab = lab or qlab
    rows = coins_df.to_dict("records")
    if not rows:
        return pd.DataFrame()
    tr = lab.curve(day, [r["mint"] for r in rows], c=c)
    groups = {m: g for m, g in tr.groupby("mint", sort=False)}
    out = []
    for r in rows:
        g = groups.get(r["mint"])
        D = decision_ts(r)
        if g is None or not isnum(D):
            f = {"D": D, "n_vis": 0}
        else:
            f = coin_features(g["ts"].to_numpy(float), g["px"].to_numpy(float), g["sol"].to_numpy(float),
                              g["is_buy"].to_numpy(bool), r, D)
        f["mint"] = r["mint"]
        f["day"] = day
        out.append(f)
    return pd.DataFrame(out)


def build(days: list[str] | None = None, which: str = "bought", refresh: bool = False) -> pd.DataFrame:
    """One row a coin of `which` ('bought': every buy of the rule, day and night; 'eligible') of the discovery days,
    with its outcome columns and every feature. Cached per day."""
    cache = HERE / "cache" / qlab.DATA.name       # the synthetic folder's days never mix with the real ones
    cache.mkdir(parents=True, exist_ok=True)
    cs = qlab.coins()
    days = days or sorted(cs["day"].unique())
    c = qlab.con()
    parts = []
    for d in days:
        p = cache / f"feat_v{FEATURE_V}_{which}_{d}.parquet"
        if p.exists() and not refresh:
            parts.append(pd.read_parquet(p))
            continue
        sub = cs[(cs["day"] == d) & cs[which].astype(bool)]
        fd = day_features(d, sub, c=c)
        if not fd.empty:
            fd.to_parquet(p, index=False)
        parts.append(fd)
    feats = pd.concat([p for p in parts if not p.empty], ignore_index=True) if parts else pd.DataFrame()
    if feats.empty:
        return feats
    keep = ["mint", "day", "eligible", "bought", "ret", "grad", "entry_ts", "exit_ts", "look_ts", "decision_ts", "t60",
            "reason"]
    # (a coin that triggered on two days has a coins() row each, both joined to its one outcome, as the baseline counts)
    return cs[cs[which].astype(bool)][[k for k in keep if k in cs]].merge(feats, on=["mint", "day"], how="inner")


if __name__ == "__main__":
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 80)
    df = build(refresh="--refresh" in sys.argv)
    print(df.shape)
    print(df.describe().T.to_string())
