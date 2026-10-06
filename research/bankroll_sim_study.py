"""What should a month of BOOST look like from 0.8 SOL, and how far can the trade size grow? (Oct 6, bankroll study)

Builds on Ideas #193 (lottery-sized bets), #199 (paper trades through the kill switch) and #228 (`memebot
size-check`, which resamples our own shadow trades one by one). This one uses the 1-second prices of every coin
our rule would have bought (research/holdout_check.py's rule_coins: graduates only, sold at 300 s, before costs),
keeps their order in time, and lets the bot hold only 2 BOOST positions at once:

  1. Monte Carlo of 30 and 90 days from 0.8 SOL at the real sizing and risk rules
     - block bootstrap: the days are rebuilt from whole hour-blocks of the data (an hour's coins move together),
       each coin at a random second of its hour (as recorded, which coin finds both slots taken is fixed by
       seconds that won't repeat: Oct 5-6's 20x coin came minutes after two others and would have been missed)
     - the bot sees every rule coin less the small-buy skip (~9% at random, Ideas #198/#203; the candles can't
       apply it) and buys one only while fewer than 2 positions are open (strategies.boost.max_positions and the
       profile's max_positions_per_strategy). A graduate holds its slot from the fill to the 300 s sale (median
       ~345 s); a coin that never graduates holds it until the 2-hour curve time stop (exit_overrides.boost). That
       gives the main case, ~130-200 trades a day; 24 and 60 a day (the bot seeing fewer coins) are checks, 3 slots
       and never-graduates freed after 10 min are the alternatives
     - coins that never graduate arrive at random at 10% of the coins (5 / 15 / 20% as a check), losing ~88% (gross
       0.04-0.22x of the buy)
     - costs: the book's 6.1% round trip and the realistic 4.6% (research/COSTS.md, SideCosts at 0.053 SOL), and
       our own price impact from first principles (part 2)
     - sizing (memebot/risk/manager.py size_position, `init --bankroll 0.8` profile): risk_per_trade_pct 2 /
       sizing_stop_pct 30 = 6.7% of equity (0.053 SOL at 0.8), capped at 15% and 0.12 SOL, a 0.04 SOL floor,
       0.032 SOL reserve; the profit vault sweeps half of every profit once 0.048 SOL is pending and the account is
       above its start (portfolio/vault.py). The ending bankroll is trading account + vault. A trade's result counts
       at its buy (a never-graduate crashes within seconds, and the risk equity counts a position that is down at
       its value)
     - risk: daily loss limit 8% (no new buys until the next day), kill switch at a 25% drawdown from the peak
       (stops everything for the rest of the period; nobody resets it). "ignored": neither, and no floor (the
       strategy itself); "real": both obeyed, and the floor; "daily only": the daily limit without the kill
       switch; "paper bot": what the paper account shows (no pauses, small trades raised to the floor)
     - the kill switch against the jackpots; a month without 10x+ coins; the size vs the kill switch level; how long
       paper takes to tell a +X% edge from zero at this variance
  2. Capacity: our own price impact at 0.05-5 SOL a trade
     - buy on the curve: pump.fun's constant product (30 virtual SOL x 1.073B virtual tokens, memebot/constants.py)
       puts x = 115.005 x sqrt(level) virtual SOL in the curve at our fill (~106 SOL at 85%); a buy of S SOL
       gets tokens worth S / (1 + S/x) at the pre-trade price, and can't buy more than the 115.005 - x SOL left
       before the curve completes
     - sale into the PumpSwap pool at 300 s: the pool opens with the curve's 85 SOL against 206.9M tokens and
       stays a constant product with the BOOST's virtual SOL inside it (checked on the coins of data/agent with
       every trade from graduation: price x tokens in the pool matched sqrt(85 x 206.9M x price) within 3%), so at
       300 s the SOL side is Q = 85 x sqrt(price / graduation price), ~80-110 SOL for most coins, ~30 for a crashed
       one, ~370 for a 20x. Selling tokens worth V at the spot price returns Q x V / (Q + V): an impact of
       V / (Q + V). V grows with the multiple and Q only with its square root, so the jackpots lose the most
     - the book's fees and slippage per side are kept; its crude impact terms are replaced by the above
  3. A month in plain words

Data: data/cliff (Oct 4-5), data/cliff_oct6 (Oct 5-6), data/cliff_oct7 (Oct 6), and as another regime our paper
week's 169 shadow trades (research/shadow_oct2.csv, Sept 25 - Oct 2, never-graduates included, re-costed from the
book's 7.7% at the time). Fixed random seed.

  python research/bankroll_sim_study.py --cliff data/cliff data/cliff_oct6 data/cliff_oct7 [--sims 1000]

Result (Oct 6; 417 rule coins over 45 h; book costs unless noted; 45 hours, so a guide, not a forecast):
  - 2 slots take ~111 trades a day (101-133 on the three real timelines), not 130-213: a coin that never graduates
    holds its slot for the 2-hour time stop. 3 slots ~152; never-graduates out at 10 min ~177; both ~206.
  - A trade averages +12.8% (realistic +14.5%), +5.5% without the two 10x+ coins; by day +13.7% / +6.1% / +20.3%
    (Oct 5-6: -7.8% without its 20x coin, which 2 slots would have missed on the real timeline).
  - Today's settings (6.7% a trade, 25% kill switch, 8% daily limit): the kill switch trips in every month, a median
    2 days in, and real money's month ends at a median 0.87 SOL (10th-90th 0.59-1.92), 43% below the start.
    Traded through: 16 SOL (10.7-21.9, mostly in the vault) if Oct 4-6 repeats, 0.9 (47% below the start) on Oct
    5-6's coins alone. The 8% daily limit would fire ~21 days a month. The switch doesn't pick bad moments (10x+
    coins come at the usual rate after a trip); it removes every ticket after it.
  - 2% a trade with a 50% kill switch trips in ~4% of months: median 4.9 SOL (3.3-6.7); its 8% daily limit still
    fires ~11 days a month (15%: ~4 days, median 5.9).
  - Capacity: the edge halves at ~1.1-1.3 SOL a trade and is gone at ~2.7-3.2 SOL; under 0.25 SOL our impact
    costs under 0.6 points.
  - Paper at ~111 a day: a +10% edge clears mean - 1 SE in ~5 days (95%: ~10 days), +5% in ~4 weeks (~6 weeks).
"""

from __future__ import annotations

import argparse
import bisect
import csv
import json
import math
import sys
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).parent))
from holdout_check import FILL_S, LOOK_S, rule_coins  # noqa: E402
from memebot.config import ExecutionConfig  # noqa: E402
from memebot.constants import PUMP_COMPLETE_VIRTUAL_SOL, PUMP_CURVE_K, PUMP_GRADUATION_REAL_SOL  # noqa: E402
from memebot.risk.costs import CostModel  # noqa: E402
from memebot.strategy.boost import SideCosts  # noqa: E402

SEED = 20261006
XG = PUMP_COMPLETE_VIRTUAL_SOL          # 115.005 virtual SOL in the curve when it completes
Q0 = PUMP_GRADUATION_REAL_SOL           # ~85 SOL: the PumpSwap pool's SOL side when it opens
GP_END = XG ** 2 / PUMP_CURVE_K         # the curve's last price (4.11e-7 SOL a token): where the pool opens
REF_SIZE = 0.053                        # the bot's size at 0.8 SOL
NG_LO, NG_HI = 0.04, 0.22               # a never-graduate's gross multiple: uniform, mean 0.13 (~-88% net)
NG_LEVEL = 0.88                         # entry level assumed for never-graduates (the rule coins' median ~0.90)
NG_HOLD_S = 120 * 60                    # a never-graduate holds its slot until the 2-hour curve time stop
SKIP_Q = 0.91                           # the small-buy skip removes 5-13% of the buys: kept at random
GRAD_HOLD_S = 345.0                     # a graduate's slot time when the data has none (the paper week)
SHADOW_CSV = Path(__file__).parent / "shadow_oct2.csv"


# ---------------------------------------------------------------------------------------------------------------
# data

@dataclass
class Pool:
    """Trades to resample: gross multiple at the sale, entry level, never-graduate flag, slot time, hour-block."""
    name: str
    m: np.ndarray
    level: np.ndarray
    ng: np.ndarray
    hold: np.ndarray        # seconds the trade holds a position slot
    hour: np.ndarray        # 0..H-1, data hours with no trade dropped (gaps between downloads)
    frac: np.ndarray        # buy time inside the hour (0..1)
    H: int

    @property
    def per_hour(self) -> float:
        return len(self.m) / self.H

    def without(self, keep: np.ndarray, name: str) -> "Pool":
        return make_pool(name, self.m[keep], self.level[keep], self.ng[keep], self.hold[keep],
                         self.hour[keep] * 3600.0 + self.frac[keep] * 3600.0)


def make_pool(name: str, m, level, ng, hold, t) -> Pool:
    t = np.asarray(t, float)
    h_raw = ((t - t.min()) // 3600).astype(int)
    used = np.unique(h_raw)
    remap = {h: i for i, h in enumerate(used)}
    hour = np.array([remap[h] for h in h_raw])
    frac = (t - t.min()) / 3600.0 - h_raw
    return Pool(name, np.asarray(m, float), np.asarray(level, float), np.asarray(ng, bool), np.asarray(hold, float),
                hour, frac, len(used))


def load_rule_coins(folders: list[Path]) -> list[dict]:
    """rule_coins plus each coin's mint, buy time and curve level (same selection; checked against it)."""
    out, seen = [], set()
    for folder in folders:
        ref = rule_coins(folder)
        rows = []
        for f in folder.glob("*.json"):
            d = json.loads(f.read_text())
            cs = sorted({c[0]: c for c in d.get("candles") or []}.values())
            g = d.get("g")
            if not cs or not g or d.get("boost_mode") == "NONE" or g - d["created_ms"] / 1000 < 60:
                continue
            curve = [c for c in cs if c[0] < g]
            if not curve:
                continue
            gp = curve[-1][2]
            ts = [c[0] for c in cs]

            def at(t):
                i = bisect.bisect_right(ts, t) - 1
                return cs[i][2] if i >= 0 else None
            t85 = next((t for t, _, c in curve if t >= g - 90 and c >= 0.85 * gp), None)
            if t85 is None or g - t85 < LOOK_S + FILL_S:
                continue
            e = at(t85 + LOOK_S + FILL_S)
            if not e or not at(g + 300):
                continue
            # where our fill sits on the curve: against its completion price when the coin uses the standard curve
            # (the last 1 s close before graduation is ~2% under it: the completing buy isn't in it)
            std = 0.8 <= gp / GP_END <= 1.02
            curve_level = min(0.995, e / GP_END if std else 0.98 * e / gp)
            rows.append({"mint": d["mint"], "g": g, "buy_t": t85 + LOOK_S + FILL_S, "sale": at(g + 300) / e,
                         "level": e / gp, "curve_level": curve_level, "folder": folder.name})
        rows.sort(key=lambda r: r["g"])
        assert [(r["g"], round(r["sale"], 9)) for r in rows] == [(r["g"], round(r["sale"], 9)) for r in ref], \
            f"{folder}: selection differs from holdout_check.rule_coins"
        for r in rows:
            if r["mint"] not in seen:
                seen.add(r["mint"])
                out.append(r)
    return sorted(out, key=lambda r: r["g"])


def shadow_pool() -> Pool | None:
    """Our paper week (Sept 25 - Oct 2): the rule's 169 closed shadow trades, back to gross multiples from the
    shadow book's costs at the time (0.07 SOL, PumpPortal route: 7.7% a round trip)."""
    if not SHADOW_CSV.exists():
        return None
    old = SideCosts.from_model(CostModel(ExecutionConfig(router="auto", priority_fee_sol=0.0002)), 0.07, 150.0, 0.0002)
    m, lv, ng, t = [], [], [], []
    for r in csv.DictReader(SHADOW_CSV.open()):
        if r["bought_by_rule"] != "True" or r["closed"] != "True" or not r["ret_pct"]:
            continue
        amm = r["graduated"] == "True"
        side = old.sell_amm_pct if amm else old.sell_curve_pct
        gross = (1 + float(r["ret_pct"]) / 100 + old.fixed_pct / 100) / ((1 - old.buy_pct / 100) * (1 - side / 100))
        m.append(max(gross, 0.0))
        lv.append(float(r["buy_fill_frac"]) if r.get("buy_fill_frac") else NG_LEVEL)
        ng.append(not amm)
        t.append(datetime.strptime(r["time_utc"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp())
    if not m:
        return None
    hold = np.where(ng, NG_HOLD_S, GRAD_HOLD_S)
    return make_pool("paper week (Sept 25-Oct 2 shadow trades)", m, lv, ng, hold, t)


# ---------------------------------------------------------------------------------------------------------------
# costs and price impact

@dataclass
class Costs:
    name: str
    pb: float         # curve buy: fees + slippage, fraction (price impact excluded)
    ps: float         # PumpSwap sale
    psc: float        # curve sale (a never-graduate)
    fixed_sol: float  # network fees + token account, a round trip


def costs(kind: str) -> Costs:
    """SideCosts at the bot's 0.053 SOL, without the model's crude impact terms (added from first principles)."""
    cm = CostModel(ExecutionConfig())
    sc = SideCosts.from_model(cm, REF_SIZE) if kind == "book" else SideCosts.realistic(cm, REF_SIZE)
    curve_imp, amm_imp = min(10.0, 100.0 * REF_SIZE / 60.0), 100.0 * REF_SIZE / (85.0 + REF_SIZE)
    return Costs(f"{kind} {sc.round_trip_pct:.1f}%", (sc.buy_pct - curve_imp) / 100, (sc.sell_amm_pct - amm_imp) / 100,
                 (sc.sell_curve_pct - curve_imp) / 100, sc.fixed_pct * REF_SIZE / 100)


def back_per_sol(m, level, ng, size, c: Costs, detail: bool = False):
    """SOL back per SOL put in (net of every cost), with our own price impact on the curve buy and on the sale.
    Arrays broadcast. detail=True also returns (buy impact, sale impact, share of the buy that fit the curve)."""
    m, level, ng, size = (np.asarray(a, float) for a in (m, level, ng, size))
    sp = size * (1 - c.pb)                               # SOL that goes into the curve
    xe = XG * np.sqrt(np.clip(level, 0.25, 0.995))       # the curve's virtual SOL at our fill
    room = np.maximum(XG - xe, 1e-6)                     # SOL left before the curve completes
    fill = np.minimum(sp, room)
    v_entry = fill / (1 + fill / xe)                     # our tokens at the pre-buy price
    v = v_entry * m                                      # ...at the sale's spot price
    q = np.where(ng > 0, xe * np.sqrt(m), Q0 * np.sqrt(np.maximum(m * level, 1e-9)))
    side = np.where(ng > 0, c.psc, c.ps)
    back = q * v / (q + v) * (1 - side) + (sp - fill)
    out = (back - c.fixed_sol) / size
    if detail:
        return out, 1 - v_entry / np.maximum(fill, 1e-12), v / (q + v), fill / sp
    return out


def mix_mean(m: np.ndarray, c: Costs, p_ng: float, size: float = REF_SIZE, level=None) -> float:
    lv = np.full(len(m), 0.9) if level is None else level
    grad = float(np.mean(back_per_sol(m, lv, 0, size, c))) - 1
    ng = float(np.mean(back_per_sol(np.linspace(NG_LO, NG_HI, 41), NG_LEVEL, 1, size, c))) - 1
    return (1 - p_ng) * grad + p_ng * ng


def mix(pool: Pool, c: Costs, p_ng: float, size: float) -> float:
    """A trade's average net return: the pool's own never-graduates, or `p_ng` of them mixed in."""
    if pool.ng.any():
        return float(np.mean(back_per_sol(pool.m, pool.level, pool.ng, size, c))) - 1
    return mix_mean(pool.m, c, p_ng, size, pool.level)


# ---------------------------------------------------------------------------------------------------------------
# paths: block bootstrap of hour-blocks, then the position cap

@dataclass
class Paths:
    m: np.ndarray       # (runs, trades) gross multiple, float32
    level: np.ndarray
    ng: np.ndarray      # bool
    day: np.ndarray     # int16, 9999 on padding
    valid: np.ndarray   # bool

    def per_day(self, days: int) -> float:
        return float((self.valid & (self.day < days)).sum() / len(self.m) / days)


def make_paths(rng, pool: Pool, runs: int, days: int, q: float, p_ng: float, cap: int | None = 2,
               block_h: int = 1, ng_hold: float = NG_HOLD_S, chunk: int = 250) -> Paths:
    """Each run: days x 24 hours, built from runs of `block_h` consecutive data hours (circular). Each coin of a
    drawn hour is seen with chance `q` (Poisson multiplicity above 1: resampling with replacement); never-graduates
    arrive at random on top, `p_ng` of the coins seen (a pool with its own never-graduates mixes no more in). The
    bot buys a coin only while fewer than `cap` positions are open (None: no cap)."""
    order = np.argsort(pool.hour * 2.0 + pool.frac, kind="stable")
    counts = np.bincount(pool.hour, minlength=pool.H)
    ptr = np.concatenate([[0], np.cumsum(counts)])
    lam = 0.0 if pool.ng.any() else q * pool.per_hour * p_ng / (1 - p_ng)
    n_hours = days * 24
    seqs = []
    for c0 in range(0, runs, chunk):
        cands = []
        for _ in range(min(chunk, runs - c0)):
            nb = -(-n_hours // block_h)
            hrs = ((rng.integers(0, pool.H, nb)[:, None] + np.arange(block_h)) % pool.H).ravel()[:n_hours]
            cnt = counts[hrs]
            tot = int(cnt.sum())
            idx = order[np.repeat(ptr[hrs] - np.cumsum(cnt) + cnt, cnt) + np.arange(tot)]
            sim_h = np.repeat(np.arange(n_hours), cnt)
            mult = (rng.random(tot) < q).astype(int) if q <= 1 else rng.poisson(q, tot)
            idx, sim_h = np.repeat(idx, mult), np.repeat(sim_h, mult)
            # a random time inside its hour: which coin finds both slots taken depends on the exact seconds between
            # coins, which won't repeat (kept as recorded, Oct 5-6's 20x coin came minutes after two others and
            # was blocked in almost every draw); the hour's count of coins is kept
            t = (sim_h + rng.random(len(idx))) * 3600.0
            m, lv, ng, hold = pool.m[idx], pool.level[idx], pool.ng[idx], pool.hold[idx]
            if lam > 0:
                k = rng.poisson(lam, n_hours)
                tn = (np.repeat(np.arange(n_hours), k) + rng.random(int(k.sum()))) * 3600.0
                t = np.concatenate([t, tn])
                m = np.concatenate([m, rng.uniform(NG_LO, NG_HI, len(tn))])
                lv = np.concatenate([lv, np.full(len(tn), NG_LEVEL)])
                ng = np.concatenate([ng, np.ones(len(tn), bool)])
                hold = np.concatenate([hold, np.full(len(tn), ng_hold)])
            hold = np.where(ng, np.minimum(hold, ng_hold), hold)
            o = np.argsort(t, kind="stable")
            cands.append((t[o], m[o], lv[o], ng[o], hold[o]))
        n, width = len(cands), max(len(c[0]) for c in cands)
        T = np.full((n, width), np.inf)
        Hd = np.zeros((n, width))
        for r, c in enumerate(cands):
            T[r, :len(c[0])], Hd[r, :len(c[0])] = c[0], c[4]
        taken = np.isfinite(T)
        if cap:
            ends = np.full((n, cap), -np.inf)
            rows = np.arange(n)
            for k in range(width):
                b = T[:, k]
                j = ends.argmin(axis=1)
                free = (ends[rows, j] <= b) & np.isfinite(b)
                ends[rows[free], j[free]] = b[free] + Hd[free, k]
                taken[:, k] = free
        for r, c in enumerate(cands):
            sel = taken[r, :len(c[0])]
            seqs.append((c[1][sel], c[2][sel], c[3][sel], (c[0][sel] // 86400).astype(np.int16)))
    width = max(len(s[0]) for s in seqs)
    P = Paths(np.ones((runs, width), np.float32), np.full((runs, width), 0.9, np.float32),
              np.zeros((runs, width), bool), np.full((runs, width), 9999, np.int16), np.zeros((runs, width), bool))
    for r, (m, lv, ng, d) in enumerate(seqs):
        k = len(m)
        P.m[r, :k], P.level[r, :k], P.ng[r, :k], P.day[r, :k], P.valid[r, :k] = m, lv, ng, d, True
    return P


def q_for(pool: Pool, per_day: float, p_ng: float, cap: int | None = 2) -> float:
    """The share of the coins the bot must see to end up with `per_day` trades a day under the cap."""
    rng = np.random.default_rng(SEED + 1)
    q = per_day * (1 - (0 if pool.ng.any() else p_ng)) / (pool.per_hour * 24)
    for _ in range(3):
        q = min(3.0, q * per_day / max(1e-9, make_paths(rng, pool, 100, 7, q, p_ng, cap).per_day(7)))
    return q


def timeline_rate(buy_t: np.ndarray, hold: np.ndarray, cap: int | None, q: float, p_ng: float,
                  ng_hold: float = NG_HOLD_S, reps: int = 20) -> tuple[float, float]:
    """On the real timeline (no resampling): (buys a day, graduates bought a day) with `cap` slots."""
    rng = np.random.default_rng(SEED + 2)
    span_d = (buy_t.max() - buy_t.min()) / 86400
    tot, grads = 0, 0
    for _ in range(reps):
        keep = rng.random(len(buy_t)) < q
        ev = [(b, h, False) for b, h in zip(buy_t[keep], hold[keep])]
        n_ng = rng.poisson(keep.sum() * p_ng / (1 - p_ng)) if p_ng else 0
        ev += [(b, ng_hold, True) for b in rng.uniform(buy_t.min(), buy_t.max(), n_ng)]
        ev.sort()
        ends: list[float] = []
        for b, h, is_ng in ev:
            ends = [x for x in ends if x > b]
            if cap is None or len(ends) < cap:
                ends.append(b + h)
                tot += 1
                grads += not is_ng
    return tot / reps / span_d, grads / reps / span_d


def blocked_jackpots(coins: list[dict], cap: int = 2, at_least: float = 10.0) -> list[str]:
    """On the real timeline, every rule coin bought while a slot is free (no skip, no never-graduates): was each
    10x+ coin bought?"""
    out = []
    for name in sorted({c["folder"] for c in coins}):
        ends: list[float] = []
        for c in sorted((c for c in coins if c["folder"] == name), key=lambda c: c["buy_t"]):
            ends = [x for x in ends if x > c["buy_t"]]
            free = len(ends) < cap
            if free:
                ends.append(c["g"] + 300)
            if c["sale"] >= at_least:
                out.append(f"{name} {c['sale']:.0f}x {'bought' if free else 'blocked (both slots taken)'}")
    return out


# ---------------------------------------------------------------------------------------------------------------
# the account

@dataclass
class Rules:
    bankroll: float = 0.8
    frac: float = 2.0 / 30.0      # risk_per_trade_pct / sizing_stop_pct
    max_pct: float = 0.15         # max_position_pct
    max_sol: float = 0.12         # max_position_sol (0.8 SOL profile)
    min_sol: float = 0.04         # min_position_sol
    reserve: float = 0.032        # reserve_sol
    daily: float = 0.08           # daily_loss_limit_pct
    kill: float | None = 0.25     # max_drawdown_pct (None: off)
    sweep: bool = True            # profit vault: 50% of each profit, batches of 0.048+, only above the start
    min_sweep: float = 0.048


@dataclass
class Result:
    wealth: np.ndarray        # trading account + vault at the end
    mdd: np.ndarray           # deepest drawdown of the trading account from its peak
    trip_k: np.ndarray        # index of the trade that tripped (or would have tripped) the kill switch, -1 none
    trip_day: np.ndarray
    dl_days: np.ndarray       # days the daily loss limit fired (or would have)
    trades: np.ndarray        # trades taken
    big10: np.ndarray         # 10x+ coins taken
    account: np.ndarray       # the trading account alone at the end


def simulate(P: Paths, c: Costs, R: Rules, days: int, kill: bool = True, daily: bool = True,
             floor: str = "skip") -> Result:
    """Trade the paths in order from R.bankroll. kill / daily: obey the kill switch / the daily loss limit (both are
    tracked either way). floor: a size under min_position_sol is skipped ("skip", real money), raised to it while
    the cash allows ("raise", the paper bot), or traded as it is ("none", the floor lowered)."""
    runs, width = P.m.shape
    eq = np.full(runs, R.bankroll)
    peak, day_start = eq.copy(), eq.copy()
    vault, pending = np.zeros(runs), np.zeros(runs)
    cur_day = np.full(runs, -1)
    halted, tripped = np.zeros(runs, bool), np.zeros(runs, bool)
    mdd = np.zeros(runs)
    trip_k, trip_day = np.full(runs, -1), np.full(runs, -1)
    dl_days, trades, big10 = np.zeros(runs, int), np.zeros(runs, int), np.zeros(runs, int)
    for k in range(width):
        d = P.day[:, k]
        v = P.valid[:, k] & (d < days)
        if not v.any():
            if (P.day[:, k] >= days).all():
                break
            continue
        new = v & (d != cur_day)
        cur_day[new], day_start[new], halted[new] = d[new], eq[new], False
        size = np.minimum.reduce([eq * R.frac, eq * R.max_pct, np.full(runs, R.max_sol), eq - R.reserve])
        if floor == "raise":
            size = np.where((size < R.min_sol) & (eq - R.reserve >= R.min_sol), R.min_sol, size)
        act = v & ((size >= R.min_sol) if floor == "skip" else (size > 0))
        if daily:
            act &= ~halted
        if kill:
            act &= ~tripped
        if not act.any():
            continue
        sz = np.where(act, size, 1.0)
        pnl = np.where(act, sz * (back_per_sol(P.m[:, k], P.level[:, k], P.ng[:, k], sz, c) - 1), 0.0)
        eq += pnl
        trades += act
        big10 += act & (P.m[:, k] >= 10) & ~P.ng[:, k]
        if R.sweep:
            pending += np.where(pnl > 0, pnl * 0.5, 0.0)
            amt = np.minimum(pending, np.maximum(0.0, eq - R.bankroll))
            amt = np.minimum(amt, np.maximum(0.0, eq - R.reserve - 0.02))
            amt = np.where((pending >= R.min_sweep) & (amt >= R.min_sweep), amt, 0.0)
            eq -= amt
            vault += amt
            pending -= amt
            peak -= amt
            day_start -= amt
        peak = np.maximum(peak, eq)
        dd = 1 - eq / peak
        mdd = np.maximum(mdd, dd)
        if R.kill is not None:   # tripped (or, when not obeyed, would have)
            hit = act & (dd >= R.kill) & ~tripped
            trip_k[hit], trip_day[hit] = k, d[hit]
            tripped |= hit
        dl = act & ~halted & (1 - eq / np.maximum(day_start, 1e-12) >= R.daily)
        dl_days += dl
        halted |= dl
    return Result(eq + vault, mdd, trip_k, trip_day, dl_days, trades, big10, eq)


def pct(a, p) -> float:
    return float(np.percentile(a, p))


def row(label: str, res: Result, R: Rules, days: int) -> str:
    w = res.wealth
    trip = (res.mdd >= (R.kill or 0.25)).mean()
    days_to = np.where(res.trip_k >= 0, res.trip_day + 1, np.nan)
    when = f"{np.nanmedian(days_to):5.0f}" if np.isfinite(days_to).any() else f"{'-':>5}"
    return (f"  {label:<40} {np.median(w):6.2f} {pct(w, 10):6.2f} {pct(w, 90):6.2f}  {(w < R.bankroll).mean():5.0%}"
            f"  {trip:6.0%} {when}  {res.dl_days.mean() * 30 / days:5.1f}  {(res.dl_days > 0).mean():5.0%}"
            f"  {np.median(res.trades) / days:5.0f}")


HEAD = (f"  {'':<40} {'median':>6} {'10th':>6} {'90th':>6}  {'<0.8':>5}  {'DD25%+':>6} {'day':>5}  {'DL/mo':>5}"
        f"  {'DL 1+':>5}  {'tr/d':>5}")
LEGEND = ("  ending bankroll in SOL (trading account + vault); <0.8: months ending below the start; DD25%+: the "
          "trading "
          "account fell 25% from a peak (the kill switch trips); day: the median day it did; DL/mo: days a month the "
          "8% daily loss limit fires (would fire, when ignored); DL 1+: months with one or more; tr/d: trades a day")


# ---------------------------------------------------------------------------------------------------------------
# sections

def data_section(coins: list[dict], pool: Pool, book: Costs, real: Costs, p_ng: float) -> None:
    g = np.array([c["g"] for c in coins])
    span_h = (g.max() - g.min()) / 3600
    counts = np.bincount(pool.hour)
    m = pool.m
    print(f"== Data: {len(coins)} rule coins (graduates), "
          f"{datetime.fromtimestamp(g.min(), timezone.utc):%b %d %H:%M} - "
          f"{datetime.fromtimestamp(g.max(), timezone.utc):%b %d %H:%M} UTC ({span_h:.0f} h, {pool.H} hour-blocks) ==")
    print(f"  slot time from the fill to the 300 s sale: median {np.median(pool.hold):.0f} s; a never-graduate holds "
          f"its slot {NG_HOLD_S / 60:.0f} min (time stop)")
    print(f"  {'':<12} {'coins':>5} {'a day':>6} {'avg sale':>8} {'median':>7} {'best':>6} {'a trade':>8} "
          f"{'w/o best':>8}"
          f" | bought a day: {'2 slots, grads only':>19} {'2 slots':>8} {'3 slots':>8} {'2, ng 10 min':>12}")
    for name in sorted({c["folder"] for c in coins}):
        sub = [c for c in coins if c["folder"] == name]
        s = np.array([c["sale"] for c in sub])
        bt = np.array([c["buy_t"] for c in sub])
        hd = np.array([c["g"] + 300 - c["buy_t"] for c in sub])
        per_day = len(sub) / ((bt.max() - bt.min()) / 86400)
        r_grad = timeline_rate(bt, hd, 2, 1.0, 0.0)[0]
        r2 = timeline_rate(bt, hd, 2, SKIP_Q, p_ng)[0]
        r3 = timeline_rate(bt, hd, 3, SKIP_Q, p_ng)[0]
        r2f = timeline_rate(bt, hd, 2, SKIP_Q, p_ng, ng_hold=600)[0]
        print(f"  {name:<12} {len(sub):5d} {per_day:6.0f} {s.mean():7.2f}x {np.median(s):6.2f}x {s.max():5.1f}x "
              f"{mix_mean(s, book, p_ng):+8.1%} {mix_mean(np.sort(s)[:-1], book, p_ng):+8.1%} | "
              f"{'':>13}{r_grad:6.0f} {r2:8.0f} {r3:8.0f} {r2f:12.0f}")
    print(f"  (a trade: net at {book.name} with {p_ng:.0%} never-graduates at -88%; bought a day: on the real "
          f"timeline, "
          f"\"grads only\" = every rule coin, no skip, no never-graduates; the others keep {SKIP_Q:.0%} of the coins "
          f"(small-buy skip) and add {p_ng:.0%} never-graduates)")
    print(f"  the 10x+ coins with 2 slots on the real timeline: {'; '.join(blocked_jackpots(coins))}")
    ladder = ", ".join(f"{t}x+ {(m >= t).sum()} ({(m >= t).mean() * 100:.1f} per 100)" for t in (2, 3, 5, 10))
    print(f"  ladder (gross, at 300 s): {ladder}; losing at the sale {(m < 1).mean():.0%}")
    big = np.bincount(pool.hour, weights=(m >= 3).astype(float), minlength=pool.H)
    exp = counts * (m >= 3).mean()
    disp = ((big - exp) ** 2 / np.maximum(exp, 1e-9)).sum() / max(1, pool.H - 1)
    hourly = np.array([m[pool.hour == h].mean() for h in range(pool.H)])
    prev3 = np.array([hourly[max(0, h - 3):h].mean() for h in range(3, pool.H)])
    from scipy.stats import spearmanr
    rho, p = spearmanr(prev3, big[3:])
    print(f"  clustering: 3x+ coins per hour vs chance, dispersion {disp:.2f} (1 = random, above = clustered); "
          f"hourly average multiple lag-1 autocorrelation {np.corrcoef(hourly[:-1], hourly[1:])[0, 1]:+.2f}; "
          f"a bad 3 hours vs 3x+ coins in the next hour: rank correlation {rho:+.2f} (p {p:.2f})")
    for c in (book, real):
        net = back_per_sol(m, pool.level, pool.ng, REF_SIZE, c) - 1
        print(f"  a trade at {c.name} (0.053 SOL, {p_ng:.0%} never-graduates): average "
              f"{mix(pool, c, p_ng, REF_SIZE):+.1%},"
              f" graduates' median {np.median(net):+.1%}, without the best coin "
              f"{mix_mean(np.sort(m)[:-1], c, p_ng):+.1%}, without the 10x+ coins "
              f"{mix_mean(m[m < 10], c, p_ng):+.1%}")


def jackpot_line(P: Paths, days: int = 30) -> str:
    v = P.valid & (P.day < days) & ~P.ng
    per = {t: (v & (P.m >= t)).sum(axis=1) for t in (3, 5, 10)}
    return (f"  jackpots a month at this rate: 3x+ {per[3].mean():.0f}, 5x+ {per[5].mean():.1f}, "
            f"10x+ {per[10].mean():.1f} "
            f"(none in {(per[10] == 0).mean():.0%} of months)")


def kill_vs_jackpots(P: Paths, real: Result, ign: Result, days: int) -> None:
    runs = len(real.wealth)
    k = np.arange(P.m.shape[1])[None, :]
    valid = P.valid & (P.day < days)
    grad = valid & ~P.ng
    tr = real.trip_k >= 0
    after = valid & (k > real.trip_k[:, None]) & tr[:, None]
    base3 = (grad & (P.m >= 3)).sum() / valid.sum() * 100
    base10 = (grad & (P.m >= 10)).sum() / valid.sum() * 100
    a3 = (after & ~P.ng & (P.m >= 3)).sum() / max(1, after.sum()) * 100
    a10 = (after & ~P.ng & (P.m >= 10)).sum() / max(1, after.sum()) * 100
    before = valid & (k <= real.trip_k[:, None]) & (P.day >= real.trip_day[:, None] - 1) & tr[:, None]
    b3 = (before & ~P.ng & (P.m >= 3)).sum() / max(1, before.sum()) * 100
    n_day = max(1, round(valid.sum() / runs / days))      # a day's worth of trades
    win = valid & tr[:, None] & (k > real.trip_k[:, None]) & (k <= real.trip_k[:, None] + n_day)
    hit24 = (win & ~P.ng & (P.m >= 10)).any(axis=1)[tr].mean() if tr.any() else float("nan")
    any24 = 1 - (1 - base10 / 100) ** n_day
    left10 = (after & ~P.ng & (P.m >= 10)).any(axis=1)[tr].mean() if tr.any() else float("nan")
    when = np.median(real.trip_day[tr]) + 1 if tr.any() else float("nan")
    print(f"  Does the kill switch stop us just before the jackpots? It trips in {tr.mean():.0%} of months, a median "
          f"{when:.0f} days in.")
    print(f"    3x+ coins per 100 trades: {base3:.1f} overall, {b3:.1f} in the day up to a trip (the drought that "
          f"causes it), {a3:.1f} after it; 10x+: {base10:.2f} overall, {a10:.2f} after.")
    print(f"    a 10x+ coin in the day's worth of trades after the trip ({n_day}): {hit24:.0%} of tripped months (any "
          f"{n_day} trades: {any24:.0%}); in the rest "
          f"of the month: {left10:.0%}. After a trip the jackpots come at the usual rate: the switch doesn't pick a "
          f"bad moment, it removes every ticket after it.")
    print(f"    tripped months: real money ends at {np.median(real.wealth[tr]):.2f} SOL (median) vs "
          f"{np.median(ign.wealth[tr]):.2f} traded through; {(ign.wealth[tr] > real.wealth[tr]).mean():.0%} of them "
          f"would have ended higher without the switch")


def power_section(rng, pool: Pool, c: Costs, p_ng: float, sims: int,
                  cases: list[tuple[str, float, int | None]]) -> None:
    print(f"\n== How long until paper tells an edge from zero ({c.name}, {p_ng:.0%} never-graduates, the trade mix "
          f"shifted to each edge) ==")
    checks = (1, 2, 3, 4, 5, 7, 10, 14, 21, 28, 42, 56, 84, 112)
    for label, q, cap in cases:
        P = make_paths(rng, pool, sims, checks[-1], q, p_ng, cap)
        rate = P.per_day(checks[-1])
        r = np.where(P.valid, back_per_sol(P.m, P.level, P.ng, REF_SIZE, c) - 1, np.nan)
        mu, sd = np.nanmean(r), np.nanstd(r)
        print(f"  {label} ({rate:.0f} trades a day): one trade averages {mu:+.1%}, standard deviation {sd:.0%}")
        for z, bar in ((1.645, "95% sure (mean - 1.645 SE > 0)"), (1.0, "the bot's bar (mean - 1 SE > 0)")):
            cells = []
            for edge in (0.0, 0.05, 0.10, 0.15, 0.20):
                x = r + (edge - mu)
                found, shares = None, []
                for dd in checks:
                    xs = np.where(P.day < dd, x, np.nan)
                    n = np.sum(~np.isnan(xs), axis=1)
                    se = np.nanstd(xs, axis=1, ddof=1) / np.sqrt(np.maximum(n, 2))
                    share = float(np.mean(np.nanmean(xs, axis=1) - z * se > 0))
                    shares.append(share)
                    if found is None and share >= 0.8:
                        found = dd
                if edge == 0:
                    cells.append(f"0%: false alarm {shares[checks.index(28)]:.0%} at 4 weeks")
                else:
                    n_norm = ((z + 0.8416) * sd / edge) ** 2
                    cells.append(f"+{edge:.0%}: {f'{found} d' if found else f'>{checks[-1]} d'} "
                                 f"(formula {n_norm / rate:.0f} d, {n_norm:.0f} trades)")
            print(f"    4 runs in 5 clear {bar}: " + "; ".join(cells))


def pool_depth_check(folder: Path) -> str:
    """Checks the pool model on coins with every trade from graduation (research/boost_agent_study.py's data/agent):
    tokens in the pool = 206.9M minus net buys since it opened, so its SOL side (virtual SOL included) is price x
    tokens; the model says sqrt(85 SOL x 206.9M x price). Returns the largest gap at 5 / 60 / 150 / 250 / 300 s."""
    b0 = 1_000_000_000 - 793_100_000
    gaps, n = [], 0
    for f in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        d = json.loads(f.read_text())
        tr = sorted(d.get("trades") or [], key=lambda t: (t["slot"], t["idx"]))
        if len(tr) < 10 or tr[0]["ts"] - d["g"] > 2:
            continue    # the download doesn't reach back to the pool's opening
        if tr[0]["is_buy"] and tr[0]["sol"] > 2 and \
                tr[0]["sol"] / tr[0]["tokens"] < 0.95 * tr[1]["sol"] / tr[1]["tokens"]:
            tr = tr[1:]   # the buy that completed the curve
        n += 1
        tokens, marks = b0, {}
        for t in tr:
            tokens += -t["tokens"] if t["is_buy"] else t["tokens"]
            for mark in (5, 60, 150, 250, 300):
                if t["ts"] - d["g"] <= mark:
                    marks[mark] = (tokens, t["sol"] / t["tokens"])
        gaps += [abs(px * tk / math.sqrt(Q0 * b0 * px) - 1) for tk, px in marks.values()]
    return (f"pool model checked on {n} coins with every trade since graduation (data/agent): price x tokens in the "
            f"pool vs sqrt(85 SOL x 206.9M x price), largest gap {max(gaps):.1%}" if gaps else
            "pool model: no data/agent coins to check it on")


def capacity_section(pool: Pool, book: Costs, real: Costs, p_ng: float, rate: float) -> None:
    m, lv = pool.m, pool.level
    sizes = (0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0)
    room = XG - XG * np.sqrt(np.clip(lv, 0.25, 0.995))
    qs = Q0 * np.sqrt(m * lv)
    print(f"\n== 2. Capacity: our own price impact as the trade grows (rule coins, {p_ng:.0%} never-graduates) ==")
    print(f"  curve at our fill: {np.median(XG - room):.0f} virtual SOL (median), {np.median(room):.1f} SOL left "
          f"before "
          f"it completes (10th pct {pct(room, 10):.1f}); pool SOL side at 300 s {np.median(qs):.0f} SOL median "
          f"({pct(qs, 10):.0f}-{pct(qs, 90):.0f}), {qs[m.argmax()]:.0f} for the {m.max():.0f}x coin")
    print("  " + pool_depth_check(Path(__file__).resolve().parents[1] / "data" / "agent"))
    print(f"  {'size':>6} {'buy imp':>8} {'sale imp':>9} {'$-wtd sale':>10} {'fits curve':>10} {'>half room':>10} "
          f"{'book a trade':>13} {'realistic':>10} {'w/o 10x+':>9} {'SOL/trade':>10} {f'SOL/d at {rate:.0f}':>11} "
          f"{'best coin':>9}")
    base = {c.name: mix(pool, c, p_ng, REF_SIZE) for c in (book, real)}
    no10 = pool.without(pool.m < 10, "")
    best = int(np.argmax(m))
    for s in sizes:
        _, bi, si, fit = back_per_sol(m, lv, 0, s, book, detail=True)
        wsi = float(np.sum(si * m) / np.sum(m))
        b, rr, wo = mix(pool, book, p_ng, s), mix(pool, real, p_ng, s), mix(no10, book, p_ng, s)
        top = back_per_sol(m[best], lv[best], 0, s, book) - 1
        top0 = back_per_sol(m[best], lv[best], 0, 0.001, replace(book, fixed_sol=0.0)) - 1
        print(f"  {s:6.2f} {np.mean(bi):8.2%} {np.mean(si):9.2%} {wsi:10.2%} {np.mean(fit):10.0%} "
              f"{np.mean(s * (1 - book.pb) > room / 2):10.0%} {b:+13.1%} {rr:+10.1%} {wo:+9.1%} {s * b:+10.4f} "
              f"{s * b * rate:+11.2f} {top / top0 - 1:+9.0%}")
    grid = np.geomspace(0.02, 20, 400)
    for c in (book, real):
        e = np.array([mix(pool, c, p_ng, s) for s in grid])
        half = grid[np.argmax(e <= base[c.name] / 2)] if (e <= base[c.name] / 2).any() else float("nan")
        zero = grid[np.argmax(e <= 0)] if (e <= 0).any() else float("nan")
        top_s = grid[np.argmax(grid * e)]
        print(f"  {c.name}: {base[c.name]:+.1%} a trade at 0.053 SOL; the edge halves at ~{half:.1f} SOL and is gone "
              f"at ~{zero:.1f} SOL; profit in SOL a trade peaks at ~{top_s:.1f} SOL "
              f"({top_s * mix(pool, c, p_ng, top_s):+.3f})")
    print(f"  (buy / sale imp: our own price impact, average coin; $-wtd: the sale's impact weighted by the coin's "
          f"value, where the profit is; fits curve: the share of the buy the curve could still sell; >half room: coins "
          f"our buy would push more than halfway to graduation; a trade: average with {p_ng:.0%} never-graduates; "
          f"SOL/d: at {rate:.0f} trades a day if the edge held; best coin: the {m.max():.0f}x coin's profit vs at a "
          f"tiny size)")
    print("  Not in the numbers: the bot's own caps (risk.max_pool_share_pct 1.5% of the curve's 2 x ~108 SOL = "
          "~3.2 SOL, max_position_sol); sandwich bots, which start to touch buys over ~0.3 SOL (research/COSTS.md); "
          "and "
          "the farmers: 1-16 SOL of selling lands in the 20 s around 300 s (COSTS.md), so from ~1 SOL our sale is a "
          "visible share of the exit, and our own buy moves a coin from 85% to ~88% of graduation at 2 SOL, ~93% at 5. "
          "Whether the farmers would then sell earlier, front-run us or avoid our coins can't be known from this data; "
          "it can only be measured by trading bigger.")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cliff", nargs="+", required=True, help="folders of research/boost_cliff_study.py downloads")
    ap.add_argument("--sims", type=int, default=1000)
    args = ap.parse_args()
    rng = np.random.default_rng(SEED)
    folders = [Path(f) for f in args.cliff if Path(f).is_dir() and any(Path(f).glob("*.json"))]
    skipped = [f for f in args.cliff if Path(f) not in folders]
    coins = load_rule_coins(folders)
    if len(coins) < 50:
        print(f"only {len(coins)} rule coins")
        return
    pool = make_pool("rule coins", [c["sale"] for c in coins], [c["curve_level"] for c in coins],
                     np.zeros(len(coins), bool), [c["g"] + 300 - c["buy_t"] for c in coins],
                     [c["buy_t"] for c in coins])
    book, real = costs("book"), costs("realistic")
    P_NG, sims, s2 = 0.10, args.sims, args.sims
    if skipped:
        print(f"(no data yet in {', '.join(skipped)}: left out)")
    data_section(coins, pool, book, real, P_NG)

    R = Rules()
    ign = dict(kill=False, daily=False, floor="none")     # the strategy itself: no pauses, no floor
    P90 = make_paths(rng, pool, sims, 90, SKIP_Q, P_NG, cap=2)
    rate = P90.per_day(30)
    print(f"\n== 1. From {R.bankroll} SOL: every rule coin the bot sees, at most 2 at once ({rate:.0f} trades a day), "
          f"{P_NG:.0%} never graduate, {sims} runs, hour-blocks ==")
    print(f"  sizing: {R.frac:.1%} of the trading account (0.053 SOL at 0.8), at most {R.max_pct:.0%} and "
          f"{R.max_sol} SOL, floor {R.min_sol} SOL, reserve {R.reserve}; profit vault on; daily loss limit "
          f"{R.daily:.0%}, kill switch {R.kill:.0%}")
    print("  ignored    = kill switch and daily limit ignored, no floor: the strategy itself at 6.7% a trade")
    print("  real       = both obeyed, as real money does (the kill switch stops the rest of the period; a trade under "
          "the 0.04 SOL floor is skipped)")
    print("  daily only = the daily loss limit obeyed, the kill switch off (no floor)")
    print("  paper bot  = what the paper account shows: no pauses, a trade under the floor raised to 0.04 SOL")
    print(LEGEND)
    print(jackpot_line(P90))
    base = {}
    for c in (book, real):
        print(f"  -- {c.name} round trip --")
        print(HEAD)
        for days in (30, 90):
            res_ign = simulate(P90, c, R, days, **ign)
            res_real = simulate(P90, c, R, days)
            print(row(f"{days} days, ignored", res_ign, R, days))
            print(row(f"{days} days, real", res_real, R, days))
            print(row(f"{days} days, daily only", simulate(P90, c, R, days, kill=False, floor="none"), R, days))
            print(row(f"{days} days, paper bot", simulate(P90, c, R, days, kill=False, daily=False, floor="raise"),
                      R, days))
            base[(c.name, days)] = (res_ign, res_real)
    stuck = simulate(P90, book, R, 30, kill=False, daily=False, floor="skip")
    print(f"  the 0.04 SOL floor is a second kill switch: 6.7% of the account is under it once the account is under "
          f"0.60 SOL, and real money skips those buys; with both pauses off, "
          f"{(stuck.account * R.frac < R.min_sol).mean():.0%}"
          f" of months ({book.name}) end stuck there")

    # more slots, or never-graduates out of their slot sooner
    print(f"\n  More slots, or the never-graduates' slot freed sooner (same coins; {s2} runs; book = 6.1%, "
          f"real = 4.6%):")
    print(HEAD)
    P3 = make_paths(rng, pool, sims, 90, SKIP_Q, P_NG, cap=3)
    alt = [("3 slots", P3), ("2 slots, never-grad out 10 min",
                             make_paths(rng, pool, s2, 30, SKIP_Q, P_NG, cap=2, ng_hold=600)),
           ("3 slots, never-grad out 10 min", make_paths(rng, pool, s2, 30, SKIP_Q, P_NG, cap=3, ng_hold=600)),
           ("no cap", make_paths(rng, pool, s2, 30, SKIP_Q, P_NG, cap=None))]
    for label, P in alt:
        for c in (book, real):
            tag = c.name.split()[0]
            print(row(f"{label}, {tag}, ignored", simulate(P, c, R, 30, **ign), R, 30))
            print(row(f"{label}, {tag}, real", simulate(P, c, R, 30), R, 30))
    for c in (book, real):
        print(row(f"3 slots, 90 days, {c.name}, ignored", simulate(P3, c, R, 90, **ign), R, 90))
    print(f"  (3 slots: {P3.per_day(30):.0f} trades a day; a never-graduate's loss is the same, only its slot time "
          f"changes; Ideas #216's 'dead coin' exit would also lift its result)")

    ign30, real30 = base[(book.name, 30)]
    print()
    kill_vs_jackpots(P90, real30, ign30, 30)

    # months without 10x+ coins
    pool_no10 = pool.without(pool.m < 10, "no 10x+ coins")
    Pn = make_paths(rng, pool_no10, s2, 30, SKIP_Q, P_NG, cap=2)
    print(f"\n  Months without 10x+ coins (the data has {(pool.m >= 10).sum()} in {len(pool.m)}; at {rate:.0f} "
          f"trades a "
          f"day a month without one is rare, so the data is replayed without them):")
    print(HEAD)
    for c in (book, real):
        print(row(f"no 10x+, {c.name}, ignored", simulate(Pn, c, R, 30, **ign), R, 30))
        print(row(f"no 10x+, {c.name}, real", simulate(Pn, c, R, 30), R, 30))
    print(f"  a trade without the 10x+ coins: {mix(pool_no10, book, P_NG, REF_SIZE):+.1%} ({book.name}), "
          f"{mix(pool_no10, real, P_NG, REF_SIZE):+.1%} ({real.name})")

    # sensitivity, 30 days
    print(f"\n  Checks, 30 days ({s2} runs each):")
    print(HEAD)
    for per_day in (24, 60):
        q = q_for(pool, per_day, P_NG, 2)
        P = make_paths(rng, pool, s2, 30, q, P_NG, cap=2)
        for c in (book, real):
            print(row(f"{per_day} a day, {c.name}, ignored", simulate(P, c, R, 30, **ign), R, 30))
            print(row(f"{per_day} a day, {c.name}, real", simulate(P, c, R, 30), R, 30))
    for p_ng in (0.05, 0.15, 0.20):
        P = make_paths(rng, pool, s2, 30, SKIP_Q, p_ng, cap=2)
        for c in (book, real):
            print(row(f"never-grad {p_ng:.0%}, {c.name}, ignored", simulate(P, c, R, 30, **ign), R, 30))
            print(row(f"never-grad {p_ng:.0%}, {c.name}, real", simulate(P, c, R, 30), R, 30))
    regimes = [pool.without(np.array([cc["folder"] == f for cc in coins]), f"only {f}")
               for f in sorted({cc["folder"] for cc in coins})]
    sh = shadow_pool()
    if sh is not None:
        regimes.append(sh)
    for rp in regimes:
        q = SKIP_Q if not rp.ng.any() else q_for(rp, rate, P_NG, 2)
        P = make_paths(rng, rp, s2, 30, q, P_NG, cap=2)
        print(f"  {rp.name} ({len(rp.m)} trades; {mix(rp, book, P_NG, REF_SIZE):+.1%} a trade at {book.name}; "
              f"{P.per_day(30):.0f} a day)")
        for c in (book, real):
            print(row(f"   {c.name}, ignored", simulate(P, c, R, 30, **ign), R, 30))
            print(row(f"   {c.name}, real", simulate(P, c, R, 30), R, 30))
    P = make_paths(rng, pool, s2, 30, SKIP_Q, P_NG, cap=2, block_h=4)
    print(row(f"4-hour blocks, {book.name}, ignored", simulate(P, book, R, 30, **ign), R, 30))
    print(row(f"4-hour blocks, {book.name}, real", simulate(P, book, R, 30), R, 30))
    print(row(f"profile limits 10%/30%, {book.name}, real", simulate(P90, book, replace(R, daily=0.10, kill=0.30), 30),
              R, 30))
    print(row(f"no profit vault, {book.name}, ignored", simulate(P90, book, replace(R, sweep=False), 30, **ign), R, 30))
    print(row(f"no profit vault, {book.name}, real", simulate(P90, book, replace(R, sweep=False), 30), R, 30))
    print(row(f"no 0.12 SOL cap, {book.name}, ignored", simulate(P90, book, replace(R, max_sol=100.0), 30, **ign),
              R, 30))

    # size vs the kill switch, 30 days, real money (no floor, so small sizes trade)
    kills = (0.25, 0.30, 0.40, 0.50, None)
    print(f"\n  Size vs the kill switch (30 days, {rate:.0f} trades a day, {book.name}, daily limit 8% obeyed, floor "
          f"lowered to fit the size): share of months it trips, median ending bankroll, share below 0.8")
    print(f"  {'a trade':>8} {'SOL at 0.8':>10} | " + " | ".join(f"{'kill ' + (f'{k:.0%}' if k else 'off'):>20}"
                                                        for k in kills))
    for f in (0.01, 0.02, 0.03, 0.04, 2.0 / 30):
        cells = []
        for k in kills:
            rr = simulate(P90, book, replace(R, frac=f, kill=k or 0.25), 30, kill=k is not None, floor="none")
            cells.append(f"{(rr.trip_k >= 0).mean():4.0%} {np.median(rr.wealth):6.2f} {(rr.wealth < 0.8).mean():5.0%}")
        print(f"  {f:8.1%} {f * 0.8:10.3f} | " + " | ".join(f"{x:>20}" for x in cells))
    print("  (kill off: the first column is the share of months that fell 25%+ at some point and kept trading; "
          "small sizes pay more fixed fees: 0.00022 SOL a round trip is 1.4% of 0.016 SOL)")
    dl = [simulate(P90, book, replace(R, frac=f), 30, **ign).dl_days.mean() for f in (0.01, 0.02, 0.03, 0.04, 2 / 30)]
    print("  days a month the 8% daily loss limit would fire, at 1 / 2 / 3 / 4 / 6.7% a trade: "
          + " / ".join(f"{x:.1f}" for x in dl))
    safe = replace(R, frac=0.02, kill=0.50, min_sol=0.005)
    print("\n  A setting that trips in under 1 month in 10: 2% a trade (0.016 SOL at 0.8; risk_per_trade_pct 0.6, "
          "min_position_sol 0.005), kill switch 50%, daily limit 8% / 15% / off:")
    print(HEAD)
    for c in (book, real):
        for days in (30, 90):
            print(row(f"{days} days, {c.name}, real", simulate(P90, c, safe, days), safe, days))
    for lim in (0.15, None):
        res = simulate(P90, book, replace(safe, daily=lim or 1.0), 30, daily=lim is not None)
        print(row(f"30 days, {book.name}, daily limit {f'{lim:.0%}' if lim else 'off'}", res, safe, 30))
    print("  (here DD is the 50% kill switch tripping; DL counts the limit in force)")

    q24 = q_for(pool, 24, P_NG, 2)
    power_section(rng, pool, book, P_NG, max(300, sims // 3), [("2 slots", SKIP_Q, 2), ("24 a day", q24, 2)])
    capacity_section(pool, book, real, P_NG, rate)

    # 3. plain words
    ib, rb = base[(book.name, 30)]
    ir, rr = base[(real.name, 30)]
    print(f"\n== 3. A month in plain words ({rate:.0f} trades a day, 0.053 SOL each to start, from 0.8 SOL, "
          f"{P_NG:.0%} never graduate) ==")
    print(f"  Traded straight through (book costs): half the months end above {np.median(ib.wealth):.2f} SOL; 1 in 10 "
          f"below {pct(ib.wealth, 10):.2f}, 1 in 10 above {pct(ib.wealth, 90):.2f}; {(ib.wealth < 0.8).mean():.0%} end "
          f"below the 0.8 start (realistic costs: median {np.median(ir.wealth):.2f}, {(ir.wealth < 0.8).mean():.0%} "
          f"below). The account falls 25% from a high in {(ib.mdd >= 0.25).mean():.0%} of months, so with real money "
          f"and today's kill switch the typical month ends at {np.median(rb.wealth):.2f} SOL "
          f"({np.median(rr.wealth):.2f} at realistic costs), {(rb.wealth < 0.8).mean():.0%} below the start.")


if __name__ == "__main__":
    main()
