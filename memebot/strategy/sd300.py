"""Test SD300: the free-plan sudden-death filter as a flag on today's buys, paper only (registered Nov 21, the owner's
"1"; research/PAPER_TEST_SD300_NOV21.md, every number a constant below).

WHAT IT IS: a flag, not a trade. At each of today's rule's buys (a BOOST look whose verdict is "bought": the rule
passed at the look, whatever the account then said), it records whether the filter would have skipped it. Nothing in
BOOST reads it: no order, position, wallet, vault, slot, certification or fingerprint changes.

THE RULE
- D is the look's decision time (the rule's checks done, the shadow trade's `decided_at`).
- At D the coin's last 300 curve trades with block time at or before D - 1 s are read from the chain (Helius
  getTransactionsForAddress, confirmed, failed transactions left out; data/chain_tape.py last_trades). The same list
  serves twice: the coin's own wallets, and this look's rows in the record.
- THE RECORD (`Record`): one row a (wallet, look) pair, the wallet's trades, SOL and tokens bought and sold in the
  look's list, keyed by the look (never the mint alone). A row's outcome is public at R: the coin's graduation time if
  it graduated within 4 h of the look's trigger, else the trigger + 4 h, always from that look's own trigger. A
  graduated holding is marked at the graduation price, a non-graduate's at 0. As the audit's fixed registry
  (round2/audit/fix_tape.py keeps one row a (wallet, coin), the first trigger day's), a wallet's row on a coin comes
  from the earliest look that holds it.
- THE FEATURES (`features`): (e)'s x_ set exactly as research/quant/round2/nevergrad/ng_x2.py `lookup` computes it,
  in plain Python, over the rows with R < D - 1 s from the last 7 days, never the coin being judged; weighted by
  each buyer's unsold tokens in the coin's own list. The creator ones are left out (a list of the last trades has no
  creator), as ng_tape.py does.
- THE SCORE (`Model`): research/quant/round2/sd300_model.json, checked by its SHA-256 at load: x = clip((feature -
  median) / IQR, -3, 3), a missing feature takes its median, score = sum(coef * x).
- THE FLAG: skip when the score is above the 70th percentile (numpy's linear one) of the scores of the rule's buys
  in the 7 days before D (rolling, causal, scores only).
- WARM-UP: buys in the first 7 days are scored but not counted in the read.

THE FETCH NEVER DELAYS A BUY: `on_look` only spawns a task (no I/O); the task reads by block time, so its answer
is the same whenever it lands, and it records its latency. While the month's RPC projection is over its budget no
fetch is made ("skipped: rpc budget", a data gap).

THE READ (research/sd300_read.py, once, through research/registry.py): `window` and `verdict` below. Before it is
due, only mechanism leaves this module (`mechanism_lines`, `doctor_lines`, `status`): counts and timings, never a
price, a return, or a graduation count of flagged or kept buys (the blinding rule, ideas.md section 1).
"""

from __future__ import annotations

import asyncio
import bisect
import hashlib
import json
import logging
import math
import random
import statistics
import struct
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from .paper_tests import DAY, Book, G, day_of

log = logging.getLogger(__name__)

TEST, NAME = "sd300", "SD300"
VERSION = 1
N_TRADES = 300                # the coin's last 300 curve trades
LAG_S = 1.0                   # ...with block time at or before D - 1 s; the record's rows need R < D - 1 s
MAX_PAGES = 6                 # a page is 100 transactions (10 credits); 3 pages hold 300 trades for most coins
FETCH_TRIES = 2               # a failed read is tried once more after RETRY_S (the block-time cut makes it the same)
RETRY_S = 2.0
LOOKBACK_S = 7 * DAY          # the record's lookup window
NOGRAD_S = 4 * 3600.0         # a coin not graduated by its trigger + 4 h is dead, public at the trigger + 4 h
RESOLVE_GRACE_S = 120.0       # how long after the trigger + 4 h a graduation the bot heard of late still counts
KEEP_S = 8 * DAY              # the record is pruned after this long
CUT_S = 7 * DAY               # the skip's cut: the previous 7 days' rule buys' scores...
Q = 0.70                      # ...their 70th percentile
WARMUP_S = 7 * DAY
READ_N, READ_DAYS, MIN_N = 1500, 45, 300
SHUFFLES, BOOT, SEED, P_CUT = 10_000, 2000, 7, 0.05
MATCH_S = 1.0                 # a decision's shadow trade: the same mint and trigger (to the second)
RESOLVE_EVERY_S = 60.0
PRUNE_EVERY_S = 3600.0
MODEL_FILE = Path(__file__).resolve().parents[2] / "research" / "quant" / "round2" / "sd300_model.json"
MODEL_SHA256 = "8b3dd3dac80f952175f964b543cb43b6ac6ec5e1b241712fd8d67ed6546773dd"
VERDICT_FILE = "sd300_test_verdict.json"
METER_TAG = "rpc:sd300"
SCORED, FETCHING = "scored", "fetching"
SKIP_BUDGET = "skipped: rpc budget"


def _f32(x: float) -> float:
    """x rounded to a 32-bit float, as the research's numpy arrays hold pnl, its log and the sold share."""
    try:
        return struct.unpack("<f", struct.pack("<f", x))[0]
    except OverflowError:
        return math.copysign(math.inf, x)


F32_LO, F32_HI = _f32(0.05), _f32(20.0)


# ---------------------------------------------------------------------------------------------- the record


def wallet_sums(trades: list[list]) -> dict[str, list]:
    """One look's list summed by wallet, in the order the wallets first trade in it: wallet -> [trades, SOL bought,
    SOL sold, tokens bought, tokens sold]. `trades`: [ts, wallet, is_buy, sol, tokens, ...] rows, oldest first."""
    out: dict[str, list] = {}
    for t in trades:
        s = out.get(t[1])
        if s is None:
            s = out[t[1]] = [0, 0.0, 0.0, 0.0, 0.0]
        s[0] += 1
        if t[2]:
            s[1] += float(t[3])
            s[3] += float(t[4])
        else:
            s[2] += float(t[3])
            s[4] += float(t[4])
    return out


def row_values(sums: list, grad: bool) -> tuple[float, bool, float]:
    """(lp, has_pnl, sold) of one record row once its look's outcome is public, as ng_tape.py / fix_tape.py and
    ng_x2.Reg make them: pnl = (SOL sold + unsold tokens at the graduation price if graduated, else 0) / SOL bought,
    lp = log(clip(pnl, 0.05, 20)) (pnl 1 when nothing was bought), sold = tokens sold / bought, at most 1 (0 when
    nothing was bought); pnl, its log and sold in 32-bit floats as theirs."""
    _, buy_sol, sell_sol, buy_tok, sell_tok = sums
    left = max(buy_tok - sell_tok, 0.0)
    val = sell_sol + (left * G if grad else 0.0)
    has = buy_sol > 0
    pnl = _f32(val / max(buy_sol, 1e-9)) if has else 1.0
    lp = _f32(math.log(min(max(pnl, F32_LO), F32_HI)))
    sold = _f32(min(sell_tok / max(buy_tok, 1e-9), 1.0)) if buy_tok > 0 else 0.0
    return lp, has, sold


def own_list(sums: dict[str, list]) -> tuple[list[str], list[float], list[bool]]:
    """The judged coin's wallets at D from its own list: (wallets in first-trade order, unsold tokens, bought)."""
    wallets = list(sums)
    net = [max(sums[w][3] - sums[w][4], 0.0) for w in wallets]
    return wallets, net, [sums[w][3] > 0 for w in wallets]


class Record:
    """The 7-day wallet record, in memory (the journal keeps it across restarts: sd300_record). Looks are added with
    their wallet sums and an unknown R; `resolve` makes a look's rows public at R. `rows` answers the lookup's
    question for one wallet: its rows with R in [cut - 7 d, cut), one a coin (the earliest look's), never `exclude`."""

    def __init__(self) -> None:
        self.looks: dict[str, dict] = {}              # key -> {mint, look_ts, trigger_ts, R, grad}
        self.sums: dict[str, dict[str, list]] = {}    # key -> wallet -> sums
        self.first: dict[tuple[str, str], tuple[float, str]] = {}   # (wallet, mint) -> (look_ts, key) holding it
        self._r: dict[str, list[float]] = {}          # wallet -> its public rows' R, sorted
        self._rows: dict[str, list[tuple]] = {}       # wallet -> (R, mint, grad, lp, has_pnl, sold, key), same order
        self.pending: set[str] = set()

    def __len__(self) -> int:
        return len(self.looks)

    def size(self) -> dict:
        return {"looks": len(self.looks), "rows": sum(len(s) for s in self.sums.values()),
                "wallets": len({w for s in self.sums.values() for w in s}), "pending": len(self.pending)}

    def add(self, key: str, mint: str, look_ts: float, trigger_ts: float, sums: dict[str, list],
            R: float | None = None, grad: bool | None = None) -> None:
        if key in self.looks:
            return
        self.looks[key] = {"mint": mint, "look_ts": look_ts, "trigger_ts": trigger_ts, "R": None, "grad": None}
        self.sums[key] = sums
        for w in sums:
            old = self.first.get((w, mint))
            if old is None or (look_ts, key) < old:
                if old is not None and self.looks[old[1]]["R"] is not None:
                    self._drop(w, old[1])
                self.first[(w, mint)] = (look_ts, key)
        self.pending.add(key)
        if R is not None:
            self.resolve(key, R, bool(grad))

    def resolve(self, key: str, R: float, grad: bool) -> None:
        look = self.looks[key]
        if look["R"] is not None:
            return
        look["R"], look["grad"] = float(R), bool(grad)
        self.pending.discard(key)
        mint = look["mint"]
        for w, s in self.sums[key].items():
            if self.first.get((w, mint), (None, None))[1] != key:
                continue                                  # an earlier look of the coin holds this wallet's row
            lp, has, sold = row_values(s, grad)
            rs, rows = self._r.setdefault(w, []), self._rows.setdefault(w, [])
            i = bisect.bisect_right(rs, look["R"])
            rs.insert(i, look["R"])
            rows.insert(i, (look["R"], mint, int(grad), lp, has, sold, key))

    def _drop(self, wallet: str, key: str) -> None:
        rows = self._rows.get(wallet)
        if not rows:
            return
        keep = [r for r in rows if r[6] != key]
        self._rows[wallet], self._r[wallet] = keep, [r[0] for r in keep]

    def rows(self, wallet: str, cut: float, exclude: str | None = None, lookback: float = LOOKBACK_S) -> list[tuple]:
        rs = self._r.get(wallet)
        if not rs:
            return []
        lo, hi = bisect.bisect_left(rs, cut - lookback), bisect.bisect_left(rs, cut)
        return [r for r in self._rows[wallet][lo:hi] if r[1] != exclude]

    def prune(self, before: float) -> int:
        """Forget the looks made before `before` (and their rows)."""
        old = [k for k, v in self.looks.items() if v["look_ts"] < before]
        if not old:
            return 0
        gone = set(old)
        touched: set[str] = set()
        for k in old:
            mint = self.looks[k]["mint"]
            for w in self.sums[k]:
                touched.add(w)
                if self.first.get((w, mint), (None, None))[1] == k:
                    del self.first[(w, mint)]
            del self.looks[k], self.sums[k]
            self.pending.discard(k)
        for w in touched:
            rows = self._rows.get(w)
            if rows is None:
                continue
            keep = [r for r in rows if r[6] not in gone]
            if keep:
                self._rows[w], self._r[w] = keep, [r[0] for r in keep]
            else:
                self._rows.pop(w, None)
                self._r.pop(w, None)
        return len(old)


# ---------------------------------------------------------------------------------------------- the features


def _nanmean(xs: list[float]) -> float:
    return sum(xs) / len(xs) if xs else math.nan


def features(net: list[float], buyer: list[bool], wrows: list[list[tuple]]) -> dict:
    """ng_x2.lookup in plain Python, the creator features left out (ng_tape.py). `net`, `buyer`: the judged coin's
    wallets (own_list); `wrows`: each wallet's record rows already cut to the window and without the coin itself
    (Record.rows): (R, mint, grad, lp, has_pnl, sold, ...). Empty when nothing is held (the research's features are
    missing then: every one takes its median in the score)."""
    nw = len(net)
    held = sum(net)
    if not nw or held <= 0:
        return {}
    n = [float(len(r)) for r in wrows]
    ng = [float(sum(x[2] for x in r)) for r in wrows]
    npnl = [float(sum(1 for x in r if x[4])) for r in wrows]
    slp = [sum(x[3] for x in r if x[4]) for r in wrows]
    ssold = [sum(x[5] for x in r if x[4]) for r in wrows]
    nb = max(sum(buyer), 1)
    hold = [v > 0 for v in net]
    dead = [1 - ng[i] / max(n[i], 1.0) for i in range(nw)]
    mlp = [slp[i] / max(npnl[i], 1.0) for i in range(nw)]
    msold = [ssold[i] / max(npnl[i], 1.0) for i in range(nw)]

    def share(mask) -> float:
        return sum(net[i] for i in range(nw) if mask[i]) / held

    def wmean(v, mask) -> float:
        idx = [i for i in range(nw) if mask[i] and hold[i]]
        tot = sum(net[i] for i in idx)
        return sum(v[i] * net[i] for i in idx) / tot if idx and tot > 0 else math.nan

    def count(mask) -> int:
        return sum(1 for i in range(nw) if mask[i])

    known = [x >= 1 for x in n]
    heavy = [x >= 10 for x in n]
    k3 = [x >= 3 for x in n]
    p3 = [x >= 3 for x in npnl]
    smart = [npnl[i] >= 5 and mlp[i] > 0.1 for i in range(nw)]
    loser = [npnl[i] >= 5 and mlp[i] < -0.3 for i in range(nw)]
    o: dict[str, Any] = {}
    o["x_known_b"] = count([buyer[i] and known[i] for i in range(nw)]) / nb
    o["x_known_held"] = share(known)
    o["x_heavy_held"] = share(heavy)
    o["x_heavy_b"] = count([buyer[i] and heavy[i] for i in range(nw)]) / nb
    o["x_logn_b"] = _nanmean([math.log1p(n[i]) for i in range(nw) if buyer[i]])
    o["x_dead_held"] = wmean(dead, k3)
    o["x_dead_b"] = _nanmean([dead[i] for i in range(nw) if buyer[i] and k3[i]])
    o["x_pnl_held"] = wmean(mlp, p3)
    o["x_pnl_b"] = _nanmean([mlp[i] for i in range(nw) if buyer[i] and p3[i]])
    o["x_smart_b"] = count([buyer[i] and smart[i] for i in range(nw)]) / nb
    o["x_smart_held"] = share(smart)
    o["x_smart_n"] = count([buyer[i] and smart[i] for i in range(nw)])
    o["x_loser_b"] = count([buyer[i] and loser[i] for i in range(nw)]) / nb
    o["x_loser_held"] = share(loser)
    o["x_dumper_held"] = share([p3[i] and msold[i] >= 0.9 for i in range(nw)])
    o["x_holder_held"] = share([p3[i] and msold[i] <= 0.3 for i in range(nw)])
    # the 10 biggest unsold bags: numpy's argsort(net)[::-1][:10] with its ties as a stable sort leaves them
    top = list(reversed(sorted(range(nw), key=net.__getitem__)))[:10]
    top = [i for i in top if net[i] > 0]
    tk = [i for i in top if npnl[i] >= 3]
    o["x_top10_known"] = len(tk)
    o["x_top10_heavy"] = sum(1 for i in top if n[i] >= 10)
    if tk:
        o["x_top10_sold"] = _nanmean([msold[i] for i in tk])
        o["x_top10_dead"] = _nanmean([dead[i] for i in tk])
        o["x_top10_pnl"] = _nanmean([mlp[i] for i in tk])
        o["x_top10_smart"] = sum(1 for i in tk if smart[i])
    new_top = {i for i in top if n[i] == 0}
    o["x_top10_new_held"] = share([i in new_top for i in range(nw)])
    o["x_sold_held"] = wmean(msold, p3)
    o["x_new_held"] = share([x == 0 for x in n])
    # the coins the buyers share: rows a coin among the buyers' rows
    cnt: dict[str, int] = {}
    dead_cnt: dict[str, int] = {}
    gof: dict[str, int] = {}
    for i in range(nw):
        if not buyer[i]:
            continue
        for x in wrows[i]:
            m = x[1]
            cnt[m] = cnt.get(m, 0) + 1
            gof[m] = x[2]
            if x[2] == 0:
                dead_cnt[m] = dead_cnt.get(m, 0) + 1
    if cnt:
        best = max(cnt.values())
        o["x_overlap_max"] = best / nb
        o["x_overlap_n"] = best
        o["x_overlap_dead"] = (max(dead_cnt.values()) / nb) if dead_cnt else 0.0
        # the 5 most shared coins; ties: a stable sort over the coins in mint order (numpy's order there depends on
        # the research's coin codes and its sort: the audit's tie-sensitive feature, A16)
        top5 = sorted(sorted(cnt), key=cnt.__getitem__)[-5:]
        o["x_overlap_top5_dead"] = statistics.fmean([1 - gof[m] for m in top5])
    else:
        o["x_overlap_max"], o["x_overlap_n"], o["x_overlap_dead"] = 0.0, 0, 0.0
    return o


def lookup(record: Record, sums: dict[str, list], mint: str, cut: float) -> dict:
    """The judged coin's x_ features at `cut` (= D - 1 s) from its own list's sums and the record."""
    wallets, net, buyer = own_list(sums)
    if not wallets or sum(net) <= 0:
        return {}
    return features(net, buyer, [record.rows(w, cut, exclude=mint) for w in wallets])


def model_sha256(raw: bytes) -> str:
    """The model file's SHA-256 with Windows line ends folded to "\n": a checkout that turned them into CRLF is the
    same file (.gitattributes keeps it as committed too)."""
    return hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest()


class Model:
    """The frozen score: research/quant/round2/sd300_model.json, refused unless its SHA-256 is the registered one."""

    def __init__(self, path: Path | str | None = None, sha256: str | None = MODEL_SHA256) -> None:
        path = MODEL_FILE if path is None else path
        raw = Path(path).read_bytes()
        got = model_sha256(raw)
        if sha256 and got != sha256:
            raise ValueError(f"{path}: SHA-256 {got[:12]}..., not the registered {sha256[:12]}... (the model is "
                             f"frozen: research/PAPER_TEST_SD300_NOV21.md)")
        m = json.loads(raw)
        self.sha256 = got
        self.names = [f["name"] for f in m["features"]]
        self.terms = [(f["name"], float(f["median"]), float(f["iqr"]), float(f["coef"])) for f in m["features"]]
        self.intercept = float(m["intercept"])
        self.threshold_in_sample = float(m["threshold_in_sample"])

    def transform(self, x: dict) -> list[float]:
        out = []
        for name, med, iqr, _ in self.terms:
            v = x.get(name)
            v = med if v is None or v != v else float(v)
            z = (v - med) / iqr
            out.append(-3.0 if z < -3 else 3.0 if z > 3 else z)
        return out

    def score(self, x: dict) -> float:
        return sum(t[3] * z for t, z in zip(self.terms, self.transform(x)))


def quantile(xs: list[float], q: float) -> float | None:
    """numpy.quantile's default (linear) of a list; None for an empty one."""
    if not xs:
        return None
    s = sorted(xs)
    pos = (len(s) - 1) * q
    lo = int(math.floor(pos))
    hi = min(lo + 1, len(s) - 1)
    t = pos - lo
    a, b = s[lo], s[hi]
    return a + (b - a) * t if t < 0.5 else b - (b - a) * (1 - t)


def cut_of(recent: list[tuple[float, float]], d: float) -> tuple[float | None, int]:
    """(the skip's cut at D, how many scores made it): the 70th percentile of the rule's buys' scores in
    [D - 7 d, D)."""
    xs = [s for t, s in recent if d - CUT_S <= t < d]
    return quantile(xs, Q), len(xs)


def look_key(mint: str, d: float) -> str:
    return f"{mint}@{d:.1f}"


def grad_source(store, shadow=None, feed=None) -> Callable[[str], float | None]:
    """A coin's graduation time from what the bot already learns, or None: the curve feed's completion (when it
    runs), the stream's graduations (the journal's graduates table), the shadow book's lookups."""
    def grad_of(mint: str) -> float | None:
        if feed is not None:
            st = feed.curves.get(feed.by_mint.get(mint, ""))
            if st is not None and st.complete:
                return float(st.completed_at or st.updated_at)
        try:
            rows = store.query("SELECT ts FROM graduates WHERE mint = ?", (mint,))
            if rows:
                return float(rows[0]["ts"])
        except Exception:
            pass
        if shadow is None:
            return None
        g = getattr(shadow, "_grad", {}).get(mint)
        if g is None:   # a trade's graduated_at (newest first: a re-triggered coin's latest trade)
            g = next((t.graduated_at for t in reversed(getattr(shadow, "trades", []))
                      if t.mint == mint and t.graduated_at is not None), None)
        return float(g) if g is not None else None
    return grad_of


# ---------------------------------------------------------------------------------------------- the live driver


class SD300:
    """The recorder and scorer, beside BOOST's look. `tape` is a ChainTape on a client of its own; `grad_of(mint)`
    gives the coin's graduation time if the bot has learned it (the curve feed, the stream's graduations, the shadow
    book), else None. It holds no executor and no wallet: nothing here can trade."""

    name = TEST

    def __init__(self, book: Book, tape, model: Model | None = None, clock: Callable[[], float] = time.time,
                 spawn: Callable[[Any], Any] | None = None, tight: Callable[[], bool] | None = None,
                 grad_of: Callable[[str], float | None] | None = None,
                 sleep: Callable[[float], Any] = asyncio.sleep, max_pages: int = MAX_PAGES) -> None:
        self.book, self.tape, self.clock, self.sleep = book, tape, clock, sleep
        self.model = model or Model()
        self.spawn = spawn or (lambda coro: asyncio.ensure_future(coro))
        self.tight = tight or self._over_budget
        self.grad_of = grad_of or (lambda mint: None)
        self.max_pages = max_pages
        self.record = Record()
        self.recent: list[tuple[float, float]] = []   # (D, score) of the scored rule buys: the cut's window
        self.judged: set[tuple[str, float]] = set()   # (mint, trigger) looked at
        self.inflight = 0
        self._restored = False
        self._was_judged: set[tuple[str, float]] = set()   # the journal's, at the restore
        self._pruned_at = 0.0
        self._checking: set[str] = set()                    # looks whose outcome the chain is being asked

    # --- state ---------------------------------------------------------------------------------------------------

    def restore(self, now: float) -> None:
        """After a restart: the record of the last 8 days, the scores of the last 7, the looks already judged. A row
        left mid-fetch by a stop is a failed read (a data gap, counted)."""
        self.book.start(now)
        for rec in self.book.rows(now - KEEP_S - DAY):
            k = (rec["mint"], round(float(rec.get("trigger_ts") or 0.0), 1))
            self.judged.add(k)
            self._was_judged.add(k)
            if rec.get("status") == FETCHING:
                rec.update(status="failed: the bot stopped during the read")
                self._put(rec)
            elif rec.get("status") == SCORED and rec.get("score") is not None:
                self.recent.append((float(rec["ts"]), float(rec["score"])))
        try:
            for r in self.book.store.sd300_record_rows(now - KEEP_S):
                self.record.add(r["look"], r["mint"], float(r["look_ts"]), float(r["trigger_ts"]),
                                {w: list(s) for w, s in r["rows"].items()}, r.get("R"), r.get("grad"))
        except Exception as exc:   # a journal from before the test: an empty record
            log.debug("SD300: record: %s", exc)
        self.recent.sort()
        self._restored = True

    def _put(self, rec: dict) -> None:
        """A decision's row in paper_tests, keyed by its look (mint@D): a coin looked at again is a new row."""
        self.book.store.paper_test_put(TEST, rec["key"], rec["ts"], rec)

    def _over_budget(self) -> bool:
        """The month's RPC projection is over its budget (utils/usage.py): no fetch until it clears."""
        from ..utils.usage import KV_KEY, budget_tight

        if budget_tight():
            return True
        try:
            m = self.book.store.kv_get(KV_KEY) or {}
            return bool(m.get("budget")) and float(m.get("projected") or 0.0) > float(m["budget"])
        except Exception:
            return False

    # --- the look ------------------------------------------------------------------------------------------------

    def on_look(self, mint: str, decided_at: float, trigger_ts: float, *, symbol: str = "",
                look_at: float | None = None, rule_check: str = "", decision: str = "") -> bool:
        """A BOOST look whose verdict is "bought" (the rule passed). Returns at once: the read and the score run in a
        task of their own (the journal too: nothing here waits on I/O). False when the look was judged already."""
        k = (mint, round(float(trigger_ts), 1))
        if k in self.judged:
            return False
        self.judged.add(k)
        rec = {"v": VERSION, "key": look_key(mint, decided_at), "mint": mint, "symbol": symbol, "ts": decided_at,
               "decided_at": decided_at, "look_at": look_at if look_at is not None else decided_at,
               "trigger_ts": trigger_ts, "rule_check": rule_check, "decision": decision, "status": FETCHING,
               "model": self.model.sha256[:12]}
        self.inflight += 1
        self.spawn(self._run(rec))
        return True

    async def _fetch(self, mint: str, until: float) -> tuple[dict | None, str | None, int]:
        why, tries = None, 0
        for tries in range(1, FETCH_TRIES + 1):
            try:
                return await self.tape.last_trades(mint, until, N_TRADES, self.max_pages), None, tries
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                why = type(exc).__name__ + (f" {exc.status}" if getattr(exc, "status", None) else "")
                if tries < FETCH_TRIES:
                    await self.sleep(RETRY_S)
        return None, why, tries

    async def _run(self, rec: dict) -> None:
        try:
            if not self._restored:
                self.restore(self.clock())
            if (rec["mint"], round(float(rec["trigger_ts"]), 1)) in self._was_judged:
                rec["status"] = "judged before a restart"
                return
            if self.tight():
                rec["status"] = SKIP_BUDGET                # a data gap, counted: no read over the budget
            self._put(rec)
            if rec["status"] == SKIP_BUDGET:
                return
            d, mint = float(rec["ts"]), rec["mint"]
            started = self.clock()
            got, why, tries = await self._fetch(mint, d - LAG_S)
            done = self.clock()
            rec.update(fetch_started_at=round(started, 2), fetch_done_at=round(done, 2), tries=tries,
                       latency_s=round(done - d, 2), fetch_s=round(done - started, 2))
            if got is None:
                rec["status"] = f"failed: {why}"
                return
            rows = got["rows"]
            rec.update(pages=got["pages"], txs=got["txs"], credits=got["credits"], n_trades=len(rows),
                       complete=got["complete"], capped=got["capped"])
            if rows:   # how old the list's newest trade is at the cut (a lagging index shows here)
                rec.update(newest_trade_ts=rows[-1][0], staleness_s=round(d - LAG_S - float(rows[-1][0]), 2))
            if not rows:
                # a curve at 85% has had hundreds of trades: an empty answer is the index lagging, not a list
                rec["status"] = "failed: empty answer"
                return
            sums = wallet_sums(rows)
            self.record.add(rec["key"], mint, d, float(rec["trigger_ts"]), sums)
            self._save_look(rec["key"])
            await self.settle(self.clock())
            x = lookup(self.record, sums, mint, d - LAG_S)
            score = self.model.score(x)
            cut, n_prev = cut_of(self.recent, d)
            bisect.insort(self.recent, (d, score))
            _, net, _ = own_list(sums)
            rec.update(status=SCORED, score=score, cut=cut, cut_n=n_prev, flag=None if cut is None else score > cut,
                       features=x, wallets=len(sums), holders=sum(1 for v in net if v > 0),
                       scored_at=round(self.clock(), 2), record=self.record.size())
        except asyncio.CancelledError:
            rec["status"] = "failed: the bot stopped during the read"
            raise
        except Exception as exc:
            log.exception("SD300: a look's read")
            rec["status"] = f"failed: error {type(exc).__name__}"
        finally:
            self.inflight -= 1
            try:
                if rec["status"] != "judged before a restart":
                    self._put(rec)
            except Exception as exc:
                log.debug("SD300: journal: %s", exc)
            log.info("SD300: %s at the look: %s", rec.get("symbol") or rec["mint"][:6],
                     "scored" if rec["status"] == SCORED else rec["status"])

    def _save_look(self, key: str) -> None:
        look = self.record.looks[key]
        self.book.store.sd300_record_put(key, look["look_ts"], {"look": key, **look, "rows": self.record.sums[key]})

    # --- the outcomes ----------------------------------------------------------------------------------------------

    def _grad(self, mint: str) -> float | None:
        try:
            return self.grad_of(mint)
        except Exception as exc:
            log.debug("SD300: graduation of %s: %s", mint, exc)
            return None

    def _public(self, key: str, R: float, grad: bool) -> None:
        self.record.resolve(key, R, grad)
        try:
            self._save_look(key)
        except Exception as exc:
            log.debug("SD300: journal: %s", exc)

    def resolve(self, now: float) -> tuple[int, list[str]]:
        """Make public the looks whose outcome the bot has heard: graduated within 4 h of the trigger (R = the
        graduation), or heard of graduating after it (a non-graduate, R = the trigger + 4 h). Returns (how many, the
        looks past the trigger + 4 h + the grace with no graduation heard: the chain decides those, `settle`)."""
        n, ask = 0, []
        for key in list(self.record.pending):
            look = self.record.looks[key]
            end = look["trigger_ts"] + NOGRAD_S
            g = self._grad(look["mint"])
            if g is not None and look["trigger_ts"] <= g <= end:
                self._public(key, g, True)
            elif g is not None and g > end and now >= end:
                self._public(key, end, False)
            elif now >= end + RESOLVE_GRACE_S:
                ask.append(key)
                continue
            else:
                continue
            n += 1
        return n, ask

    async def settle(self, now: float) -> int:
        """`resolve`, then the chain for the looks it can't decide: the bot may have been off when the coin graduated,
        so a look is never called a non-graduate on silence. One getAccountInfo on the curve (1 credit): not complete,
        a non-graduate (R = the trigger + 4 h); complete, it graduated: its time from the bot's sources, else the
        curve's last trade (the completing buy; ~10 credits), and after the trigger + 4 h it counts as none. A read
        that fails, or the RPC budget, leaves the look pending: tried again at the next pass (a later R is safe, an
        earlier one never happens). Returns how many looks became public."""
        n, ask = self.resolve(now)
        for key in ask:
            if key in self._checking or key not in self.record.pending:
                continue
            if self.tight():
                self.book.note("outcome_reads_held_for_budget")
                break
            self._checking.add(key)
            look = self.record.looks[key]
            end = look["trigger_ts"] + NOGRAD_S
            try:
                done = await self.tape.curve_complete(look["mint"])
                g = None
                if done:
                    g = self._grad(look["mint"])
                    if g is None:
                        g = await self.tape.completion_ts(look["mint"], now)
                self.book.note("outcome_reads")
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                log.debug("SD300: the outcome of %s from the chain: %s", look["mint"], exc)
                self.book.note("outcome_reads_failed")
                continue
            finally:
                self._checking.discard(key)
            if key not in self.record.pending:
                continue
            if not done:
                self._public(key, end, False)
            elif g is None:
                self.book.note("outcome_reads_no_time")   # complete, its time not found: pending, asked again
                continue
            elif g <= end:
                self._public(key, max(float(g), look["trigger_ts"]), True)
            else:
                self._public(key, end, False)
            n += 1
        return n

    async def once(self) -> int:
        """The engine's minute pass: outcomes made public, the record pruned hourly. Returns the looks pending."""
        now = self.clock()
        if not self._restored:
            self.restore(now)
        await self.settle(now)
        if now - self._pruned_at >= PRUNE_EVERY_S:
            self._pruned_at = now
            self.record.prune(now - KEEP_S)
            self.recent = [x for x in self.recent if x[0] >= now - CUT_S - DAY]
            try:
                self.book.store.sd300_record_prune(now - KEEP_S)
            except Exception as exc:
                log.debug("SD300: prune: %s", exc)
        return len(self.record.pending)

    def flush(self) -> None:
        """Nothing is held only in memory: every look and decision is written as it happens."""


# ---------------------------------------------------------------------------------------------- the read


def shadow_index(trades: list[dict]) -> dict[str, dict]:
    """The shadow book's trades by mint (the journal's shadow_trades: one a mint)."""
    return {t["mint"]: t for t in trades if t.get("mint")}


def outcome(rec: dict, trades: dict[str, dict]) -> tuple[str, dict | None]:
    """A decision's shadow trade: ("closed", trade) for a closed rule buy (the rows test T's read scores), "open"
    (not resolved yet), "not a rule buy" (the book's replay never bought it), "re-triggered" (the journal keeps one
    shadow trade a coin, and a later trigger of the coin replaced this decision's) or "no shadow trade"."""
    t = trades.get(rec["mint"])
    if t is None:
        return "no shadow trade", None
    if abs(float(t.get("ts") or 0.0) - float(rec.get("trigger_ts") or -1e18)) > MATCH_S:
        return "re-triggered", None
    if t.get("ret_pct") is not None:
        return "closed", t
    if t.get("no_entry"):
        return "not a rule buy", t
    return "open", t


def window(rows: list[dict], trades: dict[str, dict], start: float, now: float) -> dict:
    """What the read reads and whether it is due: the counted decisions (after the 7-day warm-up) in buy order (D);
    the first READ_N closed rule buys, once no earlier counted buy is still open; or, READ_DAYS after counting
    starts, the counted rule buys made before then, once none of them is still open or a day later, whichever comes
    first (so the read doesn't depend on the hour it is run). `kinds` counts every counted decision up to the last
    read buy (the read's data gaps)."""
    c0 = start + WARMUP_S
    end = c0 + READ_DAYS * DAY
    counted = sorted((r for r in rows if c0 <= float(r["ts"]) < end), key=lambda r: float(r["ts"]))
    kinds: dict[str, int] = {}
    buys = []
    for r in counted:
        kind, t = outcome(r, trades)
        kinds[kind] = kinds.get(kind, 0) + 1
        if kind in ("closed", "open"):
            buys.append((r, kind, t))
    closed = [b for b in buys if b[1] == "closed"]
    how, due, read = None, False, []
    if len(closed) >= READ_N:
        last = float(closed[READ_N - 1][0]["ts"])
        read = closed[:READ_N]
        if not any(k == "open" and float(r["ts"]) <= last for r, k, _ in buys):
            how, due = f"its first {READ_N} counted closed rule buys", True
    if not due and now >= end and (not any(k == "open" for _, k, _ in buys) or now >= end + DAY):
        read = closed
        how, due = f"the counted rule buys closed in its {READ_DAYS} days", True
    upto = float(read[-1][0]["ts"]) if read and how and how.startswith("its first") else end
    kinds_read: dict[str, int] = {}
    for r in counted:
        if float(r["ts"]) <= upto:
            k = outcome(r, trades)[0]
            kinds_read[k] = kinds_read.get(k, 0) + 1
    return {"due": due, "how": how, "read": read, "closed": len(closed), "kinds": kinds, "counted": len(counted),
            "open": sum(1 for b in buys if b[1] == "open"), "start": start, "counting_from": c0, "end": end,
            "kinds_read": kinds_read}


def lift(rets: list[float], skip: list[bool]) -> float:
    kept = [r for r, s in zip(rets, skip) if not s]
    if not kept or not rets:
        return math.nan
    return sum(kept) / len(kept) - sum(rets) / len(rets)


def shuffle_p(rets: list[float], skip: list[bool], days: list[str], real: float, n: int = SHUFFLES,
              seed: int = SEED) -> float:
    """The share of `n` same-share random skips whose lift reaches the real one: the skip flags permuted within each
    day (seed 7)."""
    if real != real:
        return 1.0
    by: dict[str, list[int]] = {}
    for i, d in enumerate(days):
        by.setdefault(d, []).append(i)
    groups = [(idx, [skip[i] for i in idx]) for _, idx in sorted(by.items())]
    rng = random.Random(seed)
    total, nall = sum(rets), len(rets)
    mean_all = total / nall
    hits = 0
    for _ in range(n):
        ks, kn = 0.0, 0
        for idx, flags in groups:
            rng.shuffle(flags)
            for i, f in zip(idx, flags):
                if not f:
                    ks += rets[i]
                    kn += 1
        if kn and ks / kn - mean_all >= real - 1e-12:
            hits += 1
    return hits / n


def boot_lift(rets: list[float], skip: list[bool], days: list[str], boot: int = BOOT,
              seed: int = SEED) -> tuple[float, float]:
    """The lift's 90% interval, resampling whole days (seed 7): kept sum over kept count less all over all."""
    by: dict[str, list[float]] = {}
    for r, s, d in zip(rets, skip, days):
        v = by.setdefault(d, [0.0, 0.0, 0.0, 0.0])
        v[2] += r
        v[3] += 1
        if not s:
            v[0] += r
            v[1] += 1
    keys = sorted(by)
    rng = random.Random(seed)
    out = []
    for _ in range(boot):
        a = [0.0, 0.0, 0.0, 0.0]
        for _ in keys:
            v = by[keys[rng.randrange(len(keys))]]
            a[0] += v[0]
            a[1] += v[1]
            a[2] += v[2]
            a[3] += v[3]
        out.append(a[0] / max(a[1], 1.0) - a[2] / max(a[3], 1.0))
    out.sort()
    return out[int(0.05 * boot)], out[int(0.95 * boot)]


def verdict(w: dict, shuffles: int = SHUFFLES) -> tuple[str, list[str]]:
    """(the verdict, the lines printed with it) of a due window. Only the read calls this."""
    read = w["read"]
    kr = w.get("kinds_read") or {}
    head = (f"  counted decisions in the window {sum(kr.values())}: closed rule buys {kr.get('closed', 0)} "
            f"({len(read)} read), still open {kr.get('open', 0)}, not a rule buy {kr.get('not a rule buy', 0)}, "
            f"no shadow trade {kr.get('no shadow trade', 0)}, re-triggered (shadow trade replaced) "
            f"{kr.get('re-triggered', 0)}")
    if len(read) < MIN_N:
        return "INSUFFICIENT", [head, f"  {len(read)} counted closed rule buys, under the {MIN_N} the read needs: "
                                      f"INSUFFICIENT, final"]
    scored = [(r, t) for r, _, t in read if r.get("status") == SCORED and r.get("flag") is not None]
    gaps: dict[str, int] = {}
    for r, _, _ in read:
        if r.get("status") != SCORED or r.get("flag") is None:
            k = r.get("status") if r.get("status") != SCORED else "scored before any cut"
            gaps[k] = gaps.get(k, 0) + 1
    rets = [float(t["ret_pct"]) for _, t in scored]
    skip = [bool(r["flag"]) for r, _ in scored]
    days = [day_of(float(r["ts"])) for r, _ in scored]
    ng = [t.get("graduated_at") is None for _, t in scored]
    if len(scored) < 2 or all(skip) or not any(skip):
        return "NO GO", [head, f"  {len(read)} counted closed rule buys, {len(scored)} scored with a cut; skipped "
                               f"{sum(skip)}: no lift to read", "  A GO is not real money."]
    real = lift(rets, skip)
    p = shuffle_p(rets, skip, days, real, shuffles)
    order = sorted(range(len(rets)), key=rets.__getitem__)
    keep_i = sorted(order[:len(rets) - len(rets) // 100])
    wo = lift([rets[i] for i in keep_i], [skip[i] for i in keep_i])
    lo, hi = boot_lift(rets, skip, days)
    kept = [r for r, s in zip(rets, skip) if not s]
    sk_ng = [g for g, s in zip(ng, skip) if s]
    kp_ng = [g for g, s in zip(ng, skip) if not s]
    go = p < P_CUT and wo > 0
    lines = [
        head,
        f"  {len(read)} counted closed rule buys on {len(set(days))} days; {len(scored)} scored with a cut, "
        f"{len(read) - len(scored)} left out (data gaps: " + (", ".join(f"{k} {v}" for k, v in sorted(gaps.items()))
                                                             or "none") + ")",
        f"  lift (kept buys' mean minus all scored buys' mean) {real:+.2f} points a buy (90% {lo:+.2f} to {hi:+.2f}, "
        f"whole days resampled); without the top 1% {wo:+.2f}",
        f"  P = {p:.4f}: the share of {shuffles:,} same-share random skips (flags shuffled within each day, seed "
        f"{SEED}) whose lift reaches it (GO needs under {P_CUT:g}, and the lift without the top 1% above zero)",
        f"  kept buys' own mean {statistics.fmean(kept):+.2f}% a buy (the owner's goal: positive, +3% the target); "
        f"skip share {sum(skip) / len(skip):.1%}",
        f"  never graduated: {sum(sk_ng) / len(sk_ng):.1%} of the skipped, {sum(kp_ng) / len(kp_ng):.1%} of the kept",
        "  A GO is not real money: it goes to the owner with the certification's own steps (and would justify "
        "trying the full-record version, A, on the $49 plan).",
    ]
    return "GO" if go else "NO GO", lines


# ---------------------------------------------------------------------------------------------- mechanism only


def _med(xs: list) -> float | None:
    xs = [float(x) for x in xs if x is not None]
    return statistics.median(xs) if xs else None


def _p90(xs: list) -> float | None:
    xs = sorted(float(x) for x in xs if x is not None)
    return xs[min(len(xs) - 1, int(0.9 * len(xs)))] if xs else None


def _s(x: float | None, unit: str = " s") -> str:
    return "-" if x is None else f"{x:.1f}{unit}"


def mechanism_lines(rows: list[dict], start: float | None, now: float, closed: int | None = None,
                    record: dict | None = None, credits_24h: float | None = None, on: bool = True) -> list[str]:
    """Counts and timings only: never a price, a return, or a graduation count of the flagged or kept buys."""
    if start is None:
        return [f"{NAME}: not started yet (it starts the first time the bot runs with paper_tests.{TEST} on, in "
                f"paper mode with a Helius RPC)" + ("" if on else "; it is OFF in config.yaml")]
    c0, end = start + WARMUP_S, start + WARMUP_S + READ_DAYS * DAY
    by: dict[str, int] = {}
    for r in rows:
        by[r.get("status", "?")] = by.get(r.get("status", "?"), 0) + 1
    scored = [r for r in rows if r.get("status") == SCORED]
    with_cut = [r for r in scored if r.get("flag") is not None]
    flagged = sum(1 for r in with_cut if r["flag"])
    fails = {k: v for k, v in by.items() if k.startswith("failed")}
    day = int((now - start) // DAY) + 1
    lines = [
        f"{NAME} (paper only, a flag on today's buys; mechanism only) since {day_of(start)}, day {day}; warm-up to "
        f"{day_of(c0)}" + ("" if on else "  [OFF in config.yaml]"),
        f"  decisions {len(rows)}: scored {len(scored)} (flagged {flagged} of the {len(with_cut)} with a cut, "
        f"{flagged / len(with_cut):.0%})" if with_cut else
        f"  decisions {len(rows)}: scored {len(scored)} (none with a cut yet)",
        "  failed reads " + (", ".join(f"{k[8:]} {v}" for k, v in sorted(fails.items())) if fails else "none")
        + f"; skipped: rpc budget {by.get(SKIP_BUDGET, 0)}; reading now {by.get(FETCHING, 0)}",
        f"  the read: latency from the decision {_s(_med([r.get('latency_s') for r in rows]))} median, "
        f"{_s(_p90([r.get('latency_s') for r in rows]))} at 90%; pages {_s(_med([r.get('pages') for r in rows]), '')} "
        f"median; trades {_s(_med([r.get('n_trades') for r in rows]), '')} median; the newest trade "
        f"{_s(_med([r.get('staleness_s') for r in rows]))} before the cut (median); stopped at the page cap "
        f"{sum(1 for r in rows if r.get('capped'))}; credits {sum(r.get('credits') or 0 for r in rows):,}"
        + (f" ({credits_24h:,.0f} in the last 24 h)" if credits_24h is not None else ""),
    ]
    if record:
        lines.append(f"  the record: {record.get('looks', 0)} looks, {record.get('rows', 0):,} wallet rows, "
                     f"{record.get('wallets', 0):,} wallets, {record.get('pending', 0)} awaiting their outcome time")
    if closed is not None:
        lines.append(f"  reads at {READ_N} counted closed rule buys ({closed} so far) or on {day_of(end)}, whichever "
                     f"comes first; until then no price, return or graduation count is shown")
    return lines


def record_size(store, now: float) -> dict:
    """The journal's record (the last 8 days): looks, wallet rows, wallets, pending outcomes."""
    looks = store.sd300_record_rows(now - KEEP_S)
    return {"looks": len(looks), "rows": sum(len(r.get("rows") or {}) for r in looks),
            "wallets": len({w for r in looks for w in (r.get("rows") or {})}),
            "pending": sum(1 for r in looks if r.get("R") is None)}


def credits_24h(store, now: float) -> float:
    from .paper_tests import _credits_24h

    return _credits_24h(store, now, METER_TAG)


def doctor_lines(store, cfg, now: float) -> list[tuple[bool | None, str]]:
    """`memebot doctor`: one line, counts only, with SD300's RPC credits over the last 24 h."""
    on = bool(getattr(getattr(cfg, "paper_tests", None), TEST, False))
    if on:
        try:
            Model()
        except Exception as exc:   # the bot leaves SD300 off then: say so, with the real reason
            return [(False, f"paper test {NAME}: OFF, its model file fails its check ({exc}). Restore it: "
                            f"git checkout -- research/quant/round2/sd300_model.json, then restart the bot")]
    try:
        book = Book(store, TEST)
        start, rows = book.started(), book.rows()
    except Exception:
        return []
    if start is None:
        return [(None, f"paper test {NAME}: on, not started yet (it needs paper mode and a Helius RPC)")] if on else []
    by: dict[str, int] = {}
    for r in rows:
        by[r.get("status", "?")] = by.get(r.get("status", "?"), 0) + 1
    fails = sum(v for k, v in by.items() if k.startswith("failed"))
    last = max((float(r["ts"]) for r in rows), default=None)
    try:
        size = record_size(store, now)
    except Exception:
        size = {}
    return [(True if on else None,
             f"paper test {NAME} (counts only){'' if on else ' [OFF]'}: day {int((now - start) // DAY) + 1}, "
             f"decisions {len(rows)}, scored {by.get(SCORED, 0)}, failed reads {fails}, skipped for the RPC budget "
             f"{by.get(SKIP_BUDGET, 0)}, record {size.get('looks', 0)} looks / {size.get('rows', 0):,} rows; its RPC "
             f"credits in the last 24 h: {credits_24h(store, now):,.0f}"
             + (f"; last decision {(now - last) / 3600:.1f} h ago" if last else ""))]


def status(rows: list[dict], trades: list[dict], start: float | None, now: float) -> tuple[str, str, str, float]:
    """(state, when, note, eta) for /today's calendar: counts only."""
    if start is None:
        return "NOT YET", "not started", "starts when the bot runs it", now + (WARMUP_S + READ_DAYS * DAY)
    w = window(rows, shadow_index(trades), start, now)
    day = int((now - start) // DAY) + 1
    note = f"{w['closed']} of {READ_N} counted closed rule buys, day {day} (warm-up 7, then {READ_DAYS})"
    if w["due"]:
        return "READY", "now", note, 0.0
    counting = max((now - w["counting_from"]) / DAY, 0.5)
    eta = (min(w["end"], now + (READ_N - w["closed"]) / (w["closed"] / counting) * DAY) if w["closed"]
           else w["end"])
    return "NOT YET", "~" + datetime.fromtimestamp(eta, tz=timezone.utc).strftime("%b %d").replace(" 0", " "), note, eta


def load(db_path: str) -> tuple[list[dict], float | None, list[dict], dict]:
    """(decision rows, start, shadow trades, record size) from a journal file, read only (no schema is written)."""
    import sqlite3

    conn = sqlite3.connect(Path(db_path).resolve().as_uri() + "?mode=ro", uri=True)
    try:
        def q(sql: str, args: tuple = ()) -> list:
            try:
                return conn.execute(sql, args).fetchall()
            except sqlite3.OperationalError:   # a journal from before the table existed
                return []
        rows = [json.loads(r[0]) for r in q("SELECT data FROM paper_tests WHERE test = ? ORDER BY ts", (TEST,))]
        trades = [json.loads(r[0]) for r in q("SELECT data FROM shadow_trades")]
        kv = q("SELECT value FROM kv WHERE key = ?", (f"paper_test_{TEST}",))
        looks = [json.loads(r[0]) for r in q("SELECT data FROM sd300_record")]
    finally:
        conn.close()
    st = json.loads(kv[0][0]) if kv else {}
    size = {"looks": len(looks), "rows": sum(len(r.get("rows") or {}) for r in looks),
            "wallets": len({w for r in looks for w in (r.get("rows") or {})}),
            "pending": sum(1 for r in looks if r.get("R") is None)}
    return rows, (float(st["start"]) if st.get("start") else None), trades, size
