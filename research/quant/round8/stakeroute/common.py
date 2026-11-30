"""Shared constants and helpers for the staking-route study (research/quant/round8/stakeroute/PLAN.md).

Every source is public and keyless; requests go out about one a second with a generic User-Agent. The LST table and
the stake-pool parser are copied from research/quant/round8/lst/common.py (same addresses, checked there).
"""

from __future__ import annotations

import base64
import json
import struct
import time
from pathlib import Path

import httpx
import numpy as np
from solders.pubkey import Pubkey

UA = {"User-Agent": "research-script"}
RPC = "https://api.mainnet-beta.solana.com"
JUP_QUOTE = "https://lite-api.jup.ag/swap/v1/quote"
SOL = "So11111111111111111111111111111111111111112"
MARINADE_STATE = "8szGkuLTAux9XMgZ2vtY39jVSowEcpBfFfD8hXSEqdGC"
INF_PROGRAM = "5ocnV1qiCgaQR8Jb8xWnVbApfaygJ8tNoZfgPwsgx9kx"     # Sanctum Infinity (the s-controller)
INF_STATE = str(Pubkey.find_program_address([b"state"], Pubkey.from_string(INF_PROGRAM))[0])
VH_PROGRAM = "HistoryJTGbKQD2mRgLZ3XhqHnN811Qpez8X9kCcGHoa"     # Jito's on-chain validator-history program
KAMINO_MAIN = "7u3HeHxYDLhnCoErrtycNokbQYbWGzLs6JSDqGAv5PfF"

# name -> (mint, SPL stake pool account or None, Kamino main-market reserve or None)
LSTS = {
    "JitoSOL": ("J1toso1uCk3RLmjorhTtrVwY9HJ7X8V9yYac6Y7kGCPn", "Jito4APyf642JPZPx3hGc6WWJ8zPKtRbRs4P815Awbb",
                "EVbyPKrHG6WBfm4dLxLMJpUDY43cCAcHSpV3KYjKsktW"),
    "mSOL": ("mSoLzYCxHdYgdzU16g5QSh3i5K3z3KZK7ytfqcJm7So", None, "FBSyPnxtHKLBZ4UeeUyAnbtFuAmTHLtso9YtsqRDRWpM"),
    "jupSOL": ("jupSoLaHXQiZZTSfEWMTRRgpnyFm8f6sZdosWBjx93v", "8VpRhuxa7sUUepdY3kQiTmX9rS5vx4WgaXiAnXq4KCtr",
               "DGQZWCY17gGtBUgdaFs1VreJWsodkjFxndPsskwFKGpp"),
    "bnSOL": ("BNso1VUJnh4zcfpZa6986Ea66P6TCp59hvtNJ8b1X85", "Hr9pzexrBge3vgmBNRR8u42CNQgBXdHm4UkUN2DH4a7r",
              "Fqjbo3L4NAyzPcy6swv1XXLm1c7tUTKWMDkjCo9mfSDq"),
    "bSOL": ("bSo13r4TkiE4KumL71LsHTPpL2euBYLFx6h9HP3piy1", "stk9ApL5HeVAwPLr3TLhDXdZS8ptVu7zp6ov8HFDuMi",
             "H9vmCVd77N1HZa36eBn3UnftYmg4vQzPfm1RxabHAMER"),
    "INF": ("5oVNBeEEQvYi1cX3ir8Dx5n1P7pdxydbGF2X4TxVusJm", None, None),
    "dSOL": ("Dso1bDeDjCQxTrWHqUUi63oBvV7Mdm6WaobLbQ7gnPQ", "9mhGNSPArRMHpLDMSmxAvuoizBqtBGqYdT8WGuqgxNdn",
             "StGKGcLQoTsWzQ1tFY2bWqrdiuBhqdFE4niiAutQxQB"),
    "hSOL": ("he1iusmfkpAdwvxLNGV8Y1iSbj4rUy6yMhEA3fotn9A", "3wK2g8ZdzAH8FJ7PKr2RcvGh7V9VYson5hrVsJM5Lmws",
             "CExamod1Ai3d1N8Vh7sBjt5xbZzb2VmGMAFocf7fxCzm"),
    "vSOL": ("vSoLxydx6akxyMD9XEcPvGYNGq6Nn66oqVb3UkGkei7", "Fu9BYC6tWBo1KMKaP3CFoKfRhqv9akmy3DuYwnCyWiyC",
             "CHBNUPdjeo2N5QkZY2uAqv7TW5EbCTMsfvaskCBuxbom"),
    "JSOL": ("7Q2afV64in6N6SeZsAAB81TJzwDoD6zpqmHkzi9Dcavn", "CtMyWsrUtAwXWiGr9WjHT5fC3p3fgV8cyGpLTo2LJzG1",
             "HD93Fq3gmVh3J7euJJ5MBw8Ph3ebeMFS699JQePN4XgN"),
    "pSOL": ("pSo1f9nQXWgXibFtKf7NWYxb5enAM4qfP6UJSiXRQfL", "pSPcvR8GmG9aKDUbn9nbKYjkxt9hxMS7kF1qqKJaPqJ",
             "HV9KsS5mB4b9CFhDJVKdfxWBAomYfUk5PeUsdgMQsUrB"),
    "bbSOL": ("Bybit2vBJGhPF52GBdNaQfUJ6ZpThSgHBobjWZpLPb4B", "2aMLkB5p5gVvCwKkdSo5eZAL1WwhZbxezQr1wxiynRhq",
              "6U9CnJYCQwHUEmf4Pq4oGVKHVvD29wZvtPbFNjYmgjaF"),
    "dfdvSOL": ("sctmB7GPi5L2Q5G9tUSzXvhZ4YiDMEGcRov9KfArQpx", "pyZMBjpWsVjKANAYK5mpNbKiws2krjRPZ2N2UYCSnbP",
                "CkgQnPbuHHwSv2mNdAKH79TKSqC6jsyttK9yh4MPH6z3"),
}
# The rotation's universe, fixed in PLAN.md: the four largest LSTs by DefiLlama TVL on Dec 1 2024 (size.json)
BIG4 = ("JitoSOL", "mSOL", "bnSOL", "jupSOL")


class Client:
    """httpx with a minimum gap between requests (about one a second) and a few retries on 429 / 5xx."""

    def __init__(self, gap: float = 1.1, timeout: float = 60):
        self.c = httpx.Client(timeout=timeout, headers=UA, follow_redirects=True)
        self.gap = gap
        self.last = 0.0

    def _wait(self) -> None:
        w = self.last + self.gap - time.time()
        if w > 0:
            time.sleep(w)
        self.last = time.time()

    def _go(self, fn, *a, **kw) -> httpx.Response:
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
    """The SPL stake pool account (the same layout in Sanctum's forks): SOL per token and the fees. Borsh, read in
    order; a Fee is (denominator, numerator); FutureEpoch is a 1-byte tag then a Fee if not 0."""
    o = 258
    total, supply, last_epoch = struct.unpack_from("<QQQ", raw, o)
    o += 24 + 48                       # lockup
    o, epoch_fee = o + 16, struct.unpack_from("<QQ", raw, o)

    def future(o):
        return o + 1 + (16 if raw[o] else 0)

    def option_pk(o):
        return o + 1 + (32 if raw[o] else 0)

    def fee(o):
        d, n = struct.unpack_from("<QQ", raw, o)
        return o + 16, (n / d if d else 0.0)

    o = future(o)                       # next_epoch_fee
    o = option_pk(o)                    # preferred deposit validator
    o = option_pk(o)                    # preferred withdraw validator
    o, stake_dep = fee(o)
    o, stake_wd = fee(o)
    o = future(o)                       # next_stake_withdrawal_fee
    o += 1                              # stake_referral_fee
    o = option_pk(o)                    # sol_deposit_authority
    o, sol_dep = fee(o)
    o += 1                              # sol_referral_fee
    o = option_pk(o)                    # sol_withdraw_authority
    o, sol_wd = fee(o)
    return {"lamports": total, "supply": supply, "epoch": last_epoch, "value": total / supply if supply else None,
            "stake_deposit_fee": stake_dep, "stake_withdrawal_fee": stake_wd, "sol_deposit_fee": sol_dep,
            "sol_withdrawal_fee": sol_wd, "mgmt_fee": (epoch_fee[1] / epoch_fee[0]) if epoch_fee[0] else 0.0}


def msol_price(raw: bytes) -> tuple[float, dict]:
    """Marinade's SOL per mSOL: a u64 over 2^32 in its state account, found as the one value in a plausible range;
    after it come 7 u64s, pause_authority (32), paused (1), then delayed_unstake_fee and withdraw_stake_account_fee
    (u32, 1,000,000 = 100%) (round 8's fees.py)."""
    hits = [o for o in range(8, len(raw) - 8) if 1.2 < struct.unpack_from("<Q", raw, o)[0] / 2**32 < 1.8]
    if len(hits) != 1:
        raise ValueError(f"{len(hits)} mSOL price candidates")
    q = hits[0] + 8 + 7 * 8 + 32 + 1
    d, w = struct.unpack_from("<II", raw, q)
    fees = {"delayed_unstake_fee": d / 1e6, "withdraw_stake_account_fee": w / 1e6, "sol_deposit_fee": 0.0}
    return struct.unpack_from("<Q", raw, hits[0])[0] / 2**32, fees


def values_now(c: Client) -> dict:
    """Each LST's SOL per token now, from its own on-chain state (one getMultipleAccounts call)."""
    names = [n for n, v in LSTS.items() if v[1]]
    accs = [LSTS[n][1] for n in names] + [MARINADE_STATE, INF_STATE, LSTS["INF"][0]]
    r = c.rpc("getMultipleAccounts", [accs, {"encoding": "base64"}])
    vals = r["result"]["value"]
    out = {"slot": r["result"]["context"]["slot"], "t": time.time(), "value": {}, "fees": {}}
    for n, acc in zip(names, vals):
        if acc:
            p = parse_stake_pool(base64.b64decode(acc["data"][0]))
            out["value"][n] = p["value"]
            out["fees"][n] = {k: p[k] for k in ("stake_withdrawal_fee", "sol_withdrawal_fee", "sol_deposit_fee",
                                                 "stake_deposit_fee", "mgmt_fee")}
    out["value"]["mSOL"], out["fees"]["mSOL"] = msol_price(base64.b64decode(vals[len(names)]["data"][0]))
    st = base64.b64decode(vals[len(names) + 1]["data"][0])
    mint = base64.b64decode(vals[len(names) + 2]["data"][0])
    total_sol, supply = struct.unpack_from("<Q", st, 0)[0], struct.unpack_from("<Q", mint, 36)[0]
    out["value"]["INF"] = total_sol / supply if supply else None
    return out


def epoch_times(path: Path) -> dict[int, float]:
    """Start time (unix) of every epoch in the sampled range: the sampled first produced blocks (fetch.py times),
    linear in between (epochs last ~2.1 days and change length slowly)."""
    got = {int(e): float(t) for e, (_, t) in json.loads(Path(path).read_text()).items()}
    es = np.array(sorted(got))
    ts = np.array([got[e] for e in es])
    return {int(e): float(np.interp(e, es, ts)) for e in range(int(es[0]), int(es[-1]) + 1)}
