"""Report-only recorders (Nov 21, Ideas #406; research/quant/RECORDERS_NOV21.md, Part 1: the owner's choice).

Buy/sell round 2 found nothing that beats today's buy and sale. What it couldn't settle needs live data the bot sees but
didn't keep. These recorders keep it, from what the bot already reads or is pushed: no RPC request of their own.

1. "look": the coin's curve price at every 5-s scan for 2 min after each look decision, bought or not (the scan's own
   row and the on-chain feed's state), and the second the curve completed (x-entry 1 and 4; x-audit X1).
2. "shadow": why the shadow book didn't trade a look-buy: the race cut (a minute closed at the buy level, but the coin
   graduated before the next one opened), no candle entry (no minute closed there), or another reason (x-entry 2).
3. "agent": on each coin whose decision path was read, the buyback agent's last buy on its pool: its time, the agent's
   total spend, the pool price after it, and 15, 30 and 60 s after it where the path's own pool reads reach (x-stop 2).
4. "fill": each paper buy and sale: the decided price, the fill, and the dearest and cheapest curve state inside the 2-s
   fill window (the feed's writes, at once), then the coin's own trades in it (its decision path's raw trades, hours
   later) (x-entry 5, x-stop 5).
5. "bocpd" and "insider": watch lines, computed and never acted on: x-hazard's changepoint sale on each held position's
   curve net flow, every 5 s and on each trade, and the insider watch's whole balance series (x-hazard 2 and 3).

Blinding (ideas.md section 1): the rows hold prices after the bot's decisions, so nothing here shows them: no log line
carries a value, nothing goes to Telegram or /today, and `memebot doctor` shows counts, coverage and the recorders' own
errors (doctor_line). A later study is registered and read once.

The hooks the engine calls on its scan, buy and sell paths (on_*) only add to memory, and the engine calls them through
Engine._rec, which swallows anything they raise. The journal writes, the joins with the shadow book and the decision
paths, and the pruning run in the recorders' own loop (once). The rows go to the journal table recorder_rows, pruned
after recorders.retain_days.
"""

from __future__ import annotations

import json
import logging
import math
from collections import deque
from datetime import datetime, timezone
from typing import Any

from ..constants import PUMP_CURVE_K, PUMP_GRADUATION_MCAP_SOL, PUMP_TOTAL_SUPPLY_TOKENS

log = logging.getLogger(__name__)

VERSION = 2   # 2: the outside review's fixes (Nov 21: the changepoint's clip, a slot wait's look, ...), before any row
KV_KEY = "recorders"
ITEMS = ("look", "shadow", "agent", "fill", "bocpd", "insider")
GRAD_PRICE_SOL = PUMP_GRADUATION_MCAP_SOL / PUMP_TOTAL_SUPPLY_TOKENS
DAY = 86400.0

LOOK_S = 120.0             # x-entry 1: the scans of the two minutes after a look
SCAN_S = 5.0               # the scanner's cadence (strategies.boost.scan_interval_s): a look's slots
FILL_S = 2.0               # x-entry 5: the fill's window after the decision
FILL_DUE_S = 4.0           # ...read from the feed's writes this long after the decision
FEED_KEEP_S = 90.0         # the feed's writes kept in memory for the fill windows
JOIN_AFTER_S = 3 * 3600.0  # a fill's decision path is looked for from this long after it (its read waits for 2 h+)
JOIN_GIVE_UP_S = 3 * DAY   # ...until this long: then kept without it
FLAG_GIVE_UP_S = 3 * DAY   # a look-buy the shadow book hasn't settled by then is flagged "other"
FLAG_LOOKBACK_S = 8 * DAY
FLAG_READS = 50            # candle reads from the journal a pass
PASS_EVERY_S = 600.0       # the journal joins (items 2 and 4) run this often
KV_EVERY_S = 60.0
MAX_UNWRITTEN = 5000       # rows kept for a later write while the journal refuses them
WRITE_BACKOFF_S = 60.0     # ...tried again this long after a refusal: each refused commit holds the loop up to 2 s
MAX_PENDING = 2000         # looks and fills kept in memory at most (an engine run without the loop, a stalled one)
WATCH_S = 7200.0           # the 2 h time stop: a held coin's curve watch ends there at the latest
AFTER_S = 2.0              # a would-be sale's price this long after it (x-hazard 6.4: the fill)
MAX_OBS, MAX_ALARMS, MAX_POLLS = 3000, 60, 1500
# x-hazard's changepoint sale (research/quant/round2/x-hazard/xh_rules.py, bocpd; RESULTS.md section 6; the choice of
# every walk-forward fold): a Gaussian regime of known noise SIGMA SOL a 5-s step whose mean has the prior
# N(0, SIGMA0^2), hazard 1/LAM a step, run lengths 0..R steps (10 min); it would sell when P(run length < RECENT steps,
# i.e. a change within 30 s) >= P_ALARM and the regime's posterior mean <= MU_ALARM SOL a step. Its caller feeds it
# each step's net flow clipped to +-CLIP_SOL (xh_run.py bocpd_gen: np.clip(step_net, -15, 15)), and so does this one
STEP_S, SIGMA, SIGMA0, LAM, R, RECENT, P_ALARM, MU_ALARM = 5.0, 3.0, 5.0, 30.0, 120, 6, 0.5, -4.0
CLIP_SOL = 15.0


def clip(y: float) -> float:
    """A step's net flow as x-hazard fed its detector."""
    return max(-CLIP_SOL, min(CLIP_SOL, y))


def _x(price_sol: float | None) -> float | None:
    """A price as a share of the graduation price, 5 significant digits."""
    if not price_sol or price_sol <= 0:
        return None
    return float(f"{price_sol / GRAD_PRICE_SOL:.5g}")


def _x_of_v(v_sol: float | None) -> float | None:
    """The standard curve's price at virtual SOL reserves `v_sol` (price = v_sol^2 / k), as a share of graduation."""
    return _x(v_sol * v_sol / PUMP_CURVE_K) if v_sol and v_sol > 0 else None


def _r(x: float | None, nd: int = 1) -> float | None:
    return None if x is None else round(x, nd)


class Bocpd:
    """Adams & MacKay's run-length posterior exactly as xh_rules.bocpd (tests/test_recorders_nov21.py checks it against
    that code): weights over run lengths 0..r (the last lumps the longer ones), each with the sums of its regime's
    observations. `update` takes a 5-s step's net flow; `peek` says what it would give without keeping it."""

    def __init__(self, lam: float = LAM, sigma: float = SIGMA, sigma0: float = SIGMA0, r: int = R,
                 recent: int = RECENT) -> None:
        self.h, self.s2, self.p0, self.r, self.recent = 1.0 / lam, sigma * sigma, 1.0 / (sigma0 * sigma0), r, recent
        self.w = [1.0] + [0.0] * r
        self.sx = [0.0] * (r + 1)
        self.cnt = [0.0] * (r + 1)

    def _next(self, y: float) -> tuple[list[float], list[float], list[float]]:
        s2, p0, h, r = self.s2, self.p0, self.h, self.r
        pw = []
        for w, sx, n in zip(self.w, self.sx, self.cnt):
            if w == 0.0:
                pw.append(0.0)
                continue
            prec = p0 + n / s2
            var = s2 + 1.0 / prec
            d = y - (sx / s2) / prec
            pw.append(w * math.exp(-0.5 * d * d / var) / math.sqrt(var))
        nw = [sum(pw) * h] + [x * (1.0 - h) for x in pw[:-1]]
        nw[r] += pw[r] * (1.0 - h)
        tot = sum(nw)
        nw = [x / tot for x in nw] if tot > 0 else [1.0] + [0.0] * r
        nsx = [y] + [x + y for x in self.sx[:-1]]
        nsx[r] = self.sx[r] + y      # the lumped tail keeps growing (approximately), as xh_rules does
        ncnt = [1.0] + [x + 1.0 for x in self.cnt[:-1]]
        ncnt[r] = self.cnt[r] + 1.0
        return nw, nsx, ncnt

    def _stats(self, w: list[float], sx: list[float], cnt: list[float]) -> tuple[float, float]:
        s2, p0 = self.s2, self.p0
        mu = sum(wi * (s / s2) / (p0 + n / s2) for wi, s, n in zip(w, sx, cnt) if wi)
        return sum(w[:self.recent]), mu

    def update(self, y: float) -> tuple[float, float]:
        """(P(run length < recent), the regime's posterior mean) after the step's net flow `y`, kept."""
        self.w, self.sx, self.cnt = self._next(y)
        return self._stats(self.w, self.sx, self.cnt)

    def peek(self, y: float) -> tuple[float, float]:
        return self._stats(*self._next(y))


def alarm(pr: float, mu: float) -> bool:
    return pr >= P_ALARM and mu <= MU_ALARM


class CurveWatch:
    """One held position's changepoint watch: its curve's virtual SOL reserves as observed (the feed's writes and the
    engine's own reads of held coins), the net flow on the 5-s grid from the fill (e0 + 5k, the state standing at each
    grid time), the detector's statistics each step, and its alarms: every 5 s ("grid", the research's rule) and at each
    observed trade ("trade": the step so far taken as the step). Each alarm's price and the price AFTER_S later."""

    def __init__(self, mint: str, position_id: str | None, e0: float, v0: float, v0_src: str) -> None:
        self.mint, self.position_id, self.e0, self.v0, self.v0_src = mint, position_id, e0, v0, v0_src
        self.det = Bocpd()
        self.k = 0
        self.v_k = self.v_last = v0
        self.t_last = e0
        self.pend: list[tuple[float, float, bool, str]] = []
        self.obs: list[list[float]] = []
        self.pr: list[float] = []
        self.mu: list[float] = []
        self.alarms: list[dict] = []
        self.first: dict[str, dict] = {}
        self.due: list[tuple[float, dict]] = []
        self.on = {"grid": False, "trade": False}
        self.src = {"feed": 0, "read": 0}
        self.max_gap = 0.0
        self.truncated = False
        self.end: str | None = None
        self.ended_at: float | None = None

    def add(self, t: float, v_sol: float, complete: bool, src: str) -> None:
        self.pend.append((t, v_sol, complete, src))

    def advance(self) -> None:
        """Take the observations since the last call, in time order."""
        batch, self.pend = sorted(self.pend, key=lambda o: o[0]), []
        for t, v, complete, src in batch:
            if self.end is not None:
                return
            self.src[src] = self.src.get(src, 0) + 1
            if t <= self.e0:
                if not complete and v > 0:   # the state standing at the fill
                    self.v0, self.v0_src, self.v_k, self.v_last = v, src, v, v
                continue
            t = max(t, self.t_last)         # a read answered after a later write: as of its answer
            self.max_gap = max(self.max_gap, t - self.t_last)
            self._grid_to(t, inclusive=False)
            self._resolve(t, inclusive=False)
            if self.end is not None:
                return
            if complete:
                self._finish("completed", t)
                return
            if v <= 0:
                continue
            changed = abs(v - self.v_last) > 1e-9
            self.v_last, self.t_last = v, t
            if changed:
                if len(self.obs) < MAX_OBS:
                    self.obs.append([round(t - self.e0, 1), round(v, 4)])
                else:
                    self.truncated = True
                pr, mu = self.det.peek(clip(self.v_last - self.v_k))
                self._alarm("trade", t, pr, mu)
        if self.end is None:
            self._grid_to(self.t_last, inclusive=True)
            self._resolve(self.t_last, inclusive=True)

    def _grid_to(self, t: float, inclusive: bool) -> None:
        """Commit the grid steps up to `t` (all observations up to it taken): each step's net flow is the change in the
        state standing at its end."""
        while self.end is None:
            T = self.e0 + (self.k + 1) * STEP_S
            if T > t or (T == t and not inclusive):
                return
            if T >= self.e0 + WATCH_S:   # x-hazard's panel stops short of the 2 h stop too
                self._finish("2 h", self.e0 + WATCH_S)
                return
            pr, mu = self.det.update(clip(self.v_last - self.v_k))
            self.k += 1
            self.v_k = self.v_last
            self.pr.append(round(pr, 3))
            self.mu.append(round(mu, 2))
            self._alarm("grid", T, pr, mu)

    def _alarm(self, mode: str, t: float, pr: float, mu: float) -> None:
        on = alarm(pr, mu)
        if on and not self.on[mode]:   # an alarm's onset: the would-be sale (the first one of each mode sells)
            a = {"mode": mode, "t": round(t - self.e0, 1), "k": self.k, "pr": round(pr, 3), "mu": round(mu, 2),
                 "x": _x_of_v(self.v_last), "x2": None}
            kept = mode not in self.first
            if kept:
                self.first[mode] = a
            if len(self.alarms) < MAX_ALARMS:
                self.alarms.append(a)
                kept = True
            if kept:
                self.due.append((t + AFTER_S, a))
        self.on[mode] = on

    def _resolve(self, t: float, inclusive: bool) -> None:
        """Each alarm's price AFTER_S later: the state standing then, once every observation up to it is in."""
        keep = []
        for due, a in self.due:
            if due < t or (inclusive and due <= t):
                a["x2"] = _x_of_v(self.v_last)
            else:
                keep.append((due, a))
        self.due = keep

    def _finish(self, why: str, t: float) -> None:
        if self.end is None:
            self.end, self.ended_at = why, t

    def close(self, why: str, t: float) -> None:
        """The watch ends (the position left the curve, the bot stops): what is in is kept."""
        self.advance()
        self._finish(why, max(t, self.t_last))

    def row(self) -> dict:
        return {"v": VERSION, "mint": self.mint, "position_id": self.position_id, "e0": round(self.e0, 1),
                "v0": round(self.v0, 4), "v0_src": self.v0_src, "steps": self.k, "pr": self.pr, "mu": self.mu,
                "alarms": self.alarms, "first": self.first, "obs": self.obs, "truncated": self.truncated,
                "end": self.end, "ended_s": _r(None if self.ended_at is None else self.ended_at - self.e0),
                "src": self.src, "max_gap_s": round(self.max_gap, 1),
                "params": {"step_s": STEP_S, "sigma": SIGMA, "sigma0": SIGMA0, "lam": LAM, "r": R, "recent": RECENT,
                           "p": P_ALARM, "mu": MU_ALARM, "clip_sol": CLIP_SOL, "after_s": AFTER_S}}


# ------------------------------------------------------------------------------------------------- item 2's rule


def look_buy(t) -> bool:
    """A coin the bot's own look bought: the rule passed it (rule_passes), or it bought it, or only paper's own state
    refused it after the look (boost.bot_would_buy)."""
    from .boost import bot_would_buy

    return bool((t.features or {}).get("rule_passes")) or bot_would_buy(t)


def miss_reason(t, saved: dict, buy_frac: float | None, on_close: bool) -> tuple[str, dict]:
    """Why the shadow book's replay never entered a look-buy it says "never reached the entry level on the curve" for,
    from the candles it kept (shadow_candles), by the replay's own entry rule (boost.replay_variant): "race cut" when a
    minute did close at the level but the coin graduated before the next minute opened (a touch too close to the
    graduation without entry_on_close), "no candle entry" when no minute closed there, "other" otherwise."""
    from .boost import CANDLE_KEEP_S, TOUCH_REACT_S

    candles, g = saved.get("candles") or [], saved.get("g")
    if buy_frac is None:
        return "other", {"why": "no buy level"}
    level = buy_frac * GRAD_PRICE_SOL
    if t.price_sol >= level:
        return "other", {"why": "at the level at its trigger"}
    last_at_level = None
    if on_close:
        # the replay leaves out its list's last candle (it needs the next one's open); the kept list is cut at
        # CANDLE_KEEP_S, so its last candle is the replay's last only when the cut didn't bite
        cut_short = bool(candles) and candles[-1][0] >= t.ts + CANDLE_KEEP_S - 60
        pool = candles if cut_short else candles[:-1]
        hits = [c for c in pool if c[0] > t.ts - 60 and c[4] >= level]
        late = [c for c in hits if g is not None and c[0] + 60 > g]
        if candles and not cut_short:
            # the dropped last candle: a coin that ran to graduation inside its minute with no pool candle after it
            # (the candle source's choice) is the same race as one with a pool candle after it (outside review, S3)
            c = candles[-1]
            last_at_level = c[0] > t.ts - 60 and c[4] >= level
            if last_at_level and g is not None and c[0] + 60 > g:
                hits, late = hits + [c], late + [c]
    else:
        hits = [c for c in candles if c[0] + 60 > t.ts and c[2] >= level]
        late = [c for c in hits if g is not None and c[0] + 30 + TOUCH_REACT_S > g]
    ev = {"at_level": len(hits), "cut": len(late), "candles": len(candles), "last_at_level": last_at_level,
          "g_after_trigger_s": None if g is None else round(g - t.ts, 1)}
    if hits and len(late) == len(hits):
        return "race cut", ev
    if not hits:
        return "no candle entry", ev
    return "other", {**ev, "why": "the kept candles hold an entry"}


# ------------------------------------------------------------------------------------------------- item 3's summary


def _standing(windows: list[tuple], at: float) -> float | None:
    """The price standing at `at` from a covered window that holds it: the last priced trade at or before it, else the
    window's opening price. None when no covered read reaches it."""
    for a, z, covered, open_px, rows in windows:
        if not covered or not a <= at <= z:
            continue
        px = open_px
        for ts, p in rows:
            if ts <= at and p and p > 0:
                px = p
        return px
    return None


def agent_summary(g: float, buys: list[tuple[float, float, float]], agent_covered: bool,
                  windows: list[tuple[float, float, bool, float | None, list[tuple[float, float]]]]) -> dict:
    """The agent's buys [(time, SOL, the pool price after it)] in time order, and the pool's reads [(from, to, covered,
    the price standing at from, [(time, price after each trade)])]: its last buy and the price 15, 30 and 60 s after it
    where a read reaches (the rest is listed in not_read: reading it would cost new requests)."""
    out: dict[str, Any] = {"agent_covered": bool(agent_covered), "n_buys": len(buys),
                           "windows": [[round(a - g, 1), round(z - g, 1), bool(c)] for a, z, c, _, _ in windows]}
    if not buys:
        return out
    last_ts, _, last_px = buys[-1]
    out.update(spend_sol=round(sum(b[1] for b in buys), 4), first_s=round(buys[0][0] - g, 1),
               last_s=round(last_ts - g, 1), x_at=_x(last_px) if last_px and last_px > 0
               else _x(_standing(windows, last_ts)))
    after, not_read = {}, []
    for k in (15, 30, 60):
        px = _standing(windows, last_ts + k)
        after[str(k)] = _x(px)
        if px is None:
            not_read.append(k)
    out["after"], out["not_read"] = after, not_read
    return out


def chain_evidence(spans: dict, windows: dict) -> tuple[list, bool, list]:
    """agent_summary's inputs from a chain decision path (data/chain_paths.Span rows, boost.chain_windows' windows)."""
    from ..data.chain_paths import R_PX, R_SOL, R_TS

    ag = spans.get("agent")
    buys = [(r[R_TS], r[R_SOL], r[R_PX]) for r in (ag.rows if ag is not None else [])]
    pool = []
    for name in ("graduation", "sale"):
        sp, w = spans.get(name), windows.get(name)
        if sp is None or w is None:
            continue
        pool.append((w[0], w[1], bool(sp.covered), sp.before[R_PX] if sp.before is not None else None,
                     [(r[R_TS], r[R_PX]) for r in sp.rows]))
    return buys, bool(ag is not None and ag.covered), pool


def pumpfun_evidence(seen: dict, g: float) -> tuple[list, bool, list]:
    """agent_summary's inputs from a decision path read from pump.fun's list (rows [time, wallet, buy?, SOL, tokens,
    price]): the agent's wallet is the one boost._agent_buys finds."""
    from .boost import _agent_buys

    if "graduation" not in seen:
        return [], False, []
    a, z, rows, covered = seen["graduation"]
    times = set(_agent_buys(rows, g))
    by: dict[str, list] = {}
    for r in rows:
        if r[0] >= g and round(r[0], 1) in times and r[2]:
            by.setdefault(r[1], []).append(r)
    mine = max(by.values(), key=len) if by else []
    before = [r for r in rows if r[0] < a and r[5] and r[5] > 0]
    pool = [(a, z, bool(covered), before[-1][5] if before else None, [(r[0], r[5]) for r in rows if r[0] >= a])]
    return [(r[0], r[3], r[5]) for r in mine], bool(covered), pool


# ------------------------------------------------------------------------------------------------- the recorders


class Recorders:
    """All five in one place: the hooks (on_*, memory only), the loop's pass (once), the rows."""

    def __init__(self, rcfg, boost_cfg, store) -> None:
        self.rcfg, self.boost_cfg, self.store = rcfg, boost_cfg, store
        self.on = {"look": bool(rcfg.looks), "shadow": bool(rcfg.shadow_flags), "agent": bool(rcfg.agent),
                   "fill": bool(rcfg.fills), "watch": bool(rcfg.watch)}
        self.feed = None
        self._looks: dict[str, dict] = {}
        self._fills: list[dict] = []
        self._feed_log: deque = deque()          # (time, curve, x or None when complete) of every feed write
        self._watches: dict[str, CurveWatch] = {}
        self._watch_curve: dict[str, str] = {}   # curve -> the watched mint
        self._insider: dict[str, dict] = {}
        self._flagged: set[str] | None = None    # item 2's keys (loaded from the journal at the first pass)
        self._shadow_waiting = 0
        self._out: list[tuple] = []
        self.errors: dict[str, int] = {}
        self.written = 0
        self.write_failed = 0
        self.dropped = 0                         # looks and fills not kept: MAX_PENDING was reached
        self._write_after = -1e18                # a refused write: no journal write before this (WRITE_BACKOFF_S)
        self._pass_at = -1e18
        self._kv_at = -1e18
        self._pruned_day: str | None = None
        self._warned_at = -1e18

    # --- bookkeeping ---------------------------------------------------------------------------------------------

    def failed(self, name: str, exc: BaseException, now: float | None = None) -> None:
        """A recorder's own failure: counted, logged by kind only (a value in a log line could be a result)."""
        try:
            self.errors[name] = self.errors.get(name, 0) + 1
            log.debug("recorder %s failed: %s", name, type(exc).__name__)
            if now is not None and now - self._warned_at >= 3600:
                self._warned_at = now
                log.warning("report-only recorders: %d failure(s) so far (by hook: %s); trading is unaffected",
                            sum(self.errors.values()), ", ".join(f"{k} {v}" for k, v in sorted(self.errors.items())))
        except Exception:
            pass

    def _put(self, item: str, key: str, ts: float, data: dict, done: bool = True) -> None:
        self._out.append((item, key, float(ts), 1 if done else 0, json.dumps(data, separators=(",", ":"))))

    def attach(self, feed=None, shadow=None) -> None:
        """The on-chain curve feed's writes (items 1, 4, 5) and the decision paths' reads (item 3)."""
        if feed is not None and (self.on["look"] or self.on["fill"] or self.on["watch"]):
            self.feed = feed
            if self.on_feed_write not in feed.listeners:
                feed.listeners.append(self.on_feed_write)
        if shadow is not None and self.on["agent"]:
            shadow.path_listener = self.on_decision_path

    # --- hooks: memory only ----------------------------------------------------------------------------------------

    def on_look(self, t, look_at: float, clocks: dict, bought: bool, decision: str, rule: str | None,
                again: bool, decided_frac: float | None = None) -> None:
        """A look decision (Engine._boost_buy, its trigger `t`): its window opens at the look's scan. A later decision
        inside the window (a slot wait's) joins it; one after it (a slot wait's buy minutes later) opens its own,
        marked `again` (outside review, S1)."""
        if not self.on["look"]:
            return
        mint = t.mint
        lk = self._looks.get(mint)
        if lk is not None and look_at - lk["look_at"] < LOOK_S:
            dt = round(look_at - lk["look_at"], 1)
            if len(lk["decisions"]) < 30:
                lk["decisions"].append([dt, decision, bool(bought)])
            if bought and lk.get("bought_s") is None:   # bought inside the window: when
                lk["bought_s"] = dt
            return
        if lk is not None:
            del self._looks[mint]
            self._look_row(lk)
        if len(self._looks) >= MAX_PENDING:
            self.dropped += 1
            return
        self._looks[mint] = {"mint": mint, "look_at": look_at, "clocks": clocks, "bought": bool(bought),
                             "bought_s": 0.0 if bought else None, "decision": decision, "rule": rule,
                             "again": bool(again),
                             "frac0": _r(getattr(t, "frac", None), 5), "decided_x": decided_frac, "path": [],
                             "scans": 0, "priced": 0, "completed_at": None, "completed_src": None,
                             "migration_at": None, "decisions": []}

    def _feed_state(self, mint: str, now: float):
        """The feed's state for `mint` while it is the chain's (FeedCurvePrices.trusted's test), else None."""
        feed = self.feed
        if feed is None:
            return None
        st = feed.curves.get(feed.by_mint.get(mint, ""))
        if st is None:
            return None
        if st.complete:
            return st
        if feed.connected_at is None or st.updated_at < feed.connected_at or st.curve in getattr(feed, "_stale", ()) \
                or not feed.live(now):
            return None
        return st

    def _complete(self, lk: dict, at: float, src: str) -> None:
        if lk["completed_at"] is None or at < lk["completed_at"]:
            lk["completed_at"], lk["completed_src"] = at, src

    def on_scan(self, coins: list, now: float) -> None:
        """A BOOST scan (Engine.boost_once; [] when it failed): one point on each open look's path."""
        if not self._looks:
            return
        rows = {}
        for c in coins or ():
            m = c.get("mint") if isinstance(c, dict) else None
            if m in self._looks:
                rows[m] = c
        for m, lk in self._looks.items():
            dt = now - lk["look_at"]
            # a scan every SCAN_S plus the scan's own time: the 24th lands a little after 120 s (outside review, S2)
            if dt <= 0 or dt > LOOK_S + 2 * SCAN_S:
                continue
            lk["scans"] += bool(coins)
            c, sx = rows.get(m), None
            if c is not None:
                if c.get("complete"):
                    self._complete(lk, now, "scan")
                    sx = 1.0
                else:
                    try:
                        sx = round(float(c.get("market_cap") or 0) / PUMP_GRADUATION_MCAP_SOL, 5) or None
                    except (TypeError, ValueError):
                        sx = None
            st, fx = self._feed_state(m, now), None
            if st is not None:
                if st.complete:
                    self._complete(lk, st.completed_at or now, "feed")
                    fx = 1.0
                else:
                    fx = round(st.frac, 5)
            lk["priced"] += sx is not None or fx is not None
            lk["path"].append([round(dt, 1), sx, fx])

    def on_migration(self, ev) -> None:
        """PumpPortal's migration event (the stream the bot already reads)."""
        lk = self._looks.get(ev.mint)
        if lk is not None and lk["migration_at"] is None and ev.ts >= lk["look_at"]:
            lk["migration_at"] = ev.ts

    def on_feed_write(self, st) -> None:
        """Each write the on-chain curve feed applies (CurveFeed.listeners)."""
        t = st.updated_at
        if self.on["fill"]:
            log_ = self._feed_log
            log_.append((t, st.curve, None if st.complete else st.frac))
            while log_ and log_[0][0] < t - FEED_KEEP_S:
                log_.popleft()
        mint = self._watch_curve.get(st.curve)
        if mint is not None and (w := self._watches.get(mint)) is not None:
            w.add(t, st.v_sol, st.complete, "feed")
        if st.complete and self._looks and self.feed is not None:
            la = self.feed.launches.get(st.curve)
            lk = self._looks.get(la.mint) if la is not None else None
            if lk is not None and (st.completed_at or t) >= lk["look_at"]:
                self._complete(lk, st.completed_at or t, "feed")

    def on_curve_read(self, mint: str, now: float, cp) -> None:
        """A held curve coin's read `cp` (Engine._curve_price_jobs' 2-s pass; the feed's word where it is the
        chain's)."""
        w, complete = self._watches.get(mint), bool(cp.complete)
        if w is not None:
            w.add(now, float(cp.v_sol), complete, "read")
        if complete and (lk := self._looks.get(mint)) is not None and now >= lk["look_at"]:
            self._complete(lk, now, "read")

    def on_fill(self, side: str, req, fill, filled_at: float, latency_ms: float | None = None) -> None:
        """A buy or sale that filled (Engine.try_enter, Engine._sell): its order `req` (the decided price and time, the
        position it opens or sells) and its fill. Paper's fills only; live's would need its record's price."""
        stage = getattr(req.stage, "value", str(req.stage))
        sol = req.sol_price_usd if req.sol_price_usd and req.sol_price_usd > 0 else None
        decided = req.reference_price_usd
        if self.on["fill"] and fill.simulated:
            if len(self._fills) >= MAX_PENDING:
                self.dropped += 1
            else:
                self._fills.append({"side": side, "mint": req.mint, "position_id": req.position_id,
                                    "strategy": req.strategy, "stage": stage, "decided_at": req.decided_at,
                                    "filled_at": filled_at, "latency_ms": _r(latency_ms), "reason": req.reason,
                                    "sol_usd": _r(sol, 4), "decided_x": _x(decided / sol) if decided and sol else None,
                                    "fill_x": _x(fill.price_usd / sol) if fill.price_usd and sol else None})
        if self.on["watch"] and side == "buy" and req.strategy == "boost" and stage == "curve":
            self._watch_open(req.mint, req.position_id, filled_at, decided / sol if decided and sol else None)

    def _watch_open(self, mint: str, position_id: str | None, e0: float, price_sol: float | None) -> None:
        if mint in self._watches:
            return
        st = self._feed_state(mint, e0)
        if st is not None and not st.complete and st.v_sol > 0:
            v0, src = st.v_sol, "feed"
        elif price_sol and price_sol > 0:
            v0, src = math.sqrt(price_sol * PUMP_CURVE_K), "decided"   # the standard curve at the decided price
        else:
            return
        self._watches[mint] = CurveWatch(mint, position_id, e0, v0, src)
        if self.feed is not None and (curve := self.feed.by_mint.get(mint)):
            self._watch_curve[curve] = mint

    def on_insider_poll(self, mint: str, now: float, w, cp, held: bool) -> None:
        """One poll of the insider watch (Engine.insider_alarm_once, after InsiderAlarm.check)."""
        if not self.on["watch"] or w is None:
            return
        s = self._insider.get(mint)
        if s is not None and s["armed_at"] != w.armed_at:
            self._insider_row(s, "re-armed")
            s = None
        if s is None:
            # checks from the arming's 0: a first poll whose read failed isn't kept as "nothing sold" (review, S6)
            s = self._insider[mint] = {"mint": mint, "armed_at": w.armed_at, "accounts": len(w.accounts),
                                       "supply_pct": round(w.total / 1e15 * 100, 3), "held": bool(held), "polls": [],
                                       "checks": 0, "truncated": False}
        bal = getattr(w, "balance", None)
        if w.checks == s["checks"] or bal is None:
            return   # this poll's read failed: nothing new
        s["checks"], s["held"] = w.checks, s["held"] or bool(held)
        x = None if cp is None or getattr(cp, "complete", False) else _x(getattr(cp, "price_sol", None))
        if len(s["polls"]) < MAX_POLLS:
            s["polls"].append([round(now - w.armed_at, 1), round(bal / w.total, 5) if bal is not None and w.total
                               else None, round(w.sold_share, 5), x])
        else:
            s["truncated"] = True

    def on_decision_path(self, src: str, t, d: float, g: float | None, evidence: dict) -> None:
        """A decision path the shadow book just kept (ShadowBook.path_listener): its reads, already made. Dated at the
        decision whether or not the coin graduated, so a day's count can't lean on graduations."""
        try:
            f = t.features or {}
            row: dict[str, Any] = {"v": VERSION, "mint": t.mint, "d": round(d, 1), "g": _r(g), "src": src,
                                   "bought": bool(f.get("buy_submitted_at"))}
            if g is not None:
                if src == "chain":
                    buys, covered, pool = chain_evidence(evidence.get("spans") or {}, evidence.get("windows") or {})
                else:
                    buys, covered, pool = pumpfun_evidence(evidence.get("seen") or {}, g)
                row.update(agent_summary(g, buys, covered, pool))
            self._put("agent", f"{t.mint}:{d:.1f}", d, row)
        except Exception as exc:   # counted where doctor sees it, not only in boost's debug line (review, S5)
            self.failed("agent", exc)

    # --- the loop --------------------------------------------------------------------------------------------------

    def once(self, now: float, held_curve: dict[str, str] | None = None, insider: set | None = None,
             trades: list | None = None) -> int:
        """The recorders' pass (Engine.recorders_once, every few seconds): finish what is due, join, write, prune.
        held_curve: the open BOOST positions still on the curve (mint -> position id); insider: the mints the insider
        watch still follows; trades: the shadow book's trades. Returns the rows written."""
        for name, fn in (("looks", lambda: self._looks_due(now)), ("fills", lambda: self._fills_due(now)),
                         ("bocpd", lambda: self._watches_due(now, held_curve)),
                         ("insider", lambda: self._insider_due(now, insider))):
            try:
                fn()
            except Exception as exc:
                self.failed(name, exc, now)
        if now - self._pass_at >= PASS_EVERY_S:
            self._pass_at = now
            for name, fn in (("shadow", lambda: self._flags(now, trades)), ("join", lambda: self._joins(now))):
                try:
                    fn()
                except Exception as exc:
                    self.failed(name, exc, now)
        n = self.flush(now)
        try:
            self._prune(now)
        except Exception as exc:
            self.failed("prune", exc, now)
        return n

    def stop(self, now: float) -> int:
        """The bot stops: what is open is kept as it stands."""
        jobs = [("looks", lambda lk=lk: self._look_row(lk)) for lk in self._looks.values()]
        jobs.append(("fills", lambda: self._fills_due(now + FILL_DUE_S + FILL_S)))
        jobs += [("bocpd", lambda w=w: self._watch_row(w, "stopped", now)) for w in self._watches.values()]
        jobs += [("insider", lambda s=s: self._insider_row(s, "stopped")) for s in self._insider.values()]
        for name, fn in jobs:
            try:
                fn()
            except Exception as exc:
                self.failed(name, exc, now)
        self._looks.clear()
        return self.flush(now, final=True)

    def _refused(self, name: str, exc: BaseException, now: float) -> None:
        """A journal write was refused: each refused commit holds the event loop for the journal's busy timeout, so no
        write is tried again for WRITE_BACKOFF_S (outside review, S4); the rows wait in memory meanwhile."""
        self._write_after = now + WRITE_BACKOFF_S
        self.failed(name, exc, now)

    def flush(self, now: float, final: bool = False) -> int:
        """Write the rows waiting (and every KV_EVERY_S the status doctor reads). `final`: the bot stops, one try
        whatever the back-off."""
        self._out = self._out[-MAX_UNWRITTEN:]
        if now < self._write_after and not final:
            return 0
        n = 0
        if self._out:
            rows, self._out = self._out, []
            try:
                self.store.recorder_put(rows)
                n = len(rows)
                self.written += n
            except Exception as exc:
                self.write_failed += 1
                self._out = (rows + self._out)[-MAX_UNWRITTEN:]
                self._refused("write", exc, now)
                return 0
        if final or now - self._kv_at >= KV_EVERY_S:
            self._kv_at = now
            try:
                self.store.kv_set(KV_KEY, {"v": VERSION, "at": round(now, 1), "on": self.on, "errors": self.errors,
                                           "written": self.written, "write_failed": self.write_failed,
                                           "unwritten": len(self._out), "dropped": self.dropped,
                                           "shadow_waiting": self._shadow_waiting,
                                           "open": {"looks": len(self._looks), "watches": len(self._watches),
                                                    "insider": len(self._insider)}})
            except Exception as exc:
                self._refused("kv", exc, now)
        return n

    def _prune(self, now: float) -> None:
        day = datetime.fromtimestamp(now, tz=timezone.utc).strftime("%Y-%m-%d")
        if day == self._pruned_day or now < self._write_after:
            return
        self._pruned_day = day
        keep = float(self.rcfg.retain_days)
        if keep > 0:
            try:
                self.store.recorder_prune(now - keep * DAY)
            except Exception as exc:
                self._refused("prune", exc, now)

    # --- item 1 ------------------------------------------------------------------------------------------------------

    def _looks_due(self, now: float) -> None:
        for m, lk in list(self._looks.items()):
            if now - lk["look_at"] > LOOK_S + 2 * SCAN_S:
                del self._looks[m]
                self._look_row(lk)

    def _look_row(self, lk: dict) -> None:
        at = lk["look_at"]

        def rel(x: float | None) -> float | None:
            return None if x is None else round(x - at, 1)
        data = {"v": VERSION, **{k: lk.get(k) for k in ("mint", "clocks", "bought", "bought_s", "decision", "rule",
                                                        "again", "frac0", "decided_x", "path", "scans", "priced",
                                                        "completed_src", "decisions")},
                "look_at": round(at, 1), "slots": int(LOOK_S / SCAN_S), "completed_s": rel(lk.get("completed_at")),
                "migration_s": rel(lk.get("migration_at"))}
        self._put("look", f"{lk['mint']}:{at:.1f}", at, data)

    # --- item 4 ------------------------------------------------------------------------------------------------------

    def _fills_due(self, now: float) -> None:
        keep = []
        for f in self._fills:
            if now < f["decided_at"] + FILL_DUE_S:   # the window's last writes still on their way
                keep.append(f)
                continue
            f = {"v": VERSION, **f, "feed": self._feed_window(f), "path": None}
            # BOOST's own coins get a decision path (their raw trades around the buy and the exits); others don't
            done = f["strategy"] != "boost"
            if done:
                f["path"] = {"why": "no decision path for this strategy"}
            self._put("fill", f"{f['position_id']}:{f['side']}:{f['decided_at']:.1f}", f["decided_at"], f, done)
        self._fills = keep

    def _feed_window(self, f: dict) -> dict | None:
        """The feed's curve states for the coin inside [decided, decided + FILL_S], and the one standing at the
        decision. None for a pool trade or without the feed."""
        feed = self.feed
        if f["stage"] != "curve" or feed is None:
            return None
        curve = feed.by_mint.get(f["mint"])
        if curve is None:
            return {"n": 0, "why": "not followed by the feed"}
        a, z = f["decided_at"], f["decided_at"] + FILL_S
        xs, open_x, completed = [], None, False
        for t, c, x in self._feed_log:
            if c != curve:
                continue
            if t < a:
                open_x = x
            elif t <= z:
                if x is None:
                    completed = True
                else:
                    xs.append(x)
        reach = bool(self._feed_log) and self._feed_log[0][0] <= a and feed.connected_at is not None \
            and feed.connected_at <= a
        out = {"n": len(xs), "open_x": _r(open_x, 5), "live": reach}
        if xs:
            out.update(max_x=round(max(xs), 5), min_x=round(min(xs), 5))
        if completed:
            out["completed"] = True
        return out

    def _joins(self, now: float) -> None:
        """Each fill's trades inside its window, from its coin's decision path (journal decision_raw: the raw trades
        around the buy and the exit moments, read by the decision paths anyway)."""
        from ..data.chain_paths import R_FILL, R_PX, R_TS

        rows = self.store.recorder_pending("fill", now - JOIN_AFTER_S, 100)
        for key, ts, data in rows:
            raw = self.store.decision_raw_get(data["mint"])
            if raw is None:
                if now - ts < JOIN_GIVE_UP_S:
                    continue
                data["path"] = {"why": "no decision path"}
            else:
                a, z = data["decided_at"], data["decided_at"] + FILL_S
                found = None
                for name, w in sorted((raw.get("windows") or {}).items(), key=lambda kv: not kv[1].get("covered")):
                    if w.get("from") is not None and w["from"] <= a and z <= w.get("to", -1):
                        found = (name, w)
                        break
                if found is None:
                    if now - ts < JOIN_GIVE_UP_S and raw.get("decided_at", 0) < data["decided_at"] - 7200:
                        continue   # an older path of the same mint: this one's comes later
                    data["path"] = {"why": "outside the decision path's reads"}
                else:
                    name, w = found
                    inside = [r for r in w.get("trades") or [] if math.floor(a) <= r[R_TS] <= z]
                    px = [r[R_PX] for r in inside if r[R_PX] and r[R_PX] > 0]
                    fl = [r[R_FILL] for r in inside if r[R_FILL] and r[R_FILL] > 0]
                    data["path"] = {"window": name, "covered": bool(w.get("covered")), "n": len(inside),
                                    **({"px_max": _x(max(px)), "px_min": _x(min(px))} if px else {}),
                                    **({"fill_max": _x(max(fl)), "fill_min": _x(min(fl))} if fl else {}),
                                    "block_time_s": 1}
            self._put("fill", key, ts, data, True)

    # --- item 5 ------------------------------------------------------------------------------------------------------

    def _watches_due(self, now: float, held_curve: dict[str, str] | None) -> None:
        for m, w in list(self._watches.items()):
            try:
                w.advance()
                why = w.end
                if why is None and held_curve is not None and m not in held_curve and now - w.e0 > 10.0:
                    why = "left the curve"
                if why is None and now - w.e0 > WATCH_S + 60.0:
                    why = "2 h"
                if why is not None:
                    self._watch_row(w, why, now)
            except Exception as exc:   # one broken watch is dropped; the others go on
                self._watches.pop(m, None)
                self.failed("bocpd", exc, now)

    def _watch_row(self, w: CurveWatch, why: str, now: float) -> None:
        w.close(why, now)
        self._watches.pop(w.mint, None)
        for c in [c for c, m in self._watch_curve.items() if m == w.mint]:
            del self._watch_curve[c]
        self._put("bocpd", f"{w.position_id or w.mint}:{w.e0:.1f}", w.e0, w.row())

    def _insider_due(self, now: float, insider: set | None) -> None:
        for m, s in list(self._insider.items()):
            if (insider is not None and m not in insider) or now - s["armed_at"] > WATCH_S + 600.0:
                self._insider_row(s, "the watch ended")

    def _insider_row(self, s: dict, why: str) -> None:
        if self._insider.get(s["mint"]) is s:
            del self._insider[s["mint"]]
        data = {"v": VERSION, **{k: v for k, v in s.items() if k != "checks"}, "armed_at": round(s["armed_at"], 1),
                "end": why}
        self._put("insider", f"{s['mint']}:{s['armed_at']:.1f}", s["armed_at"], data)

    # --- item 2 ------------------------------------------------------------------------------------------------------

    def _flags(self, now: float, trades: list | None) -> None:
        if not self.on["shadow"] or not trades:
            return
        if self._flagged is None:
            self._flagged = self.store.recorder_keys("shadow", now - FLAG_LOOKBACK_S - DAY)
        bc = self.boost_cfg
        reads, waiting = 0, 0
        for t in trades:
            if now - t.ts > FLAG_LOOKBACK_S:
                continue
            key = f"{t.mint}:{t.ts:.1f}"
            if key in self._flagged or not look_buy(t):
                continue
            flag, ev = None, {}
            if t.ret_pct is not None:
                flag = "traded"
                passes = (t.features or {}).get("rule_passes") or []
                if t.entry_ts is not None and passes:
                    ev = {"entry_after_look_s": round(t.entry_ts - float(passes[0]), 1)}
            elif not t.done:
                if now - t.ts > FLAG_GIVE_UP_S:
                    flag, ev = "other", {"why": "never settled"}
            elif (t.reason or "").startswith("never reached the entry level"):
                if reads >= FLAG_READS:
                    waiting += 1
                    continue
                reads += 1
                saved = self.store.candles_get(t.mint)
                if saved is not None:
                    flag, ev = miss_reason(t, saved, bc.buy_frac, bc.buy_check_s > 0)
                elif now - t.ts > FLAG_GIVE_UP_S:
                    flag, ev = "other", {"why": "no candles kept"}
            else:
                flag = "other"
            if flag is None:
                waiting += 1
                continue
            f = t.features or {}
            self._put("shadow", key, t.ts, {"v": VERSION, "mint": t.mint, "trigger_ts": round(t.ts, 1),
                                            "look_at": (f.get("rule_passes") or [None])[0], "decision": t.decision,
                                            "flag": flag, "reason": t.reason, **ev})
            self._flagged.add(key)
        self._shadow_waiting = waiting
        if len(self._flagged) > 20_000:
            self._flagged = None   # reloaded from the journal next pass


def doctor_line(store, cfg, now: float) -> tuple[bool | None, str] | None:
    """`memebot doctor`: one line, counts and coverage only. Nothing a row holds is shown: a price, a sale, a
    graduation or a split by any of them would be a result (the blinding rule). None without the table."""
    rc = getattr(cfg, "recorders", None)
    on = bool(rc is not None and rc.part1)
    try:
        counts = store.recorder_counts(now - DAY)
        total, mb = store.recorder_size()
        looks = store.recorder_rows("look", now - DAY)
        waiting_fills = store.recorder_counts(0.0, waiting=True).get("fill", 0)
        st = store.kv_get(KV_KEY) or {}
    except Exception:
        return None
    if not on and not total:
        return None
    slots = sum(int(r.get("slots") or 0) for r in looks)
    seen = sum(min(int(r.get("scans") or 0), int(r.get("slots") or 0)) for r in looks)
    errors = sum((st.get("errors") or {}).values()) + int(st.get("dropped") or 0)   # a refused write is in errors
    age = (now - float(st["at"])) / 60 if st.get("at") else None
    text = (f"report-only recorders (Part 1; counts only, nothing shown before a registered read)"
            f"{'' if on else ' [OFF]'}: last 24 h: looks {counts.get('look', 0)}"
            + (f" (scans seen {seen / slots:.0%})" if slots else "")
            + f", shadow flags {counts.get('shadow', 0)} ({int(st.get('shadow_waiting') or 0)} waiting)"
            f", agent {counts.get('agent', 0)}, fills {counts.get('fill', 0)} ({waiting_fills} waiting for their "
            f"decision path), changepoint watch {counts.get('bocpd', 0)}, insider series {counts.get('insider', 0)}; "
            f"recorder errors {errors}" + (f", last pass {age:,.0f} min ago" if age is not None else "")
            + f"; {total:,} rows, {mb:,.1f} MB (kept {float(rc.retain_days) if rc is not None else 120.0:g} days)")
    return (None if not on or errors or (age is not None and age > 30) else True), text
