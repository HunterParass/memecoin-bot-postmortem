"""Other launchpads on Solana: graduation counts, configs, and who trades a pool right after it graduates (Nov 6;
research/LAUNCHPADS_NOV06.md).

pump.fun's BOOST shows up on-chain as ONE wallet (HTVZ...) that signs ~29 buys into every new pool at a fixed rhythm.
A launchpad with a BOOST-like flow would show the same: one fee payer on many freshly graduated pools. This reads, for
Raydium LaunchLab (bonk.fun, StonkFun and ~5,000 other "platforms") and Meteora's Dynamic Bonding Curve (Bags, Jupiter
Studio, Moonshot, Believe and others):

  configs    LaunchLab's global configs (fees, the migration wallet) and the named platforms (fee, LP burn/lock split)
  signers    the migration wallet's rate (graduations a day), then for N graduations spread over its last 1,000
             transactions: the new pool's transactions in the first 400 s, and the fee payer of up to 30 of them
  dbc-partners  for N of Meteora's keeper's migrations: which partner (launchpad) and quote, and the raise needed

  python research/launchpad_probe.py configs
  python research/launchpad_probe.py signers launchlab 8
  python research/launchpad_probe.py signers dbc 8
  python research/launchpad_probe.py dbc-partners dbc 40

Mechanism only: counts, configs and signers. No prices, no pool reserves, no returns. Read-only, public RPC, at most
~1.5 requests a second (--gap).
"""

from __future__ import annotations

import argparse
import base64
import collections
import hashlib
import json
import struct
import sys
import time
import urllib.request

import base58

RPC = "https://api.mainnet-beta.solana.com"
LAUNCHLAB = "LanMV9sAd7wArD4vJFi2qDdfnVhFxYSUg6eADduJ3uj"
CPMM = "CPMMoo8L3F4NbTegBCKVNunggL7H1ZpdTHKxQB5qKP1C"
DBC = "dbcij3LWUppWqq96dh6gJWwBifmcGfLSB5D4DuSMaqN"
DAMM2 = "cpamdpZCGKUy5JxQXB4dcpGPiikHawvSWAd6mEn1sGG"
MIGRATORS = {
    "launchlab": ("RAYpQbFNq9i3mu6cKpTKKRwwHFDeK5AuZz8xvxUrCgw", CPMM),   # GlobalConfig.migrate_to_cpswap_wallet
    "dbc": ("9rpVELNUXLoMjAcc19UCVLJ73xjXNoYKENvRMHcci2V2", DAMM2),        # Meteora's mainnet keeper (its docs)
}
POOL_SIZES = {637, 1112}   # a Raydium CPMM PoolState, a Meteora DAMM v2 Pool
WINDOW = 400               # seconds after the migration (BOOST's buyback ends ~330 s)
PER_POOL = 30
_last = [0.0]
GAP = [0.7]


def call(method: str, params: list, tries: int = 10):
    err = None
    for i in range(tries):
        wait = GAP[0] - (time.time() - _last[0])
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
        req = urllib.request.Request(RPC, data=body, headers={"content-type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                d = json.loads(r.read())
        except Exception as e:  # noqa: BLE001  (429s, timeouts: back off and retry)
            err = e
            time.sleep(min(60, 5 * 2 ** i))
            continue
        if "error" in d:
            err = d["error"]
            if "429" not in str(err) and "Too many" not in str(err):
                break
            time.sleep(min(60, 5 * 2 ** i))
            continue
        return d.get("result")
    raise RuntimeError(f"{method}: {err}")


def disc(name: str) -> bytes:
    return hashlib.sha256(f"account:{name}".encode()).digest()[:8]


def pk(raw: bytes, off: int) -> str:
    return base58.b58encode(raw[off:off + 32]).decode()


def u64(raw: bytes, off: int) -> int:
    return struct.unpack_from("<Q", raw, off)[0]


def gpa(program: str, name: str) -> list[dict]:
    flt = [{"memcmp": {"offset": 0, "bytes": base58.b58encode(disc(name)).decode()}}]
    return call("getProgramAccounts", [program, {"encoding": "base64", "filters": flt}]) or []


# Borsh offsets from raydium-io/raydium-idl raydium_launchpad.json (v0.2.0), checked on the live accounts Nov 6.
def global_config(raw: bytes) -> dict:
    return {"curve_type": raw[16], "migrate_fee": u64(raw, 19), "trade_fee_rate": u64(raw, 27),
            "min_quote_fund_raising": u64(raw, 75), "quote_mint": pk(raw, 83), "migrate_to_cpswap_wallet": pk(raw, 211)}


def platform_config(raw: bytes) -> dict:
    o = 8 + 8 + 32 + 32   # epoch, platform_fee_wallet, platform_nft_wallet
    name = raw[o + 32:o + 96].split(b"\0")[0].decode("utf8", "replace")
    return {"fee_wallet": pk(raw, 16), "platform_scale": u64(raw, o), "creator_scale": u64(raw, o + 8),
            "burn_scale": u64(raw, o + 16), "fee_rate": u64(raw, o + 24), "name": name,
            "creator_fee_rate": u64(raw, o + 96 + 256 + 256 + 32)}


def pool_state(raw: bytes) -> dict:
    return {"status": raw[17], "migrate_type": raw[20], "total_quote_fund_raising": u64(raw, 69),
            "platform_config": pk(raw, 173), "quote_mint": pk(raw, 237)}


def configs() -> None:
    gc = [global_config(base64.b64decode(a["account"]["data"][0])) for a in gpa(LAUNCHLAB, "GlobalConfig")]
    print(f"LaunchLab global configs: {len(gc)} (one a quote mint)")
    print("  migration wallets:", dict(collections.Counter(g["migrate_to_cpswap_wallet"] for g in gc)))
    print("  protocol trade fee (per 1e6):", dict(collections.Counter(g["trade_fee_rate"] for g in gc)))
    for g in gc:
        if g["quote_mint"] == "So11111111111111111111111111111111111111112":
            print("  SOL config:", json.dumps(g))
    pc = [platform_config(base64.b64decode(a["account"]["data"][0])) | {"address": a["pubkey"]}
          for a in gpa(LAUNCHLAB, "PlatformConfig")]
    print(f"LaunchLab platform configs: {len(pc)}; most common names:",
          collections.Counter(p["name"] for p in pc).most_common(8))


def owners(addrs: list[str]) -> dict[str, tuple[str | None, int | None]]:
    out: dict[str, tuple[str | None, int | None]] = {}
    for i in range(0, len(addrs), 100):
        opt = {"encoding": "base64", "dataSlice": {"offset": 0, "length": 0}}
        res = call("getMultipleAccounts", [addrs[i:i + 100], opt])
        for a, v in zip(addrs[i:i + 100], (res or {}).get("value") or []):
            out[a] = ((v or {}).get("owner"), (v or {}).get("space"))
    return out


def keys(tx: dict) -> list[str]:
    msg = tx["transaction"]["message"]
    loaded = tx["meta"].get("loadedAddresses") or {}
    return list(msg["accountKeys"]) + list(loaded.get("writable") or []) + list(loaded.get("readonly") or [])


def get_tx(sig: str) -> dict | None:
    return call("getTransaction", [sig, {"encoding": "json", "maxSupportedTransactionVersion": 1}])


def window(pool: str, t0: int) -> list[dict]:
    got, before = [], None
    for _ in range(6):
        page = call("getSignaturesForAddress", [pool, {"limit": 1000, **({"before": before} if before else {})}]) or []
        if not page:
            break
        got += page
        before = page[-1]["signature"]
        if (page[-1].get("blockTime") or 0) <= t0:
            break
    return sorted((s for s in got if s.get("blockTime") and t0 <= s["blockTime"] <= t0 + WINDOW),
                  key=lambda s: s["slot"])


def signers(kind: str, n: int) -> None:
    migrator, new_prog = MIGRATORS[kind]
    sigs = [s for s in call("getSignaturesForAddress", [migrator, {"limit": 1000}]) or []
            if s.get("err") is None and s.get("blockTime")]
    span_h = (sigs[0]["blockTime"] - sigs[-1]["blockTime"]) / 3600
    print(f"{kind}: {migrator[:8]} signed {len(sigs)} successful transactions in {span_h:.1f} h "
          f"(~{len(sigs) / max(span_h, 1e-9) * 24:.0f} a day)")
    old = [s for s in sigs if time.time() - s["blockTime"] > WINDOW + 120]
    by_payer: dict[str, set[str]] = collections.defaultdict(set)
    for s in old[:: max(1, len(old) // n)][:n]:
        tx = get_tx(s["signature"])
        if not tx:
            continue
        ks = keys(tx)
        own = owners(sorted(set(ks)))
        row = {"t": time.strftime("%m-%d %H:%M", time.gmtime(s["blockTime"]))}
        if kind == "launchlab":
            for k in ks:
                if own.get(k, (None,))[0] == LAUNCHLAB and own[k][1] and own[k][1] > 300:
                    acc = (call("getAccountInfo", [k, {"encoding": "base64"}]) or {}).get("value")
                    raw = base64.b64decode(acc["data"][0]) if acc else b""
                    if raw[:8] == disc("PoolState"):
                        p = pool_state(raw)
                        row.update(raised=p["total_quote_fund_raising"], quote=p["quote_mint"][:6],
                                   platform=p["platform_config"][:8], migrate_type=p["migrate_type"])
        pools = [k for k in ks if own.get(k, (None,))[0] == new_prog and own[k][1] in POOL_SIZES]
        if not pools:
            print(json.dumps(row | {"note": "no pool account (not a migration)"}), flush=True)
            continue
        w = window(pools[0], s["blockTime"])
        step = max(1, len(w) // PER_POOL)
        payers = collections.Counter()
        for x in w[::step][:PER_POOL]:
            t = get_tx(x["signature"])
            if t:
                payers[keys(t)[0]] += 1
        for p in payers:
            by_payer[p].add(pools[0])
        row.update(pool=pools[0][:8], txs_in_400s=len(w), sampled=sum(payers.values()), payers=len(payers),
                   top=[(p[:6], c) for p, c in payers.most_common(3)])
        print(json.dumps(row), flush=True)
    multi = {p: len(ps) for p, ps in by_payer.items() if len(ps) >= 2}
    print("fee payers seen on 2+ of these pools (a platform agent would be here):", multi or "none")


# Meteora DBC zero-copy layouts (programs/dynamic-bonding-curve/src/state, d231832): VirtualPool is 8 + 416 bytes, its
# config key after the 64-byte volatility tracker; PoolConfig keeps the quote mint, the partner (fee claimer) and the
# migration threshold at fixed offsets.
def dbc_partners(n: int) -> None:
    migrator, _ = MIGRATORS["dbc"]
    sigs = [s for s in call("getSignaturesForAddress", [migrator, {"limit": 1000}]) or []
            if s.get("err") is None and s.get("blockTime")]
    partners: collections.Counter = collections.Counter()
    quotes: collections.Counter = collections.Counter()
    seen: set[str] = set()
    for s in sigs[:: max(1, len(sigs) // n)][:n]:
        tx = get_tx(s["signature"])
        if not tx:
            continue
        ks = keys(tx)
        own = owners(sorted(set(ks)))
        pools = [k for k in ks if own.get(k, (None,))[0] == DBC and own[k][1] == 424 and k not in seen]
        if not pools:
            continue
        seen.add(pools[0])
        acc = (call("getAccountInfo", [pools[0], {"encoding": "base64", "dataSlice": {"offset": 72, "length": 32}}])
               or {}).get("value")
        cfg = base58.b58encode(base64.b64decode(acc["data"][0])).decode() if acc else None
        craw = (call("getAccountInfo", [cfg, {"encoding": "base64", "dataSlice": {"offset": 0, "length": 272}}])
                or {}).get("value") if cfg else None
        if not craw:
            continue
        c = base64.b64decode(craw["data"][0])
        partners[pk(c, 40)] += 1
        quotes[(pk(c, 8)[:6], u64(c, 264))] += 1
    print(f"DBC migrations sampled: {sum(partners.values())} (from the keeper's last {len(sigs)} transactions)")
    print("  by partner (fee claimer):", partners.most_common(10))
    print("  by (quote mint, migration threshold in its units):", quotes.most_common(10))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["configs", "signers", "dbc-partners"])
    ap.add_argument("kind", nargs="?", choices=sorted(MIGRATORS), default="launchlab")
    ap.add_argument("n", nargs="?", type=int, default=8)
    ap.add_argument("--gap", type=float, default=0.7, help="seconds between requests")
    args = ap.parse_args()
    GAP[0] = args.gap
    if args.what == "configs":
        configs()
    elif args.what == "dbc-partners":
        dbc_partners(args.n)
    else:
        signers(args.kind, args.n)


if __name__ == "__main__":
    sys.exit(main())
