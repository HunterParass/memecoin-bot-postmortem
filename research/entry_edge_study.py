"""At the moment of the buy, can we tell which BOOST coins will pop, slide or never graduate? (Oct 7)

On the corrected replay the graduates our BOOST rule buys make ~+17% a trade before costs (median +6%), but about
half lose at the 300 s sale ("slide"), a few pop 2-6x, and ~15% of buys never graduate (-71% live, -88% Jul-Sep).
Earlier tries found nothing at the buy (Ideas #183 the 30 s wait, #198/#203 coin types and small-buy climbs, #172
holders, #180 farmer crowding, #247 crash vs pump, ROUND3 section 7 group-pump markers), mostly on the old replay or
90-s windows. This asks again on the corrected rule, with 30 minutes of history before the buy:

  trades    the bot's full rule (research/longwin_study.run V4: trigger at 60%, first sight of 85% of the NOMINAL
            graduation price P, a look 15 s later that buys only at 85-97% (else again every 60 s), the fill 7 s
            after the look, the sale 300 s after graduation) on sets 1-3 (data/longwin: 1-s candles from 30 min
            before graduation, 1-min candles back to creation) and on set 4's own candles (data/cliff_oct7b: one
            backwards page of 1-s candles, from creation for most coins; 11 buys whose candles start above 60% after
            creation can't be timed and are left out; holdout_check.rule_coins on the same set is printed next to
            it). Graduates only, before costs: set 1 Oct 4-5 157 trades, set 2 Oct 5-6 75, set 3 Oct 6 am 40,
            set 4 Oct 6 pm 47
  features  21, fixed before looking, all from 1-s closes up to the fill: the wait from first 85% (wait_s), failed
            looks, the climb from 60% to 85% (climb_s), age, entry level, momentum over 15 / 30 / 60 / 300 s, the
            max drawdown during the wait (dd_wait), the share of the wait at 85%+, dips back under 85%, the slip
            from the 30-min high (off_high), that high over P (peak_level), 60-s volatility (vol60), seconds with
            trades in the last 60 s / 5 min and their ratio, SOL traded in the last 60 s (not set 4), hour (UTC),
            under 60 s old (a one-buy launch). wait_s and failed_looks split the same way (the median buy is the
            first look); young has too few trades to split (23; live 1, a never-graduate)
  outcomes  the trade (sale / buy): its mean; its median, as a Mann-Whitney rank test; slide (under 1.061x, a loss
            after the book's 6.1% costs); pop (2x+)
  test      halves A = sets 1+2 (232 trades) and B = sets 3+4 (87). Per feature and outcome: the cut is the
            training half's median and the better side is picked there; the other half scores it (better minus
            other, with its z). Fit on A, test on B, and the reverse. "Same way": both training halves pick the
            same side and both test halves agree; "STRICT": and z >= 1 on both test halves. Run at the fill (as
            asked) and again at the look, 7 s earlier, where the bot actually decides
  baseline  1000 shuffles: each set's trades shuffled among its own coins (features kept, so their correlations
            stay), the whole test re-run: the number of survivors, the best single test (the smaller of its two
            test z), and a unit-weighted score of every feature (signs from the training half)
  checks    each STRICT feature at the look: per set, at the fill, on the sale over P (the arithmetic of a cheaper
            buy taken out), on the live watches (research/nongrad_study.replay on data/nongrad + watch2: 20 buys, 3
            never graduated; the cut is the replay's, nothing is fitted there), and after costs (share x the
            graduates' mean + (1 - share) x the never-graduates' loss - round trip, from the out-of-sample split)

Result: nothing reliable enough to act on. 168 tests (21 features x 4 outcomes, at the fill and at the look):
  at the fill  9 of 84 STRICT (shuffles: mean 4.0, P 0.10), 39 the same way (29.4, P 0.11); the best single test
               (peak_level, rank; z +1.88 on its weaker half) is matched by the best of a shuffle 9% of the time
  at the look  11 of 84 STRICT (shuffles 4.2, P 0.05), 36 the same way (30.6, P 0.25); best single test off_high /
               slide (z +1.61), matched 27% of the time. With z >= 1.5 instead of 1: 2 STRICT vs 0.7 (P 0.17)
  one score    of all features: test A rank correlation +0.16 (shuffles reach it 0.7% of the time), test B +0.12
               (12%); pop AUC under 0.5 on both halves
The STRICT tests at the look are one correlated family (rank correlations +0.06 to +0.51): dd_wait, dips, off_high,
peak_level, vol60. Better: a coin at its 30-min high at the look, no big dip since first sight, a high under ~92% of
P, a quiet last minute. Worse: one that spiked, fell back and chops. off_high (cut ~1.5% under the high), mean /
median / slide: test B (cut from A) 43 trades +15.5% / +8.8% / 47% vs 44 trades -5.8% / -5.3% / 64%; test A (cut
from B) 119 trades +22.0% / +15.4% / 39% vs 113 +9.2% / -8.7% / 59%. dd_wait (cut ~8-9%): test B +15.1% / +3.3% vs
-8.7% / -5.3%; test A +22.7% / +15.9% vs +9.9% / -3.8%. It holds on the sale over P (off_high rank z +1.9 / +2.2),
so it isn't the cheaper buy's arithmetic; it fails at the fill for off_high (the 7 s after the look mix in). Nothing
predicts a pop (0-1 STRICT, as shuffles); entry level, momentum, activity, age, hour, the wait and climb speed are
not STRICT at the look. Per set: off_high's better side wins in all four; in set 3 (Oct 6 morning, the
weak day) dd_wait and peak_level are mixed and vol60 reversed.
  live      at the replay's cut the steady side did better on the 20 live buys: off_high 12 buys mean +40.6%, median
            +15.2% (without its best +8.4%) vs 8 buys -22.5% / -9.6% (rank one-sided p ~0.03; dd_wait, dips, vol60
            alike), but it held 2 of the 3 never-graduates (off_high 10 of 12 graduated vs 7 of 8; dd_wait 9/11 vs
            8/9; peak_level 9/11 vs 8/9, its never-graduates all at 0.88-0.92 of P). Three never-graduates can't
            tell; they don't lean the steady side's way
  costs     out of sample (both test halves) the steady half makes +20.3% gross vs +5.0% (off_high; dd_wait +20.3%
            vs +5.6%), on the 1-s-sight rule (+12.6% pooled, below the four sets' +17%). At 85% graduating on both
            sides and -71% for a never-graduate: +0.5% vs -12.5% a trade at book costs (+2.0% vs -11.0% realistic);
            skipping the choppy half takes 100 buys from -5.9 to +0.2 stakes (half size on it: -2.8). The steady
            half breaks even at 84% graduating (83% realistic); at the live split's 83% it makes -1.0%, with -88%
            never-graduates -2.1% even at 85%. So the best case is break-even, not an edge, and it needs the
            steady coins to graduate as often as the rest
What it changes: no rule change. Worth recording, so our own paper trades can settle the graduation question: the
slip from the high at the look (the bot computes below_peak_pct from pump.fun's ath_market_cap at the trigger; the
same at the look gives it) and the drawdown since first sight, with a report line by bucket (trades and graduation
share), or a shadow variant "skip if more than ~1.5% under its high at the look" (a 5-s scan sees a coarser high
than 1-s candles, so the cut needs checking on the bot's own numbers).

  python research/entry_edge_study.py                 # ~75 s, local data only (--shuffles 1000, --z 1)
  python research/entry_edge_study.py --z 1.5         # the stricter bar
"""

from __future__ import annotations

import argparse
import bisect
import json
import math
import statistics as st
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import longwin_study as lw  # noqa: E402
import nongrad_study as ng  # noqa: E402
from holdout_check import rule_coins  # noqa: E402
from memebot.strategy.boost import GRAD_PRICE_SOL  # noqa: E402

P = GRAD_PRICE_SOL
SET4 = "data/cliff_oct7b"
LIVE = ("data/nongrad", "data/nongrad/watch2")        # watch3+ are not read
HALVES = {"A (sets 1+2)": ("cliff", "cliff_oct6"), "B (sets 3+4)": ("cliff_oct7", "cliff_oct7b")}
SET_NAME = {"cliff": "set 1 Oct 4-5", "cliff_oct6": "set 2 Oct 5-6", "cliff_oct7": "set 3 Oct 6 am",
            "cliff_oct7b": "set 4 Oct 6 pm"}
COST_BOOK, COST_REAL = 0.061, 0.046
SLIDE_BAR, POP_BAR = 1 + COST_BOOK, 2.0               # sale / buy under 1.061: a loss after book costs; 2x+: a pop
LOSS_LIVE, LOSS_OLD = -0.71, -0.88                    # a never-graduate's trade (live Oct 6; Jul-Sep)
GRAD_LIVE = 17 / 20
MIN_N = 5                                             # each side of a split needs this many trades, train and test
Z_STRICT = 1.0
N_SHUFFLE, SEED = 1000, 7

FEATURES = {   # name: what it is (known at the fill; prices are 1-s closes, P the nominal graduation price)
    "wait_s": "seconds from the first sight of 85% to the fill",
    "failed_looks": "looks that found the price outside 85-97% before the buying look",
    "climb_s": "seconds from the first 60% (the trigger) to the first 85%",
    "age_min": "coin age at the fill, minutes",
    "level": "fill price / P",
    "mom15": "price change over the 15 s before the fill",
    "mom30": "... 30 s",
    "mom60": "... 60 s",
    "mom300": "... 5 min (1-min candles where the 1-s ones don't reach)",
    "dd_wait": "max drawdown from first 85% to the fill (low vs the running high close)",
    "above_share": "share of the seconds from first 85% to the fill spent at 85%+",
    "dips": "times the price fell back under 85% between first sight and the fill",
    "off_high": "1 - fill price / highest close of the last 30 min (slip from the high)",
    "peak_level": "highest close of the last 30 min / P",
    "vol60": "std of 1-s log returns over the last 60 s",
    "act60": "seconds with trades in the last 60 s",
    "act300": "seconds with trades in the last 5 min",
    "act_ratio": "act60 / (act300 / 5): activity speeding up (>1) or fading",
    "sol60": "SOL traded in the last 60 s (sets 1-3 and live only: set 4's files keep no volume)",
    "hour": "UTC hour of the fill",
    "young": "1 if the coin was under 60 s old at the fill (a one-buy launch), else 0",
}
OUTCOMES = {"mean": "mean trade", "rank": "median / rank (Mann-Whitney)", "slide": "slide share (lower is better)",
            "pop": "pop share (2x+)"}


# --------------------------------------------------------------------------------------------- price tapes

class Tape:
    """One coin's 1-second candles (t, low, close, SOL volume or None), only seconds with trades, from s1_from;
    1-minute candles (t, open, high, low, close) before that when the 1-s ones don't reach the coin's creation."""

    def __init__(self, rows, s1_from: float, created: float, g: float | None, m1=()) -> None:
        rows = sorted(rows)
        self.t = [r[0] for r in rows]
        self.lo = [r[1] for r in rows]
        self.cl = [r[2] for r in rows]
        self.v = [r[3] for r in rows]
        self.created, self.g = created, g
        self.full = s1_from <= created + 2
        self.s1_from = created if self.full else s1_from
        self.m1 = sorted(m for m in m1 if m[0] + 60 <= self.s1_from)
        self.m1_end = [m[0] + 60 for m in self.m1]

    def covered(self, t: float) -> bool:
        return self.full or t >= self.s1_from

    def price(self, t: float) -> float | None:
        if t < self.created:
            return None
        if self.covered(t):
            i = bisect.bisect_right(self.t, t) - 1
            return self.cl[i] if i >= 0 else None
        j = bisect.bisect_right(self.m1_end, t) - 1
        return self.m1[j][4] if j >= 0 else None

    def span(self, a: float, b: float) -> range:
        """Indexes of the 1-s candles with a <= t < b."""
        return range(bisect.bisect_left(self.t, a), bisect.bisect_left(self.t, b))


def trigger_time(c: lw.Coin) -> float | None:
    """The trigger as longwin_study.run finds it: the first 60%+ (1-min candles before the 1-s window)."""
    if c.s1_from > c.created + 1:
        for m in c.m1:
            if m[0] + 60 <= c.s1_from and m[4] >= lw.TRIGGER_FRAC * P:
                return m[0] + 59
    return c.sight(lw.TRIGGER_FRAC * P, c.s1_from, c.g, None)


def features(tp: Tape, trig: float | None, first: float, look_t: float, fill: float, looks: int,
             at: float | None = None) -> dict:
    """Every feature, from what was known at `at` (default: the fill)."""
    nan = math.nan
    t0 = fill if at is None else at
    f: dict = {}
    pf = tp.price(t0)
    f["wait_s"] = t0 - first
    f["failed_looks"] = looks - 1
    f["climb_s"] = first - trig if trig is not None and trig <= first else nan
    f["age_min"] = (t0 - tp.created) / 60
    f["level"] = pf / P
    for k in (15, 30, 60, 300):
        p0 = tp.price(t0 - k) if (k == 300 or tp.covered(t0 - k)) else None
        f[f"mom{k}"] = pf / p0 - 1 if p0 else nan
    # the wait: first sight of 85% to t0, second by second
    peak, dd = tp.price(first) or pf, 0.0
    for i in tp.span(first, t0 + 1):
        dd = max(dd, 1 - tp.lo[i] / peak)
        peak = max(peak, tp.cl[i])
    f["dd_wait"] = dd
    grid = [tp.price(s) or 0.0 for s in range(int(first), int(t0))]
    f["above_share"] = sum(p >= lw.BUY_FRAC * P for p in grid) / len(grid) if grid else nan
    f["dips"] = sum(1 for a, b in zip(grid, grid[1:]) if a >= lw.BUY_FRAC * P > b)
    # the last 30 minutes' high
    lo30 = max(t0 - 1800, tp.created)
    highs = [tp.cl[i] for i in tp.span(max(lo30, tp.s1_from), t0 + 1)]
    highs += [m[4] for m in tp.m1 if m[0] >= lo30 - 60 and m[0] + 60 <= tp.s1_from]
    hi = max(highs) if highs else pf
    f["off_high"] = 1 - pf / hi
    f["peak_level"] = hi / P
    if tp.covered(t0 - 60) and t0 - 60 >= tp.created:
        ps = [tp.price(s) for s in range(int(t0) - 60, int(t0) + 1)]
        lr = [math.log(b / a) for a, b in zip(ps, ps[1:]) if a and b]
        f["vol60"] = st.pstdev(lr) if len(lr) > 5 else nan
    else:
        f["vol60"] = nan
    a60 = tp.span(t0 - 60, t0) if tp.covered(t0 - 60) else None
    a300 = tp.span(max(t0 - 300, tp.created), t0) if tp.covered(t0 - 300) else None
    f["act60"] = len(a60) if a60 is not None else nan
    f["act300"] = len(a300) if a300 is not None else nan
    f["act_ratio"] = f["act60"] / (f["act300"] / 5) if a300 is not None and a60 is not None and len(a300) else nan
    if a60 is not None and all(tp.v[i] is not None for i in a60):
        f["sol60"] = sum(tp.v[i] for i in a60)
    else:
        f["sol60"] = nan
    tm = time.gmtime(t0)
    f["hour"] = tm.tm_hour + tm.tm_min / 60
    f["young"] = 1.0 if t0 - tp.created < 60 else 0.0
    return f


# --------------------------------------------------------------------------------------------- the trades

def trade_row(c: lw.Coin, r: dict, tp: Tape, set_: str) -> dict:
    trig = trigger_time(c)
    look_t = r["fill_t"] - lw.FILL_S
    row = {"mint": c.mint, "set": set_, "g": c.g, "ret": r["ret"], "level": r["entry_nom"],
           "k": r["ret"] * r["entry_nom"], "fill_t": r["fill_t"], "first_t": r["first_t"], "looks": r["looks"],
           "time_stop": bool(r.get("time_stop"))}
    row["f"] = features(tp, trig, r["first_t"], look_t, r["fill_t"], r["looks"])
    row["f_look"] = features(tp, trig, r["first_t"], look_t, r["fill_t"], r["looks"], at=look_t)
    return row


def replay_sets123() -> list[dict]:
    """The bot's full rule (longwin_study.run V4, nominal level) on the 1-s candles of sets 1-3."""
    _order, old = lw.selection(list(lw.SETS))
    coins = lw.load(Path("data/longwin"), old)
    rows = []
    for c in coins:
        r = lw.run(c, den="nominal")
        if not r["trade"]:
            continue
        vol = {}
        f = Path("data/longwin") / f"{c.mint}.json"
        if f.exists():
            vol = {x[0]: x[5] for x in json.loads(f.read_text())["s1"]}
        tp = Tape([(x[0], x[2], x[3], vol.get(x[0])) for x in c.cs], c.s1_from, c.created, c.g, c.m1)
        rows.append(trade_row(c, r, tp, c.set))
    return rows


def replay_set4() -> tuple[list[dict], dict]:
    """The same rule on set 4's own candles (data/cliff_oct7b: a single backwards page of 1-s candles, from creation
    for most coins). Coins whose candles start above 60% of P after creation can't be timed: left out."""
    rows, info = [], {"censored": 0}
    for f in sorted(Path(SET4).glob("*.json")):
        d = json.loads(f.read_text())
        if (d.get("quote_mint") or lw.SOL_MINT) != lw.SOL_MINT:
            continue
        o = lw.old_coin(d)
        if o is None or not o["boost"]:
            continue
        o["set"] = "cliff_oct7b"
        c = lw.Coin(o)
        r = lw.run(c, den="nominal")
        if not r["trade"]:
            continue
        if c.s1_from > c.created + 1 and c.cs[0][3] >= lw.TRIGGER_FRAC * P:
            info["censored"] += 1
            continue
        tp = Tape([(x[0], x[2], x[3], None) for x in c.cs], c.s1_from, c.created, c.g)
        rows.append(trade_row(c, r, tp, "cliff_oct7b"))
    rc = rule_coins(Path(SET4))
    info["rule_coins"] = (len(rc), st.mean(x["sale"] for x in rc) - 1, st.median(x["sale"] for x in rc) - 1)
    return rows, info


def live_buys() -> list[dict]:
    """The live watches' buys (research/nongrad_study.replay, the bot's rule on the watch's 1-s candles), graduates
    and never-graduates. Used only to look at, never to fit."""
    out = []
    for folder in LIVE:
        w = Path(folder)
        _meta, start, end = ng.window(w)
        for f in sorted((w / "coins").glob("*.json")):
            d = json.loads(f.read_text())
            r = ng.replay(d, start, end)
            if r["why"] != "bought" or r["source"] != "scan" or r.get("pending"):
                continue
            cs, g = d["candles"], d.get("g")
            created = (d.get("created_ms") or 0) / 1000 or cs[0][0]
            curve = [x for x in cs if g is None or x[0] < g]
            trig = next((x[0] for x in curve if x[2] >= lw.TRIGGER_FRAC * P), r["t85"])
            tp = Tape([(x[0], x[1], x[2], x[3]) for x in cs], d["t0"], created, g)
            out.append({"mint": d["mint"], "symbol": d.get("symbol"), "grad": r["grad"], "ret": r["ret"] + 1,
                        "level": r["level"], "watch": w.name,
                        "f": features(tp, trig, r["t85"], r["look_ts"], r["fill_ts"], r["looks"]),
                        "f_look": features(tp, trig, r["t85"], r["look_ts"], r["fill_ts"], r["looks"], at=r["look_ts"])})
    return out


# --------------------------------------------------------------------------------------------- the tests

def _ranks(v: np.ndarray) -> np.ndarray:
    """1-based ranks, ties averaged."""
    r = np.empty(len(v))
    r[v.argsort(kind="mergesort")] = np.arange(1, len(v) + 1)
    _u, inv, cnt = np.unique(v, return_inverse=True, return_counts=True)
    return (np.bincount(inv, weights=r) / cnt)[inv]


def _mw(a: np.ndarray, b: np.ndarray) -> tuple[float, float]:
    """(AUC - 0.5, z) of a over b (Mann-Whitney, ties half)."""
    n1, n2 = len(a), len(b)
    u = _ranks(np.concatenate([a, b]))[:n1].sum() - n1 * (n1 + 1) / 2
    z = (u - n1 * n2 / 2) / math.sqrt(n1 * n2 * (n1 + n2 + 1) / 12)
    return u / (n1 * n2) - 0.5, z


def compare(yh: np.ndarray, yl: np.ndarray, outcome: str) -> tuple[float, float]:
    """(how much better the high group is, z), outcome by outcome; positive = the high side is better."""
    if outcome == "mean":
        d = yh.mean() - yl.mean()
        se = math.sqrt(yh.var(ddof=1) / len(yh) + yl.var(ddof=1) / len(yl))
        return d, d / se if se > 0 else 0.0
    if outcome == "rank":
        return _mw(yh, yl)
    if outcome == "slide":
        a, b = (yh < SLIDE_BAR).mean(), (yl < SLIDE_BAR).mean()
        d = b - a
    else:
        a, b = (yh >= POP_BAR).mean(), (yl >= POP_BAR).mean()
        d = a - b
    pool = ((a * len(yh) + b * len(yl)) / (len(yh) + len(yl)))
    se = math.sqrt(pool * (1 - pool) * (1 / len(yh) + 1 / len(yl)))
    return d, d / se if se > 0 else 0.0


def split(x: np.ndarray, cut: float, hi_ge: bool) -> np.ndarray:
    return x >= cut if hi_ge else x > cut


def fit_cut(x: np.ndarray) -> tuple[float, bool] | None:
    """The training half's median; ">" unless nothing is above it (then ">=")."""
    x = x[~np.isnan(x)]
    if len(x) < 2 * MIN_N:
        return None
    cut = float(np.median(x))
    return (cut, False) if (x > cut).sum() >= MIN_N else (cut, True)


def one_way(xa, ya, xb, yb, outcome) -> dict | None:
    """Cut and direction fixed on (xa, ya), tested on (xb, yb)."""
    fc = fit_cut(xa)
    if fc is None:
        return None
    cut, ge = fc
    ma, mb = ~np.isnan(xa), ~np.isnan(xb)
    ha, hb = split(xa[ma], cut, ge), split(xb[mb], cut, ge)
    ya_, yb_ = ya[ma], yb[mb]
    if min(ha.sum(), (~ha).sum(), hb.sum(), (~hb).sum()) < MIN_N:
        return None
    dtr, _ = compare(ya_[ha], ya_[~ha], outcome)
    if dtr == 0:
        return None
    sgn = 1.0 if dtr > 0 else -1.0
    dte, zte = compare(yb_[hb], yb_[~hb], outcome)
    return {"cut": cut, "ge": ge, "dir": sgn, "train": dtr * sgn, "test": dte * sgn, "z": zte * sgn,
            "n": (int(hb.sum()), int((~hb).sum()))}


def survival(X: dict, Y: dict) -> dict:
    """{(feature, outcome): (A->B, B->A, loose, strict)}; X[half][feature] arrays, Y[half] array of sale / buy."""
    ha, hb = list(HALVES)
    out = {}
    for f in FEATURES:
        for o in OUTCOMES:
            ab = one_way(X[ha][f], Y[ha], X[hb][f], Y[hb], o)
            ba = one_way(X[hb][f], Y[hb], X[ha][f], Y[ha], o)
            loose = bool(ab and ba and ab["dir"] == ba["dir"] and ab["test"] > 0 and ba["test"] > 0)
            strict = bool(loose and ab["z"] >= Z_STRICT and ba["z"] >= Z_STRICT)
            out[(f, o)] = (ab, ba, loose, strict)
    return out


def _pct_rank(x: np.ndarray) -> np.ndarray:
    """Percentile rank in 0..1, ties averaged (NaN -> 0.5)."""
    out = np.full(len(x), 0.5)
    m = ~np.isnan(x)
    if m.sum() > 1:
        out[m] = (_ranks(x[m]) - 1) / (m.sum() - 1)
    return out


def _spearman(x: np.ndarray, y: np.ndarray) -> float:
    m = ~np.isnan(x)
    if m.sum() < 10:
        return 0.0
    a, b = _pct_rank(x[m]), _pct_rank(y[m])
    if a.std() == 0 or b.std() == 0:
        return 0.0
    return float(np.corrcoef(a, b)[0, 1])


def combined(X: dict, Y: dict) -> dict:
    """All features at once: signs from the training half's rank correlation with the trade, a unit-weighted
    score of percentile ranks on the test half; its rank correlation with the trade and AUCs for slide / pop."""
    ha, hb = list(HALVES)
    feats = [f for f in FEATURES if f != "sol60"]
    res = {}
    for tr, te in ((ha, hb), (hb, ha)):
        signs = {f: np.sign(_spearman(X[tr][f], Y[tr])) for f in feats}
        score = sum(signs[f] * (_pct_rank(X[te][f]) - 0.5) for f in feats) / len(feats)
        y = Y[te]
        rho = _spearman(score, y)
        sl, pp = y < SLIDE_BAR, y >= POP_BAR
        auc_s = -_mw(score[sl], score[~sl])[0] if 0 < sl.sum() < len(y) else 0.0
        auc_p = _mw(score[pp], score[~pp])[0] if 0 < pp.sum() < len(y) else 0.0
        res[te] = (rho, auc_s, auc_p)
    return res


def matrices(rows: list[dict], ret: np.ndarray | None = None, key: str = "f") -> tuple[dict, dict]:
    """X[half][feature] and Y[half] (sale / buy, or `ret` in the rows' order)."""
    X = {h: {f: np.array([r[key][f] for r in rows if r["set"] in sets], dtype=float) for f in FEATURES}
         for h, sets in HALVES.items()}
    return X, halves_y(rows, np.array([r["ret"] for r in rows]) if ret is None else ret)


def halves_y(rows: list[dict], y: np.ndarray) -> dict:
    return {h: y[[i for i, r in enumerate(rows) if r["set"] in sets]] for h, sets in HALVES.items()}


def shuffled(rows: list[dict], rng: np.random.Generator) -> np.ndarray:
    """The trades' outcomes permuted within each set (features stay with their coins)."""
    y = np.array([r["ret"] for r in rows])
    out = y.copy()
    for s in SET_NAME:
        idx = np.array([i for i, r in enumerate(rows) if r["set"] == s])
        if len(idx):
            out[idx] = y[rng.permutation(idx)]
    return out


# --------------------------------------------------------------------------------------------- reporting

def summ(y: np.ndarray) -> str:
    if not len(y):
        return "n=  0"
    return (f"n={len(y):3d} mean {y.mean() - 1:+6.1%} med {np.median(y) - 1:+6.1%} slide {(y < SLIDE_BAR).mean():4.0%} "
            f"pop {(y >= POP_BAR).mean():4.0%}")


def net(m: float, s: float, loss: float, cost: float) -> float:
    """A trade after costs: graduates' gross mean m with share s, never-graduates at `loss`."""
    return s * m + (1 - s) * loss - cost


def best_score(res: dict) -> tuple[float, tuple]:
    """The best test: the larger of min(z on B, z on A) over the tests whose two training halves agree."""
    best, key = -math.inf, None
    for k, (ab, ba, _l, _s) in res.items():
        if ab and ba and ab["dir"] == ba["dir"]:
            v = min(ab["z"], ba["z"])
            if v > best:
                best, key = v, k
    return best, key


def test_all(rows: list[dict], key: str, shuffles: int, label: str) -> dict:
    """The cross-fitted test of every feature and outcome, the shuffle baseline, the combined score."""
    X, Y = matrices(rows, key=key)
    res = survival(X, Y)
    ha, hb = list(HALVES)
    print(f"\n== {label}: {len(FEATURES)} features x {len(OUTCOMES)} outcomes = {len(FEATURES) * len(OUTCOMES)} tests. "
          f"Cut at the training half's median, better side picked there; the test half's difference (better side "
          f"minus the other) and its z. 'same way': both training halves pick the same side and both test halves "
          f"agree; 'STRICT': and z >= {Z_STRICT:g} on both test halves")
    print(f"   {'feature':<13}{'outcome':<7}{'test on B (fitted on A)':>32}{'test on A (fitted on B)':>32}  verdict")
    for (f, o), (ab, ba, loose, strict) in res.items():
        def cell(x):
            if x is None:
                return f"{'n/a':>32}"
            d = f"{x['test']:+.1%}" if o != "rank" else f"{x['test']:+.3f}"
            return (f"{('hi' if x['dir'] > 0 else 'lo') + ' better':>11} {d:>7} z{x['z']:+5.1f} "
                    f"n{x['n'][0]:>3}/{x['n'][1]:<3}")
        print(f"   {f:<13}{o:<7}{cell(ab)}{cell(ba)}  {'STRICT' if strict else 'same way' if loose else ''}")
    n_loose = sum(v[2] for v in res.values())
    n_strict = sum(v[3] for v in res.values())
    by_o = {o: (sum(res[(f, o)][2] for f in FEATURES), sum(res[(f, o)][3] for f in FEATURES)) for o in OUTCOMES}
    best, best_k = best_score(res)
    comb = combined(X, Y)
    rng = np.random.default_rng(SEED)
    sh = {"loose": [], "strict": [], "best": [], "o": {o: [] for o in OUTCOMES}, "comb": []}
    for _ in range(shuffles):
        Ys = halves_y(rows, shuffled(rows, rng))
        rs = survival(X, Ys)
        sh["loose"].append(sum(v[2] for v in rs.values()))
        sh["strict"].append(sum(v[3] for v in rs.values()))
        sh["best"].append(best_score(rs)[0])
        for o in OUTCOMES:
            sh["o"][o].append((sum(rs[(f, o)][2] for f in FEATURES), sum(rs[(f, o)][3] for f in FEATURES)))
        sh["comb"].append(combined(X, Ys))
    sl, ss, sb = np.array(sh["loose"]), np.array(sh["strict"]), np.array(sh["best"])
    print(f"   -- against {shuffles} shuffles (each set's trades shuffled among its coins, the features kept):")
    print(f"   same way: {n_loose} of {len(res)} (shuffled: mean {sl.mean():.1f}, 95th pct {np.percentile(sl, 95):.0f}; "
          f"P(>= {n_loose}) = {(sl >= n_loose).mean():.3f})")
    print(f"   STRICT:   {n_strict} of {len(res)} (shuffled: mean {ss.mean():.1f}, 95th pct {np.percentile(ss, 95):.0f}; "
          f"P(>= {n_strict}) = {(ss >= n_strict).mean():.3f})")
    for o in OUTCOMES:
        a = np.array([x[0] for x in sh["o"][o]])
        b = np.array([x[1] for x in sh["o"][o]])
        print(f"      {OUTCOMES[o]:<30} same way {by_o[o][0]:2d} (shuffled {a.mean():4.1f}, P {(a >= by_o[o][0]).mean():.3f}); "
              f"STRICT {by_o[o][1]:2d} (shuffled {b.mean():4.1f}, P {(b >= by_o[o][1]).mean():.3f})")
    print(f"   the best single test: {best_k[0]} / {best_k[1]}, the smaller test z {best:+.2f}; the best of a shuffle "
          f"reaches that {(sb >= best).mean():.1%} of the time (shuffled best: median {np.median(sb):+.2f}, 95th pct "
          f"{np.percentile(sb, 95):+.2f})")
    print("   all features in one unit-weighted score (each feature's sign from the training half), on the test half:")
    for te in (hb, ha):
        rho, aus, aup = comb[te]
        s_ = np.array([c[te] for c in sh["comb"]])
        print(f"      test {te}: rank corr with the trade {rho:+.3f} (shuffles reach it {(s_[:, 0] >= rho).mean():.3f}), "
              f"slide AUC-0.5 {aus:+.3f} ({(s_[:, 1] >= aus).mean():.3f}), pop AUC-0.5 {aup:+.3f} "
              f"({(s_[:, 2] >= aup).mean():.3f})")
    return {"res": res, "X": X, "Y": Y, "n_strict": n_strict, "P_strict": float((ss >= n_strict).mean()),
            "P_loose": float((sl >= n_loose).mean()), "P_best": float((sb >= best).mean())}


def deep_dive(f: str, rows: list[dict], live: list[dict], tests: dict) -> None:
    """A surviving feature at the look (the bot's decision): per set, at the fill, level-free, live, after costs."""
    key = "f_look"
    res, X, Y = tests[key]["res"], tests[key]["X"], tests[key]["Y"]
    ha, hb = list(HALVES)
    print(f"\n-- {f} ({FEATURES[f]}), at the look")
    oks = [o for o in OUTCOMES if res[(f, o)][3]] or [o for o in OUTCOMES if res[(f, o)][2]]
    d0 = res[(f, oks[0])][0]["dir"]
    print("   at the look: " + "; ".join(f"{o} {'STRICT' if res[(f, o)][3] else 'same way' if res[(f, o)][2] else 'fails'}"
                                       for o in OUTCOMES)
          + "   | at the fill: " + "; ".join(
              f"{o} {'STRICT' if tests['f']['res'][(f, o)][3] else 'same way' if tests['f']['res'][(f, o)][2] else 'fails'}"
              for o in OUTCOMES))
    yall = np.array([r["ret"] for r in rows])
    xall = np.array([r[key][f] for r in rows])
    cut_all, ge = fit_cut(xall)
    print(f"   better side: {'high' if d0 > 0 else 'low'}; per set at the pooled median ({cut_all:.4g}):")
    for s, name in SET_NAME.items():
        m = np.array([r["set"] == s for r in rows]) & ~np.isnan(xall)
        hi_ = split(xall[m], cut_all, ge)
        good, bad = (hi_, ~hi_) if d0 > 0 else (~hi_, hi_)
        print(f"      {name:<15} better side {summ(yall[m][good])}   other {summ(yall[m][bad])}")
    kk = np.array([r["k"] for r in rows])
    Xk, Yk = matrices(rows, ret=kk, key=key)
    abk = one_way(Xk[ha][f], Yk[ha], Xk[hb][f], Yk[hb], "rank")
    bak = one_way(Xk[hb][f], Yk[hb], Xk[ha][f], Yk[ha], "rank")
    if abk and bak:
        print(f"   the sale over P instead of over the buy (a cheaper buy's arithmetic taken out), rank: test B "
              f"{abk['test']:+.3f} (z {abk['z']:+.1f}, {'hi' if abk['dir'] > 0 else 'lo'} better), test A {bak['test']:+.3f} "
              f"(z {bak['z']:+.1f}, {'hi' if bak['dir'] > 0 else 'lo'} better)")
    # out of sample: each test half split at the other half's cut
    good_y, bad_y = [], []
    for tr, te in ((ha, hb), (hb, ha)):
        cut, ge2 = fit_cut(X[tr][f])
        m = ~np.isnan(X[te][f])
        hi2 = split(X[te][f][m], cut, ge2)
        g_, b_ = (hi2, ~hi2) if d0 > 0 else (~hi2, hi2)
        good_y += list(Y[te][m][g_])
        bad_y += list(Y[te][m][b_])
    gy, by = np.array(good_y), np.array(bad_y)
    mg, mb = gy.mean() - 1, by.mean() - 1
    print(f"   out of sample (both test halves pooled): better side {summ(gy)}; other {summ(by)}")
    # live: never-graduates on each side
    xl = np.array([r[key][f] for r in live])
    okl = ~np.isnan(xl)
    hil = np.zeros(len(live), dtype=bool)
    hil[okl] = split(xl[okl], cut_all, ge)
    shares = {}
    for lab, sel in (("better", (hil if d0 > 0 else ~hil) & okl), ("other", (~hil if d0 > 0 else hil) & okl)):
        grp = [r for r, k in zip(live, sel) if k]
        gr = [r["ret"] for r in grp if r["grad"]]
        shares[lab] = (len(gr), len(grp))
        print(f"   live, {lab} side: {len(grp)} buys, {len(gr)} graduated"
              + (f"; graduates {summ(np.array(gr))}" if gr else ""))
    for lab, sel in (("better", (hil if d0 > 0 else ~hil) & okl), ("other", (~hil if d0 > 0 else hil) & okl)):
        ev = sorted(r["ret"] for r, k in zip(live, sel) if k)
        if ev:
            print(f"      live every buy, never-graduates included, {lab} side: mean {st.mean(ev) - 1:+.1%}, median "
                  f"{st.median(ev) - 1:+.1%}" + (f", without its best {st.mean(ev[:-1]) - 1:+.1%}" if len(ev) > 1 else ""))
    print("      the never-graduates: " + ", ".join(
        f"{(r['symbol'] or r['mint'][:6])[:10]} {r[key][f]:.3g}" for r in live if not r["grad"])
          + (f"; {int((~okl).sum())} live buys without a value" if (~okl).sum() else ""))
    nb_, ng_ = len(by), len(gy)
    print("   after costs (graduates' gross from the out-of-sample split above; never-graduates' loss; per 100 buys,"
          " in stakes):")
    for loss in (LOSS_LIVE, LOSS_OLD):
        for cost in (COST_BOOK, COST_REAL):
            for lab, sg, sb_ in (("both sides 85% graduating", GRAD_LIVE, GRAD_LIVE),
                                 ("live split's shares", shares["better"][0] / max(1, shares["better"][1]),
                                  shares["other"][0] / max(1, shares["other"][1]))):
                a, b = net(mg, sg, loss, cost), net(mb, sb_, loss, cost)
                print(f"      loss {loss:+.0%}, costs {cost:.1%}, {lab} ({sg:.0%} / {sb_:.0%}): better {a:+.1%} a trade, "
                      f"other {b:+.1%}; all {(ng_ * a + nb_ * b) / (ng_ + nb_) * 100:+.1f}, skip the other "
                      f"{ng_ * a / (ng_ + nb_) * 100:+.1f}, half size on it {(ng_ * a + 0.5 * nb_ * b) / (ng_ + nb_) * 100:+.1f}")
            print(f"      loss {loss:+.0%}, costs {cost:.1%}: break-even graduation share: better side "
                  f"{(cost - loss) / (mg - loss):.0%}, other {(cost - loss) / (mb - loss):.0%}, everything "
                  f"{(cost - loss) / ((ng_ * mg + nb_ * mb) / (ng_ + nb_) - loss):.0%}")


def main() -> None:
    global Z_STRICT
    ap = argparse.ArgumentParser()
    ap.add_argument("--shuffles", type=int, default=N_SHUFFLE)
    ap.add_argument("--z", type=float, default=Z_STRICT, help="the test z both halves need for 'STRICT'")
    args = ap.parse_args()
    Z_STRICT = args.z
    t_start = time.time()

    rows = replay_sets123()
    r4, info4 = replay_set4()
    rows += r4
    live = live_buys()
    print("== trades (the bot's full rule, longwin_study.run V4 at the nominal level; graduates, before costs)")
    for s, name in SET_NAME.items():
        y = np.array([r["ret"] for r in rows if r["set"] == s])
        print(f"   {name:<15} {summ(y)}")
    n, m_, md = info4["rule_coins"]
    print(f"   set 4: {info4['censored']} more buys left out (candles start above 60% after creation: no trigger); "
          f"holdout_check.rule_coins (90-s sight) on the same set: {n} trades, mean {m_:+.1%}, median {md:+.1%}")
    for h, sets in HALVES.items():
        y = np.array([r["ret"] for r in rows if r["set"] in sets])
        print(f"   half {h:<13} {summ(y)}")
    gl = [r for r in live if r["grad"]]
    print(f"   live watches (sanity only): {len(live)} buys, {len(gl)} graduated; graduates "
          f"{summ(np.array([r['ret'] for r in gl]))}; never-graduates "
          + ", ".join(f"{r['ret'] - 1:+.0%}" for r in live if not r["grad"]))
    miss = {f: sum(math.isnan(r["f"][f]) for r in rows) for f in FEATURES}
    print("   features missing (too young, or no candles that far back / no volume): "
          + ", ".join(f"{f} {k}" for f, k in miss.items() if k))
    yo = np.array([r["ret"] for r in rows if r["f"]["young"]])
    print(f"   one-buy launches (under 60 s old at the fill; too few to split): {summ(yo)}; live "
          f"{sum(r['f']['young'] for r in live):.0f} bought, {sum(r['f']['young'] and r['grad'] for r in live):.0f} graduated")

    tests = {"f": test_all(rows, "f", args.shuffles, "features at the FILL"),
             "f_look": test_all(rows, "f_look", args.shuffles, "the same features at the LOOK, 7 s earlier (when the "
                                                                "bot decides)")}
    st_fill = sorted({f for (f, o), v in tests["f"]["res"].items() if v[3]})
    st_look = sorted({f for (f, o), v in tests["f_look"]["res"].items() if v[3]})
    print(f"\n== STRICT at the fill: {', '.join(st_fill) or 'none'}; at the look: {', '.join(st_look) or 'none'}")
    look_rows = [r["f_look"] for r in rows]
    if len(st_look) > 1:
        print("   rank correlations among them at the look (all four sets):")
        for a in st_look:
            xa = np.array([x[a] for x in look_rows])
            print(f"      {a:<12}" + " ".join(f"{_spearman_pair(xa, np.array([x[b] for x in look_rows])):+.2f}"
                                            for b in st_look))
    for f in st_look:
        deep_dive(f, rows, live, tests)
    print(f"\n({time.time() - t_start:.0f} s)")


def _spearman_pair(a: np.ndarray, b: np.ndarray) -> float:
    m = ~np.isnan(a) & ~np.isnan(b)
    return float(np.corrcoef(_ranks(a[m]), _ranks(b[m]))[0, 1]) if m.sum() > 10 else math.nan


if __name__ == "__main__":
    main()
