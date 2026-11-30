"""Shared code for the S&P 500 addition study (PLAN.md): the price panel, the event dates (T1, D0), costs, the matched
random-stock null, the rules' returns, the block bootstrap and the one-at-a-time $2,000 account.

Conventions: the trading calendar is SPY's; every stock is aligned to it (a missing bar is NaN). Total return uses
Yahoo's adjusted close; an adjusted open = open x adjusted close / close on that day. Dollar volume = close x volume
(both split-adjusted, so their product is the day's real dollar volume). The last complete trading day is END.
"""
import gzip
import json
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.environ.get("R8IDX_RAW", "/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/"
                     "scratchpad/r8indexadds")
CACHE = os.path.join(RAW, "cache")
END = pd.Timestamp("2026-11-27")
FIT_END = pd.Timestamp("2014-12-31")
FIT_PRICE_CUT = pd.Timestamp("2015-04-30")
SCORE_START = pd.Timestamp("2015-01-01")

# PLAN.md section 4: cost a side by median daily dollar volume; extra slippage on a trade at the open
COST_TIERS = [(500e6, 0.0005), (100e6, 0.0010), (0.0, 0.0020)]
OPEN_SLIP = 0.0010
REL_VOL_MIN = 3.0
N_MATCH = 10
K = 5
LEVEL = 0.05 / K
BLOCK = 3
NBOOT = 10000
SEED = 20261130

RULES = {  # name: (events, entry day: "t1" or an offset from D0, entry at "open"/"close", exit offset from D0)
    "ADD-OPEN-D0": ("add", "t1", "open", 0),
    "ADD-CLOSE-D0": ("add", "t1", "close", 0),
    "ADD-OPEN-D5": ("add", "t1", "open", 5),
    "ADD-OPEN-D20": ("add", "t1", "open", 20),
    "DEL-REBOUND": ("del", 0, "close", 20),
}
DESC_RULES = {  # descriptive only, no verdict (PLAN.md section 3): the reversal after inclusion, deletions a day later
    "ADD-AFTER-D0-5": ("add", 0, "close", 5),
    "ADD-AFTER-D0-20": ("add", 0, "close", 20),
    "ADD-AFTER-D0-60": ("add", 0, "close", 60),
    "DEL-REBOUND-D1": ("del", 1, "close", 21),
    "DEL-AFTER-D0-5": ("del", 0, "close", 5),
    "DEL-AFTER-D0-60": ("del", 0, "close", 60),
}
ALL_RULES = {**RULES, **DESC_RULES}


# ---------------------------------------------------------------- the price panel

def _parse(path):
    with gzip.open(path, "rb") as f:
        d = json.loads(f.read())["chart"]["result"][0]
    off = d["meta"].get("gmtoffset", -18000)
    ts = np.array(d["timestamp"], dtype="int64")
    q = d["indicators"]["quote"][0]
    idx = pd.to_datetime(ts + off, unit="s").normalize()
    df = pd.DataFrame({k: np.array(q.get(k) or [np.nan] * len(ts), dtype=float)
                       for k in ("open", "close", "volume")}, index=idx)
    adj = d["indicators"].get("adjclose")
    df["adj"] = np.array(adj[0]["adjclose"], dtype=float) if adj and adj[0].get("adjclose") else df["close"]
    df = df[~df.index.duplicated(keep="last")].dropna(subset=["close"])
    df = df[df["close"] > 0]
    df.loc[~(df["open"] > 0), "open"] = np.nan
    return df


def build_panel(cal="SPY"):
    """Read every Yahoo download once and save aligned float32 matrices (days x tickers) to the scratch cache."""
    ydir = os.path.join(RAW, "yahoo")
    files = sorted(f for f in os.listdir(ydir) if f.endswith(".json.gz"))
    spy = _parse(os.path.join(ydir, f"{cal}.json.gz"))  # the trading calendar (SPY; another only in a smoke test)
    days = spy.index[spy.index <= END]
    tick = [f[:-8] for f in files]
    shape = (len(days), len(tick))
    out = {k: np.full(shape, np.nan, dtype=np.float32) for k in ("aopen", "aclose", "vol", "dvol")}
    for j, f in enumerate(files):
        df = _parse(os.path.join(ydir, f)).reindex(days)
        ratio = df["adj"] / df["close"]
        out["aopen"][:, j] = (df["open"] * ratio).to_numpy()
        out["aclose"][:, j] = df["adj"].to_numpy()
        out["vol"][:, j] = df["volume"].to_numpy()
        out["dvol"][:, j] = (df["close"] * df["volume"]).to_numpy()
    os.makedirs(CACHE, exist_ok=True)
    np.savez(os.path.join(CACHE, "panel.npz"), days=days.values.astype("datetime64[D]"), tick=np.array(tick), **out)
    return len(days), len(tick)


class Panel:
    def __init__(self, cut=None):
        z = np.load(os.path.join(CACHE, "panel.npz"))
        self.days = pd.DatetimeIndex(z["days"].astype("datetime64[ns]"))
        n = len(self.days) if cut is None else int(np.searchsorted(self.days.values, np.datetime64(cut), "right"))
        self.days = self.days[:n]
        self.tick = list(z["tick"])
        self.col = {t: j for j, t in enumerate(self.tick)}
        for k in ("aopen", "aclose", "vol", "dvol"):
            setattr(self, k, z[k][:n])
        self.n = n

    def idx_on_or_after(self, d):
        return int(np.searchsorted(self.days.values, np.datetime64(pd.Timestamp(d)), "left"))

    def idx_after(self, d):
        return int(np.searchsorted(self.days.values, np.datetime64(pd.Timestamp(d)), "right"))

    def idx_on_or_before(self, d):
        return int(np.searchsorted(self.days.values, np.datetime64(pd.Timestamp(d)), "right")) - 1


def cost_side(size):
    for lo, c in COST_TIERS:
        if size >= lo:
            return c
    return COST_TIERS[-1][1]


def net_of(gross, size, entry_part, mult=1.0):
    c = cost_side(size) * mult
    slip = OPEN_SLIP * mult if entry_part == "open" else 0.0
    return (1.0 + gross) * (1.0 - c - slip) * (1.0 - c) - 1.0


# ---------------------------------------------------------------- event dates

def locate(P, ev):
    """Add T1, D0 (trading-day indexes), the identity check and the size measure to each event (PLAN.md 1, 4).

    Uses volume and dollar volume only (mechanism data), never a price change."""
    rows = []
    for e in ev.itertuples():
        r = {"event_id": e.event_id, "j": P.col.get(e.yahoo, -1), "t1": -1, "a_idx": -1, "e_idx": -1, "d0": -1,
             "d0_off": np.nan, "relvol": np.nan, "size": np.nan, "hist_days_at_A": np.nan, "status": ""}
        j = r["j"]
        E = pd.Timestamp(e.E)
        if j < 0:
            r["status"] = "no_yahoo_data"
            rows.append(r)
            continue
        ei = P.idx_on_or_after(E)
        if ei >= P.n - 2 or ei < 75:
            r["status"] = "outside_price_span"
            rows.append(r)
            continue
        r["e_idx"] = ei
        A = pd.Timestamp(e.A) if isinstance(e.A, str) or (e.A is not None and not pd.isna(e.A)) else None
        lo = max(ei - 3, 0)
        if A is not None:
            # released before the open (PR Newswire time) -> that day's open; otherwise the next trading day
            before_open = getattr(e, "T1_rule", "") == "prn_before_open"
            r["t1"] = P.idx_on_or_after(A) if before_open else P.idx_after(A)
            r["a_idx"] = r["t1"] - 1  # the last close before the news
            lo = max(lo, r["t1"])
        hi = min(ei + 2, P.n - 1)
        v = P.vol[:, j]
        base = np.nanmedian(v[ei - 70:ei - 10]) if np.isfinite(v[ei - 70:ei - 10]).sum() >= 40 else np.nan
        win = v[lo:hi + 1]
        if hi < lo or not np.isfinite(win).any() or not np.isfinite(base) or base <= 0:
            r["status"] = "no_volume_around_E"
            rows.append(r)
            continue
        d0 = lo + int(np.nanargmax(win))
        r["d0"] = d0
        r["d0_off"] = d0 - (ei - 1)
        r["relvol"] = float(v[d0] / base)
        ref = r["a_idx"] if (A is not None and e.type == "add") else ei - 11
        dv = P.dvol[max(ref - 59, 0):ref + 1, j]
        r["size"] = float(np.nanmedian(dv)) if np.isfinite(dv).sum() >= 40 else np.nan
        first = np.argmax(np.isfinite(P.aclose[:, j]))
        r["hist_days_at_A"] = (r["a_idx"] - first + 1) if A is not None else (ei - first)
        r["status"] = "ok" if r["relvol"] >= REL_VOL_MIN else "failed_volume_check"
        rows.append(r)
    out = ev.merge(pd.DataFrame(rows), on="event_id")
    # identity fixes found in the fit period (PLAN.md amendment, Nov 30 ~21:05): a reviewed list of Yahoo names that
    # differ from Wikipedia's (renames kept, other companies dropped), and fja-only deletions whose Yahoo history
    # starts less than 250 trading days before E (a newer company reusing the ticker)
    rv = os.path.join(HERE, "identity_review.csv")
    if os.path.exists(rv):
        drop = set(pd.read_csv(rv).query("decision == 'drop'")["event_id"])
        out.loc[out["event_id"].isin(drop) & (out["status"] == "ok"), "status"] = "identity_review_drop"
    short = (out["type"] == "del") & (out["source"] == "fja") & (out["status"] == "ok") & (out["hist_days_at_A"] < 250)
    out.loc[short, "status"] = "short_history_fja"
    # the same change listed twice (Wikipedia and the fja file more than 10 days apart) lands on the same D0:
    # keep the Wikipedia row
    rank = out["source"].map({"both": 0, "wiki": 1, "fja": 2})
    o = out.assign(_r=rank).sort_values(["_r", "event_id"])
    dup = o[(o["d0"] >= 0) & (o["status"] == "ok")].duplicated(subset=["type", "j", "d0"], keep="first")
    out.loc[dup[dup].index, "status"] = "duplicate"
    return out


# ---------------------------------------------------------------- returns

def price(P, j, i, part):
    a = P.aopen if part == "open" else P.aclose
    return float(a[i, j]) if 0 <= i < P.n else np.nan


def exit_price(P, j, i):
    """Close on exit day i; if missing, the last close in the 5 trading days before (counted by the caller)."""
    if i >= P.n:
        return np.nan, "beyond_data"
    x = P.aclose[i, j]
    if np.isfinite(x):
        return float(x), ""
    for k in range(1, 6):
        if np.isfinite(P.aclose[i - k, j]):
            return float(P.aclose[i - k, j]), "stale_exit"
    return np.nan, "no_exit_price"


def rule_trade(P, e, rule):
    """(entry index, entry part, exit index) for an event under a rule, or None with a reason."""
    kind, anchor, part, off = ALL_RULES[rule]
    if e["type"] != kind or e["status"] != "ok":
        return None, "not_eligible"
    if kind == "add" and e["hist_days_at_A"] < 60:
        return None, "spinoff_or_new_class"
    if kind == "del" and bool(e["corp_action"]):
        return None, "corporate_action"
    if anchor == "t1":
        if e["t1"] < 0:
            return None, "no_announcement_date"
        if e["t1"] > e["d0"] or (part == "close" and e["t1"] >= e["d0"]):
            return None, "no_time_to_trade"
        ent = e["t1"]
    else:
        ent = e["d0"] + anchor
    ex = e["d0"] + off
    if ex >= P.n:
        return None, "exit_after_data_end"
    return (ent, part, ex), ""


def matched(P, e, ent, ent_part, ex, busy, sectors, ref):
    """Column indexes of the 10 same-sector stocks nearest in log median dollar volume (PLAN.md section 5)."""
    j0 = e["j"]
    lo = max(ref - 59, 0)
    dv = P.dvol[lo:ref + 1]
    ok = np.isfinite(dv).sum(axis=0) >= 40
    a = P.aopen if ent_part == "open" else P.aclose
    ok &= np.isfinite(a[ent]) & np.isfinite(P.aclose[ex])
    ok[j0] = False
    ok &= ~busy
    sec = e["sector"] if isinstance(e["sector"], str) else ""
    if sec:
        ok &= sectors == sec
    else:
        ok &= sectors != "__none__"
    cand = np.where(ok)[0]
    if len(cand) < N_MATCH:
        return None
    with np.errstate(all="ignore"):
        size = np.nanmedian(dv[:, cand], axis=0)
    good = np.isfinite(size) & (size > 0)
    cand, size = cand[good], size[good]
    if len(cand) < N_MATCH or not (e["size"] > 0):
        return None
    d = np.abs(np.log(size) - np.log(e["size"]))
    return cand[np.argsort(d, kind="stable")[:N_MATCH]]


def busy_mask(P, ev_all, lo, hi):
    """Stocks that are themselves an S&P 500 addition or deletion within 60 trading days of [lo, hi]."""
    m = np.zeros(len(P.tick), dtype=bool)
    near = ev_all[(ev_all["e_idx"] >= lo - 60) & (ev_all["e_idx"] <= hi + 60) & (ev_all["j"] >= 0)]
    m[near["j"].to_numpy(dtype=int)] = True
    return m


def sector_array(P, pool, ev_all):
    s = np.array(["__none__"] * len(P.tick), dtype=object)
    for t, sec in zip(ev_all["yahoo"], ev_all["sector"].fillna("")):
        if t in P.col and sec:
            s[P.col[t]] = sec
        elif t in P.col and s[P.col[t]] == "__none__":
            s[P.col[t]] = ""
    for t, sec in zip(pool["yahoo"], pool["sector"]):
        if t in P.col:
            s[P.col[t]] = sec
    return s


def run_rule(P, ev, rule, pool, ev_all, cost_mult=1.0):
    """One row per event: the trade, gross and net return, SPY's return and the matched null's (PLAN.md 3-5)."""
    js = P.col["SPY"]
    sectors = sector_array(P, pool, ev_all)
    out = []
    for _, e in ev.iterrows():
        tr, why = rule_trade(P, e, rule)
        if tr is None:
            if why != "not_eligible":
                out.append({"event_id": e["event_id"], "rule": rule, "status": why})
            continue
        ent, part, ex = tr
        j = e["j"]
        p0 = price(P, j, ent, part)
        p1, flag = exit_price(P, j, ex)
        if not (np.isfinite(p0) and np.isfinite(p1)):
            out.append({"event_id": e["event_id"], "rule": rule, "status": "missing_price" if not flag else flag})
            continue
        gross = p1 / p0 - 1.0
        net = net_of(gross, e["size"], part, cost_mult)
        spy = price(P, js, ex, "close") / price(P, js, ent, part) - 1.0
        ref = e["a_idx"] if (e["type"] == "add" and e["a_idx"] >= 0) else e["e_idx"] - 11
        busy = busy_mask(P, ev_all, ent, ex)
        m = matched(P, e, ent, part, ex, busy, sectors, ref)
        if m is None:
            null_g, gap = np.nan, np.nan
        else:
            a = P.aopen if part == "open" else P.aclose
            null_g = float(np.mean(P.aclose[ex, m].astype(float) / a[ent, m].astype(float) - 1.0))
            with np.errstate(all="ignore"):
                ms = np.nanmedian(P.dvol[max(ref - 59, 0):ref + 1, m], axis=0)
            gap = float(np.median(np.abs(np.log(ms) - np.log(e["size"]))))  # size gap of the matches (log)
        null_n = net_of(null_g, e["size"], part, cost_mult) if np.isfinite(null_g) else np.nan
        out.append({"event_id": e["event_id"], "rule": rule, "status": "ok" if not flag else flag,
                    "entry_idx": ent, "entry_part": part, "exit_idx": ex,
                    "entry_date": P.days[ent].date(), "exit_date": P.days[ex].date(),
                    "gross": gross, "net": net, "spy": spy, "null_gross": null_g, "null_net": null_n,
                    "edge_spy": net - spy, "edge_null": net - null_n if np.isfinite(null_n) else np.nan,
                    "cost_side": cost_side(e["size"]), "size": e["size"], "match_log_gap": gap})
    return pd.DataFrame(out)


# ---------------------------------------------------------------- statistics

def month_bootstrap(dates, edge, start, end, block=BLOCK, nboot=NBOOT, seed=SEED):
    """Circular block bootstrap over calendar months (PLAN.md section 6). Returns (mean, P one-sided, n)."""
    dates = pd.to_datetime(pd.Series(dates)).reset_index(drop=True)
    edge = pd.Series(edge).reset_index(drop=True)
    ok = edge.notna()
    dates, edge = dates[ok], edge[ok]
    if len(edge) == 0:
        return np.nan, np.nan, 0
    # the months of the period, widened to any entry just outside it (an era's last D0 with entry the next day)
    lo_m = min(pd.Timestamp(start).to_period("M"), dates.min().to_period("M"))
    hi_m = max(pd.Timestamp(end).to_period("M"), dates.max().to_period("M"))
    months = pd.period_range(lo_m, hi_m, freq="M")
    pos = {m: i for i, m in enumerate(months)}
    mi = np.array([pos[d.to_period("M")] for d in dates])
    s = np.bincount(mi, weights=edge.to_numpy(), minlength=len(months))
    c = np.bincount(mi, minlength=len(months)).astype(float)
    m = s.sum() / c.sum()
    rng = np.random.default_rng(seed)
    nm = len(months)
    nb = int(np.ceil(nm / block))
    starts = rng.integers(0, nm, size=(nboot, nb))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]).reshape(nboot, -1)[:, :nm] % nm
    ss, cc = s[idx].sum(axis=1), c[idx].sum(axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        mb = ss / cc
    mb = mb[np.isfinite(mb)]
    p = (1 + np.sum(mb - m >= m)) / (len(mb) + 1)
    return float(m), float(p), int(len(edge))


def account(tr, start_value=2000.0):
    """$2,000, one event at a time (PLAN.md section 7.3): events in date order, skipped while money is in a trade,
    same-entry events share the money equally, cash earns nothing between trades."""
    t = tr.dropna(subset=["net"]).copy()
    t["ent_key"] = t["entry_idx"] * 2 + (t["entry_part"] != "open").astype(int)
    t = t.sort_values(["ent_key", "event_id"])
    value, free_after, taken, path = start_value, -1, [], []
    for key, g in t.groupby("ent_key", sort=True):
        if key <= free_after:
            continue
        r = g["net"].mean()
        value *= 1.0 + r
        free_after = int(g["exit_idx"].max()) * 2 + 1
        taken += list(g["event_id"])
        path.append((g["exit_date"].max(), value))
    return value, taken, path


def summarize(tr):
    x = tr.dropna(subset=["net"])
    if len(x) == 0:
        return {"n": 0}
    w = x.loc[x["net"].idxmin()]
    return {"n": int(len(x)), "mean_gross": float(x["gross"].mean()), "mean_net": float(x["net"].mean()),
            "median_net": float(x["net"].median()), "win_share": float((x["net"] > 0).mean()),
            "mean_spy": float(x["spy"].mean()), "mean_null_net": float(x["null_net"].mean()),
            "edge_spy": float(x["edge_spy"].mean()), "edge_null": float(x["edge_null"].mean()),
            "n_null": int(x["edge_null"].notna().sum()),
            "match_size_ratio_median": float(np.exp(x["match_log_gap"].median())) if "match_log_gap" in x else None,
            "worst": {"event_id": w["event_id"], "net": float(w["net"]), "entry": str(w["entry_date"]),
                      "exit": str(w["exit_date"])},
            "best_net": float(x["net"].max())}


# ---------------------------------------------------------------- the average path (PLAN.md section 7.1)

ADD_POINTS = ["t1_open", "t1_close", "d0", "d0+1", "d0+5", "d0+20", "d0+60"]
EFF_POINTS = ["d0-5", "d0", "d0+1", "d0+5", "d0+20", "d0+60"]


def era_of(year):
    for lo, hi, name in ((1996, 1999, "1996-1999"), (2000, 2006, "2000-2006"), (2007, 2014, "2007-2014"),
                         (2015, 2019, "2015-2019"), (2020, 2026, "2020-2026")):
        if lo <= year <= hi:
            return name
    return "other"


def path_rows(P, ev, pool, ev_all, kind):
    """Cumulative returns from a base close to each point: raw, SPY and the matched null (10 nearest, same sector).

    kind "add": base = the close before the announcement (A's close), points ADD_POINTS (additions with A).
    kind "eff": base = the close 10 trading days before D0, points EFF_POINTS (any event)."""
    js = P.col["SPY"]
    sectors = sector_array(P, pool, ev_all)
    out = []
    for _, e in ev.iterrows():
        if e["status"] != "ok":
            continue
        d0 = e["d0"]
        if kind == "add":
            if e["type"] != "add" or e["t1"] < 0 or e["t1"] > d0 or e["hist_days_at_A"] < 60:
                continue
            base = e["a_idx"]
            pts = {"t1_open": (e["t1"], "open"), "t1_close": (e["t1"], "close"), "d0": (d0, "close"),
                   "d0+1": (d0 + 1, "close"), "d0+5": (d0 + 5, "close"), "d0+20": (d0 + 20, "close"),
                   "d0+60": (d0 + 60, "close")}
        else:
            if (e["type"] == "add" and e["hist_days_at_A"] < 60) or (e["type"] == "del" and bool(e["corp_action"])):
                continue  # spin-offs and new share classes; deletions pinned to a takeover price
            base = d0 - 10
            pts = {"d0-5": (d0 - 5, "close"), "d0": (d0, "close"), "d0+1": (d0 + 1, "close"),
                   "d0+5": (d0 + 5, "close"), "d0+20": (d0 + 20, "close"), "d0+60": (d0 + 60, "close")}
        j = e["j"]
        b = float(P.aclose[base, j])
        if not np.isfinite(b):
            continue
        last = min(d0 + 60, P.n - 1)
        ref = e["a_idx"] if (e["type"] == "add" and e["a_idx"] >= 0) else e["e_idx"] - 11
        m = matched(P, e, base, "close", last, busy_mask(P, ev_all, base, last), sectors, ref)
        row = {"event_id": e["event_id"], "type": e["type"], "year": int(e["year"]), "era": era_of(int(e["year"]))}
        for k, (i, part) in pts.items():
            if i >= P.n:
                continue
            p = price(P, j, i, part)
            row[k] = p / b - 1.0 if np.isfinite(p) else np.nan
            row[k + "_spy"] = price(P, js, i, part) / P.aclose[base, js] - 1.0
            if m is not None:
                a = P.aopen if part == "open" else P.aclose
                row[k + "_null"] = float(np.nanmean(a[i, m] / P.aclose[base, m] - 1.0))
        out.append(row)
    return pd.DataFrame(out)


# ---------------------------------------------------------------- one period

def in_period(P, L, rule, start, end):
    """Events of a period: additions by announcement date for the T1 rules, every other rule by D0's date."""
    kind, anchor = ALL_RULES[rule][0], ALL_RULES[rule][1]
    x = L[(L["type"] == kind) & (L["status"] == "ok")]
    if anchor == "t1":
        a = pd.to_datetime(x["A"])
        return x[(a >= start) & (a <= end)]
    d = P.days[x["d0"].to_numpy(dtype=int)]
    return x[(d >= start) & (d <= end)]


def evaluate(P, L, pool, rule, start, end, cost_mult=1.0, blocks=(BLOCK,)):
    """A rule over one period: the trades, the summary and the bootstrap P against SPY and the random stock."""
    ev = in_period(P, L, rule, start, end)
    tr = run_rule(P, ev, rule, pool, L, cost_mult)
    ok = tr[tr["status"].isin(["ok", "stale_exit"])] if len(tr) else tr
    res = {"rule": rule, "excluded": {k: int(v) for k, v in tr.loc[~tr["status"].isin(["ok", "stale_exit"]),
                                                                   "status"].value_counts().items()} if len(tr) else {},
           "stale_exits": int((tr["status"] == "stale_exit").sum()) if len(tr) else 0}
    res.update(summarize(ok) if len(ok) else {"n": 0})
    if len(ok):
        for b in blocks:
            m1, p1, _ = month_bootstrap(ok["entry_date"], ok["edge_spy"], start, end, block=b)
            m2, p2, n2 = month_bootstrap(ok["entry_date"], ok["edge_null"], start, end, block=b)
            m0, p0, _ = month_bootstrap(ok["entry_date"], ok["net"], start, end, block=b)
            res[f"P_spy_b{b}"], res[f"P_null_b{b}"], res[f"P_net_b{b}"] = p1, p2, p0
        y = pd.to_datetime(ok["entry_date"]).dt.year.value_counts().sort_index()
        res["per_year"] = {str(k): int(v) for k, v in y.items()}
    return res, ok
