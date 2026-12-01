"""The pump.fun blinding check (names and addresses only; no price is read).

For every listing base and every USD-M perp base, list the CoinGecko coins with the same ticker whose Solana
address ends in "pump" (pump.fun's mint suffix). The hand decisions go in blinding.json (see PLAN.md section 2).

Usage: python -I blinding.py            prints the candidates
"""
import csv
import json
import sys
from collections import defaultdict

sys.path.insert(0, __import__("os").path.dirname(__file__))
from common import HERE, SCRATCH  # noqa: E402
from universe import MULTIPLIERS, funding_months  # noqa: E402


def perp_base(sym):
    b = sym[:-4]
    for pre, _ in sorted(MULTIPLIERS, key=lambda x: -len(x[0])):
        if pre and b.startswith(pre) and len(b) > len(pre):
            return b[len(pre):]
    return b


def main():
    coins = json.loads((SCRATCH / "gecko" / "coins_platforms.json").read_text())
    by_sym = defaultdict(list)
    for c in coins:
        by_sym[(c.get("symbol") or "").upper()].append(c)
    bases = {}
    for r in csv.DictReader(open(HERE / "listings.csv", encoding="utf-8")):
        if r["period"] in ("fit", "score"):
            bases[r["base"]] = "listing"
    for s in funding_months():
        if s.endswith("USDT"):
            bases.setdefault(perp_base(s), "perp")
    out = []
    for b, kind in sorted(bases.items()):
        hits = []
        for c in by_sym.get(b.upper(), []):
            sol = (c.get("platforms") or {}).get("solana") or ""
            if sol.endswith("pump"):
                hits.append((c["id"], c.get("name"), sol))
        if hits:
            others = [(c["id"], c.get("name")) for c in by_sym[b.upper()]
                      if not ((c.get("platforms") or {}).get("solana") or "").endswith("pump")]
            out.append((b, kind, hits, others))
    for b, kind, hits, others in out:
        print(f"{b} [{kind}] pump-mint coins: {[(h[0], h[1]) for h in hits]}  | other coins: {others[:6]}")
    print(len(out), "tickers with a pump.fun-style Solana mint among", len(bases))


if __name__ == "__main__":
    main()
