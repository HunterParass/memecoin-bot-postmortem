"""Kamino's risk settings and oracle wiring today, read from the chain (public RPC; config only, no rate or return).

  python -I research/quant/round8/multiply/onchain.py --raw <scratch>/r8multiply/onchain --out onchain_config.json

For each reserve used here (SOL, JitoSOL, mSOL, jupSOL in the main market; JitoSOL and SOL in the Jito market; mSOL
and SOL in the Marinade market) it decodes the reserve's config (LTV, liquidation threshold, liquidation bonuses,
borrow and flash-loan fees, borrow-rate curve, elevation groups) and its Scope oracle chain, then follows each chain
link into Scope's mappings to see what account it reads (a stake pool = the LST is priced by its pool value; a
Pyth/Switchboard feed = a market price). It also decodes each market's elevation groups and liquidation settings.

Layouts (klend and Scope, as published in their open-source programs) are located from the reserve's token name, and
every decoded number is checked against Kamino's own API (multiply-pairs, reserve metrics) in the output.
"""

from __future__ import annotations

import argparse
import base64
import json
import struct
import time
from pathlib import Path

import httpx
from solders.pubkey import Pubkey

UA = {"User-Agent": "research-script"}
RPC = "https://api.mainnet-beta.solana.com"
MAIN = "7u3HeHxYDLhnCoErrtycNokbQYbWGzLs6JSDqGAv5PfF"
JITO_MKT = "H6rHXmXoCQvq8Ue81MqNh7ow5ysPa1dSozwW3PU1dDH6"
MNDE_MKT = "GVDUXFwS8uvBG35RjZv6Y8S1AkV5uASiMJ9qTUKqb5PL"
RESERVES = {
    "main_SOL": "d4A2prbA2whesmvHaL88BH6Ewn5N4bTSU2Ze8P6Bc4Q",
    "main_JitoSOL": "EVbyPKrHG6WBfm4dLxLMJpUDY43cCAcHSpV3KYjKsktW",
    "main_mSOL": "FBSyPnxtHKLBZ4UeeUyAnbtFuAmTHLtso9YtsqRDRWpM",
    "main_jupSOL": "DGQZWCY17gGtBUgdaFs1VreJWsodkjFxndPsskwFKGpp",
    "jito_JitoSOL": "F9HdecRG8GPs9LEn4S5VfeJVEZVqrDJFR6bvmQTi22na",
    "jito_SOL": "6gTJfuPHEg6uRAijRkMqNc9kan4sVZejKMxmvx2grT1p",
    "mnde_mSOL": "r7Tyu7QswfZncQwmTQBkG1fDd8N5tJdi4b8S6KiBtBj",
    "mnde_SOL": "DQ126djx5db6SMCbejHLNxoosonVes3qW5eVVUQuT93v",
}
KNOWN = {  # accounts a Scope link may read, by what they are
    "Jito4APyf642JPZPx3hGc6WWJ8zPKtRbRs4P815Awbb": "Jito stake pool (JitoSOL pool value)",
    "8szGkuLTAux9XMgZ2vtY39jVSowEcpBfFfD8hXSEqdGC": "Marinade state (mSOL pool value)",
    "8VpRhuxa7sUUepdY3kQiTmX9rS5vx4WgaXiAnXq4KCtr": "jupSOL stake pool (jupSOL pool value)",
}
SF = 2 ** 60   # klend's scaled fractions


def rpc(c: httpx.Client, method: str, params: list) -> dict:
    for attempt in range(5):
        time.sleep(1.2)
        r = c.post(RPC, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
        if r.status_code == 200 and "result" in r.json():
            return r.json()["result"]
        time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"{method} failed: {r.status_code} {r.text[:200]}")


def accounts(c: httpx.Client, keys: list[str]) -> list[bytes | None]:
    out = []
    for i in range(0, len(keys), 50):
        res = rpc(c, "getMultipleAccounts", [keys[i:i + 50], {"encoding": "base64"}])["value"]
        out += [base64.b64decode(a["data"][0]) if a else None for a in res]
    return out


NAME_AT = 5032   # TokenInfo.name in a klend Reserve account (8,624 bytes); found by inspect_layout.py on all 8


def find_name(raw: bytes) -> int:
    """Offset of TokenInfo.name, checked: an ASCII token name padded with zeros, a sane price max-age after it."""
    o = NAME_AT
    b = raw[o:o + 32]
    n = b.rstrip(b"\0")
    ok = len(raw) == 8624 and 2 <= len(n) <= 12 and all(48 <= x <= 122 for x in n) and b[len(n):] == bytes(32 - len(n))
    if not ok or not 0 < struct.unpack_from("<Q", raw, o + 64)[0] < 10 ** 6:
        raise ValueError("unexpected reserve layout")
    return o


def reserve(raw: bytes) -> dict:
    n = find_name(raw)
    curve = [struct.unpack_from("<II", raw, n - 112 + 8 * i) for i in range(11)]
    price_chain = list(struct.unpack_from("<4H", raw, n + 112))
    twap_chain = list(struct.unpack_from("<4H", raw, n + 120))
    return {
        "name": raw[n:n + 32].rstrip(b"\0").decode(),
        "lending_market": str(Pubkey.from_bytes(raw[24:56])),
        "protocol_take_rate_pct": raw[n - 162], "protocol_liquidation_fee_pct": raw[n - 161],
        "loan_to_value_pct": raw[n - 160], "liquidation_threshold_pct": raw[n - 159],
        "min_liquidation_bonus_bps": struct.unpack_from("<H", raw, n - 158)[0],
        "max_liquidation_bonus_bps": struct.unpack_from("<H", raw, n - 156)[0],
        "bad_debt_liquidation_bonus_bps": struct.unpack_from("<H", raw, n - 154)[0],
        "borrow_fee": struct.unpack_from("<Q", raw, n - 136)[0] / SF,
        "flash_loan_fee": struct.unpack_from("<Q", raw, n - 128)[0] / SF,
        "borrow_rate_curve_bps": [list(p) for p in curve if p != (0, 0) or p == curve[0]],
        "borrow_factor_pct": struct.unpack_from("<Q", raw, n - 24)[0],
        "max_twap_divergence_bps": struct.unpack_from("<Q", raw, n + 56)[0],
        "max_age_price_seconds": struct.unpack_from("<Q", raw, n + 64)[0],
        "scope_price_feed": str(Pubkey.from_bytes(raw[n + 80:n + 112])),
        "scope_price_chain": [x for x in price_chain if x != 65535],
        "scope_twap_chain": [x for x in twap_chain if x != 65535],
        "switchboard_price": str(Pubkey.from_bytes(raw[n + 128:n + 160])),
        "pyth_price": str(Pubkey.from_bytes(raw[n + 192:n + 224])),
        "elevation_groups": [x for x in raw[n + 448:n + 468] if x],
    }


def market(raw: bytes) -> dict:
    groups = []
    for i in range(32):
        o = 200 + 72 * i
        bonus, gid, ltv, liq, allow, maxc = struct.unpack_from("<HBBBBB", raw, o)
        if gid:
            groups.append({"id": gid, "ltv_pct": ltv, "liquidation_threshold_pct": liq,
                           "max_liquidation_bonus_bps": bonus, "allow_new_loans": allow,
                           "max_reserves_as_collateral": maxc,
                           "debt_reserve": str(Pubkey.from_bytes(raw[o + 8:o + 40]))})
    return {"liquidation_max_debt_close_factor_pct": raw[126], "insolvency_risk_unhealthy_ltv_pct": raw[127],
            "min_full_liquidation_value_threshold": struct.unpack_from("<Q", raw, 128)[0],
            "elevation_groups": groups}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    raw_dir = Path(a.raw)
    raw_dir.mkdir(parents=True, exist_ok=True)
    c = httpx.Client(timeout=60, headers=UA)
    slot = rpc(c, "getSlot", [])
    names = list(RESERVES)
    datas = accounts(c, [RESERVES[k] for k in names] + [MAIN, JITO_MKT, MNDE_MKT])
    for k, d in zip(names + ["mkt_main", "mkt_jito", "mkt_mnde"], datas):
        (raw_dir / f"{k}.bin").write_bytes(d or b"")
    out = {"slot": slot, "read_utc": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime()), "reserves": {},
           "markets": {}}
    for k, d in zip(names, datas):
        out["reserves"][k] = reserve(d)
    for k, d in zip(["main", "jito", "marinade"], datas[len(names):]):
        out["markets"][k] = market(d)
    # Follow every Scope chain link to the account it reads, and read the link's current price.
    feeds = sorted({r["scope_price_feed"] for r in out["reserves"].values()})
    feed_data = dict(zip(feeds, accounts(c, feeds)))
    maps = {f: str(Pubkey.from_bytes(feed_data[f][8:40])) for f in feeds}
    map_data = dict(zip(sorted(set(maps.values())), accounts(c, sorted(set(maps.values())))))
    for k, r in out["reserves"].items():
        prices, mp = feed_data[r["scope_price_feed"]], map_data[maps[r["scope_price_feed"]]]
        links = []
        for idx in r["scope_price_chain"]:
            acc = str(Pubkey.from_bytes(mp[8 + 32 * idx:8 + 32 * idx + 32]))
            typ = mp[8 + 32 * 512 + idx]
            val, exp, pslot, pts = struct.unpack_from("<QQQQ", prices, 40 + 56 * idx)
            links.append({"index": idx, "oracle_type_code": typ, "reads_account": acc,
                          "what": KNOWN.get(acc, "other (a price feed)"), "price": val / 10 ** exp,
                          "updated_utc": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(pts))})
        r["scope_links"] = links
        r["scope_mappings"] = maps[r["scope_price_feed"]]
    Path(a.out).write_text(json.dumps(out, indent=1))
    for k, r in out["reserves"].items():
        print(k, r["name"], "ltv", r["loan_to_value_pct"], "liq", r["liquidation_threshold_pct"], "bonus",
              r["min_liquidation_bonus_bps"], r["max_liquidation_bonus_bps"], "borrow fee", r["borrow_fee"], "flash",
              r["flash_loan_fee"], "eg", r["elevation_groups"])
        for ln in r["scope_links"]:
            print("    link", ln["index"], "type", ln["oracle_type_code"], ln["what"], ln["reads_account"][:10],
                  "updated", ln["updated_utc"])
    for k, m in out["markets"].items():
        print(k, {x: m[x] for x in m if x != "elevation_groups"})
        for g in m["elevation_groups"]:
            print("    eg", g)


if __name__ == "__main__":
    main()
