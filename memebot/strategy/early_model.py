"""Test E120's rule: the early model, 120 s after the scanner first sees a coin (registered Nov 15, the owner's "A";
research/PAPER_TESTS_NOV15.md; frozen from research/quant/strat-wild: wild.py's features, finalists.py's
`wild_early_gbm`, models/early_look_gbm.txt).

NOT RUNNING. This file is the rule only (features, decision, exits), in plain Python, and it reproduces the
research's 516 discovery trades (research/e120_parity.py). It has no live driver, because the bot has no live source
for what the features need: every curve trade of the coin (its time, SOL, side and the price after it) from 15 min
before its first trade at 60% to first sight + 120 s. The curve feed gives one state a slot from ~25% up, not trades;
reading them from the chain costs about 100 Helius credits a coin (~1,000 transactions), ~1.0-1.4M credits a month
for every coin the scanner sees: more than the free plan's whole budget. The owner decides (PAPER_TESTS_NOV15.md,
"How it runs", E120). Nothing in the engine imports this file.

THE RULE (every number a constant below)
- At q = first sight + 120 s the model scores the coin from `tape_features` (the coin's own last 10 minutes of price
  and flow, each read as a 1-second grid of the seconds that are over), `market_features` (triggers, 85% sightings
  and graduations of the last hour) and `regime_features` (BOOST's own last 10 and 30 closed trades, a minute old).
- Buy when the forecast is above ENTER and the price is at most TOP of the graduation price, with fewer than CAP
  paper positions open. Filled on the curve LATENCY_S later.
- Sell: after the graduation, the hybrid (at g+30 s sell if the pool is under 1.1x the graduation price, else at
  g+300 s); on the curve, by 59 min after the trigger (or 2 h after the decision, if sooner).
"""

from __future__ import annotations

import bisect
import math
from pathlib import Path

from .gbm_text import TextGBM, f32
from .paper_tests import LATENCY_S, OPEN, G, close

TEST = "e120"
AT_S, ENTER, TOP, CAP = 120.0, 0.0, 0.97, 2            # research/quant/strat-wild/finalist_config.json
POLL_S, LAG_S = 5.0, 1.0
HYB_AT_S, HYB_X, SALE_S = 30.0, 1.1, 300.0
STOP_S, EARLY_END_S = 7200.0, 3540.0
EARLY_SPAN_S = 1500.0
GRID_BEFORE_S = 900.0
WINDOWS = (5, 15, 30, 60, 120, 300, 600)
FLOW_W = (10, 30, 60, 120, 300)
PATH_K, PATH_STEP, SHAPE_K = 24, 5, 16
ACTIVE_S = 1800.0
MODEL = Path(__file__).resolve().parents[2] / "research" / "quant" / "strat-wild" / "models" / "early_look_gbm.txt"
NAN = math.nan


def decision_time(seen_ts: float) -> float:
    """First sight + 120 s, on the scanner's 5-s grid."""
    return math.ceil(seen_ts / POLL_S) * POLL_S + AT_S


def decides(coin: dict, g: float | None = None) -> bool:
    """Whether the coin gets its decision at all: still inside the research's early window then, and its curve not
    complete LATENCY_S ahead of it."""
    first = math.ceil(coin["seen_ts"] / POLL_S) * POLL_S
    end = min(first + EARLY_SPAN_S, coin["t60"] + EARLY_END_S - 600.0)
    if g is not None:
        end = min(end, g - LATENCY_S)
    return first + AT_S < end


def _log(a: float, b: float) -> float:
    """log(a / b) as numpy gives it: NaN in, NaN out; nothing raises."""
    if a != a or b != b:
        return NAN
    try:
        r = a / b
    except ZeroDivisionError:
        return NAN if a == 0 else math.copysign(math.inf, a)
    if r != r or r < 0:
        return NAN
    return -math.inf if r == 0 else math.log(r) if r != math.inf else math.inf


def tape_features(coin: dict, trades: list, q: float) -> dict:
    """wild.coin_features at one decision time. coin: t60, seen_ts, seen_px, seen_high, created (or None), t85 (or
    None), tape_vol, tape_n. trades: (ts, price after the trade, SOL, is_buy) in order."""
    t60 = coin["t60"]
    s0 = int(math.floor(t60 - GRID_BEFORE_S))
    i = max(int(q - LAG_S) - s0, 0)
    n = i + 1
    last = [NAN] * n
    bv, sv, nb, ns, mb = [0.0] * n, [0.0] * n, [0.0] * n, [0.0] * n, [0.0] * n
    seed = NAN
    for ts, px, sol, is_buy in trades:
        if ts < s0:
            seed = px
            continue
        k = int(math.floor(ts)) - s0
        if k >= n:
            continue                          # a trade after the decision's second: not the bot's to see
        last[k] = px
        if is_buy:
            bv[k] += sol
            nb[k] += 1.0
            if sol > mb[k]:
                mb[k] = sol
        else:
            sv[k] += sol
            ns[k] += 1.0
    if seed == seed and last[0] != last[0]:
        last[0] = seed
    p = last
    for j in range(1, n):
        if p[j] != p[j]:
            p[j] = p[j - 1]

    def cum(xs):
        out, t = [], 0.0
        for v in xs:
            t += v
            out.append(t)
        return out

    cbv, csv, cnb, cns = cum(bv), cum(sv), cum(nb), cum(ns)
    lp = [math.log(v) if v == v and v > 0 else NAN for v in p]
    r = [0.0] + [0.0 if (lp[j] != lp[j] or lp[j - 1] != lp[j - 1]) else lp[j] - lp[j - 1] for j in range(1, n)]
    cr, cr2 = cum(r), cum([v * v for v in r])

    def win(c, at, w):
        return c[at] - (c[at - w] if at - w >= 0 else 0.0)

    def idx(t):
        return min(max(int(t) - s0, 0), n - 1)

    px = p[i]
    f = {"x": px / G}
    for w in WINDOWS:
        f[f"lr{w}"] = _log(px, p[max(i - w, 0)])
    for w in FLOW_W:
        b, s = win(cbv, i, w), win(csv, i, w)
        f[f"bv{w}"], f[f"sv{w}"], f[f"net{w}"] = b, s, b - s
        f[f"nb{w}"], f[f"ns{w}"] = win(cnb, i, w), win(cns, i, w)
        f[f"bshare{w}"] = b / max(b + s, 1e-9)
    f["avgbuy300"] = f["bv300"] / max(f["nb300"], 1)
    for w in (60, 300):
        s1, s2 = win(cr, i, w), win(cr2, i, w)
        f[f"vol{w}"] = math.sqrt(max(s2 / w - (s1 / w) ** 2, 0))
    since = [v for v in p[idx(t60):i + 1] if v == v]
    f["dd_hi"] = _log(px, max(since)) if since else NAN
    last5 = [v for v in p[max(i - 299, 0):i + 1] if v == v]
    f["up_from_lo300"] = _log(px, min(last5)) if last5 else NAN
    f["dn_from_hi300"] = _log(max(last5), px) if last5 else NAN
    f["maxbuy60"] = max(mb[max(i - 59, 0):i + 1])
    f["since_t60"] = q - t60
    t85 = coin.get("t85")
    known = t85 is not None and t85 == t85 and t85 + LAG_S <= q
    f["since_t85"] = q - t85 if known else NAN
    f["climb_s"] = t85 - t60 if known else NAN
    f["since_seen"] = q - coin["seen_ts"]
    created = coin.get("created")
    f["age"] = q - (created if created is not None and created == created else t60)
    f["tape_vol"], f["tape_n"] = coin["tape_vol"], float(coin["tape_n"])
    f["seen_x"] = coin["seen_px"] / G
    f["seen_below"] = 1 - coin["seen_px"] / coin["seen_high"] if coin["seen_high"] else 0.0
    for k in range(1, PATH_K + 1):
        f[f"p{k}"] = _log(p[max(i - k * PATH_STEP, 0)], px)
        j = max(i - (k - 1) * PATH_STEP, 0)
        f[f"f{k}"] = win(cbv, j, PATH_STEP) - win(csv, j, PATH_STEP)
    t0 = coin["seen_ts"]
    for k in range(SHAPE_K):
        f[f"s{k}"] = _log(p[idx(t0 - LAG_S + k / SHAPE_K * (q - t0))], G)
    return f


def tape_stats(trades: list, t60: float) -> tuple[float, int]:
    """(SOL traded, trades) in the 5 minutes before the first trade at 60% (the coin row's tape_vol, tape_n)."""
    rows = [sol for ts, _px, sol, _b in trades if t60 - 300 <= ts < t60]
    return sum(rows), len(rows)


def _count(xs: list, lo: float, hi: float) -> float:
    return float(bisect.bisect_right(xs, hi) - bisect.bisect_right(xs, lo))


class Market:
    """The market's state the model reads: every coin of the scanner's universe (the last day or so), by its first
    trade at 60% (t60), its first 85% (t85, or None) and its graduation (g, or None). Sorted once; a count at q
    reads only what had happened by q - 1 s."""

    def __init__(self, coins: list[tuple]) -> None:
        self.t60 = sorted(c[0] for c in coins)
        self.t85 = sorted(c[1] + LAG_S for c in coins if c[1] is not None)
        self.g = sorted(c[2] for c in coins if c[2] is not None)
        act = [(c[1] + LAG_S, min(c[2] if c[2] is not None else math.inf, c[1] + LAG_S + ACTIVE_S))
               for c in coins if c[1] is not None]
        self.act_s, self.act_e = sorted(a for a, _ in act), sorted(e for _, e in act)

    def features(self, q: float) -> dict:
        f = {"m_trig60": _count(self.t60, q - 3600, q - LAG_S), "m_trig15": _count(self.t60, q - 900, q - LAG_S),
             "m_85_60": _count(self.t85, q - 3600, q - LAG_S), "m_grad15": _count(self.g, q - 900, q - LAG_S),
             "m_grad60": _count(self.g, q - 3600, q - LAG_S),
             "m_active": float(bisect.bisect_right(self.act_s, q - LAG_S) - bisect.bisect_right(self.act_e, q - LAG_S))}
        f["m_gradrate"] = f["m_grad60"] / max(f["m_85_60"], 1)
        return f


class Regime:
    """BOOST's own closed buys, (exit time, net % at the audited costs): their mean, wins and jackpots over the last
    10 and 30 closed a minute or more before the decision. Trades closed in the same instant keep the order they
    are given in (which of them is the 10th back decides the window)."""

    def __init__(self, closed: list[tuple]) -> None:
        closed = sorted(closed, key=lambda c: c[0])
        self.ox = [c[0] for c in closed]
        self.ocr, self.ocw, self.ocj = [0.0], [0.0], [0.0]
        for _, r in closed:
            self.ocr.append(self.ocr[-1] + min(max(r, -100.0), 300.0))
            self.ocw.append(self.ocw[-1] + (r > 0))
            self.ocj.append(self.ocj[-1] + (r >= 100))

    def features(self, q: float) -> dict:
        f = {}
        k = bisect.bisect_right(self.ox, q - 60)
        for n in (10, 30):
            lo = max(k - n, 0)
            cnt = max(k - lo, 1)
            for name, c in (("mean", self.ocr), ("win", self.ocw), ("jack", self.ocj)):
                f[f"r_{name}{n}"] = (c[k] - c[lo]) / cnt if k > 0 else NAN
        return f


def decide(model: TextGBM, features: dict) -> tuple[float, bool]:
    """(the forecast, buy?): a forecast above ENTER at a price at most TOP of the graduation price."""
    pred = model.predict_named(features)
    return pred, pred > ENTER and f32(features["x"]) <= f32(TOP)


class Held:
    """One paper position's exits, driven as late_curve.Held is: `clock`, `hybrid`, `graduated` answer with a sale
    (reason, decision time, its number) or None; the driver reads the price LATENCY_S later and hands it back."""

    def __init__(self, rec: dict, t60: float, latency: float = LATENCY_S) -> None:
        self.rec, self.latency = rec, latency
        self.q = rec["look_at"]
        self.stop_at = min(self.q + STOP_S, t60 + EARLY_END_S)
        self.g: float | None = rec.get("g")
        self.phase = "pool" if self.g is not None else "curve"
        self.judged = False
        self.sale = 0
        self.selling = False

    @property
    def open(self) -> bool:
        return self.rec["status"] == OPEN

    def _sell(self, why: str, at: float) -> tuple[str, float, int]:
        self.selling = True
        self.sale += 1
        return why, at, self.sale

    def graduated(self, g: float) -> None:
        if self.open and self.phase == "curve":
            self.phase, self.g, self.selling = "pool", g, False
            self.sale += 1
            self.rec["g"] = g

    def clock(self, t: float):
        if not self.open or self.selling:
            return None
        if self.phase == "curve" and t >= self.stop_at:
            return self._sell("stop", self.stop_at)
        if self.phase == "pool" and self.judged and t >= self.g + SALE_S:
            return self._sell("sale300", self.g + SALE_S)
        return None

    def hybrid(self, pool_px: float | None):
        """At g+30 s, with the pool's price just before it (None: no price yet, the coin is held to g+300)."""
        if not self.open or self.phase != "pool" or self.judged:
            return None
        self.judged = True
        if pool_px is not None and pool_px < HYB_X * G:
            return self._sell("hybrid30", self.g + HYB_AT_S)
        return None

    def curve_fill(self, sale: tuple, px: float | None, complete: bool, t: float) -> bool:
        why, decided, n = sale
        if not self.open or n != self.sale or self.phase != "curve":
            return False
        if complete:
            self.graduated(t)
            return False
        close(self.rec, why, t, px, "curve", decided)
        return True

    def pool_fill(self, sale: tuple, px: float | None, t: float) -> bool:
        why, decided, n = sale
        if not self.open or n != self.sale:
            return False
        close(self.rec, why, t, px, "amm", decided)
        return True
