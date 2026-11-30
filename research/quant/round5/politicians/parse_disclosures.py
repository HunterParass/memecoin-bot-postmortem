"""Turn the public disclosure files into one table of stock trades with both dates.

House: the Clerk's yearly index (YYYYFD.txt: name, filing type, filing date, document id) and each electronic
Periodic Transaction Report PDF (ptr-pdfs/YYYY/<id>.pdf), read with `pdftotext -layout`. Paper filings are scanned
images with no text and are counted, not parsed.
Senate: the Senate Stock Watcher mirror's all_daily_summaries.json (each filing's received date and its trades),
which ends in March 2021.

Usage:
  python -I parse_disclosures.py --house-index DIR --house-pdfs DIR --senate FILE --out trades.csv --stats stats.json

Output columns: chamber, member, doc_id, filing_date, tx_date, notif_date, tx_type (P / S / SP / E), owner,
asset_code, ticker, amount_lo, amount_text, asset (the asset's description, shortened).
"""
import argparse
import csv
import datetime as dt
import glob
import json
import os
import re
import subprocess
from collections import Counter

ROW = re.compile(
    r"(?:^|\s)(?P<type>[PpSsEe]|[Ss] \([Pp]artial\))\s+(?P<td>\d{1,2}/\d{1,2}/\d{4})\s+(?P<nd>\d{1,2}/\d{1,2}/\d{4})"
    r"(?P<rest>.*)$"
)
LABEL = re.compile(r"^[A-Za-z][A-Za-z ]{0,40}:(\s|$)")
END = re.compile(
    r"(?i)^\s*(\* for the complete list|asset class details|initial public offering|certification and|comments\s*$)"
)
HEADER = re.compile(r"(?i)^\s*id\s+owner\s+asset|^\s*type\s+date\s*$")
TICKER = re.compile(r"\(([A-Za-z]{1,5}(?:[.\-/][A-Za-z]{1,2})?)\)")
CODE = re.compile(r"\[([A-Za-z]{2})\]")
MONEY = re.compile(r"\$\s?([\d,]{4,})")
OWNERS = {"SP", "JT", "DC"}


def mdy(s):
    try:
        m, d, y = (int(x) for x in s.split("/"))
        return dt.date(y, m, d)
    except ValueError:
        return None


def amount_lo(text):
    """Lower bound of the disclosed dollar range ("$15,001 - $50,000" -> 15001; "Over $1,000,000" -> 1000001)."""
    m = MONEY.search(text)
    if not m:
        return None
    v = int(m.group(1).replace(",", ""))
    if re.search(r"(?i)over", text[: m.start()]):
        v += 1
    return v


def pdf_text(path):
    r = subprocess.run(["pdftotext", "-layout", path, "-"], capture_output=True, timeout=60)
    return r.stdout.decode("utf-8", "replace")


def parse_house_pdf(text):
    lines = text.splitlines()
    out = []
    i = 0
    n = len(lines)
    while i < n:
        m = ROW.search(lines[i])
        if not m or "/" not in m.group("td"):
            i += 1
            continue
        col = m.start("type")
        left = lines[i][:col]
        rest = m.group("rest")
        asset_parts = [left]
        amt_parts = [rest]
        j = i + 1
        blanks = 0
        while j < n:
            ln = lines[j]
            if ROW.search(ln) or END.search(ln):
                break
            region = ln[:col].strip() if len(ln) > col else ln.strip()
            right = ln[col:] if len(ln) > col else ""
            if HEADER.search(ln):
                j += 1
                continue
            if LABEL.match(region):
                break
            if not region and not right.strip():
                blanks += 1
                if blanks >= 6:
                    break
            else:
                blanks = 0
            if re.fullmatch(r"[cdefg]", region):
                region = ""
            if region:
                asset_parts.append(region)
            if right.strip() and len(amt_parts) < 4:
                amt_parts.append(right)
            j += 1
        asset = re.sub(r"\s+", " ", " ".join(asset_parts)).strip()
        owner = "self"
        tok = asset.split(" ", 1)
        if tok and tok[0].upper() in OWNERS:
            owner = tok[0].upper()
            asset = tok[1] if len(tok) > 1 else ""
        tick = TICKER.findall(asset)
        code = CODE.findall(asset)
        amt_text = re.sub(r"\s+", " ", " ".join(a for a in amt_parts if "$" in a or "over" in a.lower())).strip()
        typ = m.group("type").upper()
        out.append({
            "tx_type": "SP" if typ.startswith("S (") else typ,
            "tx_date": mdy(m.group("td")),
            "notif_date": mdy(m.group("nd")),
            "owner": owner,
            "asset_code": code[-1].upper() if code else "",
            "ticker": tick[-1].upper() if tick else "",
            "amount_lo": amount_lo(amt_text),
            "amount_text": amt_text[:40],
            "asset": asset[:80],
        })
        i = j
    return out


def load_house_index(index_dir):
    """DocID -> (member name, filing date, filing year), electronic PTRs (id starting with 2) and paper ones."""
    idx = {}
    for f in sorted(glob.glob(os.path.join(index_dir, "x*", "*FD.txt"))):
        with open(f, encoding="utf-8-sig", errors="replace") as fh:
            rd = csv.reader(fh, delimiter="\t")
            head = next(rd)
            col = {h.strip(): k for k, h in enumerate(head)}
            for r in rd:
                if len(r) < len(head) or r[col["FilingType"]].strip() != "P":
                    continue
                doc = r[col["DocID"]].strip()
                name = " ".join(x for x in (r[col["First"]].strip(), r[col["Last"]].strip()) if x)
                idx[doc] = (name, mdy(r[col["FilingDate"]].strip()), r[col["Year"]].strip())
    return idx


SEN_TYPE = {"Purchase": "P", "Sale (Full)": "S", "Sale (Partial)": "SP", "Exchange": "E"}


def parse_senate(path):
    out = []
    d = json.load(open(path))
    for rep in d:
        fd = mdy(rep.get("date_recieved", ""))
        name = " ".join(x for x in (rep.get("first_name", "").strip(), rep.get("last_name", "").strip()) if x)
        doc = rep.get("ptr_link", "").rstrip("/").split("/")[-1]
        for t in rep.get("transactions", []):
            # some tickers are HTML links ("-- <BR> <A HREF=...>AM</A>"): keep the last ticker-shaped word
            raw = re.sub(r"<[^>]+>", " ", t.get("ticker") or "")
            toks = [x for x in raw.split() if re.fullmatch(r"[A-Za-z]{1,5}(?:[.\-/][A-Za-z]{1,2})?", x)]
            tick = toks[-1].upper() if toks else ""
            asset = re.sub(r"<[^>]+>", " ", t.get("asset_description") or "")
            amt = t.get("amount") or ""
            out.append({
                "chamber": "Senate", "member": name, "doc_id": doc, "filing_date": fd,
                "tx_type": SEN_TYPE.get(t.get("type"), "?"),
                "tx_date": mdy(t.get("transaction_date", "")), "notif_date": None,
                "owner": {"Spouse": "SP", "Joint": "JT", "Child": "DC"}.get(t.get("owner"), "self"),
                "asset_code": "ST" if t.get("asset_type") == "Stock" else (t.get("asset_type") or "")[:20],
                "ticker": tick,
                "amount_lo": amount_lo(amt), "amount_text": amt[:40],
                "asset": re.sub(r"\s+", " ", asset).strip()[:80],
            })
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--house-index", required=True)
    ap.add_argument("--house-pdfs", required=True)
    ap.add_argument("--senate", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--stats", required=True)
    a = ap.parse_args()
    idx = load_house_index(a.house_index)
    stats = Counter()
    rows = []
    for doc, (name, fdate, year) in sorted(idx.items()):
        stats["house_ptr_filings"] += 1
        if not doc.startswith("2"):
            stats["house_ptr_paper_not_parsed"] += 1
            continue
        path = os.path.join(a.house_pdfs, doc + ".pdf")
        if not os.path.exists(path):
            stats["house_ptr_missing_pdf"] += 1
            continue
        tx = parse_house_pdf(pdf_text(path))
        stats["house_ptr_parsed"] += 1
        if not tx:
            stats["house_ptr_no_rows"] += 1
        for t in tx:
            t.update({"chamber": "House", "member": name, "doc_id": doc, "filing_date": fdate})
            rows.append(t)
    sen = parse_senate(a.senate)
    stats["senate_filings"] = len({r["doc_id"] for r in sen})
    rows += sen
    cols = ["chamber", "member", "doc_id", "filing_date", "tx_date", "notif_date", "tx_type", "owner", "asset_code",
            "ticker", "amount_lo", "amount_text", "asset"]
    with open(a.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k) for k in cols})
    for r in rows:
        stats[f"rows_{r['chamber']}"] += 1
        stats[f"rows_{r['chamber']}_type_{r['tx_type']}"] += 1
        if r["ticker"]:
            stats[f"rows_{r['chamber']}_with_ticker"] += 1
        if r["asset_code"] == "ST":
            stats[f"rows_{r['chamber']}_code_ST"] += 1
        if r["tx_date"] is None or r["filing_date"] is None:
            stats[f"rows_{r['chamber']}_bad_date"] += 1
    json.dump(dict(sorted(stats.items())), open(a.stats, "w"), indent=1)
    print(json.dumps(dict(sorted(stats.items())), indent=1))


if __name__ == "__main__":
    main()
