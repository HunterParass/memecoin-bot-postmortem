"""Source cross-checks (PLAN.md section 2): prices only, never a strategy result.

  python -I crosscheck.py --finnhub DL1 --dukascopy DL2 --maxim QQQ_1m.parquet --out crosscheck.json

(1) Finnhub QQQ vs Hugging Face Maxim37 QQQ (2014-01 - 2024-01; adjusted, so moves in % from each source's own
9:30 open); (2) Finnhub vs Dukascopy bid (SPY, QQQ) on the days both have, in levels (bps).
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build  # noqa: E402


def points(m: dict, days: list[str]) -> pd.DataFrame:
    keep = build.keep_mask(m)
    O, H, L, C = m["O"], m["H"], m["L"], m["C"]
    last = np.array([r[np.isfinite(r)][-1] if np.isfinite(r).any() else np.nan for r in C])
    df = pd.DataFrame({"date": days, "o": O[:, 0], "h5": np.nanmax(H[:, :5], 1), "l5": np.nanmin(L[:, :5], 1),
                       "c5": C[:, 4], "E": O[:, 5], "close": last, "keep": keep})
    return df[df["keep"]].set_index("date")


def q(x):
    x = np.asarray(x, dtype=float)
    x = x[np.isfinite(x)]
    a = np.abs(x)
    return {"n": int(len(a)), "median": float(np.median(a)), "p95": float(np.quantile(a, 0.95)),
            "max": float(a.max()), "signed_median": float(np.median(x))} if len(a) else {"n": 0}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--finnhub", required=True)
    ap.add_argument("--dukascopy", required=True)
    ap.add_argument("--maxim", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    res = {}
    fh = {"SPY": build.load_finnhub(Path(a.finnhub), ["SPY"]),
          "QQQ": build.load_finnhub(Path(a.finnhub), ["QQQQ", "QQQ"])}

    # (1) Maxim37 QQQ, New York local time, dividend-adjusted
    mx = pd.read_parquet(a.maxim)
    ts = pd.to_datetime(mx["Timestamp"])
    mx = pd.DataFrame({"date": ts.dt.strftime("%Y-%m-%d"), "idx": (ts.dt.hour * 60 + ts.dt.minute - 570).to_numpy(),
                       "open": mx["Open"], "high": mx["High"], "low": mx["Low"], "close": mx["Close"],
                       "volume": mx["Volume"]})
    days = sorted(set(mx["date"]) & set(fh["QQQ"]["date"]))
    pa = points(build.to_matrix(fh["QQQ"], days), days)
    pb = points(build.to_matrix(mx, days), days)
    j = pa.join(pb, lsuffix="_f", rsuffix="_m", how="inner")
    r = {"days": len(j)}
    for k in ("h5", "l5", "c5", "E", "close"):
        r[k + "_move_diff_bps"] = q((j[k + "_f"] / j["o_f"] - j[k + "_m"] / j["o_m"]) * 1e4)
    sf = np.sign(np.round(j["c5_f"], 2) - np.round(j["o_f"], 2))
    sm = np.sign(j["c5_m"] - j["o_m"])
    ok = (sf != 0) & (sm != 0)
    r["first_candle_sign_agree"] = float((sf[ok] == sm[ok]).mean())
    r["days_sign_disagree"] = int((sf[ok] != sm[ok]).sum())
    res["finnhub_vs_maxim37_QQQ"] = r

    # (2) Dukascopy bid vs Finnhub, levels
    for inst, sym in (("SPY", "SPYUSUSD"), ("QQQ", "QQQUSUSD")):
        dk = build.load_dukascopy(Path(a.dukascopy), sym)
        days = sorted(set(dk["date"]) & set(fh[inst]["date"]))
        pa = points(build.to_matrix(fh[inst], days), days)
        pb = points(build.to_matrix(dk, days), days)
        j = pa.join(pb, lsuffix="_f", rsuffix="_d", how="inner")
        r = {"days": len(j), "first": j.index.min(), "last": j.index.max()}
        for k in ("o", "h5", "l5", "c5", "E", "close"):
            r[k + "_level_diff_bps"] = q((j[k + "_d"] / j[k + "_f"] - 1) * 1e4)
        sf = np.sign(np.round(j["c5_f"], 2) - np.round(j["o_f"], 2))
        sd = np.sign(np.round(j["c5_d"], 2) - np.round(j["o_d"], 2))
        ok = (sf != 0) & (sd != 0)
        r["first_candle_sign_agree"] = float((sf[ok] == sd[ok]).mean())
        r["accept_tail"] = bool(r["first_candle_sign_agree"] >= 0.95 and r["E_level_diff_bps"]["median"] <= 2)
        res["finnhub_vs_dukascopy_" + inst] = r
    Path(a.out).write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
