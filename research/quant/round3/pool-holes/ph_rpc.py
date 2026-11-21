"""Pool holes, step 2: the independent check on the public Solana RPC (round 3, pool-holes).

For a fixed sample of windows (ph_census.py's holes on the chain clock, a few receive-clock-only holes and a few
windows with no hole as controls), every transaction that touched the PumpSwap pool in the window's slots, read from
api.mainnet-beta.solana.com without a key:
- getBlock (signatures only) on a slot just after the window, for a signature to page back from;
- getSignaturesForAddress(pool, before=that) back past the window's first slot;
- getTransaction on the successful ones (all of them up to MAX_TX a window, else an even sample, scaled up), for the
  SOL that moved in or out of the pool's wSOL vault. A swap is a transaction that moved 0.001 SOL+ through a vault
  that existed before it (the pool's creation moves ~85 SOL into a new vault: not a swap).

Requests go out at most RATE a second, one at a time, with a back-off on 429. The requests carry nothing but the
JSON-RPC call. Every answer is cached under cache/rpc/, so a rerun sends nothing new. Writes out/rpc_windows.csv.
"""

from __future__ import annotations

import hashlib
import json
import random
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import ph_data as D  # noqa: E402

URL = "https://api.mainnet-beta.solana.com"
RATE = 2.5
MAX_TX = 30
WSOL = "So11111111111111111111111111111111111111112"
RPC_CACHE = D.CACHE / "rpc"
OUT = HERE / "out"
_last = [0.0]
SENT = [0]


def rpc(method: str, params: list):
    key = hashlib.sha1(json.dumps([method, params], sort_keys=True).encode()).hexdigest()
    f = RPC_CACHE / f"{key}.json"
    if f.exists():
        return json.loads(f.read_text())
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    for attempt in range(8):
        wait = _last[0] + 1.0 / RATE - time.time()
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        req = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                out = json.loads(r.read())
            SENT[0] += 1
        except urllib.error.HTTPError as e:
            if e.code in (429, 503, 502):
                time.sleep(5 * (attempt + 1))
                continue
            raise
        except (urllib.error.URLError, TimeoutError):
            time.sleep(5 * (attempt + 1))
            continue
        if "error" in out:
            # e.g. a skipped slot (-32007/-32009): cached as an answer
            res = {"error": out["error"]}
        else:
            res = {"result": out.get("result")}
        RPC_CACHE.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(res))
        return res
    raise RuntimeError(f"{method}: no answer after retries")


def block_sigs(slot: int):
    r = rpc("getBlock", [int(slot), {"encoding": "json", "transactionDetails": "signatures", "rewards": False,
                                     "maxSupportedTransactionVersion": 0}])
    return (r.get("result") or {}).get("signatures")


def anchor_after(slot_hi: int, known: tuple | None):
    """A signature to page back from: the dataset's own swap just after the window (slot, tx index), else the last
    transaction of the first block after the window."""
    if known is not None:
        s = block_sigs(known[0])
        if s and known[1] < len(s):
            return s[known[1]], known[0]
    for k in range(1, 40):
        s = block_sigs(slot_hi + k)
        if s:
            return s[-1], slot_hi + k
    raise RuntimeError("no block after the window")


def pool_sigs(pool: str, before: str, slot_lo: int, slot_hi: int):
    out, cur = [], before
    for _ in range(40):
        r = rpc("getSignaturesForAddress", [pool, {"before": cur, "limit": 1000}])
        page = r.get("result") or []
        if not page:
            break
        out += [p for p in page if slot_lo <= p["slot"] <= slot_hi]
        if page[-1]["slot"] < slot_lo or len(page) < 1000:
            break
        cur = page[-1]["signature"]
    return out


def vault_move(tx, pool: str, mint: str):
    """(SOL moved through the pool's wSOL vault, signed: + into the pool; tokens moved through its coin vault, signed
    the other way; whether the wSOL vault existed before the transaction)."""
    m = tx["meta"]

    def find(bals, which):
        for b in bals or []:
            if b.get("mint") == which and b.get("owner") == pool:
                return float(b["uiTokenAmount"]["uiAmount"] or 0.0)
        return None
    pre, post = find(m.get("preTokenBalances"), WSOL), find(m.get("postTokenBalances"), WSOL)
    tpre, tpost = find(m.get("preTokenBalances"), mint), find(m.get("postTokenBalances"), mint)
    tok = (tpre or 0.0) - (tpost or 0.0)
    if post is None:
        return 0.0, tok, pre is not None
    return post - (pre or 0.0), tok, pre is not None


def check_window(w: dict) -> dict:
    anchor, aslot = anchor_after(w["slot_hi"], w.get("known_after"))
    sigs = pool_sigs(w["pool"], anchor, w["slot_lo"], w["slot_hi"])
    ok = [s for s in sigs if s.get("err") is None]
    rng = random.Random(7)
    pick = ok if len(ok) <= MAX_TX else sorted(rng.sample(ok, MAX_TX), key=lambda s: -s["slot"])
    swaps = []
    for s in pick:
        r = rpc("getTransaction", [s["signature"], {"encoding": "json", "maxSupportedTransactionVersion": 0}])
        tx = r.get("result")
        if not tx:
            continue
        mv, tok, existed = vault_move(tx, w["pool"], w["mint"])
        if existed and abs(mv) >= D.lab.MIN_POOL_SOL and abs(tok) > 0:
            keys = tx["transaction"]["message"]["accountKeys"]
            swaps.append({"slot": tx["slot"], "bt": tx.get("blockTime"), "sol": abs(mv), "tok": abs(tok),
                          "px": abs(mv) / abs(tok), "buy": mv > 0, "payer": keys[0] if keys else ""})
    scale = len(ok) / len(pick) if pick else 0.0
    bts = [s["bt"] for s in swaps if s["bt"]]
    return {**{k: v for k, v in w.items() if k != "known_after"}, "anchor_slot": aslot, "pool_txs": len(sigs),
            "pool_txs_ok": len(ok), "tx_read": len(pick), "chain_swaps_read": len(swaps),
            "chain_swaps_est": round(len(swaps) * scale, 1),
            "chain_sol_est": round(sum(s["sol"] for s in swaps) * scale, 2),
            "chain_first_off": (min(bts) - w["g"]) if bts else None,
            "chain_last_off": (max(bts) - w["g"]) if bts else None,
            "chain_slots": sorted({s["slot"] for s in swaps}), "swaps": swaps}


def windows(seed: int = 7) -> list[dict]:
    """The fixed sample: every late start (chain clock) and every hole while the collector was up; 8 holes while it
    was down; 2 holes cut by the files' receive-time window; 4 receive-clock-only holes (41RgtUg6 among them); 4
    control windows (g..g+60, no hole on either clock)."""
    d = pd.read_csv(OUT / "census.csv")
    coins = {x["mint"]: x for x in D.all_coins() if x["g"] is not None}
    h = d[d["chain_hole"] > 30].copy()
    h["cover"] = h["dataset_slots_in_hole"] / h["hole_slots"]
    rng = random.Random(seed)
    groups = {
        "late start": h[h["chain_a"] == 0],
        "collector up": h[(h["chain_a"] > 0) & (h["cover"] >= 0.2)],
        "collector down": h[(h["chain_a"] > 0) & (h["cover"] < 0.2)],
        "cut by window": h[h["slot_after"].isna()],
    }
    take = {"late start": None, "collector up": None, "collector down": 8, "cut by window": 2}
    out = []
    for name, g in groups.items():
        g = g.sort_values("mint")
        idx = list(g.index) if take[name] is None else rng.sample(list(g.index), min(take[name], len(g)))
        for i in idx:
            r = d.loc[i]
            out.append(_win(name, r, coins[r["mint"]], r["g"] + r["chain_a"], r["g"] + r["chain_b"]))
    ro = d[(d["recv_hole"] > 30) & (d["chain_hole"] <= 30)].sort_values("mint")
    idx = [i for i in ro.index if ro.loc[i, "mint"].startswith("41RgtUg6")]
    idx += rng.sample([i for i in ro.index if i not in idx], 3)
    for i in idx:
        r = d.loc[i]
        # from g to the receive-clock hole's end, on the chain clock: are the late-stamped swaps the chain's?
        out.append(_win("receive-only", r, coins[r["mint"]], r["g"], r["g"] + r["recv_b"]))
    ctl = d[(d["recv_hole"] <= 30) & (d["chain_hole"] <= 30) & (d["n_900"] > 300)].sort_values("mint")
    for i in rng.sample(list(ctl.index), 4):
        r = d.loc[i]
        out.append(_win("control", r, coins[r["mint"]], r["g"], r["g"] + 60.0))
    return out


def _win(group, r, x, t0, t1):
    """A window on the chain clock [t0, t1] as slots, with the dataset's own swaps there (by slot)."""
    y = D.on_clock(x, "chain")
    g = float(r["g"])
    s, tt = D.slot_map()
    lo = int(s[int(np.searchsorted(tt, t0, "left"))]) if t0 > g else int(r["slot_g"]) - 3
    hi = int(s[min(len(s) - 1, int(np.searchsorted(tt, t1, "right")))]) - 1
    if group not in ("receive-only", "control"):
        # the hole itself: strictly between the dataset's swaps on either side
        lo = int(r["slot_before"]) + 1 if r["slot_before"] == r["slot_before"] else lo
        hi = int(r["slot_after"]) - 1 if r["slot_after"] == r["slot_after"] else hi
    m = (y["pslot"] >= lo) & (y["pslot"] <= hi)
    after = np.where(y["pslot"] > hi)[0]
    known = None
    for j in after[:50]:
        if y["ptxi"][j] == y["ptxi"][j]:
            known = (int(y["pslot"][j]), int(y["ptxi"][j]))
            break
    return {"group": group, "mint": r["mint"], "day": r["day"], "pool": x["pool"], "g": g, "t0_off": t0 - g,
            "t1_off": t1 - g, "slot_lo": lo, "slot_hi": hi, "data_swaps": int(m.sum()),
            "data_sol": round(float(y["psol"][m].sum()), 2), "data_slots": sorted(set(int(v) for v in y["pslot"][m])),
            "known_after": known, "ret": r["ret"], "n_900": int(r["n_900"])}


def main():
    ws = windows()
    print(len(ws), "windows:", pd.Series([w["group"] for w in ws]).value_counts().to_dict(), flush=True)
    rows = []
    for w in ws:
        r = check_window(w)
        rows.append(r)
        print(f"{r['group']:14s} {r['mint'][:8]} {r['day']} g+{r['t0_off']:.0f}..{r['t1_off']:.0f}: data "
              f"{r['data_swaps']} swaps / chain ~{r['chain_swaps_est']} ({r['chain_sol_est']} SOL, txs "
              f"{r['pool_txs']}, ok {r['pool_txs_ok']}); sent {SENT[0]}", flush=True)
    (OUT / "rpc_swaps.json").write_text(json.dumps({f"{r['group']}|{r['mint']}": r["swaps"] for r in rows}))
    pd.DataFrame([{k: v for k, v in r.items() if k != "swaps"} for r in rows]).to_csv(OUT / "rpc_windows.csv",
                                                                                     index=False)


def summary():
    """The read: per group, the windows with real swaps the data lacks; and outside the holes (receive-only and
    control windows), the share of the sampled chain swaps the data holds (the same slot, SOL within 5%: the vault
    moves the pool side, the data holds the user side)."""
    r = pd.read_csv(OUT / "rpc_windows.csv")
    sw = json.loads((OUT / "rpc_swaps.json").read_text())
    coins = {x["mint"]: x for x in D.all_coins() if x["g"] is not None}
    lines = [f"{len(r)} windows, {SENT[0]} requests sent this run (the rest cached)"]
    for grp, g in r.groupby("group", sort=False):
        miss = g[g["chain_swaps_read"] > 0]
        lines.append(f"{grp:14s}: {len(g)} windows, the chain has swaps of 0.001 SOL+ in {len(miss)}: ~"
                     f"{g['chain_swaps_est'].sum():.0f} swaps, ~{g['chain_sol_est'].sum():.0f} SOL (successful pool "
                     f"txs {g['pool_txs_ok'].sum()}); the data holds {g['data_swaps'].sum()} swaps there")
    for grp in ("receive-only", "control"):
        found = total = 0
        for x in r[r["group"] == grp].itertuples():
            c = coins[x.mint]
            for s in sw.get(f"{grp}|{x.mint}", []):
                k = np.where(c["s_slot"] == s["slot"])[0]
                total += 1
                found += bool(len(k) and (np.abs(c["s_sol"][k] - s["sol"]) <= 0.05 * s["sol"] + 1e-4).any())
        lines.append(f"{grp:14s}: the data holds {found} of the {total} chain swaps sampled there")
    (OUT / "rpc_summary.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    if sys.argv[1:] == ["summary"]:
        summary()
    else:
        main()
        summary()
