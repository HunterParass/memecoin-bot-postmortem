"""Every order attempt, step by step (research/STATUS.md section 3, "Timings (eleventh review)").

The first live stage pauses on things no other record holds: an entry on a quote over 2 s old, a decision that took
over 20 s to land (or 2 of the last 10 over 10 s), execution drag over the model, failures by priority fee. So each
try of each order (a retry is a new try) keeps when each step happened and what it was worth: the engine's decision,
the route's quote asked for and received, the transaction built, simulated (and what that said), sent (its
signature), seen confirmed (with its landing slot and block time from the transaction record), and the outcome;
with our reference price, the route's quoted out, its minimum out, our own price floor, what it actually paid out
and the fees its record shows. A refusal before anything was sent is a try too. Paper writes the same shape from
its simulated steps (simulated=1), so reports and tests read one table.

Each step has two stamps: the wall clock (the executor's Clock, comparable with block times and the journal's other
times) and time.monotonic() (immune to clock steps, comparable only within one run of the bot). Recording only:
nothing here changes what is traded, and a record that can't be made or written is logged and dropped.
"""

from __future__ import annotations

import json
import logging
import re
import sqlite3
import time
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable

from ..constants import LAMPORTS_PER_SOL
from ..models import Fill, OrderRequest, Side

log = logging.getLogger(__name__)

FILLED, FAILED, EXPIRED, REFUSED, UNKNOWN = "filled", "failed", "expired", "refused", "unknown"
# failed: landed with an error (or the router said it failed); expired: sent, its blockhash died before it landed
STEPS = ("decided", "started", "quote_asked", "quoted", "built", "sim", "sent", "confirmed", "done")
BASE_FEE_LAMPORTS = 5_000   # a signature's fee: the rest of a record's fee is the priority fee
UNKNOWN_PREFIX = "unknown outcome"   # live.UNKNOWN_OUTCOME (not imported: live imports this module)


def _int(x: Any) -> int | None:
    try:
        return None if x is None else int(x)
    except (TypeError, ValueError):
        return None


def scaled(amount: float | None, scale: float) -> int | None:
    """`amount` x `scale` as a whole number for the record, or None (an overflow or NaN never reaches the order)."""
    try:
        return None if amount is None else int(round(amount * scale))
    except (TypeError, ValueError, ArithmeticError):
        return None


def expected_out(req: OrderRequest, amount_in: int, decimals: int | None) -> int | None:
    """What `amount_in` raw (lamports for a buy, the coin's raw units for a sale) pays out at our own reference
    price, before any fee, slippage or tolerance: the quantity live's price floor (LiveExecutor._reference_floor) is
    a share of. For the record only: the floor that's enforced is computed there."""
    try:
        price, sol_usd = req.reference_price_usd, req.sol_price_usd
        if not price or not sol_usd or price <= 0 or amount_in <= 0:
            return None
        dec = decimals if decimals else req.decimals
        if req.side == Side.BUY:
            return int(amount_in / LAMPORTS_PER_SOL * sol_usd / price * 10**dec)
        return int(amount_in / 10**dec * price / sol_usd * LAMPORTS_PER_SOL)
    except (TypeError, ValueError, ArithmeticError):   # it runs on the order's path: never in its way
        return None


def reason_key(error: str | None) -> str | None:
    """An error's text with its amounts, prices and signatures taken out, so failures and refusals group by kind
    ("minimum out # under our own price floor #"). Small numbers stay: an instruction's index, a program's error
    code."""
    if not error:
        return None
    s = re.sub(r"[1-9A-HJ-NP-Za-km-z]{32,}", "<sig>", error)
    s = re.sub(r"[+-]?\d+\.\d+", "#", s)
    s = re.sub(r"\d{5,}", "#", s)
    return s[:120]


@dataclass
class Attempt:
    """One try of one order, filled in by the executor as it goes (note()) and closed by finish()."""

    side: str
    mint: str
    clock: Any = field(repr=False)
    simulated: bool = False
    position_id: str | None = None   # a sale's position; a buy's: the id its position takes if it fills
    strategy: str | None = None
    order_reason: str | None = None
    router: str | None = None
    urgent: bool = False
    size_sol: float | None = None
    size_tokens: float | None = None
    in_raw: int | None = None          # lamports in for a buy, the coin's raw units for a sale
    slippage_bps: int | None = None
    priority_fee_sol: float | None = None   # what the transaction was built to pay (the order's ask until built)
    compute_units: int | None = None        # the compute unit limit it was sent with
    builds: int = 0                         # routes asked for: 2 when the first went stale during its checks
    sim_result: str | None = None           # "ok", or why the simulation refused it
    sim_units: int | None = None
    signature: str | None = None
    landed_slot: int | None = None
    block_time: float | None = None
    reference_price_usd: float | None = None
    sol_price_usd: float | None = None
    expected_out: int | None = None   # at our reference price, nothing taken off
    quoted_out: int | None = None     # the route's quote
    min_out: int | None = None        # the least the transaction accepts on-chain
    floor_out: int | None = None      # our own price floor (expected less slippage and tolerance)
    paid_out: int | None = None       # what it paid: a buy's tokens, a sale's SOL before the transaction's fee
    sol_change_lamports: int | None = None   # our wallet's SOL change in its record (fee and rent included)
    fee_lamports: int | None = None
    priority_fee_lamports: int | None = None
    rent_lamports: int | None = None
    cu_consumed: int | None = None
    chain: str | None = None          # what settling it saw: confirmed / failed / expired / unknown
    outcome: str | None = None
    error: str | None = None
    stamps: dict[str, tuple[float | None, float | None]] = field(default_factory=dict)
    extra: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def begin(cls, req: OrderRequest, clock: Any, simulated: bool, router: str | None) -> "Attempt":
        att = cls(side=getattr(req.side, "value", str(req.side)), mint=req.mint, clock=clock, simulated=simulated,
                  position_id=req.position_id, strategy=req.strategy, order_reason=req.reason or None,
                  router=router, urgent=req.urgent, size_sol=req.sol_amount, size_tokens=req.token_amount,
                  slippage_bps=req.slippage_bps, priority_fee_sol=req.priority_fee_sol,
                  reference_price_usd=req.reference_price_usd, sol_price_usd=req.sol_price_usd)
        if req.decided_at is not None or req.decided_mono is not None:
            att.stamps["decided"] = (req.decided_at, req.decided_mono)
        if getattr(req, "model_cost_pct", None) is not None:   # the drag rule's yardstick (risk/stage.py)
            att.extra["model_cost_pct"] = round(float(req.model_cost_pct), 3)
        att.mark("started")
        return att

    def mark(self, step: str) -> None:
        self.stamps[step] = (self.clock.now(), time.monotonic())
        if step == "quote_asked":
            self.builds += 1

    def note(self, step: str | tuple[str, ...] | None = None, **fields: Any) -> None:
        """Stamp `step` (or several at the same moment) now and set `fields`. Two take a whole record: `record`,
        a getTransaction result (slot, block time, fees, compute used), and `measured`, live.fill_from_tx's reading
        of it (our SOL and token changes, the rent). Anything not a field of the record goes into its data."""
        for s in (step,) if isinstance(step, str) else step or ():
            self.mark(s)
        for k, v in fields.items():
            if k == "record":
                self._read_record(v)
            elif k == "measured":
                self._read_measured(v)
            elif k in self.__dataclass_fields__ and k not in ("stamps", "extra", "clock"):
                setattr(self, k, v)
            else:
                self.extra[k] = v

    def unsent(self) -> None:
        """Paper only: it decides a refusal live makes before sending after the latency it models (the inputs come
        with the landing price), so the send it stamped is taken back."""
        for s in ("sent", "confirmed"):
            self.stamps.pop(s, None)
        self.signature = None

    def _read_record(self, tx: dict | None) -> None:
        if not isinstance(tx, dict):
            return
        meta = tx.get("meta") or {}
        self.landed_slot = _int(tx.get("slot")) or self.landed_slot
        bt = tx.get("blockTime")
        self.block_time = float(bt) if isinstance(bt, (int, float)) else self.block_time
        fee = _int(meta.get("fee"))
        if fee is not None:
            sigs = len((tx.get("transaction") or {}).get("signatures") or []) or 1
            self.fee_lamports, self.priority_fee_lamports = fee, max(0, fee - BASE_FEE_LAMPORTS * sigs)
        self.cu_consumed = _int(meta.get("computeUnitsConsumed")) or self.cu_consumed

    def _read_measured(self, meas: dict | None) -> None:
        if not isinstance(meas, dict):
            return
        d_lamports, d_raw, fee = _int(meas.get("d_lamports")), _int(meas.get("d_raw")), _int(meas.get("fee"))
        self.sol_change_lamports, self.rent_lamports = d_lamports, _int(meas.get("rent"))
        if self.side == Side.BUY.value:
            self.paid_out = d_raw
        elif d_lamports is not None:
            self.paid_out = d_lamports + (fee or 0)
        self.extra.update({"d_raw": d_raw, "decimals": meas.get("decimals")})

    def finish(self, fill: Fill | None, exc: BaseException | None = None) -> "Attempt":
        """The outcome: filled; refused when nothing was sent; expired when its blockhash died unlanded; unknown when a
        sent transaction couldn't be settled (it may have landed); otherwise failed. An exception is unknown once the
        transaction was out, else a refusal."""
        self.mark("done")
        # a live fill with a signature went out even if its send's note was lost; paper's are made up at the fill
        sent = "sent" in self.stamps or (fill is not None and bool(fill.signature) and not fill.simulated)
        if fill is None:
            self.error = f"{type(exc).__name__}: {exc}"[:300] if exc is not None else "no fill"
            self.outcome = UNKNOWN if sent else REFUSED
            return self
        self.error = fill.error
        self.signature = fill.signature or self.signature
        if fill.success:
            self.outcome = FILLED
        elif not sent:
            self.outcome = REFUSED
        elif self.chain == "expired":
            self.outcome = EXPIRED
        elif (fill.error or "").startswith(UNKNOWN_PREFIX):
            self.outcome = UNKNOWN
        else:
            self.outcome = FAILED
        return self

    def row(self) -> dict[str, Any]:
        """The journal's order_attempts columns."""
        out: dict[str, Any] = {
            "side": self.side, "mint": self.mint, "simulated": int(self.simulated), "position_id": self.position_id,
            "strategy": self.strategy, "order_reason": self.order_reason, "router": self.router,
            "urgent": int(bool(self.urgent)), "size_sol": self.size_sol, "size_tokens": self.size_tokens,
            "in_raw": self.in_raw, "slippage_bps": self.slippage_bps, "priority_fee_sol": self.priority_fee_sol,
            "compute_units": self.compute_units, "builds": self.builds, "sim_result": self.sim_result,
            "sim_units": self.sim_units, "signature": self.signature, "landed_slot": self.landed_slot,
            "block_time": self.block_time, "outcome": self.outcome, "error": self.error,
            "error_key": reason_key(self.error), "reference_price_usd": self.reference_price_usd,
            "sol_price_usd": self.sol_price_usd, "expected_out": self.expected_out, "quoted_out": self.quoted_out,
            "min_out": self.min_out, "floor_out": self.floor_out, "paid_out": self.paid_out,
            "sol_change_lamports": self.sol_change_lamports, "fee_lamports": self.fee_lamports,
            "priority_fee_lamports": self.priority_fee_lamports, "rent_lamports": self.rent_lamports,
            "cu_consumed": self.cu_consumed,
        }
        for step in STEPS:
            wall, mono = self.stamps.get(step, (None, None))
            out[f"{step}_at"], out[f"{step}_mono"] = wall, mono
        extra = dict(self.extra, **({"chain": self.chain} if self.chain else {}))
        out["data"] = json.dumps(extra, default=str, separators=(",", ":")) if extra else None
        return out


def note(att: Attempt | None, step: str | tuple[str, ...] | None = None, **fields: Any) -> None:
    """Attempt.note when there is an attempt; never an error: a record must not get in a trade's way."""
    if att is None:
        return
    try:
        att.note(step, **fields)
    except Exception as exc:
        log.debug("order attempt note %s failed: %s", step, exc)


def unsent(att: Attempt | None) -> None:
    """Attempt.unsent when there is an attempt, never an error."""
    if att is None:
        return
    try:
        att.unsent()
    except Exception as exc:
        log.debug("order attempt unsent failed: %s", exc)


class Recorded:
    """What both executors share: each buy and sale becomes an Attempt (on the request, req.attempt, while it runs),
    handed to on_attempt (the engine: one journal write) once its outcome is known. Cheap clock reads on the way and
    that one write after the outcome; a record that fails is logged and the order goes on as it was."""

    simulated: bool
    clock: Any
    on_attempt: Callable[[Attempt], Any] | None = None

    def _router_name(self) -> str | None:
        return None

    async def _recorded(self, req: OrderRequest, run: Callable[[OrderRequest], Awaitable[Fill]]) -> Fill:
        try:
            req.attempt = Attempt.begin(req, self.clock, self.simulated, self._router_name())
        except Exception as exc:
            log.warning("couldn't start the record of a %s of %s: %s", getattr(req.side, "value", req.side),
                        req.mint, exc)
            req.attempt = None
        try:
            fill = await run(req)
        except BaseException as exc:   # a stop mid-order (CancelledError) too: what it got to is kept
            self._record(req.attempt, None, exc)
            raise
        self._record(req.attempt, fill)
        return fill

    def _record(self, att: Attempt | None, fill: Fill | None, exc: BaseException | None = None) -> None:
        if att is None:
            return
        try:
            att.finish(fill, exc)
            if self.on_attempt is not None:
                self.on_attempt(att)
        except Exception as exc2:
            log.warning("couldn't record the %s attempt of %s: %s", att.side, att.mint, exc2)


# ---- the summary (memebot report) ---------------------------------------------------------------------------------

def _span(r: Any, a: str, b: str) -> float | None:
    """Seconds from step a to step b: live by the monotonic clock when both have it (immune to clock steps), else by
    the wall clock; paper by its own clock first (a backtest's simulated time, where monotonic time is compute time)."""
    for clock in (("at", "mono") if r["simulated"] else ("mono", "at")):
        if r[f"{a}_{clock}"] is not None and r[f"{b}_{clock}"] is not None:
            return r[f"{b}_{clock}"] - r[f"{a}_{clock}"]
    return None


def _spread(xs: list[float]) -> str:
    xs = sorted(xs)
    return (f"median {xs[len(xs) // 2]:.1f} s, p90 {xs[min(len(xs) - 1, int(len(xs) * 0.9))]:.1f} s, "
            f"max {xs[-1]:.1f} s")


def attempt_lines(store: Any, now: float, days: float = 7.0) -> list[str]:
    """Mechanics only, for `memebot report`: the order attempts of the last `days`, live and paper apart: how many,
    their outcomes and retries, decision-to-landing (median, p90, max; over 20 s, and over 10 s among the last 10
    landed: the first live stage's pause lines), the quote's age at the send, and failures and refusals by reason."""
    try:
        rows = store.query("SELECT * FROM order_attempts WHERE ts >= ? ORDER BY ts, id", (now - days * 86400,))
    except sqlite3.OperationalError:   # a journal from before the table, opened without the schema (Store.reader)
        return []
    out: list[str] = []
    for simulated, label in ((0, "live"), (1, "paper, simulated steps")):
        rs = [r for r in rows if bool(r["simulated"]) == bool(simulated)]
        if not rs:
            continue
        n = {k: sum(1 for r in rs if r["outcome"] == k) for k in (FILLED, FAILED, EXPIRED, REFUSED, UNKNOWN)}
        buys = sum(1 for r in rs if r["side"] == Side.BUY.value)
        retries = sum(1 for r in rs if (r["try_no"] or 1) > 1)
        out.append(f"Order attempts, last {days:g} days ({label}): {len(rs)} ({buys} buys, {len(rs) - buys} sales, "
                   f"{retries} retries): {n[FILLED]} filled, {n[FAILED]} failed, {n[EXPIRED]} expired unlanded, "
                   f"{n[REFUSED]} refused unsent, {n[UNKNOWN]} unknown")
        landed = [(r, d) for r in rs if r["outcome"] in (FILLED, FAILED)
                  and (d := _span(r, "decided", "confirmed")) is not None]
        if landed:
            last10 = [d for _, d in landed[-10:]]
            out.append(f"  decision -> landing: {_spread([d for _, d in landed])} over {len(landed)} landed; "
                       f"over 20 s: {sum(1 for _, d in landed if d > 20)}; over 10 s among the last "
                       f"{len(last10)}: {sum(1 for d in last10 if d > 10)}")
        ages = [d for r in rs if (d := _span(r, "quoted", "sent")) is not None]
        flights = [d for r in rs if (d := _span(r, "sent", "confirmed")) is not None]
        if ages or flights:
            out.append("  " + "; ".join(filter(None, (
                f"quote age at the send: {_spread(ages)} (over 2 s: {sum(1 for d in ages if d > 2)})" if ages else "",
                f"send -> landing: {_spread(flights)}" if flights else ""))))
        why: dict[str, int] = {}
        for r in rs:
            if r["outcome"] != FILLED:
                k = f"{r['outcome']}: {r['error_key'] or r['error'] or '?'}"
                why[k] = why.get(k, 0) + 1
        if why:
            out.append("  not filled, by reason: " + "; ".join(
                f"{k} ({v})" for k, v in sorted(why.items(), key=lambda kv: -kv[1])[:6]))
    return out
