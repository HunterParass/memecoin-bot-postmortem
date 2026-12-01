"""The pump.fun blinding check for the event coins (names and addresses only; no price is read).

For every Upbit/Coinbase event coin, list the CoinGecko coins with the same ticker whose Solana address ends in
"pump" (pump.fun's mint suffix). Hand decisions go in blinding.json (PLAN.md section 2, rule 2); shortnew's own
decisions (round8/shortnew/blinding.json) are applied too.

Usage: python -I blinding.py            prints the candidates
"""
import csv
import json
import sys
from collections import defaultdict

sys.path.insert(0, __import__("os").path.dirname(__file__))
from common import LISTINGS7, SCRATCH  # noqa: E402


def main():
    coins = json.loads((SCRATCH / "gecko" / "coins_platforms.json").read_text())
    by_sym = defaultdict(list)
    for c in coins:
        by_sym[(c.get("symbol") or "").upper()].append(c)
    ev = [r for r in csv.DictReader(open(LISTINGS7 / "events.csv", encoding="utf-8"))
          if r["exchange"] in ("upbit", "coinbase")]
    seen = defaultdict(list)
    for r in ev:
        seen[r["coin"]].append(f"{r['exchange']} {r['t_utc'][:10]}")
    n = 0
    for b in sorted(seen):
        hits = [(c["id"], c.get("name")) for c in by_sym.get(b.upper(), [])
                if ((c.get("platforms") or {}).get("solana") or "").endswith("pump")]
        if hits:
            n += 1
            others = [(c["id"], c.get("name")) for c in by_sym[b.upper()]
                      if not ((c.get("platforms") or {}).get("solana") or "").endswith("pump")]
            print(f"{b} {seen[b][:3]} pump-mint: {hits[:4]} | others: {others[:5]}")
    print(n, "event tickers with a pump.fun-style Solana mint among", len(seen))


if __name__ == "__main__":
    main()
