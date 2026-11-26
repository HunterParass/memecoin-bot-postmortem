"""How complete is a trade source, coin by coin? Its transactions against the chain's (round 4, more history, Nov 26).

For a sample of coins, every successful transaction that touched the coin's bonding-curve account is listed from
Solana's free public RPC (getSignaturesForAddress; no account, no key), and compared with the source's own
transactions for that coin over the same span. A complete source has every chain transaction that holds a trade
(the chain also lists the coin's creation and migration, ~2 a coin, which hold none).

Two sources:
  corpus   Slinky21/Pumpfun_Memecoin_Corpus (Jun 5 - Jul 14 2026, websocket capture): its trades file and tokens table
  oldpack  the research pack (Slinky21/Pumpfun_v2_dataset, on-chain), a day of its wallets table: the calibration.
           It has no signatures, so the chain's (slot) list is compared with the pack's slots.

Blinding: both are before Aug 9 / in the old research days; only transaction lists and times are read, no price.

  python -I corpus_vs_chain.py corpus DIR --n 30 --out FILE.json
  python -I corpus_vs_chain.py oldpack /home/user/claudebot-data --day 2026-08-10 --n 8 --out FILE.json
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import random
import struct
import time
import urllib.request
from datetime import datetime, timezone

import duckdb

RPC = "https://api.mainnet-beta.solana.com"
PUMP = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"
W0 = "2026-07-13 22:45:00+00"      # trades-00016.parquet alone holds this span (00015 ends Jul 13 22:42,
W1 = "2026-07-14 13:15:00+00"      # 00017 starts Jul 14 13:18)


def rpc(method: str, params: list, tries: int = 6):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    for i in range(tries):
        try:
            req = urllib.request.Request(RPC, body, {"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=60) as r:
                d = json.loads(r.read().decode())
            if "error" in d:
                raise RuntimeError(d["error"])
            return d["result"]
        except Exception as e:  # noqa: BLE001 - rate limits come back as HTTP 429 or an error body
            if i == tries - 1:
                raise
            time.sleep(3 * (i + 1))
    return None


def chain_sigs(addr: str, t_lo: float, t_hi: float) -> list[dict]:
    """Every transaction touching addr with blockTime in [t_lo, t_hi), newest first, paged back past t_lo."""
    out, before = [], None
    while True:
        cfg = {"limit": 1000, "commitment": "finalized"}
        if before:
            cfg["before"] = before
        page = rpc("getSignaturesForAddress", [addr, cfg])
        time.sleep(0.6)
        if not page:
            break
        for s in page:
            bt = s.get("blockTime") or 0
            if t_lo <= bt < t_hi:
                out.append(s)
        before = page[-1]["signature"]
        if (page[-1].get("blockTime") or 0) < t_lo or len(page) < 1000:
            break
    return out


TRADE_EVENT = hashlib.sha256(b"event:TradeEvent").digest()[:8]
EVENT_IX_TAG = bytes.fromhex("e445a52e51cb9a1d")


def trade_events(sig: str, mint: str) -> list[dict] | None:
    """The coin's pump.fun TradeEvents in one transaction (the chain's own record), or None if it can't be read."""
    import base58
    from solders.pubkey import Pubkey

    tx = rpc("getTransaction", [sig, {"encoding": "json", "maxSupportedTransactionVersion": 0,
                                      "commitment": "finalized"}])
    time.sleep(0.35)
    if not tx:
        return None
    meta = tx.get("meta") or {}
    raws = []
    for line in meta.get("logMessages") or []:
        if line.startswith("Program data: "):
            try:
                raws.append(base64.b64decode(line[14:]))
            except ValueError:
                pass
    for inner in meta.get("innerInstructions") or []:
        for ix in inner.get("instructions") or []:
            try:
                raw = base58.b58decode(ix.get("data") or "")
            except ValueError:
                continue
            if raw[:8] == EVENT_IX_TAG:
                raws.append(raw[8:])
    out, seen = [], set()
    for raw in raws:
        if raw in seen or raw[:8] != TRADE_EVENT or len(raw) < 113:
            continue
        seen.add(raw)
        if str(Pubkey.from_bytes(raw[8:40])) != mint:
            continue
        out.append({"sol": struct.unpack_from("<Q", raw, 40)[0], "tok": struct.unpack_from("<Q", raw, 48)[0],
                    "is_buy": bool(raw[56]), "wallet": str(Pubkey.from_bytes(raw[57:89])),
                    "ts": struct.unpack_from("<q", raw, 89)[0], "vsol": struct.unpack_from("<Q", raw, 97)[0],
                    "vtok": struct.unpack_from("<Q", raw, 105)[0], "slot": tx.get("slot"),
                    "block_time": tx.get("blockTime")})
    return out


def curve_of(mint: str) -> str:
    from solders.pubkey import Pubkey

    return str(Pubkey.find_program_address([b"bonding-curve", bytes(Pubkey.from_string(mint))],
                                           Pubkey.from_string(PUMP))[0])


def corpus(a) -> dict:
    c = duckdb.connect()
    c.execute("SET threads TO 1")
    c.execute("SET memory_limit = '1500MB'")
    c.execute(f"CREATE VIEW t AS SELECT * FROM read_parquet('{a.dir}/trades-00016.parquet')")
    c.execute(f"CREATE VIEW k AS SELECT * FROM read_parquet('{a.dir}/tokens.parquet')")
    # coins whose whole life in the source lies inside the one-file span, that reached 85% of the curve
    rows = c.execute(f"""
        SELECT t.mint, any_value(k.bonding_curve_key), min(epoch(t.event_time)), max(epoch(t.event_time)),
               count(*), count(DISTINCT t.tx_signature), max(t.curve_pct_depleted),
               any_value(k.graduated_at IS NOT NULL), any_value(k.is_mayhem_mode), any_value(epoch(k.detected_at))
        FROM t JOIN k USING (mint)
        WHERE k.detected_at >= TIMESTAMPTZ '{W0}'
        GROUP BY t.mint
        HAVING min(t.event_time) >= TIMESTAMPTZ '{W0}' AND max(t.event_time) < TIMESTAMPTZ '{W1}' - INTERVAL 30 MINUTE
           AND max(t.curve_pct_depleted) >= 85""").fetchall()
    rnd = random.Random(a.seed)
    grads = [r for r in rows if r[7]]
    nong = [r for r in rows if not r[7]]
    pick = rnd.sample(grads, min(len(grads), a.n // 2)) + rnd.sample(nong, min(len(nong), a.n - a.n // 2))
    res = {"source": "corpus", "span": [W0, W1], "eligible": {"graduated": len(grads), "not": len(nong)}, "coins": []}
    for mint, bck, t0, t1, n, nsig, pmax, grad, mayhem, det in pick:
        bc = bck or curve_of(mint)
        mine = {s for (s,) in c.execute("SELECT DISTINCT tx_signature FROM t WHERE mint = ?", [mint]).fetchall()}
        ch = chain_sigs(bc, int(det) - 600, int(t1) + 1)
        ok = [s for s in ch if s.get("err") is None]
        got = {s["signature"] for s in ok}
        both = got & mine
        lag = c.execute("SELECT median(epoch(event_time)) FROM t WHERE mint = ?", [mint]).fetchall()
        times = {s["signature"]: s["blockTime"] for s in ok}
        own_t = dict(c.execute("SELECT tx_signature, min(epoch(event_time)) FROM t WHERE mint = ? GROUP BY 1",
                               [mint]).fetchall())
        lags = sorted(own_t[s] - times[s] for s in both)
        # the chain's transactions the source lacks: do they hold a trade of this coin? (a sample)
        miss = sorted(got - mine)
        rnd2 = random.Random(a.seed)
        miss_s = rnd2.sample(miss, min(len(miss), a.k))
        miss_tr = [trade_events(s, mint) for s in miss_s]
        miss_with_trade = sum(1 for x in miss_tr if x)
        # the ones both have: does the source's row equal the chain's event? (a sample)
        both_s = rnd2.sample(sorted(both), min(len(both), a.m))
        eq = {"checked": 0, "sol": 0, "tok": 0, "side": 0, "wallet": 0, "vsol": 0, "vtok": 0}
        for s in both_s:
            ev = trade_events(s, mint)
            src = c.execute("""SELECT sol_amount, token_amount, is_buy, user_wallet, v_sol_bonding_curve,
                                      v_tokens_bonding_curve FROM t WHERE tx_signature = ? AND mint = ?""",
                            [s, mint]).fetchall()
            if not ev or len(ev) != 1 or len(src) != 1:
                continue
            e, r = ev[0], src[0]
            eq["checked"] += 1
            eq["sol"] += r[0] is not None and abs(r[0] * 1e9 - e["sol"]) <= 1
            eq["tok"] += r[1] is not None and abs(r[1] * 1e6 - e["tok"]) <= 1
            eq["side"] += r[2] == e["is_buy"]
            eq["wallet"] += r[3] == e["wallet"]
            eq["vsol"] += r[4] is not None and abs(r[4] - e["vsol"]) <= 1
            eq["vtok"] += r[5] is not None and abs(r[5] - e["vtok"]) <= 1
        trades_missing = len(miss) * (miss_with_trade / len(miss_s)) if miss_s else 0.0
        res["coins"].append({
            "mint": mint, "graduated": bool(grad), "mayhem": bool(mayhem), "max_curve_pct": round(pmax, 1),
            "rows": n, "source_txs": nsig, "chain_ok_txs": len(ok), "chain_failed_txs": len(ch) - len(ok),
            "in_both": len(both), "source_only": len(mine - got), "chain_only": len(got - mine),
            "coverage_raw": round(len(both) / max(1, len(got)), 4),
            "chain_only_sampled": len(miss_s), "chain_only_sampled_with_trade": miss_with_trade,
            "trade_txs_missing_est": round(trades_missing, 1),
            "coverage": round(len(both) / max(1.0, len(both) + trades_missing), 4),
            "fields_equal": eq,
            "lag_s_median": round(lags[len(lags) // 2], 3) if lags else None,
            "lag_s_p90": round(lags[int(len(lags) * 0.9)], 3) if lags else None,
            "median_ts": lag[0][0],
        })
        print(json.dumps(res["coins"][-1]), flush=True)
    return res


def oldpack(a) -> dict:
    c = duckdb.connect()
    c.execute("SET threads TO 1")
    c.execute("SET memory_limit = '1500MB'")
    w = f"{a.dir}/wallets/day_{a.day}*.parquet"
    rows = c.execute(f"""SELECT mint, min(ts), max(ts), count(*), count(DISTINCT (slot, tx_index)),
                                count(DISTINCT slot) FROM read_parquet('{w}') GROUP BY mint HAVING count(*) BETWEEN 200 AND 4000""").fetchall()
    rnd = random.Random(a.seed)
    pick = rnd.sample(rows, min(len(rows), a.n))
    res = {"source": "oldpack", "day": a.day, "coins": []}
    for mint, t0, t1, n, ntx, nslot in pick:
        bc = curve_of(mint)
        ch = chain_sigs(bc, int(t0), int(t1) + 1)
        ok = [s for s in ch if s.get("err") is None]
        slots_chain = {}
        for s in ok:
            slots_chain[s["slot"]] = slots_chain.get(s["slot"], 0) + 1
        pack_slots = dict(c.execute(f"""SELECT slot, count(DISTINCT tx_index) FROM read_parquet('{w}')
                                        WHERE mint = ? GROUP BY 1""", [mint]).fetchall())
        # inside the pack's own span; the first/last seconds are cut by blockTime's whole seconds
        covered = sum(min(v, pack_slots.get(k, 0)) for k, v in slots_chain.items())
        outside = sorted(s["signature"] for s in ok if s["slot"] not in pack_slots)
        rnd2 = random.Random(a.seed)
        out_s = rnd2.sample(outside, min(len(outside), a.k))
        out_tr = [trade_events(s, mint) for s in out_s]
        res["coins"].append({
            "mint": mint, "pack_rows": n, "pack_txs": ntx, "chain_ok_txs": len(ok), "chain_failed_txs": len(ch) - len(ok),
            "chain_txs_in_pack_slots": covered, "coverage_raw": round(covered / max(1, len(ok)), 4),
            "outside_sampled": len(out_s), "outside_sampled_with_trade": sum(1 for x in out_tr if x),
            "coverage": round(covered / max(1.0, covered + len(outside) * (sum(1 for x in out_tr if x) / len(out_s)
                                                                            if out_s else 0.0)), 4),
            "pack_txs_not_on_chain_list": sum(max(0, v - slots_chain.get(k, 0)) for k, v in pack_slots.items()),
            "span": [datetime.fromtimestamp(t0, timezone.utc).isoformat(), datetime.fromtimestamp(t1, timezone.utc).isoformat()],
        })
        print(json.dumps(res["coins"][-1]), flush=True)
    return res


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("source", choices=["corpus", "oldpack"])
    ap.add_argument("dir")
    ap.add_argument("--day", default="2026-08-10")
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--k", type=int, default=15, help="chain-only transactions decoded a coin")
    ap.add_argument("--m", type=int, default=5, help="matched transactions decoded a coin (corpus)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    res = corpus(a) if a.source == "corpus" else oldpack(a)
    cs = res["coins"]
    if cs:
        tot_chain = sum(x["chain_ok_txs"] for x in cs)
        key = "in_both" if a.source == "corpus" else "chain_txs_in_pack_slots"
        res["summary"] = {"coins": len(cs), "chain_ok_txs": tot_chain, "matched": sum(x[key] for x in cs),
                          "coverage_raw_pooled": round(sum(x[key] for x in cs) / max(1, tot_chain), 4),
                          "coverage_median": sorted(x["coverage"] for x in cs)[len(cs) // 2],
                          "coverage_min": min(x["coverage"] for x in cs),
                          "coverage_by_coin": sorted(x["coverage"] for x in cs)}
        print(json.dumps(res["summary"]))
    with open(a.out, "w") as f:
        json.dump(res, f, indent=1)


if __name__ == "__main__":
    main()
