"""MOMLS read on made-up data (no download). Usage: python -I selftest.py

1. The name rules: stablecoins, stocks, commodities, wrapped coins and pump.fun tokens are out; the CoinGecko
   pump.fun-ticker rule applies only to perps first listed from Feb 2024 on and never to a hand-checked base.
2. The pre-filter: the 150 largest aggTrades files of the month before, the listing-age rule and rule 4 (perps first
   listed from Dec 2025 need a Binance spot pair listed before the month).
3. The picks: the top 20 by 30-day median volume (one perp per base), long the 5 best and short the 5 worst 30-day
   returns, ties by name; a perp without a close 30 days back is out.
4. The engine: costs on flat prices are exactly 2 x the cost a side at the first Monday; a long pays and a short
   receives funding; positions drift with prices; a perp that stops trading is carried and closed the next Monday.
5. The random null keeps the rule's turnover exactly when no name leaves the top 20.
6. A planted momentum effect passes both parts of the bar; a random walk does not; the futility stop fires when the
   rule is no better than T-bills at an interim read.
7. The date locks: a read before its date and a historical window past 2024-08-01 are refused; names are masked.
"""
import datetime as dt
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import fwcommon as fw  # noqa: E402
import read as R  # noqa: E402


def names():
    pumps = {"XYZ", "PEPE", "OLDCOIN"}
    assert R.name_rule("BTCUSDT", "2020-01", pumps) is None
    for s in ("USDCUSDT", "USDBRLUSDT", "RLUSDUSDT", "TSLAUSDT", "XAUUSDT", "WBTCUSDT", "FARTCOINUSDT", "BTCDOMUSDT",
              "ETHUSDT_231229", "ETHBTC"):
        assert R.name_rule(s, "2024-05", pumps) is not None, s
    assert R.name_rule("XYZUSDT", "2024-05", pumps) is not None        # a pump.fun ticker, listed after Jan 2024
    assert R.name_rule("OLDCOINUSDT", "2023-05", pumps) is None        # listed before pump.fun existed
    assert R.name_rule("1000PEPEUSDT", "2024-05", pumps) is None       # hand-checked (KEPT), multiplier stripped
    assert R.base_of("1000000MOGUSDT") == ("MOG", "1000000") and R.base_of("1MBABYDOGEUSDT") == ("BABYDOGE", "1M")


def prefilter():
    listing = {}
    for i in range(200):                       # 200 old perps, bigger files for lower numbers
        listing[f"C{i:03d}USDT"] = {m: 10_000 - i for m in ("2023-01", "2023-02", "2023-03", "2023-04", "2023-05")}
    listing["YOUNGUSDT"] = {"2023-03": 99_999, "2023-04": 99_999}           # first month 2023-03: too young in May
    listing["GAPUSDT"] = {"2023-01": 99_999, "2023-02": 99_999, "2023-05": 99_999}  # no April file
    pre = R.prefilter(listing, ["2023-05"], set())
    assert len(pre["2023-05"]) == 150 and pre["2023-05"][0] == "C000USDT" and pre["2023-05"][-1] == "C149USDT"
    assert "YOUNGUSDT" not in pre["2023-05"] and "GAPUSDT" not in pre["2023-05"]
    # rule 4: first listed 2025-12, spot pair from 2026-03-10: out in March and April's... in from April
    ms = [f"2026-{m:02d}" for m in range(1, 6)]
    listing = {"NEWUSDT": {m: 9e9 for m in ["2025-12"] + ms}, "PERPONLYUSDT": {m: 9e9 for m in ["2025-12"] + ms},
               "OLDUSDT": {m: 1 for m in ["2025-01"] + ms}}
    first = {"NEWUSDT": "2026-03-10", "PERPONLYUSDT": None}
    pre = R.prefilter(listing, ms, set(), lambda s: first[s])
    assert pre["2026-03"] == ["OLDUSDT"] and pre["2026-04"] == ["NEWUSDT", "OLDUSDT"], pre
    assert all("PERPONLYUSDT" not in v for v in pre.values())


def picks():
    n_days, S = 40, 26
    syms = [f"C{i:02d}USDT" for i in range(24)] + ["1000C00USDT", "NOHISTUSDT"]
    close = np.ones((n_days, S))
    qv = np.ones((n_days, S))
    for j in range(24):
        qv[:, j] = 1e9 - j * 1e7                # volume order: C00 first
        close[n_days - 1, j] = 1 + (j % 12) / 100  # 30-day returns 0% .. 11%, repeating
    qv[:, 24] = 2e9                             # 1000C00: higher volume than C00, same base: it replaces C00
    qv[:, 25] = 3e9
    close[n_days - 31, 25] = np.nan             # no close 30 days back: out
    pos = {s: j for j, s in enumerate(syms)}
    mem, L, Sh = R.picks(close, qv, syms, n_days, pos)
    names_ = [m[0] for m in mem]
    assert len(mem) == 20 and names_[0] == "1000C00USDT" and "C00USDT" not in names_ and "NOHISTUSDT" not in names_
    assert names_[-1] == "C19USDT"
    # members 1000C00 (0%) and C01..C19 ((j % 12)%): C07 and C19 tie at 7% (C07 ranks first by name)
    assert L == ["C11USDT", "C10USDT", "C09USDT", "C08USDT", "C07USDT"], L
    assert Sh == ["C14USDT", "C01USDT", "C13USDT", "1000C00USDT", "C12USDT"], Sh


def flat_engine():
    S, nd = 12, 14
    Rr = np.zeros((nd, S))
    F = np.zeros((nd, S))
    C = np.full((2, S), 0.0015)
    Lm = np.zeros((2, S), bool)
    Sm = np.zeros((2, S), bool)
    Lm[:, :5], Sm[:, 5:10] = True, True
    v, turn, cost, fund = R.simulate(R.rule_weights(Lm[:1], Sm[:1]), Rr, F, C, [0], nd)
    assert abs(v[0, -1] - (1 - 2 * 0.0015)) < 1e-15 and abs(turn[0, 0] - 2) < 1e-15
    # funding of 0.03% a day on the long names only: the longs (1x) pay it, nothing else moves
    F[:, :5] = 0.0003
    v, _, _, fund = R.simulate(R.rule_weights(Lm[:1], Sm[:1]), Rr, F, C * 0, [0], nd)
    assert abs(v[0, -1] - (1 - nd * 0.0003)) < 1e-12 and abs(fund.sum() - nd * 0.0003) < 1e-12
    F[:, :5], F[:, 5:10] = 0.0, 0.0003         # on the short names: the shorts receive it
    v, _, _, _ = R.simulate(R.rule_weights(Lm[:1], Sm[:1]), Rr, F, C * 0, [0], nd)
    assert abs(v[0, -1] - (1 + nd * 0.0003)) < 1e-12
    # drift: one long doubles on day 2; the account gains 0.2 and every name is traded back to 0.24 on Monday
    F[:] = 0.0
    Rr[2, 0] = 1.0
    v, turn, cost, _ = R.simulate(R.rule_weights(Lm, Sm), Rr, F, C * 0, [0, 7], nd)
    assert abs(v[0, -1] - 1.2) < 1e-12 and abs(turn[1, 0] - 0.52 / 1.2) < 1e-12
    # a long that stops trading (carried, 0 return) and leaves the top 20 is closed on Monday at its cost
    Rr[:] = 0.0
    Lm2 = Lm.copy()
    Lm2[1, 0], Lm2[1, 10] = False, True
    C2 = C.copy()
    C2[0] = 0.0
    v, turn, cost, _ = R.simulate(R.rule_weights(Lm2, Sm), Rr, F, C2, [0, 7], nd)
    assert abs(turn[1, 0] - 0.4) < 1e-12 and abs(cost[1, 0] - 0.4 * 0.0015) < 1e-12


def market(drift, n_weeks=156, S=24, seed=3):
    """Made-up daily returns of S perps: a persistent random drift per 120-day block (momentum) plus noise."""
    rng = np.random.default_rng(seed)
    nd = 7 * n_weeks + 31
    mu = np.repeat(rng.normal(0, drift, size=(nd // 120 + 1, S)), 120, axis=0)[:nd]
    r = mu + rng.normal(0, 0.03, size=(nd, S))
    close = np.exp(np.cumsum(r, axis=0))
    qv = np.full((nd, S), 5e8)
    return close, qv


def built(close, qv, n_weeks, tb=0.04 / 365):
    """A build() result from made-up prices (no download); the first rebalance is day 31."""
    S = close.shape[1]
    syms = [f"C{j:02d}USDT" for j in range(S)]
    pos = {s: j for j, s in enumerate(syms)}
    reb = [31 + 7 * k for k in range(n_weeks)]
    Lm, Sm, mem = (np.zeros((n_weeks, S), bool) for _ in range(3))
    for k, k0 in enumerate(reb):
        m, L, Sh = R.picks(close, qv, syms, k0, pos)
        mem[k, [pos[x[0]] for x in m]] = True
        Lm[k, [pos[x] for x in L]] = True
        Sm[k, [pos[x] for x in Sh]] = True
    Rr = np.zeros_like(close)
    Rr[1:] = close[1:] / close[:-1] - 1
    nd = close.shape[0] - 31
    return {"weeks": [dt.date(2030, 1, 7) + dt.timedelta(days=7 * k) for k in range(n_weeks)],
            "end": dt.date(2030, 1, 7) + dt.timedelta(days=7 * n_weeks), "Lm": Lm, "Sm": Sm, "member": mem,
            "R": Rr[31:], "F": np.zeros((nd, S)), "C": np.full((n_weeks, S), R.FEE + 0.0010),
            "rebal_days": [k - 31 for k in reb], "n_days": nd, "tbill": np.full(nd, tb)}


def turnover_null():
    close, qv = market(0.004, n_weeks=30, S=20)
    b = built(close, qv, 30)
    _, turn_rule, _, _ = R.simulate(R.rule_weights(b["Lm"], b["Sm"]), b["R"], b["F"], b["C"], b["rebal_days"],
                                    b["n_days"])
    gen = R.random_weights(b["Lm"], b["Sm"], b["member"], 300, np.random.default_rng(1))
    W = list(gen)
    for k in range(30):     # every path holds 5 longs and 5 shorts and replaces as many names as the rule did
        assert (np.sum(W[k] > 0, 1) == 5).all() and (np.sum(W[k] < 0, 1) == 5).all()
        if k:
            moved_rule = np.sum(b["Lm"][k] & ~b["Lm"][k - 1]) + np.sum(b["Sm"][k] & ~b["Sm"][k - 1])
            moved = np.sum((W[k] > 0) & ~(W[k - 1] > 0), 1) + np.sum((W[k] < 0) & ~(W[k - 1] < 0), 1)
            assert (moved == moved_rule).all(), (k, moved_rule, moved[:5])
    assert turn_rule.shape == (30, 1)


def bar():
    close, qv = market(0.006, n_weeks=156)
    res = R.evaluate(built(close, qv, 156), n_rand=500)
    assert res["passes"] and res["P_vs_tbill"] < 0.01 and res["P_vs_random"] < 0.01, (
        res["P_vs_tbill"], res["P_vs_random"])
    close, qv = market(0.0, n_weeks=156, seed=11)
    res = R.evaluate(built(close, qv, 156), n_rand=500)
    assert not res["passes"], (res["P_vs_tbill"], res["P_vs_random"])
    close, qv = market(0.0, n_weeks=52, seed=5)
    res = R.evaluate(built(close, qv, 52, tb=0.5 / 365), interim=True, early=True, n_rand=200)
    assert res["futility_stop"] and R.verdict(res, "interim").startswith("STOP")
    m, p, unc = R.block_boot(np.full(50, 0.01) + np.random.default_rng(2).normal(0, 0.001, 50), b=2000)
    assert m > 0 and p < 0.001 and unc == 0.0


def bills():
    """Both Treasury CSV layouts parse; a day earns the rate published the day before (weekends carry Friday's)."""
    new = "date,13 weeks bank discount,13 weeks coupon equivalent\n01/02/2026,3.60,3.70\n01/05/2026,3.40,3.50\n"
    old = 'Date,"13 WEEKS BANK DISCOUNT","13 WEEKS COUPON EQUIVALENT"\n12/31/2025,3.75,3.65\n'
    short = "date,13 weeks bank discount,13 weeks coupon equivalent\n1/4/10,0.08,0.08\n"   # the 2010-2019 file
    v = R.bill_rates([new, old, short])
    assert v == {dt.date(2026, 1, 2): 3.70, dt.date(2026, 1, 5): 3.50, dt.date(2025, 12, 31): 3.65,
                 dt.date(2010, 1, 4): 0.08}, v
    del v[dt.date(2010, 1, 4)]
    s = R.tbill_series(v, dt.date(2026, 1, 1), 6)       # Jan 1 .. Jan 6
    exp = np.array([3.65, 3.65, 3.70, 3.70, 3.70, 3.50]) / 100 / 365
    assert np.allclose(s, exp), s


def locks():
    py = sys.executable
    for args in (["--historical", "2024-06-03", "2024-08-05"], ["--historical", "2026-11-02", "2026-12-07"]):
        p = subprocess.run([py, "-I", str(HERE / "read.py"), *args], capture_output=True, text=True)
        assert p.returncode != 0 and "refused" in p.stdout + p.stderr, args
    for k, v in R.READS.items():
        if fw.today_utc() < v["not_before"]:
            p = subprocess.run([py, "-I", str(HERE / "read.py"), "--read", k], capture_output=True, text=True)
            assert p.returncode != 0 and "refused" in p.stdout + p.stderr, k
    assert R.START.weekday() == 0 and R.START >= dt.date(2026, 12, 7)
    word = bytes.fromhex("6f70656e6169").decode()
    assert fw.safe(word.upper() + "USDT").startswith("MASKED-")


def main():
    names()
    prefilter()
    picks()
    flat_engine()
    turnover_null()
    bar()
    bills()
    locks()
    print("selftest ok")


if __name__ == "__main__":
    main()
