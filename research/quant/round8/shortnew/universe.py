"""The listings and the perp universe, from names and dates only (no price is read here).

Listings: round 6's committed list of new Binance spot listings (symbol and first day only, taken from its
listing_trades_*.csv; no other column is read). Perps: data.binance.vision's monthly funding file names give the
months each USD-M perpetual traded. Writes listings.csv and perp_months.json (scratch).

Usage: python -I universe.py
"""
import csv
import json
import re
import sys
from collections import defaultdict
from datetime import date

sys.path.insert(0, __import__("os").path.dirname(__file__))
from common import (  # noqa: E402
    ALTMOM,
    BLIND_FIRST_DAY,
    FIT_FROM,
    FIT_TO,
    HERE,
    SCORE_FROM,
    SCORE_TO,
    SCRATCH,
    UNLOCKS,
)

MULTIPLIERS = [("", 1), ("1000", 1000), ("1000000", 1_000_000), ("1M", 1_000_000), ("10000", 10_000)]
# Bases never used as null coins (they track something else): stablecoins, fiat, wrapped/staked, gold, indexes.
NOT_A_COIN = {
    "USDC", "BUSD", "TUSD", "USDP", "DAI", "FDUSD", "UST", "USTC", "USDE", "USD1", "RLUSD", "BFUSD", "PYUSD",
    "EUR", "GBP", "AUD", "PAXG", "XAUT", "XAU", "XAG", "WBTC", "WBETH", "BETH", "BNSOL", "STETH", "BTCDOM",
    "DEFI", "FOOTBALL", "BLUEBIRD", "USDS", "FRAX", "AEUR", "EURI", "U", "XUSD", "USDX", "SUSD",
}


def funding_months():
    keys = json.loads((SCRATCH / "s3_meta" / "funding_keys.json").read_text())
    pat = re.compile(r"fundingRate/([^/]+)/\1-fundingRate-(\d{4}-\d{2})\.zip$")
    out = defaultdict(set)
    for k in keys:
        m = pat.search(k)
        if m:
            out[m.group(1)].add(m.group(2))
    return {s: sorted(v) for s, v in out.items()}


def main():
    fm = funding_months()
    (SCRATCH / "s3_meta" / "perp_months.json").write_text(json.dumps(fm))
    llama = {}
    for r in csv.DictReader(open(UNLOCKS / "universe.csv", encoding="utf-8")):
        if r["spot"] and not r["exclude"]:
            llama[r["spot"]] = r["slug"]
    seen = set()
    for f in ("listing_trades_fit.csv", "listing_trades_scored.csv"):
        with open(ALTMOM / f, encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                seen.add((r["symbol"], r["day"]))  # only these two columns are read
    rows = []
    for sym, day in sorted(seen, key=lambda x: (x[1], x[0])):
        d = date.fromisoformat(day)
        clean = sym.split("~")[0]
        base = clean[:-4]
        period = "fit" if FIT_FROM <= d <= FIT_TO else "score" if SCORE_FROM <= d <= SCORE_TO else "out"
        if d >= BLIND_FIRST_DAY:
            period = "blind"
        perp, mult = "", ""
        for pre, m in MULTIPLIERS:
            if f"{pre}{base}USDT" in fm:
                perp, mult = f"{pre}{base}USDT", m
                break
        months = fm.get(perp, [])
        rows.append({"symbol": sym, "base": base, "day": day, "period": period, "perp": perp, "mult": mult,
                     "perp_first_month": months[0] if months else "", "perp_last_month": months[-1] if months else "",
                     "llama_slug": llama.get(clean, "")})
    with open(HERE / "listings.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    by = defaultdict(lambda: defaultdict(int))
    for r in rows:
        by[r["period"]]["listings"] += 1
        by[r["period"]]["perp symbol"] += bool(r["perp"])
        by[r["period"]]["llama"] += bool(r["llama_slug"])
    print(json.dumps(by, indent=1))
    print("perps with funding files:", len(fm))


def show_perps():
    """Print every USDT perp that started by Oct 2025 (names and first months only), to check for non-coins."""
    fm = funding_months()
    usdt = {s: v for s, v in fm.items() if s.endswith("USDT")}
    print(len(usdt), "USDT perps with funding files")
    print(" ".join(f"{s}:{v[0]}" for s, v in sorted(usdt.items()) if v[0] <= "2025-10"))


if __name__ == "__main__":
    if sys.argv[1:] == ["--perps"]:
        show_perps()
    else:
        main()
