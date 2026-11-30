"""The single scored run (PLAN sections 3-7): every variant's trades, the bar, nulls, robustness, sensitivities, the
event table, depth, recovery by mechanism and the comparisons. Writes results.json beside this script.
Usage: nice -n 10 python -I score.py
"""
import datetime as dt
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402
import events as E  # noqa: E402

MIN_EVENTS, MIN_EPISODES, ALPHA = 10, 8, 0.05 / 5


def stats(tr, boot=True):
    """Summary of a set of trades (each $2,000)."""
    if len(tr) == 0:
        return {"events": 0}
    ep = C.episodes(tr.entry.reset_index(drop=True))
    yrs = tr.days.to_numpy() / 365.0
    out = {"events": int(len(tr)), "episodes": int(len(np.unique(ep))),
           "mean_net": float(tr.ret.mean()), "median_net": float(tr.ret.median()),
           "worst_net": float(tr.ret.min()), "best_net": float(tr.ret.max()),
           "share_positive": float((tr.ret > 0).mean()), "mean_tbill": float(tr.tbill.mean()),
           "mean_excess": float(tr.excess.mean()), "mean_days": float(tr.days.mean()),
           "dollars_in": float(C.STAKE * len(tr)), "dollars_net": float(C.STAKE * tr.ret.sum()),
           "dollars_tbill": float(C.STAKE * tr.tbill.sum()), "dollar_years": float(C.STAKE * yrs.sum()),
           "per_dollar_year": float(tr.ret.sum() / yrs.sum()),
           "tbill_per_dollar_year": float(tr.tbill.sum() / yrs.sum()),
           "total_losses": int((tr.ret < -0.5).sum())}
    if boot:
        p, lo, hi = C.boot_p(tr.excess.to_numpy(), ep)
        out.update({"p_mean_excess": p, "ci_mean_excess": [lo, hi]})
        # per locked dollar-year: resample episodes, ratio of summed excess to summed years
        rng = np.random.default_rng(C.SEED)
        ug = np.unique(ep)
        se = np.array([tr.excess.to_numpy()[ep == u].sum() for u in ug])
        sy = np.array([yrs[ep == u].sum() for u in ug])
        rat = np.empty(100_000)
        for a in range(0, 100_000, 10_000):
            ix = rng.integers(0, len(ug), size=(10_000, len(ug)))
            rat[a:a + 10_000] = se[ix].sum(1) / sy[ix].sum(1)
        out.update({"excess_per_dollar_year": float(se.sum() / sy.sum()), "p_per_dollar_year": float((rat <= 0).mean()),
                    "ci_excess_per_dollar_year": [float(np.percentile(rat, 2.5)), float(np.percentile(rat, 97.5))]})
        enough = out["events"] >= MIN_EVENTS and out["episodes"] >= MIN_EPISODES
        out["verdict"] = ("descriptive (too few events)" if not enough else
                          "PASS" if (p < ALPHA and out["p_per_dollar_year"] < ALPHA) else "fail")
        # robustness: without the best / worst episode
        tot = tr.excess.to_numpy()
        best = ug[np.argmax(se / np.array([(ep == u).sum() for u in ug]))]
        worst = ug[np.argmin(se / np.array([(ep == u).sum() for u in ug]))]
        out["mean_excess_without_best_episode"] = float(tot[ep != best].mean()) if (ep != best).any() else None
        out["mean_excess_without_worst_episode"] = float(tot[ep != worst].mean()) if (ep != worst).any() else None
    return out


def random_days(tr, prim, notable, v1, rate, n=10_000):
    """Null 2: the same coins bought on random calm days (>= $0.995, notable, outside any variant-1 trade, scored
    years), held as long as each event's trade, same costs. Returns the null means and the share at or above."""
    if len(tr) == 0:
        return None
    cs = rate.cumsum()
    days = prim.index
    pools = []
    for _, t in tr.iterrows():
        p = prim[t.coin]
        busy = pd.Series(False, index=days)
        for _, u in v1[v1.coin == t.coin].iterrows():
            busy[u.entry:u.exit] = True
        ok = (p >= C.EXIT) & notable[t.coin] & ~busy & (days >= C.SCORED_FROM)
        idx = np.where(ok.to_numpy())[0]
        if len(idx) == 0:
            pools.append(None)
            continue
        d = int(t.days)
        pv = p.ffill().to_numpy()
        j = np.minimum(idx + d, len(days) - 1)
        r = C.sell_net(pv[j]) / C.buy_cost(pv[idx]) - 1
        day = pd.Timedelta(days=1)
        tb = cs.reindex(days[j] - day).to_numpy() - cs.reindex(days[idx] - day).to_numpy()
        pools.append((r, r - tb))
    rng = np.random.default_rng(C.SEED)
    have = [x for x in pools if x is not None]
    if not have:
        return None
    draws_r = np.zeros(n)
    draws_e = np.zeros(n)
    for r, e in have:
        k = rng.integers(0, len(r), size=n)
        draws_r += r[k]
        draws_e += e[k]
    draws_r /= len(have)
    draws_e /= len(have)
    rule = tr.ret.to_numpy()[[x is not None for x in pools]].mean()
    return {"events_with_calm_days": len(have), "null_mean_net": float(draws_r.mean()),
            "null_mean_excess": float(draws_e.mean()), "rule_mean_net_same_events": float(rule),
            "p_random_at_or_above_rule": float((draws_r >= rule).mean())}


def hourly_version(coins, sp, rate):
    """Sensitivity: the same rule checked every hour on Binance (X/USDT close x USDT's dollar price), scored years."""
    u = C.bitstamp("usdtusd", "1h")["close"]
    ub = C.binance_hourly("USDTUSD")["close"]
    usd = pd.concat([u, ub], axis=1).bfill(axis=1).iloc[:, 0]
    hours = pd.date_range(C.SCORED_FROM - pd.Timedelta(days=30), C.END + pd.Timedelta(hours=23), freq="h")
    usd = usd.reindex(hours).ffill(limit=3)
    flagged = float(usd.isna().mean())
    usd = usd.fillna(1.0)
    cols, el = {}, {}
    notable = sp >= C.NOTABLE
    for cid, syms in C.BINANCE_MAP.items():
        if cid not in coins.index:
            continue
        parts = [C.binance_hourly(s)["close"] for s in syms]
        parts = [p for p in parts if len(p)]
        if not parts:
            continue
        x = pd.concat(parts).sort_index()
        x = x[~x.index.duplicated(keep="first")].reindex(hours)
        cols[cid] = x * usd
        el[cid] = notable[cid].reindex(hours.normalize()).fillna(False).to_numpy()
    ph = pd.DataFrame(cols, index=hours)
    elig = pd.DataFrame(el, index=hours).astype(bool)
    f = pd.DataFrame(False, index=hours, columns=ph.columns)
    t = pd.DataFrame(True, index=hours, columns=ph.columns)
    tr = C.simulate(ph, elig, f, t, entry=C.ENTRY, limit=C.LIMIT * 24, first=C.SCORED_FROM, last=C.END)
    tr["hours"] = tr["days"]
    tr["days"] = np.maximum(1, np.ceil(tr["hours"] / 24)).astype(int)
    tr["entry_hour"] = tr["entry"]
    tr["entry"] = tr["entry"].dt.normalize()
    tr = C.add_tbills(tr, rate)
    tr["symbol"] = [coins.symbol[c] for c in tr.coin]
    return tr, flagged


def depth(t, coins):
    """Dollar volume on Binance near the bottom: the hour of the lowest low within [entry - 2 days, entry + 30 days]
    and the 24 hours around it, in $2,000 tickets."""
    syms = C.BINANCE_MAP.get(t.coin, []) + C.BINANCE_EXTRA.get(t.coin, [])
    parts = [C.binance_hourly(s) for s in syms]
    parts = [p.loc[t.entry - pd.Timedelta(days=2):t.entry + pd.Timedelta(days=30)] for p in parts if len(p)]
    parts = [p for p in parts if len(p)]
    if not parts:
        return None
    h = pd.concat(parts).sort_index()
    lowest = h.low.idxmin()
    if isinstance(lowest, pd.Series):
        lowest = lowest.iloc[0]
    hour_vol = float(h.loc[h.index == lowest, "qvol"].sum())
    day_vol = float(h.loc[lowest - pd.Timedelta(hours=12):lowest + pd.Timedelta(hours=12), "qvol"].sum())
    return {"bottom_hour": str(lowest), "lowest_vs_usdt": float(h.low.min()), "bottom_hour_usd": hour_vol,
            "bottom_24h_usd": day_vol, "tickets_bottom_hour": hour_vol / C.STAKE, "pairs": syms}


def main():
    coins, prim, src, sec, sp, notable, top3, fiat, glitch, exit_ok = E.setup()
    rate = C.irx_daily_rate()
    frozen = pd.read_csv(os.path.join(C.HERE, "events_frozen.csv"), parse_dates=["entry"], dtype={"coin": str})
    specs = E.variants(coins, notable, top3, fiat)
    res = {"run_utc": dt.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"), "variants": {}, "fit": {}, "trades": {}}
    all_tr = {}
    for v, spec in specs.items():
        tr = C.simulate(prim, spec["eligible"], glitch, exit_ok, entry=spec["entry"], hold=spec["hold"])
        tr = C.add_tbills(tr, rate)
        fz = frozen[frozen.variant == v]
        assert list(zip(tr.coin, tr.entry)) == list(zip(fz.sort_values(["entry", "symbol"]).coin,
                                                         fz.sort_values(["entry", "symbol"]).entry)) or \
            sorted(zip(tr.coin, tr.entry)) == sorted(zip(fz.coin, fz.entry)), f"variant {v} differs from frozen list"
        tr["symbol"] = [coins.symbol[c] for c in tr.coin]
        tr["mech"] = [coins.mech[c] for c in tr.coin]
        tr["one_source"] = [bool(pd.isna(sec.at[d, c])) for c, d in zip(tr.coin, tr.entry)]
        all_tr[v] = tr
        sc, ft = tr[tr.entry >= C.SCORED_FROM], tr[tr.entry < C.SCORED_FROM]
        res["variants"][v] = {"label": spec["label"], **stats(sc)}
        res["fit"][v] = {"label": spec["label"], **stats(ft, boot=False)}
    v1 = all_tr[1]
    # null 2
    for v in specs:
        sc = all_tr[v][all_tr[v].entry >= C.SCORED_FROM].reset_index(drop=True)
        res["variants"][v]["random_days"] = random_days(sc, prim, notable, v1, rate)
    # sensitivities on variant 1 (and 4), scored years
    sens = {}
    base_el = specs[1]["eligible"]
    for name, kw, el in [("limit_30", dict(limit=30), base_el), ("limit_365", dict(limit=365), base_el),
                         ("costs_x2", dict(cost=2.0), base_el), ("stopped_at_zero", dict(stop_zero=True), base_el),
                         ("notable_50m", {}, sp >= 5e7), ("notable_500m", {}, sp >= 5e8)]:
        tr = C.add_tbills(C.simulate(prim, el, glitch, exit_ok, **kw), rate)
        sens[name] = stats(tr[tr.entry >= C.SCORED_FROM], boot=False)
    sc1 = v1[v1.entry >= C.SCORED_FROM]
    sens["one_source_dropped"] = stats(sc1[~sc1.one_source], boot=False)
    htr, flagged = hourly_version(coins, sp, rate)
    sens["hourly_binance"] = {**stats(htr, boot=False), "usdt_price_missing_share_set_to_1": flagged}
    res["sensitivities"] = sens
    res["trades"]["hourly"] = [{"symbol": t.symbol, "entry_hour": str(t.entry_hour), "p_in": t.p_in, "p_out": t.p_out,
                                "hours": int(t.hours), "reason": t.reason, "ret": t.ret} for _, t in htr.iterrows()]
    # the event table: every variant-1 event (fit and scored), with the lows, recovery and the other variants
    table = []
    for _, t in v1.iterrows():
        p = prim[t.coin]
        win = p.loc[t.entry:t.entry + pd.Timedelta(days=90)]
        after = p.loc[t.entry + pd.Timedelta(days=1):]
        okd = exit_ok[t.coin].loc[after.index]
        rec = after[(after >= C.EXIT) & okd]
        row = {"symbol": t.symbol, "name": coins.name[t.coin], "mech": t.mech, "entry": str(t.entry.date()),
               "period": "fit" if t.entry < C.SCORED_FROM else "scored",
               "supply_m": float(sp.at[t.entry, t.coin] / 1e6), "source": src.at[t.entry, t.coin],
               "one_source": t.one_source, "p_in": t.p_in, "low_90d": float(win.min()),
               "low_day": str(win.idxmin().date()),
               "days_to_995": int((rec.index[0] - t.entry).days) if len(rec) else None,
               "v1_ret": t.ret, "v1_days": int(t.days), "v1_reason": t.reason, "v1_excess": t.excess}
        for v in (2, 3, 4, 5):
            m = all_tr[v][(all_tr[v].coin == t.coin) & (all_tr[v].entry >= t.entry) &
                          (all_tr[v].entry <= t.entry + pd.Timedelta(days=int(t.days)))]
            row[f"v{v}_ret"] = float(m.ret.iloc[0]) if len(m) else None
        row["depth"] = depth(t, coins)
        table.append(row)
    res["events"] = table
    # trades of the other variants that no variant-1 event covers
    extra = []
    for v in (2, 3, 4, 5):
        for _, t in all_tr[v].iterrows():
            cov = v1[(v1.coin == t.coin) & (v1.entry <= t.entry) & (v1.exit >= t.entry)]
            if not len(cov):
                extra.append({"variant": v, "symbol": t.symbol, "entry": str(t.entry.date()), "ret": t.ret})
    res["trades_outside_v1"] = extra
    for v, tr in all_tr.items():
        res["trades"][str(v)] = [{"symbol": t.symbol, "entry": str(t.entry.date()), "exit": str(t.exit.date()),
                                  "p_in": t.p_in, "p_out": t.p_out, "days": int(t.days), "reason": t.reason,
                                  "ret": t.ret, "tbill": t.tbill, "excess": t.excess,
                                  "period": "fit" if t.entry < C.SCORED_FROM else "scored"} for _, t in tr.iterrows()]
    # recovery by mechanism (variant-1 events, all years): back at $0.995 within 90 days, and ever
    tb = pd.DataFrame(table)
    mech = {}
    for m, g in tb.groupby("mech"):
        d = g.days_to_995
        mech[m] = {"events": int(len(g)), "back_within_90d": int((d.notna() & (d <= 90)).sum()),
                   "back_ever": int(d.notna().sum()), "median_days_if_back": float(d.dropna().median())
                   if d.notna().any() else None, "mean_v1_ret": float(g.v1_ret.mean()),
                   "worst_v1_ret": float(g.v1_ret.min())}
    res["by_mechanism"] = mech
    # comparisons over the scored years
    comp = {}
    for prod in ("BTC-USD", "SOL-USD"):
        c = C.coinbase_daily(prod)["open"]
        a, b = c.loc[C.SCORED_FROM:].iloc[0], c.loc[:C.END].iloc[-1]
        yrs = (c.loc[:C.END].index[-1] - c.loc[C.SCORED_FROM:].index[0]).days / 365.25
        comp[prod] = {"start": float(a), "end": float(b), "total": float(b / a - 1),
                      "a_year": float((b / a) ** (1 / yrs) - 1), "2000_becomes": float(C.STAKE * b / a)}
    r = rate.loc[C.SCORED_FROM:C.END]
    comp["tbills_a_year_avg"] = float(r.mean() * 365)
    comp["tbills_2000_becomes"] = float(C.STAKE * np.exp(np.log1p(r).sum()))
    ylds = []
    for f in sorted(os.listdir(os.path.join(C.ROOT, "yields"))):
        if f.startswith("chart-"):
            d = pd.DataFrame(json.load(open(os.path.join(C.ROOT, "yields", f)))["data"])
            if len(d):
                d["timestamp"] = pd.to_datetime(d.timestamp).dt.tz_localize(None).dt.normalize()
                d = d.set_index("timestamp").loc[C.SCORED_FROM:C.END]
                ylds.append({"pool": f, "days": int(len(d)), "first": str(d.index.min().date()) if len(d) else None,
                             "mean_apy_pct": float(d.apy.mean()) if len(d) else None,
                             "mean_tvl_usd_m": float(d.tvlUsd.mean() / 1e6) if len(d) else None})
    comp["aave_usdc"] = ylds
    res["comparisons"] = comp
    json.dump(res, open(os.path.join(C.HERE, "results.json"), "w"), indent=1, default=str)
    for v in specs:
        s = res["variants"][v]
        print(v, s["label"], {k: s.get(k) for k in ["events", "episodes", "mean_net", "mean_excess", "p_mean_excess",
                                                     "per_dollar_year", "verdict"]})


if __name__ == "__main__":
    main()
