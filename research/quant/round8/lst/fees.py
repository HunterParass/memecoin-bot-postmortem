"""Read each LST's redemption fees from its stake pool account (public RPC), before any price is read.

  python -I research/quant/round8/lst/fees.py --out research/quant/round8/lst/fees.json

Checks each pool account's mint (offset 162) against the LST's mint; finds pools not yet listed with
getProgramAccounts (memcmp on the mint); writes the fee schedule only (no prices, no SOL values).
"""

from __future__ import annotations

import argparse
import base64
import json
import struct
import sys
import time
from pathlib import Path

from solders.pubkey import Pubkey

sys.path.insert(0, str(Path(__file__).resolve().parent))      # -I drops the script's folder; add it back
from common import INF_PROGRAM, LSTS, MARINADE_STATE, SPL_POOL_PROGRAMS, Client, parse_stake_pool  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    c = Client(gap=1.2)
    out = {"read_at_utc": time.strftime("%Y-%m-%d %H:%M", time.gmtime()), "pools": {}}
    pools = {n: v[1] for n, v in LSTS.items() if v[1]}
    # find pools not listed (e.g. dfdvSOL) by the pool_mint field at offset 162
    for n, (mint, pool, _) in LSTS.items():
        if pool or n in ("mSOL", "INF"):
            continue
        for prog in SPL_POOL_PROGRAMS:
            r = c.rpc("getProgramAccounts", [prog, {"encoding": "base64", "dataSlice": {"offset": 0, "length": 0},
                                                    "filters": [{"memcmp": {"offset": 162, "bytes": mint}}]}])
            hits = [x["pubkey"] for x in r.get("result", [])]
            if hits:
                pools[n] = hits[0]
                out["pools"].setdefault(n, {})["found_in_program"] = prog
                break
    names = list(pools)
    r = c.rpc("getMultipleAccounts", [[pools[n] for n in names], {"encoding": "base64"}])
    for n, acc in zip(names, r["result"]["value"]):
        raw = base64.b64decode(acc["data"][0])
        mint = str(Pubkey.from_bytes(raw[162:194]))
        p = parse_stake_pool(raw)
        out["pools"].setdefault(n, {}).update({
            "pool": pools[n], "owner_program": acc["owner"], "mint_ok": mint == LSTS[n][0],
            "stake_withdrawal_fee": p["stake_withdrawal_fee"], "sol_withdrawal_fee": p["sol_withdrawal_fee"],
            "sol_deposit_fee": p["sol_deposit_fee"], "stake_deposit_fee": p["stake_deposit_fee"],
            "mgmt_fee": p["mgmt_fee"]})
    # Marinade's state (Anchor): msol_price is a u64 over 2^32; after it come 7 u64s, pause_authority (32), paused (1),
    # then delayed_unstake_fee and withdraw_stake_account_fee (u32 bp-cents: 1,000,000 = 100%) and the enabled flag
    r = c.rpc("getAccountInfo", [MARINADE_STATE, {"encoding": "base64"}])
    raw = base64.b64decode(r["result"]["value"]["data"][0])
    hits = [o for o in range(8, len(raw) - 8) if 1.3 < struct.unpack_from("<Q", raw, o)[0] / 2**32 < 1.6]
    if len(hits) == 1:
        q = hits[0] + 8 + 7 * 8 + 32 + 1
        d, w = struct.unpack_from("<II", raw, q)
        out["pools"]["mSOL"] = {"pool": MARINADE_STATE, "delayed_unstake_fee": d / 1e6,
                                "withdraw_stake_account_fee": w / 1e6, "withdraw_stake_account_enabled": raw[q + 8]}
    else:
        out["pools"]["mSOL"] = {"pool": MARINADE_STATE, "parse_error": f"{len(hits)} price candidates"}
    # Sanctum Infinity's pool state (PDA "state"): only that it exists and its size here
    st, _ = Pubkey.find_program_address([b"state"], Pubkey.from_string(INF_PROGRAM))
    r = c.rpc("getAccountInfo", [str(st), {"encoding": "base64"}])
    v = r["result"]["value"]
    out["inf_state"] = {"address": str(st), "found": bool(v), "len": len(base64.b64decode(v["data"][0])) if v else 0}
    with open(a.out, "w") as f:
        json.dump(out, f, indent=1)
    for n, p in out["pools"].items():
        print(n, {k: (round(x * 1e4, 2) if isinstance(x, float) else x) for k, x in p.items()})
    print("fees in bps; INF state:", out["inf_state"])


if __name__ == "__main__":
    main()
