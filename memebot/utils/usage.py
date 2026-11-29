"""What the bot asks of every outside service, counted (Oct 26, round 4; research/RPC_BUDGET_OCT26.md).

Each API client (utils.http.HttpApi) reports every request it sends, retries included, by client and method: the
JSON-RPC method for the Solana node, the path for web APIs (coin and wallet addresses folded to "*"). Requests to the
configured RPC node (api.rpc_url) are also priced in its credits, Helius's table: 1 a call, 10 for the heavy methods,
2 per 0.1 MB a websocket receives (helius.dev/docs/billing/credits, read Oct 26 2026). The public node has no credits
and isn't priced.

Every hour the counts go to the journal (an events row "usage" per hour, the billing month's totals in kv
"usage_month"); `memebot doctor` shows the month so far and where it is heading at the last day's rate against
api.rpc_monthly_credits; one message goes out when that projection passes the budget. While it does (`tight`), the
recording-only RPC features slow down (strategy/buyback_watch.py's sample of others' graduations, the insider watch
that only records); the reads that price open positions, the buy checks and the sales never do. Counting only: nothing
here sends a request.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import sys
import threading
import time
from collections import Counter
from datetime import datetime, timezone
from typing import Any, Callable
from urllib.parse import urlsplit

log = logging.getLogger(__name__)

PUBLIC_RPC_HOSTS = ("api.mainnet-beta.solana.com", "api.mainnet.solana.com")   # no credits, rate limits only
HELIUS_FREE_CREDITS = 1_000_000   # a month (helius.dev/pricing, read Oct 26 2026; Developer $49: 10M)
# Helius's methods at 10 credits (the rest are 1): getProgramAccounts, the DAS API, history by address, Jito bundles
TEN_CREDITS = frozenset({"getProgramAccounts", "getTransfersByAddress", "getTransactionsForAddress", "sendBundle",
                         "getAsset", "getAssetBatch", "getAssetsByOwner", "getAssetsByCreator", "getAssetsByGroup",
                         "getAssetsByAuthority", "searchAssets", "getTokenAccounts", "getSignaturesForAsset"})
WS_CREDITS_PER_100KB = 2.0
KV_KEY = "usage_month"
FLUSH_S = 3600.0
RATE_WINDOW_S = 86400.0        # the projection runs at the last day's rate...
RATE_MIN_S = 3 * 3600.0        # ...once it covers this much metered time (else the month's average)
CLEAR_AT = 0.9                 # a projection back under this share of the budget clears the warning
ADDRESS = re.compile(r"[1-9A-HJ-NP-Za-km-z]{32,44}")
LONG_SEGMENT = re.compile(r"(?<=/)[^/]{25,}")   # anything else long (a token in a path) never reaches the journal
LIST = re.compile(r"\*(,\*)+")                  # a batch of addresses is one method, whatever its size
NUMBER = re.compile(r"(?<=/)\d+(?=/|$)")


def host_of(url: str) -> str:
    try:
        return (urlsplit(url).hostname or "").lower()
    except ValueError:
        return ""


def label(method: str, path: str, body: Any = None) -> str:
    """A request's method for the counts: the JSON-RPC method, else the HTTP verb and the path without its query."""
    if isinstance(body, dict) and "jsonrpc" in body and body.get("method"):
        return str(body["method"])
    p = urlsplit(path).path if path.startswith("http") else path.split("?")[0]
    p = NUMBER.sub("N", LONG_SEGMENT.sub("*", LIST.sub("*", ADDRESS.sub("*", p))))
    return f"{method} {p or '/'}"


def credits_of(method: str) -> float:
    return 10.0 if method in TEN_CREDITS else 1.0


def cycle_bounds(now: float, cycle_day: int = 1) -> tuple[float, float]:
    """The billing month holding `now` (UTC): from `cycle_day` 00:00 to the same day of the next month."""
    d = max(1, min(28, int(cycle_day)))
    t = datetime.fromtimestamp(now, tz=timezone.utc)
    y, m = (t.year, t.month) if t.day >= d else ((t.year, t.month - 1) if t.month > 1 else (t.year - 1, 12))
    start = datetime(y, m, d, tzinfo=timezone.utc)
    end = datetime(y + (m == 12), m % 12 + 1, d, tzinfo=timezone.utc)
    return start.timestamp(), end.timestamp()


STALL_SAMPLE_S = 2.0      # a stall of the event loop this long has its place in the code counted (watch_loop)


def stall_site(frame) -> str:
    """Where a stalled event loop's thread is: the innermost frame in the bot's own code (memebot/..., function,
    line), and the innermost one under it when that is elsewhere (sqlite3, json, ...). Code locations only."""
    if frame is None:
        return "unknown"
    inner = f"{os.path.basename(frame.f_code.co_filename)}:{frame.f_code.co_name}"
    f = frame
    while f is not None:
        path = f.f_code.co_filename.replace("\\", "/")
        k = path.rfind("/memebot/")
        if k >= 0 and not path.endswith("utils/usage.py"):
            own = f"{path[k + 1:]}:{f.f_code.co_name}:{f.f_lineno}"
            if path.endswith("portfolio/store.py"):
                # Nov 29 (the doctor named store.py:query and shadow_load, not who asked): the caller too
                c = f.f_back
                while c is not None and c.f_code.co_filename.replace("\\", "/").endswith("portfolio/store.py"):
                    c = c.f_back
                cp = c.f_code.co_filename.replace("\\", "/") if c is not None else ""
                if c is not None and cp.rfind("/memebot/") >= 0:
                    own = f"{cp[cp.rfind('/memebot/') + 1:]}:{c.f_code.co_name}:{c.f_lineno} > {own}"
            return own if f is frame else f"{own} > {inner}"
        f = f.f_back
    return inner


def _num(x: float) -> str:
    return f"{x / 1e6:.2f}M" if x >= 1e6 else f"{x / 1e3:.0f}k" if x >= 1e4 else f"{x:,.0f}"


class UsageMeter:
    """Counts since the last flush, in memory; the month's totals live in the journal."""

    def __init__(self, clock: Callable[[], float] = time.time) -> None:
        self.clock = clock
        self.billed_host: str | None = None   # the RPC node whose calls cost credits
        self.budget = 0.0                      # credits a billing month (0: none)
        self.cycle_day = 1
        self.throttle = True
        self.tight = False                     # the projection is over the budget: recording-only features slow down
        self._reset(None)

    def _reset(self, since: float | None) -> None:
        self.counts: Counter = Counter()       # (client, method) -> requests
        self.billed: Counter = Counter()       # (client, method) -> credits, the billed node's only
        self.ws_bytes: Counter = Counter()     # client -> bytes received on a billed websocket
        # Nov 22: every answer by client and status ("200", "429", ... "timeout", "transport", "rpc_error": a JSON-RPC
        # error in an HTTP 200), and the event loop's stalls (watch_loop): the doctor's 24 h lines, counts only
        self.statuses: Counter = Counter()
        self.lag_max, self.lag_over1, self.lag_over5 = 0.0, 0, 0
        lock = getattr(self, "_stall_lock", None)
        if lock is None:
            self._stall_lock = lock = threading.Lock()
        with lock:
            self.stall_sites: Counter = Counter()   # Nov 23: where the loop's thread was in a stall (watch_loop)
        self.since = since
        self.peak_rps, self._sec, self._sec_n = 0, -1, 0

    def configure(self, rpc_url: str, budget: float = HELIUS_FREE_CREDITS, cycle_day: int = 1, throttle: bool = True,
                  store=None) -> None:
        host = host_of(rpc_url)
        self.billed_host = host if host and host not in PUBLIC_RPC_HOSTS else None
        self.budget = float(budget or 0) if self.billed_host else 0.0
        self.cycle_day, self.throttle = cycle_day, throttle
        self.since = self.clock()
        # a restart keeps the month's verdict until the next flush
        m = _month(store, self.since, cycle_day) if store is not None else {}
        self.tight = bool(throttle and self.budget and m.get("projected", 0.0) > self.budget)

    # --- counting (called by the clients) --------------------------------------------------------------------------

    def request(self, client: str, method: str, path: str, body: Any = None, url: str = "") -> None:
        lab = label(method, path, body)
        self.counts[(client, lab)] += 1
        if self.since is None:
            self.since = self.clock()
        if self.billed_host and host_of(url) == self.billed_host:
            self.billed[(client, lab)] += credits_of(lab)
            sec = int(self.clock())
            self._sec_n = self._sec_n + 1 if sec == self._sec else 1
            self._sec = sec
            self.peak_rps = max(self.peak_rps, self._sec_n)

    def status(self, client: str, kind: str) -> None:
        """One answer's status (utils.http, SolanaRpc.call): counted, never raising."""
        try:
            self.statuses[(client, kind)] += 1
        except Exception:
            pass

    def second_count(self) -> int:
        """Requests to the billed node in the current second (utils.pressure: background waits past YIELD_AT)."""
        return self._sec_n if int(self.clock()) == self._sec else 0

    def note_lag(self, lag_s: float) -> None:
        self.lag_max = max(self.lag_max, lag_s)
        self.lag_over1 += lag_s >= 1.0
        self.lag_over5 += lag_s >= 5.0

    async def watch_loop(self, every_s: float = 1.0, sample_s: float = STALL_SAMPLE_S) -> None:
        """The engine's runner (Nov 22): how late a 1 s sleep wakes is how long something held the event loop; the
        longest and the count over 1 s and 5 s go into each hour's row. Nov 23 (the doctor: a 13.7 s stall, cause
        unknown): a watcher thread looks, while a stall lasts past `sample_s`, at where the loop's thread is in the
        bot's code (file, function, line: no data) and counts it. A measurement only."""
        loop = asyncio.get_running_loop()
        self._loop_thread, self._every, self._beat = threading.get_ident(), every_s, time.monotonic()
        self._start_watchdog(sample_s)
        try:
            while True:
                at = loop.time()
                self._beat = time.monotonic()
                await asyncio.sleep(every_s)
                try:
                    self.note_lag(max(0.0, loop.time() - at - every_s))
                except Exception:
                    pass
        finally:
            self._wd_stop = True

    def _start_watchdog(self, sample_s: float) -> None:
        wd = getattr(self, "_wd", None)
        if wd is not None and wd.is_alive():
            return
        self._wd_stop = False
        self._wd = threading.Thread(target=self._watchdog, args=(sample_s,), name="loop-stall-watch", daemon=True)
        self._wd.start()

    def _watchdog(self, sample_s: float) -> None:
        sampled = None
        while not self._wd_stop:
            time.sleep(0.25)
            beat = self._beat
            if time.monotonic() - beat - self._every < sample_s or sampled == beat:
                continue
            sampled = beat   # once a stall
            try:
                site = stall_site(sys._current_frames().get(self._loop_thread))
                with self._stall_lock:
                    self.stall_sites[site] += 1
            except Exception:
                pass

    def add_credits(self, client: str, method: str, credits: float) -> None:
        """Credits a call cost beyond its method's base price: Helius bills some by what they return (the full
        transactions of data/chain_tape.py, 10 per 100). Counted only while the configured node is a billed one."""
        if self.billed_host and credits > 0:
            self.billed[(client, method)] += credits

    def websocket(self, client: str, url: str, nbytes: int) -> None:
        if self.billed_host and host_of(url) == self.billed_host:
            self.ws_bytes[client] += nbytes

    @property
    def credits(self) -> float:
        return sum(self.billed.values()) + sum(self.ws_bytes.values()) / 100_000 * WS_CREDITS_PER_100KB

    # --- the journal --------------------------------------------------------------------------------------------------

    def flush(self, store, now: float | None = None) -> dict | None:
        """This hour's counts into the journal (an events row and the month's kv). Returns the row, None if empty."""
        now = self.clock() if now is None else now
        since = self.since if self.since is not None else now
        if not self.counts and not self.ws_bytes:
            self.since = now
            return None
        credits = self.credits
        row = {"from": round(since, 1), "to": round(now, 1), "credits": round(credits, 1), "peak_rps": self.peak_rps,
               "billed_host": bool(self.billed_host),
               "requests": {f"{c} {m}": n for (c, m), n in sorted(self.counts.items())},
               "billed": {f"{c} {m}": round(v, 1) for (c, m), v in sorted(self.billed.items())},
               **({"ws_bytes": dict(self.ws_bytes)} if self.ws_bytes else {})}
        status: dict[str, dict[str, int]] = {}
        for (c, k), n in sorted(self.statuses.items()):
            status.setdefault(c, {})[k] = n
        if status:
            row["status"] = status
        row["loop"] = {"max_s": round(self.lag_max, 2), "over_1s": self.lag_over1, "over_5s": self.lag_over5}
        with self._stall_lock:
            if self.stall_sites:
                row["loop"]["sites"] = dict(self.stall_sites.most_common(8))
        try:
            from .gt_budget import GT_BUDGET

            row["gt_budget"] = GT_BUDGET.take_counts()   # Nov 23: GeckoTerminal's budget, by whom (counts only)
        except Exception:
            pass
        try:
            from .pressure import PRESSURE

            p = (PRESSURE.hits, PRESSURE.waits, PRESSURE.waited_s)
            last = getattr(self, "_pressure_last", (0, 0, 0.0))
            self._pressure_last = p
            row["pressure"] = {"429s": p[0] - last[0], "background_waits": p[1] - last[1],
                               "background_waited_s": round(p[2] - last[2], 1)}
        except Exception:
            pass
        m = _month(store, now, self.cycle_day)
        m["credits"] = round(m.get("credits", 0.0) + credits, 1)
        m["requests"] = m.get("requests", 0) + sum(self.counts.values())
        m["metered_s"] = round(m.get("metered_s", 0.0) + max(0.0, now - since), 1)
        by, cr = m.setdefault("by", {}), m.setdefault("by_credits", {})
        for k, n in row["requests"].items():
            by[k] = by.get(k, 0) + n
        for k, v in row["billed"].items():
            cr[k] = round(cr.get(k, 0.0) + v, 1)
        if self.ws_bytes:
            cr["websocket"] = round(cr.get("websocket", 0.0) + credits - sum(self.billed.values()), 1)
        m["peak_rps"] = max(m.get("peak_rps", 0), self.peak_rps)
        m["budget"] = self.budget
        store.event("usage", f"{sum(self.counts.values())} requests, {credits:,.0f} RPC credits", data=row, ts=now)
        m["projected"] = round(project(store, m, now, self.cycle_day)[1], 1)
        store.kv_set(KV_KEY, m)
        self.tight = bool(self.throttle and self.budget and m["projected"] > self.budget)
        self._reset(now)
        return row

    async def check(self, store, notifier, now: float | None = None) -> str | None:
        """One message when the month's projection passes the budget (and when the credits run out), one when it's
        back under CLEAR_AT of it. Returns the message sent, if any."""
        now = self.clock() if now is None else now
        if not self.budget:
            return None
        m = _month(store, now, self.cycle_day)
        used, proj = m.get("credits", 0.0), m.get("projected", 0.0)
        msg, kind = None, "status"
        if used >= self.budget and not m.get("spent_at"):
            m["spent_at"] = now
            kind, msg = "error", (f"RPC budget used up: {_num(used)} of {_num(self.budget)} credits this month. The "
                                  f"node may refuse requests (prices of open positions included) until it resets: "
                                  f"top up or upgrade the plan. {top_line(m)}")
        elif proj > self.budget and not m.get("warned_at"):
            m["warned_at"] = now
            msg = (f"RPC budget: {_num(used)} credits used this month, on course for {_num(proj)} of "
                   f"{_num(self.budget)}. " + ("The recording-only RPC features slow down until it's back under "
                                               "(prices and sales don't). " if self.throttle else "")
                   + f"{top_line(m)} (research/RPC_BUDGET_OCT26.md)")
        elif m.get("warned_at") and proj < CLEAR_AT * self.budget:
            m["warned_at"] = None
            msg = f"RPC budget: back on course, {_num(proj)} of {_num(self.budget)} credits projected this month."
        if msg is None:
            return None
        store.kv_set(KV_KEY, m)
        log.warning(msg)
        store.event("usage_alert", msg, ts=now)
        await notifier.send(kind, msg)
        return msg

    async def run(self, store, notifier, every_s: float = FLUSH_S) -> None:
        """The engine's runner: flush and check every hour, and flush once more at the stop."""
        try:
            while True:
                await asyncio.sleep(every_s)
                try:
                    self.flush(store)
                    await self.check(store, notifier)
                except Exception as exc:   # a meter must never take the bot down
                    log.debug("usage meter: %s", exc)
        finally:
            try:
                self.flush(store)
            except Exception as exc:
                log.debug("usage meter at the stop: %s", exc)


def _month(store, now: float, cycle_day: int = 1) -> dict:
    """The billing month's totals from the journal; a fresh record when the stored one is another month's."""
    start, _ = cycle_bounds(now, cycle_day)
    m = store.kv_get(KV_KEY) or {}
    return m if m.get("start") == start else {"start": start, "credits": 0.0, "requests": 0, "metered_s": 0.0}


def project(store, month: dict, now: float, cycle_day: int = 1) -> tuple[float, float]:
    """(credits used this month, credits by its end at the last day's rate, running 24/7 from now on)."""
    used = month.get("credits", 0.0)
    rows = [r["data"] for r in store.query("SELECT data FROM events WHERE kind='usage' AND ts >= ?",
                                           (now - RATE_WINDOW_S,))]
    got = [json.loads(d) for d in rows if d]
    covered = sum(max(0.0, g["to"] - g["from"]) for g in got)
    if covered >= RATE_MIN_S:
        rate = sum(g.get("credits", 0.0) for g in got) / covered
    else:
        rate = used / month["metered_s"] if month.get("metered_s") else 0.0
    _, end = cycle_bounds(now, cycle_day)
    return used, used + rate * max(0.0, end - now)


def top_line(month: dict, n: int = 3) -> str:
    cr = month.get("by_credits") or {}
    total = sum(cr.values()) or 1.0
    top = sorted(cr.items(), key=lambda kv: -kv[1])[:n]
    return ("Biggest: " + ", ".join(f"{k} {v / total:.0%}" for k, v in top) + ".") if top else ""


def doctor_lines(store, api_cfg, now: float) -> list[tuple[bool | None, str]]:
    """`memebot doctor`: the month's RPC credits so far and projected against the budget (FIX when over it)."""
    host = host_of(api_cfg.rpc_url)
    budget = float(getattr(api_cfg, "rpc_monthly_credits", HELIUS_FREE_CREDITS) or 0)
    day = getattr(api_cfg, "rpc_cycle_day", 1)
    m = store.kv_get(KV_KEY) or {}
    start, _ = cycle_bounds(now, day)
    if m.get("start") != start:
        return [(None, "RPC usage: nothing metered this month yet (the running bot writes it hourly)")]
    used, proj = project(store, m, now, day)
    hours = m.get("metered_s", 0.0) / 3600
    head = f"RPC usage: {_num(used)} credits this month ({hours:,.0f} h metered, peak {m.get('peak_rps', 0)} req/s)"
    if host in PUBLIC_RPC_HOSTS or not host:
        return [(None, f"{head}; the public RPC has no monthly credits, only rate limits (100 requests per 10 s per "
                       f"IP); {m.get('requests', 0):,} requests to all services")]
    if not budget:
        return [(None, f"{head}, on course for {_num(proj)}; no budget set (api.rpc_monthly_credits)")]
    return [(proj <= budget, f"{head}, on course for {_num(proj)} of {_num(budget)}" + (
        f": over budget, {top_line(m)} See research/RPC_BUDGET_OCT26.md" if proj > budget else ""))]


def _rows_24h(store, now: float) -> list[dict]:
    out = []
    try:
        for r in store.query("SELECT data FROM events WHERE kind = 'usage' AND ts >= ?", (now - RATE_WINDOW_S,)):
            try:
                d = json.loads(r["data"] or "{}")
            except ValueError:
                continue
            if isinstance(d, dict):
                out.append(d)
    except Exception as exc:
        log.debug("usage rows: %s", exc)
    return out


WEB_APIS = (("pumpfun", "pump.fun's board"), ("pumpswap-api", "pump.fun's swap-api"),
            ("geckoterminal", "GeckoTerminal"))


def answer_lines(store, now: float) -> list[tuple[bool | None, str]]:
    """`memebot doctor` (Nov 22): the last 24 h's answers by client and status from the hourly rows, the RPC node's
    failures (429, timeout, other), the web APIs' statuses, the 429 back-off's waits and the event loop's stalls.
    Counts only; nothing before Nov 22's update recorded them."""
    rows = _rows_24h(store, now)
    status: dict[str, Counter] = {}
    loop_max, over1, over5, hits, waits, waited, covered = 0.0, 0, 0, 0, 0, 0.0, False
    sites: dict[str, int] = {}
    gt_sent: dict[str, int] = {}
    gt_skipped: dict[str, int] = {}
    gt_rows, gt_refusals, gt_rate = 0, 0, None
    for d in rows:
        for c, kinds in (d.get("status") or {}).items():
            if isinstance(kinds, dict):
                status.setdefault(c, Counter()).update({k: int(v) for k, v in kinds.items()})
        lp = d.get("loop")
        if isinstance(lp, dict):
            covered = True
            loop_max = max(loop_max, float(lp.get("max_s") or 0.0))
            over1 += int(lp.get("over_1s") or 0)
            over5 += int(lp.get("over_5s") or 0)
            for site, n in (lp.get("sites") or {}).items():
                sites[site] = sites.get(site, 0) + int(n)
        pr = d.get("pressure")
        if isinstance(pr, dict):
            hits += int(pr.get("429s") or 0)
            waits += int(pr.get("background_waits") or 0)
            waited += float(pr.get("background_waited_s") or 0.0)
        gb = d.get("gt_budget")
        if isinstance(gb, dict):
            gt_rows += 1
            for k, n in (gb.get("sent") or {}).items():
                gt_sent[k] = gt_sent.get(k, 0) + int(n)
            for k, n in (gb.get("skipped") or {}).items():
                gt_skipped[k] = gt_skipped.get(k, 0) + int(n)
            gt_refusals += int(gb.get("refusals") or 0)
            gt_rate = gb.get("per_min", gt_rate)
    if not status:
        return [(None, "answers by status: none recorded in the last 24 h yet (the running bot writes them hourly "
                       "from Nov 22's update)")]
    out: list[tuple[bool | None, str]] = []
    rpc = {c: n for c, n in status.items() if c.startswith("rpc")}
    if rpc:
        total = sum(sum(n.values()) for n in rpc.values())
        cells, bad = [], 0
        for c, n in sorted(rpc.items(), key=lambda kv: -sum(v for k, v in kv[1].items() if not k.startswith("2"))):
            other = {k: v for k, v in n.items() if not k.startswith("2") and k not in ("429", "timeout")}
            fail = n.get("429", 0) + n.get("timeout", 0) + sum(other.values())
            if not fail:
                continue
            bad += fail
            cells.append(f"{c} 429 {n.get('429', 0):,}, timeout {n.get('timeout', 0):,}, other {sum(other.values()):,}"
                         + (" (" + ", ".join(f"{k} {v:,}" for k, v in sorted(other.items())) + ")" if other else ""))
        text = f"RPC answers in the last 24 h: {total:,}, failed {bad:,}" + (": " + "; ".join(cells) if cells else "")
        if hits or waits:
            text += (f"; HTTP 429s seen {hits:,}, background readers waited {waits:,} times ({waited:,.0f} s in all) "
                     f"so the scanner and the exits went first")
        out.append((None if bad else True, text))
    cells = []
    for prefix, label_ in WEB_APIS:
        for c, n in sorted(status.items()):
            if c == prefix or c.startswith(prefix + ":"):
                cells.append(f"{label_} ({c}) " + ", ".join(f"{k} {v:,}" for k, v in sorted(n.items())))
    if cells:
        out.append((None, "web answers in the last 24 h by status: " + "; ".join(cells)))
    if gt_rows:   # Nov 23: GeckoTerminal's one budget, the shadow book first
        line = ("GeckoTerminal's budget in the last 24 h: sent " + (", ".join(f"{k} {v:,}" for k, v in
                                                                         sorted(gt_sent.items())) or "none")
                + "; not sent " + (", ".join(f"{k} {v:,}" for k, v in sorted(gt_skipped.items())) or "none")
                + f"; 429s {gt_refusals:,}" + (f"; its rate now {float(gt_rate):.0f} a minute" if gt_rate else ""))
        out.append((None, line))
    if covered:
        text = f"event loop in the last 24 h: longest stall {loop_max:.1f} s, {over1:,} over 1 s, {over5:,} over 5 s"
        if sites:   # Nov 23: where the loop's thread was during the stalls (code locations, counted)
            text += "; where it stalled: " + ", ".join(f"{k} ({v})" for k, v in
                                                       sorted(sites.items(), key=lambda kv: -kv[1])[:4])
        out.append((None if over5 else True, text))
    return out


# Shared by every API client in the process (see utils.http), like utils.net.NET.
METER = UsageMeter()


def budget_tight() -> bool:
    """Over the month's RPC budget: recording-only features read less (never prices, buy checks or sales)."""
    return METER.tight
