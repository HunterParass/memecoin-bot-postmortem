"""filter-ml's features (the quant round, Ideas #404): the market's state and a compact set of the coin's own tape at
the bot's decision on each of the rule's buys, from qlab only. Shared by pipeline.py (research) and finalists.py (the
exam), so the frozen model sees at the exam exactly what it was trained on.

The decision time (dec) is qlab's decision_ts: the earlier of the bot's look and the priced entry less 2 s (on 44% of
the discovery buys the shadow book's entry comes before the look). A look at p sees the trades of the seconds that are
over (history_backtest.LOOK_LAG_S = 1 s), so the coin's own features use trades with ts <= dec - 1; market events
(triggers, graduations, the rule's closed trades, graduates' g+300 s pool prices) count only if they were over before
dec.

What is NOT used, ever, for a decision: the coin's own g / t85 / ret / exit (except t85 rebuilt from its trades up to
dec), any trade after dec, a graduate's pool before its g+300 s price is in the past, or the curve trades of coins
that had not reached 85% by dec (the data holds curve trades only of coins that reach 85%, so counting the others'
flow would know their future).
"""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

LAG = 1.0            # the look sees the seconds that are over
H = 3600.0
HOLD_S = 300.0       # a graduate "held up" if its pool price at g+300 s is at the curve's completion price or more
RET_CLIP = (-100.0, 200.0)

MARKET = ["trig_1h", "trig_3h", "trig_6h", "grad_1h", "grad_3h", "grad_6h", "gshare_6h",
          "rule_n_6h", "rule_mean_6h", "rule_win_6h", "rule_last10", "rule_mean_24h",
          "held_6h", "px300_6h", "held_n_6h", "hour", "weekday", "flow_1h", "flow_15m", "tape_1h"]
COIN = ["age_trig_min", "age85_min", "climb_s", "wait85_s", "n_1m", "n_5m", "bshare_1m", "bshare_5m",
        "bsol_5m", "vol_5m", "net_5m", "avgbuy_5m", "under_high", "frac_now", "tape_vol", "tape_n"]
# round 2 (added after round 1's walk-forward; counted): how far the coin is from completing its curve at the pace
# of its last minutes. On a constant-product curve the price goes with the square of the virtual SOL, so the SOL still
# needed from a price at fraction f of the graduation price is X_COMPLETE * (1 - sqrt(f)).
ETA = ["net_1m", "need_sol", "eta_1m", "eta_5m"]
ALL = MARKET + COIN + ETA
X_COMPLETE = 30.0 * 1_073_000_000.0 / (1_073_000_000.0 - 793_100_000.0)   # memebot.constants' virtual SOL at the end
ETA_CAP = 240.0


def prev_day(day: str) -> str:
    return (datetime.strptime(day, "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")


def decision_ts(df: pd.DataFrame) -> np.ndarray:
    """The bot's look, but never later than 2 s before the entry the rule's `ret` is priced from: on discovery the
    shadow book's entry is before the look on 44% of the buys (by 15 s at the median of those), and a feature from
    after the entry would see part of the trade's own result. (qlab's own decision_ts since Nov 15: the same.)"""
    if "decision_ts" in df:
        return pd.to_numeric(df["decision_ts"], errors="coerce").to_numpy(float)
    look = pd.to_numeric(df["look_ts"], errors="coerce").to_numpy(float)
    ent = pd.to_numeric(df["entry_ts"], errors="coerce").to_numpy(float)
    return np.where(np.isfinite(look), np.minimum(look, ent - 2.0), ent - 2.0)


def genuine(df: pd.DataFrame) -> np.ndarray:
    """A buy row whose outcome is its own: qlab joins the outcomes on the mint alone, so a coin that triggered on
    more than one day carries its one trade on every trigger row (7 of the 1,554 eligible rows on discovery). The
    trade belongs to the row it entered after, within the 2 h wait (6 h of slack)."""
    lag = pd.to_numeric(df["entry_ts"], errors="coerce").to_numpy(float) - df["t60"].to_numpy(float)
    return (lag >= -1.0) & (lag <= 6 * 3600.0)


def _count(sorted_ts: np.ndarray, lo: float, hi: float) -> int:
    """Events with lo <= ts < hi."""
    return int(np.searchsorted(sorted_ts, hi, side="left") - np.searchsorted(sorted_ts, lo, side="left"))


def minute_flow(lab, day: str) -> pd.DataFrame:
    """Curve SOL a (coin, minute) of the day's trigger coins: mint, minute (start, s), sol, n."""
    c = lab.curve(day)
    if c.empty:
        return pd.DataFrame({"mint": [], "minute": [], "sol": [], "n": []})
    c = c[["mint", "ts", "sol"]].copy()
    c["minute"] = np.floor(c["ts"].to_numpy(float) / 60.0) * 60.0
    out = c.groupby(["mint", "minute"], sort=False).agg(sol=("sol", "sum"), n=("sol", "size")).reset_index()
    return out


def pool_summary(lab, coins_rows: pd.DataFrame) -> pd.DataFrame:
    """Each graduate's pool price at g+30 s and g+300 s over the curve's completion price (lab.G): mint, g, px30,
    px300. A graduate without a swap by then gets NaN."""
    gr = coins_rows[coins_rows["g"].notna()][["mint", "g"]].drop_duplicates("mint")
    if gr.empty:
        return pd.DataFrame({"mint": [], "g": [], "px30": [], "px300": []})
    p = lab.pools(list(gr["mint"]))
    rows = []
    by = {m: d for m, d in p.groupby("mint")} if not p.empty else {}
    for m, g in zip(gr["mint"], gr["g"]):
        d = by.get(m)
        if d is None or d.empty:
            rows.append((m, g, np.nan, np.nan))
            continue
        ts, px = d["ts"].to_numpy(float), d["px"].to_numpy(float)
        o = np.argsort(ts, kind="stable")
        ts, px = ts[o], px[o]
        out = []
        for t in (g + 30.0, g + HOLD_S):
            i = int(np.searchsorted(ts, t, side="right")) - 1
            out.append(px[i] / lab.G if i >= 0 else np.nan)
        rows.append((m, g, out[0], out[1]))
    return pd.DataFrame(rows, columns=["mint", "g", "px30", "px300"])


class Market:
    """The market's state from everything known before a decision: the coins table (rows of the decision's day and
    earlier only), the minute flow of the days around it and the graduates' pool prices."""

    def __init__(self, coins_rows: pd.DataFrame, flows: pd.DataFrame, pools: pd.DataFrame, covered_from: float = 0.0):
        # covered_from: the data has no gap after this time (a missing day before it: a window reaching back past it
        # would count too little, so it gives NaN instead)
        self.covered_from = covered_from
        cr = coins_rows
        self.t60 = np.sort(cr["t60"].to_numpy(float))                 # every trigger (a coin may trigger twice)
        tv = cr[["t60", "tape_vol"]].sort_values("t60")
        self.tape_t = tv["t60"].to_numpy(float)
        self.tape_cum = np.concatenate([[0.0], np.cumsum(np.nan_to_num(tv["tape_vol"].to_numpy(float)))])
        self.g = np.sort(cr[["mint", "g"]].dropna().drop_duplicates()["g"].to_numpy(float))
        if "eligible" in cr:
            r = cr[cr["eligible"] & cr["exit_ts"].notna() & cr["ret"].notna()]
            r = r[genuine(r)].sort_values("exit_ts")
        else:
            r = cr.iloc[:0]
        self.r_exit = r["exit_ts"].to_numpy(float)
        self.r_ret = np.clip(r["ret"].to_numpy(float), *RET_CLIP)
        self.r_mint = r["mint"].to_numpy()
        std = set(cr.loc[cr["standard"], "mint"]) if "standard" in cr else set(cr["mint"])
        pl = pools[pools["px300"].notna() & pools["mint"].isin(std)].drop_duplicates("mint").copy()
        pl["known"] = pl["g"] + HOLD_S + LAG
        pl = pl.sort_values("known")
        self.p_known = pl["known"].to_numpy(float)
        self.p_g = pl["g"].to_numpy(float)
        self.p_px300 = pl["px300"].to_numpy(float)
        t85 = {(m, d): t for m, d, t in zip(cr["mint"], cr["day"], cr["t85"])}
        f = flows
        if len(f):
            f = f.assign(t85=[t85.get(k, np.nan) for k in zip(f["mint"], f["fday"])])
            f = f[f["t85"].notna()]
        else:
            f = f.assign(t85=[])
        self.f_min = f["minute"].to_numpy(float)
        self.f_t85 = f["t85"].to_numpy(float)
        self.f_sol = f["sol"].to_numpy(float)
        self.f_mint = f["mint"].to_numpy()

    def at(self, dec: float, mint: str) -> dict:
        x: dict = {}
        for h in (1, 3, 6):
            x[f"trig_{h}h"] = _count(self.t60, dec - h * H, dec)
            x[f"grad_{h}h"] = _count(self.g, dec - h * H, dec)
        x["gshare_6h"] = x["grad_6h"] / x["trig_6h"] if x["trig_6h"] else np.nan
        # the rule's own results: its buys closed before this decision (never this coin)
        i1 = int(np.searchsorted(self.r_exit, dec, side="left"))
        for h, name in ((6, "6h"), (24, "24h")):
            i0 = int(np.searchsorted(self.r_exit, dec - h * H, side="left"))
            rr = self.r_ret[i0:i1][self.r_mint[i0:i1] != mint]
            if h == 6:
                x["rule_n_6h"] = len(rr)
                x["rule_win_6h"] = float(np.mean(rr > 0)) if len(rr) else np.nan
            x[f"rule_mean_{name}"] = float(np.mean(rr)) if len(rr) else np.nan
        last = self.r_ret[max(0, i1 - 11):i1][self.r_mint[max(0, i1 - 11):i1] != mint][-10:]
        x["rule_last10"] = float(np.mean(last)) if len(last) >= 3 else np.nan
        # graduates of the last 6 h whose g+300 s pool price is in the past
        j1 = int(np.searchsorted(self.p_known, dec, side="left"))
        sel = self.p_g[:j1] >= dec - 6 * H
        px = self.p_px300[:j1][sel]
        x["held_n_6h"] = len(px)
        x["held_6h"] = float(np.mean(px >= 1.0)) if len(px) >= 3 else np.nan
        x["px300_6h"] = float(np.median(px)) if len(px) >= 3 else np.nan
        for k, h in (("trig_1h", 1), ("trig_3h", 3), ("trig_6h", 6), ("grad_1h", 1), ("grad_3h", 3), ("grad_6h", 6),
                     ("gshare_6h", 6), ("rule_n_6h", 6), ("rule_win_6h", 6), ("rule_mean_6h", 6),
                     ("rule_mean_24h", 24), ("held_n_6h", 6), ("held_6h", 6), ("px300_6h", 6)):
            if dec - h * H < self.covered_from:
                x[k] = np.nan
        d = datetime.fromtimestamp(dec, tz=timezone.utc)
        x["hour"] = d.hour + d.minute / 60.0
        x["weekday"] = d.weekday()
        # SOL through the curves of coins that had reached 85% before the decision (minutes over by then; not this
        # coin)
        ok = (self.f_t85 < dec - LAG) & (self.f_min + 60.0 <= dec) & (self.f_mint != mint)
        for w, name in ((H, "flow_1h"), (900.0, "flow_15m")):
            m = ok & (self.f_min >= dec - w)
            x[name] = float(self.f_sol[m].sum())
        a = int(np.searchsorted(self.tape_t, dec - H, side="left"))
        b = int(np.searchsorted(self.tape_t, dec, side="left"))
        x["tape_1h"] = float(self.tape_cum[b] - self.tape_cum[a])
        if dec - H < self.covered_from:
            x["flow_1h"] = x["tape_1h"] = np.nan
        if dec - 900.0 < self.covered_from:
            x["flow_15m"] = np.nan
        return x


def coin_features(row, trades: pd.DataFrame | None, dec: float, G: float) -> dict:
    """The coin's own tape up to dec - LAG: its curve trades (ts, px, sol, is_buy in order)."""
    x = {k: np.nan for k in COIN + ETA}
    created = row["created"] if pd.notna(row["created"]) else row["t60"]
    x["age_trig_min"] = (row["t60"] - created) / 60.0
    x["tape_vol"] = float(row["tape_vol"]) if pd.notna(row["tape_vol"]) else np.nan
    x["tape_n"] = float(row["tape_n"]) if pd.notna(row["tape_n"]) else np.nan
    if trades is None or trades.empty:
        return x
    t = trades[trades["ts"] <= dec - LAG]
    if t.empty:
        return x
    ts, px = t["ts"].to_numpy(float), t["px"].to_numpy(float)
    sol, buy = t["sol"].to_numpy(float), t["is_buy"].to_numpy(bool)
    after = ts >= row["t60"]
    hit = np.nonzero(after & (px >= 0.85 * G))[0]
    if len(hit):
        t85 = ts[hit[0]]
        x["age85_min"] = (t85 - created) / 60.0
        x["climb_s"] = t85 - row["t60"]
        x["wait85_s"] = dec - t85
    px_now = px[-1]
    high = np.max(px[after]) if after.any() else px_now
    if pd.notna(row.get("seen_high")):
        high = max(high, float(row["seen_high"]))
    x["under_high"] = 1.0 - px_now / high if high > 0 else np.nan
    x["frac_now"] = px_now / G
    for w, s in ((60.0, "1m"), (300.0, "5m")):
        m = ts > dec - LAG - w
        n = int(m.sum())
        x[f"n_{s}"] = n
        x[f"bshare_{s}"] = float(buy[m].mean()) if n else np.nan
        if s == "5m":
            bs, ss = float(sol[m & buy].sum()), float(sol[m & ~buy].sum())
            x["vol_5m"] = bs + ss
            x["bsol_5m"] = bs / (bs + ss) if bs + ss > 0 else np.nan
            x["net_5m"] = bs - ss
            nb = int((m & buy).sum())
            x["avgbuy_5m"] = bs / nb if nb else np.nan
        else:
            x["net_1m"] = float(sol[m & buy].sum() - sol[m & ~buy].sum())
    x["need_sol"] = X_COMPLETE * (1.0 - math.sqrt(min(max(x["frac_now"], 0.0), 1.0)))
    for s, mins in (("1m", 1.0), ("5m", 5.0)):
        rate = x[f"net_{s}"] / mins
        x[f"eta_{s}"] = min(ETA_CAP, x["need_sol"] / rate) if rate > 0 else ETA_CAP
    return x


def day_rows(lab, day: str, cache: dict) -> pd.DataFrame:
    """qlab.day_coins(day), cached (the exam runs a finalist a day at a time: on an exam day coins('discovery') has
    none of it)."""
    key = ("coins", day)
    if key not in cache:
        cache[key] = lab.day_coins(day)
    return cache[key]


def day_features(lab, day: str, cache: dict | None = None) -> pd.DataFrame:
    """The rule's buys of `day` (eligible, by trigger day as baseline() counts them) with their features. Reads `day`
    and the day before only (qlab.day_coins, curve, pools), and of those only what each decision's time allows.
    Research and exam both come through here, so the model sees at the exam what it was trained on."""
    cache = cache if cache is not None else {}
    pd_ = prev_day(day)
    have = set(lab.all_days())                         # the names of the days with data (no data read)
    near = [d for d in (pd_, day) if d in have]
    rows = pd.concat([day_rows(lab, d, cache) for d in near], ignore_index=True)
    buys = rows[(rows["day"] == day) & rows["eligible"]].copy()
    buys = buys[genuine(buys)]
    if buys.empty:
        return pd.DataFrame()
    flows = []
    for d in near:
        key = ("flow", d)
        if key not in cache:
            cache[key] = minute_flow(lab, d)
        flows.append(cache[key].assign(fday=d))
    flows = pd.concat(flows) if flows else pd.DataFrame({"mint": [], "minute": [], "sol": [], "n": [], "fday": []})
    pls = []
    for d in near:
        key = ("pool", d)
        if key not in cache:
            cache[key] = pool_summary(lab, rows[rows["day"] == d])
        pls.append(cache[key])
    pls = pd.concat(pls) if pls else pd.DataFrame({"mint": [], "g": [], "px30": [], "px300": []})
    d0 = datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()
    mk = Market(rows, flows, pls, covered_from=d0 - 86400.0 if pd_ in have else d0)
    tr = lab.curve(day, mints=list(buys["mint"]))
    by = {m: d.sort_values("ord") for m, d in tr.groupby("mint")} if not tr.empty else {}
    buys["dec"] = decision_ts(buys)
    out = []
    for _, r in buys.iterrows():
        dec = float(r["dec"])
        if not math.isfinite(dec):
            continue
        x = {"mint": r["mint"], "day": day, "dec": dec, "entry_ts": r["entry_ts"], "exit_ts": r["exit_ts"],
             "ret": r["ret"], "ret_look": r.get("ret_look", np.nan), "look_ts": r.get("look_ts"),
             "grad": r.get("grad"), "reason": r.get("reason")}
        x.update(mk.at(dec, r["mint"]))
        x.update(coin_features(r, by.get(r["mint"]), dec, lab.G))
        out.append(x)
    return pd.DataFrame(out)
