"""How transactions land on Solana now, read-only and free (Oct 26, research/LANDING_OCT26.md).

Nothing here signs or sends a transaction. Every call is a read: the public RPC (or --rpc), Jito's public tip floor and
tip accounts, and a ping of each sending endpoint for its round trip.

MODES
  slots    slot time over the last 12 hours (getRecentPerformanceSamples), skipped slots over the last ~2,000, whether
           vote transactions still exist (they don't under Alpenglow)
  tips     Jito's landed-tip percentiles (bundles.jito.wtf tip_floor) and its tip accounts
  blocks   N recent blocks, every transaction: what pump.fun curve and PumpSwap transactions pay (priority fee in
           lamports, micro-lamports per requested compute unit, lamports per cost unit), the transaction versions,
           tips to Jito's and Helius Sender's accounts, and the small transfers many signers make to the same account
           (other relays' tip accounts and trading apps' fee accounts)
  sales    watch the BOOST buyback (its authority, read from PumpSwap's GlobalConfig) for --minutes; for each coin whose
           first buyback the watch saw, read its pool's transactions 280-320 s later (where our sale lands):
           getRecentPrioritizationFees on the pool, and what the landed transactions there paid
  latency  the round trip to each sending endpoint (public RPC, Jito's block engines, Helius Sender, Jupiter), cold
           (connection set up) and warm. Run it at home: from a cloud container it measures the cloud
  all      slots, tips, blocks and latency

Run: python research/landing_probe.py all --out data/landing_probe.json
     python research/landing_probe.py sales --minutes 30
The URL in --rpc is never printed (a key in its query string stays private).
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import statistics
import struct
import sys
import time
from pathlib import Path
from typing import Any

import base58
import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from memebot.constants import PUMP_AMM_PROGRAM, PUMP_PROGRAM  # noqa: E402
from memebot.data.pumpswap_config import decode_config, global_config_address  # noqa: E402

PUBLIC_RPC = "https://api.mainnet-beta.solana.com"
JITO_TIP_FLOOR = "https://bundles.jito.wtf/api/v1/bundles/tip_floor"
JITO_ENGINE = "https://mainnet.block-engine.jito.wtf"
COMPUTE_BUDGET = "ComputeBudget111111111111111111111111111111"
SYSTEM = "11111111111111111111111111111111"
WSOL = "So11111111111111111111111111111111111111112"
BASE_FEE = 5_000            # lamports a signature
SMALL_TRANSFER = 10_000_000   # a transfer at most this (0.01 SOL) may be a tip or an app's fee
# Jito's (getTipAccounts, Oct 26) and Helius Sender's (helius.dev/docs/sending-transactions/sender, Oct 26) tip accounts
JITO_TIPS = frozenset({
    "96gYZGLnJYVFmbjzopPSU6QiEV5fGqZNyN9nmNhvrZU5", "HFqU5x63VTqvQss8hp11i4wVV8bD44PvwucfZ2bU7gRe",
    "Cw8CFyM9FkoMi7K7Crf6HNQqf4uEMzpKw6QNghXLvLkY", "ADaUMid9yfUytqMBgopwjb2DTLSokTSzL1zt6iGPaS49",
    "DfXygSm4jCyNCybVYYK6DwvWqjKee8pbDmJGcLWNDXjh", "ADuUkR4vqLUMWXxW9gh6D6L8pMSawimctcNZ5pGwDcEt",
    "DttWaMuVvTiduZRnguLF7jNxTgiMBZ1hyAumKUiL2KRL", "3AVi9Tg9Uo68tJfuvoKvqKNWKkC5wPdSSdeBnizKZ6jT"})
HELIUS_TIPS = frozenset({
    "4ACfpUFoaSD9bfPdeu6DBt89gB6ENTeHBXCAi87NhDEE", "D2L6yPZ2FmmmTKPgzaMKdhu6EWZcTpLy1Vhx8uvZe7NZ",
    "9bnz4RShgq1hAnLnZbP8kbgBg1kEmcJBYQq3gQbmnSta", "5VY91ws6B2hMmBFRsXkoAAdsPHBJwRfBht4DXox3xkwn",
    "2nyhqdwKcJZR2vcqCyrYsaPVdAnFoJjiksCXJ7hfEYgD", "2q5pghRs6arqVjRvT5gfgWfWcHWmw1ZuCzphgd5KfWGJ",
    "wyvPkWjVZz1M8fHQnMMCDTQDbkManefNNhweYk5WkcF", "3KCKozbAaF75qEU33jtzozcJ29yJuaLJTy2jFdzUY8bT",
    "4vieeGHPYPG2MmyPRcYjdiDmmhN3ww7hsFNap8pVN3Ey", "4TQLFNWK8AovT1gFvda5jfw2oJeRMKEmw7aH6MGBJ3or"})
# other relays' published tip accounts (each one's docs, Oct 26): Nozomi (use.temporal.xyz/nozomi/tipping-and-faq),
# bloXroute (docs.bloxroute.com, tip-and-tipping-addresses), Jupiter /submit (developers.jup.ag/docs/transaction/
# submit), Astralane (docs.thornode.io/api-reference/bifrost/astralane). Each asks 0.001 SOL but Astralane (0.00001)
OTHER_RELAY_TIPS = frozenset({
    "TEMPaMeCRFAS9EKF53Jd6KpHxgL47uWLcpFArU1Fanq", "noz3jAjPiHuBPqiSPkkugaJDkJscPuRhYnSpbi8UvC4",
    "noz3str9KXfpKknefHji8L1mPgimezaiUyCHYMDv1GE", "noz6uoYCDijhu1V7cutCpwxNiSovEwLdRHPwmgCGDNo",
    "noz9EPNcT7WH6Sou3sr3GGjHQYVkN3DNirpbvDkv9YJ", "nozc5yT15LazbLTFVZzoNZCwjh3yUtW86LoUyqsBu4L",
    "nozFrhfnNGoyqwVuwPAW4aaGqempx4PU6g6D9CJMv7Z", "nozievPk7HyK1Rqy1MPJwVQ7qQg2QoJGyP71oeDwbsu",
    "noznbgwYnBLDHu8wcQVCEw6kDrXkPdKkydGJGNXGvL7", "nozNVWs5N8mgzuD3qigrCG2UoKxZttxzZ85pvAQVrbP",
    "nozpEGbwx4BcGp6pvEdAh1JoC2CQGZdU6HbNP1v2p6P", "nozrhjhkCr3zXT3BiT4WCodYCUFeQvcdUkM7MqhKqge",
    "nozrwQtWhEdrA6W8dkbt9gnUaMs52PdAv5byipnadq3", "nozUacTVWub3cL4mJmGCYjKZTnE9RbdY5AP46iQgbPJ",
    "nozWCyTPppJjRuw2fpzDhhWbW355fzosWSzrrMYB1Qk", "nozWNju6dY353eMkMqURqwQEoM3SFgEKC6psLCSfUne",
    "nozxNBgWohjR75vdspfxR5H9ceC7XXH99xpxhVGt3Bb",
    "3UQUKjhMKaY2S6bjcQD6yHB7utcZt5bfarRCmctpRtUd", "FogxVNs6Mm2w9rnGL1vkARSwJxvLE8mujTv3LK8RnUhF",
    "bLx7MvxGaKdKL7mEbpk9tC79z6MnBSJoJkuaEAPu6Nd", "bLx7XBqSg3LUPVf1bRgCnkJmgVZR8QEgDJBPqcRLHvp",
    "bLx8KeZxinPwy6kkUgyzMLeqb2ARNsWjADG1dhSsVba", "bLxADBknoNj8WAGw2W6GBYeq848Xx6ajhaymV1YvrHm",
    "bLxAc88vRBwvcUQJEgcxNfBLvHPikY4csNsUmPeWea2", "bLxQ88oCiTsL8Xj4YWekKi1hjrgmbE3J3FFZ2xZHR3h",
    "bLxS7NoLuynNRJ4mCnEE2YbtwJFttYsEyp2ME7rp2yt", "bLxW6mCov7VEbrKc3S9tcBRcfSzRnLCbNp3Dfn3SJG5",
    "bLxXSGXs4mYPTC5okZXed1qzvjNwNJ48QJ82hT2V7w7", "bLxYi3vojbbB7hVzVDVTdBLVPhp7GJ3ZB3BwdK5sFXi",
    "bLxhLPgBXtUpX4b1bH3HatuMGMSKT9GnwtuCGiMSAqe", "bLxpY1mniuFW4PgkNA4JiNxoeKHFszryi6tNgyZAiAA",
    "bLxuETxd2tgWxBALNwPzAfHhsik4BzD3nrEBCiPNZQD", "bLxuL2gK5FW7xfahvwLrxLyW76vcCpNsKQY2CmnE6kV",
    "bLxv4Hnub7nDJWHs8s17o9bGU65Bnx6Yqp2fqtMgHmm",
    "GGztQqQ6pCPaJQnNpXBgELr5cs3WwDakRbh1iEMzjgSJ", "2MFoS3MPtvyQ4Wh4M9pdfPjz6UhVoNbFbGJAskCPCj3h",
    "BQ72nSv9f3PRyRKCBnHLVrerrv37CYTHm5h3s9VSGQDV", "6U91aKa8pmMxkJwBCfPTmUEfZi6dHe7DcFq2ALvB2tbB",
    "4xDsmeTWPNjgSVSS1VTfzFq3iHZhp77ffPkAmkZkdu71", "CapuXNQoDviLvU1PxFiizLgPNQCxrsag1uMeyk6zLVps",
    "9nnLbotNTcUhvbrsA6Mdkx45Sm82G35zo28AqUvjExn8", "6LXutJvKUw8Q5ue2gCgKHQdAN4suWW8awzFVC6XCguFx",
    "HFqp6ErWHY6Uzhj8rFyjYuDya2mXUpYEk8VW75K9PSiY", "DSN3j1ykL3obAVNv7ZX49VsFCPe4LqzxHnmtLiPwY6xg",
    "69yhtoJR4JYPPABZcSNkzuqbaFbwHsCkja1sP1Q2aVT5", "HU23r7UoZbqTUuh3vA7emAGztFtqwTeVips789vqxxBw",
    "3LoAYHuSd7Gh8d7RTFnhvYtiTiefdZ5ByamU42vkzd76", "3CgvbiM3op4vjrrjH2zcrQUwsqh5veNVRjFCB9N6sRoD",
    "GP8StUXNYSZjPikyRsvkTbvRV1GBxMErb59cpeCJnDf1", "7iWnBRRhBCiNXXPhqiGzvvBkKrvFSWqqmxRyu9VyYBxE",
    "astrazznxsGUhWShqgNtAdfrzP2G83DzcWVJDxwV9bF", "astra4uejePWneqNaJKuFFA8oonqCE1sqF6b45kDMZm",
    "astra9xWY93QyfG6yM8zwsKsRodscjQ2uU2HKNL5prk", "astraRVUuTHjpwEVvNBeQEgwYx9w9CFyfxjYoobCZhL",
    "astraEJ2fEj8Xmy6KLG7B3VfbKfsHXhHrNdCQx7iGJK", "astraubkDw81n4LuutzSQ8uzHCv4BhPVhfvTcYv8SKC",
    "astraZW5GLFefxNPAatceHhYjfA1ciq9gvfEg2S47xk", "astrawVNP4xDBKT7rAdxrLYiTSTdqtUr63fSMduivXK"})
RPC_BODY = {"jsonrpc": "2.0", "id": 1, "method": "getSlot"}
TIP_BODY = {"jsonrpc": "2.0", "id": 1, "method": "getTipAccounts", "params": []}
# name -> (method, url, json body or None). Read-only: a slot, the tip accounts, a ping
ENDPOINTS = {
    "public RPC (getSlot)": ("POST", PUBLIC_RPC, RPC_BODY),
    "Jito block engine, global": ("POST", JITO_ENGINE + "/api/v1/getTipAccounts", TIP_BODY),
    "Jito block engine, New York": ("POST", "https://ny.mainnet.block-engine.jito.wtf/api/v1/getTipAccounts",
                                    TIP_BODY),
    "Jito block engine, Salt Lake City": ("POST", "https://slc.mainnet.block-engine.jito.wtf/api/v1/getTipAccounts",
                                          TIP_BODY),
    "Helius Sender, global (/ping)": ("GET", "https://sender.helius-rpc.com/ping", None),
    "Helius Sender, Newark (/ping)": ("GET", "http://ewr-sender.helius-rpc.com/ping", None),
    "Helius Sender, Salt Lake City (/ping)": ("GET", "http://slc-sender.helius-rpc.com/ping", None),
    "Jupiter API (api.jup.ag)": ("GET", "https://api.jup.ag/", None),
}


# ---- reading a transaction (pure: tests/test_landing_probe.py) -------------------------------------------------------

def pctl(xs: list[float], q: float) -> float | None:
    """The q-th percentile (0-100) of xs, nearest rank; None when empty."""
    if not xs:
        return None
    s = sorted(xs)
    return s[min(len(s) - 1, max(0, int(round(q / 100 * (len(s) - 1)))))]


def keys_of(tx: dict) -> tuple[list[str], set[str]]:
    """Every account key (static, then loaded writable, then loaded readonly) and the writable ones."""
    msg = (tx.get("transaction") or {}).get("message") or {}
    static = [k if isinstance(k, str) else (k or {}).get("pubkey") for k in msg.get("accountKeys") or []]
    loaded = (tx.get("meta") or {}).get("loadedAddresses") or {}
    lw, lr = list(loaded.get("writable") or []), list(loaded.get("readonly") or [])
    h = msg.get("header") or {}
    n_sig, ro_sig, ro_uns = (h.get("numRequiredSignatures", 0), h.get("numReadonlySignedAccounts", 0),
                             h.get("numReadonlyUnsignedAccounts", 0))
    writable = {k for i, k in enumerate(static)
                if (i < n_sig - ro_sig) or (n_sig <= i < len(static) - ro_uns)}
    return static + lw + lr, writable | set(lw)


def _instructions(tx: dict) -> list[dict]:
    msg = (tx.get("transaction") or {}).get("message") or {}
    out = list(msg.get("instructions") or [])
    for group in (tx.get("meta") or {}).get("innerInstructions") or []:
        out += list(group.get("instructions") or [])
    return out


def compute_budget(tx: dict, keys: list[str]) -> tuple[int | None, int | None, int | None]:
    """(micro-lamports per compute unit, compute unit limit, priority fee in lamports as configured) from the
    ComputeBudget instructions (legacy and version 0) or the message's transactionConfig (version 1: a flat
    priorityFee in lamports and a computeUnitLimit). None where the transaction doesn't say."""
    msg = (tx.get("transaction") or {}).get("message") or {}
    cfg = msg.get("transactionConfig")
    if isinstance(cfg, dict):
        limit, fee = cfg.get("computeUnitLimit"), cfg.get("priorityFee")
        price = int(fee * 1e6 / limit) if fee is not None and limit else None
        return price, limit, fee
    price = limit = None
    for ix in msg.get("instructions") or []:
        i = ix.get("programIdIndex")
        if i is None or i >= len(keys) or keys[i] != COMPUTE_BUDGET:
            continue
        try:
            data = base58.b58decode(ix.get("data") or "")
        except ValueError:
            continue
        if len(data) >= 5 and data[0] == 2:
            limit = struct.unpack_from("<I", data, 1)[0]
        elif len(data) >= 9 and data[0] == 3:
            price = struct.unpack_from("<Q", data, 1)[0]
    fee = -(-price * limit // 1_000_000) if price is not None and limit is not None else None
    return price, limit, fee


def transfers(tx: dict, keys: list[str]) -> list[tuple[str, str, int]]:
    """Every System Program transfer in the transaction, top level and inner: (from, to, lamports)."""
    out = []
    for ix in _instructions(tx):
        i = ix.get("programIdIndex")
        acc = ix.get("accounts") or []
        if i is None or i >= len(keys) or keys[i] != SYSTEM or len(acc) < 2:
            continue
        try:
            data = base58.b58decode(ix.get("data") or "")
        except ValueError:
            continue
        if len(data) >= 12 and struct.unpack_from("<I", data, 0)[0] == 2 and max(acc[:2]) < len(keys):
            out.append((keys[acc[0]], keys[acc[1]], struct.unpack_from("<Q", data, 4)[0]))
    return out


def tx_row(tx: dict, agent: str | None = None) -> dict[str, Any]:
    """One landed transaction's landing economics: its version, venue (pump.fun curve, PumpSwap), its priority fee
    (lamports: the record's fee less the signatures' base fee), its price per requested compute unit, its cost units,
    its tips to Jito's and Helius Sender's accounts, the small transfers from its signer, whether it failed."""
    keys, writable = keys_of(tx)
    meta = tx.get("meta") or {}
    sigs = len((tx.get("transaction") or {}).get("signatures") or []) or 1
    fee = int(meta.get("fee") or 0)
    price, limit, _ = compute_budget(tx, keys)
    signer = keys[0] if keys else None
    tr = transfers(tx, keys)
    cost = meta.get("costUnits")
    prio = max(0, fee - BASE_FEE * sigs)
    return {
        "version": str(tx.get("version")), "curve": PUMP_PROGRAM in keys, "pumpswap": PUMP_AMM_PROGRAM in keys,
        "agent": agent is not None and signer == agent, "signer": signer, "failed": meta.get("err") is not None,
        "priority_lamports": prio, "price_micro": price, "cu_limit": limit, "cu_used": meta.get("computeUnitsConsumed"),
        "cost_units": cost, "per_cost_unit_micro": int(prio * 1e6 / cost) if cost else None,
        "jito_tip": sum(lam for _, to, lam in tr if to in JITO_TIPS),
        "helius_tip": sum(lam for _, to, lam in tr if to in HELIUS_TIPS),
        "other_relay_tip": sum(lam for _, to, lam in tr if to in OTHER_RELAY_TIPS),
        "small_out": [(to, lam) for frm, to, lam in tr if frm == signer and 0 < lam <= SMALL_TRANSFER
                      and to not in JITO_TIPS | HELIUS_TIPS | OTHER_RELAY_TIPS],
        "writable": sorted(writable - {signer}),
    }


def pool_of(tx: dict, agent: str) -> tuple[str | None, str | None]:
    """A buyback transaction's pool and coin: the owner of the coin's balance in it (the pool's base vault; the
    agent burns straight out of it), WSOL and the agent's own accounts aside."""
    for row in (tx.get("meta") or {}).get("postTokenBalances") or []:
        mint, owner = row.get("mint"), row.get("owner")
        if mint and mint != WSOL and owner and owner != agent:
            return owner, mint
    return None, None


def summarize(rows: list[dict], label: str) -> dict[str, Any]:
    """Percentiles of what these transactions paid to land, and how many tipped a relay."""
    if not rows:
        return {"label": label, "n": 0}
    prio = [r["priority_lamports"] for r in rows]
    price = [r["price_micro"] for r in rows if r["price_micro"] is not None]
    per_cu = [r["per_cost_unit_micro"] for r in rows if r["per_cost_unit_micro"] is not None]
    limits = [r["cu_limit"] for r in rows if r["cu_limit"]]
    used = [r["cu_used"] for r in rows if r["cu_used"]]
    over = [r["cost_units"] - r["cu_limit"] for r in rows if r["cost_units"] and r["cu_limit"]]
    jito = [r["jito_tip"] for r in rows if r["jito_tip"]]
    hel = [r["helius_tip"] for r in rows if r["helius_tip"]]
    oth = [r["other_relay_tip"] for r in rows if r.get("other_relay_tip")]
    anyt = sum(1 for r in rows if r["jito_tip"] or r["helius_tip"] or r.get("other_relay_tip"))
    qs = (10, 25, 50, 75, 90, 95, 99)
    return {
        "label": label, "n": len(rows), "failed_share": sum(r["failed"] for r in rows) / len(rows),
        "versions": {v: sum(1 for r in rows if r["version"] == v) for v in sorted({r["version"] for r in rows})},
        "zero_priority_share": sum(1 for p in prio if p == 0) / len(rows),
        "priority_lamports": {q: pctl(prio, q) for q in qs},
        "price_micro_per_cu": {q: pctl(price, q) for q in qs},
        "micro_lamports_per_cost_unit": {q: pctl(per_cu, q) for q in qs},
        "cu_limit_median": pctl(limits, 50), "cu_used_median": pctl(used, 50),
        "cost_units_over_limit_median": pctl(over, 50),
        "jito_tip_share": len(jito) / len(rows), "jito_tip_lamports": {q: pctl(jito, q) for q in (25, 50, 75, 95)},
        "helius_tip_share": len(hel) / len(rows), "helius_tip_lamports": {q: pctl(hel, q) for q in (25, 50, 75, 95)},
        "other_relay_tip_share": len(oth) / len(rows), "other_relay_tip_lamports": {q: pctl(oth, q) for q in (50, 95)},
        "any_relay_tip_share": anyt / len(rows),
    }


def rank(xs: list[float], x: float) -> float | None:
    """The share of xs at or below x."""
    return sum(1 for v in xs if v <= x) / len(xs) if xs else None


# ---- the network --------------------------------------------------------------------------------------------------

class Rpc:
    def __init__(self, client: httpx.AsyncClient, url: str, gap_s: float = 0.25) -> None:
        self.client, self.url, self.gap_s = client, url, gap_s
        self._last = 0.0
        self._lock = asyncio.Lock()
        self.calls = 0

    async def call(self, method: str, params: list | None = None, tries: int = 4) -> Any:
        for k in range(tries):
            async with self._lock:
                wait = self._last + self.gap_s - time.monotonic()
                if wait > 0:
                    await asyncio.sleep(wait)
                self._last = time.monotonic()
            self.calls += 1
            try:
                r = await self.client.post(self.url, json={"jsonrpc": "2.0", "id": 1, "method": method,
                                                           "params": params or []})
                body = r.json()
            except (httpx.HTTPError, ValueError) as exc:
                err: Any = type(exc).__name__
            else:
                if "error" not in body:
                    return body.get("result")
                err = body["error"]
                if isinstance(err, dict) and err.get("code") not in (429, -32005, -32007, -32009, -32014, -32016):
                    raise RuntimeError(f"{method}: {err}")
            await asyncio.sleep(1.5 * (k + 1))
        raise RuntimeError(f"{method}: gave up ({err})")


async def slots(rpc: Rpc) -> dict:
    samples = await rpc.call("getRecentPerformanceSamples", [720])
    per = [s["samplePeriodSecs"] / s["numSlots"] for s in samples if s.get("numSlots")]
    votes = sum(s["numTransactions"] - s["numNonVoteTransactions"] for s in samples)
    tip = await rpc.call("getSlot", [{"commitment": "confirmed"}])
    lo, hi = tip - 2_100, tip - 100
    blocks = await rpc.call("getBlocks", [lo, hi, {"commitment": "confirmed"}])
    t_lo, t_hi = await rpc.call("getBlockTime", [blocks[0]]), await rpc.call("getBlockTime", [blocks[-1]])
    epoch = await rpc.call("getEpochInfo", [])
    return {
        "minutes": len(per), "slot_s_mean": statistics.mean(per) if per else None,
        "slot_s_p5": pctl(per, 5), "slot_s_p95": pctl(per, 95), "slot_s_min": min(per, default=None),
        "slot_s_max": max(per, default=None), "slot_s_last_hour": statistics.mean(per[:60]) if per else None,
        "vote_transactions": votes, "slots_checked": hi - lo + 1, "blocks_produced": len(blocks),
        "skipped_share": 1 - len(blocks) / (hi - lo + 1),
        "slot_s_by_block_time": (t_hi - t_lo) / (blocks[-1] - blocks[0]) if t_lo and t_hi else None,
        "epoch": epoch.get("epoch"), "slot": tip, "slots_in_epoch": epoch.get("slotsInEpoch"),
    }


async def tips(client: httpx.AsyncClient) -> dict:
    floor = (await client.get(JITO_TIP_FLOOR)).json()
    acc = (await client.post(JITO_ENGINE + "/api/v1/getTipAccounts", json=TIP_BODY)).json().get("result")
    return {"tip_floor_sol": floor[0] if floor else None, "tip_accounts": acc,
            "tip_accounts_match": set(acc or []) == set(JITO_TIPS)}


async def blocks(rpc: Rpc, n: int, every: int) -> dict:
    tip = await rpc.call("getSlot", [{"commitment": "confirmed"}])
    rows, total, versions, got, times, fill = [], 0, {}, 0, [], []
    for k in range(n):
        try:
            b = await rpc.call("getBlock", [tip - 40 - k * every, {
                "encoding": "json", "maxSupportedTransactionVersion": 1, "transactionDetails": "full",
                "rewards": False, "commitment": "confirmed"}])
        except RuntimeError as exc:   # a skipped slot
            if "skipped" in str(exc).lower() or "not available" in str(exc).lower():
                continue
            raise
        if not b:
            continue
        got += 1
        times.append(b.get("blockTime"))
        txs = b.get("transactions") or []
        fill.append(sum(int((tx.get("meta") or {}).get("costUnits") or 0) for tx in txs))
        for tx in txs:
            total += 1
            v = str(tx.get("version"))
            versions[v] = versions.get(v, 0) + 1
            r = tx_row(tx)
            if r["curve"] or r["pumpswap"]:
                rows.append(r)
    dest: dict[str, set[str]] = {}
    for r in rows:
        for to, _ in r["small_out"]:
            dest.setdefault(to, set()).add(r["signer"])
    common = sorted(((len(s), to) for to, s in dest.items() if len(s) >= 5), reverse=True)[:25]
    curve = [r for r in rows if r["curve"]]
    amm = [r for r in rows if r["pumpswap"] and not r["curve"]]
    # most failed curve transactions are bots' spam (snipes that fail at once, ~1k compute units): what it takes to land
    # a trade that works is read from the ones that succeeded
    return {
        "blocks": got, "transactions": total, "versions_all": versions,
        # the cost units each block's transactions used (after execution), against its limit: how full blocks are
        "block_cost_units": {q: pctl(fill, q) for q in (10, 50, 90, 100)},
        "span_s": (max(times) - min(times)) if times and None not in times else None,
        "curve": summarize([r for r in curve if not r["failed"]], "pump.fun curve, succeeded"),
        "curve_failed": summarize([r for r in curve if r["failed"]], "pump.fun curve, failed"),
        "pumpswap": summarize([r for r in amm if not r["failed"]], "PumpSwap, succeeded"),
        "pumpswap_failed": summarize([r for r in amm if r["failed"]], "PumpSwap, failed"),
        "common_small_transfer_destinations": [{"to": to, "signers": c} for c, to in common],
        "rows": [{k: v for k, v in r.items() if k != "writable"} for r in rows],
    }


async def sales(rpc: Rpc, minutes: float, lo: float = 280.0, hi: float = 320.0, sample: int = 25,
                log=print) -> dict:
    """The fee market on each new pool 280-320 s after its first buyback (our sale's window)."""
    raw = await rpc.call("getAccountInfo", [global_config_address(), {"encoding": "base64"}])
    cfg = decode_config(base64.b64decode(((raw or {}).get("value") or {}).get("data", [""])[0]))
    agent = cfg["boost_authority"]
    seen: set[str] = set()
    pools: dict[str, dict] = {}
    started = time.time()
    first_page = True
    out: list[dict] = []
    while time.time() < started + minutes * 60 or any(not p["done"] and p["fresh"] for p in pools.values()):
        sigs = await rpc.call("getSignaturesForAddress", [agent, {"limit": 100}]) or []
        new = [s for s in sigs if s["signature"] not in seen]
        for s in new:
            seen.add(s["signature"])
        for s in sorted(new, key=lambda s: s.get("slot") or 0):
            if s.get("err") is not None:
                continue
            tx = await rpc.call("getTransaction", [s["signature"], {"encoding": "json", "commitment": "confirmed",
                                                                    "maxSupportedTransactionVersion": 1}])
            pool, mint = pool_of(tx or {}, agent)
            if pool and pool not in pools:
                pools[pool] = {"mint": mint, "t0": tx.get("blockTime"), "slot0": tx.get("slot"),
                               "fresh": not first_page and time.time() < started + minutes * 60, "done": False,
                               "agent_row": tx_row(tx, agent)}
                if pools[pool]["fresh"]:
                    log(f"  new boost: pool {pool[:6]}... at {tx.get('blockTime')}")
        first_page = False
        now = time.time()
        for pool, p in pools.items():
            if p["done"] or not p["fresh"] or not p["t0"] or now < p["t0"] + hi + 3:
                continue
            p["done"] = True
            fees = await rpc.call("getRecentPrioritizationFees", [[pool]]) or []
            hist = await rpc.call("getSignaturesForAddress", [pool, {"limit": 1000}]) or []
            win = [h for h in hist if h.get("blockTime") and lo <= h["blockTime"] - p["t0"] <= hi]
            step = max(1, len(win) // sample)
            rows = []
            for h in win[::step][:sample]:
                tx = await rpc.call("getTransaction", [h["signature"], {"encoding": "json", "commitment": "confirmed",
                                                                        "maxSupportedTransactionVersion": 1}])
                if tx:
                    r = tx_row(tx, agent)
                    r.pop("writable")
                    rows.append(r)
            prices = [f.get("prioritizationFee") or 0 for f in fees]
            out.append({"pool": pool, "mint": p["mint"], "t0": p["t0"], "window_txs": len(win),
                        "window_failed": sum(1 for h in win if h.get("err") is not None),
                        "history_reached_window": bool(hist) and (hist[-1].get("blockTime") or 0) - p["t0"] <= lo,
                        "rpf_slots": len(prices), "rpf_nonzero_share": sum(1 for x in prices if x) / len(prices)
                        if prices else None, "rpf_p50": pctl(prices, 50), "rpf_p75": pctl(prices, 75),
                        "rpf_p90": pctl(prices, 90), "rpf_max": max(prices, default=None),
                        "agent_first_buy": {k: p["agent_row"][k] for k in ("priority_lamports", "price_micro",
                                                                           "cu_limit", "jito_tip", "helius_tip")},
                        "rows": rows})
            log(f"  pool {pool[:6]}...: {len(win)} transactions in {lo:.0f}-{hi:.0f} s, {len(rows)} read")
        await asyncio.sleep(8)
    rows = [r for o in out for r in o["rows"]]
    return {"pools": len(out), "per_pool": out,
            "window": summarize([r for r in rows if not r["agent"]], f"pool transactions {lo:.0f}-{hi:.0f} s"),
            "agent": summarize([r for r in rows if r["agent"]], "the buyback agent's buys in the window"),
            "agent_address": agent}


async def latency(client: httpx.AsyncClient, tries: int = 5) -> dict:
    out = {}
    for name, (method, url, body) in ENDPOINTS.items():
        times, status = [], None
        async with httpx.AsyncClient(timeout=10, http2=False) as c:   # a fresh connection: the first try is cold
            for _ in range(tries):
                t = time.perf_counter()
                try:
                    r = await (c.post(url, json=body) if method == "POST" else c.get(url))
                    status = r.status_code
                except httpx.HTTPError as exc:
                    status = type(exc).__name__
                    break
                times.append(time.perf_counter() - t)
        out[name] = {"status": status, "cold_ms": round(times[0] * 1000, 1) if times else None,
                     "warm_median_ms": round(statistics.median(times[1:]) * 1000, 1) if len(times) > 1 else None}
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("mode", choices=("slots", "tips", "blocks", "sales", "latency", "all"))
    ap.add_argument("--rpc", default=PUBLIC_RPC, help="a read-only RPC (never printed)")
    ap.add_argument("--blocks", type=int, default=40)
    ap.add_argument("--every", type=int, default=13, help="slots between sampled blocks")
    ap.add_argument("--minutes", type=float, default=30.0)
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    res: dict[str, Any] = {"run_utc": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime()),
                           "rpc": "public" if a.rpc == PUBLIC_RPC else "custom"}

    async def go() -> None:
        async with httpx.AsyncClient(timeout=60) as client:
            rpc = Rpc(client, a.rpc)
            if a.mode in ("slots", "all"):
                res["slots"] = await slots(rpc)
            if a.mode in ("tips", "all"):
                res["tips"] = await tips(client)
            if a.mode in ("blocks", "all"):
                res["blocks"] = await blocks(rpc, a.blocks, a.every)
            if a.mode == "sales":
                res["sales"] = await sales(rpc, a.minutes)
            if a.mode in ("latency", "all"):
                res["latency"] = await latency(client)
            res["rpc_calls"] = rpc.calls
    asyncio.run(go())
    text = json.dumps(res, indent=1, default=str)
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(text)
    for key in ("slots", "tips", "latency"):
        if key in res:
            print(key, json.dumps(res[key], default=str))
    for key in ("curve", "curve_failed", "pumpswap", "pumpswap_failed"):
        if key in res.get("blocks", {}):
            print(key, json.dumps(res["blocks"][key], default=str))
    if "blocks" in res:
        print("common small transfers", json.dumps(res["blocks"]["common_small_transfer_destinations"]))
    if "sales" in res:
        for key in ("window", "agent"):
            print(key, json.dumps(res["sales"][key], default=str))


if __name__ == "__main__":
    main()
