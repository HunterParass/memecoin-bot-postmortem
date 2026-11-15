"""filter-crowd: who is trading the coin, at the bot's decision (the quant round, Ideas #404; BRIEF.md).

Features for each of the rule's buys, from trades the bot could have seen at its decision only:
- cf_*: the curve's microstructure (qlab.curve(): no wallet): same-slot buys, sizes, round sizes, sells, pace.
- wf_*: the coin's own wallets (qlab.wallets(): from the coin's first trade to 1 h after its trigger): buyers,
  sellers, top holders, the creator (the first trade's wallet), launch bundles, snipers, same-slot bundles,
  flippers, round sizes, the last stretch's buyers.
- xf_*: wallets seen on OTHER trigger coins (a registry). Every registry fact carries the time it became public
  (`known`): a wallet's first trade in that coin, its first sniper buy, its first buy at 80%+, its first sale into
  that coin's buyback, the coin's graduation (or its non-graduation, 4 h after the trigger). A decision at t sees
  only facts with known < t, so a later coin's trades and outcomes never leak in.

Decision time: look_ts (the bot's look) where present, else entry_ts - LATENCY_S. A look sees the seconds that are
over (history_backtest.LOOK_LAG_S): trades with ts <= decision - 1 s.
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

LAG_S = 1.0                  # a look sees the seconds that are over
RECENT_S = 300.0             # "the last 5 minutes" before the decision
SNIPE_SLOTS = 10             # a sniper's first buy is within 10 slots (~4 s) of the coin's first trade
BUNDLE_WALLETS = 3           # a same-slot bundle: 3+ distinct wallets buying in one slot
LATE_FRAC = 0.80             # the last stretch: buys at 80%+ of the graduation price
FARM_WINDOW_S = 330.0        # the buyback agent buys for ~5 min after graduation; sales into it are farming
NOGRAD_KNOWN_S = 4 * 3600.0  # a trigger with no graduation: known as such 4 h after its trigger (2 h wait + 2 h stop)
LOOKBACK_D = 7               # the registry keeps the last 7 days
ROLES = {"seen": 0, "snipe": 1, "late": 2, "farm": 3, "grad": 4}
CACHE = HERE / "cache" / qlab.DATA.name   # synthetic and real data never share a cache


def _ok(v) -> bool:
    return v is not None and not (isinstance(v, float) and math.isnan(v))


def decision_ts(row) -> float:
    """coins()'s decision_ts (qlab, Nov 15): the earlier of the bot's look and the priced entry, less the 2 s fill.
    The day file's look and the shadow book's entry disagree by whole polls either way, and a look after the priced
    entry would read part of the trade's own result. Without the column: the same rule here."""
    get = row.get if hasattr(row, "get") else row.__getitem__
    d = get("decision_ts")
    if _ok(d):
        return float(d)
    cap = float(get("entry_ts")) - qlab.LATENCY_S
    lt = get("look_ts")
    return min(float(lt), cap) if _ok(lt) else cap


def _hash(values) -> np.ndarray:
    return pd.util.hash_array(np.asarray(values, dtype=object)).view(np.int64)


# a buy's SOL in the event is net of the fees: a typed 0.1 SOL shows as 0.1 / 1.0125 (protocol 0.95% + creator
# 0.3%) or 0.1 / 1.02273 (measured on 2026-09-10's buys; the minor rates 1.351% and 1.759% too)
FEE_RATES = np.array([0.0, 0.0125, 0.01351, 0.01759, 0.02273])


def _round_share(x: np.ndarray, grid: float) -> float:
    if not len(x):
        return np.nan
    k = x[:, None] * (1 + FEE_RATES[None, :]) / grid
    return float(np.mean((np.abs(k - np.round(k)) < 1e-4).any(axis=1)))


# ------------------------------------------------------------------ curve microstructure (no wallets)


def curve_feats(tr: pd.DataFrame, cut: float) -> dict:
    """tr: one coin's curve() trades in order. Only trades at or before `cut`."""
    tr = tr[tr["ts"] <= cut]
    out: dict = {"cf_n_all": len(tr)}
    rec = tr[tr["ts"] > cut - RECENT_S]
    out["cf_n"] = len(rec)
    if not len(rec):
        return out
    b = rec[rec["is_buy"]]
    s = rec[~rec["is_buy"]]
    bs = b["sol"].to_numpy(float)
    out["cf_buy_share"] = len(b) / len(rec)
    out["cf_sell_sol_share"] = float(s["sol"].sum() / max(rec["sol"].sum(), 1e-12))
    out["cf_tps"] = len(rec) / RECENT_S
    out["cf_slots"] = int(rec["slot"].nunique())
    out["cf_trades_per_slot"] = len(rec) / max(out["cf_slots"], 1)
    if len(b):
        tot = bs.sum()
        out["cf_avg_buy"] = float(bs.mean())
        out["cf_med_buy"] = float(np.median(bs))
        out["cf_top_buy_share"] = float(bs.max() / tot)
        per_slot = b.groupby("slot")["sol"].agg(["count", "sum"])
        out["cf_slot2_share"] = float(per_slot.loc[per_slot["count"] >= 2, "sum"].sum() / tot)
        out["cf_slot3_share"] = float(per_slot.loc[per_slot["count"] >= 3, "sum"].sum() / tot)
        out["cf_max_slot_share"] = float(per_slot["sum"].max() / tot)
        out["cf_round01"] = _round_share(bs, 0.01)
        out["cf_round1"] = _round_share(bs, 0.1)
        out["cf_small_buy_share"] = float(np.mean(bs < 0.1))
        out["cf_big_buy_sol_share"] = float(bs[bs >= 2.0].sum() / tot)
    both = rec.groupby("slot")["is_buy"].agg(["min", "max"])
    out["cf_mixed_slots"] = float(((both["min"] == False) & (both["max"] == True)).mean())  # noqa: E712
    ab = tr[tr["is_buy"]]["sol"].to_numpy(float)
    if len(ab):
        out["cf_avg_buy_all"] = float(ab.mean())
        out["cf_round01_all"] = _round_share(ab, 0.01)
    return out


# ------------------------------------------------------------------ the coin's own wallets


def wallet_feats(w: pd.DataFrame, cut: float, reg: "Registry | None" = None, mint: str | None = None,
                 lookback_lo: float | None = None) -> dict:
    """w: one coin's wallets() trades in order (from its first trade). Only trades at or before `cut`."""
    w = w[w["ts"] <= cut]
    out: dict = {"wf_n": len(w)}
    if not len(w):
        return out
    code, uniq = pd.factorize(w["wallet"], sort=False)
    nw = len(uniq)
    isb = w["is_buy"].to_numpy(bool)
    tok = w["tok"].to_numpy(float)
    sol = w["sol"].to_numpy(float)
    ts = w["ts"].to_numpy(float)
    slot = w["slot"].to_numpy(np.int64)
    px = w["px"].to_numpy(float)
    tb = np.bincount(code, tok * isb, nw)
    tsl = np.bincount(code, tok * ~isb, nw)
    nb = np.bincount(code, isb.astype(float), nw)
    ns = np.bincount(code, (~isb).astype(float), nw)
    net = np.clip(tb - tsl, 0, None)
    held = net.sum()
    buyer = nb > 0

    def share(mask) -> float:
        return float(net[mask].sum() / held) if held > 0 else np.nan

    # first buy / first sale per wallet
    fb_ts = np.full(nw, np.nan)
    fb_slot = np.full(nw, -1, np.int64)
    bi = np.flatnonzero(isb)
    if len(bi):
        u, fi = np.unique(code[bi], return_index=True)
        fb_ts[u] = ts[bi[fi]]
        fb_slot[u] = slot[bi[fi]]
    fs_ts = np.full(nw, np.nan)
    si = np.flatnonzero(~isb)
    if len(si):
        u, fi = np.unique(code[si], return_index=True)
        fs_ts[u] = ts[si[fi]]

    out["wf_buyers"] = int(buyer.sum())
    out["wf_sellers"] = int((ns > 0).sum())
    out["wf_sell_wallet_ratio"] = out["wf_sellers"] / max(out["wf_buyers"], 1)
    out["wf_trades_per_wallet"] = len(w) / nw
    recent = ts > cut - RECENT_S
    out["wf_buyers_recent"] = int(len(np.unique(code[recent & isb])))
    out["wf_sellers_recent"] = int(len(np.unique(code[recent & ~isb])))
    out["wf_new_buyers_recent"] = int(np.sum(fb_ts > cut - RECENT_S))
    srt = np.sort(net)[::-1]
    out["wf_top1"] = float(srt[0] / held) if held > 0 else np.nan
    out["wf_top10"] = float(srt[:10].sum() / held) if held > 0 else np.nan
    tbs = np.sort(tb)[::-1]
    out["wf_top10_bought"] = float(tbs[:10].sum() / max(tb.sum(), 1e-12))
    out["wf_holders"] = int((net > 1e-6 * max(held, 1)).sum())

    # the creator: the first trade's wallet
    cr = code[0]
    out["wf_creator_held"] = share(np.arange(nw) == cr)
    out["wf_creator_sold"] = float(min(1.0, tsl[cr] / tb[cr])) if tb[cr] > 0 else np.nan
    out["wf_creator_out"] = float(tb[cr] > 0 and tsl[cr] >= 0.9 * tb[cr])

    # launch-slot bundle and snipers
    slot0 = slot[0]
    launch = np.zeros(nw, bool)
    launch[np.unique(code[(slot == slot0) & isb])] = True
    out["wf_launch_n"] = int(launch.sum())
    out["wf_launch_held"] = share(launch)
    snipe = buyer & (fb_slot >= 0) & (fb_slot <= slot0 + SNIPE_SLOTS)
    out["wf_snipers"] = int(snipe.sum())
    out["wf_snipe_held"] = share(snipe)
    out["wf_snipe_sold"] = float(tsl[snipe].sum() / tb[snipe].sum()) if tb[snipe].sum() > 0 else np.nan

    # same-slot bundles anywhere before the decision
    if len(bi):
        pairs = np.unique(np.stack([slot[bi], code[bi]]), axis=1)
        sl, cnt = np.unique(pairs[0], return_counts=True)
        bslots = sl[cnt >= BUNDLE_WALLETS]
        bund = np.zeros(nw, bool)
        bund[np.unique(pairs[1][np.isin(pairs[0], bslots)])] = True
        out["wf_bundle_slots"] = int(len(bslots))
        out["wf_bundle_held"] = share(bund)
        out["wf_bundle_wallets"] = int(bund.sum())
    # flippers: sold half of what they bought; quick ones within 60 s of their first buy
    flip = buyer & (tsl >= 0.5 * tb)
    out["wf_flip_share"] = float(flip.sum() / max(buyer.sum(), 1))
    quick = flip & (fs_ts - fb_ts <= 60)
    out["wf_quick_flip_share"] = float(quick.sum() / max(buyer.sum(), 1))
    # round sizes (bots): a buy's SOL on a 0.01 / 0.1 grid
    out["wf_round01"] = _round_share(sol[isb], 0.01)
    out["wf_round1"] = _round_share(sol[isb], 0.1)
    rt = tok[isb]
    out["wf_round_tok"] = float(np.mean(np.abs(rt / 1e5 - np.round(rt / 1e5)) < 1e-6)) if len(rt) else np.nan
    # the last stretch (80%+): buyers and the biggest one's share of its buying
    lb = isb & (px >= LATE_FRAC * qlab.G)
    if lb.any():
        lsol = np.bincount(code[lb], sol[lb], nw)
        out["wf_late_buyers"] = int((lsol > 0).sum())
        out["wf_late_top1"] = float(lsol.max() / lsol.sum())
        late = lsol > 0
        out["wf_late_held"] = share(late)
    else:
        out["wf_late_buyers"] = 0

    if reg is not None:
        out.update(reg.lookup(_hash(uniq), net, held, buyer, lb_mask(code, lb, nw), mint, cut, lookback_lo))
    return out


def lb_mask(code, lb, nw) -> np.ndarray:
    m = np.zeros(nw, bool)
    m[np.unique(code[lb])] = True
    return m


# ------------------------------------------------------------------ the cross-coin registry


def registry_rows(wal: pd.DataFrame, coins_day: pd.DataFrame, pools_df: pd.DataFrame | None) -> pd.DataFrame:
    """One day's registry facts from all of its trigger coins' wallets() trades, with the time each became public.
    coins_day: the day's coins() rows (t60, g). pools_df: their pools() swaps (or None)."""
    parts = []
    if wal is not None and len(wal):
        parts += _wallet_facts(wal, coins_day)
    # farm: sold into the coin's buyback (pool sales g .. g+FARM_WINDOW_S), known at the first such sale
    if pools_df is not None and len(pools_df):
        parts += _farm_facts(pools_df, coins_day)
    rows = _concat(parts)
    # A coin is in this data because it crossed 60% (and its trades end 1 h after that): counting a wallet's trade
    # in coin Y before Y's outcome is known would use the future (survivorship). So no fact from Y is usable before
    # Y closes: its buyback window over (g + FARM_WINDOW_S), or NOGRAD_KNOWN_S after its trigger with no graduation.
    if len(rows):
        g = coins_day["g"].to_numpy(float)
        close = pd.Series(np.where(np.isnan(g), coins_day["t60"].to_numpy(float) + NOGRAD_KNOWN_S,
                                   g + FARM_WINDOW_S), index=_hash(coins_day["mint"]))
        cl = close.reindex(rows["mh"].to_numpy()).to_numpy(float)
        rows["known"] = np.fmax(rows["known"].to_numpy(float), np.where(np.isnan(cl), np.inf, cl))
    return rows


def _concat(parts: list) -> pd.DataFrame:
    parts = [x for x in parts if len(x)]
    if not parts:
        return pd.DataFrame({"wh": np.zeros(0, np.int64), "mh": np.zeros(0, np.int64), "role": np.zeros(0, np.int8),
                             "known": np.zeros(0), "val": np.zeros(0, np.float32)})
    return pd.concat(parts, ignore_index=True)


def _wallet_facts(wal: pd.DataFrame, coins_day: pd.DataFrame) -> list:
    w = wal[["mint", "wallet", "ts", "slot", "is_buy", "px"]]
    mcode, muniq = pd.factorize(w["mint"], sort=False)
    wcode, wuniq = pd.factorize(w["wallet"], sort=False)
    wh_u = _hash(wuniq)
    mh_u = _hash(muniq)
    nw = len(wuniq)
    key = mcode.astype(np.int64) * nw + wcode
    ts = w["ts"].to_numpy(float)
    isb = w["is_buy"].to_numpy(bool)
    slot = w["slot"].to_numpy(np.int64)
    px = w["px"].to_numpy(float)
    parts: list = []

    def emit(keys, known, role, val=None):
        keys = np.asarray(keys, np.int64)
        parts.append(pd.DataFrame({"wh": wh_u[keys % nw], "mh": mh_u[keys // nw], "role": np.int8(role),
                                   "known": np.asarray(known, float),
                                   "val": np.float32(0) if val is None else np.asarray(val, np.float32)}))

    # seen: first trade in the coin (rows are in each coin's trade order, but take the min to be safe)
    order = np.lexsort((ts, key))
    k_s, t_s = key[order], ts[order]
    first = np.r_[True, k_s[1:] != k_s[:-1]]
    emit(k_s[first], t_s[first], ROLES["seen"])
    # snipe: first buy within SNIPE_SLOTS of the coin's first slot
    slot0 = pd.Series(slot).groupby(mcode).min().to_numpy()
    bi = np.flatnonzero(isb)
    ob = bi[np.lexsort((ts[bi], key[bi]))]
    kb = key[ob]
    fb = ob[np.r_[True, kb[1:] != kb[:-1]]]
    sn = fb[slot[fb] <= slot0[mcode[fb]] + SNIPE_SLOTS]
    emit(key[sn], ts[sn], ROLES["snipe"])
    # late: first buy at 80%+ of the graduation price
    li = bi[px[bi] >= LATE_FRAC * qlab.G]
    if len(li):
        ol = li[np.lexsort((ts[li], key[li]))]
        kl = key[ol]
        fl = ol[np.r_[True, kl[1:] != kl[:-1]]]
        emit(key[fl], ts[fl], ROLES["late"])
        # grad: for the coin's late buyers, whether the coin graduated, known at g (or 4 h after its trigger)
        cd = coins_day.set_index("mint")
        mints_l = muniq[mcode[fl]]
        g = cd["g"].reindex(mints_l).to_numpy(float)
        t60 = cd["t60"].reindex(mints_l).to_numpy(float)
        grad = ~np.isnan(g)
        known = np.where(grad, g, t60 + NOGRAD_KNOWN_S)
        ok = ~np.isnan(known)
        emit(key[fl][ok], known[ok], ROLES["grad"], grad[ok].astype(np.float32))
    return parts


def _farm_facts(pools_df: pd.DataFrame, coins_day: pd.DataFrame) -> list:
    p = pools_df.merge(coins_day[["mint", "g"]], on="mint")
    p = p[(p["ts"] >= p["g"]) & (p["ts"] <= p["g"] + FARM_WINDOW_S)]
    if not len(p):
        return []
    # the agent: each coin's biggest buyer in the window
    ag = p[p["is_buy"]].groupby(["mint", "wallet"])["sol"].sum().reset_index()
    ag = ag.sort_values("sol").groupby("mint").tail(1)[["mint", "wallet"]].assign(agent=True)
    p = p.merge(ag, on=["mint", "wallet"], how="left")
    s = p[(~p["is_buy"]) & (p["agent"].isna())].groupby(["mint", "wallet"])["ts"].min().reset_index()
    if not len(s):
        return []
    return [pd.DataFrame({"wh": _hash(s["wallet"]), "mh": _hash(s["mint"]), "role": np.int8(ROLES["farm"]),
                          "known": s["ts"].to_numpy(float), "val": np.float32(0)})]


class Registry:
    """The facts of earlier days (and of the day itself), looked up leak-free: known < cut, from another coin."""

    def __init__(self, rows: pd.DataFrame):
        rows = rows.sort_values("wh", kind="stable").reset_index(drop=True)
        self.wh = rows["wh"].to_numpy(np.int64)
        self.mh = rows["mh"].to_numpy(np.int64)
        self.role = rows["role"].to_numpy(np.int8)
        self.known = rows["known"].to_numpy(float)
        self.val = rows["val"].to_numpy(np.float32)

    def __len__(self):
        return len(self.wh)

    def lookup(self, whs, net, held, buyer, late, mint, cut, lookback_lo=None) -> dict:
        nw = len(whs)
        lo = np.searchsorted(self.wh, whs, "left")
        hi = np.searchsorted(self.wh, whs, "right")
        cnt = hi - lo
        idx = np.repeat(np.arange(nw), cnt)
        tot = int(cnt.sum())
        rows = np.repeat(lo, cnt) + (np.arange(tot) - np.repeat(np.cumsum(cnt) - cnt, cnt))
        mh_x = _hash([mint])[0] if mint is not None else None
        ok = self.known[rows] < cut - LAG_S
        if mh_x is not None:
            ok &= self.mh[rows] != mh_x
        if lookback_lo is not None:
            ok &= self.known[rows] >= lookback_lo
        rows, idx = rows[ok], idx[ok]
        role = self.role[rows]
        out = {}

        def n_coins(r):
            m = role == r
            # distinct other coins per wallet for this role
            if not m.any():
                return np.zeros(nw)
            pr = pd.DataFrame({"i": idx[m], "m": self.mh[rows][m]}).drop_duplicates()
            return np.bincount(pr["i"].to_numpy(), minlength=nw).astype(float)

        seen, snipe, latec, farm = (n_coins(ROLES[k]) for k in ("seen", "snipe", "late", "farm"))

        def share(mask) -> float:
            return float(net[mask].sum() / held) if held > 0 else np.nan

        nb = max(int(buyer.sum()), 1)
        out["xf_seen_mean"] = float(np.mean(np.log1p(seen[buyer]))) if buyer.any() else np.nan
        out["xf_new_share"] = float(np.sum(buyer & (seen == 0)) / nb)
        out["xf_seen3_share"] = float(np.sum(buyer & (seen >= 3)) / nb)
        out["xf_seen3_held"] = share(seen >= 3)
        out["xf_seen10_held"] = share(seen >= 10)
        out["xf_farm_n"] = int(np.sum(buyer & (farm >= 1)))
        out["xf_farm_held"] = share(farm >= 1)
        out["xf_farm2_held"] = share(farm >= 2)
        out["xf_farm_late_share"] = float(np.sum(late & (farm >= 1)) / max(int(late.sum()), 1))
        out["xf_snipe2_n"] = int(np.sum(buyer & (snipe >= 2)))
        out["xf_snipe2_held"] = share(snipe >= 2)
        out["xf_late2_held"] = share(latec >= 2)
        out["xf_late2_late_share"] = float(np.sum(late & (latec >= 2)) / max(int(late.sum()), 1))
        # the earlier graduation record of this coin's holders (#205's question, held-token weighted)
        m = role == ROLES["grad"]
        if m.any():
            gsum = np.bincount(idx[m], self.val[rows][m].astype(float), nw)
            gcnt = np.bincount(idx[m], None, nw).astype(float)
            rate = np.where(gcnt >= 2, gsum / np.maximum(gcnt, 1), np.nan)
            ok2 = ~np.isnan(rate) & (net > 0)
            out["xf_grad_rec"] = float(np.sum(rate[ok2] * net[ok2]) / net[ok2].sum()) if ok2.any() else np.nan
            out["xf_grad_rec_n"] = int(ok2.sum())
        return out


# ------------------------------------------------------------------ one day's buys


def day_registry(lab, day: str, coins_day: pd.DataFrame, cache: bool = True, chunk: int = 100, c=None):
    """The day's registry facts (cached for discovery days), read in chunks of coins to stay small."""
    key = (str(lab.DATA), day, lab.unlocked())
    if key in _REG_MEM:          # in this process: a finalist walks the days in order and reuses 8 of them
        return _REG_MEM[key]
    p = CACHE / "reg" / f"day_{day}.parquet"
    if cache and p.exists() and lab.split_of(day) == "discovery":
        return _remember(key, pd.read_parquet(p))
    c = c or lab.con()
    ms = coins_day["mint"].tolist()
    parts = []
    for i in range(0, len(ms), chunk):
        parts.append(registry_rows(lab.wallets(day, ms[i:i + chunk], c=c), coins_day, None))
    gm = coins_day.loc[coins_day["g"].notna(), "mint"].tolist()
    if gm:
        parts.append(registry_rows(None, coins_day, lab.pools(gm, c=c)))
    rows = _concat(parts)        # each part has had the close rule applied (registry_rows)
    if cache and lab.split_of(day) == "discovery":
        p.parent.mkdir(parents=True, exist_ok=True)
        rows.to_parquet(p, index=False)
    return _remember(key, rows)


_REG_MEM: dict = {}


def _remember(key, rows: pd.DataFrame) -> pd.DataFrame:
    while len(_REG_MEM) >= LOOKBACK_D + 3:
        _REG_MEM.pop(next(iter(_REG_MEM)))
    _REG_MEM[key] = rows
    return rows


def day_features(lab, day: str, coins_of, buys: pd.DataFrame | None = None,
                 with_wallets: bool | None = None, with_registry: bool = True, cache: bool = True) -> pd.DataFrame:
    """Features for the day's buys (default: its eligible ones). coins_of: a day's coins() rows, as a function of
    the day (a finalist passes lab.day_coins) or one frame of the split's coins (the study)."""
    if isinstance(coins_of, pd.DataFrame):
        coins_all = coins_of
        coins_of = lambda d: coins_all[coins_all["day"] == d]  # noqa: E731
    coins_day = coins_of(day)
    if buys is None:
        buys = coins_day[coins_day["eligible"]]
    if not len(buys):
        return pd.DataFrame()
    with_wallets = lab.has_wallets() if with_wallets is None else with_wallets
    mints = buys["mint"].tolist()
    c = lab.con(memory_gb=1.0)   # small: the exam runs this beside other agents' finalists
    cur = lab.curve(day, mints, c=c)
    cur_g = {m: g for m, g in cur.groupby("mint", sort=False)}
    wal_g, reg = {}, None
    if with_wallets:
        wal = lab.wallets(day, mints, c=c)
        if len(wal):
            wal_g = {m: g for m, g in wal.groupby("mint", sort=False)}
            if with_registry:
                ds = [d for d in lab.days("all" if lab.unlocked() else "discovery") if d <= day][-(LOOKBACK_D + 1):]
                # only the facts of wallets that trade the day's buys (keeps 8 days of facts small)
                whs = np.unique(_hash(wal["wallet"].unique()))
                parts = []
                for d in ds:
                    rr = day_registry(lab, d, coins_of(d), cache=cache, c=c)
                    parts.append(rr[np.isin(rr["wh"].to_numpy(np.int64), whs)])
                    del rr
                reg = Registry(_concat(parts))
        del wal
    rows = []
    for _, r in buys.iterrows():
        dec = decision_ts(r)
        cut = dec - LAG_S
        f = {"mint": r["mint"], "day": day, "dec_ts": dec}
        tr = cur_g.get(r["mint"])
        if tr is not None:
            f.update(curve_feats(tr, cut))
        wtr = wal_g.get(r["mint"])
        if wtr is not None:
            f["wf_cov"] = float(cut <= r["t60"] + 3600.0)
            f["wf_age_first"] = cut - float(wtr["ts"].iloc[0])
            f.update(wallet_feats(wtr, cut, reg, r["mint"], cut - LOOKBACK_D * 86400.0))
        rows.append(f)
    c.close()
    return pd.DataFrame(rows)
