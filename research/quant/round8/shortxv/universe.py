"""The listing universe from names and dates only (PLAN.md section 2, steps 1-2 and 4). No price is read here.

OKX: the instrument names and settlement times in its daily all-swap funding files (the rates are parsed and cached
for the study, never looked at here) plus today's swap list. Hyperliquid: its perp meta. Binance: data.binance.vision
symbol lists. Writes work/okx_runs.json, work/funding_okx.pkl (cache), universe.csv and work/bn_symbols.txt.

Usage: python -I universe.py okx | hl | binance
"""
import csv
import io
import json
import pickle
import sys
import zipfile
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, __import__("os").path.dirname(__file__))
from common import BLIND_FIRST_DAY, HERE, SCRATCH, WORK, clean, name_blocked, norm_key  # noqa: E402

# Bases that are not crypto tokens or track something else (stablecoins, fiat, commodities, indexes).
NOT_A_COIN = {
    "USDC", "BUSD", "TUSD", "USDP", "DAI", "FDUSD", "UST", "USTC", "USDE", "USD1", "RLUSD", "BFUSD", "PYUSD",
    "EUR", "GBP", "AUD", "JPY", "PAXG", "XAUT", "XAU", "XAG", "XPT", "XPD", "XCU", "CL", "NG", "BZ", "WBTC", "WBETH",
    "BETH", "BNSOL", "STETH", "BTCDOM", "DEFI", "FOOTBALL", "BLUEBIRD", "USDS", "FRAX", "AEUR", "EURI", "U", "XUSD",
    "USDX", "SUSD", "NFTI", "USDG", "USDT", "USDD", "GHO", "EURC", "H100", "DOTECO", "PUMPBTC", "BTC.D",
    "SPACEX",  # a pre-IPO company perp (OKX, delisted)
}


def okx_runs():
    """Days with funding settlements per USDT swap, from the daily all-swap files; cache the settlements too."""
    folder = SCRATCH / "okx_funding"
    files = sorted(folder.glob("*.zip"))
    days = defaultdict(set)
    settle = defaultdict(list)
    for f in files:
        with zipfile.ZipFile(f) as z:
            n = [x for x in z.namelist() if x.endswith(".csv")][0]
            text = z.read(n).decode("utf-8", "replace")
        rd = csv.reader(io.StringIO(text))
        head = next(rd)
        i_n, i_r, i_t = head.index("instrument_name"), head.index("funding_rate"), head.index("funding_time")
        for row in rd:
            inst = row[i_n]
            if not inst.endswith("-USDT-SWAP"):
                continue
            t = int(row[i_t])
            settle[inst].append((t, row[i_r]))
            days[inst].add(datetime.fromtimestamp(t / 1000, tz=timezone.utc).date())
    first_file = date.fromisoformat(files[0].stem)
    last_file = date.fromisoformat(files[-1].stem)
    runs = {}
    for inst, ds in days.items():
        ds = sorted(ds)
        rr, start = [], ds[0]
        for a, b in zip(ds[:-1], ds[1:]):
            if (b - a).days > 7:
                rr.append([start.isoformat(), a.isoformat()])
                start = b
        rr.append([start.isoformat(), ds[-1].isoformat()])
        runs[inst] = rr
    WORK.mkdir(parents=True, exist_ok=True)
    pickle.dump({k: sorted(set(v)) for k, v in settle.items()}, open(WORK / "funding_okx.pkl", "wb"))
    return runs, first_file, last_file


def cmd_okx():
    runs, first_file, last_file = okx_runs()
    inst = {x["instId"]: x for x in json.loads((SCRATCH / "okx_meta" / "swap_instruments.json").read_text())["data"]}
    (WORK / "okx_runs.json").write_text(json.dumps({"first_file": str(first_file), "last_file": str(last_file),
                                                    "runs": runs}))
    rows = []
    names = set(runs) | {k for k in inst if k.endswith("-USDT-SWAP")}
    for n in sorted(names):
        base = n.split("-")[0]
        live = inst.get(n)
        rr = runs.get(n, [])
        first_f = date.fromisoformat(rr[0][0]) if rr else None
        lt = (datetime.fromtimestamp(int(live["listTime"]) / 1000, tz=timezone.utc).date()
              if live and live.get("listTime") else None)
        rec = {"venue": "okx", "inst": n, "base": base, "key": norm_key("okx", base)[0], "mult": 1,
               "live": bool(live), "list_time": str(lt or ""), "first_funding": str(first_f or ""),
               "runs": len(rr), "category": (live or {}).get("instCategory", ""),
               "pre_market_flag": bool(live and (live.get("preMktSwTime") or live.get("ruleType") == "pre_market")),
               "max_leverage": (live or {}).get("lever", ""), "status": ""}
        start = min([d for d in (first_f, lt) if d], default=None)
        if name_blocked(base):
            rec["status"] = "name filter"
        elif rec["category"] in ("3", "4") or base in NOT_A_COIN or base.startswith("TEST"):  # OKX test swaps
            rec["status"] = "not a coin"
        elif start is None:
            rec["status"] = "no date"
        elif first_f is not None and first_f <= first_file + timedelta(days=7):
            rec["status"] = "old (trading when the files start)"
        elif start >= BLIND_FIRST_DAY:
            rec["status"] = "blind (on/after 2026-10-17)"
        else:
            rec["status"] = "candidate"
        rows.append(rec)
    write_universe("okx", rows)


def cmd_hl():
    meta = json.loads((SCRATCH / "hl_meta" / "meta.json").read_text())
    rows = []
    for a in meta["universe"]:
        n = a["name"]
        key, mult = norm_key("hl", n)
        rec = {"venue": "hl", "inst": n, "base": n, "key": key, "mult": mult, "live": not a.get("isDelisted", False),
               "list_time": "", "first_funding": "", "runs": "", "category": "",
               "pre_market_flag": "", "max_leverage": a["maxLeverage"], "status": "candidate"}
        if name_blocked(n):
            rec["status"] = "name filter"
        elif key in NOT_A_COIN:
            rec["status"] = "not a coin"
        rows.append(rec)
    write_universe("hl", rows)


def write_universe(venue, rows):
    path = HERE / "universe.csv"
    old = [r for r in csv.DictReader(open(path, encoding="utf-8"))] if path.exists() else []
    old = [r for r in old if r["venue"] != venue]
    out = old + rows
    fields = list(rows[0])
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        for r in out:
            if r["status"] == "name filter":
                r = {**r, "inst": "[withheld]", "base": "[withheld]", "key": "[withheld]"}
            w.writerow({k: clean(str(r.get(k, ""))) for k in fields})
    c = defaultdict(int)
    for r in rows:
        c[r["status"]] += 1
    print(venue, dict(c))


def cmd_binance():
    """Binance spot and USD-M symbols whose key matches any OKX or Hyperliquid key (names only)."""
    from blinding import decide, gecko_by_symbol, load_decisions
    sy = json.loads((SCRATCH / "bn_meta" / "symbols.json").read_text())
    by, dec = gecko_by_symbol(), load_decisions()
    keys = {r["key"] for r in csv.DictReader(open(HERE / "universe.csv", encoding="utf-8"))
            if r["status"] == "candidate"}
    keys = {k for k in keys if decide(k, by, dec)[0]}  # pump.fun and uncertain coins are never downloaded
    # A coin's first Binance pair is its USDT, BTC, BUSD or BNB pair (other quotes are added later); the matching
    # is ordered so that e.g. "...FDUSD" is not read as base + "USD".
    quotes = ("USDT", "FDUSD", "BUSD", "USDC", "TUSD", "BTC", "ETH", "BNB", "TRY", "EUR")
    keep_quotes = {"USDT", "BUSD", "BTC", "BNB"}
    want = []
    for s in sy["spot_klines"]:
        for q in quotes:
            if s.endswith(q) and len(s) > len(q):
                if q in keep_quotes and norm_key("binance", s[:-len(q)])[0] in keys:
                    want.append(f"spot {s}")
                break
    for s in sy["um_klines"]:
        if s.endswith("USDT") or s.endswith("USDC"):
            if norm_key("binance", s[:-4])[0] in keys:
                want.append(f"um {s}")
    (WORK / "bn_symbols.txt").write_text("\n".join(sorted(set(want))) + "\n", encoding="utf-8")
    print(len(set(want)), "Binance symbols match a candidate key")


if __name__ == "__main__":
    {"okx": cmd_okx, "hl": cmd_hl, "binance": cmd_binance}[sys.argv[1]]()
