"""Stage 1 (research only): the curve side of the late-curve rule on every discovery day, cached.
For each watched coin (standard curve, seen by the scanner): the first curve trade at 99%+ of G from seen_ts within
seen_ts + 2 h, the fill 2 s later, and the curve trades after the fill (for the stop)."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import qlab  # noqa: E402

WAIT_S = 7200.0
TRIG_X = 0.99


def entries(day, c=None):
    co = qlab.day_coins(day)
    w = co[co["standard"] & co["seen_ts"].notna()]
    tr = qlab.curve(day, list(w["mint"]), c=c)
    by = {m: g for m, g in tr.groupby("mint")}
    rows = []
    for r in w.itertuples():
        t = by.get(r.mint)
        base = {"mint": r.mint, "day": day, "seen_ts": r.seen_ts, "seen_x": r.seen_px / qlab.G, "t60": r.t60,
                "t85": r.t85, "g": r.g, "created": r.created, "has_curve": t is not None}
        if t is None:
            rows.append(base)
            continue
        ts, px = t["ts"].to_numpy(float), t["px"].to_numpy(float)
        x = px / qlab.G
        win = (ts >= r.seen_ts) & (ts <= r.seen_ts + WAIT_S) & (x >= TRIG_X)
        px_seen = qlab.price_at(ts, px, r.seen_ts)
        base["x_at_seen"] = None if px_seen is None else px_seen / qlab.G
        base["curve_end"] = ts[-1]
        if not win.any():
            rows.append(base)
            continue
        i = int(np.argmax(win))
        trig = ts[i]
        g = None if r.g != r.g else float(r.g)
        fill = qlab.fill_curve(ts, px, trig, g)
        base.update({"trig_ts": trig, "trig_x": x[i], "trig_ord": int(t["ord"].iloc[i]), "fill_px": fill})
        rows.append(base)
    return pd.DataFrame(rows)


if __name__ == "__main__":
    c = qlab.con()
    out = []
    for d in qlab.days():
        e = entries(d, c)
        out.append(e)
        print(d, len(e), int(e["fill_px"].notna().sum()) if "fill_px" in e else 0, flush=True)
    pd.concat(out).to_parquet(HERE / "cache" / "entries.parquet", index=False)
