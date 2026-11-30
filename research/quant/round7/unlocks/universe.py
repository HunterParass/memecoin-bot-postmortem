"""Map DefiLlama's tokens to Binance symbols and apply the blinding exclusions (metadata only: no price is read).

Inputs (scratch): meta/coingecko_coins_list.json, platforms/coingecko_coins_platforms.json, meta/s3_*.xml listings.
Output: universe.csv (one row per DefiLlama token: ticker, Binance spot and USD-M perpetual symbols, exclusions),
spot_symbols.txt (Binance spot symbols to download, BTC first).

Usage: python -I universe.py
"""
import csv
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import BLIND_FIRST_TRADE, HERE, SCRATCH  # noqa: E402


def s3_symbols(kind):
    out = set()
    for f in glob.glob(os.path.join(SCRATCH, "meta", f"s3_data_{kind}_*.xml")):
        for p in re.findall(r"<CommonPrefixes><Prefix>([^<]*)</Prefix>", open(f).read()):
            out.add(p.rstrip("/").split("/")[-1])
    return out


def main():
    cg = {c["id"]: c for c in json.load(open(os.path.join(SCRATCH, "meta", "coingecko_coins_list.json")))}
    plat = {c["id"]: c.get("platforms") or {} for c in
            json.load(open(os.path.join(SCRATCH, "platforms", "coingecko_coins_platforms.json")))}
    spot = s3_symbols("spot_monthly_klines_")
    umk = s3_symbols("futures_um_monthly_klines_")
    umf = s3_symbols("futures_um_monthly_fundingRate_")
    toks = list(csv.DictReader(open(os.path.join(HERE, "tokens_llama.csv"))))
    for t in toks:  # DefiLlama writes a few ids in capitals (e.g. "IOTA"); CoinGecko ids are lower case
        t["gecko_id"] = t["gecko_id"].strip().lower()
    # one DefiLlama file per CoinGecko id: keep the one with the most unlock days
    best = {}
    for t in toks:
        g = t["gecko_id"]
        if not g:
            continue
        if g not in best or int(t["n_unlock_days_ge_0.1pct"]) > int(best[g]["n_unlock_days_ge_0.1pct"]):
            best[g] = t
    rows = []
    for t in toks:
        g = t["gecko_id"]
        r = {"slug": t["slug"], "name": t["name"], "gecko_id": g, "ticker": "", "spot": "", "perp": "",
             "first_unlocked_day": t["first_unlocked_day"],
             "has_teaminv": int(bool({"insiders", "privateSale"} & set(t["categories"].split("|")))), "exclude": ""}
        if not g:
            r["exclude"] = "no CoinGecko id"
        elif best[g]["slug"] != t["slug"]:
            r["exclude"] = f"duplicate of {best[g]['slug']}"
        elif g not in cg:
            r["exclude"] = "CoinGecko id not in coin list"
        else:
            tick = cg[g]["symbol"].upper()
            r["ticker"] = tick
            sol = str(plat.get(g, {}).get("solana") or "")
            if sol.endswith("pump") or g == "pump-fun":
                r["exclude"] = "blinding: pump.fun"
            elif t["first_unlocked_day"] and t["first_unlocked_day"] >= BLIND_FIRST_TRADE.isoformat():
                r["exclude"] = "blinding: first unlock on or after 2026-10-17"
            elif "tokenized-stock" in g or "xstock" in g:
                r["exclude"] = "tokenized stock"
            if f"{tick}USDT" in spot:
                r["spot"] = f"{tick}USDT"
            for pre in ("", "1000", "1000000"):
                s = f"{pre}{tick}USDT"
                if s in umk and s in umf:
                    r["perp"] = s
                    break
            if not r["spot"] and not r["exclude"]:
                r["exclude"] = "not on Binance spot (USDT)"
        rows.append(r)
    # the same Binance symbol claimed by two CoinGecko ids is ambiguous: keep neither until the price check
    claims = {}
    for r in rows:
        if r["spot"] and not r["exclude"]:
            claims.setdefault(r["spot"], []).append(r)
    for sym, rs in claims.items():
        if len(rs) > 1:
            for r in rs:
                r["exclude"] = f"ambiguous ticker {sym}: " + ",".join(x["gecko_id"] for x in rs)
    with open(os.path.join(HERE, "universe.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    keep = sorted({r["spot"] for r in rows if r["spot"] and not r["exclude"]})
    with open(os.path.join(SCRATCH, "spot_symbols.txt"), "w") as fh:
        fh.write("\n".join(["BTCUSDT", "ETHUSDT", "SOLUSDT"] + [s for s in keep if s not in
                                                                ("BTCUSDT", "ETHUSDT", "SOLUSDT")]) + "\n")
    n_perp = sum(1 for r in rows if r["perp"] and not r["exclude"])
    from collections import Counter

    print(f"tokens {len(rows)}; usable on Binance spot {len(keep)}; with a perp {n_perp}")
    print(Counter(r["exclude"].split(":")[0] for r in rows))


if __name__ == "__main__":
    main()
