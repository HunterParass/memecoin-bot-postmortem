"""BOOST's economics from the chain (Nov 8; research/BOOST_FUTURE_NOV08.md): how much pump.fun's buyback pays out
a day, how much of it goes to farmed coins, and how much bid is left for our sale.

Mechanism only (ideas.md section 1): signatures, slots, block times and the boost vault's own SOL balances. No pool
reserve, price, return or rule outcome is read or printed.

  python research/boost_future_probe.py --days 3 --sample 30 --out <dir>

1. The boost authority's transactions over the last --days days (getSignaturesForAddress, newest first, 1000 a
   page): successful buys per UTC day and hour, failures. Boosted graduations a day = successful buys / buys a coin.
2. --sample of those buys, spread evenly over the window. Per coin: the pool (the transaction's account whose
   canonical pool matches a mint it touched), its boost vault's transactions (the migration, the agent's buys), and
   the coin's curve before the migration: fewer than FARM_SIGS signatures in all = FARMED (bought out at once;
   research/MEV_SNIPERS_NOV06.md, memebot/strategy/crowd_watch.py's rule). For the agent's buys: how many, the gap
   (seconds and slots), first and last after the migration, the spread of the gaps (p90 - p10), the last buy's SOL,
   and the vault's SOL left just before the first buy at or after SALE_S (what bid is left for a sale at 294 s).

Read-only, public RPC, one request every GAP seconds (20 agents share it), backing off on 429.
"""

from __future__ import annotations

import argparse
import json
import statistics as st
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from memebot.constants import SOL_MINT  # noqa: E402
from memebot.data.pool_price import bonding_curve_address, canonical_pool  # noqa: E402
from memebot.strategy.buyback_watch import REF_AUTHORITY, agent_rhythm, boost_vault, split_sigs  # noqa: E402

RPC = "https://api.mainnet-beta.solana.com"
GAP = 3.4            # seconds between requests: under 0.3 a second
FARM_SIGS = 20       # crowd_watch.FARM_SIGS: a curve with fewer signatures than this before its migration was farmed
SALE_S = 294.0       # the bot's sale window opens here (strategy/boost.py)
LAMPORTS = 1e9
_last = [0.0]


def call(method: str, params: list, tries: int = 10):
    err = None
    for i in range(tries):
        wait = GAP - (time.time() - _last[0])
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
        req = urllib.request.Request(RPC, data=body, headers={"content-type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                d = json.loads(r.read())
        except Exception as e:  # noqa: BLE001  (429s, timeouts: back off and retry)
            err = e
            time.sleep(min(90, 5 * 2 ** i))
            continue
        if "error" in d:
            err = d["error"]
            if "429" not in str(err) and "Too many" not in str(err):
                break
            time.sleep(min(90, 5 * 2 ** i))
            continue
        return d.get("result")
    raise RuntimeError(f"{method}: {err}")


def get_tx(sig: str) -> dict | None:
    return call("getTransaction", [sig, {"encoding": "json", "maxSupportedTransactionVersion": 1}])


def keys_of(tx: dict) -> list[str]:
    msg = tx["transaction"]["message"]
    loaded = tx["meta"].get("loadedAddresses") or {}
    return list(msg["accountKeys"]) + list(loaded.get("writable") or []) + list(loaded.get("readonly") or [])


def coin_of(tx: dict) -> str | None:
    """The coin a boost buy bought: the mint among the transaction's token balances whose canonical pool it touched."""
    keys = set(keys_of(tx))
    for m in sorted({b["mint"] for b in tx["meta"].get("postTokenBalances") or []} - {SOL_MINT}):
        if canonical_pool(m) in keys:
            return m
    return None


def vault_balance(tx: dict, vault: str) -> tuple[int | None, int | None]:
    """(the vault's SOL before, after) this transaction, lamports; None when the account isn't there."""
    keys = keys_of(tx)
    out = []
    for which in ("preTokenBalances", "postTokenBalances"):
        amt = None
        for b in tx["meta"].get(which) or []:
            if keys[b["accountIndex"]] == vault:
                amt = int(b["uiTokenAmount"]["amount"])
        out.append(amt)
    return out[0], out[1]


def authority_days(authority: str, days: float, now: float) -> dict:
    """Successful and failed transactions of the boost authority per UTC day and hour over the last `days` days."""
    since = now - days * 86400
    per_day: dict[str, dict] = {}
    per_hour: dict[str, int] = {}
    before, pages, sample_pool = None, 0, []
    while True:
        opt = {"limit": 1000, **({"before": before} if before else {})}
        page = call("getSignaturesForAddress", [authority, opt]) or []
        pages += 1
        if not page:
            break
        for s in page:
            t = s.get("blockTime")
            if not t or t < since:
                continue
            day = time.strftime("%Y-%m-%d", time.gmtime(t))
            d = per_day.setdefault(day, {"ok": 0, "failed": 0, "first": t, "last": t})
            d["first"], d["last"] = min(d["first"], t), max(d["last"], t)
            if s.get("err") is None:
                d["ok"] += 1
                per_hour[time.strftime("%Y-%m-%d %H", time.gmtime(t))] = \
                    per_hour.get(time.strftime("%Y-%m-%d %H", time.gmtime(t)), 0) + 1
                sample_pool.append({"signature": s["signature"], "blockTime": t, "slot": s.get("slot")})
            else:
                d["failed"] += 1
        oldest = page[-1].get("blockTime") or 0
        print(f"  paged to {time.strftime('%m-%d %H:%M', time.gmtime(oldest))} ({pages} pages)", flush=True)
        if oldest < since or len(page) < 1000:
            break
        before = page[-1]["signature"]
    return {"per_day": per_day, "per_hour": per_hour, "pages": pages, "buys": sample_pool}


def read_coin(buy_sig: str) -> dict | None:
    """One boosted coin's mechanism numbers from one of the agent's buys on it."""
    tx = get_tx(buy_sig)
    if not tx:
        return None
    mint = coin_of(tx)
    if not mint:
        return {"skipped": "no pool among the accounts"}
    pool = canonical_pool(mint)
    vault = boost_vault(pool)
    sigs = call("getSignaturesForAddress", [vault, {"limit": 200}]) or []
    mig, later, failed = split_sigs(sigs)
    if mig is None:
        return {"mint": mint, "skipped": "no migration on the vault"}
    t0 = mig["blockTime"]
    by_t = {s["blockTime"]: s for s in later}
    chain = [by_t[t] for t in agent_rhythm(sorted(by_t))]
    row: dict = {"mint": mint, "t0": t0, "buys": len(chain), "vault_failed": failed,
                 "other_txs": len(later) - len(chain)}
    if len(chain) >= 5:
        secs = [s["blockTime"] - t0 for s in chain]
        slots = [s["slot"] for s in chain]
        gaps = [b - a for a, b in zip(secs, secs[1:])]
        q = st.quantiles(gaps, n=10) if len(gaps) >= 10 else [min(gaps), max(gaps)]
        row.update(first_s=secs[0], last_s=secs[-1], gap_s=round(st.median(gaps), 2),
                   gap_slots=round((slots[-1] - slots[0]) / (len(chain) - 1), 1),
                   gap_spread_s=round(q[-1] - q[0], 1), gap_max_s=max(gaps))
        last_tx = get_tx(chain[-1]["signature"])
        if last_tx:
            pre, post = vault_balance(last_tx, vault)
            if pre is not None:
                row["last_buy_sol"] = round((pre - (post or 0)) / LAMPORTS, 4)
        # the first buy at or after SALE_S: what the vault still held when our sale window opens
        at_sale = next((s for s, sec in zip(chain, secs) if sec >= SALE_S), None)
        if at_sale is not None:
            tx2 = get_tx(at_sale["signature"])
            if tx2:
                pre, _ = vault_balance(tx2, vault)
                if pre is not None:
                    row["left_at_sale_sol"] = round(pre / LAMPORTS, 4)
                    row["buys_from_sale"] = sum(1 for sec in secs if sec >= SALE_S)
        else:
            row["left_at_sale_sol"], row["buys_from_sale"] = 0.0, 0
    # the curve before the migration: a farmed coin's whole history is a handful of transactions
    curve = call("getSignaturesForAddress", [bonding_curve_address(mint),
                                             {"limit": FARM_SIGS, "before": mig["signature"]}]) or []
    row["curve_sigs_before"] = len(curve)
    row["farmed"] = len(curve) < FARM_SIGS
    if row["farmed"] and curve:
        oldest = min((s.get("blockTime") or t0) for s in curve)
        row["curve_age_s"] = t0 - oldest
    return row


def buy_sizes(mint: str, n: int = 3) -> None:
    """Does the agent buy a fixed SOL amount or a fixed token amount? The first and last `n` buys of one coin: SOL out
    of the vault and tokens out of the pool (token amounts, no price)."""
    pool = canonical_pool(mint)
    vault = boost_vault(pool)
    mig, later, _ = split_sigs(call("getSignaturesForAddress", [vault, {"limit": 200}]) or [])
    if mig is None:
        print(f"  {mint}: no migration")
        return
    by_t = {s["blockTime"]: s for s in later}
    chain = [by_t[t] for t in agent_rhythm(sorted(by_t))]
    picks = chain[:n] + chain[-n:] if len(chain) > 2 * n else chain
    print(f"  {mint[:8]}: {len(chain)} buys")
    for s in picks:
        tx = get_tx(s["signature"])
        if not tx:
            continue
        pre, post = vault_balance(tx, vault)
        toks = None
        for which, sign in (("preTokenBalances", 1), ("postTokenBalances", -1)):
            for b in tx["meta"].get(which) or []:
                if b.get("mint") == mint and b.get("owner") == pool:
                    toks = (toks or 0) + sign * int(b["uiTokenAmount"]["amount"])
        sol = (pre - (post or 0)) / LAMPORTS if pre is not None else None
        print(f"    buy at {s['blockTime'] - mig['blockTime']:4d} s: {sol:.4f} SOL from the vault, "
              f"{(toks or 0) / 1e6:,.0f} tokens out of the pool")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=float, default=3.0)
    ap.add_argument("--sample", type=int, default=30)
    ap.add_argument("--authority", default=REF_AUTHORITY)
    ap.add_argument("--sizes", nargs="*", default=None, help="mints: print their first and last buys' sizes, then stop")
    ap.add_argument("--out", required=True, help="directory for the JSON (kept out of the repo)")
    args = ap.parse_args()
    if args.sizes:
        for m in args.sizes:
            buy_sizes(m)
        return
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    now = time.time() - 900   # the newest buybacks may still be running
    print(f"1. the authority's transactions over {args.days:g} days", flush=True)
    a = authority_days(args.authority, args.days, now)
    for day, d in sorted(a["per_day"].items()):
        hours = (d["last"] - d["first"]) / 3600
        print(f"  {day}: {d['ok']} buys, {d['failed']} failed, {hours:.1f} h covered -> "
              f"~{d['ok'] / 29:.0f} boosted graduations ({d['ok'] / 29 / max(hours, 0.1) * 24:.0f} a day at that pace)")
    buys = a.pop("buys")
    picks = [buys[i * len(buys) // args.sample] for i in range(args.sample)] if buys else []
    print(f"2. {len(picks)} coins, one every ~{args.days * 24 / max(1, len(picks)):.1f} h", flush=True)
    rows = []
    for i, p in enumerate(picks):
        try:
            r = read_coin(p["signature"])
        except Exception as exc:  # noqa: BLE001
            r = {"skipped": f"error: {exc}"}
        if r:
            r["picked_at"] = p["blockTime"]
            rows.append(r)
            print(f"  {i + 1:2d} {time.strftime('%m-%d %H:%M', time.gmtime(p['blockTime']))} "
                  + (f"skipped: {r['skipped']}" if "skipped" in r else
                     f"{'FARMED  ' if r['farmed'] else 'organic '} buys {r['buys']} gap {r.get('gap_s')} s "
                     f"({r.get('gap_slots')} slots, spread {r.get('gap_spread_s')} s) first {r.get('first_s')} "
                     f"last {r.get('last_s')} s; last buy {r.get('last_buy_sol')} SOL; at {SALE_S:.0f} s "
                     f"{r.get('left_at_sale_sol')} SOL left in {r.get('buys_from_sale')} buys"
                     + (f"; curve age {r.get('curve_age_s')} s" if r["farmed"] else "")), flush=True)
    (out / "boost_future_probe.json").write_text(json.dumps({"authority": a, "coins": rows, "now": now}, indent=1))
    good = [r for r in rows if "skipped" not in r and r.get("buys", 0) >= 5]
    if good:
        farmed = sum(r["farmed"] for r in good)
        med = lambda k: st.median([r[k] for r in good if r.get(k) is not None])  # noqa: E731
        print(f"3. {len(good)} coins read: farmed {farmed} ({farmed / len(good):.0%}); median buys {med('buys')}, "
              f"gap {med('gap_s')} s / {med('gap_slots')} slots, spread {med('gap_spread_s')} s, "
              f"last {med('last_s')} s, last buy {med('last_buy_sol')} SOL, "
              f"left at {SALE_S:.0f} s {med('left_at_sale_sol')} SOL")


if __name__ == "__main__":
    main()
