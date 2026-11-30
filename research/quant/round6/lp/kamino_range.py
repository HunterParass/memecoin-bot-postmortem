"""Which pool each Kamino vault uses and its current price range, read from the chain (public RPC, read-only).

The vault's strategy account holds the pool's address and its position's address; the position holds the range
(tick_lower, tick_upper). Used for the cross-check of the concentration C (PLAN.md, Amendment 4).

  python -I kamino_range.py --raw RAW <strategy> [<strategy> ...]
"""

from __future__ import annotations

import argparse
import base64
import json
import time
from pathlib import Path

import httpx

RPC = "https://api.mainnet-beta.solana.com"
UA = {"User-Agent": "research-script/1.0"}
ORCA = "whirLbMiicVdio4qvUfM5KAg6Ct8VwpYzGff3uctyCc"
RAY = "CAMMCzo5YL8w4VFF8KVHrK22GGUsp5VTaW7grrKgrWqK"
B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def b58(b: bytes) -> str:
    n = int.from_bytes(b, "big")
    s = ""
    while n:
        n, r = divmod(n, 58)
        s = B58[r] + s
    return "1" * (len(b) - len(b.lstrip(b"\0"))) + s


def rpc(c: httpx.Client, method: str, params: list) -> dict:
    time.sleep(1.1)
    r = c.post(RPC, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
    r.raise_for_status()
    return r.json()["result"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("strategies", nargs="+")
    a = ap.parse_args()
    out = Path(a.raw) / "kamino_range"
    out.mkdir(parents=True, exist_ok=True)
    res = {}
    with httpx.Client(headers=UA, timeout=60) as c:
        for s in a.strategies:
            acc = rpc(c, "getAccountInfo", [s, {"encoding": "base64"}])["value"]
            data = base64.b64decode(acc["data"][0])
            keys = []
            for off in range(8, len(data) - 31, 8):
                chunk = data[off:off + 32]
                if chunk.count(0) < 8:
                    keys.append((off, b58(chunk)))
            uniq = list(dict.fromkeys(k for _, k in keys))[:200]
            found = {"strategy": s, "pool": None, "position": None}
            for i in range(0, len(uniq), 100):
                vals = rpc(c, "getMultipleAccounts", [uniq[i:i + 100], {"encoding": "base64"}])["value"]
                for k, v in zip(uniq[i:i + 100], vals):
                    if not v:
                        continue
                    d = base64.b64decode(v["data"][0])
                    if v["owner"] == ORCA and len(d) == 653 and found["pool"] is None:
                        found["pool"] = {"dex": "orca", "address": k}
                    if v["owner"] == ORCA and len(d) == 216:
                        found["position"] = {"dex": "orca", "address": k, "whirlpool": b58(d[8:40]),
                                             "liquidity": int.from_bytes(d[72:88], "little"),
                                             "tick_lower": int.from_bytes(d[88:92], "little", signed=True),
                                             "tick_upper": int.from_bytes(d[92:96], "little", signed=True)}
                    if v["owner"] == RAY and len(d) == 1544 and found["pool"] is None:
                        found["pool"] = {"dex": "raydium", "address": k}
                    if v["owner"] == RAY and len(d) == 281:
                        found["position"] = {"dex": "raydium", "address": k, "pool": b58(d[41:73]),
                                             "tick_lower": int.from_bytes(d[73:77], "little", signed=True),
                                             "tick_upper": int.from_bytes(d[77:81], "little", signed=True),
                                             "liquidity": int.from_bytes(d[81:97], "little")}
            res[s] = found
            print(json.dumps(found))
    (out / "ranges.json").write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
