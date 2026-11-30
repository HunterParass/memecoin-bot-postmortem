"""Download Nasdaq's IPO calendar month by month (Jan 2009 - Nov 2026) and the stock screener snapshot.

Usage: python -I fetch_calendar.py
Raw replies go to <scratch>/calendar/YYYY-MM.json and <scratch>/screener/screener.json; saved months are skipped.
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
from common import get, raw  # noqa: E402


def main():
    months = [f"{y}-{m:02d}" for y in range(2009, 2027) for m in range(1, 13) if (y, m) <= (2026, 11)]
    for ym in months:
        out = raw("calendar", f"{ym}.json")
        if os.path.exists(out):
            continue
        code, body = get(f"https://api.nasdaq.com/api/ipo/calendar?date={ym}")
        if code == 200:
            with open(out, "wb") as f:
                f.write(body)
        print(ym, code, len(body), flush=True)
        time.sleep(1.0)
    out = raw("screener", "screener.json")
    if not os.path.exists(out):
        code, body = get("https://api.nasdaq.com/api/screener/stocks?tableonly=true&download=true")
        if code == 200:
            with open(out, "wb") as f:
                f.write(body)
        print("screener", code, len(body))


if __name__ == "__main__":
    main()
