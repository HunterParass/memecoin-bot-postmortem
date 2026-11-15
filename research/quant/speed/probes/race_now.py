"""Today's race at the end of the curve, from the chain (mechanism only: slots, times, the complete flag).

programSubscribe (processed) on pump.fun curve accounts in the top zone (virtual token reserves under 2^48 raw: the
last ~1% of the curve, from ~99.0% of the graduation price, and the completion; data/curve_feed.py's zone 0). For each
curve: the first write seen in the zone, whether it was already complete, and the first complete write. Only the
complete flag (byte 48) is read; no price is computed. A second subscription (no data) on the 25-99%
zone notes when each curve was first seen climbing there.
Usage: python -I race_now.py <seconds> <out.jsonl>"""
import asyncio
import base64
import json
import ssl
import sys
import time

import base58
import websockets

PUMP = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"
DISC = bytes.fromhex("17b7f83760d8ac60")


async def main(secs, out):
    ctx = ssl.create_default_context(cafile="/root/.ccr/ca-bundle.crt")
    f = [{"memcmp": {"offset": 0, "bytes": base58.b58encode(DISC).decode()}},
         {"memcmp": {"offset": 14, "bytes": base58.b58encode(bytes([0])).decode()}}]
    req = {"jsonrpc": "2.0", "id": 1, "method": "programSubscribe",
           "params": [PUMP, {"encoding": "base64", "commitment": "processed", "filters": f,
                             "dataSlice": {"offset": 48, "length": 1}}]}
    # the 25-99% zone too, no data at all: which curves climbed there first (organic) and which jumped (farmed)
    f1 = [f[0], {"memcmp": {"offset": 14, "bytes": base58.b58encode(bytes([1])).decode()}}]
    req1 = {"jsonrpc": "2.0", "id": 2, "method": "programSubscribe",
            "params": [PUMP, {"encoding": "base64", "commitment": "processed", "filters": f1,
                              "dataSlice": {"offset": 0, "length": 0}}]}
    t_end = time.time() + secs
    n = 0
    seen1 = {}
    with open(out, "a") as fh:
        while time.time() < t_end:
            try:
                async with websockets.connect("wss://api.mainnet-beta.solana.com", ssl=ctx, max_size=2**22,
                                              ping_interval=20) as ws:
                    subs = {}
                    await ws.send(json.dumps(req))
                    await ws.send(json.dumps(req1))
                    fh.write(json.dumps({"k": "connect", "at": time.time()}) + "\n")
                    while time.time() < t_end:
                        raw = await asyncio.wait_for(ws.recv(), 90)
                        m = json.loads(raw)
                        if "id" in m and "method" not in m:
                            subs[m["id"]] = m.get("result")
                            continue
                        if m.get("method") != "programNotification":
                            continue
                        r = m["params"]["result"]
                        v = r["value"]
                        if m["params"].get("subscription") == subs.get(2):
                            c = v["pubkey"]
                            if c not in seen1:
                                seen1[c] = time.time()
                                fh.write(json.dumps({"k": "z1", "at": seen1[c], "curve": c}) + "\n")
                            continue
                        d = base64.b64decode(v["account"]["data"][0])
                        fh.write(json.dumps({"k": "w", "at": time.time(), "slot": r["context"]["slot"],
                                             "curve": v["pubkey"], "complete": d[0] if d else None}) + "\n")
                        fh.flush()
                        n += 1
            except Exception as exc:   # the public RPC drops connections now and then: reconnect
                with open(out, "a") as fe:
                    fe.write(json.dumps({"k": "drop", "at": time.time(), "err": type(exc).__name__}) + "\n")
                await asyncio.sleep(1)
    print("writes", n)


if __name__ == "__main__":
    asyncio.run(main(float(sys.argv[1]), sys.argv[2]))
