"""Read-only probes for predictable buyers and sellers outside BOOST (Nov 6; research/MECHANICAL_FLOWS_NOV06.md).

Mechanism data only: who buys or sells, how much, how often, when it falls due. No prices or returns are computed,
and nothing reads pump.fun's own venues or the bot's journal. Public endpoints, no key, paced well under their limits
(the public Solana RPC at ~1.4 requests a second, GeckoTerminal at one request every 12 s).

  python research/mechanical_flows_probe.py dca
      Jupiter's legacy DCA program (DCA265...): every order account (one ~17 MB getProgramAccounts read), decoded;
      the live orders (input left, next cycle not in the past) by size, frequency and tokens.

  python research/mechanical_flows_probe.py locks [--ahead 60] [--back 180] [--liquidity]
      Jupiter Lock (LocpQ...): every vesting escrow's schedule (one ~130 MB sliced getProgramAccounts read), the cliffs
      falling due in the next --ahead days and the last --back days, grouped by token and day as a share of supply;
      --liquidity adds each token's DEX reserve and 24 h volume today (GeckoTerminal).

  python research/mechanical_flows_probe.py scan --top 20 | MINT [MINT ...]
      GeckoTerminal's last 300 trade prints (each US$100+) in the --top busiest Solana pools after pump.fun's venues,
      pump.fun's coins and stable pairs are left out (paging on until that many remain),
      or in each listed token's two largest pools: wallets with 5+ buys, how regular their timing and size are, and a
      buy's size against the pool's reserve. "regular" = gaps' and sizes' coefficients of variation under 0.5 / 0.25.

--from-file PATH reuses a saved getProgramAccounts answer for dca and locks (the raw JSON-RPC reply).
"""

from __future__ import annotations

import argparse
import base64
import json
import statistics
import struct
import time
import urllib.request
from collections import Counter, defaultdict

RPC = "https://api.mainnet-beta.solana.com"
GT = "https://api.geckoterminal.com/api/v2/networks/solana"
DCA_PROGRAM = "DCA265Vj8a9CEuX1eb1LWRnDT7uK6q1xMipnNyatn23M"
LOCK_PROGRAM = "LocpQgucEQHbqNABEYvBvwoxCPsSbG91A1QaQhQQqjn"
SOL = "So11111111111111111111111111111111111111112"
USD = {"EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v", "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"}
B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
DAY = 86400


def b58(b: bytes) -> str:
    n = int.from_bytes(b, "big")
    s = ""
    while n:
        n, r = divmod(n, 58)
        s = B58[r] + s
    return "1" * (len(b) - len(b.lstrip(b"\0"))) + s


def _get(req: urllib.request.Request, timeout: float, tries: int = 4, wait: float = 20.0):
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.load(r)
        except Exception as e:  # noqa: BLE001 - a probe reports and retries any network failure
            print(f"  retry {attempt + 1}: {e}", flush=True)
            time.sleep(wait)
    return None


def rpc(method: str, params: list, timeout: float = 120.0):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    out = _get(urllib.request.Request(RPC, body, {"content-type": "application/json"}), timeout, wait=5.0)
    time.sleep(0.7)
    return (out or {}).get("result")


def gt(path: str):
    req = urllib.request.Request(GT + path, headers={"accept": "application/json", "user-agent": "research"})
    out = _get(req, 30.0, tries=3, wait=40.0)
    time.sleep(12)
    return out or {"data": []}


def program_accounts(program: str, size: int, data_slice: dict | None, path: str | None) -> list:
    if path:
        return json.load(open(path))["result"]
    cfg = {"encoding": "base64", "filters": [{"dataSize": size}]}
    if data_slice:
        cfg["dataSlice"] = data_slice
    return rpc("getProgramAccounts", [program, cfg], timeout=600.0) or []


def dca_rows(path: str | None) -> list[dict]:
    """Legacy DCA account (289 bytes): user, input mint, output mint, idx, next_cycle_at, in_deposited,
    in_withdrawn, out_withdrawn, in_used, out_received, in_amount_per_cycle, cycle_frequency, ..., created_at."""
    rows = []
    for a in program_accounts(DCA_PROGRAM, 289, None, path):
        raw = base64.b64decode(a["account"]["data"][0])
        inm, outm = b58(raw[40:72]), b58(raw[72:104])
        _, nxt, dep, wd, _, used, _, per, freq, _ = struct.unpack_from("<QqQQQQQQqQ", raw, 104)
        created = struct.unpack_from("<q", raw, 280)[0]
        rows.append(dict(inm=inm, outm=outm, nxt=nxt, left=dep - wd - used, per=per, freq=freq, created=created))
    return rows


def dca_live(rows: list[dict], now: float) -> list[dict]:
    return [r for r in rows if r["left"] > 0 and r["nxt"] > now - 3600]


def dca(path: str | None) -> None:
    now = time.time()
    rows = dca_rows(path)
    live = dca_live(rows, now)
    print(f"{len(rows)} order accounts; {len(live)} live (input left, next cycle within the last hour or later); "
          f"{sum(r['created'] > now - 30 * DAY for r in rows)} created in the last 30 days")

    def usd(r: dict, amount: int) -> float | None:
        return amount / 1e6 if r["inm"] in USD else None

    priced = sorted(((usd(r, r["per"]), r) for r in live if usd(r, r["per"]) is not None), key=lambda x: -x[0])
    print(f"USDC/USDT-funded live orders: {len(priced)}, US${sum(u for u, _ in priced):,.0f} a cycle in all; "
          f"SOL-funded: {sum(r['inm'] == SOL for r in live)}")
    for u, r in priced[:10]:
        print(f"  US${u:8,.0f} every {r['freq'] / 3600:7.1f} h into {r['outm'][:12]}..., "
              f"US${usd(r, r['left']):,.0f} left")
    print("live orders' cycle lengths (s):", Counter(r["freq"] for r in live).most_common(6))


def locks(path: str | None, ahead: float, back: float, liquidity: bool) -> None:
    """Jupiter Lock VestingEscrow (296 bytes): recipient 8, token_mint 40, creator 72, base 104, flags 136-143, then
    from byte 144: cliff_time, frequency, cliff_unlock_amount, amount_per_period, number_of_period,
    total_claimed_amount, vesting_start_time, cancelled_at (u64 each)."""
    now = time.time()
    sched = {}
    for a in program_accounts(LOCK_PROGRAM, 296, {"offset": 144, "length": 64}, path):
        cliff, _, cliff_amt, *_, cancelled = struct.unpack("<8Q", base64.b64decode(a["account"]["data"][0]))
        if cliff_amt and not cancelled:
            sched[a["pubkey"]] = (cliff, cliff_amt)
    print(f"{len(sched)} live escrows with a cliff amount")
    for label, lo, hi in (("due", now, now + ahead * DAY), ("past", now - back * DAY, now)):
        keys = [k for k, (c, _) in sched.items() if lo <= c < hi]
        mint_of = {}
        for i in range(0, len(keys), 100):
            res = rpc("getMultipleAccounts", [keys[i:i + 100], {"encoding": "base64",
                                                               "dataSlice": {"offset": 40, "length": 32}}])
            for k, acc in zip(keys[i:i + 100], (res or {}).get("value") or []):
                if acc:
                    mint_of[k] = b58(base64.b64decode(acc["data"][0]))
        events: dict = defaultdict(int)
        for k, m in mint_of.items():
            cliff, amount = sched[k]
            events[(m, time.strftime("%Y-%m-%d", time.gmtime(cliff)))] += amount
        mints = sorted({m for m, _ in events})
        supply = {}
        for i in range(0, len(mints), 100):
            res = rpc("getMultipleAccounts", [mints[i:i + 100], {"encoding": "base64",
                                                                "dataSlice": {"offset": 36, "length": 8}}])
            for m, acc in zip(mints[i:i + 100], (res or {}).get("value") or []):
                if acc and len(base64.b64decode(acc["data"][0])) == 8:
                    supply[m] = struct.unpack("<Q", base64.b64decode(acc["data"][0]))[0]
        big = [(m, d, amt / supply[m]) for (m, d), amt in events.items() if supply.get(m) and amt / supply[m] >= 0.01]
        print(f"{label}: {len(keys)} escrows, {len(mints)} tokens, {len(events)} token-days; "
              f"{len(big)} token-days of 1%+ of supply, {sum(s >= 0.05 for *_, s in big)} of 5%+")
        if liquidity and big:
            info = {}
            uniq = sorted({m for m, *_ in big})
            for i in range(0, len(uniq), 30):
                for t in gt("/tokens/multi/" + ",".join(uniq[i:i + 30]))["data"]:
                    x = t["attributes"]
                    info[x["address"]] = (x["symbol"], float(x.get("total_reserve_in_usd") or 0),
                                          float((x.get("volume_usd") or {}).get("h24") or 0))
            deep = sorted((info[m][1], d, info[m][0], s, info[m][2]) for m, d, s in big if m in info)
            print(f"  with US$100k+ of DEX reserve today: {sum(r >= 1e5 for r, *_ in deep)}; "
                  f"US$1M+: {sum(r >= 1e6 for r, *_ in deep)}")
            for r, d, sym, s, v in reversed(deep[-10:]):
                print(f"    {d} {sym:>10} {100 * s:5.1f}% of supply, reserve US${r:,.0f}, 24 h volume US${v:,.0f}")


def scan(mints: list[str], top: int) -> None:
    for r in scan_rows(mints, top):
        regular = [f"{w['wallet'][:6]}: {w['buys']} buys ~{w['gap_s']:.0f} s apart, ~US${w['usd']:,.0f} "
                   f"({100 * w['usd'] / r['reserve']:.3f}% of the reserve)" if r["reserve"] else w["wallet"][:6]
                   for w in r["regular"]]
        print(f"{r['name'][:28]:28} reserve US${r['reserve']:>13,.0f}  {r['prints']} prints over {r['span_h']:5.2f} h  "
              f"{r['repeat']} repeat buyers  regular: {'; '.join(regular) or 'none'}", flush=True)


def scan_rows(mints: list[str], top: int) -> list[dict]:
    """scan's findings as data, a pool a row (research/a1_screen.py keeps them week by week): its address, name, token,
    reserve, prints and their span, the repeat buyers and, for the regular ones, each wallet's buys, median gap and
    size and their sum, the two coefficients of variation, and its sells in the same prints (count and USD; recorded
    from A1's first scan, Nov 9, so a market maker trading both ways can be told apart: REVIEW15)."""
    out = []
    pools = []
    if top:
        seen = set()
        # pump.fun's venues and stable pairs fill most of the busiest pools (Nov 6: 8 of the top 40 were left), so
        # page on until `top` remain; GeckoTerminal serves at most 10 pages of 20
        for page in range(1, 11):
            if len(pools) >= top:
                break
            for p in gt(f"/pools?page={page}&sort=h24_volume_usd_desc")["data"]:
                base = p["relationships"]["base_token"]["data"]["id"].split("_", 1)[1]
                quote = p["relationships"]["quote_token"]["data"]["id"].split("_", 1)[1]
                dex = p["relationships"]["dex"]["data"]["id"]
                stable_pair = base in USD | {SOL} and quote in USD | {SOL}
                # pump.fun's coins (their mints end in "pump") also trade on other venues once graduated: left out
                # too, so no BOOST coin's later fate is read (BOOST blinding)
                pump_coin = base.endswith("pump") or quote.endswith("pump")
                if dex.startswith("pump") or pump_coin or stable_pair or (base, quote) in seen:
                    continue
                seen.add((base, quote))
                pools.append((p, base))
        pools = pools[:top]
    for mint in mints:
        pools += [(p, mint) for p in gt(f"/tokens/{mint}/pools?page=1")["data"][:2]]
    unique: dict = {}   # a token's own pool may also be among the busiest: scan it once
    for p, token in pools:
        unique.setdefault(p["attributes"]["address"], (p, token))
    pools = list(unique.values())
    for p, token in pools:
        a = p["attributes"]
        reserve = float(a.get("reserve_in_usd") or 0)
        base_is_token = p["relationships"]["base_token"]["data"]["id"].endswith(token)
        buys: dict = defaultdict(list)
        sells: dict = defaultdict(float)   # wallet -> USD sold: a two-sided market maker (REVIEW15, A1-1)
        sold_n: dict = defaultdict(int)
        stamps = []
        for t in gt(f"/pools/{a['address']}/trades?trade_volume_in_usd_greater_than=100")["data"]:
            x = t["attributes"]
            ts = time.mktime(time.strptime(x["block_timestamp"][:19], "%Y-%m-%dT%H:%M:%S"))
            stamps.append(ts)
            if (x["kind"] == "buy") == base_is_token:
                buys[x["tx_from_address"]].append((ts, float(x["volume_in_usd"])))
            else:
                sells[x["tx_from_address"]] += float(x["volume_in_usd"])
                sold_n[x["tx_from_address"]] += 1
        repeat, regular = 0, []
        for w, b in buys.items():
            if len(b) < 5:
                continue
            repeat += 1
            b.sort()
            gaps = [b[i + 1][0] - b[i][0] for i in range(len(b) - 1)]
            sizes = [s for _, s in b]
            cv_gap = statistics.pstdev(gaps) / statistics.mean(gaps) if statistics.mean(gaps) else 9.0
            cv_usd = statistics.pstdev(sizes) / statistics.mean(sizes)
            if cv_gap < 0.5 and cv_usd < 0.25:
                regular.append({"wallet": w, "buys": len(b), "gap_s": statistics.median(gaps),
                                "usd": statistics.median(sizes), "sum_usd": sum(sizes), "cv_gap": cv_gap,
                                "cv_usd": cv_usd, "sells": sold_n.get(w, 0), "sell_usd": sells.get(w, 0.0)})
        out.append({"pool": a["address"], "name": a["name"], "token": token, "reserve": reserve,
                    "prints": len(stamps), "span_h": (max(stamps) - min(stamps)) / 3600 if stamps else 0.0,
                    "repeat": repeat, "regular": regular})
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("dca")
    p.add_argument("--from-file")
    p = sub.add_parser("locks")
    p.add_argument("--from-file")
    p.add_argument("--ahead", type=float, default=60.0)
    p.add_argument("--back", type=float, default=180.0)
    p.add_argument("--liquidity", action="store_true")
    p = sub.add_parser("scan")
    p.add_argument("mints", nargs="*")
    p.add_argument("--top", type=int, default=0)
    args = ap.parse_args()
    if args.cmd == "dca":
        dca(args.from_file)
    elif args.cmd == "locks":
        locks(args.from_file, args.ahead, args.back, args.liquidity)
    else:
        scan(args.mints, args.top)


if __name__ == "__main__":
    main()
