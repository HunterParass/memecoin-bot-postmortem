"""What the curve feed's websocket carries, measured (Nov 8, round 6; research/RPC_CUT_NOV08.md).

The on-chain scanner (data/curve_feed.py) holds two programSubscribe subscriptions on pump.fun's program: every write
to a bonding curve between ~25% and ~99% of the graduation market cap, and the top ~1% with the completion. Helius
bills a websocket by the megabyte (2 credits per 0.1 MB), so the bytes matter, and the rule only wants coins from 60%
(its lookups from 45%). This probe listens on the public RPC for a few minutes and counts, by the curve's level:
messages, bytes, distinct curves, and how long a curve near the buy level goes between two writes (whether a coin the
feed shows "quiet" is the chain's state or a coin the feed lost).

Mechanism data only: no coin is named, no price kept beyond its share of the graduation market cap.

  python research/rpc_cut_ws_probe.py --minutes 15 --out research/rpc_cut_ws_probe.json
  python research/rpc_cut_ws_probe.py --minutes 3 --from-frac 0.45 --out research/rpc_cut_ws_probe_narrow.json

`--from-frac`: instead of the two subscriptions, one per value of byte 5 of the virtual token reserves from that level
up (memcmp matches exact bytes, so a range is many subscriptions: 124 for 45%), plus the top zone, sent one every
SUB_PACE_S (a burst of 125 had the public node close the connection: its 40-per-10 s limit on one method). The node
should deliver only writes from that level up, in fewer bytes; the result says whether every subscription was accepted.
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
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from memebot.constants import PUMP_GRADUATION_MCAP_SOL, PUMP_PROGRAM, PUMP_TOTAL_SUPPLY_TOKENS  # noqa: E402
from memebot.data.curve_feed import SUB_PACE_S, ZONES, narrow_requests, subscribe_request  # noqa: E402
from memebot.data.pool_price import QUOTE_MINT_OFFSET, SOL_QUOTE_BYTES, decode_curve  # noqa: E402

PUBLIC_WS = "wss://api.mainnet-beta.solana.com"
BUCKETS = ((0.0, 0.45, "under 45%"), (0.45, 0.60, "45-60% (lookups)"), (0.60, 0.85, "60-85% (watched)"),
           (0.85, 1.0, "85%+ (buy level)"), (1.0, 9.0, "complete / migrated"))


def why_not_standard(data_b64: str) -> str:
    """Why decode_curve refused a write: the quote (SOL is the zero address or the SOL mint), the curve's constant, or
    the layout. A filter on the quote mint could leave the first kind out of the subscription."""
    try:
        raw = base64.b64decode(data_b64)
        v_tok, v_sol = struct.unpack_from("<2Q", raw, 8)
    except (ValueError, struct.error):
        return "undecodable"
    quote = raw[QUOTE_MINT_OFFSET:QUOTE_MINT_OFFSET + 32] if len(raw) >= QUOTE_MINT_OFFSET + 32 else bytes(32)
    if quote not in SOL_QUOTE_BYTES:
        import base58

        return "quote not SOL: " + base58.b58encode(quote).decode()[:6]
    if v_tok <= 0:
        return "no token reserves"
    return "another curve constant"


def bucket(frac: float, complete: bool) -> str:
    if complete:
        return BUCKETS[-1][2]
    for lo, hi, name in BUCKETS[:-1]:
        if lo <= frac < hi:
            return name
    return BUCKETS[-1][2]


async def listen(url: str, minutes: float, from_frac: float | None = None) -> dict:
    import websockets

    from memebot.data.pumpportal import tls_context

    msgs: Counter = Counter()
    nbytes: Counter = Counter()
    curves: dict[str, set] = defaultdict(set)
    last_write: dict[str, tuple[float, float]] = {}   # curve -> (time, frac)
    gaps: dict[str, list[float]] = defaultdict(list)   # bucket of the earlier write -> seconds to the next write
    other_bytes = 0
    t_end = time.time() + minutes * 60
    t_connected = None
    drops = 0
    broad = [subscribe_request(i, z) for i, (_, z) in enumerate(ZONES, 1)]
    requests = narrow_requests(from_frac) if from_frac else broad
    acks, refused = 0, []
    while time.time() < t_end:
        try:
            async with websockets.connect(url, ping_interval=20, ping_timeout=20, max_size=2**22,
                                          ssl=tls_context()) as ws:
                for i, req in enumerate(requests):
                    if i:   # paced as the feed paces them: the public RPC closes on a burst of 125 (Nov 8)
                        await asyncio.sleep(SUB_PACE_S)
                    await ws.send(json.dumps(req))
                t_connected = t_connected or time.time()
                while time.time() < t_end:
                    raw = await asyncio.wait_for(ws.recv(), max(1.0, t_end - time.time()))
                    msg = json.loads(raw)
                    if msg.get("method") != "programNotification":
                        other_bytes += len(raw)
                        if "id" in msg:
                            acks += "result" in msg
                            if "error" in msg:
                                refused.append(str(msg["error"])[:120])
                        continue
                    value = (msg.get("params") or {}).get("result", {}).get("value") or {}
                    acc = value.get("account") or {}
                    data = acc.get("data")
                    if acc.get("owner", PUMP_PROGRAM) != PUMP_PROGRAM or not isinstance(data, list) or not data:
                        other_bytes += len(raw)
                        continue
                    cp = decode_curve(data[0])
                    if cp is None:
                        why = "not standard: " + why_not_standard(data[0])
                        msgs[why] += 1
                        nbytes[why] += len(raw)
                        curves[why].add(value.get("pubkey", ""))
                        continue
                    frac = 1.0 if cp.complete else cp.price_sol * PUMP_TOTAL_SUPPLY_TOKENS / PUMP_GRADUATION_MCAP_SOL
                    b = bucket(frac, cp.complete)
                    msgs[b] += 1
                    nbytes[b] += len(raw)
                    curve = value.get("pubkey", "")
                    curves[b].add(curve)
                    now = time.time()
                    prev = last_write.get(curve)
                    if prev is not None:
                        gaps[bucket(prev[1], False)].append(now - prev[0])
                    last_write[curve] = (now, frac)
        except asyncio.TimeoutError:
            break
        except Exception as exc:   # the public node drops connections often: count and reconnect
            drops += 1
            print(f"dropped ({type(exc).__name__}), reconnecting", file=sys.stderr)
            await asyncio.sleep(2.0)
    seconds = max(1.0, time.time() - (t_connected or t_end))
    # a curve quiet at the end still counts: the time since its last write is a lower bound on its gap
    tail = defaultdict(list)
    for curve, (t, frac) in last_write.items():
        tail[bucket(frac, False)].append(time.time() - t)
    total_bytes = sum(nbytes.values()) + other_bytes
    out = {"url": url.split("?")[0], "seconds": round(seconds, 1), "drops": drops, "messages": dict(msgs),
           "subscriptions": len(requests), "acks": acks, "refused": refused[:5], "from_frac": from_frac,
           "bytes": dict(nbytes), "other_bytes": other_bytes, "distinct_curves": {k: len(v) for k, v in curves.items()},
           "kb_per_s": round(total_bytes / seconds / 1024, 2),
           "credits_per_month_at_2_per_100kb": round(total_bytes / seconds * 30 * 86400 / 100_000 * 2),
           "bytes_share": {k: round(v / total_bytes, 3) for k, v in nbytes.items()} if total_bytes else {},
           "gap_s": {k: {"n": len(v), "median": round(statistics.median(v), 1),
                         "p75": round(sorted(v)[int(0.75 * (len(v) - 1))], 1),
                         "p90": round(sorted(v)[int(0.9 * (len(v) - 1))], 1),
                         "share_over_60s": round(sum(1 for g in v if g > 60) / len(v), 3)}
                     for k, v in gaps.items() if v},
           "quiet_at_end_s": {k: {"n": len(v), "median": round(statistics.median(v), 1),
                                  "share_over_60s": round(sum(1 for g in v if g > 60) / len(v), 3)}
                              for k, v in tail.items() if v}}
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--minutes", type=float, default=15.0)
    ap.add_argument("--url", default=PUBLIC_WS)
    ap.add_argument("--out", default=str(ROOT / "research" / "rpc_cut_ws_probe.json"))
    ap.add_argument("--from-frac", type=float, default=None, help="narrow subscriptions from this level up")
    a = ap.parse_args()
    res = asyncio.run(listen(a.url, a.minutes, a.from_frac))
    Path(a.out).write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
