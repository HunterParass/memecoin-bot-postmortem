"""Does the chain tape give the same tape features as pump.fun's list did? (the fifteenth review, Nov 8)

The Nov 6 amendment to T and M (research/EXPOSURE_LOG.md) says the chain tape (memebot/data/chain_tape.py) yields
"the same rows, same features, same cuts" as pump.fun's trade list. This checks that on F's coins, whose list tapes
are recorded in research/shadow_oct16.csv (triggers Sept 25 - Oct 16: already-read exploratory data), by rebuilding
the tape from the public RPC: the bonding curve's signatures, then each transaction, parsed with chain_tape.trades_of
and summarised with analysis.tape.curve_tape_features, exactly as the bot does. It prints the two sources' tape_buyers,
n_trades, sell_share and top10_share side by side. Mechanism data only: no price after the trigger, no result.

Network: the public RPC at 0.3 requests a second or less (20 agents share it), backoff on 429; ~17 minutes a coin.

  python research/review15_tape_check.py <mint> [<mint> ...]
"""

from __future__ import annotations

import csv
import json
import re
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from memebot.analysis.tape import curve_tape_features  # noqa: E402
from memebot.data.chain_tape import trades_of  # noqa: E402
from memebot.data.pool_price import bonding_curve_address  # noqa: E402

RPC = "https://api.mainnet-beta.solana.com"
MIN_GAP_S = 3.4          # 0.3 requests a second at most
WANT_TRADES = 300        # pump.fun's trades_before(pages=3)
_last = [0.0]


def rpc(method: str, params: list):
    """One JSON-RPC call, paced, with backoff on 429 and transient errors."""
    delay = 5.0
    for _ in range(8):
        wait = _last[0] + MIN_GAP_S - time.time()
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
        req = urllib.request.Request(RPC, body, {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                out = json.loads(r.read())
            err = out.get("error")
            if err and err.get("code") == -32015 and len(params) > 1:   # a newer transaction version: ask for it
                m = re.search(r"version \((\d+)\)", str(err.get("message")))
                params[1]["maxSupportedTransactionVersion"] = int(m.group(1)) if m else 255
                continue
            if err:
                raise RuntimeError(err)
            return out["result"]
        except Exception as exc:   # 429 or a hiccup: back off
            print(f"    {method}: {str(exc)[:80]}; waiting {delay:.0f} s", flush=True)
            time.sleep(delay)
            delay = min(delay * 2, 120.0)
    raise SystemExit(f"{method} kept failing")


def f_row(mint: str) -> dict | None:
    for r in csv.DictReader(open(ROOT / "research" / "shadow_oct16.csv", encoding="utf-8")):
        if r["mint"] == mint and r.get("tape_n_trades"):
            return r
    return None


def signatures_before(curve: str, before_ts: float, need_txs: int) -> list[dict]:
    """The curve's transactions (newest first) with blockTime < before_ts, enough for `need_txs` of them."""
    out, before = [], None
    while len(out) < need_txs:
        params = [curve, {"limit": 1000, **({"before": before} if before else {})}]
        page = rpc("getSignaturesForAddress", params)
        if not page:
            break
        for s in page:
            if s.get("err") is None and s.get("blockTime") and s["blockTime"] < before_ts:
                out.append(s)
        before = page[-1]["signature"]
        if len(page) < 1000:
            break
    return out


def chain_tape(mint: str, trigger_ts: float) -> tuple[list[list], bool]:
    curve = bonding_curve_address(mint)
    sigs = signatures_before(curve, trigger_ts, WANT_TRADES + 60)   # some transactions hold no trade
    print(f"  {len(sigs)} curve transactions before the trigger fetched (signatures)", flush=True)
    trades: list[list] = []
    for i, s in enumerate(sigs):
        tx = rpc("getTransaction", [s["signature"], {"encoding": "json", "maxSupportedTransactionVersion": 0}])
        if tx:
            trades = trades_of(tx, mint) + trades    # newest first in sigs: prepend to keep oldest first
        if len(trades) >= WANT_TRADES:
            break
        if i % 50 == 49:
            print(f"    {i + 1} transactions read, {len(trades)} trades", flush=True)
    complete = len(trades) < WANT_TRADES and len(sigs) < WANT_TRADES + 60
    return trades[-WANT_TRADES:], complete


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 1
    for mint in argv:
        r = f_row(mint)
        if r is None:
            print(f"{mint}: not in F with a tape")
            continue
        ts = datetime.strptime(r["time_utc"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp()
        print(f"{mint} (trigger {r['time_utc']}, F's list tape: {r['tape_n_trades']} trades, {r['tape_buyers']} "
              f"buyers, sell_share {r['tape_sell_share']}, top10 {r['tape_top10_share']}, complete "
              f"{r['tape_complete']})")
        t0 = time.time()
        trades, complete = chain_tape(mint, ts)
        f = curve_tape_features(trades, ts, complete)
        print(f"  CHAIN ({time.time() - t0:.0f} s): {f.get('n_trades')} trades, {f.get('buyers')} buyers, sell_share "
              f"{f.get('sell_share', 0):.4f}, top10 {f.get('top10_share', 0):.4f}, complete {complete}; first trade "
              f"{datetime.fromtimestamp(trades[0][0], tz=timezone.utc) if trades else None}")
        for k in ("buyers", "n_trades", "sell_share", "top10_share", "flipper_share", "avg_buy_sol", "buyers_5m"):
            a, b = r.get(f"tape_{k}"), f.get(k)
            print(f"    {k:14s} list {a!s:>10}  chain {b if b is None else round(b, 4)!s:>10}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
