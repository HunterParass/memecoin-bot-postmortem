"""Disclosed trades -> follower signals (no returns are computed here).

Usage: python -I prepare.py --trades trades.csv --panel panel.npz --meta meta.csv --aliases aliases.csv
           --screener screener.json --out-signals signals.csv --out-failed failed_tickers.csv --stats prep_stats.json

1. Stock rows only (House asset code ST, or none in early filings; Senate "Stock"), with a ticker.
2. Ticker -> Yahoo symbol: aliases.csv first (renamed companies checked by hand), else the ticker itself.
3. Three checks on the series: Yahoo calls it an EQUITY; its first trade is on or before the trade date; its name
   shares a word with the filing's asset name (aliases.csv rows are checked by hand instead).
4. Amended filings repeat trades: (chamber, member, ticker, trade date, type, amount) counts once, earliest filing.
5. Trade dates after the filing date or more than 2 years before it are typos (dropped, counted).
6. One member's purchases (or sales) of one symbol in one filing day = one signal.
"""
import argparse
import csv
import datetime as dt
import html
import json
import re
from collections import Counter, defaultdict

import numpy as np

STOP = set("""inc incorporated corp corporation company co the class common stock stocks holdings holding group ltd
limited plc and of shares share new adr ads american depositary depository representing each one ordinary series sa nv
ag se lp units unit common partnership interest interests spdr etf fund trust reit cl com sponsored spon""".split())


def words(s):
    s = html.unescape(html.unescape(s or ""))  # some filings are double-encoded ("&amp;apos;")
    s = re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", s)  # the ticker in brackets and the asset code are not the name
    return [w for w in re.findall(r"[a-z0-9]+", s.lower().replace("&", "").replace("'", "")) if w not in STOP]


def name_match(filing, *yahoo_names):
    """Does the filing's asset name share a word with Yahoo's names? None when there is nothing to compare."""
    fw = words(filing)
    yw = set(w for y in yahoo_names for w in words(y))
    fj = "".join(fw)
    yj = "".join("".join(words(y)) for y in yahoo_names)
    if not fj or not yj:
        return None
    for y in yahoo_names:
        j = "".join(words(y))
        if len(fj) >= 2 and j and (fj in j or j in fj):
            return True
    for w in fw:
        if (len(w) >= 4 and w in yj) or (len(w) >= 2 and w in yw):
            return True
    for w in yw:
        if len(w) >= 4 and w in fj:
            return True
    return False


def ymd(s):
    return dt.date.fromisoformat(s) if s else None


def yahoo_symbol(t):
    return t.strip().upper().replace(".", "-").replace("/", "-")


def main():
    ap = argparse.ArgumentParser()
    for k in ("trades", "panel", "meta", "aliases", "screener", "out-signals", "out-failed", "stats"):
        ap.add_argument("--" + k, required=True)
    a = ap.parse_args()
    st = Counter()
    pan = np.load(a.panel)
    days = pan["days"]
    syms = list(pan["symbols"])
    have = set(syms)
    meta = {r["symbol"]: r for r in csv.DictReader(open(a.meta))}
    alias = {}
    for r in csv.DictReader(open(a.aliases)):
        if r.get("decision", "alias") in ("same", "alias"):  # "none" rows record a reviewed ticker left out
            alias[(r["old"].strip().upper(), r.get("before", "").strip())] = r
    sector = {}
    for r in json.load(open(a.screener))["data"]["rows"]:
        sector[yahoo_symbol(r["symbol"])] = r.get("sector") or "Unknown"

    rows = []
    for r in csv.DictReader(open(a.trades)):
        st["rows_all"] += 1
        if r["tx_type"] not in ("P", "S", "SP"):
            st["rows_not_buy_or_sale"] += 1
            continue
        code = r["asset_code"]
        # stocks, or rows with no asset type at all (early filings of both chambers); the price checks decide
        is_stock = code in ("ST", "")
        if not is_stock:
            st[f"rows_not_stock_{code or 'none'}"] += 1
            continue
        if not r["ticker"]:
            st["rows_stock_no_ticker"] += 1
            continue
        fd, td = ymd(r["filing_date"]), ymd(r["tx_date"])
        if fd is None or td is None or td > fd or (fd - td).days > 730:
            st["rows_bad_dates"] += 1
            continue
        rows.append(r)
    st["rows_stock"] = len(rows)

    # duplicates from amendments: keep the earliest filing
    first = {}
    for r in rows:
        k = (r["chamber"], r["member"], r["ticker"], r["tx_date"], r["tx_type"], r["amount_lo"])
        if k not in first or r["filing_date"] < first[k]["filing_date"]:
            first[k] = r
    st["rows_after_dedupe"] = len(first)
    rows = list(first.values())

    failed = Counter()
    failed_info = {}
    ok_rows = []
    for r in rows:
        t = r["ticker"].upper()
        al = None
        for (old, before), v in alias.items():
            if old == t and (not before or r["tx_date"] < before):
                al = v
                break
        s = yahoo_symbol(al["new"]) if al else yahoo_symbol(t)
        m = meta.get(s)
        why = None
        if s not in have:
            why = "no_series"
        elif m["type"] != "EQUITY":
            why = "not_equity"
        elif m["first_trade"] and m["first_trade"] > r["tx_date"]:
            why = "series_starts_after_trade"
        elif not al:
            nm = name_match(r["asset"], m["long_name"], m["short_name"])
            if nm is False:
                why = "name_mismatch"
            elif nm is None:
                st["name_not_checkable"] += 1
        if why:
            st[f"rows_fail_{why}"] += 1
            st[f"rows_fail_{why}_{r['tx_type'][0]}"] += 1
            failed[(t, why)] += 1
            failed_info.setdefault((t, why), (r["asset"], (m or {}).get("long_name", ""), r["tx_date"]))
            continue
        if al:
            st["rows_via_alias"] += 1
        r["symbol"] = s
        ok_rows.append(r)
    st["rows_priced"] = len(ok_rows)
    st["rows_priced_P"] = sum(r["tx_type"] == "P" for r in ok_rows)
    st["rows_priced_S"] = sum(r["tx_type"] != "P" for r in ok_rows)
    st["rows_stock_P"] = sum(r["tx_type"] == "P" for r in rows)
    st["rows_stock_S"] = sum(r["tx_type"] != "P" for r in rows)

    with open(a.out_failed, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["ticker", "why", "rows", "filing_asset", "yahoo_name", "example_tx_date"])
        for (t, why), n in failed.most_common():
            fa, yn, tdx = failed_info[(t, why)]
            w.writerow([t, why, n, fa, yn, tdx])

    # signals
    grp = defaultdict(list)
    for r in ok_rows:
        side = "buy" if r["tx_type"] == "P" else "sale"
        grp[(side, r["chamber"], r["member"], r["symbol"], r["filing_date"])].append(r)
    day_index = {int(d): i for i, d in enumerate(days)}
    last_day = int(days[-1])
    sig = []
    for (side, ch, mem, s, fdate), rs in grp.items():
        fd = np.datetime64(fdate, "D").astype(np.int64)
        tx_last = max(r["tx_date"] for r in rs)
        tx_first = min(r["tx_date"] for r in rs)
        e = int(np.searchsorted(days, fd, side="right"))
        ei = int(np.searchsorted(days, np.datetime64(tx_last, "D").astype(np.int64), side="right"))
        if e >= len(days):
            st[f"signals_{side}_after_data_end"] += 1
            continue
        amt = max(int(r["amount_lo"]) if r["amount_lo"] else 0 for r in rs)
        sig.append({
            "side": side, "chamber": ch, "member": mem, "symbol": s, "filing_date": fdate,
            "tx_last": tx_last, "tx_first": tx_first, "delay_days": (dt.date.fromisoformat(fdate)
                                                                     - dt.date.fromisoformat(tx_last)).days,
            "amount_lo": amt, "n_rows": len(rs), "entry_idx": e, "insider_idx": ei,
            "owner": "/".join(sorted({r["owner"] for r in rs})),
            "sector": sector.get(s, "Unknown"),
        })
    _ = day_index, last_day
    sig.sort(key=lambda x: (x["filing_date"], x["side"], x["chamber"], x["member"], x["symbol"]))
    with open(a.out_signals, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(sig[0].keys()))
        w.writeheader()
        w.writerows(sig)
    for x in sig:
        st[f"signals_{x['side']}"] += 1
        st[f"signals_{x['side']}_{x['chamber']}"] += 1
        if x["sector"] == "Unknown":
            st[f"signals_{x['side']}_sector_unknown"] += 1
    st["symbols_in_signals"] = len({x["symbol"] for x in sig})
    json.dump(dict(sorted(st.items())), open(a.stats, "w"), indent=1)
    print(json.dumps(dict(sorted(st.items())), indent=1))


if __name__ == "__main__":
    main()
