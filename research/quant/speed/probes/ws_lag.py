"""How late a plain RPC websocket tells us about a pump.fun curve write (mechanism only: slots and clocks).

Subscribes on one connection to: slotsUpdatesSubscribe (the node's own ms timestamps per slot stage), slotSubscribe,
and programSubscribe on pump.fun curve accounts (the bot's own filters, data/curve_feed.py) at `processed` and at
`confirmed`. Curve data is never decoded (no prices): only the slot of each notification and when it arrived.
Writes raw events as JSON lines. Usage: python -I ws_lag.py <wss url> <seconds> <out.jsonl> [zone_byte]
"""
import asyncio
import json
import ssl
import sys
import time

import base58
import websockets

PUMP = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"
DISC = bytes.fromhex("17b7f83760d8ac60")


def prog_sub(i, commitment, zone):
    f = [{"memcmp": {"offset": 0, "bytes": base58.b58encode(DISC).decode()}},
         {"memcmp": {"offset": 14, "bytes": base58.b58encode(bytes([zone])).decode()}}]
    return {"jsonrpc": "2.0", "id": i, "method": "programSubscribe",
            "params": [PUMP, {"encoding": "base64", "commitment": commitment, "filters": f,
                              "dataSlice": {"offset": 0, "length": 0}}]}


async def main(url, secs, out, zone):
    ctx = ssl.create_default_context(cafile="/root/.ccr/ca-bundle.crt")
    subs = {}
    n = 0
    t_end = time.time() + secs
    with open(out, "w") as fh:
        async with websockets.connect(url, ssl=ctx, max_size=2**24, ping_interval=20) as ws:
            reqs = [{"jsonrpc": "2.0", "id": 1, "method": "slotsUpdatesSubscribe"},
                    {"jsonrpc": "2.0", "id": 2, "method": "slotSubscribe"},
                    prog_sub(3, "processed", zone), prog_sub(4, "confirmed", zone)]
            for r in reqs:
                await ws.send(json.dumps(r))
            while time.time() < t_end:
                try:
                    raw = await asyncio.wait_for(ws.recv(), max(0.1, t_end - time.time()))
                except asyncio.TimeoutError:
                    break
                at = time.time()
                m = json.loads(raw)
                if "id" in m and "method" not in m:
                    subs[m.get("result")] = m["id"]
                    fh.write(json.dumps({"ack": m["id"], "res": m.get("result"), "err": m.get("error")}) + "\n")
                    continue
                meth = m.get("method")
                p = m.get("params") or {}
                sid = subs.get(p.get("subscription"))
                r = p.get("result") or {}
                if meth == "slotsUpdatesNotification":
                    fh.write(json.dumps({"k": "su", "at": at, "slot": r.get("slot"), "type": r.get("type"),
                                         "ts": r.get("timestamp")}) + "\n")
                elif meth == "slotNotification":
                    fh.write(json.dumps({"k": "slot", "at": at, "slot": r.get("slot")}) + "\n")
                elif meth == "programNotification":
                    v = r.get("value") or {}
                    fh.write(json.dumps({"k": "prog", "sub": sid, "at": at,
                                         "slot": (r.get("context") or {}).get("slot"),
                                         "acct": v.get("pubkey")}) + "\n")
                n += 1
    print("events", n, "subs", subs)


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1], float(sys.argv[2]), sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 0))
