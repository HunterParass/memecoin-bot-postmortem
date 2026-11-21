"""The look's universe (round 1's R3.3, on all 48 days): every daytime coin the bot's 5-s look bought that passes the
scanner's checks (not past 97%, not 15%+ under its high, a standard curve, creator fee <= 1%, <= 12 h old, first
judged that day), eligible or not. The eligible set is the shadow book's buys, and the book drops a coin whose
1-minute candle entry never fired or that graduated "before the candle after its close" (the race cut): both are
decided AFTER the look, so an entry-timing study on the eligible set alone has a universe chosen with the future.

This loads those coins (curve + pool, my loader's layout) and re-runs the fixed waits on the eligible part and on
the whole look universe."""

from __future__ import annotations

import pickle
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import xa_bar as B  # noqa: E402
import xa_entry as E  # noqa: E402
import xa_load as L  # noqa: E402

lab = L.lab
V = 1


def universe():
    import pandas as pd

    f = L.CACHE / f"lookuni_v{V}.parquet"
    if f.exists():
        return pd.read_parquet(f)
    df = lab.coins("all")
    df["look_ts"] = pd.to_numeric(df["look_ts"], errors="coerce")
    lk = df[(df["look"] == "bought") & df["look_ts"].notna()].copy()
    lk["hour"] = ((lk["look_ts"] // 3600) % 24).astype(int)
    first_day = df[df["seen_ts"].notna() & df["standard"]].groupby("mint")["day"].min()
    G = lab.G
    lk["skip"] = ((lk["seen_px"] > 0.97 * G) | ((1 - lk["seen_px"] / lk["seen_high"]) > 0.15) | ~lk["standard"]
                  | (lk["cfee60"].fillna(0) > 100) | ((lk["seen_ts"] - lk["created"].fillna(lk["t60"])) > 12 * 3600)
                  | (lk["mint"].map(first_day) < lk["day"]))
    el = set(df.loc[df["eligible"], "mint"])
    lk["elig"] = lk["mint"].isin(el)
    lk = lk.sort_values("t60").drop_duplicates("mint")
    print("look-bought", len(lk), "eligible among them", lk["elig"].sum(), "| eligible's look hours",
          sorted(lk.loc[lk["elig"], "hour"].unique()))
    u = lk[(lk["hour"] >= 6) & ~lk["skip"]].copy()
    out = u[["mint", "day", "t60", "t85", "g", "seen_ts", "look_ts", "elig"]].copy()
    out.to_parquet(f, index=False)
    return out


def coins(u):
    out = []
    for d, sub in u.groupby("day"):
        f = L.CACHE / f"lookuni_{d}_v{V + 1}.pkl"
        if f.exists():
            out += pickle.loads(f.read_bytes())
            continue
        c = lab.con()
        cv = lab.curve(d, list(sub["mint"]), c)
        cvg = {m: g for m, g in cv.groupby("mint")}
        mg = {r.mint: float(r.g) for r in sub.itertuples() if not L.nan(r.g)}
        pg = L.pool_swaps(c, mg)
        day = []
        for r in sub.itertuples():
            cc = cvg.get(r.mint)
            x = {"mint": r.mint, "day": d, "g": None if L.nan(r.g) else float(r.g),
                 "t85": None if L.nan(r.t85) else float(r.t85), "look_ts": float(r.look_ts), "elig": bool(r.elig)}
            x["cts"] = cc["ts"].to_numpy(float) if cc is not None else np.zeros(0)
            x["cpx"] = cc["px"].to_numpy(float) if cc is not None else np.zeros(0)
            x["csol"] = cc["sol"].to_numpy(float) if cc is not None else np.zeros(0)
            x["cbuy"] = cc["is_buy"].to_numpy(bool) if cc is not None else np.zeros(0, bool)
            p = pg.get(r.mint)
            if p is not None and len(p):
                x["pts"], x["ppx"] = p["ts"].to_numpy(float), (p["sol"] / p["tok"]).to_numpy(float)
                x["psol"], x["pbuy"] = p["sol"].to_numpy(float), p["is_buy"].fillna(False).to_numpy(bool)
                x["pwal"] = p["wallet"].astype(str).to_numpy()
            else:
                x["pts"] = x["ppx"] = x["psol"] = np.zeros(0)
                x["pbuy"], x["pwal"] = np.zeros(0, bool), np.zeros(0, str)
            day.append(x)
        f.write_bytes(pickle.dumps(day))
        out += day
    return out


def main(js=(1, 2, 4, 6, 8, 12, 24)):
    u = universe()
    cs = coins(u)
    print("look universe (daytime, passes the checks):", len(cs), "coins; eligible", sum(c["elig"] for c in cs))
    res = {}
    for c in cs:
        r0 = E.ret_after(c, c["look_ts"])
        if not isinstance(r0, float):
            continue
        res[c["mint"]] = (c, r0, {j: E.ret_after(c, c["look_ts"] + 5.0 * j) for j in js})
    for name, keep in (("eligible only", lambda c: c["elig"]), ("not eligible", lambda c: not c["elig"]),
                       ("the whole look universe", lambda c: True)):
        sel = {m: v for m, v in res.items() if keep(v[0])}
        ref = [{"mint": m, "day": v[0]["day"], "ret": v[1]} for m, v in sel.items()]
        oos = [x for x in ref if B.week_of(x["day"]) in B.FOLDS]
        print(f"\n## {name}: {len(sel)} coins priced at the look; OOS mean at the look "
              f"{np.mean([x['ret'] for x in oos]):+.2f}")
        for j in js:
            cand = [{"mint": m, "day": v[0]["day"], "ret": 0.0 if v[2][j] == "missed" else v[2][j]}
                    for m, v in sel.items() if v[2][j] is not None]
            p = B.paired(cand, ref)
            nm = sum(1 for m, v in sel.items() if v[2][j] == "missed" and B.week_of(v[0]["day"]) in B.FOLDS)
            print(f"  wait {5 * j:>3} s: gain {p['gain']:+.2f} (90% {p['lo']:+.2f} to {p['hi']:+.2f}), folds up "
                  f"{p['folds_up']}/8, w/o top1% {p['wo_top1_cand']:+.2f}, missed {nm} of {p['n']}")


if __name__ == "__main__":
    main()
