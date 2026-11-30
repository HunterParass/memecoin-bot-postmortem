"""Synthetic check of analyze.py: random-walk prices with a known edge planted in the 'disclosed' stocks."""
import csv
import json
import os
import sys

import numpy as np

sys.path.insert(0, sys.argv[1])
import analyze as A  # noqa: E402

out = sys.argv[2]
os.makedirs(out, exist_ok=True)
rng = np.random.default_rng(1)
T, J = 2600, 400
days = (np.datetime64("2015-01-02").astype(np.int64) + np.arange(T) * 1.4).astype(np.int64)
days = np.unique(days)
T = len(days)
mkt = rng.normal(0.0004, 0.01, T)
idio = rng.normal(0, 0.015, (T, J))
r = mkt[:, None] + idio
r[:, 0] = mkt  # SPY
EDGE = 0.002  # planted: 'picked' stocks gain 0.2% a day over SPY for 21 days after the pick
picks = []
for k in range(1500):
    j = int(rng.integers(1, J // 2))  # only the first half of stocks are ever picked
    e = int(rng.integers(30, T - 300))
    picks.append((j, e))
    r[e:e + 21, j] += EDGE
px = 50 * np.exp(np.cumsum(r, axis=0))
px[:400, 300:320] = np.nan  # late listings
syms = ["SPY"] + [f"S{j:03d}" for j in range(1, J)]
dvol = np.full((T, J), 1e7, dtype=np.float32) * rng.uniform(0.1, 10, J)[None, :].astype(np.float32)
np.savez_compressed(os.path.join(out, "panel.npz"), days=days, symbols=np.array(syms), open=px, dvol=dvol)
json.dump({"data": {"rows": [{"symbol": s, "sector": ["Tech", "Finance"][i % 2]} for i, s in enumerate(syms)]}},
          open(os.path.join(out, "screener.json"), "w"))
with open(os.path.join(out, "signals.csv"), "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["side", "chamber", "member", "symbol", "filing_date", "tx_last", "tx_first", "delay_days", "amount_lo",
                "n_rows", "entry_idx", "insider_idx", "owner", "sector"])
    for k, (j, e) in enumerate(picks):
        fd = str(np.datetime64(int(days[e - 1]), "D"))
        w.writerow(["buy", "House", f"Member {k % 30}", syms[j], fd, fd, fd, 10, 15001, 1, e, e - 5, "self", ""])
    for k in range(500):
        j = int(rng.integers(1, J))
        e = int(rng.integers(30, T - 300))
        fd = str(np.datetime64(int(days[e - 1]), "D"))
        w.writerow(["sale", "House", f"Member {k % 30}", syms[j], fd, fd, fd, 10, 15001, 1, e, e - 5, "self", ""])

d = A.Data(os.path.join(out, "panel.npz"), os.path.join(out, "screener.json"))
S = A.load_signals(os.path.join(out, "signals.csv"), d)
buy = np.where(S["side"] == "buy")[0]
ev = A.event_excess(d, S["j"][buy], S["e"][buy], 21, 0.0, d.T - 1)
expect = np.exp(EDGE * 21) - 1
print("event excess 1m, no cost: mean %.4f (planted ~%.4f)" % (np.nanmean(ev), expect))
ev_c = A.event_excess(d, S["j"][buy], S["e"][buy], 21, 0.001, d.T - 1)
print("cost effect: %.5f (expect ~ -0.002)" % (np.nanmean(ev_c) - np.nanmean(ev)))
ev63 = A.event_excess(d, S["j"][buy], S["e"][buy], 63, 0.0, d.T - 1)
print("event excess 3m: %.4f (planted edge only in first month ~%.4f)" % (np.nanmean(ev63), expect))
nulls, widen = A.draw_null(d, S["j"][buy], S["e"][buy], 21, np.random.default_rng(2))
print("null widening", widen)
r1 = A.stats_block(d, S["j"][buy], S["e"][buy], 21, "full", nulls, "buy", cost=0.0)
print("portfolio mean monthly excess %.4f P %.4f; vs null %.4f P %.4f; events vs null %.4f" % (
    r1["port"]["mean"], r1["port"]["P"], r1["vs_null"]["mean"], r1["vs_null"]["P"], r1["events_vs_null"]["mean"]))
print("events null mean (should be ~0): %.4f" % r1["events_null_mean"])
# portfolio check by hand: open positions ~ 1500 picks * 21 days / T days ~ 12 a day; daily excess ~ EDGE
print("expected monthly excess ~ %.4f (0.2%%/day x 21 days when positions are open)" % (EDGE * 21))
print("months", r1["port"]["months"], "share beat", r1["port"]["share_months_beat"], "worst", r1["port"]["worst"])
sale = np.where(S["side"] == "sale")[0]
ns, _ = A.draw_null(d, S["j"][sale], S["e"][sale], 21, np.random.default_rng(3))
r2 = A.stats_block(d, S["j"][sale], S["e"][sale], 21, "full", ns, "sale", cost=0.0)
print("sales (no planted edge; should be ~0): port %.4f P %.3f vs null %.4f events %.4f" % (
    r2["port"]["mean"], r2["port"]["P"], r2["vs_null"]["mean"], r2["events"]["mean"]))
fit = A.stats_block(d, S["j"][buy], S["e"][buy], 21, "fit", nulls, "buy")
print("fit months", fit["port"]["months"], fit["port"]["from"], fit["port"]["to"])
cl = A.cluster_flags(S, buy)
print("cluster share", cl.mean())
wf = A.winners_flags(d, S, buy, 21, ev_c)
print("winners share", wf.mean())
