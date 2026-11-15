"""replicator: the raw curve and pool trades behind the big disagreements (printed for RESULTS.md section 2)."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import qlab  # noqa: E402

pd.set_option("display.width", 250)
pd.set_option("display.max_columns", 30)
pd.set_option("display.max_rows", 400)
G = qlab.G


def coin(day, mint):
    co = qlab.day_coins(day)
    return co[co["mint"] == mint].iloc[0]


def curve_around(day, mint, t0, t1):
    tr = qlab.curve(day, [mint])
    tr = tr[(tr.ts >= t0) & (tr.ts <= t1)]
    return tr.assign(x=tr.px / G)[["ts", "slot", "tx_index", "x", "sol", "is_buy"]]


def pool_summary(mint, g, fill):
    p = pd.read_parquet(HERE / "cache" / "pools.parquet", filters=[("mint", "==", mint)])
    p = p.sort_values(["ts", "slot", "tx_index"])
    p["dt"] = p.ts - g
    p["x_fill"] = p.px / fill
    return p


if __name__ == "__main__":
    which = sys.argv[1]
    if which == "late":     # pool data that starts late: strat-pool's late take-profit, my agent sale after 306 s
        for day, m in [("2026-09-03", "Fa4xG765c2TsCCaMvBNa6eqM8Av3r3zY9CD3AVuYpump"),
                       ("2026-09-03", "74it738ZJJ5Lfthf5Rb5nzdr1263xx5Lhc13Z5oUpump"),
                       ("2026-09-03", "8b4sBUgf1cmtuRsRJ27KkEmXERNLizHWC79XgWNZpump")]:
            r = coin(day, m)
            tr = qlab.curve(day, [m])
            ts, px = tr.ts.to_numpy(float), tr.px.to_numpy(float)
            win = (ts >= r.seen_ts) & (px >= 0.99 * G)
            trig = ts[np.argmax(win)]
            fill = qlab.fill_curve(ts, px, trig, r.g)
            p = pool_summary(m, r.g, fill)
            print(m, day, "fill x", round(fill / G, 4), "pool swaps", len(p), "first at g+%.1f" % p.dt.iloc[0],
                  "swaps before g+308:", int((p.dt <= 308).sum()))
            hit = p[p.x_fill >= 1.7]
            print("   first swap at 1.7x the fill: g+%.1f" % hit.dt.iloc[0] if len(hit) else "   none at 1.7x")
            print(p[["dt", "is_buy", "sol", "x_fill", "wallet"]].head(8).to_string())
    elif which == "stop":   # 82o6J: the stop trade, then the curve completes within 2 s
        day, m = "2026-08-11", "82o6JWZNJeTXwnH4MxkHEzxRj9ovquiZX6PGD4cFpump"
        r = coin(day, m)
        tr = qlab.curve(day, [m])
        ts, px = tr.ts.to_numpy(float), tr.px.to_numpy(float)
        trig = ts[np.argmax((ts >= r.seen_ts) & (px >= 0.99 * G))]
        fill = qlab.fill_curve(ts, px, trig, r.g)
        print("seen", r.seen_ts, "trig", trig, "g", r.g, "fill x", fill / G)
        print(curve_around(day, m, trig - 2, r.g).assign(x_fill=lambda d: d.x * G / fill).to_string())
        p = pool_summary(m, r.g, fill)
        print(p[["dt", "is_buy", "sol", "x_fill"]].head(6).to_string())
        hit = p[p.x_fill >= 1.7]
        print("first pool swap at 1.7x the fill: g+%.1f" % hit.dt.iloc[0])
    elif which == "repeat":
        c = qlab.coins()
        m = "B5yQS3a4YS1JtzgL1dUPvraXAaeHURxMf6iAbaUapump"
        x = c[c.mint == m][["day", "t60", "created", "seen_ts", "seen_px", "t85", "g", "look"]]
        print(x.assign(age_h=(x.seen_ts - x.created) / 3600, seen_x=x.seen_px / G).to_string())
        m = "ou14rSwTWSwQKRRECMSps5Xc2tkdXxRQ9gym6TDpump"
        x = c[c.mint == m][["day", "t60", "created", "seen_ts", "t85", "g"]]
        print(x.assign(seen_minus_t60=x.seen_ts - x.t60).to_string())
    elif which == "deadline":
        for day, m in [("2026-08-20", "7fq6czqkXdXWse2444meqUpxVm41NvcX8cSdfWzXpump"),
                       ("2026-09-13", "GEaPJ5FY3zY9y9SK6fEeL6X8bNGdvCTT1fnB51xQpump")]:
            r = coin(day, m)
            tr = qlab.curve(day, [m])
            ts, px = tr.ts.to_numpy(float), tr.px.to_numpy(float)
            trig = ts[np.argmax((ts >= r.seen_ts) & (px >= 0.99 * G))]
            fill = qlab.fill_curve(ts, px, trig, r.g)
            p = pool_summary(m, r.g, fill)
            ws = p.groupby("wallet").agg(n=("sol", "size"), nb=("is_buy", "sum"), sol=("sol", "sum"))
            ag = ws[(ws.n == ws.nb) & ws.sol.between(12, 25) & (ws.n >= 10)].index
            a = p[p.wallet.isin(ag)]
            print(m, day, "agent buys at g+", a.dt.round(1).tolist()[-10:])
            print(p[(p.dt >= 280) & (p.dt <= 330)][["dt", "is_buy", "sol", "x_fill"]].assign(
                agent=lambda d: p.loc[d.index, "wallet"].isin(ag)).to_string())
    elif which == "agentid":
        for day, m in [("2026-08-26", "ADkm9aZwuhy7dxZJaHaFbxUjvCcazwSanXKhfdQypump"),
                       ("2026-08-18", "21evp1ZzcbYzk1ESzH78cghjbfr4PgkCyCcF5pQ4pump"),
                       ("2026-08-31", "97VSawsBYdEos5pj8HXbJLuFfpGA5PkMfxzZ91M4pump")]:
            r = coin(day, m)
            p = pool_summary(m, r.g, 1.0)
            st = []
            for w, d in p.groupby("wallet"):
                if len(d) >= 10 and d.is_buy.all():
                    st.append({"wallet": w[:8], "n": len(d), "sol": round(d.sol.sum(), 4),
                               "med_sol": round(d.sol.median(), 3), "gap": round(float(np.median(np.diff(d.ts))), 2),
                               "first": round(d.dt.iloc[0], 1), "last": round(d.dt.iloc[-1], 1),
                               "buys_294_306": d.dt[(d.dt >= 294) & (d.dt <= 306)].round(1).tolist()})
            print(m, day)
            print(pd.DataFrame(st).sort_values("n", ascending=False).head(4).to_string())
