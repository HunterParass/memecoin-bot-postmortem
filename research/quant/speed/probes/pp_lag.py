"""How late PumpPortal's free launch stream (subscribeNewToken) tells us about a launch, against the public RPC's own
slot clocks (slotsUpdatesSubscribe). Mechanism only: signatures, slots and times; no prices.
Usage: python -I pp_lag.py <seconds> <out.json>"""
import asyncio
import json
import ssl
import sys
import time
import urllib.request

import websockets

RPC = "https://api.mainnet-beta.solana.com"
CTX = ssl.create_default_context(cafile="/root/.ccr/ca-bundle.crt")
KINDS = {}


async def rpc_slots(secs, su):
    async with websockets.connect("wss://api.mainnet-beta.solana.com", ssl=CTX, max_size=2**24) as ws:
        await ws.send(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "slotsUpdatesSubscribe"}))
        t_end = time.time() + secs + 5
        while time.time() < t_end:
            try:
                raw = await asyncio.wait_for(ws.recv(), max(0.1, t_end - time.time()))
            except asyncio.TimeoutError:
                break
            at = time.time()
            m = json.loads(raw)
            r = (m.get("params") or {}).get("result") or {}
            if r.get("slot") and r.get("type"):
                su.setdefault(r["slot"], {})[r["type"]] = (r.get("timestamp", 0) / 1000.0, at)


async def pp(secs, evs):
    async with websockets.connect("wss://pumpportal.fun/api/data", ssl=CTX, max_size=2**22) as ws:
        await ws.send(json.dumps({"method": "subscribeNewToken"}))
        t_end = time.time() + secs
        while time.time() < t_end:
            try:
                raw = await asyncio.wait_for(ws.recv(), max(0.1, t_end - time.time()))
            except asyncio.TimeoutError:
                break
            at = time.time()
            m = json.loads(raw)
            kind = str(m.get("txType") if isinstance(m, dict) else type(m))
            KINDS[kind] = KINDS.get(kind, 0) + 1
            if isinstance(m, dict) and m.get("signature"):
                evs.append({"sig": m["signature"], "at": at})


def statuses(sigs):
    out = {}
    for i in range(0, len(sigs), 200):
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "getSignatureStatuses",
                           "params": [sigs[i:i + 200], {"searchTransactionHistory": False}]}).encode()
        req = urllib.request.Request(RPC, body, {"Content-Type": "application/json"})
        res = json.loads(urllib.request.urlopen(req, context=CTX, timeout=20).read())
        for s, v in zip(sigs[i:i + 200], (res.get("result") or {}).get("value") or []):
            if v:
                out[s] = v.get("slot")
        time.sleep(0.5)
    return out


async def poll_statuses(secs, evs, slots):
    t_end = time.time() + secs + 3
    while time.time() < t_end:
        await asyncio.sleep(8)
        todo = [e["sig"] for e in evs if e["sig"] not in slots]
        if todo:
            slots.update(await asyncio.to_thread(statuses, todo))


async def main(secs, out):
    su, evs, slots = {}, [], {}
    await asyncio.gather(rpc_slots(secs, su), pp(secs, evs), poll_statuses(secs, evs, slots))
    print("message kinds", KINDS)
    rows = []
    for e in evs:
        s = slots.get(e["sig"])
        if s and s in su:
            rows.append({"slot": s, "at": e["at"], **{k: v[0] for k, v in su[s].items()}})
    json.dump({"n_events": len(evs), "n_slotted": len(slots), "rows": rows}, open(out, "w"))
    d1 = sorted((r["at"] - r["firstShredReceived"]) * 1000 for r in rows if r.get("firstShredReceived"))
    d2 = sorted((r["at"] - r["frozen"]) * 1000 for r in rows if r.get("frozen"))
    def p(xs, q):
        return xs[min(len(xs) - 1, int(q * (len(xs) - 1) + 0.5))] if xs else float("nan")
    print(f"{len(evs)} launches, {len(slots)} with a slot, {len(rows)} matched to the node's slot clock")
    print(f"arrival - firstShredReceived ms: p10 {p(d1, .1):.0f} p50 {p(d1, .5):.0f} p90 {p(d1, .9):.0f} "
          f"max {max(d1) if d1 else 0:.0f}")
    print(f"arrival - frozen ms: p10 {p(d2,.1):.0f} p50 {p(d2,.5):.0f} p90 {p(d2,.9):.0f}")


if __name__ == "__main__":
    asyncio.run(main(float(sys.argv[1]), sys.argv[2]))
