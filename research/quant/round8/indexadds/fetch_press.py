"""Cross-check of the event dates against S&P Dow Jones Indices' own press releases (PLAN.md section 2, amended).

S&P's sites and the Wayback Machine refuse this network, so the releases come from PR Newswire, where S&P DJI posts
them with the date and time (New York). Step 1 pages through PR Newswire's S&P DJI listing (100 a page, newest first)
and keeps every release whose title mentions the S&P 500 joining or index changes: prn_releases.csv (title, date,
time, link). Step 2 reads 30 of those that name a stock joining the S&P 500, spread evenly over time, and extracts the
"effective prior to the open(ing) of trading on ..." date: press_check.csv. Raw pages go to <raw>/prnewswire/.

Usage: python -I fetch_press.py
"""
import csv
import html
import os
import re
import ssl
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import events  # noqa: E402

RAW = events.RAW
OUT = os.path.join(RAW, "prnewswire")
UA = "research-script/1.0"
CTX = ssl.create_default_context(cafile=os.environ.get("SSL_CERT_FILE") or "/root/.ccr/ca-bundle.crt")
BASE = "https://www.prnewswire.com"
N_SAMPLE = 30
MAX_PAGES = 150


def get(url, tries=4):
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=90, context=CTX) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001
            print("retry", k, url[:100], type(e).__name__, flush=True)
            time.sleep(10 * (k + 1))
    return None


TIMING = re.compile(r"(prior to the open(?:ing)?|before the open(?:ing)?|after the close)(?: of trading)? on\s+"
                    r"(?:[A-Z][a-z]+day,?\s+)?([A-Z][a-z]+\.?\s+\d{1,2}(?:,?\s+\d{4})?)")
CARD = re.compile(r'href="(/news-releases/[^"]+-\d+\.html)"[^>]*>\s*<h3[^>]*>\s*<small>([^<]+)</small>\s*([^<]+?)\s*'
                  r'</h3>\s*<p[^>]*>([^<]*)</p>', re.S)


def main():
    # resume: listing pages already saved by an earlier run of this script are read from disk, not fetched again
    os.makedirs(OUT, exist_ok=True)
    if any(not f.startswith(("list", "rel")) for f in os.listdir(OUT)):
        sys.exit(f"refusing: {OUT} holds files this script did not write")
    rows = []
    for page in range(1, MAX_PAGES + 1):
        p = os.path.join(OUT, f"list{page:03d}.html")
        if os.path.exists(p):
            t = open(p).read()
        else:
            t = get(f"{BASE}/news/s%26p-dow-jones-indices/?page={page}&pagesize=100")
            time.sleep(2)
            if not t:
                print("page failed", page, flush=True)
                break
            with open(p, "w") as f:
                f.write(t)
        cards = CARD.findall(t)
        if not cards:
            print("no cards on page", page, flush=True)
            break
        oldest = None
        for href, when, title, summ in cards:
            title, summ, when = html.unescape(title).strip(), html.unescape(summ).strip(), when.strip()
            m = re.match(r"([A-Z][a-z]{2}) (\d{1,2}), (\d{4}),? (\d{1,2}):(\d{2}) ET", when)
            d = events.parse_date(f"{m.group(1)} {m.group(2)}, {m.group(3)}") if m else None
            oldest = min(oldest, d) if (d and oldest) else (d or oldest)
            if re.search(r"S&P 500|S&P Indices Announces|Announces Change|U\.S\. Ind", title + " " + summ):
                rows.append({"date": d, "time_et": f"{m.group(4)}:{m.group(5)}" if m else "", "title": title,
                             "summary": summ[:200], "link": BASE + href})
        print(page, oldest, len(rows), flush=True)
        if oldest and oldest.year < 2007:
            break
    with open(os.path.join(HERE, "prn_releases.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["date", "time_et", "title", "summary", "link"])
        w.writeheader()
        w.writerows(rows)
    joins = [r for r in rows if re.search(r"(Join|Added to|Replace .* in) (the )?S&P 500", r["title"])]
    joins.sort(key=lambda r: r["date"])
    step = max(1, len(joins) // N_SAMPLE)
    sample = joins[::step][:N_SAMPLE]
    out = []
    for i, r in enumerate(sample):
        rp = os.path.join(OUT, f"rel{i:02d}.html")
        if os.path.exists(rp):
            t = open(rp).read()
        else:
            t = get(r["link"])
            time.sleep(2)
            if t:
                with open(rp, "w") as f:
                    f.write(t)
        row = {**{k: r[k] for k in ("date", "time_et", "title", "link")}, "timing_text": "", "kind": "",
               "timing_date": ""}
        if t:
            flat = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t)))
            for m in TIMING.finditer(flat):
                s = m.group(2)
                if not re.search(r"\d{4}", s):
                    s = f"{s}, {r['date'].year}"
                row["timing_text"] = m.group(0)[:120]
                row["kind"] = "effective_before_open" if "open" in m.group(1) else "after_close_of"
                d = events.parse_date(s)
                if d and d < r["date"]:  # "January 4" in a December release is next year's
                    d = d.replace(year=d.year + 1)
                row["timing_date"] = d
                break
        out.append(row)
        print(i, row["date"], row["time_et"], row["kind"], row["timing_date"], row["title"][:60], flush=True)
    with open(os.path.join(HERE, "press_check.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)


if __name__ == "__main__":
    main()
