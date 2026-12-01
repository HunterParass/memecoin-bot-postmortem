"""The pump.fun blinding check (names and addresses only; no price is read). PLAN.md section 2, step 3.

For every candidate key (and, later, every null-pool key) list CoinGecko's coins with the same ticker: those with a
Solana mint ending in "pump" (pump.fun's suffix), Solana-only coins, and the rest. Hand decisions go in
blinding.json; `decide()` applies them together with the automatic rules:
  - a key in round8/shortnew's blinding lists (excluded listings and null bases) is out;
  - a key with a pump-suffix coin of the same ticker is out, unless blinding.json keeps it by name;
  - a key with no CoinGecko coin of that ticker is out (uncertain);
  - a key with a Solana-only coin of that ticker is out unless blinding.json keeps it by name;
  - blinding.json's "excluded" list is out.

Usage: python -I blinding.py FILE_OF_KEYS     prints the cases that need a hand decision
"""
import json
import sys
from collections import defaultdict

sys.path.insert(0, __import__("os").path.dirname(__file__))
from common import HERE, SCRATCH, SHORTNEW, clean  # noqa: E402


def gecko_by_symbol():
    coins = json.loads((SCRATCH / "gecko" / "coins_platforms.json").read_text())
    by = defaultdict(list)
    for c in coins:
        by[(c.get("symbol") or "").upper()].append(c)
    return by


def classify(key, by):
    cs = by.get(key.upper(), [])
    pump, solonly, other = [], [], []
    for c in cs:
        pl = {k: v for k, v in (c.get("platforms") or {}).items() if k and v}
        sol = pl.get("solana", "")
        if sol.endswith("pump"):
            pump.append(c)
        elif sol and set(pl) == {"solana"}:
            solonly.append(c)
        else:
            other.append(c)
    return pump, solonly, other


def load_decisions():
    p = HERE / "blinding.json"
    return json.loads(p.read_text()) if p.exists() else {"kept": {}, "excluded": {}}


def decide(key, by=None, dec=None):
    """(allowed, reason) for a token key."""
    by = by or gecko_by_symbol()
    dec = dec or load_decisions()
    sn = json.loads((SHORTNEW / "blinding.json").read_text())
    if key in sn["excluded_listings"] or key in sn["excluded_null_bases"]:
        return False, "pump.fun (shortnew's list)"
    if key in dec["excluded"]:
        return False, dec["excluded"][key]
    pump, solonly, other = classify(key, by)
    if key in dec["kept"]:
        return True, dec["kept"][key]
    if pump:
        return False, "a coin of this ticker has a pump.fun mint"
    if not (pump or solonly or other):
        return False, "no CoinGecko coin of this ticker (uncertain)"
    if solonly:
        return False, "a Solana-only coin of this ticker (uncertain)"
    return True, "no pump.fun or Solana-only coin of this ticker"


def main(keyfile):
    by = gecko_by_symbol()
    dec = load_decisions()
    keys = sorted({x.strip() for x in open(keyfile, encoding="utf-8") if x.strip()})
    n_auto_ok = 0
    for k in keys:
        ok, why = decide(k, by, dec)
        pump, solonly, other = classify(k, by)
        if k in dec["kept"] or k in dec["excluded"]:
            continue
        if ok:
            n_auto_ok += 1
            continue
        if why.startswith("pump.fun (shortnew"):
            continue
        nm = lambda xs: [clean(x.get("name") or "")[:28] for x in xs[:4]]  # noqa: E731
        print(f"{k:12s} {why[:40]:40s} pump={nm(pump)} sol={nm(solonly)} other={nm(other)} n={len(other)}")
    print(len(keys), "keys;", n_auto_ok, "allowed automatically")


if __name__ == "__main__":
    main(sys.argv[1])
