"""Direct pump.fun trades against live state, simulated only (research/COSTS_CUT_NOV08.md).

Builds the curve buy and the PumpSwap sale from memebot.execution.pump_direct, simulates them on the public RPC with
sigVerify off as a real funded wallet that is NOT ours (nothing is signed, nothing is sent, no key is involved), and
compares them with Jupiter's /build route for the same trade: compute units, accounts, transaction size, and the
latency of each step. Mechanism only: no BOOST-rule outcome is computed.

  python research/direct_swap_probe.py curve <mint> --payer <wallet with SOL> [--sol 0.05] [--jupiter] [--buy]
  python research/direct_swap_probe.py pool <mint> --payer <holder[,holder...]|auto> [--tokens all|<raw>] [--jupiter]
                                       [--close]
  --save-fixture <path>: also write the accounts read and the built messages (for tests).

Public RPC at --gap seconds between calls (default 3.4: under 0.3 a second). Jupiter keyless, one call a trade.
"""

from __future__ import annotations

import argparse
import base64
import json
import sys
import time
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from memebot.constants import LAMPORTS_PER_SOL, SOL_MINT
from memebot.data.pool_price import bonding_curve_address, canonical_pool
from memebot.data.solana_rpc import derive_ata
from memebot.execution import pump_direct as pd
from memebot.execution.route_build import assemble

PUBLIC_RPC = "https://api.mainnet-beta.solana.com"
JUP_BUILD = "https://api.jup.ag/swap/v2/build"
COMPUTE_UNITS, PRIORITY_FEE_SOL, SLIPPAGE_BPS = 300_000, 0.0001, 1000
RECIPIENT: int | str = -1   # set from --recipient


class Rpc:
    def __init__(self, url: str, gap_s: float) -> None:
        self.c, self.url, self.gap_s, self.last = httpx.Client(timeout=30), url, gap_s, 0.0
        self.timings: list[tuple[str, float]] = []

    def call(self, method: str, params: list | None = None, tries: int = 5):
        err = None
        for k in range(tries):
            wait = self.last + self.gap_s - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            self.last = time.monotonic()
            t0 = time.perf_counter()
            try:
                r = self.c.post(self.url, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or []})
                self.timings.append((method, time.perf_counter() - t0))
                if r.status_code == 429:
                    err = "http 429"
                    time.sleep(5.0 * (k + 1))
                    continue
                body = r.json()
            except (httpx.HTTPError, ValueError) as exc:
                err = type(exc).__name__
                time.sleep(2.0 * (k + 1))
                continue
            if "error" not in body:
                return body.get("result")
            err = body["error"]
            if isinstance(err, dict) and err.get("code") not in (429, -32005, -32007, -32009, -32014, -32016):
                raise RuntimeError(f"{method}: {err}")
            time.sleep(5.0 * (k + 1))
        raise RuntimeError(f"{method}: gave up ({err})")

    def accounts(self, addresses: list[str]) -> list[dict | None]:
        res = self.call("getMultipleAccounts", [addresses, {"encoding": "base64"}])
        return (res or {}).get("value") or [None] * len(addresses)

    def simulate(self, tx_b64: str, watch: list[str]) -> dict:
        opts = {"encoding": "base64", "sigVerify": False, "replaceRecentBlockhash": True,
                "accounts": {"encoding": "base64", "addresses": watch}}
        return (self.call("simulateTransaction", [tx_b64, opts]) or {}).get("value") or {}


def raw(acc: dict | None) -> bytes:
    data = (acc or {}).get("data")
    return base64.b64decode(data[0]) if isinstance(data, list) and data else b""


def token_amount(acc: dict | None) -> int | None:
    r = raw(acc)
    return int.from_bytes(r[64:72], "little") if len(r) >= 72 else None


def report(name: str, sim: dict, payer_before: int, tok_before: int | None, size: int, n_keys: int) -> dict:
    accs = sim.get("accounts") or []
    after = accs[0] if accs else None
    tok_after = token_amount(accs[1]) if len(accs) > 1 else None
    d_sol = ((after or {}).get("lamports") or payer_before) - payer_before
    d_tok = (tok_after or 0) - (tok_before or 0) if tok_after is not None else None
    err = sim.get("err")
    logs = sim.get("logs") or []
    tail = [ln for ln in logs if "Error" in ln or "failed" in ln or "insufficient" in ln.lower()][-4:]
    out = {"name": name, "err": err, "cu": sim.get("unitsConsumed"), "size_bytes": size, "accounts": n_keys,
           "sol_change": d_sol / LAMPORTS_PER_SOL, "token_change_raw": d_tok, "log_tail": tail}
    verdict = "OK" if not err else "FAIL " + json.dumps(err)[:80]
    tokens = f" | tokens {d_tok:+,}" if d_tok is not None else ""
    print(f"  {name}: {verdict} | CU {out['cu']} | {size} bytes, {n_keys} accounts | wallet "
          f"{d_sol / LAMPORTS_PER_SOL:+.6f} SOL{tokens}")
    for line in tail:
        print("     ", line[:160])
    return out


def jupiter_build(in_mint: str, out_mint: str, amount: int, taker: str) -> tuple[dict, float]:
    params = {"inputMint": in_mint, "outputMint": out_mint, "amount": str(amount), "taker": taker,
              "slippageBps": SLIPPAGE_BPS}
    t0 = time.perf_counter()
    r = httpx.get(JUP_BUILD, params=params, timeout=20)
    dt = time.perf_counter() - t0
    r.raise_for_status()
    return r.json(), dt


def msg_size(b64: str) -> int:
    return len(base64.b64decode(b64))


def n_accounts(msg) -> int:
    return len(msg.account_keys) + sum(len(x.writable_indexes) + len(x.readonly_indexes)
                                       for x in msg.address_table_lookups)


def run_curve(rpc: Rpc, mint: str, payer: str, sol: float, jupiter: bool, exact_sol: bool, track_volume: bool,
              fixture: dict | None) -> list[dict]:
    curve_addr = bonding_curve_address(mint)
    ata2022 = derive_ata(payer, mint, pd.TOKEN_2022_PROGRAM)
    accs = rpc.accounts([pd.PUMP_GLOBAL, mint, curve_addr, payer, ata2022])
    global_raw, mint_acc, curve_raw, payer_acc = raw(accs[0]), accs[1], raw(accs[2]), accs[3]
    token_program = pd.token_program_of((mint_acc or {}).get("owner", ""))
    ata = derive_ata(payer, mint, token_program)
    curve = pd.decode_curve_state(mint, curve_raw)
    recipients = pd.global_fee_recipients(global_raw)
    recipient = recipients[RECIPIENT] if isinstance(RECIPIENT, int) else RECIPIENT
    has_ata = accs[4] is not None and token_program == pd.TOKEN_2022_PROGRAM
    print(f"curve {mint[:8]}: complete={curve.complete} cashback={curve.cashback} virtual "
          f"{curve.virtual_sol / 1e9:.1f} SOL, creator {curve.creator[:8]}, {token_program[:8]} mint; fee recipient "
          f"{recipient[:8]} (of {len(recipients)}); payer holds {(payer_acc or {}).get('lamports', 0) / 1e9:.4f} SOL, "
          f"token account {'exists' if has_ata else 'absent/other program'}")
    if fixture is not None:
        fixture["accounts"] = {pd.PUMP_GLOBAL: base64.b64encode(global_raw).decode(),
                               curve_addr: base64.b64encode(curve_raw).decode(),
                               mint: {"owner": (mint_acc or {}).get("owner")}}
    bh = (rpc.call("getLatestBlockhash", [{"commitment": "confirmed"}]) or {}).get("value", {}).get("blockhash")
    sol_in = int(sol * LAMPORTS_PER_SOL)
    results = []
    t0 = time.perf_counter()
    swap = pd.buy_transaction(payer, curve, token_program, recipient, pd.BUYBACK_VAULTS[0], sol_in, SLIPPAGE_BPS, bh,
                              COMPUTE_UNITS, PRIORITY_FEE_SOL, exact_sol=exact_sol, track_volume=track_volume)
    build_ms = (time.perf_counter() - t0) * 1000
    b64 = swap.unsigned_b64()
    print(f"  direct build: {build_ms:.1f} ms locally; quote {curve.tokens_for_sol(sol_in):,} raw tokens for {sol} "
          f"SOL, min_out {swap.min_out:,}")
    tok_before = token_amount(accs[4]) if has_ata else None
    sim = rpc.simulate(b64, [payer, ata])
    name = f"direct {'buy_exact_sol_in' if exact_sol else 'buy'}"
    results.append(report(name, sim, payer_acc["lamports"], tok_before, msg_size(b64), n_accounts(swap.message)))
    if fixture is not None:
        fixture["direct_buy"] = {"payer": payer, "sol_in": sol_in, "exact_sol": exact_sol, "message_b64": b64,
                                 "fee_recipient": recipient, "sim_err": sim.get("err"),
                                 "sim_cu": sim.get("unitsConsumed")}
    if jupiter:
        build, dt = jupiter_build(SOL_MINT, mint, sol_in, payer)
        try:
            jswap = assemble(build, payer, COMPUTE_UNITS, PRIORITY_FEE_SOL, mints=(SOL_MINT, mint), max_in=sol_in)
        except Exception as exc:  # noqa: BLE001  (a route the guard refuses is itself a finding)
            print(f"  jupiter: /build {dt * 1000:.0f} ms, assemble refused: {exc}")
            return results
        jb64 = jswap.unsigned_b64()
        print(f"  jupiter: /build {dt * 1000:.0f} ms, route {jswap.route}, "
              f"{len(build.get('setupInstructions') or [])} setup ixs, "
              f"cleanup {'yes' if build.get('cleanupInstruction') else 'no'}")
        sim = rpc.simulate(jb64, [payer, ata])
        results.append(report("jupiter route", sim, payer_acc["lamports"], tok_before, msg_size(jb64),
                              n_accounts(jswap.message)))
        results[-1]["jupiter_ms"] = dt * 1000
    return results


def pick_holder(rpc: Rpc, mint: str, pool: pd.PoolState) -> tuple[str, int]:
    """A wallet holding the coin (not the pool's vault), from the largest token accounts (often rate-limited)."""
    largest = (rpc.call("getTokenLargestAccounts", [mint]) or {}).get("value") or []
    cands = [x for x in largest if x["address"] != pool.base_vault][:6]
    infos = rpc.call("getMultipleAccounts", [[x["address"] for x in cands], {"encoding": "jsonParsed"}])
    for x, acc in zip(cands, (infos or {}).get("value") or []):
        info = ((((acc or {}).get("data") or {}).get("parsed") or {}).get("info")) or {}
        owner = info.get("owner")
        if owner and not owner.startswith("1111") and int(x.get("amount") or 0) > 0:
            return owner, int(x["amount"])
    raise RuntimeError("no holder found")


def run_pool(rpc: Rpc, mint: str, payer: str, tokens: str, jupiter: bool, close: bool,
             fixture: dict | None) -> list[dict]:
    pool_addr = canonical_pool(mint)
    accs = rpc.accounts([pd.AMM_GLOBAL_CONFIG, pool_addr, mint])
    config_raw, pool_raw, mint_acc = raw(accs[0]), raw(accs[1]), accs[2]
    pool = pd.decode_pool_state(pool_addr, pool_raw)
    token_program = pd.token_program_of((mint_acc or {}).get("owner", ""))
    recipients = pd.config_protocol_fee_recipients(config_raw)
    if payer == "auto":
        payer, _ = pick_holder(rpc, mint, pool)
    elif "," in payer:
        # several candidates: the first that still holds the coin (one batched read)
        cands = payer.split(",")
        amounts = [token_amount(a) or 0 for a in rpc.accounts([derive_ata(c, mint, token_program) for c in cands])]
        holders = [c for c, n in zip(cands, amounts) if n > 0]
        if not holders:
            raise RuntimeError(f"none of the {len(cands)} candidates holds the coin")
        payer = holders[0]
    ata = derive_ata(payer, mint, token_program)
    accs2 = rpc.accounts([payer, ata, pool.base_vault, pool.quote_vault])
    payer_acc, tok_before = accs2[0], token_amount(accs2[1])
    vault_base, vault_quote = token_amount(accs2[2]) or 0, token_amount(accs2[3]) or 0
    print(f"pool {pool_addr[:8]} of {mint[:8]}: coin_creator {pool.coin_creator[:8]}, cashback={pool.cashback}, "
          f"{len(recipients)} protocol fee recipients; holder {payer[:8]} has {payer_acc['lamports'] / 1e9:.4f} SOL "
          f"and {tok_before or 0:,} raw tokens")
    if fixture is not None:
        fixture["accounts"] = {pd.AMM_GLOBAL_CONFIG: base64.b64encode(config_raw).decode(),
                               pool_addr: base64.b64encode(pool_raw).decode(),
                               mint: {"owner": (mint_acc or {}).get("owner")}}
    base_in = tok_before if tokens == "all" else min(int(tokens), tok_before or 0)
    if not base_in:
        raise RuntimeError("the holder has no tokens to sell")
    # a constant-product quote on the real vaults alone (the pool prices on its virtual SOL too, so this is low:
    # a floor for the simulation, not the bot's quote), less the 1.25% fee and our slippage
    quote = vault_quote * base_in // (vault_base + base_in) * (10_000 - 125) // 10_000
    min_out = quote * (10_000 - SLIPPAGE_BPS) // 10_000
    bh = (rpc.call("getLatestBlockhash", [{"commitment": "confirmed"}]) or {}).get("value", {}).get("blockhash")
    closing = close and tokens == "all"
    t0 = time.perf_counter()
    swap = pd.sell_transaction(payer, pool, token_program, recipients[0], pd.BUYBACK_VAULTS[0], base_in, min_out,
                               bh, COMPUTE_UNITS, PRIORITY_FEE_SOL, close_token_account=closing)
    build_ms = (time.perf_counter() - t0) * 1000
    b64 = swap.unsigned_b64()
    print(f"  direct build: {build_ms:.1f} ms locally; selling {base_in:,} raw for at least {min_out / 1e9:.6f} SOL "
          f"(vault quote {quote / 1e9:.6f}){' + close token account' if closing else ''}")
    results = []
    sim = rpc.simulate(b64, [payer, ata])
    results.append(report("direct sell", sim, payer_acc["lamports"], tok_before, msg_size(b64),
                          n_accounts(swap.message)))
    if fixture is not None:
        fixture["direct_sell"] = {"payer": payer, "base_in": base_in, "min_out": min_out, "message_b64": b64,
                                  "protocol_fee_recipient": recipients[0], "close": closing,
                                  "sim_err": sim.get("err"), "sim_cu": sim.get("unitsConsumed")}
    if jupiter:
        build, dt = jupiter_build(mint, SOL_MINT, base_in, payer)
        try:
            jswap = assemble(build, payer, COMPUTE_UNITS, PRIORITY_FEE_SOL, mints=(mint, SOL_MINT), max_in=base_in)
        except Exception as exc:  # noqa: BLE001  (the same: a refused route is a finding)
            print(f"  jupiter: /build {dt * 1000:.0f} ms, assemble refused: {exc}")
            return results
        jb64 = jswap.unsigned_b64()
        print(f"  jupiter: /build {dt * 1000:.0f} ms, route {jswap.route}, min_out {jswap.min_out / 1e9:.6f} SOL")
        sim = rpc.simulate(jb64, [payer, ata])
        results.append(report("jupiter route", sim, payer_acc["lamports"], tok_before, msg_size(jb64),
                              n_accounts(jswap.message)))
        results[-1]["jupiter_ms"] = dt * 1000
    return results


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["curve", "pool"])
    ap.add_argument("mint")
    ap.add_argument("--payer", required=True,
                    help="a funded wallet (curve); a holder of the coin, several separated by commas, or 'auto' (pool)")
    ap.add_argument("--sol", type=float, default=0.05)
    ap.add_argument("--tokens", default="all")
    ap.add_argument("--jupiter", action="store_true", help="also build and simulate Jupiter's route for the same trade")
    ap.add_argument("--buy", action="store_true",
                    help="curve: the `buy` instruction (tokens out, max SOL) instead of buy_exact_sol_in")
    ap.add_argument("--track-volume", action="store_true")
    ap.add_argument("--recipient", default="-1",
                    help="curve: the fee recipient, an index into Global's list (default -1, the reserved one "
                         "pump.fun's app names) or an address")
    ap.add_argument("--close", action="store_true",
                    help="pool: close the emptied token account in the same transaction")
    ap.add_argument("--rpc", default=PUBLIC_RPC)
    ap.add_argument("--gap", type=float, default=3.4)
    ap.add_argument("--save-fixture")
    a = ap.parse_args()
    global RECIPIENT
    RECIPIENT = int(a.recipient) if a.recipient.lstrip("-").isdigit() else a.recipient
    rpc = Rpc(a.rpc, a.gap)
    fixture: dict | None = None
    if a.save_fixture:
        fixture = {"when": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()), "mode": a.mode, "mint": a.mint}
    if a.mode == "curve":
        res = run_curve(rpc, a.mint, a.payer, a.sol, a.jupiter, not a.buy, a.track_volume, fixture)
    else:
        res = run_pool(rpc, a.mint, a.payer, a.tokens, a.jupiter, a.close, fixture)
    print("  rpc timings:", ", ".join(f"{m} {dt * 1000:.0f} ms" for m, dt in rpc.timings))
    if fixture is not None:
        fixture["results"] = res
        Path(a.save_fixture).write_text(json.dumps(fixture, indent=1))
        print("  saved", a.save_fixture)


if __name__ == "__main__":
    main()
