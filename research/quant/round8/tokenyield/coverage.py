"""Step 3 (no prices): per token, its DefiLlama coverage, holders revenue, supply file, Binance pair and dates, and
the exclusions; then month-by-month counts of candidates. Writes tokens.json and coverage.txt.

  python -I coverage.py
"""
import json
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timezone

sys.path.insert(0, __import__("os").path.dirname(__file__))
from common import BLIND_DAY, HERE, SCRATCH  # noqa: E402
from universe import exclusion_reason, meme_reason  # noqa: E402


def load(p, default=None):
    try:
        return json.loads((SCRATCH / p).read_text())
    except (OSError, ValueError):
        return default


def day(ts):
    return datetime.fromtimestamp(int(ts), tz=timezone.utc).date()


def series(slug, dt):
    d = load(f"llama_summary/{slug}__{dt}.json", {}) or {}
    out = {}
    for ts, v in d.get("totalDataChart") or []:
        try:
            out[day(ts)] = out.get(day(ts), 0.0) + float(v or 0.0)
        except (TypeError, ValueError):
            continue
    return out


def emissions_by_gecko():
    res = {}
    for f in sorted((SCRATCH / "llama_emissions").glob("*.json")):
        if f.name.startswith("_"):
            continue
        try:
            d = json.loads(f.read_text())
        except ValueError:
            continue
        gid = d.get("gecko_id")
        if not gid:
            continue
        secs = (d.get("documentedData") or {}).get("data") or []
        ts = [p.get("timestamp") for s in secs for p in (s.get("data") or []) if p.get("timestamp")]
        res.setdefault(gid, []).append({"slug": f.name[:-5], "first": str(day(min(ts))) if ts else None,
                                        "last": str(day(max(ts))) if ts else None,
                                        "max_supply": (d.get("supplyMetrics") or {}).get("maxSupply")})
    return res


def main():
    ents = json.loads((HERE / "entities_mapped.json").read_text())
    cg = {c["id"]: c for c in load("coingecko_list/coins_list_platforms.json")}
    ei = load("binance_meta/exchangeinfo.json")
    status = {x["symbol"]: x["status"] for x in ei["symbols"]}
    months = load("binance_months/months.json", {})
    emis = emissions_by_gecko()
    bases_all = {x["baseAsset"] for x in ei["symbols"]}
    by_gid = defaultdict(list)
    for e in ents:
        by_gid[e["gecko_id"]].append(e)
    toks = []
    for gid, es in sorted(by_gid.items()):
        c = cg.get(gid) or {}
        base = (c.get("symbol") or "").upper()
        pair = base + "USDT"
        m = months.get(pair) or []
        first_daily = (months.get(pair + "#daily") or [None])[0]
        first_day = (m[0] + "-01") if m and m[0] < "2026-10" else first_daily
        coin = load(f"coingecko_coin/{gid}.json", {}) or {}
        cats = coin.get("categories") or []
        why = exclusion_reason(base, bases_all) or meme_reason(gid, c.get("platforms"), cats)
        if not why and (first_day is None or first_day >= BLIND_DAY):
            why = "blinded or never traded (first Binance day on/after 2026-10-17, or no file)"
        if not why and not coin:
            why = "no CoinGecko record (categories unknown)"
        fees = defaultdict(float)
        hold = defaultdict(float)
        for e in es:
            for k, v in series(e["slug"], "dailyFees").items():
                fees[k] += v
            for k, v in series(e["slug"], "dailyHoldersRevenue").items():
                hold[k] += v
        fee_days = sorted(fees)
        hold_pos = sorted(k for k, v in hold.items() if v > 0)
        last365 = sum(v for k, v in hold.items() if k > date(2025, 11, 30))
        toks.append({
            "gecko_id": gid, "symbol": base, "pair": pair, "pair_status": status.get(pair, "S3 only"),
            # monthly files lag a month: a pair still trading counts as trading through Nov 2026
            "first_month": m[0] if m else None, "first_day": first_day,
            "last_month": "2026-11" if status.get(pair) == "TRADING" else (m[-1] if m else None),
            "entities": [f"{e['kind']}:{e['slug']}" for e in es],
            "categories_llama": sorted({x for e in es for x in e["categories"]}),
            "fee_first": str(fee_days[0]) if fee_days else None, "fee_last": str(fee_days[-1]) if fee_days else None,
            "holders_first_positive": str(hold_pos[0]) if hold_pos else None,
            "holders_rev_dec25_nov26_musd": round(last365 / 1e6, 2),
            "emissions": emis.get(gid, []), "excluded": why,
        })
    (HERE / "tokens.json").write_text(json.dumps(toks, indent=1))
    keep = [t for t in toks if not t["excluded"]]
    lines = [f"gecko ids mapped by ticker to a Binance USDT pair: {len(toks)}",
             f"excluded: {dict(Counter(t['excluded'] for t in toks if t['excluded']))}",
             f"kept (before the price-level check): {len(keep)}",
             f"  with any DefiLlama fee data: {sum(bool(t['fee_first']) for t in keep)}",
             f"  with holders revenue ever > 0: {sum(bool(t['holders_first_positive']) for t in keep)}",
             f"  with a DefiLlama emissions (supply) file: {sum(bool(t['emissions']) for t in keep)}",
             f"  with holders revenue ever > 0 AND a supply file: "
             f"{sum(bool(t['holders_first_positive']) and bool(t['emissions']) for t in keep)}",
             f"  pair status: {dict(Counter(t['pair_status'] for t in keep))}",
             "excluded names: " + ", ".join(f"{t['symbol']}({t['excluded']})" for t in toks if t["excluded"]),
             "kept, holders revenue ever > 0, but no supply file (not eligible): "
             + ", ".join(f"{t['symbol']}({t['holders_rev_dec25_nov26_musd']}M in Dec25-Nov26)" for t in keep
                         if t["holders_first_positive"] and not t["emissions"]),
             "kept, holders revenue ever > 0, with a supply file: "
             + ", ".join(f"{t['symbol']}(first>0 {t['holders_first_positive']}, "
                         f"{t['holders_rev_dec25_nov26_musd']}M)" for t in keep
                         if t["holders_first_positive"] and t["emissions"]),
             "", "month-end | Binance pair trading & fee data >= 90 days | of which supply file covers the date "
             "| of which holders revenue > 0 in the prior 90 days | same, with supply file"]
    for y in range(2020, 2027):
        for mo in range(1, 13):
            t0 = date(y, mo, 1)
            if t0 > date(2026, 11, 1):
                break
            ym = f"{t0.year}-{t0.month:02d}"
            pool = [t for t in keep if t["fee_first"] and t["first_month"] and t["first_month"] < ym
                    and t["last_month"] >= ym and date.fromisoformat(t["fee_first"]) <= t0.replace(day=1)
                    and (t0 - date.fromisoformat(t["fee_first"])).days >= 90]
            sup = [t for t in pool if any(e["first"] and e["first"] <= str(t0) for e in t["emissions"])]
            pos = [t for t in pool if t["holders_first_positive"] and t["holders_first_positive"] < str(t0)]
            ps = [t for t in pos if t in sup]
            lines.append(f"{ym} | {len(pool)} | {len(sup)} | {len(pos)}* | {len(ps)}*")
    lines.append("* holders revenue first positive before the date (an upper bound on 'positive in the prior 90 days')")
    (HERE / "coverage.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines[:9]))


if __name__ == "__main__":
    main()
