"""`memebot dashboard --demo`: made-up data in a throwaway journal, to see the page without the bot running (and to
test how it looks). The page says DEMO DATA in its status line. Nothing here touches the real journal.

Two weeks of history (closed trades with their price paths, shadow trades, equity) plus a live part: a thread
keeps 1-3 coins open, moving their prices every second along a BOOST-like path (a climb to graduation, then the
buyback's 5 minutes), and sells them with the bot's rules (the 30 s check under 1.1x, else the 300 s sale)."""

from __future__ import annotations

import random
import tempfile
import threading
import time
from dataclasses import asdict
from pathlib import Path

from ..models import Fill, Position, PositionStatus, Side, Stage
from ..portfolio.store import Store
from ..strategy.boost import GRAD_PRICE_SOL, HYBRID_HOLD_X, ShadowTrade

B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
NAMES = ["BONKWIZ", "CATJAM", "SOLDOG", "MOONPIE", "FROGGO", "HAMSTR", "TOADZ", "NEKO", "ZOOMR", "WAGMI", "COPIUM",
         "GLORP", "SNEK", "BLOBBY", "TURBO", "PIXL", "GOBLN", "BEANS", "QUACK", "ORBIT", "MOCHI", "YETI", "CHAD", "LUMA"]
SOL_USD = 150.0
STAKE = 0.05
COST = 0.05            # the round trip's costs, as a fraction of the stake


def _mint(rng: random.Random) -> str:
    return "".join(rng.choice(B58) for _ in range(43)) + "pump"[:1]


def _path(rng: random.Random, grad_after: float | None, length: float) -> list[tuple[float, float]]:
    """(seconds since the buy, price as a multiple of the graduation price), one point every 2 s."""
    entry = rng.uniform(0.87, 0.92)
    kind = rng.choices(["slide", "flat", "pop", "dump"], [0.5, 0.25, 0.17, 0.08])[0]
    end_x = {"slide": rng.uniform(0.72, 0.9), "flat": rng.uniform(0.92, 1.02), "pop": rng.uniform(1.15, 1.9),
             "dump": rng.uniform(0.25, 0.5)}[kind]
    out, x = [], entry
    t = 0.0
    while t <= length:
        if grad_after is None:                      # never graduates: fades, then bleeds
            target = entry * (1 - 0.65 * min(1.0, t / 900))
        elif t < grad_after:                        # the climb to the graduation price
            target = entry + (1.0 - entry) * (t / grad_after) ** 0.8
        else:                                       # the buyback's 5 minutes
            f = min(1.0, (t - grad_after) / 300)
            target = 1.0 + (end_x - 1.0) * f ** (0.6 if kind == "pop" else 1.2)
        x = max(0.05, x + (target - x) * 0.35 + rng.gauss(0, 0.006))
        out.append((t, x))
        t += 2.0
    return out


def _at(path: list[tuple[float, float]], t: float) -> float:
    best = path[0][1]
    for s, x in path:
        if s > t:
            break
        best = x
    return best


def _exit(path, grad_after: float | None) -> tuple[float, str]:
    """When the bot's rules sell: the 30 s check under 1.1x (g+32), else the 300 s sale; a coin that never
    graduates goes at the 2 h time stop (cut short here to keep the demo moving)."""
    if grad_after is None:
        return min(path[-1][0], 900.0), "time stop (never graduated)"
    if _at(path, grad_after + 30) < HYBRID_HOLD_X:
        return grad_after + 32, "hybrid exit (30 s after graduation, under 1.1x)"
    return grad_after + 302, "sell into BOOST buyback (300s after graduation)"


def _position(rng, store: Store, opened: float, closed: bool, now: float) -> dict:
    graduates = rng.random() < 0.86
    grad_after = rng.uniform(25, 160) if graduates else None
    path = _path(rng, grad_after, (grad_after or 0) + 330 if graduates else 960)
    sell_at, reason = _exit(path, grad_after)
    entry_x = path[0][1]
    mint, sym = _mint(rng), rng.choice(NAMES)
    pos = Position(mint=mint, symbol=sym, strategy="boost", stage=Stage.CURVE,
                   entry_price_usd=entry_x * GRAD_PRICE_SOL * SOL_USD, entry_sol=STAKE,
                   tokens=STAKE / (entry_x * GRAD_PRICE_SOL), opened_at=opened)
    pos.remaining_tokens = pos.tokens
    store.trade(opened, pos.id, sym, "boost", Fill(True, Side.BUY, mint, sol_amount=STAKE, token_amount=pos.tokens,
                                                   price_usd=pos.entry_price_usd, simulated=True),
                "BOOST: bought at 0.89x after the look", sol_usd=SOL_USD)
    rec = {"pos": pos, "path": path, "grad_after": grad_after, "sell_at": sell_at, "reason": reason, "next_tick": 0.0}
    if closed:
        _ticks_until(store, rec, opened + sell_at)
        _close(store, rec, opened + sell_at)
    return rec


def _ticks_until(store: Store, rec: dict, until: float) -> None:
    pos = rec["pos"]
    rows = []
    for s, x in rec["path"]:
        ts = pos.opened_at + s
        if s < rec["next_tick"] or ts > until:
            continue
        rows.append((pos.mint, ts, x * GRAD_PRICE_SOL, x * GRAD_PRICE_SOL * SOL_USD, "demo"))
        rec["next_tick"] = s + 0.5
    store.ticks_put(rows)
    if rec["grad_after"] is not None and until >= pos.opened_at + rec["grad_after"] and pos.migrated_at is None:
        pos.migrated_at, pos.stage = pos.opened_at + rec["grad_after"], Stage.MIGRATED
        if rec["reason"].startswith("sell into"):
            pos.hybrid_held = until >= pos.migrated_at + 30
    x = _at(rec["path"], until - pos.opened_at)
    pos.last_price_usd, pos.last_update = x * GRAD_PRICE_SOL * SOL_USD, until
    store.upsert_position(pos)


def _close(store: Store, rec: dict, at: float) -> None:
    pos = rec["pos"]
    x0, x1 = rec["path"][0][1], _at(rec["path"], rec["sell_at"])
    sol = STAKE * x1 / x0 * (1 - COST)
    pos.realized_sol, pos.remaining_tokens, pos.closed_at = sol, 0.0, at
    pos.exit_reason, pos.status = rec["reason"], PositionStatus.CLOSED
    store.upsert_position(pos)
    store.trade(at, pos.id, pos.symbol, "boost", Fill(True, Side.SELL, pos.mint, sol_amount=sol, token_amount=pos.tokens,
                                                      price_usd=x1 * GRAD_PRICE_SOL * SOL_USD, simulated=True),
                rec["reason"], sol_usd=SOL_USD)


def build(path: Path, now: float, seed: int = 11) -> Store:
    """Two weeks of made-up history in a new journal at `path`: closed trades, an equity line that follows them
    (one profit sweep to the vault included), shadow trades for the scorecard."""
    rng = random.Random(seed)
    store = Store(path)
    store.kv_set("mode", "paper")
    store.kv_set("start_equity", 0.8)
    pnl: list[tuple[float, float]] = []
    opened = now - 14 * 86400
    while opened < now - 900:
        rec = _position(rng, store, opened, True, now)
        pnl.append((rec["pos"].closed_at, rec["pos"].realized_sol - STAKE))
        opened += rng.uniform(1800, 9000)
    sweep_at, swept = now - 6 * 86400, 0.06
    store.conn.execute("INSERT INTO vault_sweeps(ts, sol_amount, usd_amount, signature, simulated) VALUES (?,?,?,?,?)",
                       (sweep_at, swept, swept * SOL_USD, "demo", 1))
    store.kv_set("vault_state", {"pending_sol": 0.004, "stable_usd": round(swept * SOL_USD, 2), "swept_sol": swept,
                                 "sweeps": 1})
    t, k, made, rows = now - 30 * 86400, 0, 0.0, []
    pnl.sort()
    while t < now:
        while k < len(pnl) and pnl[k][0] <= t:
            made += pnl[k][1]
            k += 1
        rows.append((t, 0.8 + made - (swept if t >= sweep_at else 0.0), 0.8, 0, "normal"))
        t += 900
    store.conn.executemany("INSERT INTO equity(ts, equity_sol, cash_sol, open_positions, regime) VALUES (?,?,?,?,?)",
                           rows)
    store.conn.commit()
    shadows = []
    for k in range(260):
        ts = now - 14 * 86400 + k * (14 * 86400 / 260) + rng.uniform(0, 600)
        st = ShadowTrade(_mint(rng), rng.choice(NAMES), ts, 0.88 * GRAD_PRICE_SOL, rng.uniform(0.6, 0.97), ts - 1800, True)
        grad = rng.random() < 0.85
        st.graduated_at = ts + rng.uniform(40, 400) if grad else None
        st.exit_ts = (st.graduated_at + 300) if grad else ts + 7200
        st.ret_pct = ((rng.uniform(80, 260) if rng.random() < 0.03 else rng.gauss(4, 16)) if grad
                      else rng.uniform(-92, -60))
        st.reason = "sold into BOOST" if grad else "time stop"
        st.decision = "bought"
        shadows.append(asdict(st))
    store.shadow_upsert(shadows)
    store.kv_set("last_alive", now)
    return store


class LiveDemo(threading.Thread):
    """Keeps 1-3 made-up coins open and moving, one price a second, in the demo journal."""

    def __init__(self, path: Path, seed: int = 5) -> None:
        super().__init__(daemon=True)
        self.path, self.rng, self.stop = path, random.Random(seed), threading.Event()

    def run(self) -> None:
        store = Store.reader(self.path)   # this thread's own connection (schema already made by build)
        open_: list[dict] = []
        next_open = next_equity = time.time()
        last = store.query("SELECT equity_sol FROM equity ORDER BY ts DESC LIMIT 1")
        equity = last[0]["equity_sol"] if last else 0.8
        for shift in (190.0, 45.0):          # a fresh demo already shows coins at different stages
            rec = _position(self.rng, store, time.time() - shift, False, time.time())
            open_.append(rec)
        while not self.stop.is_set():
            now = time.time()
            if (now >= next_open and len(open_) < 3) or not open_:
                open_.append(_position(self.rng, store, now, False, now))
                next_open = now + self.rng.uniform(40, 110)
            for rec in list(open_):
                _ticks_until(store, rec, now)
                if now >= rec["pos"].opened_at + rec["sell_at"]:
                    _close(store, rec, now)
                    open_.remove(rec)
                    equity += rec["pos"].realized_sol - STAKE
            store.kv_set("last_alive", now)
            if now >= next_equity:
                store.equity(now, equity, equity, len(open_), "normal")
                store.conn.commit()
                next_equity = now + 60
            self.stop.wait(1.0)
        store.close()


def make(now: float | None = None) -> Path:
    """A new demo journal in a temp folder; returns its path."""
    path = Path(tempfile.mkdtemp(prefix="memebot-demo-")) / "demo.db"
    build(path, now or time.time()).close()
    return path
