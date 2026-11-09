"""The real-money path, dry-run on today's chain (research/LIVE_DRYRUN_NOV08.md): the bot's own LiveExecutor builds a
BOOST buy and a BOOST sale for current coins (curves at 85-97% of graduation, PumpSwap pools in their first minutes),
checks them as it would before real money (route guard, price floor, simulateTransaction with sigVerify off and
replaceRecentBlockhash on) and then STOPS where it would send. Nothing is signed with a funded key, nothing is sent.

Two passes a coin:
  watch     the whole code path (LiveExecutor._buy / _sell -> _build_trade -> assemble + check_route -> the price floor
            -> _check_built's simulation -> compute_limit) as a wallet that really holds SOL (a recent trader on the
            curve) or the coin (a recent buyer): the node simulates the unsigned transaction as if that wallet signed
            it. The send is replaced by a record. A pass "reaches the send" when the executor's only complaint is
            that record.
  throwaway a buy built for a fresh, empty keypair, signed with it (Wallet.sign_message) and simulated with
            signatures verified: the signing code must produce a valid signature, and the only failure must be the
            empty wallet's (no SOL), never a layout or program error.

Coins come from the chain alone (pump.fun's web APIs are blocked from here): the bot's CurveFeed websocket for the
curves, the boost authority's latest buys for the pools. Mechanism data only: no outcome of any coin is computed.

  python research/live_dryrun.py [--listen 240] [--curves 5] [--pools 5] [--size 0.05] [--out FILE.json]
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import logging
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from solders.keypair import Keypair  # noqa: E402
from solders.pubkey import Pubkey  # noqa: E402
from solders.signature import Signature  # noqa: E402
from solders.transaction import VersionedTransaction  # noqa: E402

from memebot.config import Config  # noqa: E402
from memebot.constants import LAMPORTS_PER_SOL, PUMP_GRADUATION_MCAP_SOL, PUMP_TOTAL_SUPPLY_TOKENS, SOL_MINT  # noqa: E402
from memebot.data.chain_takers import boost_coins, holder_from_tx, payer_sol  # noqa: E402
from memebot.data.curve_feed import CurveFeed, subscribe_request  # noqa: E402
from memebot.data.jupiter import Jupiter  # noqa: E402
from memebot.data.pool_price import PoolPriceWatcher, bonding_curve_address, canonical_pool  # noqa: E402
from memebot.data.pumpswap_config import read_config, read_program_slots  # noqa: E402
from memebot.data.solana_rpc import SolanaRpc  # noqa: E402
from memebot.execution.live import LiveExecutor  # noqa: E402
from memebot.execution.route_build import assemble  # noqa: E402
from memebot.execution.wallet import Wallet, WalletError  # noqa: E402
from memebot.models import Fill, OrderRequest, Side, Stage  # noqa: E402
from memebot.strategy.buyback_watch import boost_vault  # noqa: E402
from memebot.utils.http import ApiError  # noqa: E402

log = logging.getLogger("dryrun")
PUBLIC_RPC = "https://api.mainnet-beta.solana.com"
RPC_RATE = 0.3                 # the public RPC, shared with other agents
SOL_USD = 150.0                # only for the executor's USD fields; every check is a ratio
NOT_SENT = "dry run: not sent"
MIN_BUYER_SOL = 0.07           # the executor wants the stake + 0.01; a little more for the fee and rent
MAX_HELD_ACCOUNTS = 15         # a taker holding more coins makes the simulation watch too many accounts


class PatientRpc(SolanaRpc):
    """The public RPC asks for 10 s pauses; a one-off check waits instead of failing. Every simulation's answer is
    kept (the executor reads it and moves on; the report wants its logs and units)."""

    def __init__(self, url: str, rate: float) -> None:
        super().__init__(url, rate, timeout_s=20.0)
        self.sims: list[dict] = []
        self.calls = 0

    async def call(self, method, params=None):
        for attempt in range(5):
            try:
                self.calls += 1
                return await super().call(method, params)
            except ApiError as exc:
                if exc.status != 429 or attempt == 4:
                    raise
                await asyncio.sleep(11 * (attempt + 1))

    async def simulate_transaction(self, tx_b64, watch=None):
        res = await super().simulate_transaction(tx_b64, watch)
        self.sims.append((res or {}).get("value") or {})
        return res


class WatchWallet(Wallet):
    """A wallet with an address and no key: the node simulates as if it signed (sigVerify off). It can't sign."""

    def __init__(self, pubkey: str) -> None:
        self._pub = pubkey

    @property
    def pubkey(self) -> str:
        return self._pub

    def sign_message(self, msg) -> bytes:
        signers = list(msg.account_keys)[:msg.header.num_required_signatures]
        if signers != [Pubkey.from_string(self._pub)]:
            raise WalletError("transaction must be signed by our wallet alone; refusing to sign")
        return bytes(VersionedTransaction.populate(msg, [Signature.default()] * len(signers)))

    def sign_tx_bytes(self, raw: bytes) -> bytes:
        raise WalletError("a watch-only wallet signs nothing")


class DryRunExecutor(LiveExecutor):
    """The bot's live executor with the send replaced by a record: everything before it runs as in a real trade."""

    def __init__(self, *a, **kw) -> None:
        super().__init__(*a, **kw)
        self.reached_send: list[dict] = []

    async def _send_and_measure(self, req, signed, sol_before, tok_before, decimals, last_valid_block_height=None,
                                spend_lamports=None, fee_sol=None, quoted_at=None):
        tx = VersionedTransaction.from_bytes(signed)
        self.reached_send.append({"side": req.side.value, "mint": req.mint, "bytes": len(signed),
                                  "last_valid_block_height": last_valid_block_height, "fee_sol": fee_sol,
                                  "signers": tx.message.header.num_required_signatures})
        return Fill(False, req.side, req.mint, error=NOT_SENT)


def invoked(logs: list[str] | None) -> tuple[list[str], list[str]]:
    """(programs invoked, in order of first call; the instruction names the programs logged), from simulation logs."""
    progs: list[str] = []
    names: list[str] = []
    for line in logs or []:
        if line.startswith("Program ") and " invoke [" in line:
            p = line.split()[1]
            if p not in progs:
                progs.append(p)
        elif line.startswith("Program log: Instruction: "):
            n = line[len("Program log: Instruction: "):].strip()
            if n not in names:
                names.append(n)
    return progs, names


class DryRun:
    def __init__(self, size: float, out: Path) -> None:
        self.cfg = Config()
        self.size = size
        self.rpc = PatientRpc(PUBLIC_RPC, RPC_RATE)
        self.jup = Jupiter(self.cfg.api.jupiter_base_url, 0.5)
        self.watcher = PoolPriceWatcher(self.rpc)
        self.out = out
        self.results: dict = {"started_utc": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime()), "size_sol": size,
                              "programs": None, "global_config": None, "coins": [], "trades": []}

    async def close(self) -> None:
        await self.jup.close()
        await self.rpc.close()

    def save(self) -> None:
        self.results["rpc_calls"] = self.rpc.calls
        self.out.write_text(json.dumps(self.results, indent=1, default=str))

    # ---- the programs --------------------------------------------------------------------------------------------
    async def programs(self) -> None:
        self.results["programs"] = await read_program_slots(self.rpc)
        self.results["global_config"] = await read_config(self.rpc)
        print("programs' last deploy slots:", self.results["programs"])
        print("PumpSwap global config:", self.results["global_config"])

    # ---- coins ---------------------------------------------------------------------------------------------------
    def feed(self) -> CurveFeed:
        return CurveFeed("wss://" + PUBLIC_RPC[len("https://"):], rpc=self.rpc, entry_frac=0.60)

    async def listen(self, feed: CurveFeed, stop: asyncio.Event) -> None:
        """The bot's own on-chain finder, kept open until `stop`: curves written to between ~25% and 100%."""
        import websockets

        from memebot.data.pumpportal import tls_context

        while not stop.is_set():
            try:
                async with websockets.connect(feed.url, ping_interval=20, ping_timeout=20, max_size=2**22,
                                              ssl=tls_context()) as ws:
                    for i, zone in enumerate((1, 0), 1):
                        await ws.send(json.dumps(subscribe_request(i, zone)))
                    while not stop.is_set():
                        feed.on_message(await asyncio.wait_for(ws.recv(), 30))
            except asyncio.CancelledError:
                raise
            except Exception as exc:   # the public RPC drops websockets routinely; reconnect
                log.info("feed: %s", str(exc)[:120])
                await asyncio.sleep(2)

    async def next_curve_coin(self, feed: CurveFeed, seen: set[str], deadline: float) -> dict | None:
        """The next standard SOL curve (not Mayhem) written to at 85-97% of graduation within the last 20 s, with its
        mint (the feed's own lookup), or None at the deadline. Coins cross the band in seconds to minutes, so a
        candidate is used the moment it is seen, not collected."""
        while time.time() < deadline:
            now = time.time()
            hot = [st for st in feed.curves.values() if not st.complete and not st.mayhem and st.curve not in seen
                   and 0.85 <= st.frac <= 0.97 and now - st.updated_at < 20]
            hot.sort(key=lambda st: -st.updated_at)
            for st in hot:
                seen.add(st.curve)
                mint = await feed._mint_of(st.curve)
                if mint:
                    return {"mint": mint, "curve": st.curve, "frac_seen": round(st.frac, 3), "venue": "curve",
                            "writes_seen": st.writes}
            await asyncio.sleep(3)
        return None

    async def pool_coins(self, n: int) -> list[dict]:
        """Up to n coins the boost authority bought in its latest transactions: pools in their first minutes."""
        return [{**c, "venue": "pool"} for c in await boost_coins(self.rpc, n, limit=60)]

    async def layouts(self, coin: dict) -> dict:
        """Sizes and owners of the coin's curve, pool, vault and mint accounts (what the decoders assume)."""
        mint = coin["mint"]
        pool = canonical_pool(mint)
        addrs = [bonding_curve_address(mint), pool, boost_vault(pool), mint]
        res = await self.rpc.call("getMultipleAccounts", [addrs, {"encoding": "base64"}])
        out = {}
        for name, acc in zip(("curve", "pool", "boost_vault", "mint"), (res or {}).get("value") or []):
            if acc:
                raw = base64.b64decode(acc["data"][0])
                out[name] = {"len": len(raw), "owner": acc["owner"], "lamports": acc["lamports"]}
                if name == "boost_vault" and len(raw) >= 72:
                    out[name]["wsol_left"] = int.from_bytes(raw[64:72], "little") / LAMPORTS_PER_SOL
            else:
                out[name] = None
        return out

    # ---- takers --------------------------------------------------------------------------------------------------
    async def quiet(self, owner: str, mint: str) -> bool:
        """A wallet whose balances hold still for 3 s: an active bot's would garble the simulation's baseline."""
        a = (await self.rpc.get_balance_sol(owner), await self.rpc.get_token_balance(owner, mint))
        await asyncio.sleep(3)
        return a == (await self.rpc.get_balance_sol(owner), await self.rpc.get_token_balance(owner, mint))

    async def find_takers(self, coin: dict, skip: set[str] = frozenset(), quiet: bool = True
                          ) -> tuple[str | None, tuple[str, int] | None]:
        """From the venue's latest transactions: a plain, quiet wallet with SOL for the buy and one holding this coin
        for the sale (the same wallet when it can be both), none of `skip`. `quiet` False takes an active one too
        (a fresh pool's holders all trade): the footprint check then says whether a failure was the wallet's."""
        address = coin.get("curve") or coin["pool"]
        sigs = await self.rpc.get_signatures(address, limit=12)
        holder, buyer, looked = None, None, 0
        for s in sigs:
            if s.get("err") or looked >= 6 or (holder and buyer):
                continue
            looked += 1
            tx = await self.rpc.get_transaction(s["signature"])
            p = payer_sol(tx)
            if p is None or p[0] in skip or not await self.usable(p[0], coin["mint"], quiet):
                continue
            h = holder_from_tx(tx, coin["mint"])
            if holder is None and h:
                holder = h
            if buyer is None and p[1] >= MIN_BUYER_SOL + self.size:
                buyer = p[0]
        return buyer, holder

    async def usable(self, owner: str, mint: str, quiet: bool = True) -> bool:
        """A quiet wallet with few coins and no wrapped SOL (a route's cleanup unwraps the whole wSOL account to the
        wallet, which the guard reads as the order taking more than it may: a finding, not the bot's own case)."""
        accounts = await self.rpc.get_token_accounts(owner)
        held = [a for a in accounts if a.amount > 0]
        if len(held) > MAX_HELD_ACCOUNTS or any(a.mint == SOL_MINT for a in held):
            return False
        return (await self.quiet(owner, mint)) if quiet else True

    async def footprint(self, owner: str) -> tuple:
        """The wallet's SOL and every token balance: the simulation's baseline, read before and after an order."""
        accounts = await self.rpc.get_token_accounts(owner)
        return (round(await self.rpc.get_balance_sol(owner), 9), tuple(sorted((a.address, a.amount) for a in accounts)))

    # ---- the trades ----------------------------------------------------------------------------------------------
    def orders(self, coin: dict, price_sol: float | None, tokens: float) -> tuple[OrderRequest, OrderRequest]:
        """A BOOST buy and the sale the engine would send for it (memebot/engine.py): the strategy's slippages and
        fee, the stage, our own on-chain price as the floor's reference."""
        b, exe = self.cfg.strategies.boost, self.cfg.execution
        stage = Stage.CURVE if coin["venue"] == "curve" else Stage.MIGRATED
        ref = price_sol * SOL_USD if price_sol else None
        dex = "pumpfun" if stage == Stage.CURVE else "pumpswap"
        buy = OrderRequest(mint=coin["mint"], side=Side.BUY, stage=stage, sol_amount=self.size,
                           slippage_bps=b.buy_slippage_bps, sol_price_usd=SOL_USD, decimals=6,
                           priority_fee_sol=b.priority_fee_sol, reference_price_usd=ref, dex_id=dex,
                           reason="dry run", strategy="boost")
        slip = b.sell_slippage_bps if stage == Stage.MIGRATED else exe.curve_slippage_bps
        sale = OrderRequest(mint=coin["mint"], side=Side.SELL, stage=stage, token_amount=tokens, slippage_bps=slip,
                            sol_price_usd=SOL_USD, decimals=6, reference_price_usd=ref, dex_id=dex,
                            reason="dry run", strategy="boost")
        return buy, sale

    async def price(self, coin: dict) -> tuple[float | None, dict]:
        """Our own on-chain price (the engine's reference for the executor's floor) and what the read showed."""
        if coin["venue"] == "curve":
            cp = (await self.watcher.curve_prices([coin["mint"]])).get(coin["mint"])
            if cp is None:
                return None, {"curve": "unreadable or not standard"}
            frac = cp.price_sol * PUMP_TOTAL_SUPPLY_TOKENS / PUMP_GRADUATION_MCAP_SOL
            return (cp.price_sol if not cp.complete else None), {"complete": cp.complete, "frac": round(frac, 3),
                                                                 "mayhem": cp.mayhem}
        pp = (await self.watcher.prices([(coin["mint"], coin["pool"])])).get(coin["mint"])
        if pp is None:
            return None, {"pool": "no price (not discovered yet)"}
        return pp.price_sol, {"boost_sol": round(pp.boost_sol, 4), "virtual_quote_sol": round(pp.virtual_quote_sol, 4),
                              "kept_fees_sol": round(pp.kept_fees_sol, 5), "quote_sol": round(pp.quote_sol, 3)}

    async def run_order(self, taker: str, req: OrderRequest) -> dict:
        ex = DryRunExecutor(self.cfg.execution, WatchWallet(taker), self.rpc, self.jup, None)
        n_sims = len(self.rpc.sims)
        before = await self.footprint(taker)
        t0 = time.monotonic()
        fill = await (ex.buy(req) if req.side == Side.BUY else ex.sell(req))
        took = time.monotonic() - t0
        moved = fill.error != NOT_SENT and (await self.footprint(taker)) != before
        sim = self.rpc.sims[n_sims] if len(self.rpc.sims) > n_sims else None
        att = req.attempt
        rec = {"side": req.side.value, "taker": taker, "reached_send": fill.error == NOT_SENT,
               "error": None if fill.error == NOT_SENT else fill.error, "seconds": round(took, 1),
               "slippage_bps": req.slippage_bps, "taker_moved": moved}
        if sim is not None:
            progs, names = invoked(sim.get("logs"))
            rec.update({"sim_err": sim.get("err"), "units": sim.get("unitsConsumed"), "programs": progs,
                        "instructions": names})
            if sim.get("err"):
                rec["sim_log_tail"] = [x for x in sim.get("logs") or [] if "rror" in x or "failed" in x][-3:]
        if att is not None:   # the order's attempt record (execution/attempts.py): what the executor noted
            for k in ("quoted_out", "min_out", "floor_out", "expected_out", "sim_units", "compute_units",
                      "priority_fee_sol", "in_raw", "sim_result", "builds"):
                rec[k] = getattr(att, k, None)
            rec["price_impact_pct"] = att.extra.get("price_impact_pct")
        if ex.reached_send:
            rec["built"] = ex.reached_send[-1]
        return rec

    async def throwaway(self, coin: dict, req: OrderRequest) -> dict:
        """A buy built and SIGNED for a fresh empty keypair, simulated with signatures verified (the route's own
        blockhash, so not replaced): the signature must pass; the one failure allowed is the empty wallet's."""
        kp = Keypair()
        me = str(kp.pubkey())
        wallet = Wallet(kp)
        rec = {"side": "buy", "taker": "throwaway " + me[:8]}
        try:
            build = await self.jup.build(SOL_MINT, coin["mint"], int(self.size * LAMPORTS_PER_SOL), taker=me,
                                         slippage_bps=req.slippage_bps)
            swap = assemble(build, me, self.cfg.execution.build_compute_units, req.priority_fee_sol or 0.0001,
                            mints=(SOL_MINT, coin["mint"]), max_in=int(self.size * LAMPORTS_PER_SOL))
            signed = wallet.sign_message(swap.message)
            b64 = base64.b64encode(signed).decode()
            res = await self.rpc.call("simulateTransaction", [b64, {"encoding": "base64", "sigVerify": True,
                                                                    "replaceRecentBlockhash": False}])
            value = (res or {}).get("value") or {}
            progs, names = invoked(value.get("logs"))
            rec.update({"route": swap.route, "sim_err": value.get("err"), "units": value.get("unitsConsumed"),
                        "programs": progs, "instructions": names,
                        "sim_log_tail": [x for x in value.get("logs") or [] if "rror" in x or "failed" in x
                                         or "insufficient" in x.lower()][-3:]})
            # the control: the same transaction with one byte of its signature flipped must be refused as a bad
            # signature, which shows the node did verify the real one above
            bad = bytearray(signed)
            bad[5] ^= 0xFF
            try:
                res = await self.rpc.call("simulateTransaction", [base64.b64encode(bytes(bad)).decode(),
                                                                  {"encoding": "base64", "sigVerify": True,
                                                                   "replaceRecentBlockhash": False}])
                rec["bad_signature_control"] = ((res or {}).get("value") or {}).get("err")
            except ApiError as exc:
                rec["bad_signature_control"] = f"refused: {exc}"[:160]
        except Exception as exc:
            rec["error"] = f"{type(exc).__name__}: {exc}"[:300]
        return rec

    async def coin_round(self, coin: dict, with_throwaway: bool) -> None:
        mint = coin["mint"]
        print(f"\n== {coin['venue']} {mint}")
        coin["layouts"] = await self.layouts(coin)
        print("  accounts:", {k: (v["len"] if v else None) for k, v in coin["layouts"].items()},
              "vault left", (coin["layouts"].get("boost_vault") or {}).get("wsol_left"))
        price_sol, read = await self.price(coin)
        coin["read"] = read
        print("  on-chain read:", read)
        if coin["venue"] == "curve" and (read.get("complete") or not (0.80 <= (read.get("frac") or 0) <= 0.99)):
            coin["skipped"] = "no longer at 80-99% of graduation"
            print("  skipped:", coin["skipped"])
            return
        buy, sale = self.orders(coin, price_sol, 0.0)
        skip: set[str] = set()
        quoted = 0
        for side, req in (("BUY ", buy), ("SALE", sale)):
            for attempt in range(2):
                buyer, holder = await self.find_takers(coin, skip)
                taker = buyer if side == "BUY " else (holder and holder[0])
                if taker is None and side == "SALE":   # a fresh pool's holders all trade: take an active one
                    buyer, holder = await self.find_takers(coin, skip, quiet=False)
                    taker = holder and holder[0]
                if taker is None:
                    print(f"  {side}: no wallet found to simulate as")
                    break
                if side == "SALE":   # it sells what the buy would have got (the bot sells what it bought)
                    req.token_amount = min(holder[1], quoted or holder[1]) / 1e6
                # our reference price as the engine has it: its latest read, not one from minutes ago (the taker
                # search is slow on the public RPC, and a fresh pool moves)
                price_now, _ = await self.price(coin)
                req.reference_price_usd = price_now * SOL_USD if price_now else None
                rec = await self.run_order(taker, req)
                rec.update(mint=mint, venue=coin["venue"], attempt=attempt + 1)
                self.results["trades"].append(rec)
                print(f"  {side}:", "reached the send" if rec["reached_send"] else rec["error"], "| units",
                      rec.get("units"), "| impact", rec.get("price_impact_pct"), "| ix", rec.get("instructions"),
                      "| taker moved" if rec["taker_moved"] else "")
                if side == "BUY " and rec.get("quoted_out"):
                    quoted = rec["quoted_out"]
                if rec["reached_send"] or not rec["taker_moved"]:
                    break
                skip.add(taker)   # the wallet traded while the order ran: its baseline was stale, not the path
        if with_throwaway:
            rec = await self.throwaway(coin, buy)
            rec["mint"], rec["venue"] = mint, coin["venue"]
            self.results["trades"].append(rec)
            print("  THROWAWAY buy (signed, sigVerify on):", rec.get("sim_err") or rec.get("error"),
                  "| tail", rec.get("sim_log_tail"))
        self.save()


async def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--curve-wait", type=float, default=900.0, help="seconds to wait for curves at 85-97%")
    ap.add_argument("--curves", type=int, default=5)
    ap.add_argument("--pools", type=int, default=5)
    ap.add_argument("--size", type=float, default=0.05)
    ap.add_argument("--out", default="research/live_dryrun_nov08.json")
    a = ap.parse_args()
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    dr = DryRun(a.size, Path(a.out))
    feed, stop = dr.feed(), asyncio.Event()
    listener = asyncio.create_task(dr.listen(feed, stop))
    try:
        await dr.programs()
        pools = await dr.pool_coins(a.pools)
        print(f"pools from the boost authority's latest buys: {len(pools)}")
        dr.results["coins"] = pools
        for i, coin in enumerate(pools):
            await dr.coin_round(coin, with_throwaway=(i == 0))
        deadline, seen, n = time.time() + a.curve_wait, set(), 0
        while n < a.curves and (coin := await dr.next_curve_coin(feed, seen, deadline)):
            dr.results["coins"].append(coin)
            await dr.coin_round(coin, with_throwaway=(n == 0))
            n += 1
        print(f"feed: {feed.stats.writes} writes, {len(feed.curves)} curves seen; {n} taken at 85-97%")
        dr.results["feed"] = {"writes": feed.stats.writes, "curves": len(feed.curves), "taken": n}
        dr.save()
        trades = dr.results["trades"]
        watch = [t for t in trades if not str(t.get("taker", "")).startswith("throwaway")]
        ok = sum(1 for t in watch if t.get("reached_send"))
        print(f"\n== {ok} of {len(watch)} watch passes reached the send; {dr.rpc.calls} RPC calls; "
              f"programs {dr.results['programs']}")
        for t in watch:
            if not t.get("reached_send"):
                print(f"  {t['venue']} {t['side']} {t['mint'][:8]}: {t.get('error')}"
                      + (" (the taker moved)" if t.get("taker_moved") else ""))
    finally:
        stop.set()
        listener.cancel()
        await dr.close()


if __name__ == "__main__":
    asyncio.run(main())
