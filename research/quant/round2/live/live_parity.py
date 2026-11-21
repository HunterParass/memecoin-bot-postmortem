"""r2-live (filter round 2, Ideas #405): can the live bot compute each filter feature at its decision, and does it
measure the same thing live as in the old history?

F = research/shadow_oct16.csv, the bot's own export (Sep 25 - Oct 16, already read; FILTER_ROUND2.md allows it). The
old history (qlab, all 48 days research data: QLAB_HOLDOUT_FROM=2099-12-31) overlaps F on Sep 25 - Oct 6 (Oct 2-3
missing from the data). Nothing after Oct 16 is read; no bot results after Oct 17 exist here.

Subcommands (each writes out/<name>.txt):
  parity    F's live-recorded columns against the old history rebuilt at F's own moments, on the same coins: the
            trigger's tape (memebot.analysis.tape.curve_tape_features itself, on the data's trades), the holders at
            the trigger, the crowd's farm_share at the look (the store's definition, rebuilt on F's own coins)
  cost      what a read at the look would carry: trades in the last minute, since the coin's first trade, from 80%
  farmer    filter-crowd's farmer share from the top 19 holders and from a 1-in-3 registry
  gradinputs filter-ml's model on F's look buys with trig_1h as F's scanner counted it (needs on_f.py's tables)
  fcols     the lift on F's buys (all of F) of skipping by F's own live columns
  timing    on all 48 days' eligible buys: the trigger-time and the CurveFeed (one state a slot) versions of the
            survivors' tape features against the decision-time ones, and their lifts

The other scripts here: on_f.py (the survivors at the decision on F's buys), on_f_robust.py (the same clipped and on
graduation), candidates.py (the round-2 candidates' live builds, and F), farmstore.py (the bot's own farm_share on the
old history), stale.py (what a stale read costs).

Lift (the amended bar, FILTER_ROUND2.md): kept buys' mean minus all buys' mean, points a buy, with a 90% interval
from resampling whole days.
"""

from __future__ import annotations

import os
import random
import sys
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault("QLAB_HOLDOUT_FROM", "2099-12-31")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

HERE = Path(__file__).resolve().parent
QUANT = HERE.parents[1]
sys.path.insert(0, str(QUANT))
import qlab  # noqa: E402

ROOT = qlab.ROOT
OUT = HERE / "out"
CACHE = Path(os.environ.get("R2LIVE_CACHE", "/tmp/r2live_cache"))
F_PATH = ROOT / "research" / "shadow_oct16.csv"
OVERLAP = [d for d in qlab.all_days() if "2026-09-25" <= d <= "2026-10-06"]
SKIP_HOURS = (0, 1, 2, 3, 4, 5)
G = qlab.G


def ts_of(s: str) -> float:
    return datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp()


# ------------------------------------------------------------------ the score


def lift(df: pd.DataFrame, keep, col: str = "ret", boot: int = 2000, seed: int = 7) -> dict:
    """Kept mean minus all mean (points a buy), 90% interval resampling whole days; rows need `day` and `col`."""
    d = df[[col, "day"]].copy()
    d["keep"] = np.asarray(keep, bool)
    d = d[d[col].notna()]
    if not len(d) or not d["keep"].any():
        return {"n": len(d), "kept": int(d["keep"].sum())}
    by = {k: (g[col].to_numpy(float), g["keep"].to_numpy(bool)) for k, g in d.groupby("day")}
    keys = sorted(by)
    rng = random.Random(seed)
    vals = []
    for _ in range(boot):
        pick = [by[keys[rng.randrange(len(keys))]] for _ in keys]
        r = np.concatenate([p[0] for p in pick])
        k = np.concatenate([p[1] for p in pick])
        if k.any():
            vals.append(r[k].mean() - r.mean())
    vals.sort()
    r, k = d[col].to_numpy(float), d["keep"].to_numpy(bool)
    return {"n": len(d), "kept": int(k.sum()), "keep_share": k.mean(), "all_mean": r.mean(), "kept_mean": r[k].mean(),
            "skipped_mean": r[~k].mean() if (~k).any() else np.nan, "lift": r[k].mean() - r.mean(),
            "lo90": vals[int(0.05 * len(vals))], "hi90": vals[int(0.95 * len(vals)) - 1],
            "p_le0": float(np.mean(np.asarray(vals) <= 0)), "days": len(keys)}


def lift_line(name: str, e: dict) -> str:
    if "lift" not in e:
        return f"{name}: n {e.get('n', 0)}, nothing kept"
    return (f"{name}: {e['n']} buys on {e['days']} days, keeps {e['keep_share']:.0%}; all {e['all_mean']:+.2f}%, "
            f"kept {e['kept_mean']:+.2f}%, skipped {e['skipped_mean']:+.2f}%; LIFT {e['lift']:+.2f} "
            f"(90% {e['lo90']:+.2f} to {e['hi90']:+.2f}, P<=0 {e['p_le0']:.3f})")


def agree(a: np.ndarray, b: np.ndarray, name: str) -> str:
    """How two measurements of one feature agree: Pearson, Spearman, median and mean of b - a, n."""
    m = np.isfinite(a) & np.isfinite(b)
    a, b = a[m], b[m]
    if len(a) < 5:
        return f"{name}: n {len(a)}"
    sp = pd.Series(a).corr(pd.Series(b), method="spearman")
    pe = np.corrcoef(a, b)[0, 1] if a.std() > 0 and b.std() > 0 else np.nan
    d = b - a
    rel = np.median(np.abs(d) / np.maximum(np.abs(a), 1e-9))
    return (f"{name}: n {len(a)}, Pearson {pe:.3f}, Spearman {sp:.3f}; live minus rebuilt: median {np.median(d):+.4g}, "
            f"mean {d.mean():+.4g}; median |gap| {np.median(np.abs(d)):.4g} ({rel:.1%} of the value); exact (1e-6) "
            f"{np.mean(np.abs(d) <= 1e-6 + 1e-3 * np.abs(a)):.0%}")


def skip_agree(a: np.ndarray, b: np.ndarray, name: str, la: str = "rebuilt", lb: str = "live") -> str:
    """Two skip decisions on the same buys: how often they agree, and each one's skip share."""
    a, b = np.asarray(a, bool), np.asarray(b, bool)
    if not len(a):
        return f"{name}: n 0"
    both = np.mean(a & b)
    return (f"{name}: n {len(a)}, decisions agree {np.mean(a == b):.0%}; skip share {la} {a.mean():.0%}, {lb} "
            f"{b.mean():.0%}; of the {la} skips the {lb} one also skips {both / max(a.mean(), 1e-9):.0%}")


# ------------------------------------------------------------------ F


def load_f() -> pd.DataFrame:
    """F's rows with the trigger and buy times, its result re-netted at the audited costs (as history_backtest's
    match_f does) and the decision class."""
    from memebot.config import Config
    from memebot.risk.costs import CostModel
    from memebot.strategy.boost import ShadowBook, decision_class

    f = pd.read_csv(F_PATH, low_memory=False).copy()
    f["day"] = f["time_utc"].str[:10]
    f["f_ts"] = [ts_of(s) for s in f["time_utc"]]
    f["f_entry"] = [ts_of(s) if isinstance(s, str) else np.nan for s in f["buy_time_utc"]]
    cfg = Config()
    ref = ShadowBook(cfg.strategies.boost, None, costs=CostModel(cfg.execution))
    real, c0 = ref.realistic_costs, ref.costs
    grad = f["graduated"].astype(str) == "True"
    rb = (f["bought_by_rule"].astype(str) == "True") & (f["closed"].astype(str) == "True") & f["ret_pct"].notna()
    f["rule_buy"] = rb
    f["ret"] = [real.renet(c0, float(r), bool(g)) if b else np.nan for r, g, b in zip(f["ret_pct"], grad, rb)]
    f["grad"] = grad
    f["dclass"] = [decision_class(d) if isinstance(d, str) else "" for d in f["decision"]]
    f["look_buy"] = rb & (f["dclass"].isin(["bought", "account"]) | f["decision"].astype(str).str.startswith(
        "small-buy climb"))
    hr = [int((b if isinstance(b, str) else t)[11:13]) for b, t in zip(f["buy_time_utc"], f["time_utc"])]
    f["daytime"] = [h not in SKIP_HOURS for h in hr]
    f["buy_day"] = [(b if isinstance(b, str) else t)[:10] for b, t in zip(f["buy_time_utc"], f["time_utc"])]
    return f


def f_buys(f: pd.DataFrame, which: str = "rule") -> pd.DataFrame:
    """F's buys: 'rule' (the shadow book's rule buys, daytime) or 'look' (the bot's look bought or only its account
    refused, daytime): the certification's kind."""
    sel = f["rule_buy"] & f["daytime"] if which == "rule" else f["look_buy"] & f["daytime"]
    b = f[sel].copy()
    b["day"] = b["buy_day"]
    return b


# ------------------------------------------------------------------ the old history around F's coins


def coins_near(days: list[str]) -> pd.DataFrame:
    """qlab's trigger rows of the days and the day before each (a coin's old-data trigger can sit on the day before
    F's)."""
    have = set(qlab.all_days())
    need = sorted({d for x in days for d in (x, prev_day(x)) if d in have})
    return pd.concat([qlab.day_coins(d) for d in need], ignore_index=True)


def prev_day(day: str) -> str:
    return (datetime.strptime(day, "%Y-%m-%d") - pd.Timedelta(days=1)).strftime("%Y-%m-%d")


def match(f: pd.DataFrame, co: pd.DataFrame, at: str = "f_ts") -> pd.DataFrame:
    """Each F row's old-data trigger row: same mint, the latest t60 at or before F's moment + 60 s, within the wallets
    table's hour."""
    co = co.sort_values("t60")
    by = {m: g for m, g in co.groupby("mint")}
    rows = []
    for i, r in f.iterrows():
        g = by.get(r["mint"])
        if g is None:
            continue
        t = r[at]
        g = g[(g["t60"] <= t + 60.0) & (t <= g["t60"] + 3600.0)]
        if len(g):
            rows.append((i, g.index[-1]))
    if not rows:
        return pd.DataFrame()
    fi, ci = zip(*rows)
    left = f.loc[list(fi)].reset_index().rename(columns={"index": "f_row"})
    right = co.loc[list(ci)].reset_index(drop=True).add_prefix("q_")
    return pd.concat([left, right], axis=1)


def wallet_trades(days_mints: dict[str, set]) -> dict[str, pd.DataFrame]:
    """The wallets() trades (from each coin's first trade to 1 h after its trigger) of the given coins, by mint."""
    out: dict[str, pd.DataFrame] = {}
    c = qlab.con()
    for d, ms in sorted(days_mints.items()):
        w = qlab.wallets(d, mints=sorted(ms), c=c)
        for m, g in w.groupby("mint", sort=False):
            if m not in out or len(g) > len(out[m]):
                out[m] = g.sort_values("ord").reset_index(drop=True)
    return out


def as_tape(w: pd.DataFrame) -> list[list]:
    """wallets() rows as the bot's tape rows: [ts, wallet, is_buy, sol, tokens, price]."""
    return [[float(t), str(wl), bool(b), float(s), float(k), float(p)]
            for t, wl, b, s, k, p in zip(w["ts"], w["wallet"], w["is_buy"], w["sol"], w["tok"], w["px"])]


TAPE_COLS = ["n_trades", "buyers", "vol_1m_sol", "vol_5m_sol", "net_5m_sol", "buy_count_share_5m", "buyers_5m",
             "big_buy_5m_sol", "top1_share", "top10_share", "sell_share", "avg_buy_sol", "flipper_share", "age_min"]


def rebuilt_tape(w: pd.DataFrame, at: float, pages: int = 3) -> dict:
    """The bot's own tape function on the data's trades before `at`, the last pages x 100 as its read returns them."""
    from memebot.analysis.tape import curve_tape_features

    tr = [t for t in as_tape(w) if t[0] < at]
    complete = len(tr) <= pages * 100
    return curve_tape_features(tr[-pages * 100:], at, complete)


def holders_at(w: pd.DataFrame, at: float) -> dict:
    """The top 1 / top 10 wallets' share of the supply (1e9 tokens, %), from the net curve trades up to `at`."""
    x = w[w["ts"] <= at]
    net = x.assign(n=np.where(x["is_buy"], x["tok"], -x["tok"])).groupby("wallet")["n"].sum()
    held = np.sort(np.clip(net.to_numpy(float), 0, None))[::-1]
    return {"top1": held[:1].sum() / 1e9 * 100, "top10": held[:10].sum() / 1e9 * 100}


# ------------------------------------------------------------------ parity


def cmd_parity() -> list[str]:
    f = load_f()
    fo = f[f["day"].isin(OVERLAP)].copy()
    co = coins_near(OVERLAP)
    mt = match(fo, co)
    out = [f"F's triggers on the overlap's data days ({', '.join(OVERLAP)}): {len(fo):,}; matched to an old-data "
           f"trigger row: {len(mt):,} ({len(mt) / max(len(fo), 1):.0%})"]
    lag = mt["f_ts"] - mt["q_t60"]
    out.append(f"  F's trigger after the data's first 60% trade: median {lag.median():.0f} s, "
               f"p10 {lag.quantile(.1):.0f}, "
               f"p90 {lag.quantile(.9):.0f}; after the emulated scanner's first look (seen_ts): median "
               f"{(mt['f_ts'] - mt['q_seen_ts']).median():.0f} s")
    dm: dict[str, set] = {}
    for d, m in zip(mt["q_day"], mt["mint"]):
        dm.setdefault(d, set()).add(m)
    wt = wallet_trades(dm)

    # 1. the trigger's tape: F read pump.fun's list 20 s after the trigger, the trades before t.ts (to 300)
    rows = []
    for r in mt.itertuples():
        w = wt.get(r.mint)
        if w is None or not np.isfinite(r.tape_n_trades):
            continue
        x = rebuilt_tape(w, r.f_ts + 0.5)
        x.update({"f_" + k: getattr(r, "tape_" + k, np.nan) for k in TAPE_COLS})
        x["mint"], x["src_trades"] = r.mint, len(w)
        rows.append(x)
    tp = pd.DataFrame(rows)
    out.append("")
    out.append(f"1. THE TRIGGER'S TAPE (F: tape_* at the trigger, from pump.fun's list; rebuilt: memebot's own "
               f"curve_tape_features on the data's trades before F's trigger second): {len(tp)} coins")
    for k in TAPE_COLS:
        if k in tp:
            live = pd.to_numeric(tp["f_" + k], errors="coerce").to_numpy(float)
            out.append("   " + agree(tp[k].to_numpy(float), live, k))
    for k, thr, side in (("vol_1m_sol", 55.0, ">="), ("vol_5m_sol", 100.6, ">="), ("buy_count_share_5m", 0.7, ">"),
                         ("n_trades", 299.5, ">=")):
        a = tp[k].to_numpy(float)
        b = pd.to_numeric(tp["f_" + k], errors="coerce").to_numpy(float)
        m = np.isfinite(a) & np.isfinite(b)
        sa = a[m] >= thr if side == ">=" else a[m] > thr
        sb = b[m] >= thr if side == ">=" else b[m] > thr
        out.append("   " + skip_agree(sa, sb, f"skip if {k} {side} {thr:g}"))
    tp.to_csv(CACHE / "parity_tape.csv", index=False)

    # 2. the holders at the trigger: F read getTokenLargestAccounts at the trigger (spawned: a second or two after)
    rows = []
    for r in mt.itertuples():
        w = wt.get(r.mint)
        if w is None or not np.isfinite(r.holders_top10_pct):
            continue
        h = holders_at(w, r.f_ts + 1.0)
        rows.append({"mint": r.mint, "top10": h["top10"], "top1": h["top1"], "f_top10": r.holders_top10_pct,
                     "f_top1": r.holders_top1_pct})
    hp = pd.DataFrame(rows)
    out.append("")
    out.append(f"2. THE HOLDERS AT THE TRIGGER (F: getTokenLargestAccounts, programs left out; rebuilt: net curve "
               f"trades a wallet, 1 s after F's trigger): {len(hp)} coins")
    if len(hp):
        out.append("   " + agree(hp["top10"].to_numpy(float), hp["f_top10"].to_numpy(float), "holders_top10_pct"))
        out.append("   " + agree(hp["top1"].to_numpy(float), hp["f_top1"].to_numpy(float), "holders_top1_pct"))
        for thr in (30.0, 40.0):
            out.append("   " + skip_agree(hp["top10"].to_numpy(float) > thr, hp["f_top10"].to_numpy(float) > thr,
                                          f"skip if top10 > {thr:g}%"))
    hp.to_csv(CACHE / "parity_holders.csv", index=False)

    # 3. the crowd at the look (F: crowd_at_buy, the last 100 trades before the look, buyers in its last 180 s; a
    # farmer = a late buyer of 3+ other coins in the bot's own store, which holds only the coins it recorded so)
    out.append("")
    out += crowd_parity(mt, wt)
    return out


def crowd_parity(mt: pd.DataFrame, wt: dict) -> list[str]:
    cr = mt[mt["farm_share"].notna()].copy()
    look = pd.to_numeric(cr["q_look_ts"], errors="coerce")
    cr["at"] = look
    cr = cr[cr["at"].notna()].sort_values("at")
    out = [f"3. THE CROWD AT THE LOOK (farm_share, crowd_buyers, crowd_known; F records it from Sep 29): F's rows with "
           f"it on data days {int(mt['farm_share'].notna().sum())}, with the data's emulated look time "
           f"{len(cr)}"]
    store: list[tuple[str, str, float]] = []   # (mint, wallet, ts): the late_buyers table, rebuilt on F's own coins
    rows = []
    for r in cr.itertuples():
        w = wt.get(r.mint)
        if w is None:
            continue
        now = float(r.at)
        tr = as_tape(w)
        tr = [t for t in tr if t[0] < now][-100:]
        late: dict[str, float] = {}
        for x in tr:
            if now - 180.0 <= x[0] < now and x[2]:
                late[x[1]] = late.get(x[1], 0.0) + x[3]
        seen: dict[str, int] = {}
        for m, wl, ts in store:
            if ts < now and m != r.mint and wl in late:
                seen[wl] = seen.get(wl, 0) + 1
        vol = sum(late.values()) or 1e-9
        rows.append({"mint": r.mint, "day": r.day, "buyers": len(late),
                     "known": sum(1 for wl in late if seen.get(wl, 0) >= 2),
                     "farm": sum(v for wl, v in late.items() if seen.get(wl, 0) >= 3) / vol * 100,
                     "f_buyers": r.crowd_buyers, "f_known": r.crowd_known, "f_farm": r.farm_share,
                     "look_gap": now - r.f_ts})
        store += [(r.mint, wl, now) for wl in late]
    cp = pd.DataFrame(rows)
    if not len(cp):
        return out + ["   none"]
    cp.to_csv(CACHE / "parity_crowd.csv", index=False)
    for sub, name in ((cp, "all"), (cp[cp["day"] <= "2026-10-01"], "Sep 29 - Oct 1 (the store complete here)")):
        out.append(f"   {name}: {len(sub)} coins")
        for k in ("buyers", "known", "farm"):
            out.append("     " + agree(sub[k].to_numpy(float), sub["f_" + k].to_numpy(float), "crowd_" + k))
        out.append("     " + skip_agree(sub["farm"].to_numpy(float) > 50, sub["f_farm"].to_numpy(float) > 50,
                                        "skip if farm_share > 50"))
    return out


# ------------------------------------------------------------------ the survivors at the decision, on F's buys


def survivors_at(mt: pd.DataFrame, dec_col: str = "D") -> pd.DataFrame:
    """For matched rows with a decision time D: filter-ml's n_1m / bshare_1m / its model's inputs, filter-tape's sells
    in the last 5 s, filter-crowd's farmer share, copy-trade's known / smart shares, all at D (trades <= D - 1 s)."""
    import importlib.util

    def mod(path: Path, name: str):
        spec = importlib.util.spec_from_file_location(name, path)
        m = importlib.util.module_from_spec(spec)
        sys.path.insert(0, str(path.parent))
        spec.loader.exec_module(m)
        return m

    fml = mod(QUANT / "filter-ml" / "fml_feats.py", "r2l_fml_feats")
    ftape = mod(QUANT / "filter-tape" / "tape_features.py", "r2l_tape_features")
    out = []
    c = qlab.con()
    for d, g in mt.groupby("q_day"):
        tr = qlab.curve(d, mints=list(g["mint"].unique()), c=c)
        by = {m: x.sort_values("ord") for m, x in tr.groupby("mint")}
        for _, r in g.iterrows():
            row = pd.Series({k[2:]: v for k, v in r.items() if k.startswith("q_")})
            D = float(r[dec_col])
            x = {"f_row": r["f_row"], "D": D}
            t = by.get(r["mint"])
            if t is not None:
                cf = fml.coin_features(row, t, D, G)
                x.update({k: cf.get(k) for k in ("n_1m", "bshare_1m", "bshare_5m", "vol_5m", "n_5m", "under_high",
                                                 "age85_min", "climb_s", "age_trig_min", "net_1m", "need_sol",
                                                 "eta_1m", "eta_5m", "frac_now")})
                tf = ftape.coin_features(t["ts"].to_numpy(float), t["px"].to_numpy(float), t["sol"].to_numpy(float),
                                         t["is_buy"].to_numpy(bool), row.to_dict(), D)
                x.update({"nsell_5": tf.get("nsell_5"), "nsell_10": tf.get("nsell_10"),
                          "since_sell_s": tf.get("since_sell_s")})
            out.append(x)
    return pd.DataFrame(out)


# ------------------------------------------------------------------ F's own columns, all of F


def cmd_fcols() -> list[str]:
    f = load_f()
    out = []
    for which in ("rule", "look"):
        b = f_buys(f, which)
        out.append(f"F's {which} buys, daytime, Sep 25 - Oct 16: {len(b)}, mean {b['ret'].mean():+.2f}%")
        num = lambda c: pd.to_numeric(b[c], errors="coerce").to_numpy(float)  # noqa: E731
        tests = []
        for c, side, q in (("tape_vol_1m_sol", "high", None), ("tape_vol_5m_sol", "high", None),
                           ("tape_buy_count_share_5m", "high", None), ("tape_buy_count_share_5m", "low", None),
                           ("tape_n_trades", "low", None), ("holders_top10_pct", "high", None),
                           ("farm_share", "high", None), ("grad_p", "low", None), ("climb_avg_buy", "low", None),
                           ("climb_sell_pct", "low", None), ("crowd_buyers", "low", None)):
            v = num(c)
            ok = np.isfinite(v)
            if ok.sum() < 30:
                continue
            for share in (0.1, 0.2, 0.3):
                thr = np.quantile(v[ok], 1 - share if side == "high" else share)
                skip = ok & ((v > thr) if side == "high" else (v < thr))
                tests.append((f"skip {c} {side} {share:.0%} (cut {thr:.4g}; on {ok.sum()} with it)", ~skip))
        v1, vs = num("tape_vol_1m_sol"), num("tape_vol_5m_sol")
        tests.append(("skip tape_vol_1m_sol >= 55 (the 'busy last minute' variant's cut)", ~(v1 >= 55)))
        tests.append(("skip tape_vol_5m_sol >= 100.6 (test V's cut, #397)", ~(vs >= 100.6)))
        ck = num("crowd_known") / np.maximum(num("crowd_buyers"), 1)
        ok = np.isfinite(ck)
        if ok.sum() > 30:
            thr = np.quantile(ck[ok], 0.25)
            tests.append((f"skip crowd_known share low 25% (cut {thr:.3g}): the live store's 'known wallets'",
                          ~(ok & (ck < thr))))
        for name, keep in tests:
            out.append("  " + lift_line(name, lift(b, keep, "ret")))
        out.append("")
    return out


# ------------------------------------------------------------------ timing and the feed's view, on the old history


def feed_view(ts, px, sol, isb, slot) -> dict:
    """The CurveFeed's view: one state a slot (the price after the slot's last trade), arriving ~0.5 s late. A write
    is up if the slot's closing price is above the previous slot's."""
    if not len(ts):
        return {}
    df = pd.DataFrame({"ts": ts, "px": px, "slot": slot})
    s = df.groupby("slot", sort=True).agg(ts=("ts", "max"), px=("px", "last")).reset_index()
    s["up"] = s["px"].diff() > 0
    s["down"] = s["px"].diff() < 0
    return s


def cmd_timing() -> list[str]:
    import importlib.util

    spec = importlib.util.spec_from_file_location("r2l_fml_feats3", QUANT / "filter-ml" / "fml_feats.py")
    fml = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fml)
    rows = []
    c = qlab.con()
    for d in qlab.all_days():
        co = qlab.day_coins(d)
        b = co[co["eligible"]]
        b = b[fml.genuine(b)]
        if not len(b):
            continue
        tr = qlab.curve(d, mints=list(b["mint"]), c=c)
        by = {m: x.sort_values("ord") for m, x in tr.groupby("mint")}
        for _, r in b.iterrows():
            t = by.get(r["mint"])
            D = float(r["decision_ts"])
            if t is None or not np.isfinite(D):
                continue
            ts, px, sol = t["ts"].to_numpy(float), t["px"].to_numpy(float), t["sol"].to_numpy(float)
            isb, slot = t["is_buy"].to_numpy(bool), t["slot"].to_numpy(np.int64)
            x = {"day": d, "mint": r["mint"], "ret": r["ret"], "ret_look": r.get("ret_look"), "D": D}
            now = D - 1.0
            for tag, at in (("dec", now), ("trig", float(r["seen_ts"]) if np.isfinite(r["seen_ts"]) else np.nan)):
                if not np.isfinite(at):
                    continue
                m1 = (ts <= at) & (ts > at - 60)
                m5 = (ts <= at) & (ts > at - 300)
                x[f"n_1m_{tag}"] = int(m1.sum())
                x[f"bshare_1m_{tag}"] = float(isb[m1].mean()) if m1.any() else np.nan
                x[f"vol_1m_{tag}"] = float(sol[m1].sum())
                x[f"bshare_5m_{tag}"] = float(isb[m5].mean()) if m5.any() else np.nan
                x[f"nsell_5_{tag}"] = int(((ts <= at) & (ts > at - 5) & ~isb).sum())
            # the feed: writes it has by the look (slot states up to D - 1 s, the same second the trades use; the
            # feed's own lag is ~0.5 s)
            fv = feed_view(ts[ts <= now], px[ts <= now], sol[ts <= now], isb[ts <= now], slot[ts <= now])
            if len(fv):
                f1 = fv[fv["ts"] > now - 60]
                x["n_1m_feed"] = len(f1)
                x["bshare_1m_feed"] = float(f1["up"].mean()) if len(f1) else np.nan
                x["nsell_5_feed"] = int(fv[fv["ts"] > now - 5]["down"].sum())
            rows.append(x)
    df = pd.DataFrame(rows)
    df.to_csv(CACHE / "timing.csv", index=False)
    out = [f"The old history's eligible buys, all 48 days: {len(df)} (the trigger here is the emulated scanner's first "
           f"look, seen_ts; the decision is qlab's decision_ts, trades <= D - 1 s)"]
    gap = df["D"] - pd.to_numeric(df.get("trig_at", np.nan), errors="coerce") if "trig_at" in df else None
    del gap
    for a, b_ in (("n_1m_dec", "n_1m_trig"), ("bshare_1m_dec", "bshare_1m_trig"), ("n_1m_dec", "n_1m_feed"),
                  ("bshare_1m_dec", "bshare_1m_feed"), ("nsell_5_dec", "nsell_5_feed")):
        out.append("  " + agree(df[a].to_numpy(float), df[b_].to_numpy(float), f"{a} vs {b_}"))
    def qf(tag):  # noqa: E306
        n, s = df[f"n_1m_{tag}"].to_numpy(float), df[f"bshare_1m_{tag}"].to_numpy(float)
        return ~((np.isfinite(n) & (n < 30)) | (np.isfinite(s) & (s > 0.7)))
    for col in ("ret", "ret_look"):
        out.append(f"  on {col}:")
        out.append("    " + lift_line("quiet/frenzy at the decision (the survivor)", lift(df, qf("dec"), col)))
        out.append("    " + lift_line("quiet/frenzy at the trigger (what the bot's tape records)",
                                      lift(df, qf("trig"), col)))
        out.append("    " + lift_line("quiet/frenzy from the CurveFeed's slot states", lift(df, qf("feed"), col)))
        out.append("    " + lift_line("no sell in 5 s at the decision (the survivor)",
                                      lift(df, ~(df["nsell_5_dec"] < 0.5), col)))
        out.append("    " + lift_line("no falling slot in 5 s, the CurveFeed",
                                      lift(df, ~(df["nsell_5_feed"] < 0.5), col)))
        out.append("    " + lift_line("no sell in 5 s at the trigger", lift(df, ~(df["nsell_5_trig"] < 0.5), col)))
    out.append("  " + skip_agree(~qf("dec"), ~qf("trig"), "quiet/frenzy: decision vs trigger", "decision", "trigger"))
    out.append("  " + skip_agree(~qf("dec"), ~qf("feed"), "quiet/frenzy: decision (trades) vs the feed", "trades",
                                 "feed"))
    out.append("  " + skip_agree(df["nsell_5_dec"].to_numpy() < 0.5, df["nsell_5_feed"].to_numpy() < 0.5,
                                 "no sell in 5 s: trades vs the feed", "trades", "feed"))
    return out


def cmd_cost() -> list[str]:
    """What a read at the look would have to carry, on the old history's eligible buys (all 48 days): trades in the
    last minute (one page holds 100), from the coin's first trade to the decision (its whole holder list), and from
    its first 80% to the decision (a websocket opened there). Mechanism only: counts and times."""
    rows = []
    c = qlab.con()
    looks_day, trig_day = {}, {}
    for d in qlab.all_days():
        co = qlab.day_coins(d)
        trig_day[d] = len(co)
        looks_day[d] = int(pd.to_numeric(co["look_ts"], errors="coerce").notna().sum())
        b = co[co["eligible"] & co["decision_ts"].notna()]
        if not len(b):
            continue
        tr = qlab.curve(d, mints=list(b["mint"]), c=c)
        wl = qlab.wallets(d, mints=list(b["mint"]), c=c)[["mint", "ts"]]
        by = {m: x.sort_values("ord") for m, x in tr.groupby("mint")}
        wby = {m: x["ts"].to_numpy(float) for m, x in wl.groupby("mint")}
        for _, r in b.iterrows():
            t = by.get(r["mint"])
            if t is None:
                continue
            D = float(r["decision_ts"]) - 1.0
            ts, px, isb = t["ts"].to_numpy(float), t["px"].to_numpy(float), t["is_buy"].to_numpy(bool)
            vis = ts <= D
            m1 = vis & (ts > D - 60)
            idx = np.flatnonzero(vis)[-100:]
            last100 = np.zeros(len(ts), bool)
            last100[idx] = True
            p80 = np.flatnonzero(px >= 0.80 * G)
            t80 = ts[p80[0]] if len(p80) else np.nan
            w = wby.get(r["mint"])
            rows.append({"day": d, "n_1m": int(m1.sum()), "bshare_1m": isb[m1].mean() if m1.any() else np.nan,
                         "bshare_1m_100": isb[m1 & last100].mean() if (m1 & last100).any() else np.nan,
                         "n_hist": int((w <= D).sum()) if w is not None else np.nan,
                         "hist_cover": bool(w is not None and len(w) and D <= float(r["t60"]) + 3600.0),
                         "n_80": int(((ts >= t80) & vis).sum()) if np.isfinite(t80) else np.nan,
                         "s_80": D - t80 if np.isfinite(t80) else np.nan,
                         "n_80_g": int((ts >= t80).sum()) if np.isfinite(t80) else np.nan,
                         "ret": r["ret"]})
    df = pd.DataFrame(rows)
    df.to_csv(CACHE / "cost.csv", index=False)
    q = lambda s: f"median {s.median():.0f}, p75 {s.quantile(.75):.0f}, p90 {s.quantile(.9):.0f}"  # noqa: E731
    pages = np.ceil(df["n_hist"].clip(lower=1) / 100)
    out = [f"The old history's eligible buys: {len(df)}; looks a day {np.median(list(looks_day.values())):.0f} "
           f"(median), triggers a day {np.median(list(trig_day.values())):.0f}",
           f"  trades in the minute before the decision: {q(df['n_1m'])}; over 100 (one page short) "
           f"{np.mean(df['n_1m'] > 100):.0%}",
           "  " + agree(df["bshare_1m"].to_numpy(float), df["bshare_1m_100"].to_numpy(float),
                        "buy share of the minute vs of its newest 100 trades"),
           "  " + skip_agree(df["bshare_1m"].to_numpy(float) > 0.7, df["bshare_1m_100"].to_numpy(float) > 0.7,
                             "frenzy (> 70% buys): the whole minute vs the newest 100", "minute", "newest 100"),
           f"  trades from the coin's first trade to the decision (its whole holder list): {q(df['n_hist'].dropna())} "
           f"(the wallets table covers the decision on {df['hist_cover'].mean():.0%}); credits a read at 10 per 100: "
           f"median {pages.median() * 10:.0f}, mean {pages.mean() * 10:.0f}",
           f"  from the first 80% to the decision: {q(df['n_80'].dropna())} trades over {q(df['s_80'].dropna())} s; "
           f"to the curve's end {q(df['n_80_g'].dropna())} trades"]
    return out


def cmd_farmer() -> list[str]:
    """filter-crowd's farmer share as the bot could read it: over the top 19 wallets (getTokenLargestAccounts' 20
    accounts less the curve's; the read entities_at_buy already makes at the look) instead of every holder, and from
    a registry that saw only one graduation in three (fewer pool reads). Eligible buys from Aug 17 (a full 7-day
    registry behind each). Also the registry's own read: pool swaps in each graduate's buyback window."""
    import importlib.util

    sys.path.insert(0, str(QUANT / "filter-crowd"))
    spec = importlib.util.spec_from_file_location("r2l_crowd_features2", QUANT / "filter-crowd" / "features.py")
    F = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(F)
    co_cache: dict = {}

    def coins_of(d):
        if d not in co_cache:
            co_cache[d] = qlab.day_coins(d)
        return co_cache[d]

    days = qlab.all_days()
    rows, swaps = [], []
    c = qlab.con(memory_gb=2.0)
    for d in [x for x in days if x >= "2026-08-17"]:
        co = coins_of(d)
        b = co[co["eligible"] & co["decision_ts"].notna()]
        gd = co[co["g"].notna()].drop_duplicates("mint")
        if len(gd):
            p = qlab.pools(list(gd["mint"]), c=c)[["mint", "ts"]].merge(gd[["mint", "g"]], on="mint")
            p = p[(p["ts"] >= p["g"]) & (p["ts"] <= p["g"] + F.FARM_WINDOW_S)]
            n = p.groupby("mint").size().reindex(gd["mint"]).fillna(0)
            swaps.append(pd.DataFrame({"day": d, "n": n.to_numpy()}))
        if not len(b):
            continue
        wal = qlab.wallets(d, list(b["mint"]), c=c)
        wal_g = {m: g for m, g in wal.groupby("mint", sort=False)}
        whs = np.unique(F._hash(wal["wallet"].unique()))
        parts = []
        for dd in [x for x in days if x <= d][-(F.LOOKBACK_D + 1):]:
            rr = F.day_registry(qlab, dd, coins_of(dd), cache=True, c=c)
            parts.append(rr[np.isin(rr["wh"].to_numpy(np.int64), whs)])
        reg_rows = F._concat(parts)
        reg = F.Registry(reg_rows)
        farm = reg_rows["role"].to_numpy() == F.ROLES["farm"]
        reg_s = F.Registry(reg_rows[~farm | (reg_rows["mh"].to_numpy(np.int64) % 3 == 0)])
        for _, r in b.iterrows():
            w = wal_g.get(r["mint"])
            if w is None:
                continue
            cut = float(r["decision_ts"]) - F.LAG_S
            w = w[w["ts"] <= cut]
            if not len(w):
                continue
            code, uniq = pd.factorize(w["wallet"], sort=False)
            nw = len(uniq)
            isb = w["is_buy"].to_numpy(bool)
            tok = w["tok"].to_numpy(float)
            net = np.clip(np.bincount(code, tok * isb, nw) - np.bincount(code, tok * ~isb, nw), 0, None)
            buyer = np.bincount(code, isb.astype(float), nw) > 0
            top = np.argsort(-net)[:19]
            net19 = np.zeros(nw)
            net19[top] = net[top]
            wh = F._hash(uniq)
            lo = cut - F.LOOKBACK_D * 86400.0
            z = np.zeros(nw, bool)
            x = {"day": d, "mint": r["mint"], "ret": r["ret"], "ret_look": r.get("ret_look"),
                 "full": reg.lookup(wh, net, net.sum(), buyer, z, r["mint"], cut, lo).get("xf_farm_held"),
                 "top19": reg.lookup(wh, net19, net19.sum(), buyer, z, r["mint"], cut, lo).get("xf_farm_held"),
                 "sampled": reg_s.lookup(wh, net, net.sum(), buyer, z, r["mint"], cut, lo).get("xf_farm_held"),
                 "top19_sampled": reg_s.lookup(wh, net19, net19.sum(), buyer, z, r["mint"], cut, lo).get(
                     "xf_farm_held"),
                 "top19_of_held": net19.sum() / max(net.sum(), 1e-9)}
            rows.append(x)
        first = [x for x in days if x <= d][-(F.LOOKBACK_D + 1):][0]
        for k in [k for k in co_cache if k < first]:
            del co_cache[k]
    df = pd.DataFrame(rows)
    df.to_csv(CACHE / "farmer.csv", index=False)
    sw = pd.concat(swaps)
    out = [f"Eligible buys Aug 17 - Oct 6 with the farmer share: {len(df)}; the top 19 wallets hold a median "
           f"{df['top19_of_held'].median():.0%} of the held tokens",
           f"  graduates a day (trigger coins): median {sw.groupby('day').size().median():.0f}; pool swaps in each "
           f"one's buyback window (g to g+330 s): median {sw['n'].median():.0f}, mean {sw['n'].mean():.0f}, p90 "
           f"{sw['n'].quantile(.9):.0f}"]
    full = df["full"].to_numpy(float)
    for k in ("top19", "sampled", "top19_sampled"):
        out.append("  " + agree(full, df[k].to_numpy(float), f"farmer share, all holders vs {k}"))
    q80 = lambda v: np.nanquantile(v, 0.8)  # noqa: E731
    for col in ("ret", "ret_look"):
        out.append(f"  on {col}:")
        out.append("    " + lift_line("crowd-farmer, all holders, the frozen cut 0.907",
                                      lift(df, ~(full > 0.907), col)))
        for k in ("top19", "sampled", "top19_sampled"):
            v = df[k].to_numpy(float)
            out.append("    " + lift_line(f"{k}, the same skip share (cut {q80(v):.3f})", lift(df, ~(v > q80(v)), col)))
    for k in ("top19", "sampled", "top19_sampled"):
        v = df[k].to_numpy(float)
        out.append("  " + skip_agree(full > 0.907, v > q80(v), f"skips: all holders vs {k}", "all holders", k))
    return out


def cmd_gradinputs() -> list[str]:
    """filter-ml's graduation model on F's look buys (decision_look.csv from `decision`): its market inputs as the old
    data counts them against what the live bot could count. trig_1h: every coin's first 60% trade in the hour (the
    data) against F's own triggers in that hour (what the bot's scanner saw). The model rescored with F's count."""
    import importlib.util

    def mod(path: Path, name: str):
        spec = importlib.util.spec_from_file_location(name, path)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        return m

    fml = mod(QUANT / "filter-ml" / "fml_feats.py", "r2l_fml_feats4")
    fm = mod(QUANT / "filter-ml" / "fml_model.py", "r2l_fml_model4")
    model = fm.load(QUANT / "filter-ml" / "model" / "lgb_grad_eta")
    mt = pd.read_csv(CACHE / "decision_look.csv")
    f = load_f()
    fts = np.sort(f["f_ts"].to_numpy(float))
    cache: dict = {}
    have = set(qlab.all_days())
    xs = []
    for d, g in mt.groupby("q_day"):
        near = [x for x in (fml.prev_day(d), d) if x in have]
        rows = pd.concat([fml.day_rows(qlab, x, cache) for x in near], ignore_index=True)
        flows = pd.concat([fml.minute_flow(qlab, x).assign(fday=x) for x in near])
        pls = pd.concat([fml.pool_summary(qlab, rows[rows["day"] == x]) for x in near])
        d0 = datetime.strptime(d, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()
        mk = fml.Market(rows, flows, pls, covered_from=d0 - 86400.0 if fml.prev_day(d) in have else d0)
        for _, r in g.iterrows():
            x = mk.at(float(r["D"]), r["mint"])
            x["f_row"] = r["f_row"]
            x["trig_1h_f"] = int(np.searchsorted(fts, r["D"]) - np.searchsorted(fts, r["D"] - 3600.0))
            xs.append(x)
    mx = pd.DataFrame(xs)
    coin = [k for k in model.feats if k not in mx.columns]
    cm = mt[["f_row", "ret", "buy_day"]].copy()
    for k in coin:   # a name F also has (climb_s) came back from the merge as <name>_y: the rebuilt one
        cm[k] = mt[k] if k in mt else mt[k + "_y"]
    mx = mx.merge(cm, on="f_row", how="left")
    mx.to_csv(CACHE / "gradinputs.csv", index=False)
    s0 = model.predict(mx)
    alt = mx.copy()
    alt["trig_1h"] = alt["trig_1h_f"]
    s1 = model.predict(alt)
    ratio = mx["trig_1h"] / mx["trig_1h_f"].clip(lower=1)
    out = [f"F's look buys on the overlap with the model's inputs: {len(mx)}",
           f"  trig_1h, the data (every coin's first 60% trade) over F's own triggers that hour: median "
           f"{ratio.median():.1f}x (data median {mx['trig_1h'].median():.0f}, F {mx['trig_1h_f'].median():.0f})",
           "  " + agree(s0, s1, "model score: the data's trig_1h vs F's"),
           "  " + skip_agree(s0 < 0.7857, s1 < 0.7857, "ml_grad_skip10 skips", "data's count", "F's count")]
    b = mx.assign(day=mx["buy_day"])
    out.append("  " + lift_line("ml_grad_skip10 on F's look buys, the data's inputs", lift(b, ~(s0 < 0.7857), "ret")))
    out.append("  " + lift_line("the same, trig_1h as F's scanner counted it", lift(b, ~(s1 < 0.7857), "ret")))
    return out


COMMANDS = {"parity": cmd_parity, "fcols": cmd_fcols, "timing": cmd_timing,
            "cost": cmd_cost, "farmer": cmd_farmer, "gradinputs": cmd_gradinputs}

if __name__ == "__main__":
    CACHE.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    for name in sys.argv[1:] or list(COMMANDS):
        lines = COMMANDS[name]()
        text = "\n".join(lines) + "\n"
        (OUT / f"{name}.txt").write_text(text)
        print(text, flush=True)
