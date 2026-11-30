"""Exploratory looks written AFTER the scored run (no verdicts; they cannot change the frozen result).
(a) likely bad prints: entries whose price is more than 10% below both the day before and the day after (a one-day
    dip in DefiLlama's single source); the scored stats without them; (b) the brief's own fiat list; (c) only coins
    with at least 1 billion tokens; (d) wins against losses; (e) the volume on Binance on the entry day.
Usage: python -I extra.py   -> extra.json
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402
import events as E  # noqa: E402
import score as S  # noqa: E402

BRIEF_FIAT = {"USDC", "USDT", "BUSD", "TUSD", "USDP", "PYUSD", "FDUSD"}


def main():
    coins, prim, src, sec, sp, notable, top3, fiat, glitch, exit_ok = E.setup()
    rate = C.irx_daily_rate()
    specs = E.variants(coins, notable, top3, fiat)
    out = {"note": "exploratory, written after the scored run; no verdicts"}
    pf = prim.ffill(limit=3)
    for v in (1, 4, 5):
        spec = specs[v]
        tr = C.add_tbills(C.simulate(prim, spec["eligible"], glitch, exit_ok, entry=spec["entry"], hold=spec["hold"]),
                          rate)
        tr["symbol"] = [coins.symbol[c] for c in tr.coin]
        sc = tr[tr.entry >= C.SCORED_FROM].reset_index(drop=True)
        prev = np.array([pf.at[d - pd.Timedelta(days=1), c] for c, d in zip(sc.coin, sc.entry)])
        nxt = np.array([prim[c].loc[d + pd.Timedelta(days=1):].dropna().iloc[0] if
                        prim[c].loc[d + pd.Timedelta(days=1):].notna().any() else np.nan
                        for c, d in zip(sc.coin, sc.entry)])
        flag = (sc.p_in < 0.9 * prev) & (sc.p_in < 0.9 * nxt)
        o = {"flagged_bad_prints": [f"{s} {d.date()} bought at {p:.3f} (day before {a:.3f}, after {b:.3f}): "
                                    f"{100 * r:+.0f}%" for s, d, p, a, b, r, f in
                                    zip(sc.symbol, sc.entry, sc.p_in, prev, nxt, sc.ret, flag) if f],
             "without_flagged": S.stats(sc[~flag].reset_index(drop=True))}
        big = np.array([sp.at[d, c] >= 1e9 for c, d in zip(sc.coin, sc.entry)])
        o["only_1bn_tokens"] = S.stats(sc[big].reset_index(drop=True), boot=False)
        o["only_1bn_tokens_list"] = [f"{s} {d.date()}: {100 * r:+.1f}%" for s, d, r in
                                     zip(sc.symbol[big], sc.entry[big], sc.ret[big])]
        bf = sc.symbol.isin(BRIEF_FIAT)
        o["brief_fiat_list"] = [f"{s} {d.date()}: {100 * r:+.1f}%" for s, d, r in
                                zip(sc.symbol[bf], sc.entry[bf], sc.ret[bf])]
        clean = sc[~flag]
        wins, losses = clean.ret[clean.ret > 0], clean.ret[clean.ret <= 0]
        o["wins_losses_without_flagged"] = {
            "wins": int(len(wins)), "median_win": float(wins.median()), "mean_win": float(wins.mean()),
            "losses": int(len(losses)), "mean_loss": float(losses.mean()) if len(losses) else None,
            "big_losses_below_minus_50pct": int((losses < -0.5).sum()),
            "median_wins_erased_by_one_mean_loss": float(-losses.mean() / wins.median()) if len(losses) else None}
        out[f"variant_{v}"] = o
    # (e) Binance volume on the entry day (the day the daily rule buys), variant-1 events with a Binance pair
    v1 = C.simulate(prim, specs[1]["eligible"], glitch, exit_ok)
    vol = []
    for _, t in v1.iterrows():
        syms = C.BINANCE_MAP.get(t.coin, []) + C.BINANCE_EXTRA.get(t.coin, [])
        h = [C.binance_hourly(s).loc[t.entry:t.entry + pd.Timedelta(hours=23)] for s in syms]
        h = [x for x in h if len(x)]
        if h:
            q = float(pd.concat(h).qvol.sum())
            vol.append({"symbol": coins.symbol[t.coin], "entry": str(t.entry.date()), "binance_usd_that_day": q,
                        "tickets_of_2000": q / C.STAKE})
    out["entry_day_binance_volume"] = vol
    # USDN after mid-2022 (why no later event): days at or above $0.995 and the lowest price, with supply
    u = prim["12"].loc["2022-07-01":]
    out["usdn_after_jul_2022"] = {"days_at_995": int((u >= C.EXIT).sum()), "last_day_at_995":
                                  str(u[u >= C.EXIT].index.max().date()) if (u >= C.EXIT).any() else None,
                                  "lowest": float(u.min())}
    json.dump(out, open(os.path.join(C.HERE, "extra.json"), "w"), indent=1, default=str)
    print(json.dumps(out, indent=1, default=str)[:6000])


if __name__ == "__main__":
    main()
