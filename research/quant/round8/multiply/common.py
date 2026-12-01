"""Shared constants and helpers for the leveraged-staking study (research/quant/round8/multiply/PLAN.md).

Every source is public and keyless; requests go out about one a second with a generic User-Agent. The stake-pool
parser and Marinade's price reader are copied from research/quant/round8/stakeroute/common.py (checked there).
"""

from __future__ import annotations

import struct
import time

import httpx

UA = {"User-Agent": "research-script"}
RPC = "https://api.mainnet-beta.solana.com"
JUP_QUOTE = "https://lite-api.jup.ag/swap/v1/quote"
KAMINO = "https://api.kamino.finance"
SOL = "So11111111111111111111111111111111111111112"
MARINADE_STATE = "8szGkuLTAux9XMgZ2vtY39jVSowEcpBfFfD8hXSEqdGC"

MAIN = "7u3HeHxYDLhnCoErrtycNokbQYbWGzLs6JSDqGAv5PfF"          # Kamino main market (the loops are run here)
JITO_MKT = "H6rHXmXoCQvq8Ue81MqNh7ow5ysPa1dSozwW3PU1dDH6"      # Kamino's Jito market (descriptive)
MNDE_MKT = "GVDUXFwS8uvBG35RjZv6Y8S1AkV5uASiMJ9qTUKqb5PL"      # Kamino's Marinade market (descriptive)

# name -> (mint, SPL stake pool account or None, main-market reserve)
LSTS = {
    "JitoSOL": ("J1toso1uCk3RLmjorhTtrVwY9HJ7X8V9yYac6Y7kGCPn", "Jito4APyf642JPZPx3hGc6WWJ8zPKtRbRs4P815Awbb",
                "EVbyPKrHG6WBfm4dLxLMJpUDY43cCAcHSpV3KYjKsktW"),
    "mSOL": ("mSoLzYCxHdYgdzU16g5QSh3i5K3z3KZK7ytfqcJm7So", None, "FBSyPnxtHKLBZ4UeeUyAnbtFuAmTHLtso9YtsqRDRWpM"),
    "jupSOL": ("jupSoLaHXQiZZTSfEWMTRRgpnyFm8f6sZdosWBjx93v", "8VpRhuxa7sUUepdY3kQiTmX9rS5vx4WgaXiAnXq4KCtr",
               "DGQZWCY17gGtBUgdaFs1VreJWsodkjFxndPsskwFKGpp"),
}
MAIN_SOL = "d4A2prbA2whesmvHaL88BH6Ewn5N4bTSU2Ze8P6Bc4Q"
JITO_SOL_RES = "6gTJfuPHEg6uRAijRkMqNc9kan4sVZejKMxmvx2grT1p"       # Jito market SOL
JITO_JITOSOL_RES = "F9HdecRG8GPs9LEn4S5VfeJVEZVqrDJFR6bvmQTi22na"   # Jito market JitoSOL
MNDE_SOL_RES = "DQ126djx5db6SMCbejHLNxoosonVes3qW5eVVUQuT93v"       # Marinade market SOL
MNDE_MSOL_RES = "r7Tyu7QswfZncQwmTQBkG1fDd8N5tJdi4b8S6KiBtBj"       # Marinade market mSOL
LLAMA_KAMINO_SOL = "525b2dab-ea6a-4cbc-a07f-84ce561d1f83"     # DefiLlama's Kamino main-market SOL pool (round 8)


class Client:
    """httpx with a minimum gap between requests (about one a second) and a few retries on 429 / 5xx."""

    def __init__(self, gap: float = 1.1, timeout: float = 120):
        self.c = httpx.Client(timeout=timeout, headers=UA, follow_redirects=True)
        self.gap = gap
        self.last = 0.0

    def _wait(self) -> None:
        w = self.last + self.gap - time.time()
        if w > 0:
            time.sleep(w)
        self.last = time.time()

    def _go(self, fn, *a, **kw) -> httpx.Response:
        r = None
        for attempt in range(5):
            self._wait()
            try:
                r = fn(*a, **kw)
            except httpx.HTTPError:
                time.sleep(5 * (attempt + 1))
                continue
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(5 * (attempt + 1))
                continue
            return r
        if r is None:
            raise RuntimeError("no answer")
        return r

    def get(self, url: str, **kw) -> httpx.Response:
        return self._go(self.c.get, url, **kw)

    def post(self, url: str, body: dict, **kw) -> httpx.Response:
        return self._go(self.c.post, url, json=body, **kw)

    def rpc(self, method: str, params: list) -> dict:
        r = self.post(RPC, {"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
        r.raise_for_status()
        return r.json()


def parse_stake_pool(raw: bytes) -> dict:
    """SOL per token of an SPL stake pool (the same layout in Sanctum's forks): total lamports / pool token supply."""
    total, supply = struct.unpack_from("<QQ", raw, 258)
    return {"lamports": total, "supply": supply, "value": total / supply if supply else None}


def msol_price(raw: bytes) -> float:
    """Marinade's SOL per mSOL: a u64 over 2^32 in its state account, the one value in a plausible range."""
    hits = [o for o in range(8, len(raw) - 8) if 1.2 < struct.unpack_from("<Q", raw, o)[0] / 2**32 < 1.8]
    if len(hits) != 1:
        raise ValueError(f"{len(hits)} mSOL price candidates")
    return struct.unpack_from("<Q", raw, hits[0])[0] / 2**32


def values_now(c: Client) -> dict:
    """JitoSOL, jupSOL and mSOL: SOL per token now, from each pool's own on-chain state (one call)."""
    import base64
    accs = [LSTS["JitoSOL"][1], LSTS["jupSOL"][1], MARINADE_STATE]
    r = c.rpc("getMultipleAccounts", [accs, {"encoding": "base64"}])
    vals = [base64.b64decode(a["data"][0]) for a in r["result"]["value"]]
    return {"slot": r["result"]["context"]["slot"], "t": time.time(),
            "value": {"JitoSOL": parse_stake_pool(vals[0])["value"], "jupSOL": parse_stake_pool(vals[1])["value"],
                      "mSOL": msol_price(vals[2])}}
