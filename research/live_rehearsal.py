"""Real-money trades rehearsed on a mainnet fork (Ideas #311): the bot's own LiveExecutor, Jupiter's real /build
routes, pump.fun's and PumpSwap's real programs and state (research/fork_rpc.py), a throwaway wallet, no money.

  curve      a BOOST-sized buy of the SOL-paired curve coin nearest graduation, then its sale at once, on the frozen
             fork (the programs alone: no other trader moves the curve in between), then the token account closed:
             what a round trip really costs, next to the bot's cost model (memebot/risk/costs.py)
  pool       the same on a graduated coin's PumpSwap pool
  lifecycle  the BOOST trade end to end, live: wait for a standard coin to reach 85-97% of the graduation market cap,
             buy it as the engine would, hold it through its graduation (mainnet's curve and pool, refreshed before
             every transaction), sell it into the buyback at the hybrid's g+30 look (under 1.1x) or 294-306 s after
             graduation on the agent's buy, close the token account; repeat N times

Orders as the engine sends them (memebot/engine.py): buys with strategies.boost.buy_slippage_bps and
priority_fee_sol, the BOOST sale with strategies.boost.sell_slippage_bps, a curve sale with
execution.curve_slippage_bps; router "build" (the default).

  python research/live_rehearsal.py curve [--size 0.05]
  python research/live_rehearsal.py pool [--size 0.05]
  python research/live_rehearsal.py lifecycle [--n 3] [--size 0.05] [--max-wait-min 120]
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import logging
import struct
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from solders.keypair import Keypair  # noqa: E402
from solders.pubkey import Pubkey  # noqa: E402

from fork_rpc import ForkRpc  # noqa: E402
from memebot.config import Config  # noqa: E402
from memebot.data.jupiter import Jupiter  # noqa: E402
from memebot.data.pumpfun import PumpFunApi  # noqa: E402
from memebot.data.solana_rpc import SolanaRpc, pump_bonding_curve  # noqa: E402
from memebot.execution.live import LiveExecutor  # noqa: E402
from memebot.execution.wallet import Wallet  # noqa: E402
from memebot.models import Fill, OrderRequest, Side, Stage  # noqa: E402
from memebot.risk.costs import CostModel  # noqa: E402
from memebot.strategy.boost import sol_quoted, standard_curve  # noqa: E402

log = logging.getLogger("rehearsal")
GRAD_MCAP_SOL = 410.9           # the nominal graduation market cap (research/longwin_study.py)
SOL_USD = 150.0                 # only for the price fields; every number below is in SOL


class Bench:
    def __init__(self, size: float, sol: float = 2.0) -> None:
        self.cfg = Config()
        self.size = size
        self.up = SolanaRpc(self.cfg.api.rpc_url, 3.0)   # the public RPC (or the configured one)
        self.wallet = Wallet(Keypair())
        self.rpc = ForkRpc(self.up, self.wallet.pubkey, sol=sol)
        self.jup = Jupiter(self.cfg.api.jupiter_base_url, 0.5)
        self.ex = LiveExecutor(self.cfg.execution, self.wallet, self.rpc, self.jup, None)
        self.costs = CostModel(self.cfg.execution)
        self.pf = PumpFunApi()

    async def close(self) -> None:
        for c in (self.jup, self.up, self.pf):
            await c.close()

    def buy_req(self, mint: str, stage: Stage) -> OrderRequest:
        b = self.cfg.strategies.boost
        return OrderRequest(mint=mint, side=Side.BUY, stage=stage, sol_amount=self.size, slippage_bps=b.buy_slippage_bps,
                            sol_price_usd=SOL_USD, decimals=6, priority_fee_sol=b.priority_fee_sol,
                            reason="rehearsal")

    def sale_req(self, mint: str, tokens: float, stage: Stage, ref_usd: float | None = None) -> OrderRequest:
        """`ref_usd`: our own price for the coin (USD a token), as the engine always passes one; the executor's price
        floor (outside review, round 5) then checks the real route against it."""
        exe, b = self.cfg.execution, self.cfg.strategies.boost
        slip = b.sell_slippage_bps if stage == Stage.MIGRATED else exe.curve_slippage_bps
        return OrderRequest(mint=mint, side=Side.SELL, stage=stage, token_amount=tokens, slippage_bps=slip,
                            sol_price_usd=SOL_USD, decimals=6, reason="rehearsal", reference_price_usd=ref_usd,
                            dex_id="pumpswap" if stage == Stage.MIGRATED else "pumpfun")

    async def sol(self) -> int:
        return self.rpc.svm.get_balance(Pubkey.from_string(self.wallet.pubkey))

    def record(self, fill: Fill) -> dict:
        rec = self.rpc.landed.get(fill.signature or "")
        return {"fee": rec.fee, "units": rec.units, "err": rec.err, "logs": rec.logs} if rec else {}


def show(what: str, fill: Fill, rec: dict) -> None:
    if fill.success:
        print(f"  {what}: OK  {fill.sol_amount:.6f} SOL for {fill.token_amount:,.0f} tokens  fee {fill.fees_sol:.6f} "
              f"(record: {rec.get('fee', 0)} lamports, {rec.get('units', 0):,} CU)  sig {str(fill.signature)[:12]}")
    else:
        print(f"  {what}: FAILED  {fill.error}")
        for line in (rec.get("logs") or [])[-12:]:
            print("      " + line)


def curve_state(data: bytes) -> dict:
    vt, vs, rt, rs, supply = struct.unpack("<QQQQQ", data[8:48])
    return {"vT": vt, "vS": vs, "rT": rt, "rS": rs, "complete": bool(data[48])}


async def read_curve(bench: Bench, mint: str) -> dict | None:
    res = await bench.up.call("getAccountInfo", [pump_bonding_curve(mint), {"encoding": "base64",
                                                                           "commitment": "processed"}])
    v = (res or {}).get("value")
    return curve_state(base64.b64decode(v["data"][0])) if v else None


def mcap_sol(st: dict) -> float:
    # lamports per raw unit x 1e15 raw units (1e9 tokens, 6 decimals) / 1e9 lamports a SOL
    return st["vS"] / st["vT"] * 1e6 if st["vT"] else 0.0


async def round_trip(bench: Bench, mint: str, stage: Stage, label: str) -> dict:
    """Buy, then sell everything at once on the frozen fork, then close the token account."""
    rpc = bench.rpc
    start = await bench.sol()
    t = time.time()
    buy = await bench.ex.buy(bench.buy_req(mint, stage))
    t_buy = time.time() - t
    show("buy ", buy, bench.record(buy))
    if not buy.success:
        return {"ok": False, "why": buy.error}
    after_buy = await bench.sol()
    rpc.frozen = True
    t = time.time()
    # the price the buy just paid is our price for the sale, as the engine's last read would be
    sale = await bench.ex.sell(bench.sale_req(mint, buy.token_amount, stage, ref_usd=buy.price_usd))
    t_sale = time.time() - t
    rpc.frozen = False
    show("sale", sale, bench.record(sale))
    after_sale = await bench.sol()
    raw, _ = await rpc.get_token_balance(bench.wallet.pubkey, mint)
    closed = await bench.ex.close_token_accounts([mint])
    end = await bench.sol()
    out = {"ok": sale.success, "mint": mint, "label": label, "spent": (start - after_buy) / 1e9,
           "got": (after_sale - after_buy) / 1e9, "net": (end - start) / 1e9, "left_tokens": raw, "closed": closed,
           "buy_fill": buy, "sale_fill": sale, "t_buy": t_buy, "t_sale": t_sale}
    model = bench.costs.round_trip(bench.size, stage, None if stage == Stage.CURVE else 2 * 85 * SOL_USD, SOL_USD,
                                   300 * SOL_USD, "pumpswap" if stage == Stage.MIGRATED else "pumpfun", 1.0,
                                   bench.cfg.strategies.boost.priority_fee_sol)
    print(f"  wallet: -{out['spent']:.6f} SOL at the buy (stake {bench.size} + fee + new accounts' rent), "
          f"+{out['got']:.6f} at the sale; after closing {closed} account(s): {out['net']:+.6f} SOL "
          f"= {100 * out['net'] / bench.size:+.2f}% of the stake; tokens left {raw}")
    print(f"  the bot's book: buy {buy.sol_amount:.6f} SOL, sale {sale.sol_amount:.6f} SOL -> "
          f"{100 * (sale.sol_amount - buy.sol_amount) / bench.size:+.2f}%, fees {buy.fees_sol + sale.fees_sol:.6f}")
    print(f"  cost model (memebot/risk/costs.py) for this round trip: {model.total_pct:.2f}% (venue {model.venue_pct:.2f}, "
          f"fixed {model.fixed_pct:.2f}, impact {model.impact_pct:.2f}, slippage {model.slippage_pct:.2f})")
    print(f"  time: buy {t_buy:.1f} s, sale {t_sale:.1f} s (Jupiter keyless + public RPC reads; the fork lands at once)")
    return out


async def pick_curve(bench: Bench, lo: float = 0.0, hi: float = 0.97) -> dict | None:
    try:
        rows = await bench.pf.recently_traded(limit=100)
    except Exception as exc:   # pump.fun's shared rate limit (429, a 60 s ban): wait and look again
        log.warning("pump.fun list failed: %s", exc)
        await asyncio.sleep(30)
        return None
    # the bot's own scanner tests (memebot/strategy/boost.py): SOL-quoted (pump.fun lists SOL as the System program
    # id), the standard curve, not Mayhem (boost_mode only says "NONE" until graduation: no filter there)
    rows = [r for r in rows if not r.get("complete") and sol_quoted(r) and standard_curve(r)
            and not (r.get("mayhem_state") or r.get("is_mayhem_mode"))
            and lo * GRAD_MCAP_SOL <= (r.get("market_cap") or 0) <= hi * GRAD_MCAP_SOL]
    rows.sort(key=lambda r: -(r.get("market_cap") or 0))
    return rows[0] if rows else None


async def cmd_curve(a) -> None:
    bench = Bench(a.size)
    try:
        c = await pick_curve(bench)
        if c is None:
            print("no curve coin found")
            return
        print(f"curve round trip: {c['symbol']} {c['mint']} at {c['market_cap'] / GRAD_MCAP_SOL:.0%} of graduation")
        await round_trip(bench, c["mint"], Stage.CURVE, "curve")
        print(f"  simulations: {[(s['err'], s['units']) for s in bench.rpc.sim_log]}")
    finally:
        await bench.close()


async def cmd_pool(a) -> None:
    bench = Bench(a.size)
    try:
        if a.mint:
            c = {"mint": a.mint, "symbol": a.mint[:6], "pool_address": "canonical", "market_cap": 0}
        else:
            rows = await bench.pf.recently_traded(limit=50, graduated=True)
            rows = [r for r in rows if sol_quoted(r) and r.get("pool_address")]
            if not rows:
                print("no graduated coin found")
                return
            c = rows[0]
        print(f"pool round trip: {c['symbol']} {c['mint']} (pool {c['pool_address']}, market cap "
              f"{c.get('market_cap', 0):.0f} SOL)")
        await round_trip(bench, c["mint"], Stage.MIGRATED, "pool")
        print(f"  simulations: {[(s['err'], s['units']) for s in bench.rpc.sim_log]}")
    finally:
        await bench.close()


async def lifecycle_one(bench: Bench, max_wait_s: float, seen: set) -> dict | None:
    """One BOOST trade, live on the fork: buy at 85-97%, hold through graduation, sell into the buyback."""
    deadline = time.time() + max_wait_s
    coin = None
    while time.time() < deadline and coin is None:
        c = await pick_curve(bench, 0.85, 0.97)
        if c and c["mint"] not in seen:
            st = await read_curve(bench, c["mint"])
            if st and not st["complete"] and 0.85 <= mcap_sol(st) / GRAD_MCAP_SOL <= 0.97:
                coin = c
        if coin is None:
            await asyncio.sleep(8)
    if coin is None:
        return None
    mint = coin["mint"]
    seen.add(mint)
    st = await read_curve(bench, mint)
    print(f"\n{time.strftime('%H:%M:%S', time.gmtime())} BUY {coin['symbol']} {mint} at "
          f"{mcap_sol(st) / GRAD_MCAP_SOL:.1%} of graduation")
    start = await bench.sol()
    buy = await bench.ex.buy(bench.buy_req(mint, Stage.CURVE))
    show("buy ", buy, bench.record(buy))
    if not buy.success:
        return {"mint": mint, "symbol": coin["symbol"], "ok": False, "stage": "buy", "why": buy.error}
    entry_price = buy.sol_amount / buy.token_amount
    # hold: graduation within 120 min, else the curve time stop sells it
    t_buy = time.time()
    g = None
    while time.time() - t_buy < 120 * 60:
        st = await read_curve(bench, mint)
        if st and st["complete"]:
            g = time.time()
            break
        await asyncio.sleep(2)
    if g is None:
        print("  not graduated in 120 min: the time stop sells it on the curve")
        sale = await bench.ex.sell(bench.sale_req(mint, buy.token_amount, Stage.CURVE))
        show("sale", sale, bench.record(sale))
        when = "time stop"
    else:
        print(f"  graduated {g - t_buy:.0f} s after the buy (seen within ~2 s)")
        # the hybrid: at g+30, a price under 1.1x the graduation price sells; else hold to the agent-timed sale
        await asyncio.sleep(max(0.0, g + 30 - time.time()))
        level = await pool_level(bench, mint)
        when = None
        if level is not None and level < 1.1:
            when = f"hybrid g+30 ({level:.2f}x)"
        else:
            await asyncio.sleep(max(0.0, g + 294 - time.time()))
            supply0 = await mint_supply(bench, mint)
            while time.time() < g + 306:
                await asyncio.sleep(2)
                s = await mint_supply(bench, mint)
                if supply0 is not None and s is not None and s < supply0:
                    when = f"agent's buy at g+{time.time() - g:.0f}"
                    break
                supply0 = s
            when = when or "g+306 deadline"
        sale = None
        for k in range(4):   # the engine retries a failed BOOST sale every 10 s
            sale = await bench.ex.sell(bench.sale_req(mint, buy.token_amount, Stage.MIGRATED))
            show(f"sale ({when}{', retry ' + str(k) if k else ''})", sale, bench.record(sale))
            if sale.success:
                break
            await asyncio.sleep(10)
    closed = await bench.ex.close_token_accounts([mint])
    end = await bench.sol()
    net = (end - start) / 1e9
    exit_price = sale.sol_amount / sale.token_amount if sale and sale.success and sale.token_amount else None
    print(f"  wallet {net:+.6f} SOL = {100 * net / bench.size:+.2f}% of the stake after closing {closed} account(s); "
          f"book {100 * ((sale.sol_amount if sale and sale.success else 0) - buy.sol_amount) / bench.size:+.2f}%"
          + (f"; sale price {exit_price / entry_price:.3f}x the buy" if exit_price else ""))
    return {"mint": mint, "symbol": coin["symbol"], "ok": bool(sale and sale.success), "net_pct": 100 * net / bench.size,
            "when": when, "graduated": g is not None}


async def pool_level(bench: Bench, mint: str) -> float | None:
    """The pool price over the nominal graduation price, as the hybrid reads it (memebot/data/pool_price.py)."""
    from memebot.data.pool_price import PoolPriceWatcher, canonical_pool
    try:
        res = await PoolPriceWatcher(bench.up).prices([(mint, canonical_pool(mint))])
        p = res.get(mint)
        return p.price_sol * 1e9 / GRAD_MCAP_SOL if p else None
    except Exception as exc:
        log.warning("pool price failed: %s", exc)
        return None


async def mint_supply(bench: Bench, mint: str) -> int | None:
    res = await bench.up.call("getAccountInfo", [mint, {"encoding": "base64", "commitment": "processed"}])
    v = (res or {}).get("value")
    return int.from_bytes(base64.b64decode(v["data"][0])[36:44], "little") if v else None


async def cmd_lifecycle(a) -> None:
    bench = Bench(a.size, sol=5.0)
    out, seen = [], set()
    try:
        for i in range(a.n):
            r = await lifecycle_one(bench, a.max_wait_min * 60, seen)
            if r is None:
                print("no coin reached 85-97% in time")
                break
            out.append(r)
    finally:
        await bench.close()
    print("\n== lifecycle summary")
    for r in out:
        print(f"  {r['symbol']:<12} {'OK ' if r['ok'] else 'FAIL'} {r.get('when') or r.get('stage')}: "
              f"{r.get('net_pct', 0):+.2f}% of the stake" + (f"  ({r['why']})" if r.get("why") else ""))


def main() -> None:
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("curve", "pool", "lifecycle"):
        s = sub.add_parser(name)
        s.add_argument("--size", type=float, default=0.05)
        if name == "pool":
            s.add_argument("--mint", help="a graduated coin (default: pump.fun's most recently traded)")
        if name == "lifecycle":
            s.add_argument("--n", type=int, default=3)
            s.add_argument("--max-wait-min", type=float, default=120.0)
    a = ap.parse_args()
    asyncio.run({"curve": cmd_curve, "pool": cmd_pool, "lifecycle": cmd_lifecycle}[a.cmd](a))


if __name__ == "__main__":
    main()
