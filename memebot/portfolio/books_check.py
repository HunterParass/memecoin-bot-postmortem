"""Books against the wallet (Oct 26, round 4): live only, every few minutes and SETTLE_S after each trade, the
wallet's SOL and every token account on-chain against what the journal says the bot holds. Report only: it never
trades and never changes the books. The engine's own reconciliation (engine.reconcile_once) adopts buys, books late
sales and closes positions whose tokens are gone; this measures whether the money adds up after all of that.

  SOL     the wallet's lamports plus every token account's (their rent, wrapped SOL), against the same at the anchor
          (the first quiet check of a live journal, or after `memebot reconcile rebase`) plus every SOL amount the
          journal booked since: trades (a buy's SOL out, a sale's in, a failed order's fee), profit sweeps and their
          fees, and the owner's transfers accepted with `memebot reconcile accept`. The difference is the drift. Known
          causes explain part of it, each as a range (an order of unknown outcome still looked up, an estimated buy
          cost awaiting its record, rent of token accounts someone else opened, the close fee booked ahead); the rest
          is unexplained, and alerted when it stays over execution.books_drift_alert_sol on two checks in a row.
  tokens  every mint held against the open positions (no anchor): a token the books don't hold (an airdrop, an
          orphan), or a position the wallet doesn't hold in full; alerted once per coin, on two checks in a row.
  vault   the stablecoin in the wallet against the vault's banked USD (plus the owner's accepted moves).

One journal row per check (books_checks: `memebot doctor`, `memebot reconcile`). Every way the books can drift, and
which of them this explains: research/RECONCILIATION_OCT26.md.
"""

from __future__ import annotations

import json
import logging
import math
import sqlite3
import time
from typing import Any

from ..constants import LAMPORTS_PER_SOL, SOL_MINT, USDC_MINT
from ..engine import (
    BUYS_IN_FLIGHT_KEY,
    CORRECTION_KEEP_S,
    ENTRY_FIXES_KEY,
    LATE_SALES_KEY,
    RECONCILE_KEY,
    UNKNOWN_OUTCOME,
)
from ..execution.live import CLOSE_ACCOUNT_FEE_SOL

log = logging.getLogger(__name__)

TABLES = """
CREATE TABLE IF NOT EXISTS books_checks (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL NOT NULL, status TEXT NOT NULL,
    wallet_sol REAL, rent_sol REAL, drift_sol REAL, explained_lo REAL, explained_hi REAL, unexplained_sol REAL,
    vault_usd REAL, vault_books_usd REAL, vault_unexplained_usd REAL, token_issues INTEGER, alerted INTEGER, data TEXT
);
CREATE INDEX IF NOT EXISTS idx_books_checks_ts ON books_checks(ts);
CREATE TABLE IF NOT EXISTS books_adjustments (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL NOT NULL, kind TEXT NOT NULL, sol REAL, usd REAL, mint TEXT,
    note TEXT
);
"""
ANCHOR_KEY = "books_anchor"   # kv, written by the running bot only: what the drift is measured from
TICK_S = 15.0                 # the loop looks this often whether a check is due (no RPC call unless one is)
SETTLE_S = 30.0               # a check after a trade waits this long: the node's balances catch up, the account closes
ANCHOR_QUIET_S = 120.0        # measuring starts only after this long with no order out (a blockhash lives ~60-90 s)
BUY_SLACK_SOL = 0.008         # what a landed buy may take beyond its size: its fee and new accounts (live: 0.006)
FEE_SLACK_SOL = 0.002         # an order of unknown outcome that landed and failed paid its fee (urgent: 3x the max)
TOKEN_MATCH = 1e-6            # the books' float tokens against the wallet's raw units: rounding only
TOKEN_DUST = 0.005            # within 0.5% of a position (portfolio.apply_sell's dust rule) is dust, not a drift
VAULT_TOL_USD, VAULT_TOL_PCT = 0.5, 0.5
COLD_ATA_RENT_SOL = 0.0021    # a USDC cold sweep creates the cold wallet's token account once: its rent is ours
UNREAD, ANCHORED, OK, DRIFT = "unread", "anchored", "ok", "drift"
EXPLAINED_TOKENS = ("dust", "pending buy", "pending sale", "written off", "accepted")
KEEP_OK_S = 30 * 86_400.0     # rows that found nothing are kept a month (one every few minutes); the rest forever


def ensure_tables(store) -> None:
    store.conn.executescript(TABLES)


def _num(x: float) -> float | None:
    return None if x is None or math.isinf(x) else round(x, 9)


def _cold(store) -> list:
    """The cold sweeps (execution/cold_sweep.py), [] when none ever ran: the table comes with the first."""
    try:
        return store.query("SELECT asset, amount, signature, status, fee_sol FROM cold_sweeps ORDER BY id")
    except sqlite3.OperationalError:
        return []


def booked_sol(store, excl: set[str] = frozenset()) -> tuple[float, int]:
    """Every SOL amount the live journal booked in or out of the wallet, leaving out the trades in `excl`, and the
    number of filled buys among them: a buy's SOL out, a sale's in (signed: one that nets less than its fees is
    negative), a failed order's fee; each profit sweep's SOL and, from its attempt record, its fee (the sweep row
    holds the amount asked, the engine's cash the fill: Oct 26, round 4)."""
    total, buys = 0.0, 0
    for r in store.query("SELECT side, success, sol_amount, fees_sol, signature FROM trades WHERE simulated=0"):
        if r["signature"] and r["signature"] in excl:
            continue
        if r["success"]:
            amount = float(r["sol_amount"] or 0.0)
            total += -amount if r["side"] == "buy" else amount
            buys += r["side"] == "buy"
        else:
            total -= float(r["fees_sol"] or 0.0)
    for r in store.query("SELECT sol_amount FROM vault_sweeps WHERE simulated=0"):
        total -= float(r["sol_amount"] or 0.0)
    for r in store.query("SELECT fee_lamports FROM order_attempts WHERE strategy='sweep' AND simulated=0 AND "
                         "outcome IN ('filled', 'failed') AND fee_lamports IS NOT NULL"):
        total -= int(r["fee_lamports"]) / LAMPORTS_PER_SOL
    for r in _cold(store):   # a landed cold sweep's SOL left on purpose; every settled one paid its fee
        if r["signature"] and r["signature"] in excl:
            continue
        if r["status"] == "landed" and r["asset"] == "SOL":
            total -= float(r["amount"] or 0.0)
        if r["status"] in ("landed", "failed"):
            total -= float(r["fee_sol"] or 0.0)
    return total, buys


def _unknown_sales(store) -> list:
    return store.query("SELECT position_id, mint, signature, ts FROM trades WHERE simulated=0 AND success=0 AND "
                       "side='sell' AND signature IS NOT NULL AND error LIKE ?", (UNKNOWN_OUTCOME + "%",))


def unresolved_signatures(store) -> set[str]:
    """Orders whose booking may still change: buys in flight, sales and buys of unknown outcome, estimated buy costs
    and late sales still looked up. Their effect on the wallet at the anchor is in the wallet already, so measuring
    leaves them out for good: a later booking of one isn't a drift."""
    out = {r["signature"] for r in store.query(
        "SELECT signature FROM trades WHERE simulated=0 AND success=0 AND signature IS NOT NULL AND error LIKE ?",
        (UNKNOWN_OUTCOME + "%",))}
    out |= set(store.kv_get(BUYS_IN_FLIGHT_KEY) or {})
    for key in (ENTRY_FIXES_KEY, LATE_SALES_KEY):
        for e in (store.kv_get(key) or {}).values():
            out |= set(e.get("sigs") or [])
    out |= {r["signature"] for r in _cold(store) if r["signature"] and r["status"] in ("sent", "unknown")}
    return out


class BooksCheck:
    """The periodic books-against-wallet check of a live engine (engine.run starts it: real money only)."""

    def __init__(self, engine) -> None:
        self.eng = engine
        self.store = engine.store
        ensure_tables(self.store)
        now = engine.clock.now()
        self._epoch = engine._trade_epoch
        self._moved_at = now            # the trade epoch last moved (or this check started: a restart)
        self._trade_at: float | None = None   # a trade since the last check: one is due SETTLE_S after it
        self._last_at = -1e18
        self._prev: dict | None = None  # the previous check's findings: an alert needs two in a row

    def _busy(self) -> bool:
        eng = self.eng
        return bool(eng._orders_out or eng._trading_in_flight() or eng._unsaved or eng.offline_since is not None)

    async def tick(self) -> dict | None:
        """Run a check when one is due: every execution.books_check_interval_s, and SETTLE_S after each trade (the
        trade epoch moved), never while an order is out, a settlement write is pending or the network is down."""
        eng = self.eng
        if eng.executor.simulated:
            return None
        now = eng.clock.now()
        if eng._trade_epoch != self._epoch:
            self._epoch, self._trade_at, self._moved_at = eng._trade_epoch, now, now
        if self._busy():
            return None
        after_trade = self._trade_at is not None and now - self._trade_at >= SETTLE_S
        if not after_trade and now - self._last_at < eng.cfg.execution.books_check_interval_s:
            return None
        res = await self.check(now)
        if res is not None:
            self._trade_at, self._last_at = None, now
        return res

    async def check(self, now: float | None = None) -> dict | None:
        """One check. Returns its findings, or None when it was put off (paper, an order out or one that started or
        ended during the reads, or no anchor yet and not quiet long enough)."""
        eng, store = self.eng, self.store
        snapshot = getattr(eng.executor, "wallet_snapshot", None)
        if eng.executor.simulated or snapshot is None:
            return None
        now = eng.clock.now() if now is None else now
        epoch = eng._trade_epoch
        if self._busy():
            return None
        try:
            lamports, accounts = await snapshot()
        except Exception as exc:   # a failed read must never look like an empty wallet
            log.warning("books check: couldn't read the wallet (%s)", exc)
            self._write(now, {"status": UNREAD, "error": str(exc)[:200]})
            return {"status": UNREAD}
        if epoch != eng._trade_epoch or self._busy():
            return None   # an order started or ended during the reads: they may straddle it (finding 7)
        anchor = store.kv_get(ANCHOR_KEY)
        adjustments = store.query("SELECT * FROM books_adjustments ORDER BY id")
        rebase = anchor is not None and any(a["kind"] == "rebase" and a["id"] > anchor.get("adj_id", 0)
                                            for a in adjustments)
        held: dict[str, int] = {}
        decimals: dict[str, int] = {}
        for a in accounts:
            held[a.mint] = held.get(a.mint, 0) + int(a.amount)
            decimals[a.mint] = int(a.decimals)
        rent = sum(int(a.lamports) for a in accounts)
        traded = self._traded_mints()
        foreign = {a.address: int(a.lamports) for a in accounts if a.mint not in traded}
        # the coins' accounts (not wrapped SOL's or the vault's, which the sweeps' own amounts already cover)
        kept = {SOL_MINT, USDC_MINT, eng.cfg.profit_sweep.stable_mint}
        ours_rent = sum(int(a.lamports) for a in accounts if a.mint in traded and a.mint not in kept)
        if anchor is None or rebase:
            if now - self._moved_at < ANCHOR_QUIET_S:
                return None   # an order sent just before a restart may still land: its fate isn't sealed yet
            excl = unresolved_signatures(store)
            l0, buys0 = booked_sol(store, excl)
            anchor = {"ts": now, "w0": lamports + rent, "l0": l0, "buys0": buys0, "excl": sorted(excl),
                      "adj_id": max((a["id"] for a in adjustments), default=0), "foreign0": foreign,
                      "foreign_seen": {}, "ours_rent0": ours_rent, "alerted_sol": None, "alerted_usd": None,
                      "alerted_tokens": []}
            drift, bands = 0.0, []
            status = ANCHORED
        else:
            excl = set(anchor.get("excl") or [])
            booked, buys = booked_sol(store, excl)
            moves = sum(float(a["sol"] or 0.0) for a in adjustments
                        if a["kind"] == "transfer" and a["id"] > anchor.get("adj_id", 0))
            drift = (lamports + rent - anchor["w0"]) / LAMPORTS_PER_SOL - (booked - anchor["l0"] + moves)
            seen = anchor.setdefault("foreign_seen", {})
            for addr, lam in foreign.items():
                if addr not in (anchor.get("foreign0") or {}):
                    seen[addr] = max(lam, seen.get(addr, 0))
            bands = self._bands(excl, buys - int(anchor.get("buys0") or 0), seen, ours_rent - anchor["ours_rent0"])
            status = OK
        lo = sum(b["lo"] for b in bands)
        hi = sum(b["hi"] if b["hi"] is not None else math.inf for b in bands)
        # to the lamport: the journal's amounts are floats
        unexplained = round(drift - hi if drift > hi + 1e-9 else drift - lo if drift < lo - 1e-9 else 0.0, 9)
        tokens = self._tokens(held, decimals, adjustments)
        vault = self._vault(held, decimals, adjustments)
        thr = eng.cfg.execution.books_drift_alert_sol
        issues = [t for t in tokens if not t["explained"]]
        if abs(unexplained) > thr or issues or vault["unexplained"]:
            status = DRIFT if status == OK else status
        res = {"status": status, "ts": now, "wallet_sol": lamports / LAMPORTS_PER_SOL,
               "rent_sol": rent / LAMPORTS_PER_SOL, "drift_sol": drift, "lo": lo, "hi": hi,
               "unexplained_sol": unexplained, "bands": bands, "tokens": tokens, "vault": vault,
               "accounts": len(accounts), "foreign_accounts": len(foreign), "anchor_ts": anchor["ts"]}
        res["alerts"] = await self._alerts(res, anchor, thr, now)
        self._prev = res
        try:
            store.kv_set(ANCHOR_KEY, anchor)
        except Exception as exc:
            log.error("books check: the anchor wasn't saved (%s)", exc)
        self._write(now, res)
        return res

    # ---- the parts ------------------------------------------------------------------
    def _traded_mints(self) -> set[str]:
        """Mints the bot itself holds or held (the rest are someone else's: airdrops), and the ones held on purpose."""
        mints = {r["mint"] for r in self.store.query("SELECT DISTINCT mint FROM trades WHERE mint IS NOT NULL")}
        mints |= {d.get("mint") for d in (self.store.kv_get(BUYS_IN_FLIGHT_KEY) or {}).values()}
        mints |= set(self.eng.portfolio.positions)
        return mints | {SOL_MINT, USDC_MINT, self.eng.cfg.profit_sweep.stable_mint}

    def _bands(self, excl: set[str], new_buys: int, foreign_seen: dict, ours_rent_change: int) -> list[dict]:
        """What explains part of the drift, each as a range [lo, hi] in SOL (hi None: no upper bound)."""
        store, eng = self.store, self.eng
        bands: list[dict] = []
        settled = {r["signature"] for r in store.query(
            "SELECT signature FROM trades WHERE success=1 AND signature IS NOT NULL")}
        for sig, d in (store.kv_get(BUYS_IN_FLIGHT_KEY) or {}).items():
            if sig in excl or sig in settled:
                continue
            size = float(d.get("sol") or 0.0)
            bands.append({"what": f"buy of unknown outcome being looked up ({d.get('symbol') or sig[:8]}): it may "
                                  f"have spent up to {size + BUY_SLACK_SOL:.4f} SOL", "lo": -(size + BUY_SLACK_SOL),
                          "hi": 0.0, "mint": d.get("mint"), "kind": "pending buy"})
        late = {s for e in (store.kv_get(LATE_SALES_KEY) or {}).values() for s in e.get("sigs") or []}
        open_pos = {p.id: p for p in eng.portfolio.open_positions()}
        now = eng.clock.now()
        for r in _unknown_sales(store):
            sig = r["signature"]
            if sig in excl or sig in settled:
                continue
            pos = open_pos.get(r["position_id"])
            if (pos is not None and sig not in pos.booked_sigs) or (sig in late and now - r["ts"] < CORRECTION_KEEP_S):
                bands.append({"what": f"sale of unknown outcome being looked up ({sig[:8]}...): its proceeds may be "
                                      "in the wallet", "lo": -FEE_SLACK_SOL, "hi": None, "mint": r["mint"],
                              "kind": "pending sale"})
        for pos_id, e in (store.kv_get(ENTRY_FIXES_KEY) or {}).items():
            if not set(e.get("sigs") or []) & excl:
                bands.append({"what": f"buy cost estimated from the order, awaiting its record ({pos_id})",
                              "lo": -BUY_SLACK_SOL, "hi": BUY_SLACK_SOL, "kind": "estimated entry"})
        cold = [r for r in _cold(store) if not (r["signature"] and r["signature"] in excl)]
        for r in cold:
            if r["status"] in ("sent", "unknown"):
                out = float(r["amount"] or 0.0) if r["asset"] == "SOL" else 0.0
                bands.append({"what": f"cold sweep of unknown outcome being looked up ({r['amount']:g} {r['asset']})",
                              "lo": -(out + FEE_SLACK_SOL + (COLD_ATA_RENT_SOL if r["asset"] != "SOL" else 0.0)),
                              "hi": 0.0, "kind": "pending cold sweep"})
        if any(r["status"] == "landed" and r["asset"] != "SOL" for r in cold):
            bands.append({"what": "the cold wallet's USDC account, opened by a cold sweep (its rent, once)",
                          "lo": -COLD_ATA_RENT_SOL, "hi": 0.0, "kind": "cold account rent"})
        if new_buys > 0:
            # a buy books the close of its token account ahead (live.CLOSE_ACCOUNT_FEE_SOL); the close costs ~half
            fee = new_buys * CLOSE_ACCOUNT_FEE_SOL
            bands.append({"what": f"close fees booked ahead for {new_buys} buy(s)", "lo": -fee, "hi": fee,
                          "kind": "close fees"})
        if foreign_seen:
            sol = sum(foreign_seen.values()) / LAMPORTS_PER_SOL
            bands.append({"what": f"rent of {len(foreign_seen)} token account(s) someone else opened (airdrops)",
                          "lo": sol, "hi": sol, "kind": "foreign rent"})
        if not eng.cfg.execution.close_empty_accounts and ours_rent_change:
            # without the close, a buy books its token account's rent as spent; the account still holds it
            sol = ours_rent_change / LAMPORTS_PER_SOL
            bands.append({"what": "rent of token accounts the buys booked as spent (close_empty_accounts off)",
                          "lo": sol, "hi": sol, "kind": "rent kept"})
        return bands

    def _tokens(self, held: dict[str, int], decimals: dict[str, int], adjustments) -> list[dict]:
        """Every mint where the wallet and the open positions disagree, and why if it's known."""
        store, eng = self.store, self.eng
        skip = {SOL_MINT, USDC_MINT, eng.cfg.profit_sweep.stable_mint}
        accepted = {a["mint"] for a in adjustments if a["kind"] == "token" and a["mint"]}
        pending_buy = {d.get("mint") for d in (store.kv_get(BUYS_IN_FLIGHT_KEY) or {}).values()} | eng._buying
        open_ids = {p.id for p in eng.portfolio.open_positions()}
        late = {s for e in (store.kv_get(LATE_SALES_KEY) or {}).values() for s in e.get("sigs") or []}
        settled = {r["signature"] for r in store.query(
            "SELECT signature FROM trades WHERE success=1 AND signature IS NOT NULL")}
        pending_sale = {r["mint"] for r in _unknown_sales(store) if r["signature"] not in settled
                        and (r["position_id"] in open_ids or r["signature"] in late)}
        books = {p.mint: p for p in eng.portfolio.open_positions()}
        traded = {r["mint"] for r in store.query("SELECT DISTINCT mint FROM trades WHERE mint IS NOT NULL")}
        out: list[dict] = []
        for mint in sorted((set(held) | set(books)) - skip):
            w = held.get(mint, 0)
            pos = books.get(mint)
            b = round(pos.remaining_tokens * 10**pos.decimals) if pos is not None else 0
            if abs(w - b) <= max(2, b * TOKEN_MATCH):
                continue
            cls = "short" if w < b else ("extra" if pos is not None else None)
            if pos is not None and abs(w - b) <= pos.tokens * 10**pos.decimals * TOKEN_DUST:
                cls = "dust"
            elif cls == "short" and mint in pending_sale:
                cls = "pending sale"
            elif mint in pending_buy:
                cls = "pending buy"
            elif mint in accepted:
                cls = "accepted"
            elif cls is None:
                closed = store.query("SELECT exit_reason, data FROM positions WHERE mint=? AND status='closed'",
                                     (mint,))
                most = max((float(json.loads(r["data"] or "{}").get("tokens") or 0) for r in closed), default=0.0)
                dec = decimals.get(mint, 6)
                if any((r["exit_reason"] or "").startswith("unsellable") for r in closed):
                    cls = "written off"   # the position was given up on; its tokens stay in the wallet
                elif closed and w <= most * 10**dec * TOKEN_DUST:
                    cls = "dust"
                else:
                    cls = "orphan" if mint in traded else "airdrop"
            out.append({"mint": mint, "wallet": w, "books": b, "class": cls, "explained": cls in EXPLAINED_TOKENS,
                        "symbol": pos.symbol if pos is not None else None})
        return out

    def _vault(self, held: dict[str, int], decimals: dict[str, int], adjustments) -> dict:
        mint = self.eng.cfg.profit_sweep.stable_mint
        wallet = held.get(mint, 0) / 10**decimals.get(mint, 6)
        moved = sum(float(a["usd"] or 0.0) for a in adjustments if a["kind"] == "vault")
        cold = [r for r in _cold(self.store) if r["asset"] != "SOL"]   # the vault's USDC moved to the cold wallet
        books = self.eng.vault.state.stable_usd + moved - sum(float(r["amount"] or 0.0) for r in cold
                                                              if r["status"] == "landed")
        pending = sum(float(r["amount"] or 0.0) for r in cold if r["status"] in ("sent", "unknown"))
        diff = wallet - books
        tol = max(VAULT_TOL_USD, abs(books) * VAULT_TOL_PCT / 100)
        return {"wallet_usd": wallet, "books_usd": books, "diff_usd": diff,
                "unexplained": not -(tol + pending) <= diff <= tol}

    async def _alerts(self, res: dict, anchor: dict, thr: float, now: float) -> list[str]:
        """One message for what is new and held on two checks in a row: a SOL drift (again only once it moves by
        another threshold), each coin once, the vault once (each told again after it clears and comes back)."""
        prev = self._prev or {}
        msgs: list[str] = []
        u = res["unexplained_sol"]
        if abs(u) <= thr:
            anchor["alerted_sol"] = None
        elif abs(prev.get("unexplained_sol") or 0.0) > thr and (
                anchor.get("alerted_sol") is None or abs(u - anchor["alerted_sol"]) >= thr):
            anchor["alerted_sol"] = u
            more = "more" if u > 0 else "less"
            since = time.strftime("%Y-%m-%d %H:%M", time.gmtime(res["anchor_ts"]))
            msgs.append(f"the wallet holds {abs(u):.4f} SOL {more} than the journal accounts for (drift "
                        f"{res['drift_sol']:+.4f} SOL since {since} "
                        f"UTC, known causes {_band_text(res['lo'], res['hi'])}). A deposit or withdrawal of your "
                        f"own: `memebot reconcile accept`. Otherwise look at the wallet's history: an unbooked "
                        f"{'sale' if u > 0 else 'buy, fee or transfer out'}")
        keys = {f"{t['mint']}:{t['class']}" for t in res["tokens"] if not t["explained"]}
        before = {f"{t['mint']}:{t['class']}" for t in prev.get("tokens") or [] if not t["explained"]}
        told = set(anchor.get("alerted_tokens") or []) & keys   # one that clears and comes back is news again
        engine_told = set((self.store.kv_get(RECONCILE_KEY) or {}).get("alerted") or [])
        for t in res["tokens"]:
            k = f"{t['mint']}:{t['class']}"
            if k not in keys or k not in before or k in told:
                continue
            told.add(k)
            if t["class"] == "orphan" and t["mint"] in engine_told:
                continue   # the engine's reconciliation already said so
            msgs.append(_token_text(t))
        anchor["alerted_tokens"] = sorted(told)
        v = res["vault"]
        if not v["unexplained"]:
            anchor["alerted_usd"] = None
        elif (prev.get("vault") or {}).get("unexplained") and anchor.get("alerted_usd") is None:
            anchor["alerted_usd"] = v["diff_usd"]
            msgs.append(f"the vault's stablecoin in the wallet is ${v['wallet_usd']:,.2f}, the books say "
                        f"${v['books_usd']:,.2f} ({v['diff_usd']:+,.2f}). Moved it yourself: `memebot reconcile "
                        f"accept --usdc {v['diff_usd']:+.2f}`")
        if msgs:
            text = "Books vs wallet: " + "; ".join(msgs) + ". Nothing was changed: the bot reports, it doesn't fix."
            log.error(text)
            res["alerted"] = True
            try:
                self.store.event("books_drift", text, ts=now)
            except Exception as exc:
                log.error("books check: the event wasn't saved (%s)", exc)
            await self.eng.notifier.send("error", text)
        return msgs

    def _write(self, now: float, res: dict) -> None:
        """The check's journal row; one that can't be written is logged and dropped."""
        status = res.get("status")
        data = {k: res[k] for k in ("bands", "tokens", "accounts", "foreign_accounts", "anchor_ts", "error", "alerts")
                if res.get(k) not in (None, [], {})}
        for b in data.get("bands") or []:
            b["lo"], b["hi"] = _num(b["lo"]), _num(b["hi"]) if b["hi"] is not None else None
        v = res.get("vault") or {}
        try:
            self.store.conn.execute(
                "INSERT INTO books_checks(ts, status, wallet_sol, rent_sol, drift_sol, explained_lo, explained_hi, "
                "unexplained_sol, vault_usd, vault_books_usd, vault_unexplained_usd, token_issues, alerted, data) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (now, status, res.get("wallet_sol"), res.get("rent_sol"), _num(res.get("drift_sol")),
                 _num(res.get("lo")), _num(res.get("hi")), _num(res.get("unexplained_sol")), v.get("wallet_usd"),
                 v.get("books_usd"), v.get("diff_usd") if v.get("unexplained") else 0.0 if v else None,
                 sum(1 for t in res.get("tokens") or [] if not t["explained"]) if "tokens" in res else None,
                 int(bool(res.get("alerted"))), json.dumps(data, separators=(",", ":")) if data else None))
            self.store.conn.execute("DELETE FROM books_checks WHERE status IN (?, ?) AND ts < ?",
                                    (OK, ANCHORED, now - KEEP_OK_S))
            self.store.conn.commit()
        except Exception as exc:
            self.store.conn.rollback()
            log.error("books check: its row wasn't written (%s)", exc)


def _band_text(lo: float, hi: float) -> str:
    if lo == hi:
        return f"{lo:+.4f} SOL"
    return f"{lo:+.4f} to {'any gain' if math.isinf(hi) else f'{hi:+.4f}'} SOL"


def _token_text(t: dict) -> str:
    name = t.get("symbol") or t["mint"]
    if t["class"] == "airdrop":
        return (f"{t['wallet']:,} raw units of {t['mint']}, a token the bot never traded, arrived (an airdrop: don't "
                f"open its links or sell it on a site it names; `memebot reconcile accept --mint {t['mint']}` to stop "
                "seeing it)")
    if t["class"] == "orphan":
        return f"{t['wallet']:,} raw units of {name} are in the wallet with no open position"
    if t["class"] == "short":
        return (f"{name}: the books hold {t['books']:,} raw units, the wallet {t['wallet']:,} (sold or moved out "
                "without a booking?)")
    return f"{name}: the wallet holds {t['wallet']:,} raw units, the books {t['books']:,}"


# ---- the owner's side: memebot doctor, memebot reconcile ----------------------------------------------------------
def _has_table(store) -> bool:
    return bool(store.query("SELECT 1 FROM sqlite_master WHERE type='table' AND name='books_checks'"))


def last_check(store) -> Any:
    if not _has_table(store):
        return None
    rows = store.query("SELECT * FROM books_checks ORDER BY id DESC LIMIT 1")
    return rows[0] if rows else None


def summary(row) -> str:
    """One line for a check row."""
    if row["status"] == UNREAD:
        return "couldn't read the wallet: " + (json.loads(row["data"] or "{}").get("error") or "?")
    if row["status"] == ANCHORED:
        head = f"measuring starts here (the wallet: {row['wallet_sol']:.4f} SOL + {row['rent_sol']:.4f} in accounts)"
    else:
        u = row["unexplained_sol"] or 0.0
        head = (f"drift {row['drift_sol'] or 0.0:+.5f} SOL, " + ("all explained" if not u else
                                                                  f"{u:+.5f} SOL unexplained"))
    issues = row["token_issues"] or 0
    tail = f"; {issues} token mismatch(es)" if issues else "; tokens match"
    if row["vault_unexplained_usd"]:
        tail += f"; vault off by ${row['vault_unexplained_usd']:+,.2f}"
    return head + tail


def doctor_line(store, now: float, cfg) -> tuple[bool | None, str] | None:
    """(ok, text) for `memebot doctor`: the last books check. None in paper mode with no check on record."""
    row = last_check(store)
    if row is None:
        return None if cfg.mode != "live" else (None, "books vs wallet: no check yet (live only, every "
                                                      f"{cfg.execution.books_check_interval_s / 60:.0f} min)")
    age = (now - row["ts"]) / 60
    stale = age > 3 * cfg.execution.books_check_interval_s / 60 + 5
    ok = None if row["status"] == UNREAD or stale else row["status"] != DRIFT
    return ok, f"books vs wallet ({age:,.0f} min ago): {summary(row)}" + (
        "; see `memebot reconcile`" if row["status"] == DRIFT else "")


def reconcile_command(cfg, args, out) -> int:
    """`memebot reconcile [show|accept|rebase]`: the last checks; accept a difference as the owner's own move (SOL
    deposited or withdrawn, the vault's stablecoin moved, a token that isn't the bot's); or measure from scratch. The
    running bot reads them at its next check; nothing here touches cash, positions or trading."""
    from .store import Store

    store = Store(args.db or cfg.storage.db_path)
    ensure_tables(store)
    now = time.time()
    last = last_check(store)
    if args.action == "accept":
        sol, usd, mints = args.sol, args.usdc, list(args.mint or [])
        if sol is None and usd is None and not mints:
            if last is None or last["status"] != DRIFT:
                out.print("Nothing to accept: the last check found no drift (`memebot reconcile` shows it).")
                return 1
            sol = last["unexplained_sol"] or None
            usd = last["vault_unexplained_usd"] or None
        note = args.note or ""
        if sol:
            store.conn.execute("INSERT INTO books_adjustments(ts, kind, sol, note) VALUES (?,?,?,?)",
                               (now, "transfer", float(sol), note or ("deposit" if sol > 0 else "withdrawal")))
        if usd:
            store.conn.execute("INSERT INTO books_adjustments(ts, kind, usd, note) VALUES (?,?,?,?)",
                               (now, "vault", float(usd), note or ("vault deposit" if usd > 0 else "vault withdrawal")))
        for m in mints:
            store.conn.execute("INSERT INTO books_adjustments(ts, kind, mint, note) VALUES (?,?,?,?)",
                               (now, "token", m, note or "not the bot's"))
        store.conn.commit()
        parts = ([f"{sol:+.6f} SOL as your own transfer"] if sol else []) + (
            [f"{usd:+,.2f} USD moved in the vault"] if usd else []) + (
            [f"{len(mints)} token(s) as not the bot's"] if mints else [])
        store.event("books_accept", f"accepted by the owner: {', '.join(parts)}. {note}".strip(), ts=now)
        out.print(f"Recorded {', '.join(parts)}. The running bot uses it at its next check.")
        return 0
    if args.action == "rebase":
        store.conn.execute("INSERT INTO books_adjustments(ts, kind, note) VALUES (?,?,?)",
                           (now, "rebase", args.note or "measure from here"))
        store.conn.commit()
        store.event("books_accept", "rebase: the next quiet check measures from the wallet as it is then", ts=now)
        out.print("The next quiet check measures from the wallet as it is then (drift starts at zero).")
        return 0
    if last is None:
        out.print("No books check yet: they run in live mode only (paper books are the bot's own).")
        return 0
    out.print(f"[bold]Last check[/] {time.strftime('%Y-%m-%d %H:%M', time.gmtime(last['ts']))} UTC: {summary(last)}",
              highlight=False)
    data = json.loads(last["data"] or "{}")
    for b in data.get("bands") or []:
        hi = "no limit" if b["hi"] is None else f"{b['hi']:+.5f}"
        out.print(f"  explained: {b['what']} ({b['lo']:+.5f} to {hi} SOL)", highlight=False)
    for t in data.get("tokens") or []:
        out.print(f"  token {t.get('symbol') or t['mint']}: {t['class']} (wallet {t['wallet']:,}, books "
                  f"{t['books']:,} raw){'' if t['explained'] else '  <- not explained'}", highlight=False)
    if last["vault_books_usd"] is not None and (last["vault_books_usd"] or last["vault_usd"]):
        out.print(f"  vault: wallet ${last['vault_usd']:,.2f}, books ${last['vault_books_usd']:,.2f}", highlight=False)
    out.print("[bold]Recent checks[/]")
    for r in store.query("SELECT * FROM books_checks ORDER BY id DESC LIMIT 10"):
        out.print(f"  {time.strftime('%m-%d %H:%M', time.gmtime(r['ts']))} {r['status']:8} {summary(r)}",
                  highlight=False)
    adj = store.query("SELECT * FROM books_adjustments ORDER BY id DESC LIMIT 10")
    if adj:
        out.print("[bold]Accepted by you[/]")
        for a in adj:
            what = {"transfer": f"{a['sol'] or 0:+.6f} SOL", "vault": f"${a['usd'] or 0:+,.2f} vault",
                    "token": f"token {a['mint']}", "rebase": "measure from here"}.get(a["kind"], a["kind"])
            out.print(f"  {time.strftime('%Y-%m-%d %H:%M', time.gmtime(a['ts']))} {what} {a['note'] or ''}",
                      highlight=False)
    if last["status"] == DRIFT:
        out.print("A deposit or withdrawal of your own: `memebot reconcile accept` (the last check's unexplained "
                  "amount), or `--sol X` / `--usdc X` / `--mint M`. Start measuring again: `memebot reconcile "
                  "rebase`.")
    return 0
