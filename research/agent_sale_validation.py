"""Lead L3 of research/LEADS_OCT13.md: the sale timed to the buyback agent's buy (Ideas #263) on data it wasn't found on

THE TEST (pre-registered Oct 13 in research/LEADS_OCT13.md, commit 099ea8c; implemented as written)
- Coins: F1 (data/fresh_oct13), the graduates the bot's full rule buys (research/longwin_study.run V4, nominal
  graduation price, the +15 s look, fill 7 s after it). L3 only touches the coins today's hybrid holds to the 300 s
  sale (research/stop_loss_study.exit_of: kept at g+30 when the 1-s close is 1.1x+ the nominal graduation price).
- L3: such a coin is sold instead at the first buy of the buyback agent at or after g+294 s, filled at the first pool
  trade 2 s or more after it (the bot reads the pool every 2 s), at the latest at g+306 s.
- Against: the hybrid's 300 s sale, its 1-s close (the pool after its last trade with block time <= g+300).
- The change in points of the stake a graduate (coins the hybrid sold at g+32 count 0), before costs; bootstrap 90%
  interval, coins resampled 5,000 times, seed 1. Verdict: REJECTED if the mean is at or under 0 on F1; CONFIRMED if
  it is above 0 and the interval too; else CONSISTENT. L3 is read on F1 only (S24 has no pool tapes), so F1's
  interval is the pooled one.

METHOD: margin_study's pricing, on a tape that starts at g+285
- A sale is priced as research/margin_study.py prices it (sale_at): the tokens of a 0.053 SOL stake bought at the
  coin's entry, sold into the pool rebuilt trade by trade (constant product on real + 17.585 virtual SOL, k growing by
  the tier's LP fee, the agent's tokens burned), less that moment's fee tier. Times are margin_study's: block time
  fitted on the slot. The pool loop below is margin_study.load_coin's, line for line, but starts from a given state.
- F1's tapes (flow_study's format) hold the pool's trades g+285..g+312 only, so the pool's state when the tape starts
  is fitted to the tape itself: every trade's tokens are exact, so a starting state (price, token reserve) predicts
  every trade's SOL (a buy with or without the fee, as margin_study checks them); the state with the smallest log
  errors (robust least squares) is kept. The mint supply, which only sets the fee tier, starts at 1B less
  margin_study's median burn by g+285 (3.6%) and falls at each agent buy.
- The agent: flow_study.pool_of's rule inside the window, the wallet whose trades are 2+ buys and nothing else, each
  0.3-0.95 SOL, every gap 9-15 s (if several, the most buys, then gaps nearest 12 s). pool_of's "first buy within
  20 s of graduation" can't be seen from g+285 and is dropped. A held coin with no agent found is left out, counted.
- The entry (it only scales the points): F1's own fill price if its files carry one, else V4 rerun here on F1's
  candles, else V4 without its trigger filters, else margin_study's 0.91x.

PROOF ON DATA ALREADY ON DISK (Oct 13, before F1; `--discovery`, `--truncated`)
- (filled in from the runs below)

  python research/agent_sale_validation.py --data data/fresh_oct13      # the pre-registered L3 table on F1
  python research/agent_sale_validation.py --discovery                  # reproduction on #263's 55 tapes (+ fit check)
  python research/agent_sale_validation.py --truncated <runner_features>/tapes   # g+30..g+301 tapes: truncated check
"""

from __future__ import annotations

import argparse
import bisect
import json
import math
import statistics as st
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))
import flow_study as fs  # noqa: E402
import longwin_study as lw  # noqa: E402
import margin_study as ms  # noqa: E402
import stop_loss_study as sl  # noqa: E402
from memebot.strategy.boost import GRAD_PRICE_SOL  # noqa: E402

FROM_S, REACT_S, DEADLINE_S, SALE_S = 294.0, 2.0, 306.0, sl.SALE_S     # L3 as pre-registered; the 300 s sale
WINDOW = (285.0, 312.0)              # F1's tapes (seconds after graduation, block time)
BOOT, SEED = 5000, 1
STAKE = ms.TRADE_SOL                 # 0.053 SOL, margin_study's trade
BURNED_285 = 0.036                   # median share of the supply the agent has burned by g+285 (the 55 tapes): fee tier only
AGENT_SOL, AGENT_GAP = (0.3, 0.95), (9.0, 15.0)     # flow_study.pool_of's agent
MIN_TRADES = 6
SOL_MINT = "11111111111111111111111111111111"
FLOW = ROOT / "data/flow"


# ---------------------------------------------------------------------------------------------- the pool

def sorted_trades(trades: list[dict]) -> list[dict]:
    return sorted((t for t in trades if t["sol"] > 0 and t["tokens"] > 0), key=lambda t: (t["slot"], t["idx"]))


def clock(tr: list[dict], slope: float | None = None) -> tuple[float, float]:
    """margin_study.load_coin's time of a slot: least squares of the block time (whole seconds, so +0.5) on the slot;
    with `slope` given, only the intercept is fitted."""
    n = len(tr)
    m_s, m_t = sum(t["slot"] for t in tr) / n, sum(t["ts"] + 0.5 for t in tr) / n
    if slope is not None:
        return m_t - slope * m_s, slope
    sxx = sum((t["slot"] - m_s) ** 2 for t in tr)
    b = sum((t["slot"] - m_s) * (t["ts"] + 0.5 - m_t) for t in tr) / sxx if sxx else 0.27
    return m_t - b * m_s, b


def window_trades(trades: list[dict], g: float, lo: float = WINDOW[0], hi: float = WINDOW[1]) -> list[dict]:
    return [t for t in sorted_trades(trades) if lo <= t["ts"] - g <= hi]


def pooled_slope(windows: list[list[dict]]) -> float:
    """Seconds a slot: the median of the windows' own fits with 40+ trades (a window of 27 s with few trades gives a
    noisy slope; the slot time is the network's, the same for every coin)."""
    bs = [clock(tr)[1] for tr in windows if len(tr) >= 40 and len({t["slot"] for t in tr}) > 1]
    return st.median(bs) if bs else 0.268


def rebuild(tr: list[dict], g: float, k: float, y: float, supply: float, agent: str | None,
            a: float, b: float) -> dict | None:
    """margin_study.load_coin's pool loop from the state (k, y, supply) before tr[0]; also each trade's log error
    against the rebuilt pool (a buy with or without the fee, whichever is nearer). Row 0 is the starting state."""
    t_, ts_, k_, y_, s_, res, agent_t = [-1e9], [-1e9], [k], [y], [supply], [], []
    for t in tr:
        x = k / y
        lp, fee = ms.tier(x / y * supply)
        dy = t["tokens"]
        if t["is_buy"]:
            if dy >= y:
                return None
            net = x * dy / (y - dy)
            e = math.log(t["sol"] / net)
            res.append(min(e, e - math.log1p(fee), key=abs))
            y -= dy
            k = (x + net * (1 + lp)) * y
            if t["wallet"] == agent:
                supply -= dy                         # the agent's tokens are burned
                agent_t.append(a + b * t["slot"] - g)
        else:
            gross = x * dy / (y + dy)
            res.append(math.log(t["sol"] / (gross * (1 - fee))))
            y += dy
            k = (x - gross * (1 - lp)) * y
        t_.append(a + b * t["slot"] - g)
        ts_.append(t["ts"] - g)
        k_.append(k)
        y_.append(y)
        s_.append(supply)
    return {"t": t_, "ts": ts_, "k": k_, "y": y_, "supply": s_, "p": [kk / yy / yy for kk, yy in zip(k_, y_)],
            "agent_t": agent_t, "res": res, "agent": agent}


def load_full(trades: list[dict], g: float, agent: str | None = None) -> dict | str:
    """A tape from before graduation: margin_study.load_coin (pool from the buy that completes the curve, from
    84.99 SOL x 206.9M tokens; the agent by margin_study.agent_of unless given)."""
    tr = sorted_trades(trades)
    if len(tr) < 50:
        return "under 50 trades"
    a, b = clock(tr)
    start = next((i + 1 for i, t in enumerate(tr) if abs(t["ts"] - g) <= 6 and t["is_buy"]
                  and abs(ms.curve_v(t) + t["sol"] - ms.CURVE_DONE_SOL) < 5e-4), None)
    if start is None:
        start = next((i for i, t in enumerate(tr) if t["ts"] >= g), None)
    if start is None:
        return "no pool trade"
    agent = agent or ms.agent_of(tr, g)
    c = rebuild(tr[start:], g, ms.X0 * ms.Y0, ms.Y0, ms.SUPPLY0, agent, a, b)
    if c is None:
        return "pool state broken"
    c["start_trades"] = tr[start:]
    return c


def window_agent(tr: list[dict]) -> tuple[str | None, int]:
    """flow_study.pool_of's agent inside the window: 2+ buys and nothing else, each 0.3-0.95 SOL, every gap 9-15 s.
    (wallet or None, the number of wallets that qualify)."""
    by: dict[str, list[dict]] = {}
    for t in tr:
        by.setdefault(t["wallet"], []).append(t)
    cands = []
    for w, v in by.items():
        buys = [t for t in v if t["is_buy"]]
        if len(buys) < 2 or len(buys) != len(v) or not all(AGENT_SOL[0] <= t["sol"] <= AGENT_SOL[1] for t in buys):
            continue
        gaps = [q["ts"] - p["ts"] for p, q in zip(buys, buys[1:])]
        if all(AGENT_GAP[0] <= x <= AGENT_GAP[1] for x in gaps):
            cands.append((len(buys), -sum(abs(x - 12.0) for x in gaps) / len(gaps), w))
    return (max(cands)[2] if cands else None), len(cands)


def fit_state(tr: list[dict], g: float, supply: float, agent: str | None, a: float, b: float):
    """The pool's state before tr[0] (k, token reserve) that best predicts every trade's SOL from its tokens."""
    from scipy.optimize import least_squares

    k0 = ms.X0 * ms.Y0
    px = [t["sol"] / t["tokens"] / (1 - 0.0125 if not t["is_buy"] else 1.0) for t in tr[:9]]
    p0 = st.median(px)

    def resid(v):
        p, y = math.exp(v[0]), math.exp(v[1])
        c = rebuild(tr, g, p * y * y, y, supply, agent, a, b)
        return np.array(c["res"]) if c is not None else np.full(len(tr), 1.0)

    v0 = [math.log(p0), math.log(math.sqrt(k0 / p0))]
    best = None
    for dy in (0.0, -0.3, 0.3):                     # three starts on the token reserve (+-35%)
        r = least_squares(resid, [v0[0], v0[1] + dy], loss="soft_l1", f_scale=0.002, diff_step=1e-6, max_nfev=400)
        if best is None or r.cost < best.cost:
            best = r
    p, y = math.exp(best.x[0]), math.exp(best.x[1])
    return p * y * y, y


def load_window(trades: list[dict], g: float, slope: float, lo: float = WINDOW[0], hi: float = WINDOW[1]) -> dict | str:
    """A tape of the window alone (F1's): the clock (the pooled slope, this tape's intercept) and the agent from the
    window, the starting state fitted."""
    tr = window_trades(trades, g, lo, hi)
    if len(tr) < MIN_TRADES:
        return f"under {MIN_TRADES} pool trades in the window"
    a, b = clock(tr, slope)
    agent, n_cand = window_agent(tr)
    supply = ms.SUPPLY0 * (1 - BURNED_285)
    k, y = fit_state(tr, g, supply, agent, a, b)
    c = rebuild(tr, g, k, y, supply, agent, a, b)
    if c is None:
        return "fit failed"
    c["n_cand"] = n_cand
    c["fit_err"] = st.median(abs(e) for e in c["res"])
    return c


# ---------------------------------------------------------------------------------------------- L3

def price_at_ts(c: dict, s: float) -> float:
    """The 1-s close at g+s: the pool after its last trade with block time <= g+s."""
    return c["p"][bisect.bisect_right(c["ts"], s) - 1]


def l3(c: dict, tokens: float, shift: float = 0.0) -> dict:
    """The L3 sale against the 300 s sale: points of the stake (and % of the sale), how it sold, when. `shift` moves
    the whole rule (294 / 300 / 306 s) by that many seconds (the discovery sweep only)."""
    t_base = c["t"][bisect.bisect_right(c["ts"], SALE_S + shift) - 1]     # the 1-s close at g+300
    a = next((x for x in c["agent_t"] if x >= FROM_S + shift), None)
    deadline = DEADLINE_S + shift
    how, t_fill = ("deadline, no agent buy at 294-306 s", deadline)
    if a is not None and a < deadline:
        j = bisect.bisect_left(c["t"], a + REACT_S)
        if j < len(c["t"]) and c["t"][j] <= deadline:
            how, t_fill = "agent", c["t"][j]
        else:
            how = "deadline, no pool trade 2 s after the agent's buy by 306 s"
    new, old = ms.sale_at(c, t_fill, tokens), ms.sale_at(c, t_base, tokens)
    return {"pts": 100 * (new - old) / STAKE, "rel": new / old - 1, "how": how, "a": a, "fill": t_fill,
            "lag": t_fill - a if how == "agent" else None}


def boot90(vals: list[float]) -> tuple[float, float, float]:
    v = np.asarray(vals, float)
    if not len(v):
        return float("nan"), float("nan"), float("nan")
    rng = np.random.default_rng(SEED)
    bs = v[rng.integers(0, len(v), (BOOT, len(v)))].mean(axis=1)
    return float(v.mean()), float(np.percentile(bs, 5)), float(np.percentile(bs, 95))


def fmt(m: tuple[float, float, float], nd: int = 2) -> str:
    return f"{m[0]:+.{nd}f} [{m[1]:+.{nd}f}, {m[2]:+.{nd}f}]"


def verdict(m: tuple[float, float, float]) -> str:
    if not m[0] > 0:
        return "REJECTED (at or under 0 on F1)"
    return "CONFIRMED (above 0, interval above 0)" if m[1] > 0 else "CONSISTENT (above 0, the interval crosses 0)"


def describe(rows: list[dict], label: str, n_zero: int = 0) -> None:
    """The change on held coins, and a graduate when `n_zero` coins the hybrid sold at g+32 count 0."""
    if not rows:
        print(f"   {label}: no coins")
        return
    pts = [r["pts"] for r in rows]
    rel = [100 * r["rel"] for r in rows]
    agent = [r for r in rows if r["how"] == "agent"]
    lag = [r["lag"] for r in agent]
    print(f"   {label}: {len(rows)} held coins; L3 sold on the agent's buy on {len(agent)} (fill a median "
          f"{st.median(lag) if lag else float('nan'):.1f} s after it), at the 306 s deadline on {len(rows) - len(agent)}")
    print(f"      a held coin:  {fmt(boot90(pts))} points of the stake (median {st.median(pts):+.2f}, better on "
          f"{sum(p > 0 for p in pts)} of {len(pts)}); {fmt(boot90(rel))}% of the sale")
    if n_zero:
        print(f"      a graduate:   {fmt(boot90(pts + [0.0] * n_zero))} points ({n_zero} coins sold at g+32 count 0)")


# ---------------------------------------------------------------------------------------------- discovery tapes

def discovery() -> None:
    """#263's 55 tapes (margin_study.load_all): L3 exactly as pre-registered, a reproduction check only."""
    coins = ms.load_all()
    tokens = STAKE / (0.91 * GRAD_PRICE_SOL)
    print(f"\n== DISCOVERY SET, reproduction only (not a test): margin_study's {len(coins)} tapes "
          f"({sum(c['src'] == 'wallets' for c in coins)} data/wallets: the rule's Oct 5-6 coins, "
          f"{sum(c['src'] == 'agent' for c in coins)} data/agent: Oct 4-5), every trade g-120..g+450 s")
    tapes = [json.loads((ROOT / "data" / m["src"] / f"{m['mint']}.json").read_text()) for m in coins]
    slope = pooled_slope([window_trades(d["trades"], d["g"]) for d in tapes])
    full, sweep, win, same, why, ident = [], [], [], 0, Counter(), Counter()
    for m, d in zip(coins, tapes):
        c = load_full(d["trades"], d["g"])
        assert not isinstance(c, str) and c["agent"] == m["agent"]
        same += c["p"][1:] == m["p"]
        held = price_at_ts(c, sl.HYB_S) >= sl.HYB_X * GRAD_PRICE_SOL
        r = {"mint": m["mint"], "sym": m["symbol"][:10], "held": held, **l3(c, tokens)}
        full.append(r)
        sweep.append({"held": held, "pts": st.mean(l3(c, tokens, s)["pts"] for s in range(-15, 16))})
        w = load_window(d["trades"], d["g"], slope)
        if isinstance(w, str):
            why[w] += 1
            continue
        ident["found" if w["agent"] == m["agent"] else ("none" if w["agent"] is None else "wrong")] += 1
        if w["agent"] is None:
            why["no agent found in the window"] += 1
            continue
        i0 = bisect.bisect_right(c["ts"], WINDOW[0] - 1e-9) - 1          # the true state before the window
        rw = {**l3(w, tokens), "held": held, "mint": m["mint"],
              "y_err": w["y"][0] / c["y"][i0] - 1, "p_err": w["p"][0] / c["p"][i0] - 1, "fit_err": w["fit_err"]}
        win.append((r, rw))
    held = [r for r in full if r["held"]]
    print(f"   check: the pool loop here gives margin_study.load_coin's prices exactly on {same} of {len(coins)}")
    print("   L3 vs the 300 s sale (its 1-s close); the full rebuild, margin_study's clock and agent; points of a 0.053 "
          "SOL stake bought at 0.91x; bootstrap 90% interval (5,000, seed 1). #263: +0.4 to +0.8 a trade, all coins, "
          "from a sweep of the sale time over 285-315 s:")
    describe(full, "L3 as pre-registered, all 55 (#263's population: every coin sold at 300 s)")
    describe(held, "L3 as pre-registered, held by the hybrid (1.1x+ at g+30)", n_zero=len(full) - len(held))
    m_all = boot90([r["pts"] for r in sweep])
    m_held = boot90([r["pts"] for r in sweep if r["held"]] + [0.0] * (len(full) - len(held)))
    print(f"   #263's design, the same rule moved whole over 31 sale times (294/300/306 s shifted by -15..+15 s, one "
          f"mean a coin): all 55 {fmt(m_all)} points; a graduate under the hybrid {fmt(m_held)}")
    print(f"\n   THE F1 METHOD on the same tapes cut to g+{WINDOW[0]:.0f}..g+{WINDOW[1]:.0f} s (clock: {slope:.4f} s a "
          f"slot pooled, each tape's own intercept; state fitted; agent from the window): {len(win)} of {len(coins)} "
          f"usable ({dict(why) or 'none left out'})")
    print(f"      agent from the window vs margin_study's: {dict(ident)}")
    ye = sorted(abs(rw["y_err"]) for _, rw in win)
    pe = sorted(abs(rw["p_err"]) for _, rw in win)
    print(f"      fitted state at g+285 vs the full rebuild: token reserve |error| median {st.median(ye):.3%}, "
          f"max {ye[-1]:.3%}; price median {st.median(pe):.4%}, max {pe[-1]:.4%}; trades' SOL vs the fitted pool "
          f"median |error| {st.median(rw['fit_err'] for _, rw in win):.4%}")
    dd = [rw["pts"] - r["pts"] for r, rw in win]
    same_how = sum(r["how"] == rw["how"] and abs(r["fill"] - rw["fill"]) < 0.6 for r, rw in win)
    print(f"      per coin, window method minus full rebuild: median {st.median(dd):+.3f} points, |.| 90th pct "
          f"{sorted(abs(x) for x in dd)[int(0.9 * len(dd))]:.3f}, max {max(abs(x) for x in dd):.3f}; the same sale "
          f"(kind, fill within 0.6 s) on {same_how} of {len(win)} (the rest: the window's clock differs from the "
          f"full tape's by ~1 s)")
    describe([rw for _, rw in win], "window method, all usable")
    describe([r for r, _ in win], "full rebuild, the same coins")
    wh = [rw for _, rw in win if rw["held"]]
    describe(wh, "window method, held by the hybrid", n_zero=len(win) - len(wh))


# ---------------------------------------------------------------------------------------------- truncated tapes

def truncated(tapes: Path) -> None:
    """The g+30..g+301 tapes of research/runner_features_study.py (Oct 4-5 graduates), joined with data/flow's
    g-2..g+31 tapes and rebuilt from the pool's start. They end at g+301 (read to g+300, the last whole second), so
    L3 can only be read on coins whose sale lands by then (agent buy at 294-~298 s): a sample chosen by the agent's
    phase, NOT the L3 population."""
    disc = {m["mint"] for m in ms.load_all()}
    tokens = STAKE / (0.91 * GRAD_PRICE_SOL)
    end = SALE_S
    why, rows, fits, coins = Counter(), [], [], []
    for f in sorted(tapes.glob("*.json")):
        t2 = json.loads(f.read_text())
        mint, g = t2["mint"], t2["g"]
        if mint in disc:
            why["a discovery coin"] += 1
            continue
        f1 = FLOW / f.name
        t1 = json.loads(f1.read_text()) if f1.exists() else {}
        if not t2.get("complete") or not t1.get("complete"):
            why["no complete data/flow tape"] += 1
            continue
        pool = fs.pool_of(t1, g)
        if pool is None or pool[1] is None:
            why["no agent on data/flow's tape (flow_study.pool_of)"] += 1
            continue
        joined = {(t["slot"], t["idx"]): t for t in t1["trades"]}
        joined.update({(t["slot"], t["idx"]): t for t in t2["trades"]})
        trades = [t for t in joined.values() if t["ts"] - g <= end]
        coins.append((mint, g, trades, pool[1]))
    slope = pooled_slope([window_trades(tr, g, WINDOW[0], end) for _, g, tr, _ in coins])
    ident = Counter()
    for mint, g, trades, agent in coins:
        c = load_full(trades, g, agent)
        if isinstance(c, str):
            why["no pool start"] += 1
            continue
        w_id, _ = window_agent(window_trades(trades, g, end - (WINDOW[1] - WINDOW[0]), end))   # a 27 s window, as F1's
        ident["found" if w_id == c["agent"] else ("none" if w_id is None else "wrong")] += 1
        if price_at_ts(c, sl.HYB_S) < sl.HYB_X * GRAD_PRICE_SOL:
            why["sold by the hybrid at g+32"] += 1
            continue
        a = next((x for x in c["agent_t"] if x >= FROM_S), None)
        if a is None or bisect.bisect_left(c["t"], a + REACT_S) >= len(c["t"]):
            why["held, sale lands after the tape's end"] += 1
            continue
        rows.append(l3(c, tokens))
        w = load_window(trades, g, slope, WINDOW[0], end)
        if not isinstance(w, str):
            i0 = bisect.bisect_right(c["ts"], WINDOW[0] - 1e-9) - 1
            fits.append((w["y"][0] / c["y"][i0] - 1, w["p"][0] / c["p"][i0] - 1))
    print(f"\n== TRUNCATED CHECK, NOT PART OF THE VERDICT: {tapes} (g+30..g+301, joined with data/flow's g-2..g+31; "
          f"Oct 4-5 graduates, entry 0.91x), discovery coins left out. Only held coins whose L3 sale lands by g+300 "
          f"(the agent's buy at 294-~298 s): chosen by the agent's phase, so not L3's population. Agent: flow_study.pool_of on "
          f"data/flow's tape (as runner_features_study). Left out: {dict(why)}")
    print(f"   agent identification, flow_study's rule in a 27 s window (g+273..g+300) against the agent flow_study.pool_of "
          f"finds on data/flow's g-2..g+31 tape: {dict(ident)} ({ident['found'] / max(1, sum(ident.values())):.0%})")
    describe(rows, "truncated")
    if fits:
        ye = sorted(abs(y) for y, _ in fits)
        pe = sorted(abs(p) for _, p in fits)
        print(f"   the F1 fit on these tapes cut to g+285..g+300 ({len(fits)} coins): token reserve |error| median "
              f"{st.median(ye):.3%}, 90th pct {ye[int(0.9 * len(ye))]:.3%}; price median {st.median(pe):.4%}, 90th pct "
              f"{pe[int(0.9 * len(pe))]:.4%}")


# ---------------------------------------------------------------------------------------------- F1

def candles_of(d: dict) -> list[tuple]:
    """(t, high, low, close) 1-s candles from the cliff format [t, low, close] (or with a high / an open)."""
    out = {}
    for c in d.get("candles") or d.get("s1") or []:
        if len(c) == 3:
            out[c[0]] = (c[0], c[2], c[1], c[2])
        elif len(c) == 4:
            out[c[0]] = (c[0], c[1], c[2], c[3])
        else:
            out[c[0]] = (c[0], c[2], c[3], c[4])
    return sorted(out.values())


def entry_of(d: dict, tape: dict, cs: list[tuple]) -> tuple[float | None, float | None, str]:
    """(fill time, entry price, source): F1's own fill if its files carry one, else V4 rerun here."""
    for src in (d, tape):
        ft = src.get("fill_t")
        e = src.get("fill") or src.get("entry_price") or src.get("entry_sol")
        if ft and e:
            return ft, e, "F1's files"
    created = d["created_ms"] / 1000 if d.get("created_ms") else (d.get("created") or cs[0][0])
    coin = lw.Coin({"mint": d["mint"], "set": "F1", "g": d["g"], "created": created, "candles": cs,
                    "s1_from": d.get("s1_from") or (created if cs[0][0] <= created + 2 else cs[0][0]),
                    "m1": d.get("m1") or []})
    for kw, name in (({}, "V4 rerun here"), ({"filters": False}, "V4 without its trigger filters")):
        r = lw.run(coin, den="nominal", **kw)
        if r["trade"]:
            return r["fill_t"], coin.at(r["fill_t"]), name
    return None, 0.91 * GRAD_PRICE_SOL, "0.91x (no fill found)"


def f1(data: Path) -> None:
    tapes_dir = data / "tapes"
    tape_files = {f.stem: f for f in tapes_dir.glob("*.json")} if tapes_dir.exists() else {}
    why, held_rows, zero, src, ident = Counter(), [], 0, Counter(), Counter()
    n_grad = 0
    for f in sorted(data.glob("*.json")):
        if f.stem not in tape_files:
            continue                                  # F1's tapes are the rule's buys
        d = json.loads(f.read_text())
        g = d.get("g")
        cs = candles_of(d)
        if d.get("skipped") or not g or not cs:
            why["no graduation / candles"] += 1
            continue
        tape = json.loads(tape_files[f.stem].read_text())
        fill_t, entry, s = entry_of(d, tape, cs)
        src[s] += 1
        path = sl.Path1s([(c[0], c[2], c[3]) for c in cs])
        t_exit, _, grad = sl.exit_of(path, g, fill_t if fill_t is not None else g - 60)
        n_grad += 1
        if not grad or t_exit != g + sl.SALE_S:
            zero += 1                                 # sold at g+32 by the hybrid (or on the curve): L3 changes nothing
            continue
        tr = [t for t in sorted_trades(tape.get("trades") or []) if WINDOW[0] <= t["ts"] - g <= WINDOW[1]]
        if not tape.get("complete") and (not tr or tr[0]["ts"] - g > 290):
            why["held, tape cut after g+290"] += 1
            continue
        c = load_window(tape.get("trades") or [], g)
        if isinstance(c, str):
            why[f"held, {c}"] += 1
            continue
        ident["several qualify" if c["n_cand"] > 1 else ("found" if c["agent"] else "not found")] += 1
        if c["agent"] is None:
            why["held, no agent found in the tape"] += 1
            continue
        held_rows.append({"mint": d["mint"], **l3(c, STAKE / entry), "fit_err": c["fit_err"]})
    n_tapes = len(tape_files)
    print(f"\n== L3 ON F1 ({data}): the agent-timed sale against the hybrid's 300 s sale, points of the stake, before "
          f"costs; bootstrap 90% interval (coins resampled 5,000 times, seed 1)")
    if not n_tapes:
        print(f"   no tapes under {tapes_dir}: nothing to read yet")
        return
    held_n = len(held_rows) + sum(v for k, v in why.items() if k.startswith("held"))
    print(f"   {n_tapes} tapes (the rule's buys); graduates read {n_grad}: the hybrid sold {zero} at g+32 (change 0), held "
          f"{held_n} to the 300 s sale; left out {dict(why) or 'none'}")
    print(f"   entry from: {dict(src)}")
    print(f"   agent identification on held coins' tapes: {dict(ident)} -> "
          f"{sum(v for k, v in ident.items() if k != 'not found') / max(1, sum(ident.values())):.0%} found; trades' SOL "
          f"vs the fitted pool: median |error| {st.median(r['fit_err'] for r in held_rows) if held_rows else float('nan'):.4%}")
    describe(held_rows, "F1", n_zero=zero)
    if held_rows:
        m = boot90([r["pts"] for r in held_rows] + [0.0] * zero)
        print(f"\n   L3 VERDICT (pre-registered; F1 only, S24 has no tapes): change a graduate {fmt(m)} points -> "
              f"{verdict(m)}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data", type=Path, help="F1's folder (coin files + tapes/): the pre-registered table")
    ap.add_argument("--discovery", action="store_true", help="the reproduction on #263's 55 tapes")
    ap.add_argument("--truncated", type=Path, help="a folder of g+30..g+301 tapes (runner_features_study's)")
    args = ap.parse_args()
    if not (args.data or args.discovery or args.truncated):
        args.discovery = True
    if args.discovery:
        discovery()
    if args.truncated:
        truncated(args.truncated)
    if args.data:
        f1(args.data if args.data.is_absolute() else ROOT / args.data)


if __name__ == "__main__":
    main()
