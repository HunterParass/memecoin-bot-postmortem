"""Freeze the event list (PLAN sections 1-5): every entry of every variant, with no exit, low or return written.
Also writes windows.json, the hourly downloads (Coinbase, Kraken, Curve) for cross-checks and depth.
Usage: python -I events.py      -> events_frozen.csv, windows.json
"""
import json
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402


def variants(coins, notable, top3, fiat):
    fiat_mask = pd.DataFrame({c: fiat[c] for c in notable.columns}, index=notable.index)
    return {
        1: dict(eligible=notable, entry=C.ENTRY, hold=None, label="all coins, < $0.98"),
        2: dict(eligible=notable & fiat_mask, entry=C.ENTRY, hold=None, label="fiat-backed only, < $0.98"),
        3: dict(eligible=notable & top3, entry=C.ENTRY, hold=None, label="top 3 by supply, < $0.98"),
        4: dict(eligible=notable, entry=C.ENTRY_DEEP, hold=None, label="all coins, < $0.95"),
        5: dict(eligible=notable, entry=C.ENTRY, hold=C.HOLD5, label="buy every panic, hold 30 days"),
    }


def setup():
    coins, prim, src, sec = C.build_panel()
    sp = C.supply_panel(coins)
    notable, top3, fiat, glitch, exit_ok = C.masks(coins, prim, sec, sp)
    return coins, prim, src, sec, sp, notable, top3, fiat, glitch, exit_ok


def main():
    coins, prim, src, sec, sp, notable, top3, fiat, glitch, exit_ok = setup()
    rows = []
    for v, spec in variants(coins, notable, top3, fiat).items():
        tr = C.simulate(prim, spec["eligible"], glitch, exit_ok, entry=spec["entry"], hold=spec["hold"])
        for _, t in tr.iterrows():
            d = t.entry
            rows.append({"variant": v, "coin": t.coin, "symbol": coins.symbol[t.coin], "name": coins.name[t.coin],
                         "mech": coins.mech[t.coin], "entry": d.date(),
                         "supply_tokens_m": round(sp.at[d, t.coin] / 1e6),
                         "period": "fit" if d < C.SCORED_FROM else "scored", "source": src.at[d, t.coin],
                         "one_source": bool(pd.isna(sec.at[d, t.coin]))})
    ev = pd.DataFrame(rows)
    ev["episode"] = -1
    for (v, per), g in ev.groupby(["variant", "period"]):
        ev.loc[g.index, "episode"] = C.episodes(pd.to_datetime(g.entry))
    ev = ev.sort_values(["variant", "entry", "symbol"])
    ev.to_csv(os.path.join(C.HERE, "events_frozen.csv"), index=False)
    # glitch-skipped trigger days, for the record (dates only)
    skipped = []
    for cid in prim.columns:
        m = (prim[cid] < C.ENTRY) & glitch[cid] & notable[cid]
        for d in prim.index[m]:
            skipped.append({"coin": cid, "symbol": coins.symbol[cid], "day": str(d.date())})
    json.dump(skipped, open(os.path.join(C.HERE, "glitch_skipped.json"), "w"), indent=0)
    # hourly windows for cross-checks and depth: every variant-1 event with a Coinbase product, the two big events
    jobs = []
    v1 = ev[ev.variant == 1]
    for _, e in v1.iterrows():
        d = pd.Timestamp(e.entry)
        if e.coin in C.COINBASE_MAP:
            prod = C.COINBASE_MAP[e.coin]
            jobs.append({"source": "coinbase", "product": prod, "file": f"cb-{prod}-{d:%Y%m%d}.json",
                         "start": str(d - pd.Timedelta(days=3)), "end": str(d + pd.Timedelta(days=11))})
    jobs += [
        {"source": "coinbase", "product": "UST-USD", "file": "big-cb-UST-USD.json", "start": "2022-05-05",
         "end": "2022-05-21"},
        {"source": "coinbase", "product": "USDT-USD", "file": "big-cb-USDT-USD-2022.json", "start": "2022-05-05",
         "end": "2022-05-21"},
        {"source": "coinbase", "product": "USDT-USD", "file": "big-cb-USDT-USD-2023.json", "start": "2023-03-08",
         "end": "2023-03-16"},
        {"source": "coinbase", "product": "DAI-USD", "file": "big-cb-DAI-USD-2023.json", "start": "2023-03-08",
         "end": "2023-03-16"},
        {"source": "kraken", "product": "USDCUSD", "file": "big-kr-USDCUSD-2023.json", "start": "2023-03-09",
         "end": "2023-03-15"},
        {"source": "kraken", "product": "USTUSD", "file": "big-kr-USTUSD-2022.json", "start": "2022-05-07",
         "end": "2022-05-08"},
    ]
    curve = "https://prices.curve.finance/v1/ohlc/ethereum/{pool}?main_token={a}&reference_token={b}" \
            "&agg_number=1&agg_units=hour&start={s}&end={e}"
    tok = {"USDC": "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48", "USDT": "0xdAC17F958D2ee523a2206206994597C13D831ec7",
           "DAI": "0x6B175474E89094C44Da98b954EedeAC495271d0F", "UST": "0xa693B19d2931d498c5B318dF961919BB4aee87a5",
           "3CRV": "0x6c3F90f043a72FA612cbac8115EE7e52BDe6E490"}
    three, ustw = "0xbEbc44782C7dB0a1A60Cb6fe97d0b483032FF1C7", "0xCEAF7747579696A2F0bb206a14210e3c9e6fB269"
    s23, e23 = int(pd.Timestamp("2023-03-08").timestamp()), int(pd.Timestamp("2023-03-16").timestamp())
    s22, e22 = int(pd.Timestamp("2022-05-05").timestamp()), int(pd.Timestamp("2022-05-21").timestamp())
    for a, b, pool, s, e, f in [("USDC", "USDT", three, s23, e23, "big-curve-USDC-USDT-2023.json"),
                                ("DAI", "USDT", three, s23, e23, "big-curve-DAI-USDT-2023.json"),
                                ("USDT", "USDC", three, s22, e22, "big-curve-USDT-USDC-2022.json"),
                                ("UST", "3CRV", ustw, s22, e22, "big-curve-UST-3CRV-2022.json")]:
        jobs.append({"source": "curve", "file": f, "start": "2000-01-01", "end": "2000-01-02",
                     "url": curve.format(pool=pool, a=tok[a], b=tok[b], s=s, e=e)})
    json.dump(jobs, open(os.path.join(C.HERE, "windows.json"), "w"), indent=0)
    summ = ev.groupby(["variant", "period"]).agg(events=("coin", "size"), episodes=("episode", "nunique"),
                                                  one_source=("one_source", "sum"))
    print(summ.to_string())
    print(f"glitch-skipped trigger days: {len(skipped)}; windows: {len(jobs)}")


if __name__ == "__main__":
    main()
