"""Synthetic check of analyze.py: random-walk prices with a known edge planted after some 'filings'.

Usage: python -I selftest_synthetic.py <this folder> <scratch folder>

Planted: stocks bought after a filing flagged 'large' gain 0.2% a day over the market for 21 days; other filings
carry no edge. The pipeline must find the edge in L, about half of it in A, none in the null, and its chunked
portfolio must equal a plain day-by-day computation.
"""
import csv
import gzip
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
days = np.busday_offset(np.datetime64("2003-01-02"), np.arange(T), roll="forward").astype(np.int64)
mkt = rng.normal(0.0004, 0.01, T)
r = mkt[:, None] + rng.normal(0, 0.015, (T, J))
r[:, 0] = mkt  # SPY
EDGE = 0.002
picks = []
for k in range(3000):
    j = int(rng.integers(1, J - 20))
    e = int(rng.integers(100, T - 300))
    large = k % 2 == 0
    picks.append((j, e, large))
    if large:
        r[e:e + 21, j] += EDGE
px = 50 * np.exp(np.cumsum(r, axis=0))
px[:400, 300:320] = np.nan  # late listings
syms = ["SPY"] + [f"S{j:03d}" for j in range(1, J)]
dvol = (np.full((T, J), 1e7) * rng.uniform(0.2, 10, J)[None, :]).astype(np.float32)
dvol[:, J - 20:] = 1e5  # illiquid: never bought, never drawn
np.savez(os.path.join(out, "panel.npz"), days=days, symbols=np.array(syms), open=px.astype(np.float32), dvol=dvol)
with open(os.path.join(out, "meta.csv"), "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["symbol", "type"])
    for i, s in enumerate(syms):
        w.writerow([s, "ETF" if i == 0 else "EQUITY"])
json.dump({"data": {"rows": [{"symbol": s, "sector": ["Tech", "Finance"][i % 2]} for i, s in enumerate(syms)]}},
          open(os.path.join(out, "screener.json"), "w"))
cols = ["symbol", "company", "insider_id", "accepted", "trade_date", "entry_idx", "entry_date", "insider_idx",
        "delay_days", "delay_bdays", "value", "d_own", "ceo_cfo", "large", "bigstake", "first_year", "cluster_n",
        "cluster", "cmp_class", "opportunistic", "sector", "year"]
with gzip.open(os.path.join(out, "filings_ok.csv.gz"), "wt", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(cols)
    for k, (j, e, large) in enumerate(picks):
        acc = str(np.datetime64(int(days[e - 1]), "D"))
        w.writerow([syms[j], syms[j], k % 50, acc + " 18:00:00", acc, e, str(np.datetime64(int(days[e]), "D")),
                    e - 1, 1, 1, 150000 if large else 5000, "+5%", 0, int(large), 0, 1, 1, 0, "routine", 0,
                    "Tech", acc[:4]])

A.CUT = "2010-01-01"
d = A.Data(os.path.join(out, "panel.npz"), os.path.join(out, "screener.json"), os.path.join(out, "meta.csv"))
F = A.load_filings(os.path.join(out, "filings_ok.csv.gz"), d)
E, st = A.build_events(d, F)
print("events", st)
assert st["events_below_liquidity_floor"] == 0  # picks avoid the illiquid names
expect = np.exp(EDGE * 21) - 1
for code, want in (("L", expect), ("A", expect / 2)):
    ii = A.variant_signals(d, E, code)
    ev = A.event_excess(d, E["j"][ii], E["e"][ii], 21, 0.0, d.T - 1)
    print(f"{code}: {len(ii)} signals; event excess 1m no cost {np.nanmean(ev):.4f} (planted ~{want:.4f})")
    assert abs(np.nanmean(ev) - want) < 0.006
ii = A.variant_signals(d, E, "L")
ev0 = A.event_excess(d, E["j"][ii], E["e"][ii], 21, 0.0, d.T - 1)
ev1 = A.event_excess(d, E["j"][ii], E["e"][ii], 21, 0.001, d.T - 1)
print("cost effect %.5f (expect ~ -0.002)" % (np.nanmean(ev1) - np.nanmean(ev0)))
assert abs(np.nanmean(ev1) - np.nanmean(ev0) + 0.002) < 0.0003

# the repeat rule: no company twice within 30 calendar days
dd = d.days[E["e"][ii]]
for j in np.unique(E["j"][ii]):
    x = np.sort(dd[E["j"][ii] == j])
    assert (np.diff(x) > A.REPEAT_DAYS).all()
print("repeat rule ok; qualifying L events", int(E["L"].sum()), "-> signals", len(ii))

# the chunked portfolio against a plain day-by-day computation on a small set
sub = ii[:60]
js, es = E["j"][sub], E["e"][sub]
A.CHUNK = 7  # force many chunks
R, has, start, npos = A.portfolio(d, js, es, 21, np.ones(len(js)), 0.001, 0, d.T - 1, count=True)
R2 = d.spy_r.copy()
for t in range(d.T - 1):
    xs = np.minimum(np.minimum(es + 21, d.last[js]), d.T - 1)
    op = (es <= t) & (xs > t)
    if not op.any():
        continue
    v0 = (d.p(t, js[op]) / d.p(es[op], js[op])).sum()
    v1 = (d.p(t + 1, js[op]) / d.p(es[op], js[op])).sum()
    c_in = 0.001 * (es[op] == t).sum()
    c_out = 0.001 * (d.p(t + 1, js[op]) / d.p(es[op], js[op]) * (xs[op] == t + 1)).sum()
    R2[t] = (v1 - c_in - c_out) / v0 - 1
    assert npos[t] == op.sum()
print("chunked portfolio vs plain: max diff %.2e" % np.abs(R - R2).max())
assert np.abs(R - R2).max() < 1e-9
A.CHUNK = 512

# the null: same sector and size, no edge
rngn = np.random.default_rng(2)
nulls, widen = A.draw_null(d, E["j"][ii], E["e"][ii], 21, rngn)
print("null widening", widen)
evn = A.event_excess(d, nulls.ravel(), np.repeat(E["e"][ii], A.N_NULL), 21, 0.0, d.T - 1)
# random-walk stocks drift above the index by ~0.25% a month (volatility), plus the edge planted elsewhere
print("null event excess 1m: %.4f (expect ~0.004); L minus null %.4f (planted ~%.4f)" % (
    np.nanmean(evn), np.nanmean(ev0) - np.nanmean(evn), expect))
assert abs(np.nanmean(evn)) < 0.008 and abs(np.nanmean(ev0) - np.nanmean(evn) - expect) < 0.004
assert not np.isin(nulls, np.arange(J - 20, J)).any()  # no illiquid draws
assert (d.sec[nulls] == d.sec[E["j"][ii]][:, None]).all()

# the whole block: L must pass, against SPY and the null, on the fitting years
r_l = A.stats_block(d, E["j"][ii], E["e"][ii], 21, "fit", nulls, np.full(len(ii), A.COST), count=True)
print("L fit: a month over SPY %.4f P %.4f; over null %.4f P %.4f; passes %s; open positions %.1f" % (
    r_l["port"]["mean"], r_l["port"]["P"], r_l["vs_null"]["mean"], r_l["vs_null"]["P"], r_l["passes_bar"],
    r_l["port"]["avg_open_positions"]))
assert r_l["passes_bar"]
jn = A.variant_signals(d, E, "A")
jn = jn[~E["L"][jn]]  # the filings without an edge
nn, _ = A.draw_null(d, E["j"][jn], E["e"][jn], 21, rngn)
r_n = A.stats_block(d, E["j"][jn], E["e"][jn], 21, "fit", nn, np.full(len(jn), A.COST))
print("no-edge filings fit: a month over SPY %.4f P %.3f; over null %.4f P %.3f; passes %s" % (
    r_n["port"]["mean"], r_n["port"]["P"], r_n["vs_null"]["mean"], r_n["vs_null"]["P"], r_n["passes_bar"]))
assert not r_n["passes_bar"]
print("SELFTEST OK")
