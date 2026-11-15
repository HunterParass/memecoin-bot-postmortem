"""strat-pool's strategy families: each variant is fn(coins_of_a_day) -> trades (poolsim.trade dicts). The registry
(VARIANTS) is the honest count of what was tried: every variant scored goes through it, and run.py counts them.

Families (research/quant/strat-pool/RESULTS.md explains each):
  A  end of the curve: buy at x of the graduation price on the curve, sell in the pool
  B  the pool at graduation: buy at g (+2 s fill), sell into the agent
  C  the pool's opening: buy at g+w only if the pool's state passes a bar (open ratio, the agent seen, flow)
  D  dips while the agent still buys
  R  today's rule rebuilt (the check of this simulator against outcomes' `ret`) and its combinations
"""

from __future__ import annotations

import numpy as np

import poolsim as ps

G = ps.G
# today's hybrid (memebot/strategy/boost.py: HYBRID_AT_S 30, HYBRID_HOLD_X 1.1 the GRADUATION price), then the agent
TODAY = {"kind": "hybrid", "call": 30.0, "bar": 1.1, "ref": "grad",
         "then": {"kind": "agent", "from": 294.0, "until": 306.0}}
AGENT = {"kind": "agent", "from": 294.0, "until": 306.0}


def _ok_time(ts: float, night: bool) -> bool:
    return night or not ps.night(ts)


# ------------------------------------------------------------------ A: end of the curve

def eoc(x: float, exit_spec: dict, stop_s: float = 7200.0, need: dict | None = None, react: float = 0.0,
        night: bool = False, skip_trigger: bool = False, curve_drop: float | None = None):
    def fn(coins):
        out = []
        for c in coins:
            r = c["row"]
            if skip_trigger and (r["past97"] or r["under15"]):
                continue
            e = ps.eoc_entry(c, x, react=react, need=need)
            if e is None:
                continue
            dec, ets, epx = e
            if not _ok_time(ets, night):
                continue
            ex = ps.position_exit(c, exit_spec, ets, epx, dec, stop_s=stop_s, curve_drop=curve_drop)
            if ex is None:
                continue
            out.append(ps.trade(c, ets, epx, ex, x_in=epx / G))
        return out
    return fn


# ------------------------------------------------------------------ B / C: the pool at graduation

def pool_entry(c: dict, wait: float = 0.0, react: float = 0.0) -> tuple[float, float, float] | None:
    """Decision at g + wait (or the pool's first swap if later), fill 2 s later at the last swap's price."""
    if c["g"] is None or c.get("pts") is None or not len(c["pts"]):
        return None
    dec = max(c["g"] + wait, float(c["pts"][0])) + react
    if dec + ps.LAT > c["g"] + ps.POOL_END:
        return None
    f = ps.pool_fill(c, dec)
    return None if f is None else (dec, f[0], f[1])


def pool_buy(wait: float, exit_spec: dict, cond=None, night: bool = False, react: float = 0.0):
    """Buy the pool at g+wait when cond(state) holds (state: poolsim.pool_state at the decision)."""
    def fn(coins):
        out = []
        for c in coins:
            e = pool_entry(c, wait, react)
            if e is None:
                continue
            dec, ets, epx = e
            if not _ok_time(ets, night):
                continue
            if cond is not None:
                st = ps.pool_state(c, dec)
                st["curve_last"] = float(c["cpx"][-1]) / G
                if not st.get("n") or not cond(st):
                    continue
            r = ps.pool_exit(c, exit_spec, epx, ets)
            if r is None:
                continue
            ex = {"exit_ts": r[0], "exit_px": r[1], "venue": "amm", "extra": r[2]}
            out.append(ps.trade(c, ets, epx, ex, x_in=epx / G))
        return out
    return fn


# ------------------------------------------------------------------ D: dips while the agent buys

def dip(drop: float, lo: float, hi: float, exit_spec: dict, min_left: float = 3.0, ref: str = "high",
        night: bool = False):
    """Buy the first swap in [g+lo, g+hi] at which the pool is `drop` under its high so far (ref 'high') or under the
    graduation price (ref 'grad'), while the agent still has min_left SOL of its budget to spend (it was seen)."""
    def fn(coins):
        out = []
        for c in coins:
            if c["g"] is None or c.get("pts") is None:
                continue
            g = c["g"]
            sl = ps.window_pool(c, g + lo, g + hi)
            px = c["ppx"]
            hist_hi = np.maximum.accumulate(px)
            for i in range(sl.start, sl.stop):
                level = hist_hi[i] if ref == "high" else G
                if px[i] > level * (1 - drop):
                    continue
                dec = float(c["pts"][i])
                n_a, spent, _ = ps.agent_spent(c, dec)
                if n_a < 2 or ps.AGENT_BUDGET - spent < min_left:
                    continue
                f = ps.pool_fill(c, dec)
                if f is None:
                    break
                ets, epx = f
                if not _ok_time(ets, night):
                    break
                r = ps.pool_exit(c, exit_spec, epx, ets)
                if r is not None:
                    ex = {"exit_ts": r[0], "exit_px": r[1], "venue": "amm", "extra": r[2]}
                    out.append(ps.trade(c, ets, epx, ex, x_in=epx / G, age=dec - g))
                break
        return out
    return fn


# ------------------------------------------------------------------ R: today's rule, rebuilt, and combined

def rule(exit_spec: dict = TODAY, stop_s: float = 7200.0, add=None, add_size: float = 1.0,
         curve_drop: float | None = None):
    """Today's buys (eligible: the certification's) at their own fills (entry_ts, entry_px from outcomes), with
    the exit rebuilt here. `add`: a second stake at graduation on a held coin, add(state, coin, entry_px) -> bool,
    bought at g+2 and sold with the same exit."""
    def fn(coins):
        out = []
        for c in coins:
            r = c["row"]
            if not r.get("eligible") or ps._isnan(r.get("entry_ts")) or ps._isnan(r.get("entry_px")):
                continue
            ets, epx = float(r["entry_ts"]), float(r["entry_px"])
            dec = ets - ps.LAT
            ex = ps.position_exit(c, exit_spec, ets, epx, dec, stop_s=stop_s, curve_drop=curve_drop)
            if ex is None:
                continue
            out.append(ps.trade(c, ets, epx, ex, leg="rule", ret_book=r.get("ret")))
            if add is not None and ex["venue"] == "amm" and c["g"] is not None and c["g"] >= ets:
                e = pool_entry(c, 0.0)
                if e is None:
                    continue
                st = ps.pool_state(c, e[0])
                if not st.get("n") or not add(st, c, epx):
                    continue
                r2 = ps.pool_exit(c, exit_spec if exit_spec["kind"] != "hybrid" else exit_spec, e[2], e[1])
                if r2 is None:
                    continue
                ex2 = {"exit_ts": r2[0], "exit_px": r2[1], "venue": "amm", "extra": r2[2]}
                out.append(ps.trade(c, e[1], e[2], ex2, size=add_size, leg="add"))
        return out
    return fn


# ------------------------------------------------------------------ the registry

def registry() -> dict:
    V: dict = {}
    # R0: today's rule rebuilt (a check, not a variant: it isn't counted)
    V["R0 today's rule rebuilt"] = rule()
    # (Nov 15 audit: rounds 1-4 had today's bar at 1.1x the ENTRY, not the graduation price; every variant on
    # TODAY was re-run with the bot's bar, and the entry-relative one is kept as its own variant, counted)
    V["R7 rule, hybrid bar 1.1x the entry (rounds 1-4's bar, as a variant)"] = rule({**TODAY, "ref": "entry"})
    # A: end of the curve, x, today's exit
    for x in (0.90, 0.95, 0.97, 0.99):
        V[f"A1 eoc {x:.2f} today-exit"] = eoc(x, TODAY)
    # A: other exits at 0.95 / 0.99
    for x in (0.95, 0.99):
        V[f"A2 eoc {x:.2f} agent294"] = eoc(x, AGENT)
        V[f"A2 eoc {x:.2f} g+10"] = eoc(x, {"kind": "fixed", "T": 10.0})
        V[f"A2 eoc {x:.2f} g+30"] = eoc(x, {"kind": "fixed", "T": 30.0})
    # A: a short curve stop (a coin at 95% that stalls is one that won't finish)
    for x in (0.95,):
        for s in (300.0, 1200.0):
            V[f"A3 eoc {x:.2f} today-exit stop{int(s)}"] = eoc(x, TODAY, stop_s=s)
    # A: a fast, busy finish
    V["A4 eoc 0.95 fast120 today-exit"] = eoc(0.95, TODAY, need={"fast_s": 120})
    V["A4 eoc 0.95 buys60>=5 today-exit"] = eoc(0.95, TODAY, need={"buys_60": 5.0})
    # B: the pool at graduation, sold into the agent
    for name, spec in (("agent294", AGENT), ("g+30", {"kind": "fixed", "T": 30.0}),
                       ("g+120", {"kind": "fixed", "T": 120.0}), ("left3", {"kind": "left", "k": 3}),
                       ("hybrid1.1", {**TODAY}), ("g+898", {"kind": "fixed", "T": 898.0})):
        V[f"B1 pool g+0 {name}"] = pool_buy(0.0, spec)
    # C: the opening filter (state at g+w)
    for w in (2.0, 15.0):
        for R in (0.95, 1.05):
            V[f"C1 pool g+{w:.0f} x<{R} agent294"] = pool_buy(w, AGENT, cond=lambda s, R=R: s["x"] < R)
    V["C2 pool g+15 agent seen & x<1.0 agent294"] = pool_buy(15.0, AGENT,
                                                        cond=lambda s: s["agent_n"] >= 2 and s["x"] < 1.0)
    V["C3 pool g+15 flow30>0 agent294"] = pool_buy(15.0, AGENT, cond=lambda s: s["flow30"] > 0)
    # D: dips while the agent buys
    for drop in (0.2, 0.35):
        V[f"D1 dip {drop:.2f} under high g+10..200 agent294"] = dip(drop, 10.0, 200.0, AGENT)
    V["D2 dip 0.25 under grad g+10..200 agent294"] = dip(0.25, 10.0, 200.0, AGENT, ref="grad")
    # R: today's rule with another sale or a second stake
    V["R1 rule, sale at agent left3"] = rule({**TODAY, "then": {"kind": "left", "k": 3}})
    V["R2 rule, half at agent, half g+898"] = rule({**TODAY, "then": {"kind": "split", "frac": 0.5, "a": AGENT,
                                                                       "b": {"kind": "fixed", "T": 898.0}}})
    V["R3 rule + add at g if pool x<1.0"] = rule(add=lambda s, c, e: s["x"] < 1.0)
    # ---- round 2 (after round 1: the never-graduates of a late buy crash over 1-2 minutes, not at once)
    # A5: end of the curve with a drop stop on the curve while waiting for the completion
    for x in (0.97, 0.99):
        for drop in (0.10, 0.20):
            for name, spec in (("agent294", AGENT), ("g+30", {"kind": "fixed", "T": 30.0})):
                V[f"A5 eoc {x:.2f} curve-drop{drop:.2f} {name}"] = eoc(x, spec, curve_drop=drop)
    V["A5 eoc 0.99 curve-drop0.10 stop300 agent294"] = eoc(0.99, AGENT, curve_drop=0.10, stop_s=300.0)
    V["R4 rule + curve-drop0.20"] = rule(curve_drop=0.20)
    # ---- round 3: the curve stop's depth and the pool exit after a late buy (A6: the stall classifiers, scored in
    # eoc_table's check, count as two tries: X6 below)
    V["A7 eoc 0.99 curve-drop0.30 agent294"] = eoc(0.99, AGENT, curve_drop=0.30)
    V["A7 eoc 0.99 curve-drop0.30 g+30"] = eoc(0.99, {"kind": "fixed", "T": 30.0}, curve_drop=0.30)
    V["A7 eoc 0.99 curve-drop0.20 split g+30/agent294"] = eoc(
        0.99, {"kind": "split", "frac": 0.5, "a": {"kind": "fixed", "T": 30.0}, "b": AGENT}, curve_drop=0.20)
    V["A7 eoc 0.99 curve-drop0.20 hybrid1.0 agent294"] = eoc(
        0.99, {"kind": "hybrid", "call": 30.0, "bar": 1.0, "ref": "entry", "then": AGENT}, curve_drop=0.20)
    V["A7 eoc 0.99 curve-drop0.20 trail0.30 agent294"] = eoc(
        0.99, {"kind": "trail", "drop": 0.30, "then": AGENT}, curve_drop=0.20)
    V["A7 eoc 0.99 curve-drop0.20 tp1.5 agent294"] = eoc(
        0.99, {"kind": "tp", "x": 1.5, "then": AGENT}, curve_drop=0.20)
    V["A7 eoc 0.99 curve-drop0.20 agent294 +night"] = eoc(0.99, AGENT, curve_drop=0.20, night=True)
    V["A7 eoc 0.98 curve-drop0.20 agent294"] = eoc(0.98, AGENT, curve_drop=0.20)
    # ---- round 4: the take-profit (the median graduate's pool peaks at 1.45x the graduation price by g+292, then
    # slides): its level, other entries with it
    for tp in (1.3, 1.4, 1.7, 2.0):
        V[f"A8 eoc 0.99 curve-drop0.20 tp{tp} agent294"] = eoc(
            0.99, {"kind": "tp", "x": tp, "then": AGENT}, curve_drop=0.20)
    V["A8 eoc 0.97 curve-drop0.20 tp1.5 agent294"] = eoc(0.97, {"kind": "tp", "x": 1.5, "then": AGENT},
                                                          curve_drop=0.20)
    V["A8 eoc 0.99 curve-drop0.20 tp1.5 g+120"] = eoc(0.99, {"kind": "tp", "x": 1.5,
                                                             "then": {"kind": "fixed", "T": 120.0}}, curve_drop=0.20)
    V["A8 eoc 0.99 curve-drop0.20 tp1.5 agent294 +night"] = eoc(0.99, {"kind": "tp", "x": 1.5, "then": AGENT},
                                                                 curve_drop=0.20, night=True)
    for tp in (1.3, 1.5):
        V[f"B2 pool g+0 tp{tp} agent294"] = pool_buy(0.0, {"kind": "tp", "x": tp, "then": AGENT})
    V["R5 rule + tp1.5 in the pool"] = rule({"kind": "tp", "x": 1.5, "then": TODAY})
    # ---- round 5: the take-profit on pool-only entries (a second mechanism) and on today's rule at A8's level
    V["D3 dip 0.25 under grad g+10..200 tp1.3 agent294"] = dip(0.25, 10.0, 200.0,
                                                              {"kind": "tp", "x": 1.3, "then": AGENT}, ref="grad")
    V["D3 dip 0.35 under high g+10..200 tp1.3 agent294"] = dip(0.35, 10.0, 200.0,
                                                              {"kind": "tp", "x": 1.3, "then": AGENT})
    V["C4 pool g+15 x<1.05 & flow30>0 tp1.5 agent294"] = pool_buy(
        15.0, {"kind": "tp", "x": 1.5, "then": AGENT}, cond=lambda s: s["x"] < 1.05 and s["flow30"] > 0)
    V["R6 rule + tp1.7 in the pool"] = rule({"kind": "tp", "x": 1.7, "then": TODAY})
    return V


EXTRA_TRIED = ["X6 stall classifier 0.97 (eoc_table, oof)", "X6 stall classifier 0.99 (eoc_table, oof)"]
