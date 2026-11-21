"""Round 3 (Nov 21, research/quant/round3/pool-holes): the old data's pool swaps carry its collector's receive clock,
which runs up to minutes behind the chain in a backlog, and some stretches have no swaps at all. qlab can put the
swaps on the chain's clock (each at its slot's block time, read off the curve trades) and flag a coin whose pool data
has a hole; exitsim can load either clock and no longer prices a fill from a swap that comes long after it.

A tiny synthetic data folder in qlab's layout: three coins whose curve trades give the chain's clock (one slot every
0.4 s). GRAD graduates at g with a pool that trades every 2 s, its receive stamps 1 s late except a 60 s backlog (up
to 50 s late, each swap of it twice), and a 60 s gap from g+200 while LIVE's pool trades on (a quiet pool). LIVE
graduates at g+100 and has a 60 s gap from g+350 when no pool trades (the feed was dark)."""

import gzip
import importlib.util
import json
import math
import sys
from pathlib import Path

import pytest

pytest.importorskip("duckdb")
pd = pytest.importorskip("pandas")
np = pytest.importorskip("numpy")

QUANT = Path(__file__).resolve().parent.parent / "research" / "quant"
sys.path.insert(0, str(QUANT))


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


qlab = _load("qlab_pool_holes", QUANT / "qlab.py")
xs = _load("exitsim_pool_holes", QUANT / "exits" / "exitsim.py")

DAY = "2026-09-01"
T0 = 1788264000.0          # 2026-09-01 12:00 UTC
S0 = 444_000_000
G = qlab.G


def slot_of(t):
    return S0 + int(round((t - T0) / 0.4))


def time_of(s):
    return T0 + (s - S0) * 0.4


@pytest.fixture
def data(tmp_path, monkeypatch):
    d = tmp_path / "data"
    for sub in ("days", "curve", "pools"):
        (d / sub).mkdir(parents=True)
    (d / "days" / f"day_{DAY}.json.gz").write_bytes(gzip.compress(json.dumps([]).encode()))
    g = T0 + 600.0
    rows = []
    for mint, t60, end, gg in (("GRADpump", T0 + 60, g, g), ("LIVEpump", T0 + 61, g + 100, g + 100),
                               ("SLOWpump", T0 + 30, T0 + 3000, None)):
        rows.append({"kind": "c", "mint": mint, "ts": t60, "px": 0.6 * G, "created": t60 - 900, "t85": t60 + 100,
                     "g": gg, "tape_vol": 1.0, "tape_n": 1, "k60": 1.0, "cfee60": 95, "seen_ts": t60 + 5,
                     "seen_px": 0.6 * G, "seen_high": 0.6 * G})
        t = t60
        while t <= end:
            s = slot_of(t)
            rows.append({"kind": "t", "mint": mint, "ts": math.floor(time_of(s)), "px": 0.9 * G, "slot": s,
                         "tx_index": 1, "ord": s, "sol": 0.5, "is_buy": True})
            t += 3.0
    pd.DataFrame(rows).to_parquet(d / "curve" / f"day_{DAY}.parquet", index=False)
    sw = []
    for mint, g0, start, gaps, backlog in (("GRADpump", g, g + 1.0, ((200, 260), (350, 410)), True),
                                           ("LIVEpump", g + 100, g + 102.0, ((350, 410),), False)):
        t = start
        while t <= g0 + 900:
            if not any(g + a <= t < g + b for a, b in gaps):
                s = slot_of(t)
                late = backlog and g + 20 <= t < g + 80
                lag = 1.0 + (50.0 * (t - g - 20) / 60 if late else 0.0)
                px = G * (1.2 + (t - g0) / 9000)
                for copy in ((0.0, 60.0) if late else (0.0,)):
                    sw.append({"mint": mint, "ts": time_of(s) + lag + copy, "slot": s, "tx_index": 7,
                               "is_buy": True, "sol": 0.5, "tok": 0.5 / px, "wallet": "w", "pool": "P" + mint})
            t += 2.0
    pd.DataFrame(sw).to_parquet(d / "pools" / "swap_20260901T120000.parquet", index=False)
    monkeypatch.setattr(qlab, "DATA", d)
    monkeypatch.setattr(qlab, "HOLDOUT_FROM", "2099-12-31")
    monkeypatch.setattr(qlab, "_ALLOWED", {})
    monkeypatch.setattr(qlab, "_CLOCK", {})
    monkeypatch.setattr(qlab, "_PULSE", {})
    monkeypatch.delenv("QLAB_FINAL_EXAM", raising=False)
    return g


def test_the_default_clock_is_unchanged_and_chain_puts_swaps_at_their_blocks(data):
    recv = qlab.pools(["GRADpump"])
    assert list(recv.columns) == ["mint", "ts", "slot", "tx_index", "is_buy", "sol", "tok", "px", "wallet"]
    assert len(recv) == 390 + 30                         # 390 swaps, the backlog's 30 twice (a minute apart)
    lag = recv["ts"] - recv["slot"].map(time_of)
    assert lag.max() > 49 and lag.min() >= 1.0 - 1e-6
    ch = qlab.pools(["GRADpump"], clock="chain")
    assert len(ch) == 390 and ch["slot"].is_monotonic_increasing and ch["ts"].is_monotonic_increasing
    # the block time from the curve trades' whole seconds: within a second of the truth
    assert (ch["ts"] - ch["slot"].map(time_of)).abs().max() < 1.01
    assert (ch["ts_recv"] - ch["ts"]).max() > 48             # the earliest receive copy is kept
    with pytest.raises(ValueError):
        qlab.pools(["GRADpump"], clock="local")
    with pytest.raises(qlab.HoldoutLocked):
        qlab.pools(["NOTATRIGGERpump"], clock="chain")
    # outside the curve trades' slots the clock runs on at their pace
    assert abs(qlab.chain_time([S0 + 100_000])[0] - time_of(S0 + 100_000)) < 2.0


def test_the_hole_flag(data):
    df = qlab.coins("discovery")
    assert "pool_hole" not in df                             # off by default
    f = qlab.coins("discovery", with_pool_flags=True).set_index("mint")
    r = f.loc["GRADpump"]
    assert r["pool_hole"] and 59 <= r["pool_hole_s"] <= 63 and 197 <= r["pool_hole_from_s"] <= 201
    assert r["pool_first_s"] < 2.5 and r["pool_lag_s"] > 48 and not r["pool_cut"]
    # GRAD's gap came while LIVE's pool traded on: a quiet pool, not missing data
    assert r["pool_hole_pulse"] > 0.5 and not r["pool_hole_dark"]
    v = f.loc["LIVEpump"]                                    # nothing traded anywhere in LIVE's gap: the feed was down
    assert v["pool_hole"] and 247 <= v["pool_hole_from_s"] <= 251 and v["pool_hole_dark"] and v["pool_hole_pulse"] < 0.1
    assert not f.loc["SLOWpump", "pool_hole"] and math.isnan(f.loc["SLOWpump", "pool_hole_s"])
    one = qlab.day_coins(DAY, with_pool_flags=True)
    assert bool(one.set_index("mint").loc["GRADpump", "pool_hole"])
    assert "pool_hole" not in qlab.day_coins(DAY)


def _coin(pts, ppx, g=1000.0):
    return {"g": g, "pts": np.asarray(pts, float), "ppx": np.asarray(ppx, float)}


def test_a_fill_is_never_priced_from_a_swap_long_after_it():
    lab = qlab
    c = _coin([1003.0, 1400.0], [1.0, 2.0])
    assert xs.pool_fill_px(lab, c, 1001.0) == 1.0             # the first swap 2 s later: its price
    assert xs.pool_fill_px(lab, c, 1302.0) == 1.0             # a swap known by then: the last one, as before
    c = _coin([1400.0], [2.0])
    assert xs.pool_fill_px(lab, c, 1302.0) is None            # was 2.0: a swap 98 s after the fill
    assert xs.pool_fill_px(lab, c, 1396.0) == 2.0             # within FIRST_SWAP_WAIT_S
    c = _coin([1003.0, 1400.0], [1.0, 2.0])
    assert xs.pool_fill_px(lab, c, 1302.0, max_stale_s=30) is None     # inside a hole: off by default
    assert xs.pool_fill_px(lab, c, 1020.0, max_stale_s=30) == 1.0


def test_a_held_coin_with_no_pool_price_by_its_sale_is_unpriced():
    lab = qlab
    g = 1000.0
    coin = {"mint": "X", "day": DAY, "entry_ts": 900.0, "entry_px": G, "g": g, "t85": 800.0, "curve_end": None,
            "cts": np.array([899.0, 950.0]), "cpx": np.array([G, 0.99 * G]), "csol": np.array([0.5, 0.5]),
            "cbuy": np.array([True, True]), "pts": np.array([g + 400.0]), "ppx": np.array([3 * G]),
            "psol": np.array([1.0]), "pbuy": np.array([True]), "pagent": np.array([False]),
            "pspent": np.array([0.0]), "pisagent": np.array([False])}
    # the judge at g+30 sees nothing until g+60 (held), the sale at g+300 has no swap by g+302: no price
    assert xs.simulate(lab, coin, xs.P()) is None
    coin["pts"] = np.array([g + 303.0])                       # the pool's first trade 1 s after the fill
    r = xs.simulate(lab, coin, xs.P())
    assert r is not None and r["ret"] > 150


def test_exitsim_loads_either_clock(data, tmp_path, monkeypatch):
    g = data
    monkeypatch.setattr(xs, "CACHE", tmp_path / "cache")
    cdf = qlab.coins("discovery")
    cdf = cdf[cdf["mint"] == "GRADpump"].copy()
    cdf["eligible"] = True
    for k, v in {"entry_ts": g - 200, "entry_px": 0.9 * G, "ret": 0.0, "reason": "x", "exit_ts": g + 300,
                 "grad": True}.items():
        cdf[k] = v
    a = xs.load_day(qlab, DAY, cdf, refresh=True, save=False)
    b = xs.load_day(qlab, DAY, cdf, refresh=True, save=False, clock="chain")
    # one row a swap on both (the late copies dropped); the last may fall past g+900 on the receive clock
    assert len(a[0]["pts"]) in (389, 390) and len(b[0]["pts"]) in (389, 390)
    assert (np.diff(b[0]["pts"]) >= 0).all()
    # the judge at g+30 reads the last swap by then: on the receive clock, one that happened ~5 s earlier
    j = g + 30
    i_a = int(np.searchsorted(a[0]["pts"], j, side="right")) - 1
    i_b = int(np.searchsorted(b[0]["pts"], j, side="right")) - 1
    assert a[0]["ppx"][i_a] < b[0]["ppx"][i_b]
    assert xs._cache_file(qlab, DAY, "recv") != xs._cache_file(qlab, DAY, "chain")
