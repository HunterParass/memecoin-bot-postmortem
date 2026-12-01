"""The event table from names and dates only (PLAN.md section 2, rules 1-3 and 5); no price is read here.

Reads round 7's events.csv (Upbit and Coinbase rows), data.binance.vision's USD-M file names (scratch s3_meta),
blinding.json and shortnew's listings.csv. Writes events_base.csv: one row per event with its perp symbol (if any),
the period, the blinding decision and the overlap with shortnew's listings. Prints the removal counts.

Usage: python -I events.py
"""
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import date, timedelta

sys.path.insert(0, __import__("os").path.dirname(__file__))
from common import (  # noqa: E402
    BLIND_FIRST_DAY,
    CTX_FROM,
    CTX_TO,
    HERE,
    LISTINGS7,
    SCORE_FROM,
    SCORE_TO,
    SCRATCH,
    SHORTNEW,
)

MULTIPLIERS = [("", 1), ("1000", 1000), ("1000000", 1_000_000), ("1M", 1_000_000), ("10000", 10_000)]  # shortnew's
KINDS = {"upbit": {"listing"}, "coinbase": {"launching", "roadmap"}}


def funding_months():
    keys = json.loads((SCRATCH / "s3_meta" / "funding_keys.json").read_text())
    pat = re.compile(r"fundingRate/([^/]+)/\1-fundingRate-(\d{4}-\d{2})\.zip$")
    out = defaultdict(set)
    for k in keys:
        m = pat.search(k)
        if m:
            out[m.group(1)].add(m.group(2))
    return {s: sorted(v) for s, v in out.items()}


def strip_prefix(b):
    for pre, _ in sorted(MULTIPLIERS, key=lambda x: -len(x[0])):
        if pre and b.startswith(pre) and len(b) > len(pre):
            return b[len(pre):]
    return b


def perp_for(coin, fm, kl, e: date):
    """The coin's USD-M perp symbol: the first prefix (shortnew's order) whose symbol has a funding file in E's
    month; else the first that exists at all. Returns (symbol, multiplier) or ('', '')."""
    m = e.strftime("%Y-%m")
    cands = [(pre + coin + "USDT", mult) for pre, mult in MULTIPLIERS]
    for s, mult in cands:
        if m in set(fm.get(s, [])):
            return s, mult
    for s, mult in cands:
        if s in fm or s in kl:
            return s, mult
    return "", ""


def main():
    fm = funding_months()
    kl = set(json.loads((SCRATCH / "s3_meta" / "symbols.json").read_text())["um_klines"])
    bl = json.loads((HERE / "blinding.json").read_text())
    sn_bl = json.loads((SHORTNEW / "blinding.json").read_text())
    pump = set(bl["excluded_event_coins"]) | set(sn_bl["excluded_listings"]) | set(sn_bl["excluded_null_bases"])
    ident = bl.get("identity_mismatch", {})
    bin_new = defaultdict(list)  # shortnew's new Binance spot listings: base -> first spot days
    for r in csv.DictReader(open(SHORTNEW / "listings.csv", encoding="utf-8")):
        d = date.fromisoformat(r["day"])
        bin_new[r["base"]].append(d)
        bin_new[strip_prefix(r["base"])].append(d)
    rows, cnt = [], Counter()
    for r in csv.DictReader(open(LISTINGS7 / "events.csv", encoding="utf-8")):
        ex = r["exchange"]
        if ex not in KINDS:
            continue
        cnt[f"{ex}: in round 7's list"] += 1
        if r["kind"] not in KINDS[ex]:
            cnt[f"{ex}: other kind"] += 1
            continue
        A = date.fromisoformat(r["t_utc"][:10])
        E = A + timedelta(days=1)
        coin = r["coin"]
        period = "context" if CTX_FROM <= A <= CTX_TO else "score" if SCORE_FROM <= A <= SCORE_TO else "out"
        status = "ok"
        if A >= BLIND_FIRST_DAY:
            status, period = "blinded: on/after 2026-10-17", "blind"
        elif coin in pump:
            status = "blinded: pump.fun token"
        elif r["event_id"] in ident:
            status = "ticker is a different coin on Binance"
        perp, mult = perp_for(coin, fm, kl, E) if status == "ok" else ("", "")
        if status == "ok" and not perp:
            status = "no Binance USD-M perp symbol"
        ov = [d for d in bin_new.get(coin, []) if E - timedelta(days=61) <= d <= E + timedelta(days=29)]
        months = fm.get(perp, [])
        rows.append({"event_id": r["event_id"], "exchange": ex, "coin": coin, "kind": r["kind"],
                     "markets": r["markets"], "krw": r["krw"], "t_utc": r["t_utc"], "A": A.isoformat(),
                     "E": E.isoformat(), "period": period, "status": status, "perp": perp, "mult": mult,
                     "perp_first_month": months[0] if months else "", "perp_last_month": months[-1] if months else "",
                     "shortnew_listing_day": ov[0].isoformat() if ov else "", "title": r["title"]})
    with open(HERE / "events_base.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for k, v in sorted(cnt.items()):
        print(k, v)
    by = Counter((r["exchange"], r["period"], r["status"], bool(r["shortnew_listing_day"])) for r in rows)
    for k, v in sorted(by.items()):
        print(k, v)


if __name__ == "__main__":
    main()
