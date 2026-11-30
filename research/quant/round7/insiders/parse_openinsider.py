"""OpenInsider screener pages -> one table of insider filings (no returns: the site's performance columns are dropped).

Usage: python -I parse_openinsider.py --pages DIR [DIR ...] --out filings.tsv.gz --stats parse_stats.json

One output row per page row: side (P or S), flags (A amended, D derivative also in the filing, E error, M several
transactions combined), accepted (the filing's acceptance date and time), trade_date (earliest in the filing),
ticker, company, insider_cik, insider (name), title, trade_type, price, qty, owned (after), d_own (% change in
holdings; "New" kept as text), value ($), accession and issuer_cik (the company's SEC id; both from the sec.gov
link). Columns named 1d, 1w, 1m and 6m (returns after the filing) are never parsed. The insider's address in the
link's tooltip is not kept.
"""
import argparse
import csv
import glob
import gzip
import html
import json
import os
import re
from collections import Counter

KEEP = ["X", "Filing Date", "Trade Date", "Ticker", "Company Name", "Insider Name", "Title", "Trade Type", "Price",
        "Qty", "Owned", "ΔOwn", "Value"]
OUT = ["side", "flags", "accepted", "trade_date", "ticker", "company", "insider_cik", "insider", "title", "trade_type",
       "price", "qty", "owned", "d_own", "value", "accession", "issuer_cik", "page"]


def text(cell):
    # the ticker cell carries a chart tooltip with markup inside an attribute: take the anchor's own text
    m = re.findall(r">([^<>]*)</a>", cell)
    s = m[-1] if m else re.sub(r"<[^>]+>", "", cell)
    return html.unescape(s).replace("\xa0", " ").strip()


def num(s):
    s = s.replace("$", "").replace(",", "").replace("+", "").strip()
    try:
        return float(s)
    except ValueError:
        return None


def parse_page(body):
    m = re.search(r'<table[^>]*class="tinytable"[^>]*>(.*?)</table>', body, re.S)
    if not m:
        return None, []
    tb = m.group(1)
    hdr = [html.unescape(re.sub(r"<[^>]+>", "", h)).replace("\xa0", " ").strip()
           for h in re.findall(r"<th[^>]*>(.*?)</th>", tb, re.S)]
    col = {h: i for i, h in enumerate(hdr) if h in KEEP}
    missing = [h for h in KEEP if h not in col]
    if missing:
        raise ValueError(f"columns missing: {missing} in {hdr}")
    out = []
    for r in re.findall(r"<tr[^>]*>(.*?)</tr>", tb, re.S)[1:]:
        cells = re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)
        if len(cells) < len(hdr) - 4:
            continue
        g = {h: cells[i] for h, i in col.items()}
        link = re.search(r'href="([^"]*sec\.gov[^"]*)"', g["Filing Date"])
        acc = cik = ""
        if link:
            a = re.search(r"/data/(\d+)/(\d{18})/", link.group(1))
            if a:
                cik, acc = a.group(1), a.group(2)
        ins = re.search(r'href="/insider/[^"/]*/(\d+)"', g["Insider Name"])
        out.append({
            "flags": text(g["X"]), "accepted": text(g["Filing Date"]), "trade_date": text(g["Trade Date"]),
            "ticker": text(g["Ticker"]).upper(), "company": text(g["Company Name"]),
            "insider_cik": ins.group(1) if ins else "", "insider": text(g["Insider Name"]), "title": text(g["Title"]),
            "trade_type": text(g["Trade Type"]), "price": num(text(g["Price"])), "qty": num(text(g["Qty"])),
            "owned": num(text(g["Owned"])), "d_own": text(g["ΔOwn"]), "value": num(text(g["Value"])),
            "accession": acc, "issuer_cik": cik,
        })
    return hdr, out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pages", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--stats", required=True)
    a = ap.parse_args()
    st = Counter()
    with gzip.open(a.out, "wt", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=OUT, delimiter="\t")
        w.writeheader()
        for d in a.pages:
            for f in sorted(glob.glob(os.path.join(d, "*.html.gz"))):
                name = os.path.basename(f)
                side = name[0]
                body = gzip.open(f).read().decode("utf-8", errors="replace")
                hdr, rows = parse_page(body)
                if hdr is None:
                    st["pages_without_table"] += 1
                    continue
                st[f"pages_{side}"] += 1
                for r in rows:
                    r["side"] = side
                    r["page"] = name[:-8]
                    st[f"rows_{side}"] += 1
                    st[f"type_{side}_{r['trade_type']}"] += 1
                    for fl in r["flags"]:
                        st[f"flag_{side}_{fl}"] += 1
                    if not r["insider_cik"]:
                        st[f"rows_{side}_no_insider_cik"] += 1
                    w.writerow(r)
    json.dump(dict(sorted(st.items())), open(a.stats, "w"), indent=1)
    print(json.dumps(dict(sorted(st.items())), indent=1))


if __name__ == "__main__":
    main()
