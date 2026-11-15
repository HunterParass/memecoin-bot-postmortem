"""copy-trade's shared pieces (research and finalists alike): the bot's exit priced from qlab data only, the
point-in-time wallet record, and the copy / count / fade signals.

Everything works one day at a time through qlab, so finalists.py runs on any day through qlab alone.

THE WALLET RECORD (the leak to avoid: a coin counts in a wallet's record only once its outcome is known)
- An EVENT is one wallet's trading of one trigger coin: its curve trades in the wallets() window (to 1 h after the
  trigger) plus its pool trades 0-15 min after graduation. Only wallets that BOUGHT on the curve make one.
- Its result is the wallet's own P&L: SOL from sells (curve, and pool if the coin graduated) plus the tokens it still
  holds at the mark, over the SOL it paid ("ratio").
- The mark and the moment the result is KNOWN (known_ts):
    graduated within 2 h of the trigger: the last pool price to g+900 (the pool data's end), known at g+900;
    otherwise: the coin's last curve price in the window, known at t60 + 7200 (it had not graduated in 2 h).
- A record at time T counts only events with known_ts < T.

THE ENTRY RULES (the other leak: the data holds only coins that crossed 60%)
- A decision is never before the scanner first sees the coin (seen_ts): check_entry raises.
- A decision at T fills at the curve price LATENCY_S later; it uses only buys with ts <= T.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

GRAD_WAIT_S = 7200.0
POOL_END_S = 900.0
HYB_AT, HYB_X, HYB_SALE = 30.0, 1.1, 300.0
TIME_STOP_S = 7200.0
WIN_X = 1.03


def isnum(x) -> bool:
    try:
        return x is not None and not math.isnan(float(x))
    except (TypeError, ValueError):
        return False


# ------------------------------------------------------------------ one day's data


class Day:
    """One day through qlab: coins, wallets, curve and pool prices, and the day's wallet events."""

    def __init__(self, lab, day: str, c=None, with_events: bool = True):
        self.lab, self.day = lab, day
        c = c or lab.con()
        co = lab.day_coins(day)
        self.co = co
        self.first = co.sort_values("t60").drop_duplicates("mint", keep="first").set_index("mint")
        wal = lab.wallets(day, c=c)
        if len(wal):
            wal = wal.copy()
            wal["is_buy"] = wal["is_buy"].astype(bool)
            wal = wal.sort_values(["mint", "ord"]).reset_index(drop=True)
        self.wal = wal
        cv = lab.curve(day, c=c)
        self.curve = {m: (g["ts"].to_numpy(float), g["px"].to_numpy(float)) for m, g in cv.groupby("mint", sort=False)}
        self.wcurve = {m: (g["ts"].to_numpy(float), g["px"].to_numpy(float))
                       for m, g in wal.groupby("mint", sort=False)} if len(wal) else {}
        gm = co[co["g"].notna()]
        self.g = dict(zip(gm["mint"], gm["g"]))
        pl = lab.pools(list(self.g), c=c) if self.g else None
        if pl is not None and len(pl):
            pl = pl.copy()
            pl["is_buy"] = pl["is_buy"].astype(bool)
        self.pl = pl
        self.pool = {} if pl is None or not len(pl) else {
            m: (g["ts"].to_numpy(float), g["px"].to_numpy(float)) for m, g in pl.groupby("mint", sort=False)}
        self.events = events(self) if with_events else None

    # prices
    def curve_px(self, mint, t):
        best = None
        for src in (self.curve, self.wcurve):
            if mint in src:
                ts, px = src[mint]
                if len(ts) and ts[0] <= t:
                    i = int(np.searchsorted(ts, t, side="right")) - 1
                    cand = (ts[i], float(px[i]))
                    if best is None or cand[0] > best[0]:
                        best = cand
        return None if best is None else best[1]

    def pool_px(self, mint, t):
        if mint not in self.pool:
            return None
        ts, px = self.pool[mint]
        return self.lab.pool_px_at(ts, px, self.g[mint], t)

    def exit(self, mint, entry_ts, entry_px, stop_ts=None):
        """The bot's exit for a curve buy filled at entry_ts: the hybrid if the coin graduates before the stop
        (pool price at g+30 under 1.1x the graduation price: sold 2 s later; else sold at g+300+2), else a curve
        sale at the stop (default entry + 2 h). Returns (ret %, exit_ts, how) or None if it can't be priced."""
        lab = self.lab
        stop_ts = entry_ts + TIME_STOP_S if stop_ts is None else stop_ts
        g = self.g.get(mint)
        if isnum(g) and entry_ts < g <= stop_ts:
            seen = self.pool_px(mint, g + HYB_AT)
            if seen is None:
                return None
            t = g + (HYB_SALE if seen >= HYB_X * lab.G else HYB_AT) + lab.LATENCY_S
            px = self.pool_px(mint, t)
            if px is None:
                return None
            return lab.net(entry_px, px, "amm"), t, "pool"
        t = stop_ts + lab.LATENCY_S
        px = self.curve_px(mint, t)
        if px is None:
            return None
        return lab.net(entry_px, px, "curve"), t, "curve"

    def buys(self) -> pd.DataFrame:
        """The day's curve buys: mint, wallet, ts, sol, px."""
        if not len(self.wal):
            return pd.DataFrame(columns=["mint", "wallet", "ts", "sol", "px"])
        b = self.wal[self.wal.is_buy]
        return b[["mint", "wallet", "ts", "sol", "px"]].reset_index(drop=True)


def events(d: Day) -> pd.DataFrame:
    """One row a (wallet, mint) that bought on the curve: first buy ts and px, P&L ratio, known_ts."""
    w = d.wal
    if w is None or not len(w):
        return pd.DataFrame(columns=["mint", "wallet", "first_buy", "buy_sol", "buy_px", "ratio", "pnl_sol",
                                     "known_ts", "grad2h"])
    co1 = d.first
    w = w.assign(bs=np.where(w.is_buy, w.sol, 0.0), ss=np.where(w.is_buy, 0.0, w.sol),
                 bt=np.where(w.is_buy, w.tok, 0.0), st=np.where(w.is_buy, 0.0, w.tok))
    last_px = w.groupby("mint")["px"].last()
    ag = w.groupby(["mint", "wallet"], sort=False).agg(
        buy_sol=("bs", "sum"), sell_sol=("ss", "sum"), buy_tok=("bt", "sum"), sell_tok=("st", "sum")).reset_index()
    fb = w[w.is_buy].groupby(["mint", "wallet"], sort=False).agg(first_buy=("ts", "min"), first_px=("px", "first"))
    ag = ag[ag.buy_sol > 0].merge(fb.reset_index(), on=["mint", "wallet"], how="left")
    g = co1["g"].reindex(ag.mint).to_numpy(float)
    t60 = co1["t60"].reindex(ag.mint).to_numpy(float)
    grad2h = ~np.isnan(g) & (g - t60 <= GRAD_WAIT_S)
    ptok = np.zeros(len(ag))
    psol = np.zeros(len(ag))
    pmark = {}
    if d.pl is not None and len(d.pl):
        pl = d.pl
        pw = pl.assign(nt=np.where(pl.is_buy, pl.tok, -pl.tok), ns=np.where(pl.is_buy, -pl.sol, pl.sol)) \
            .groupby(["mint", "wallet"]).agg(nt=("nt", "sum"), ns=("ns", "sum"))
        key = pd.MultiIndex.from_frame(ag[["mint", "wallet"]])
        pr = pw.reindex(key)
        ptok = pr["nt"].fillna(0).to_numpy()
        psol = pr["ns"].fillna(0).to_numpy()
        pmark = pl.groupby("mint")["px"].last().to_dict()
    hold = np.clip((ag.buy_tok - ag.sell_tok).to_numpy(), 0, None)
    # a pool sale can only spend what the wallet held from the curve (plus its pool buys)
    sold = np.clip(-ptok, 0, None)
    cap = np.where(sold > hold, hold / np.where(sold > 0, sold, 1), 1.0)
    psol_c = np.where(ptok < 0, psol * cap, psol)
    hold_end = np.where(grad2h, np.clip(hold + np.where(ptok < 0, -np.minimum(sold, hold), ptok), 0, None), hold)
    mark = np.where(grad2h, ag.mint.map(pmark).astype(float).to_numpy(),
                    ag.mint.map(last_px).astype(float).to_numpy())
    ok = ~(grad2h & np.isnan(mark))
    value = ag.sell_sol.to_numpy() + np.where(grad2h, psol_c, 0.0) + hold_end * np.nan_to_num(mark)
    ag["pnl_sol"] = value - ag.buy_sol.to_numpy()
    ag["ratio"] = value / ag.buy_sol.to_numpy()
    ag["known_ts"] = np.where(grad2h, g + POOL_END_S, t60 + GRAD_WAIT_S)
    ag["grad2h"] = grad2h
    ag["buy_px"] = ag["first_px"]
    ag["rel_buy"] = ag["first_buy"] - t60          # when it bought vs the trigger
    ag = ag[ok & np.isfinite(ag["known_ts"].to_numpy())]
    return ag[["mint", "wallet", "first_buy", "buy_sol", "buy_px", "rel_buy", "ratio", "pnl_sol", "known_ts",
               "grad2h"]].reset_index(drop=True)


# ------------------------------------------------------------------ the record


class Record:
    """Events sorted by known_ts with each wallet's running totals; asof() answers 'what was this wallet's record
    strictly before T'."""

    def __init__(self, ev: pd.DataFrame | None = None):
        self.ev = pd.DataFrame() if ev is None else ev
        self._cum = None

    def add(self, ev: pd.DataFrame):
        if ev is not None and len(ev):
            self.ev = ev if not len(self.ev) else pd.concat([self.ev, ev], ignore_index=True)
            self._cum = None

    def cum(self):
        if self._cum is None:
            e = self.ev.sort_values("known_ts", kind="stable")
            lr = np.log(np.clip(e["ratio"].to_numpy(float), 1e-3, 1e3))
            win = (e["ratio"].to_numpy(float) > WIN_X).astype(float)
            gr = e["grad2h"].to_numpy(bool).astype(float)
            cum = pd.DataFrame({"wallet": e["wallet"].to_numpy(), "known_ts": e["known_ts"].to_numpy(float),
                                "lr": lr, "win": win, "gr": gr, "pnl": e["pnl_sol"].to_numpy(float)})
            grp = cum.groupby("wallet", sort=False)
            cum["n"] = grp.cumcount() + 1
            cum["slr"] = grp["lr"].cumsum()
            cum["nwin"] = grp["win"].cumsum()
            cum["ngr"] = grp["gr"].cumsum()
            cum["spnl"] = grp["pnl"].cumsum()
            self._cum = cum[["wallet", "known_ts", "n", "slr", "nwin", "ngr", "spnl"]].sort_values("known_ts")
        return self._cum

    def asof(self, q: pd.DataFrame, tcol: str = "T") -> pd.DataFrame:
        """q: rows with wallet and tcol; adds n, mlr (mean log ratio), wr (win rate), spnl from events with
        known_ts < T (a strict 'before': nudged by 1 ms)."""
        if not len(self.ev) or not len(q):
            out = q.copy()
            for k in ("n", "mlr", "wr", "grr", "spnl"):
                out[k] = 0.0
            return out
        cum = self.cum()
        qq = q.copy()
        qq["_t"] = qq[tcol].astype(float) - 1e-3
        qq["_i"] = np.arange(len(qq))
        qq = qq.sort_values("_t")
        m = pd.merge_asof(qq, cum.rename(columns={"known_ts": "_t"}), on="_t", by="wallet",
                          direction="backward", allow_exact_matches=True)
        m = m.sort_values("_i")
        n = m["n"].fillna(0).to_numpy(float)
        m["n"] = n
        m["mlr"] = np.where(n > 0, m["slr"].fillna(0) / np.maximum(n, 1), 0.0)
        m["wr"] = np.where(n > 0, m["nwin"].fillna(0) / np.maximum(n, 1), 0.0)
        m["grr"] = np.where(n > 0, m["ngr"].fillna(0) / np.maximum(n, 1), 0.0)
        m["spnl"] = m["spnl"].fillna(0.0)
        return m.drop(columns=["_t", "_i", "slr", "nwin", "ngr"]).reset_index(drop=True)


def classify(rec: pd.DataFrame, nmin=5, smart_mlr=0.1, smart_wr=0.0, dumb_mlr=-0.3):
    smart = (rec["n"] >= nmin) & (rec["mlr"] > smart_mlr) & (rec["wr"] >= smart_wr)
    dumb = (rec["n"] >= nmin) & (rec["mlr"] < dumb_mlr)
    return smart.to_numpy(), dumb.to_numpy()


# ------------------------------------------------------------------ signals at a decision time


def counts_at(rec: Record, buys: pd.DataFrame, dec: pd.DataFrame, **cls) -> pd.DataFrame:
    """dec: mint, T (one decision a coin). For each: distinct buyers with a buy at ts <= T, how many are smart /
    dumb as of T, and their SOL."""
    if not len(dec):
        return dec.assign(nbuy=0, smart=0, dumb=0, known=0, smart_sol=0.0)
    b = buys.merge(dec[["mint", "T"]], on="mint")
    b = b[b.ts <= b["T"]]
    b = b.groupby(["mint", "wallet"], sort=False).agg(T=("T", "first"), sol=("sol", "sum")).reset_index()
    r = rec.asof(b, "T")
    s, d = classify(r, **cls)
    r["smart"], r["dumb"], r["known"] = s, d, r["n"].to_numpy() >= cls.get("nmin", 5)
    r["smart_sol"] = np.where(s, r["sol"], 0.0)
    agg = r.groupby("mint").agg(nbuy=("wallet", "size"), smart=("smart", "sum"), dumb=("dumb", "sum"),
                                known=("known", "sum"), smart_sol=("smart_sol", "sum"),
                                mlr_mean=("mlr", "mean")).reset_index()
    out = dec.merge(agg, on="mint", how="left")
    for k in ("nbuy", "smart", "dumb", "known", "smart_sol"):
        out[k] = out[k].fillna(0)
    return out


def smart_times(rec: Record, buys: pd.DataFrame, **cls) -> pd.DataFrame:
    """Every curve buy with the buyer's smart/dumb status as of the buy (its record before the buy's ts); one row a
    (mint, wallet): its first buy only."""
    if not len(buys):
        return buys.assign(smart=False, dumb=False)
    b = buys.sort_values("ts").drop_duplicates(["mint", "wallet"], keep="first").rename(columns={"ts": "T"})
    r = rec.asof(b, "T")
    s, d = classify(r, **cls)
    r["smart"], r["dumb"] = s, d
    return r.rename(columns={"T": "ts"})
