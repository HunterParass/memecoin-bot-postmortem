"""Insider filings -> purchase filings with a price series and every flag the variants need (no returns here).

Usage: python -I prepare.py --filings filings.tsv.gz --panel panel.npz --meta meta.csv --aliases aliases.csv
           --screener screener.json --out filings_ok.csv.gz --out-failed failed_tickers.csv --stats prep_stats.json

1. Purchases: "P - Purchase", price and shares above 0; trade dates after the filing or 2+ years before it dropped.
   Duplicates (amendments): the same insider, ticker, trade date, shares and price count once, earliest filing.
2. Company = the issuer's SEC id (from the filing link), else the ticker. Ticker -> Yahoo symbol: aliases.csv, the
   ticker as filed, then the latest ticker the same issuer used in any later filing (a rename). A series must be an
   EQUITY, trade on or before the trade date, and carry a name the issuer used (the politicians study's name check).
3. Flags, from filings only (no prices): CEO/CFO, $100k+, holdings +20%+, first purchase by this insider of this
   company in 365 days, cluster (3+ insiders in 30 days, one group's identical trade counted once), and the
   Cohen-Malloy-Pomorski routine/opportunistic class (purchases and sales by the insider in each of the 3 prior
   years; routine = a calendar month with a trade in all three).
4. The buy day: the first trading day starting 30+ minutes after acceptance (before 09:00 ET on a trading day: that
   day's open; else the next trading day's). The insider-timed day: the first trading day after the trade date.
"""
import argparse
import bisect
import csv
import datetime as dt
import gzip
import html
import json
import re
from collections import Counter, defaultdict

import numpy as np

# the politicians study's name check (research/quant/round5/politicians/prepare.py), unchanged
STOP = set("""inc incorporated corp corporation company co the class common stock stocks holdings holding group ltd
limited plc and of shares share new adr ads american depositary depository representing each one ordinary series sa nv
ag se lp units unit common partnership interest interests spdr etf fund trust reit cl com sponsored spon""".split())
CEO_CFO = re.compile(r"\b(co-?)?(ceo|cfo)\b|chief\s+(executive|financial)", re.I)


def words(s):
    s = html.unescape(html.unescape(s or ""))
    s = re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", s)
    return [w for w in re.findall(r"[a-z0-9]+", s.lower().replace("&", "").replace("'", "")) if w not in STOP]


def name_match(filing, *yahoo_names):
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


def yahoo_symbol(t):
    return t.strip().upper().replace(".", "-").replace("/", "-")


def valid_symbol(s):
    return bool(re.fullmatch(r"[A-Z]{1,5}(-[A-Z]{1,2})?", s))


def d_own_pct(s):
    s = (s or "").strip()
    if s.lower() == "new" or s.startswith(">"):
        return float("inf")
    try:
        return float(s.replace("%", "").replace("+", "").replace(",", ""))
    except ValueError:
        return None


def main():
    ap = argparse.ArgumentParser()
    for k in ("filings", "panel", "meta", "aliases", "screener", "out", "out-failed", "stats"):
        ap.add_argument("--" + k, required=True)
    a = ap.parse_args()
    st = Counter()
    pan = np.load(a.panel)
    days = pan["days"].astype(np.int64)
    have = set(str(s) for s in pan["symbols"])
    meta = {r["symbol"]: r for r in csv.DictReader(open(a.meta))}
    alias = defaultdict(list)
    for r in csv.DictReader(open(a.aliases)):
        if r["decision"] == "alias" and r["new"]:
            alias[r["old"].strip().upper()].append(r)
    sector = {}
    for r in json.load(open(a.screener))["data"]["rows"]:
        sector[yahoo_symbol(r["symbol"])] = r.get("sector") or "Unknown"

    P, S_rows = [], []
    for r in csv.DictReader(gzip.open(a.filings, "rt"), delimiter="\t"):
        side = r["side"]
        st[f"rows_{side}"] += 1
        try:
            acc = dt.datetime.strptime(r["accepted"], "%Y-%m-%d %H:%M:%S")
            td = dt.date.fromisoformat(r["trade_date"])
        except ValueError:
            st[f"rows_{side}_bad_date_format"] += 1
            continue
        if td > acc.date() or (acc.date() - td).days > 730:
            st[f"rows_{side}_bad_dates"] += 1
            continue
        r["_acc"], r["_td"] = acc, td
        r["company"] = r["company"].strip()
        r["_co"] = r["issuer_cik"] or ("T:" + r["ticker"])
        if side == "S":
            if r["insider_cik"]:
                S_rows.append((r["insider_cik"], td, r["_co"], r["ticker"], acc, r["company"]))
            continue
        if not r["trade_type"].startswith("P"):
            st["rows_P_not_purchase"] += 1
            continue
        try:
            price, qty = float(r["price"] or 0), float(r["qty"] or 0)
        except ValueError:
            price = qty = 0
        if price <= 0 or qty <= 0:
            st["rows_P_zero_price_or_shares"] += 1
            continue
        r["_price"], r["_qty"] = price, qty
        P.append(r)
    st["rows_P_kept"] = len(P)

    # duplicates from amendments (and repeated pages): keep the earliest filing
    first = {}
    for r in P:
        k = (r["insider_cik"] or r["insider"], r["ticker"], r["trade_date"], r["_qty"], r["_price"])
        if k not in first or r["_acc"] < first[k]["_acc"]:
            first[k] = r
    P = sorted(first.values(), key=lambda r: r["_acc"])
    st["rows_P_after_dedupe"] = len(P)

    # each issuer's latest ticker and every name it used (purchases and sales)
    latest, names = {}, defaultdict(set)
    for r in P:
        if r["issuer_cik"]:
            if r["issuer_cik"] not in latest or r["_acc"] >= latest[r["issuer_cik"]][0]:
                latest[r["issuer_cik"]] = (r["_acc"], r["ticker"])
            names[r["_co"]].add(r["company"])
    for cik_ins, td, co, tick, acc, comp in S_rows:
        if not co.startswith("T:"):
            if co in latest and acc >= latest[co][0]:
                latest[co] = (acc, tick)
            names[co].add(comp)

    # ticker -> symbol
    failed = Counter()
    failed_info = {}
    ok = []
    for r in P:
        t = r["ticker"]
        cands = []
        for al in alias.get(t, []):
            if not al.get("before") or r["trade_date"] < al["before"]:
                cands.append(("alias", yahoo_symbol(al["new"])))
        cands.append(("filed", yahoo_symbol(t)))
        if r["issuer_cik"] in latest and latest[r["issuer_cik"]][1] != t:
            cands.append(("issuer_latest", yahoo_symbol(latest[r["issuer_cik"]][1])))
        co_names = names.get(r["_co"], set()) | {r["company"]}
        why0 = None
        got = None
        for how, s in cands:
            if not valid_symbol(s):
                why = "bad_symbol"
            elif s not in have:
                why = "no_series"
            elif meta[s]["type"] != "EQUITY":
                why = "not_equity"
            elif meta[s]["first_trade"] and meta[s]["first_trade"] > r["trade_date"]:
                why = "series_starts_after_trade"
            elif how == "alias":
                why = None
            else:
                nm = [name_match(c, meta[s]["long_name"], meta[s]["short_name"]) for c in co_names]
                why = None if any(x is True for x in nm) else ("name_mismatch" if any(x is False for x in nm)
                                                                else None)
                if why is None and not any(x is True for x in nm):
                    st["name_not_checkable"] += 1
            if why is None:
                got = (how, s)
                break
            why0 = why0 or why
        if got is None:
            st[f"rows_fail_{why0}"] += 1
            failed[(t, why0)] += 1
            failed_info.setdefault((t, why0), (r["company"], meta.get(yahoo_symbol(t), {}).get("long_name", ""),
                                               r["trade_date"], latest.get(r["issuer_cik"], ("", ""))[1]))
            r["_sym"] = None
            continue
        st[f"rows_via_{got[0]}"] += 1
        r["_sym"] = got[1]
        ok.append(r)
    st["rows_P_priced"] = len(ok)
    by_year = defaultdict(lambda: [0, 0])
    for r in P:
        y = r["_acc"].year
        by_year[y][0] += 1
        by_year[y][1] += r["_sym"] is not None
    st_cov = {y: {"filings": v[0], "with_series": v[1], "share": round(v[1] / v[0], 3)}
              for y, v in sorted(by_year.items())}

    with open(a.out_failed, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["ticker", "why", "rows", "filing_company", "yahoo_name_of_ticker", "example_trade_date",
                    "issuer_latest_ticker"])
        for (t, why), n in failed.most_common():
            w.writerow([t, why, n] + list(failed_info[(t, why)]))

    # --- flags from the filings (all purchase rows, priced or not, define the history) ---
    # first purchase in a year: insider x company
    hist = defaultdict(list)
    for r in P:
        hist[(r["insider_cik"] or r["insider"], r["_co"])].append(r["_td"])
    for k in hist:
        hist[k] = np.array(sorted(set(x.toordinal() for x in hist[k])))
    # cluster: 3+ insiders of the company with purchase filings accepted in the 30 days up to this one
    byco = defaultdict(list)
    for r in P:
        byco[r["_co"]].append(r)
    for co, rs in byco.items():
        rs.sort(key=lambda r: r["_acc"])
        accs = [x["_acc"] for x in rs]
        lo = 0
        for i, r in enumerate(rs):
            while rs[lo]["_acc"] < r["_acc"] - dt.timedelta(days=30):
                lo += 1
            win = rs[lo:bisect.bisect_right(accs, r["_acc"])]
            # insiders that share an identical transaction (trade date, shares, price) are one group
            parent = {}

            def find(x):
                while parent[x] != x:
                    parent[x] = parent[parent[x]]
                    x = parent[x]
                return x
            seen = {}
            for x in win:
                ins = x["insider_cik"] or x["insider"]
                parent.setdefault(ins, ins)
                key = (x["trade_date"], x["_qty"], x["_price"])
                if key in seen:
                    pa, pb = find(seen[key]), find(ins)
                    if pa != pb:
                        parent[pa] = pb
                else:
                    seen[key] = ins
            r["_cluster_n"] = len({find(x) for x in parent})
    # Cohen-Malloy-Pomorski: the insider's open-market trades (purchases and sales) by year and month
    trades = defaultdict(set)
    for r in P:
        if r["insider_cik"]:
            trades[r["insider_cik"]].add((r["_td"].year, r["_td"].month))
    for cik_ins, td, *_ in S_rows:
        trades[cik_ins].add((td.year, td.month))

    def cmp_class(cik_ins, year):
        if year < 2007 or not cik_ins:
            return "unclassifiable"
        ym = trades.get(cik_ins, set())
        yrs = [year - 3, year - 2, year - 1]
        if not all(any((y, m) in ym for m in range(1, 13)) for y in yrs):
            return "not_eligible"
        if any(all((y, m) in ym for y in yrs) for m in range(1, 13)):
            return "routine"
        return "opportunistic"

    # buy days
    dates = days.astype("datetime64[D]")
    day_set = set(int(x) for x in days)
    ins_id = {}
    out = []
    for r in ok:
        acc = r["_acc"]
        dn = int(np.datetime64(acc.date(), "D").astype(np.int64))
        if dn in day_set and acc.time() < dt.time(9, 0):
            e = int(np.searchsorted(days, dn, side="left"))
            st["entry_same_day_before_0900"] += 1
        else:
            e = int(np.searchsorted(days, dn, side="right"))
        tdn = int(np.datetime64(r["_td"], "D").astype(np.int64))
        ei = int(np.searchsorted(days, tdn, side="right"))
        if e >= len(days):
            st["rows_after_data_end"] += 1
            continue
        key = (r["insider_cik"] or r["insider"], r["_co"])
        h = hist[key]
        o = r["_td"].toordinal()
        prior = h[(h < o) & (h >= o - 365)]
        dpct = d_own_pct(r["d_own"])
        cls = cmp_class(r["insider_cik"], r["_td"].year)
        iid = ins_id.setdefault(r["insider_cik"] or r["insider"], len(ins_id) + 1)
        val = abs(float(r["value"])) if r["value"] not in ("", None) else r["_price"] * r["_qty"]
        out.append({
            "symbol": r["_sym"], "company": r["_co"], "insider_id": iid, "accepted": r["accepted"],
            "trade_date": r["trade_date"], "entry_idx": e, "entry_date": str(dates[e]), "insider_idx": ei,
            "delay_days": (acc.date() - r["_td"]).days,
            "delay_bdays": int(np.busday_count(np.datetime64(r["_td"], "D"), np.datetime64(acc.date(), "D"))),
            "value": round(val, 2), "d_own": r["d_own"],
            "ceo_cfo": int(bool(CEO_CFO.search(r["title"]))), "large": int(val >= 100000),
            "bigstake": int(dpct is not None and dpct >= 20), "first_year": int(len(prior) == 0),
            "cluster_n": r["_cluster_n"], "cluster": int(r["_cluster_n"] >= 3), "cmp_class": cls,
            "opportunistic": int(cls == "opportunistic"), "sector": sector.get(r["_sym"], "Unknown"),
            "year": acc.year,
        })
    with gzip.open(a.out, "wt", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0].keys()))
        w.writeheader()
        w.writerows(out)
    for x in out:
        for k in ("ceo_cfo", "large", "bigstake", "first_year", "cluster", "opportunistic"):
            st[f"flag_{k}"] += x[k]
        st[f"cmp_{x['cmp_class']}"] += 1
        if x["sector"] == "Unknown":
            st["sector_unknown"] += 1
    st["rows_out"] = len(out)
    st["symbols_out"] = len({x["symbol"] for x in out})
    st["companies_out"] = len({x["company"] for x in out})
    st["insiders_out"] = len(ins_id)
    st["sale_rows_for_classification"] = len(S_rows)
    res = dict(sorted(st.items()))
    res["coverage_by_filing_year"] = st_cov
    json.dump(res, open(a.stats, "w"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
