"""Download each pool wallet's daily cumulative PnL series (PLAN.md section 1), compactly.

    python -I fetch_pnl.py --wallets <pool_wallets.txt> --out <empty scratch folder>    # resumable

Writes pnl.jsonl: {"w": wallet, "pts": [[ts, realized_pnl, unrealized_pnl, volume_usdc, trade_count], ...]}
(pts empty when Polymarket has no series for the address).
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder; ours is trusted
import net  # noqa: E402

URL = "https://data-api.polymarket.com/v2/user-pnl"
FIELDS = ("realized_pnl", "unrealized_pnl", "volume_usdc", "trade_count")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--wallets", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    fn = os.path.join(a.out, "pnl.jsonl")
    done = set()
    if os.path.exists(fn):
        for line in open(fn):
            try:
                done.add(json.loads(line)["w"])
            except (ValueError, KeyError):
                pass
    ws = [w.strip() for w in open(a.wallets) if w.strip() and w.strip() not in done]
    print(f"{len(done)} done, {len(ws)} to fetch")
    t0 = time.time()
    with open(fn, "a") as f:
        for i, w in enumerate(ws):
            try:
                d = net.get(URL, {"user": w, "interval": "all", "fidelity": "1d"}).get("data") or {}
            except RuntimeError as e:
                print("skip", w[:10], str(e)[:120])
                continue
            pts = [[p["timestamp"]] + [p.get(k) for k in FIELDS] for p in (d.get("points") or [])]
            f.write(json.dumps({"w": w, "pts": pts}, separators=(",", ":")) + "\n")
            f.flush()
            if (i + 1) % 100 == 0:
                print(f"{i + 1}/{len(ws)} ({time.time() - t0:.0f}s)")
                sys.stdout.flush()


if __name__ == "__main__":
    main()
