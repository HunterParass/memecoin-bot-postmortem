"""What should a month of BOOST look like from 0.8 SOL, and how far can the trade size grow? (Oct 6, bankroll study)

Builds on Ideas #193 (lottery-sized bets), #199 (paper trades through the kill switch) and #228 (`memebot
size-check`, which resamples our own shadow trades one by one). This one uses the 1-second prices of every coin
our rule would have bought (research/holdout_check.py's rule_coins: graduates only, sold at 300 s, before costs)
and keeps their clustering in time:

  1. Monte Carlo of 30 and 90 days from 0.8 SOL at the real sizing and risk rules
     - block bootstrap: the days are rebuilt from whole hour-blocks of the data (all of an hour's coins move
       together, so a hot or cold hour stays hot or cold); the bot takes a random share of each hour's coins so
       it averages the chosen trades a day (12 / 24 / 36, and #249's 86 for the home PC running 24/7)
     - coins that never graduate mixed in at 10% (5 / 15 / 20% as a check), at random times, losing ~88%
       (gross 0.04-0.22x of the buy)
     - costs: the book's 6.1% round trip and the realistic 4.6% (research/COSTS.md, SideCosts at 0.053 SOL), and
       our own price impact from first principles (part 2)
     - sizing (memebot/risk/manager.py size_position with the `init --bankroll 0.8` profile): risk_per_trade_pct
       2 / sizing_stop_pct 30 = 6.7% of equity (0.053 SOL at 0.8), capped at 15% and 0.12 SOL, a 0.04 SOL floor
       (real money skips a smaller trade, paper raises it to the floor), 0.032 SOL reserve; the profit vault
       sweeps half of every profit once 0.048 SOL is pending and the account is above its start
       (portfolio/vault.py); the ending bankroll is trading account + vault
     - risk: daily loss limit 8% (no new buys until the next UTC day), kill switch at a 25% drawdown from the
       peak (stops everything for the rest of the period; nobody resets it). "ignored": neither, and no floor (the
       strategy itself); "real": both obeyed, and the floor; "daily only": the daily limit without the kill
       switch; "paper bot": what the paper account shows (no pauses, small trades raised to the floor)
     - the kill switch against the jackpots; a month with no 10x+ coin; the size vs the kill switch level; and how
       many weeks of paper trades tell a +X% edge from zero at this variance
  2. Capacity: our own price impact at 0.05-5 SOL a trade
     - buy on the curve: pump.fun's constant product (30 virtual SOL x 1.073B virtual tokens, memebot/constants.py)
       puts x = 115.005 x sqrt(level) virtual SOL in the curve at our fill (~106 SOL at 85%); a buy of S SOL
       gets tokens worth S / (1 + S/x) at the pre-trade price, and can't buy more than the 115.005 - x SOL left
       before the curve completes
     - sale into the PumpSwap pool at 300 s: the pool opens with the curve's 85 SOL against 206.9M tokens and
       stays a constant product with the BOOST's virtual SOL inside it (checked on the 5 coins of data/agent
       with every trade from graduation: Q = price x tokens in the pool matched sqrt(85 x 206.9M x price)
       within 3%), so at 300 s the SOL side is Q = 85 x sqrt(price / graduation price), ~80-110 SOL for most
       coins, ~30 for a crashed one, ~370 for a 20x. Selling tokens worth V at the spot price returns
       Q x V / (Q + V): an impact of V / (Q + V). V grows with the multiple and Q only with its square root,
       so the jackpots lose the most
     - the book's fees and slippage per side are kept; its crude impact terms are replaced by the above
  3. A month in plain words

Data: research/holdout_check.py's rule coins (data/cliff Oct 4-5, data/cliff_oct6 Oct 5-6; data/cliff_oct7 when
downloaded) and, as a third regime, our paper week's 169 shadow trades (research/shadow_oct2.csv, Sept 25 - Oct 2,
never-graduates included, re-costed from the book's 7.7% at the time). Fixed random seed.

  python research/bankroll_sim_study.py --cliff data/cliff data/cliff_oct6 [--sims 2000]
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
SHADOW_CSV = Path(__file__).parent / "shadow_oct2.csv"


# ---------------------------------------------------------------------------------------------------------------
# data

@dataclass
class Pool:
    """Trades to resample: gross multiple at the sale, entry level, never-graduate flag, and the hour-block."""
    name: str
    m: np.ndarray
    level: np.ndarray
    ng: np.ndarray
    hour: np.ndarray        # 0..H-1, data hours with no trade dropped (gaps between downloads)
    frac: np.ndarray        # position inside the hour (0..1), keeps the order of trades
    H: int

    @property
    def per_hour(self) -> float:
        return len(self.m) / self.H

    def without(self, keep: np.ndarray, name: str) -> "Pool":
        return make_pool(name, self.m[keep], self.level[keep], self.ng[keep],
                         self.hour[keep] * 3600.0 + self.frac[keep] * 3600.0)


def make_pool(name: str, m, level, ng, t) -> Pool:
    t = np.asarray(t, float)
    h_raw = ((t - t.min()) // 3600).astype(int)
    used = np.unique(h_raw)
    remap = {h: i for i, h in enumerate(used)}
    hour = np.array([remap[h] for h in h_raw])
    frac = (t - t.min()) / 3600.0 - h_raw
    return Pool(name, np.asarray(m, float), np.asarray(level, float), np.asarray(ng, bool), hour, frac, len(used))


def load_rule_coins(folders: list[Path]) -> list[dict]:
    """rule_coins plus each coin's mint, buy time and graduation price (same selection; checked against it)."""
    out, seen = [], set()
    for folder in folders:
        ref = rule_coins(folder)
        rows = []
        for f in folder.glob("*.json"):
            if f.name == "list.jsonl":
                continue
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
    return make_pool("paper week (Sept 25-Oct 2 shadow trades)", m, lv, ng, t) if m else None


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


# ---------------------------------------------------------------------------------------------------------------
# paths: block bootstrap of hour-blocks

@dataclass
class Paths:
    m: np.ndarray       # (runs, slots) gross multiple, float32
    level: np.ndarray
    ng: np.ndarray      # bool
    day: np.ndarray     # int16, 9999 on padding
    valid: np.ndarray   # bool


def make_paths(rng, pool: Pool, runs: int, days: int, per_day: float, p_ng: float, block_h: int = 1) -> Paths:
    """Each run: days x 24 hours, built from runs of `block_h` consecutive data hours (circular). Every coin of a
    drawn hour is taken with the chance that gives `per_day` trades a day on average (Poisson multiplicity above 1,
    resampling with replacement); never-graduates arrive at random on top at `p_ng` of the trades (a pool with its
    own never-graduates takes them as they come and mixes no more in)."""
    order = np.argsort(pool.hour * 2.0 + pool.frac, kind="stable")
    counts = np.bincount(pool.hour, minlength=pool.H)
    ptr = np.concatenate([[0], np.cumsum(counts)])
    own_ng = bool(pool.ng.any())
    grad_share = 1.0 if own_ng else 1 - p_ng
    q = per_day / 24 * grad_share / pool.per_hour
    lam = 0.0 if own_ng else per_day / 24 * p_ng
    n_hours = days * 24
    seqs = []
    for _ in range(runs):
        nb = -(-n_hours // block_h)
        hrs = ((rng.integers(0, pool.H, nb)[:, None] + np.arange(block_h)) % pool.H).ravel()[:n_hours]
        cnt = counts[hrs]
        tot = int(cnt.sum())
        rep = np.repeat(ptr[hrs] - np.cumsum(cnt) + cnt, cnt) + np.arange(tot)
        idx = order[rep]
        sim_h = np.repeat(np.arange(n_hours), cnt)
        mult = (rng.random(tot) < q).astype(int) if q <= 1 else rng.poisson(q, tot)
        idx, sim_h = np.repeat(idx, mult), np.repeat(sim_h, mult)
        key = sim_h + pool.frac[idx]
        m, lv, ng = pool.m[idx], pool.level[idx], pool.ng[idx]
        if lam > 0:
            k = rng.poisson(lam, n_hours)
            ng_h = np.repeat(np.arange(n_hours), k)
            key = np.concatenate([key, ng_h + rng.random(len(ng_h))])
            m = np.concatenate([m, rng.uniform(NG_LO, NG_HI, len(ng_h))])
            lv = np.concatenate([lv, np.full(len(ng_h), NG_LEVEL)])
            ng = np.concatenate([ng, np.ones(len(ng_h), bool)])
        o = np.argsort(key, kind="stable")
        seqs.append((m[o], lv[o], ng[o], (key[o] // 24).astype(np.int16)))
    width = max(len(s[0]) for s in seqs)
    P = Paths(np.ones((runs, width), np.float32), np.full((runs, width), 0.9, np.float32),
              np.zeros((runs, width), bool),
              np.full((runs, width), 9999, np.int16), np.zeros((runs, width), bool))
    for r, (m, lv, ng, d) in enumerate(seqs):
        n = len(m)
        P.m[r, :n], P.level[r, :n], P.ng[r, :n], P.day[r, :n], P.valid[r, :n] = m, lv, ng, d, True
    return P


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
    return (f"  {label:<38} {np.median(w):6.2f} {pct(w, 10):6.2f} {pct(w, 90):6.2f}  {(w < R.bankroll).mean():6.0%}"
            f"  {trip:7.0%}  {res.dl_days.mean() * 30 / days:6.1f}  {(res.dl_days > 0).mean():5.0%}"
            f"  {np.median(res.trades) / days:5.1f}")


HEAD = (f"  {'':<38} {'median':>6} {'10th':>6} {'90th':>6}  {'<0.8':>6}  {'DD 25%+':>7}  {'DL/mo':>6}  {'DL 1+':>5}"
        f"  {'tr/d':>5}")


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
    for name in sorted({c["folder"] for c in coins}):
        sub = np.array([c["sale"] for c in coins if c["folder"] == name])
        net = mix_mean(sub, book, p_ng)
        print(f"  {name}: {len(sub)} coins, sale {sub.mean():.3f}x average ({np.median(sub):.3f}x median, best "
              f"{sub.max():.1f}x); a trade at the book's costs with {p_ng:.0%} never-graduates {net:+.1%}, "
              f"without its best coin {mix_mean(np.sort(sub)[:-1], book, p_ng):+.1%}")
    print(f"  rule coins an hour: {pool.per_hour:.1f} on average (hours {counts.min()}-{counts.max()}, median "
          f"{np.median(counts):.0f}): ~{pool.per_hour * 24:.0f} graduates a day to choose from")
    # the 2-slot ceiling: buy at t85 + 22 s, sell at g + 300 s; never-graduates hold a slot for the 2 h time stop
    rng = np.random.default_rng(SEED)
    ev = [(c["buy_t"], c["g"] + 300) for c in coins]
    t0, t1 = g.min(), g.max()
    n_ng = rng.poisson(len(coins) * p_ng / (1 - p_ng))
    ev += [(t, t + NG_HOLD_S) for t in rng.uniform(t0, t1, n_ng)]
    ev.sort()
    open_, taken = [], 0
    for b, s in ev:
        open_ = [x for x in open_ if x > b]
        if len(open_) < 2:
            open_.append(s)
            taken += 1
    print(f"  with 2 slots (max_positions) and a bot that saw every coin: ~{taken / span_h * 24:.0f} buys a day "
          f"(never-graduates block a slot for 2 h); week 1's capture (~1 in 3) would give "
          f"~{pool.per_hour * 24 / 3:.0f}. "
          f"24 a day is about 1 coin in {pool.per_hour * 24 / 24 / (1 - p_ng):.0f}.")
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
          f"average hourly multiple lag-1 autocorrelation {np.corrcoef(hourly[:-1], hourly[1:])[0, 1]:+.2f}; "
          f"a bad 3 hours before vs 3x+ coins in the next hour: rank correlation {rho:+.2f} (p {p:.2f})")
    for c in (book, real):
        net = back_per_sol(m, pool.level, pool.ng, REF_SIZE, c) - 1
        print(f"  a trade at {c.name} (0.053 SOL, {p_ng:.0%} never-graduates at -88%): average "
              f"{mix_mean(m, c, p_ng):+.1%}, graduates' median {np.median(net):+.1%}, without the best coin "
              f"{mix_mean(np.sort(m)[:-1], c, p_ng):+.1%}")


def mix_mean(m: np.ndarray, c: Costs, p_ng: float, size: float = REF_SIZE, level=None) -> float:
    lv = np.full(len(m), 0.9) if level is None else level
    grad = float(np.mean(back_per_sol(m, lv, 0, size, c))) - 1
    ng = float(np.mean(back_per_sol(np.linspace(NG_LO, NG_HI, 41), NG_LEVEL, 1, size, c))) - 1
    return (1 - p_ng) * grad + p_ng * ng


def kill_vs_jackpots(P: Paths, real: Result, paper: Result, days: int) -> None:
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
    # the 24 h before the trip, and the 72 h after it, against any 72 h
    before = valid & (k <= real.trip_k[:, None]) & (P.day >= real.trip_day[:, None] - 1) & tr[:, None]
    b3 = (before & ~P.ng & (P.m >= 3)).sum() / max(1, before.sum()) * 100
    win = valid & tr[:, None] & (k > real.trip_k[:, None]) & (P.day <= real.trip_day[:, None] + 3)
    hit72 = (win & ~P.ng & (P.m >= 10)).any(axis=1)[tr].mean() if tr.any() else float("nan")
    any72 = 1 - math.exp(-base10 / 100 * valid.sum() / runs / days * 3)
    left10 = (after & ~P.ng & (P.m >= 10)).any(axis=1)[tr].mean() if tr.any() else float("nan")
    print(f"  Does the kill switch stop us just before the jackpots? It trips in {tr.mean():.0%} of months, a median "
          f"{np.median(real.trip_day[tr]) + 1 if tr.any() else float('nan'):.0f} days in.")
    print(f"    3x+ coins per 100 trades: {base3:.1f} overall, {b3:.1f} in the day before a trip (the drought that "
          f"causes it), {a3:.1f} after it; 10x+: {base10:.2f} overall, {a10:.2f} after.")
    print(f"    a 10x+ coin in the 3 days after the trip: {hit72:.0%} of tripped months (any 3 days: {any72:.0%}); in "
          f"the rest of the month: {left10:.0%}. The jackpots after a trip come at the usual rate: the switch "
          f"doesn't pick a bad moment, it simply removes every ticket after it.")
    print(f"    tripped months, ending bankroll: real money {np.median(real.wealth[tr]):.2f} SOL (median) vs the same "
          f"months traded through {np.median(paper.wealth[tr]):.2f} SOL; "
          f"{(paper.wealth[tr] > real.wealth[tr]).mean():.0%}"
          f" of them would have ended higher without the switch")


def power_section(rng, pool: Pool, c: Costs, per_day: int, p_ng: float, sims: int) -> None:
    weeks = 16
    P = make_paths(rng, pool, sims, weeks * 7, per_day, p_ng)
    r = back_per_sol(P.m, P.level, P.ng, REF_SIZE, c) - 1
    r = np.where(P.valid, r, np.nan)
    mu = np.nanmean(r)
    sd = np.nanstd(r)
    print(f"\n== How long until paper tells an edge from zero ({per_day} trades a day, {c.name}, {p_ng:.0%} never-"
          f"graduates) ==")
    print(f"  one trade: average {mu:+.1%}, standard deviation {sd:.0%} (a heavy right tail)")
    zs = {1.645: "95% sure (mean - 1.645 SE > 0)", 1.0: "the bot's own bar (mean - 1 SE > 0, live_min_shadow_sd 1)"}
    for z, label in zs.items():
        print(f"  weeks until 4 runs in 5 clear {label}:")
        cells = []
        for edge in (0.0, 0.05, 0.10, 0.15, 0.20):
            x = r + (edge - mu)
            found = None
            share_by_w = []
            for w in range(1, weeks + 1):
                mask = P.day < w * 7
                xs = np.where(mask, x, np.nan)
                n = np.sum(~np.isnan(xs), axis=1)
                mean = np.nanmean(xs, axis=1)
                se = np.nanstd(xs, axis=1, ddof=1) / np.sqrt(np.maximum(n, 2))
                share = float(np.mean(mean - z * se > 0))
                share_by_w.append(share)
                if found is None and share >= 0.8:
                    found = w
            n_norm = ((z + 0.8416) * sd / edge) ** 2 if edge > 0 else float("inf")
            if edge == 0:
                cells.append(f"0% (false alarm after 4 / 16 weeks: {share_by_w[3]:.0%} / {share_by_w[-1]:.0%})")
            else:
                cells.append(f"+{edge:.0%}: {found if found else f'>{weeks}'} wk (normal formula "
                             f"{n_norm / per_day / 7:.1f} wk = {n_norm:.0f} trades)")
        print("    " + "; ".join(cells))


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


def capacity_section(pool: Pool, book: Costs, real: Costs, p_ng: float) -> None:
    grads = ~pool.ng
    m, lv = pool.m[grads], pool.level[grads]
    sizes = (0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0)
    print("\n== 2. Capacity: our own price impact as the trade grows (rule coins, 10% never-graduates) ==")
    print(f"  curve at our fill: {np.median(XG * np.sqrt(np.clip(lv, 0.25, 1))):.0f} virtual SOL (median), "
          f"{np.median(XG - XG * np.sqrt(np.clip(lv, 0.25, 1))):.1f} SOL left before it completes (10th pct "
          f"{pct(XG - XG * np.sqrt(np.clip(lv, 0.25, 1)), 10):.1f}); pool SOL side at 300 s "
          f"{np.median(Q0 * np.sqrt(m * lv)):.0f} SOL median ({pct(Q0 * np.sqrt(m * lv), 10):.0f}-"
          f"{pct(Q0 * np.sqrt(m * lv), 90):.0f}), {Q0 * math.sqrt(m.max() * lv[m.argmax()]):.0f} for the "
          f"{m.max():.0f}x coin")
    print("  " + pool_depth_check(Path(__file__).resolve().parents[1] / "data" / "agent"))
    print(f"  {'size':>6} {'buy imp':>8} {'sale imp':>9} {'$-wtd sale':>10} {'fits curve':>10} {'>half room':>10} "
          f"{'book a trade':>13} {'realistic':>10} {'w/o best':>9} {'SOL/trade':>10} {'best coin':>9}")
    base = {c.name: mix(pool, c, p_ng, REF_SIZE) for c in (book, real)}
    for s in sizes:
        net, bi, si, fit = back_per_sol(m, lv, 0, s, book, detail=True)
        sp = s * (1 - book.pb)
        room = XG - XG * np.sqrt(np.clip(lv, 0.25, 1))
        wsi = float(np.sum(si * m) / np.sum(m))
        b = mix(pool, book, p_ng, s)
        rr = mix(pool, real, p_ng, s)
        wo = mix(pool.without(np.arange(len(pool.m)) != np.argmax(pool.m), ""), book, p_ng, s)
        top = back_per_sol(m.max(), lv[m.argmax()], 0, s, book) - 1
        top0 = back_per_sol(m.max(), lv[m.argmax()], 0, 0.001, replace(book, fixed_sol=0.0)) - 1
        print(f"  {s:6.2f} {np.mean(bi):8.2%} {np.mean(si):9.2%} {wsi:10.2%} {np.mean(fit):10.0%} "
              f"{np.mean(sp > room / 2):10.0%} {b:+13.1%} {rr:+10.1%} {wo:+9.1%} {s * b:+10.4f} "
              f"{top / top0 - 1:+9.0%}")
    grid = np.geomspace(0.02, 20, 400)
    for c in (book, real):
        e = np.array([mix(pool, c, p_ng, s) for s in grid])
        half = grid[np.argmax(e <= base[c.name] / 2)] if (e <= base[c.name] / 2).any() else float("nan")
        zero = grid[np.argmax(e <= 0)] if (e <= 0).any() else float("nan")
        best = grid[np.argmax(grid * e)]
        print(f"  {c.name}: {base[c.name]:+.1%} a trade at 0.053 SOL; the edge halves at ~{half:.1f} SOL and is gone "
              f"at ~{zero:.1f} SOL; profit in SOL a trade peaks at ~{best:.1f} SOL "
              f"({best * mix(pool, c, p_ng, best):+.3f})")
    print(f"  (buy / sale imp: our own price impact, average coin; $-wtd: the sale's impact weighted by the coin's "
          f"value, where the profit is; fits curve: the share of the buy the curve could still sell; >half room: coins "
          f"our buy "
          f"would push more than halfway to graduation; book / realistic / w/o best: a trade's average with 10% "
          f"never-graduates; best coin: the {m.max():.0f}x coin's profit vs at a tiny size)")
    print("  Not in the numbers: the bot's own caps (risk.max_pool_share_pct 1.5% of the curve's 2 x ~108 SOL = "
          "~3.2 SOL, "
          "max_position_sol); sandwich bots, which start to touch buys over ~0.3 SOL (research/COSTS.md); and the "
          "farmers: 1-16 SOL of selling lands in the 20 s around 300 s (COSTS.md), so from ~1 SOL our sale is a "
          "visible share of the exit, and our own buy moves a coin from 85% to ~88% of graduation at 2 SOL, ~93% at 5. "
          "Whether the farmers would then sell earlier, front-run us or avoid our coins can't be known from this data; "
          "it can only be measured by trading bigger.")


def mix(pool: Pool, c: Costs, p_ng: float, size: float) -> float:
    if pool.ng.any():
        return float(np.mean(back_per_sol(pool.m, pool.level, pool.ng, size, c))) - 1
    return mix_mean(pool.m, c, p_ng, size, pool.level)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cliff", nargs="+", required=True, help="folders of research/boost_cliff_study.py downloads")
    ap.add_argument("--sims", type=int, default=2000)
    args = ap.parse_args()
    rng = np.random.default_rng(SEED)
    folders = [Path(f) for f in args.cliff if Path(f).is_dir() and any(Path(f).glob("*.json"))]
    skipped = [f for f in args.cliff if Path(f) not in folders]
    coins = load_rule_coins(folders)
    if len(coins) < 50:
        print(f"only {len(coins)} rule coins")
        return
    pool = make_pool("rule coins", [c["sale"] for c in coins], [c["curve_level"] for c in coins],
                     np.zeros(len(coins), bool), [c["g"] for c in coins])
    book, real = costs("book"), costs("realistic")
    P_NG, PER_DAY, sims = 0.10, 24, args.sims
    if skipped:
        print(f"(no data yet in {', '.join(skipped)}: left out)")
    data_section(coins, pool, book, real, P_NG)

    R = Rules()
    ign = dict(kill=False, daily=False, floor="none")     # the strategy itself: no pauses, no floor
    print(f"\n== 1. From {R.bankroll} SOL: {PER_DAY} trades a day, {P_NG:.0%} never graduate, {sims} runs, "
          f"hour-blocks ==")
    print(f"  sizing: {R.frac:.1%} of the trading account (0.053 SOL at 0.8), at most {R.max_pct:.0%} and "
          f"{R.max_sol} SOL, "
          f"floor {R.min_sol} SOL, reserve {R.reserve}; profit vault on; daily loss limit {R.daily:.0%}, kill switch "
          f"{R.kill:.0%}")
    print("  ignored    = kill switch and daily limit ignored, no floor: the strategy itself at 6.7% a trade")
    print("  real       = both obeyed, as real money does (the kill switch stops the rest of the period; a trade under "
          "the 0.04 SOL floor is skipped)")
    print("  daily only = the daily loss limit obeyed, the kill switch off (no floor)")
    print("  paper bot  = what the paper account shows: no pauses, a trade under the floor raised to 0.04 SOL")
    print("  ending bankroll in SOL (trading account + vault); <0.8 = ended below the start; DD 25%+ = the trading "
          "account fell 25%+ from its peak (the kill switch trips); DL/mo = days a month the daily loss limit fires "
          "(would fire, if ignored); DL 1+ = months with at least one; tr/d = trades a day taken")
    P90 = make_paths(rng, pool, sims, 90, PER_DAY, P_NG)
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
        stuck = simulate(P90, c, R, 90, kill=False, daily=False, floor="skip")
        stuck = stuck.account * R.frac < R.min_sol
        print(f"  the 0.04 SOL floor is a second kill switch: 6.7% of the account is under it once the account is "
              f"under "
              f"0.60 SOL, and real money skips those buys; with both pauses off, {stuck.mean():.0%} of 90-day runs end "
              f"stuck there")
    ign30, real30 = base[(book.name, 30)]
    print()
    kill_vs_jackpots(P90, real30, ign30, 30)

    # a month with no 10x+ coin
    no10 = ign30.big10 == 0
    print(f"\n  A month with no 10x+ coin ({no10.mean():.0%} of months at {book.name}; the data has "
          f"{(pool.m >= 10).sum()} in {len(pool.m)}):")
    print(f"    ignored: median {np.median(ign30.wealth[no10]):.2f} SOL (10th-90th {pct(ign30.wealth[no10], 10):.2f}-"
          f"{pct(ign30.wealth[no10], 90):.2f}), below 0.8 in {(ign30.wealth[no10] < 0.8).mean():.0%}; months with "
          f"one or "
          f"more: median {np.median(ign30.wealth[~no10]):.2f}")
    pool_no10 = pool.without(pool.m < 10, "no 10x+ coins")
    Pn = make_paths(rng, pool_no10, sims, 30, PER_DAY, P_NG)
    for c in (book, real):
        pp, rr = simulate(Pn, c, R, 30, **ign), simulate(Pn, c, R, 30)
        print(f"    the data without its 10x+ coins, {c.name}: a trade averages "
              f"{mix(pool_no10, c, P_NG, REF_SIZE):+.1%}; ignored median {np.median(pp.wealth):.2f} (10th-90th "
              f"{pct(pp.wealth, 10):.2f}-{pct(pp.wealth, 90):.2f}, "
              f"below 0.8 {(pp.wealth < 0.8).mean():.0%}); real median {np.median(rr.wealth):.2f}")

    # sensitivity, 30 days
    s2 = max(500, sims // 2)
    print(f"\n  30 days, {s2} runs each:")
    print(HEAD)
    for c in (book, real):
        for p_ng in (0.05, 0.10, 0.15, 0.20):
            P = make_paths(rng, pool, s2, 30, PER_DAY, p_ng)
            print(row(f"{c.name}, never-grad {p_ng:.0%}, ignored", simulate(P, c, R, 30, **ign), R, 30))
            print(row(f"{c.name}, never-grad {p_ng:.0%}, real", simulate(P, c, R, 30), R, 30))
    for per_day in (12, 24, 36, 86):
        P = make_paths(rng, pool, s2, 30, per_day, P_NG)
        for c in (book, real):
            print(row(f"{per_day}/day, {c.name}, ignored", simulate(P, c, R, 30, **ign), R, 30))
            print(row(f"{per_day}/day, {c.name}, real", simulate(P, c, R, 30), R, 30))
    regimes = [(pool.without(np.array([cc["folder"] == f for cc in coins]), f"only {f}"), P_NG)
               for f in sorted({cc["folder"] for cc in coins})]
    sh = shadow_pool()
    if sh is not None:
        regimes.append((sh, 0.0))
    for rp, png in regimes:
        P = make_paths(rng, rp, s2, 30, PER_DAY, png)
        print(f"  {rp.name} ({len(rp.m)} trades; {mix(rp, book, P_NG, REF_SIZE):+.1%} a trade at {book.name})")
        for c in (book, real):
            print(row(f"   {c.name}, ignored", simulate(P, c, R, 30, **ign), R, 30))
            print(row(f"   {c.name}, real", simulate(P, c, R, 30), R, 30))
    P = make_paths(rng, pool, s2, 30, PER_DAY, P_NG, block_h=4)
    print(row(f"4-hour blocks, {book.name}, ignored", simulate(P, book, R, 30, **ign), R, 30))
    print(row(f"4-hour blocks, {book.name}, real", simulate(P, book, R, 30), R, 30))
    print(row(f"profile limits 10%/30%, {book.name}, real", simulate(P90, book, replace(R, daily=0.10, kill=0.30), 30),
              R, 30))
    print(row(f"no profit vault, {book.name}, ignored", simulate(P90, book, replace(R, sweep=False), 30, **ign), R, 30))
    print(row(f"no profit vault, {book.name}, real", simulate(P90, book, replace(R, sweep=False), 30), R, 30))

    # size vs the kill switch, 30 days, real money (no floor, so small sizes trade)
    kills = (0.25, 0.30, 0.40, 0.50, None)
    print(f"\n  Size vs the kill switch (30 days, {book.name}, daily limit 8% obeyed, floor lowered to fit the size): "
          f"share of months it trips, median ending bankroll, share below 0.8")
    print(f"  {'a trade':>8} {'SOL at 0.8':>10} | " + " | ".join(f"{'kill ' + (f'{k:.0%}' if k else 'off'):>20}"
                                                        for k in kills))
    for f in (0.01, 0.02, 0.03, 0.04, 2.0 / 30):
        cells = []
        for k in kills:
            rr = simulate(P90, book, replace(R, frac=f, kill=k or 0.25), 30, kill=k is not None, floor="none")
            trip = (rr.trip_k >= 0).mean()
            cells.append(f"{trip:4.0%} {np.median(rr.wealth):6.2f} {(rr.wealth < 0.8).mean():5.0%}")
        print(f"  {f:8.1%} {f * 0.8:10.3f} | " + " | ".join(f"{x:>20}" for x in cells))
    print("  (kill off: the first column is the share of months that fell 25%+ at some point and kept trading; "
          "small sizes pay more fixed fees: 0.00022 SOL a round trip is 1.4% of 0.016 SOL)")
    dl = [simulate(P90, book, replace(R, frac=f), 30, **ign).dl_days.mean() for f in (0.01, 0.02, 0.03, 0.04, 2 / 30)]
    print("  days a month the 8% daily loss limit would fire, at 1 / 2 / 3 / 4 / 6.7% a trade: "
          + " / ".join(f"{x:.1f}" for x in dl))
    safe = replace(R, frac=0.02, kill=0.40, min_sol=0.005)
    print("\n  A setting that trips in under 1 month in 10: 2% a trade (0.016 SOL at 0.8; risk_per_trade_pct 0.6, "
          "min_position_sol 0.005), kill switch 40%, daily limit 8%:")
    print(HEAD)
    for c in (book, real):
        for days in (30, 90):
            print(row(f"{days} days, {c.name}, real", simulate(P90, c, safe, days), safe, days))
    print("  (here the DD column is the 40% kill switch tripping)")

    power_section(rng, pool, book, PER_DAY, P_NG, max(400, sims // 4))
    capacity_section(pool, book, real, P_NG)

    # 3. plain words
    ib, rb = base[(book.name, 30)]
    ir, rr = base[(real.name, 30)]
    print("\n== 3. A month in plain words (24 trades a day, 0.053 SOL each, from 0.8 SOL, 10% never graduate) ==")
    print(f"  Traded straight through (book costs): half the months end above {np.median(ib.wealth):.2f} SOL; 1 in 10 "
          f"below {pct(ib.wealth, 10):.2f}, 1 in 10 above {pct(ib.wealth, 90):.2f}; {(ib.wealth < 0.8).mean():.0%} end "
          f"below the 0.8 start (realistic costs: median {np.median(ir.wealth):.2f}, {(ir.wealth < 0.8).mean():.0%} "
          f"below). The "
          f"account falls 25% from a high in {(ib.mdd >= 0.25).mean():.0%} of months, so with real money and today's "
          f"kill switch the typical month ends at {np.median(rb.wealth):.2f} SOL ({np.median(rr.wealth):.2f} at "
          f"realistic costs), {(rb.wealth < 0.8).mean():.0%} below the start.")

if __name__ == "__main__":
    main()
