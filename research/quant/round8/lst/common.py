"""Shared constants and helpers for the LST discount study (research/quant/round8/lst/PLAN.md).

Every source is public and keyless; requests go out about one a second with a generic User-Agent.
"""

from __future__ import annotations

import base64
import struct
import time

import httpx

UA = {"User-Agent": "research-script"}
RPC = "https://api.mainnet-beta.solana.com"
JUP_QUOTE = "https://lite-api.jup.ag/swap/v1/quote"
SOL = "So11111111111111111111111111111111111111112"
SPL_POOL_PROGRAMS = ("SPoo1Ku8WFXoNDMHPsrGSTSG1Y47rzgn41SLUNakuHy", "SP12tWFxD9oJsVWNavTTBZvMbA6gkAmxtVgxdqvyvhY",
                     "SPMBzsVUuoHA4Jm6KunbsotaahvVikZs1JyTW6iJvbn")
MARINADE_STATE = "8szGkuLTAux9XMgZ2vtY39jVSowEcpBfFfD8hXSEqdGC"
INF_PROGRAM = "5ocnV1qiCgaQR8Jb8xWnVbApfaygJ8tNoZfgPwsgx9kx"     # Sanctum Infinity (the s-controller)

# name -> (mint, SPL stake pool account or None, Kamino main-market reserve or None)
LSTS = {
    "JitoSOL": ("J1toso1uCk3RLmjorhTtrVwY9HJ7X8V9yYac6Y7kGCPn", "Jito4APyf642JPZPx3hGc6WWJ8zPKtRbRs4P815Awbb",
                "EVbyPKrHG6WBfm4dLxLMJpUDY43cCAcHSpV3KYjKsktW"),
    "mSOL": ("mSoLzYCxHdYgdzU16g5QSh3i5K3z3KZK7ytfqcJm7So", None, "FBSyPnxtHKLBZ4UeeUyAnbtFuAmTHLtso9YtsqRDRWpM"),
    "jupSOL": ("jupSoLaHXQiZZTSfEWMTRRgpnyFm8f6sZdosWBjx93v", "8VpRhuxa7sUUepdY3kQiTmX9rS5vx4WgaXiAnXq4KCtr",
               "DGQZWCY17gGtBUgdaFs1VreJWsodkjFxndPsskwFKGpp"),
    "bSOL": ("bSo13r4TkiE4KumL71LsHTPpL2euBYLFx6h9HP3piy1", "stk9ApL5HeVAwPLr3TLhDXdZS8ptVu7zp6ov8HFDuMi",
             "H9vmCVd77N1HZa36eBn3UnftYmg4vQzPfm1RxabHAMER"),
    "INF": ("5oVNBeEEQvYi1cX3ir8Dx5n1P7pdxydbGF2X4TxVusJm", None, None),
    "dSOL": ("Dso1bDeDjCQxTrWHqUUi63oBvV7Mdm6WaobLbQ7gnPQ", "9mhGNSPArRMHpLDMSmxAvuoizBqtBGqYdT8WGuqgxNdn",
             "StGKGcLQoTsWzQ1tFY2bWqrdiuBhqdFE4niiAutQxQB"),
    "hSOL": ("he1iusmfkpAdwvxLNGV8Y1iSbj4rUy6yMhEA3fotn9A", "3wK2g8ZdzAH8FJ7PKr2RcvGh7V9VYson5hrVsJM5Lmws",
             "CExamod1Ai3d1N8Vh7sBjt5xbZzb2VmGMAFocf7fxCzm"),
    "vSOL": ("vSoLxydx6akxyMD9XEcPvGYNGq6Nn66oqVb3UkGkei7", "Fu9BYC6tWBo1KMKaP3CFoKfRhqv9akmy3DuYwnCyWiyC",
             "CHBNUPdjeo2N5QkZY2uAqv7TW5EbCTMsfvaskCBuxbom"),
    "bnSOL": ("BNso1VUJnh4zcfpZa6986Ea66P6TCp59hvtNJ8b1X85", "Hr9pzexrBge3vgmBNRR8u42CNQgBXdHm4UkUN2DH4a7r",
              "Fqjbo3L4NAyzPcy6swv1XXLm1c7tUTKWMDkjCo9mfSDq"),
    "JSOL": ("7Q2afV64in6N6SeZsAAB81TJzwDoD6zpqmHkzi9Dcavn", "CtMyWsrUtAwXWiGr9WjHT5fC3p3fgV8cyGpLTo2LJzG1",
             "HD93Fq3gmVh3J7euJJ5MBw8Ph3ebeMFS699JQePN4XgN"),
    "pSOL": ("pSo1f9nQXWgXibFtKf7NWYxb5enAM4qfP6UJSiXRQfL", "pSPcvR8GmG9aKDUbn9nbKYjkxt9hxMS7kF1qqKJaPqJ",
             "HV9KsS5mB4b9CFhDJVKdfxWBAomYfUk5PeUsdgMQsUrB"),
    "bbSOL": ("Bybit2vBJGhPF52GBdNaQfUJ6ZpThSgHBobjWZpLPb4B", "2aMLkB5p5gVvCwKkdSo5eZAL1WwhZbxezQr1wxiynRhq",
              "6U9CnJYCQwHUEmf4Pq4oGVKHVvD29wZvtPbFNjYmgjaF"),
    "dfdvSOL": ("sctmB7GPi5L2Q5G9tUSzXvhZ4YiDMEGcRov9KfArQpx", "pyZMBjpWsVjKANAYK5mpNbKiws2krjRPZ2N2UYCSnbP",
                "CkgQnPbuHHwSv2mNdAKH79TKSqC6jsyttK9yh4MPH6z3"),
}
KAMINO_MAIN = "7u3HeHxYDLhnCoErrtycNokbQYbWGzLs6JSDqGAv5PfF"
KAMINO_SOL_RESERVE = "d4A2prbA2whesmvHaL88BH6Ewn5N4bTSU2Ze8P6Bc4Q"
# Instant routes: venues that turn an LST into SOL at once at its value less a fee (a stake pool's reserve, Sanctum's
# unstake pools, Sanctum Infinity), as Jupiter labels them (swap/v1/program-id-to-label, Nov 30 2026).
INSTANT_DEXES = "Sanctum,Sanctum Reserve V2,Sanctum Infinity,VaultLiquidUnstake"


class Client:
    """httpx with a minimum gap between requests (about one a second)."""

    def __init__(self, gap: float = 1.1, timeout: float = 30):
        self.c = httpx.Client(timeout=timeout, headers=UA, follow_redirects=True)
        self.gap = gap
        self.last = 0.0

    def _wait(self) -> None:
        w = self.last + self.gap - time.time()
        if w > 0:
            time.sleep(w)
        self.last = time.time()

    def get(self, url: str, **kw) -> httpx.Response:
        self._wait()
        return self.c.get(url, **kw)

    def post(self, url: str, body: dict, **kw) -> httpx.Response:
        self._wait()
        return self.c.post(url, json=body, **kw)

    def rpc(self, method: str, params: list) -> dict:
        r = self.post(RPC, {"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
        r.raise_for_status()
        return r.json()


def parse_stake_pool(raw: bytes) -> dict:
    """The SPL stake pool account (the same layout in Sanctum's forks): SOL per token and the fees. Borsh, read in
    order; a Fee is (denominator, numerator); FutureEpoch is a 1-byte tag then a Fee if not 0. (From
    research/beyond_recorder.py, Oct 26.)"""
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
    return {"lamports": total, "supply": supply, "epoch": last_epoch, "stake_deposit_fee": stake_dep,
            "stake_withdrawal_fee": stake_wd, "sol_deposit_fee": sol_dep, "sol_withdrawal_fee": sol_wd,
            "mgmt_fee": (epoch_fee[1] / epoch_fee[0]) if epoch_fee[0] else 0.0}


def read_pools(c: Client) -> tuple[dict, int]:
    """Every SPL pool in LSTS read in one call: name -> parse_stake_pool(); and the slot."""
    names = [n for n, v in LSTS.items() if v[1]]
    r = c.rpc("getMultipleAccounts", [[LSTS[n][1] for n in names], {"encoding": "base64"}])
    out = {}
    for n, acc in zip(names, r["result"]["value"]):
        if acc:
            out[n] = parse_stake_pool(base64.b64decode(acc["data"][0]))
    return out, r["result"]["context"]["slot"]
