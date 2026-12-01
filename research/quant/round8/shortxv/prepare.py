"""Null pools and draws, and the download plans that follow from the event table (PLAN.md section 5).

  python -I prepare.py nullplan    draw 10 established perps per (venue, entry month) -> null_draws.json and plans
  python -I prepare.py tierlist    OKX swap families whose position tiers are needed (test 2)

Names, dates and blinding decisions only: no price, volume or funding value is read here.
"""
import csv
import json
import re
import sys
from collections import defaultdict
from datetime import date, timedelta

import numpy as np

sys.path.insert(0, __import__("os").path.dirname(__file__))
from blinding import decide, gecko_by_symbol, load_decisions  # noqa: E402
from common import HERE, LAST_EXIT, SCRATCH, WORK, name_blocked, norm_key  # noqa: E402
from events import hl_candles  # noqa: E402

SEED = 20261130


def month_start(m):
    return date(int(m[:4]), int(m[5:]), 1)


def month_end(m):
    s = month_start(m)
    return (date(s.year + (s.month == 12), s.month % 12 + 1, 1) - timedelta(days=1))


def binance_established():
    """Key -> first month of a Binance USD-M perp's funding files (shortnew's 'established' test)."""
    keys = json.loads((SCRATCH / "bn_meta" / "funding_keys.json").read_text())
    pat = re.compile(r"fundingRate/([^/]+)/\1-fundingRate-(\d{4}-\d{2})\.zip$")
    first = {}
    for k in keys:
        m = pat.search(k)
        if m and m.group(1).endswith("USDT"):
            key = norm_key("binance", m.group(1)[:-4])[0]
            first[key] = min(first.get(key, "9999"), m.group(2))
    return first


def events():
    return [r for r in csv.DictReader(open(HERE / "events.csv", encoding="utf-8")) if r["status"] == "ok"
            and r["period"] in ("score", "context")]


def okx_listing_days():
    """OKX swap -> (first day on OKX, set of months with settlements), from the funding files and list times."""
    runs = json.loads((WORK / "okx_runs.json").read_text())["runs"]
    out = {}
    uni = {r["inst"]: r for r in csv.DictReader(open(HERE / "universe.csv", encoding="utf-8")) if r["venue"] == "okx"}
    for inst, rr in runs.items():
        months = set()
        for a, b in rr:
            x = date.fromisoformat(a)
            while x <= date.fromisoformat(b):
                months.add(x.strftime("%Y-%m"))
                x = date(x.year + (x.month == 12), x.month % 12 + 1, 1)
        first = date.fromisoformat(rr[0][0])
        lt = uni.get(inst, {}).get("list_time")
        if lt:
            first = min(first, date.fromisoformat(lt))
        out[inst] = (first, months, uni.get(inst, {}))
    return out


def cmd_nullplan():
    ev = events()
    by, dec = gecko_by_symbol(), load_decisions()
    bn_est = binance_established()
    ev_days = defaultdict(list)
    for r in ev:
        ev_days[r["key"]].append(date.fromisoformat(r["P"]))
    # every event candidate's key and first day (all sets), so no new token is a null coin within 365 days
    for r in csv.DictReader(open(HERE / "events.csv", encoding="utf-8")):
        ev_days[r["key"]].append(date.fromisoformat(r["P"]))
    okx = okx_listing_days()
    hl_meta = json.loads((SCRATCH / "hl_meta" / "meta.json").read_text())["universe"]
    hl_first = {}
    hl_months = {}
    uni_hl = {r["inst"]: r for r in csv.DictReader(open(HERE / "universe.csv", encoding="utf-8")) if r["venue"] == "hl"}
    for a in hl_meta:
        u = uni_hl.get(a["name"])
        if not u or u["status"] != "candidate":
            continue
        k = hl_candles(a["name"])
        if k is None or k.empty:
            continue
        hl_first[a["name"]] = k.index.min()
        hl_months[a["name"]] = {x.strftime("%Y-%m") for x in k.index}

    def allowed(venue, inst, key, uni_row):
        if uni_row.get("status") in ("name filter", "not a coin"):
            return False
        if venue == "okx" and uni_row.get("category") in ("3", "4"):
            return False
        return decide(key, by, dec)[0]

    def established(first_on_venue, key, m):
        ms = month_start(m)
        if first_on_venue <= ms - timedelta(days=365):
            return True
        ym = int(m[:4]) * 12 + int(m[5:]) - 1 - 12
        need = max(f"{ym // 12:04d}-{ym % 12 + 1:02d}", "2020-01")
        return first_on_venue <= ms - timedelta(days=30) and bn_est.get(key, "9999") <= need

    def recent_event(key, m):
        ms, me = month_start(m), month_end(m)
        return any(ms - timedelta(days=365) <= p <= me for p in ev_days.get(key, []))

    months = defaultdict(set)
    for r in ev:
        months[r["venue"]].add(r["E"][:7])
    draws, api, files, hlf = {}, set(), set(), set()
    for venue in ("okx", "hl"):
        for m in sorted(months[venue]):
            pool = []
            if venue == "okx":
                for inst, (first, ms_, u) in sorted(okx.items()):
                    key = inst.split("-")[0]
                    if m not in ms_ or not allowed("okx", inst, key, u or {"status": "candidate"}):
                        continue
                    if established(first, key, m) and not recent_event(key, m):
                        pool.append(inst)
            else:
                for coin, first in sorted(hl_first.items()):
                    key = norm_key("hl", coin)[0]
                    if m not in hl_months[coin] or not allowed("hl", coin, key, uni_hl[coin]):
                        continue
                    if established(first, key, m) and not recent_event(key, m):
                        pool.append(coin)
            y, mo = int(m[:4]), int(m[5:])
            rng = np.random.default_rng(SEED + 12 * y + mo + (100_000 if venue == "hl" else 0))
            pick = sorted(rng.choice(pool, size=min(10, len(pool)), replace=False).tolist()) if pool else []
            # A name-filtered OKX swap slipped into the pool (its universe row is withheld, so the status lookup
            # missed it); it is dropped after the draw so every other draw keeps its seed (PLAN.md Amendments).
            pick = [c for c in pick if not name_blocked(c)]
            draws[f"{venue} {m}"] = {"pool_size": len(pool), "coins": pick}
            # 30 days of volume before an entry, 30-day holds (+1 for the later-entry option): one OKX request
            a = month_start(m) - timedelta(days=30)
            b = min(month_end(m) + timedelta(days=32), LAST_EXIT)
            for c in pick:
                if venue == "okx":
                    live = (okx[c][2] or {}).get("live") == "True"
                    if live:
                        api.add((c, a.isoformat(), b.isoformat()))
                    else:
                        x = a
                        while x <= b:
                            files.add((c, x.strftime("%Y-%m")))
                            x = date(x.year + (x.month == 12), x.month % 12 + 1, 1)
                else:
                    hlf.add((c, (month_start(m) - timedelta(days=1)).isoformat(), b.isoformat()))
    for r in ev:  # the events' own Hyperliquid funding: from the day before entry to 32 days after
        if r["venue"] == "hl":
            e = date.fromisoformat(r["E"])
            hlf.add((r["inst"], (e - timedelta(days=1)).isoformat(),
                     min(e + timedelta(days=32), LAST_EXIT).isoformat()))
    (HERE / "null_draws.json").write_text(json.dumps(draws, indent=1))
    (WORK / "null_okx_api.json").write_text(json.dumps(sorted(api)))
    (WORK / "null_okx_files.json").write_text(json.dumps(sorted(files)))
    (WORK / "hl_funding_plan.json").write_text(json.dumps(sorted(hlf)))
    sizes = [v["pool_size"] for v in draws.values()]
    print(len(draws), "venue-months; pool sizes", min(sizes), "-", max(sizes), ";", len(api), "OKX API windows,",
          len(files), "OKX files,", len(hlf), "HL funding windows")


def cmd_tierlist():
    """Every live OKX crypto USDT swap family (the median for swaps no longer listed needs the 2023-2026 ones)."""
    fams = []
    for r in csv.DictReader(open(HERE / "universe.csv", encoding="utf-8")):
        if r["venue"] == "okx" and r["live"] == "True" and r["category"] not in ("3", "4") \
                and r["status"] not in ("name filter", "not a coin"):
            fams.append(r["inst"].replace("-SWAP", ""))
    (WORK / "okx_families.txt").write_text("\n".join(sorted(set(fams))) + "\n")
    print(len(set(fams)), "families")


if __name__ == "__main__":
    {"nullplan": cmd_nullplan, "tierlist": cmd_tierlist}[sys.argv[1]]()
