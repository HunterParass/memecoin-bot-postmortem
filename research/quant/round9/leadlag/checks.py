"""Data checks before any return (PLAN.md section 1): minutes with a bar and with a trade, big open-vs-previous-close
jumps, how often universe altcoins trade in a 1-minute signal minute and the next, and spot-vs-perp gaps. Prints no
return of any rule. Writes checks.json.

Usage: python -I checks.py fit | scored
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
import engine as E  # noqa: E402
from common import HERE, raw_dir  # noqa: E402
from fetch import FIT_MONTHS, PERP_MONTHS, SCORED_MONTHS  # noqa: E402


def month_checks(kind, month, sym):
    p = raw_dir(f"min1_{kind}") / sym / f"{month}.npz"
    if not p.exists():
        return None
    z = np.load(p)
    o, c, q = z["open"], z["close"], z["qv"]
    have = np.isfinite(c)
    first = int(np.argmax(have)) if have.any() else len(c)
    span = len(c) - first
    prev = E.ffill(c)
    jump = np.abs(o[1:] / prev[:-1] - 1) > 0.05
    return {"bars": int(have.sum()), "span": span, "traded": int((have & (q > 0)).sum()),
            "jumps_5pct": int(np.nansum(jump))}


def run_perp():
    """Perp months: how many symbol-months exist, and closes more than 1% away from spot (1000-unit contracts are
    put back on the spot scale by the nearest power of ten)."""
    out_f = HERE / "checks.json"
    out = json.loads(out_f.read_text()) if out_f.exists() else {}
    gaps, n, have, want = 0, 0, 0, 0
    for mo in PERP_MONTHS:
        for sym in ["BTCUSDT"] + [r["base"] + "USDT" for r in E.universe_rows(mo)]:
            want += 1
            ps = raw_dir("min1_perp") / sym / f"{mo}.npz"
            ss = raw_dir("min1_spot") / sym / f"{mo}.npz"
            if ps.exists():
                have += 1
            if ps.exists() and ss.exists():
                a, b = np.load(ps)["close"], np.load(ss)["close"]
                ok = np.isfinite(a) & np.isfinite(b)
                if ok.sum() == 0:
                    continue
                scale = 10.0 ** np.round(np.log10(np.median(a[ok] / b[ok])))
                gaps += int((np.abs(a[ok] / scale / b[ok] - 1) > 0.01).sum())
                n += int(ok.sum())
    res = {"perp_symbol_months": have, "wanted": want,
           "perp_vs_spot_close_gaps_over_1pct": {"count": gaps, "minutes": n}}
    out["perp"] = res
    out_f.write_text(json.dumps(out, indent=1))
    print(json.dumps(res, indent=1))


def run(period):
    if period == "perp":
        return run_perp()
    months = FIT_MONTHS if period == "fit" else SCORED_MONTHS
    out_f = HERE / "checks.json"
    out = json.loads(out_f.read_text()) if out_f.exists() else {}
    agg = {}
    sig_share = []
    missing = []
    for mo in months:
        rows = E.universe_rows(mo)
        for sym in ["BTCUSDT"] + [r["base"] + "USDT" for r in rows]:
            r = month_checks("spot", mo, sym)
            if r is None:
                missing.append(f"{sym[:-4]} {mo}")
                continue
            a = agg.setdefault(sym, {"months": 0, "bars": 0, "span": 0, "traded": 0, "jumps_5pct": 0})
            a["months"] += 1
            for k in ("bars", "span", "traded", "jumps_5pct"):
                a[k] += r[k]
        m = E.load_month(mo, "spot")
        sig, R = E.signals(m["btc"], 1, 0.003)
        sig = sig[sig < m["n"] - 2]
        if len(sig) and len(m["syms"]):
            both = m["tr"][sig] & m["tr"][sig + 1]
            sig_share.append((mo, len(sig), float(both.mean())))
    tot = {k: sum(a[k] for a in agg.values()) for k in ("bars", "span", "traded", "jumps_5pct")}
    worst = sorted(((a["traded"] / max(a["span"], 1), s) for s, a in agg.items() if s != "BTCUSDT"))[:10]
    res = {"symbols": len(agg), "symbol_months": sum(a["months"] for a in agg.values()),
           "missing_symbol_months": missing,
           "share_of_minutes_with_a_bar": tot["bars"] / tot["span"],
           "share_of_minutes_with_a_trade": tot["traded"] / tot["span"],
           "open_vs_prev_close_jumps_over_5pct": tot["jumps_5pct"],
           "btc_traded_share": agg["BTCUSDT"]["traded"] / agg["BTCUSDT"]["span"],
           "least_traded_altcoins": [{"base": s[:-4], "traded_share": round(x, 4)} for x, s in worst],
           "signal_minutes_btc_1min_0.3pct": sum(x[1] for x in sig_share),
           "share_altcoins_trading_in_signal_minute_and_next": float(np.average([x[2] for x in sig_share],
                                                                                weights=[x[1] for x in sig_share]))
           if sig_share else None}
    out[period] = res
    out_f.write_text(json.dumps(out, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    run(sys.argv[1])
