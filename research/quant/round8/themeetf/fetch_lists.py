"""Build the ETF list (names and listing status only, no prices) and write lists.csv.

Sources:
  * today's US listings, Nasdaq Trader symbol directory (nasdaqlisted.txt, otherlisted.txt; ETF flag)
  * older listings, to find ETFs that have since closed: the public GitHub dataset datasets/nasdaq-listings
    (git history: all US listings Jan 10, 2015; Nasdaq-listed Aug 22, 2018; Nasdaq-listed monthly Oct 2024 - Nov 2026)

Usage: python -I fetch_lists.py [--clone <path of a clone of github.com/datasets/nasdaq-listings>]
Writes lists.csv (scrubbed names) next to this script. Joke-coin products are dropped before anything is written.
"""
import argparse
import csv
import io
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
from classify import classify  # noqa: E402
from common import HERE, drop_row, get, raw, scrub_name, scrub_ticker  # noqa: E402

SNAP = [  # (date, commit, file, has ETF flag column)
    ("2015-01-10", "f533e2ad467c2728978554974c0ff41f86927a4e", "data/other-listed.csv", True),
    ("2015-01-10", "f533e2ad467c2728978554974c0ff41f86927a4e", "data/nasdaq-listed.csv", False),
    ("2018-08-22", "f9e4d345038cfc18d4363930bf618b8fec1fc2d2", "data/nasdaq-listed.csv", True),
]


def is_fund_name(name):
    """For snapshots without an ETF flag: an exchange-traded fund by its name."""
    n = name.lower()
    return bool(re.search(r"\betf\b|exchange[- ]traded fund|\bindex fund\b|powershares|ishares", n))


def norm_name(n):
    n = re.sub(r"\(the\)|\bthe\b|[^a-z0-9 ]", " ", n.lower())
    n = re.sub(r"\b(etf|fund|shares|trust|index|portfolio)\b", " ", n)
    return re.sub(r"\s+", " ", n).strip()


def git_show(clone, commit, path):
    p = subprocess.run(["git", "-C", clone, "show", f"{commit}:{path}"], capture_output=True)
    if p.returncode != 0:
        raise SystemExit(p.stderr.decode()[:300])
    return p.stdout.decode("utf-8", errors="replace")


def monthly_commits(clone):
    """Monthly snapshots of data/nasdaq-listed.csv from Oct 2024 on (one per month, the first in each month)."""
    p = subprocess.run(["git", "-C", clone, "log", "--format=%H %ad", "--date=short", "--", "data/nasdaq-listed.csv"],
                       capture_output=True, check=True)
    seen, out = set(), []
    for line in reversed(p.stdout.decode().split("\n")):
        if not line.strip():
            continue
        h, d = line.split()
        if d < "2024-10-01" or d[:7] in seen:
            continue
        seen.add(d[:7])
        out.append((d, h, "data/nasdaq-listed.csv", None))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--clone", default=raw("gitlists", "nl", "x")[:-2])
    a = ap.parse_args()
    # today's listings
    now = {}
    allnow = set()
    for f, symcol, etfcol, testcol in (("nasdaqlisted.txt", "Symbol", "ETF", "Test Issue"),
                                       ("otherlisted.txt", "ACT Symbol", "ETF", "Test Issue")):
        path = raw("nasdaqtrader", f)
        if not os.path.exists(path):
            code, body = get(f"https://www.nasdaqtrader.com/dynamic/symdir/{f}", accept="text/plain")
            if code != 200:
                raise SystemExit(f"cannot fetch {f}")
            open(path, "wb").write(body)
        txt = open(path, encoding="utf-8", errors="replace").read()
        for r in csv.DictReader(io.StringIO(txt), delimiter="|"):
            s = (r.get(symcol) or "").strip()
            if not s or s.startswith("File Creation"):
                continue
            allnow.add(s)
            if r.get(etfcol) == "Y" and r.get(testcol) != "Y":
                now[s] = (r.get("Security Name") or "").strip()
    asof = re.search(r"File Creation Time: (\d{8})", txt)
    today = f"{asof.group(1)[4:8]}-{asof.group(1)[:2]}-{asof.group(1)[2:4]}" if asof else "2026-12-01"
    # older snapshots
    seen = {}  # symbol -> {"name", "first", "last"}
    for d, h, path, flag in SNAP + monthly_commits(a.clone):
        txt = git_show(a.clone, h, path)
        for r in csv.DictReader(io.StringIO(txt)):
            s = (r.get("ACT Symbol") or r.get("Symbol") or "").strip()
            name = (r.get("Security Name") or r.get("Company Name") or "").strip()
            if not s or (r.get("Test Issue") or "N") == "Y":
                continue
            etf = (r.get("ETF") == "Y") if flag else is_fund_name(name)
            if not etf:
                continue
            e = seen.setdefault(s, {"name": name, "first": d, "last": d})
            e["first"], e["last"] = min(e["first"], d), max(e["last"], d)
            if d >= e["last"]:
                e["name"] = name
    rows = []
    nownames = {norm_name(n): s for s, n in now.items()}
    for s, n in now.items():
        rows.append({"symbol": s, "name": n, "listed_now": 1, "first_seen": seen.get(s, {}).get("first", today),
                     "last_seen": today, "note": ""})
    for s, e in seen.items():
        if s in now:
            continue
        note = "closed or delisted"
        if s in allnow:
            note = "ticker now used by a non-ETF security"
        if norm_name(e["name"]) in nownames:
            note = "renamed ticker: now " + nownames[norm_name(e["name"])]
        rows.append({"symbol": s, "name": e["name"], "listed_now": 0, "first_seen": e["first"],
                     "last_seen": e["last"], "note": note})
    out, dropped = [], 0
    for r in rows:
        if drop_row(r["name"]):
            dropped += 1
            continue
        kind, group, why = classify(r["name"])
        r.update(kind=kind, group=group, why=why)
        r["symbol"], r["name"] = scrub_ticker(r["symbol"]), scrub_name(r["name"])
        r["note"] = scrub_name(r["note"])
        out.append(r)
    out.sort(key=lambda r: (r["listed_now"] == 0, r["symbol"]))
    cols = ["symbol", "name", "listed_now", "first_seen", "last_seen", "note", "kind", "group", "why"]
    with open(os.path.join(HERE, "lists.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, cols)
        w.writeheader()
        w.writerows(out)
    print(f"today {today}: {len(now)} ETFs listed; {len(out) - len(now) + dropped} older ETF tickers not listed today; "
          f"{dropped} rows dropped by the joke-coin filter")


if __name__ == "__main__":
    main()
