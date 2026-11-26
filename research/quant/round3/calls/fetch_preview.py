"""Page a public Telegram channel's web preview (https://t.me/s/<channel>) back to a date, politely.

Research only (round 3, calls, Nov 26). The owner's line: public channels through their public web preview only; no
login, no joining, no posting, no DMs. One page every few seconds. The raw pages hold post text: they go to a scratch
folder (--out), never into the repo; parse_calls.py keeps mints, times and channel names only.

  python research/quant/round3/calls/fetch_preview.py CHANNEL --out SCRATCH/raw --until 2026-08-10 --sleep 4
"""

from __future__ import annotations

import argparse
import gzip
import http.client
import random
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

UA = "Mozilla/5.0 (X11; Linux x86_64) research-reader"
POST_RE = re.compile(r'data-post="[^"/]+/(\d+)"')
TIME_RE = re.compile(r'<time datetime="(\d{4}-\d\d-\d\d)T')


def get(url: str, tries: int = 4) -> str:
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(30 * (k + 1))
                continue
            raise
        except (urllib.error.URLError, TimeoutError, http.client.HTTPException, ConnectionError):
            time.sleep(10 * (k + 1))
    raise RuntimeError(f"no answer from {url}")


def page_ids(html: str) -> list[int]:
    return [int(x) for x in POST_RE.findall(html)]


def fetch(channel: str, out: Path, until: str, sleep_s: float, max_pages: int) -> dict:
    d = out / channel
    d.mkdir(parents=True, exist_ok=True)
    have = sorted(d.glob("page_*.html.gz"))
    before = None
    if have:
        ids = [i for p in have for i in page_ids(gzip.decompress(p.read_bytes()).decode("utf-8", "replace"))]
        before = min(ids) if ids else None
        oldest = min((TIME_RE.findall(gzip.decompress(p.read_bytes()).decode()) or ["9999"])[0] for p in have)
        if oldest < until or before is not None and before <= 1:
            return {"channel": channel, "pages": len(have), "done": True}
    n = len(have)
    while n < max_pages:
        url = f"https://t.me/s/{channel}" + (f"?before={before}" if before else "")
        html = get(url)
        ids = page_ids(html)
        (d / f"page_{n:05d}.html.gz").write_bytes(gzip.compress(html.encode("utf-8")))
        n += 1
        dates = TIME_RE.findall(html)
        if not ids or (before is not None and min(ids) >= before):
            break
        before = min(ids)
        if (dates and min(dates) < until) or before <= 1:
            break
        time.sleep(sleep_s + random.uniform(0, 1.5))
    return {"channel": channel, "pages": n, "done": True}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("channels", nargs="+")
    ap.add_argument("--out", required=True)
    ap.add_argument("--until", default="2026-08-10")
    ap.add_argument("--sleep", type=float, default=4.0)
    ap.add_argument("--max-pages", type=int, default=600)
    a = ap.parse_args(argv)
    for ch in a.channels:
        r = fetch(ch, Path(a.out), a.until, a.sleep, a.max_pages)
        print(r, flush=True)
        time.sleep(a.sleep)
    return 0


if __name__ == "__main__":
    sys.exit(main())
