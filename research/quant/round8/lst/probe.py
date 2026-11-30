"""Probe which keyless sources answer, and what shape and date range they have (no values are analysed here).

  python -I research/quant/round8/lst/probe.py --raw <scratch>/r8lst/probe NAME URL [NAME URL ...]

Each answer is saved as <raw>/<NAME>; a line per probe says the HTTP status, the size and the first bytes.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import httpx

UA = {"User-Agent": "research-script"}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--post", help="a JSON body: POST instead of GET")
    ap.add_argument("--show", type=int, default=300)
    ap.add_argument("pairs", nargs="+")
    a = ap.parse_args()
    raw = Path(a.raw)
    raw.mkdir(parents=True, exist_ok=True)
    c = httpx.Client(timeout=40, headers=UA, follow_redirects=True)
    for name, url in zip(a.pairs[::2], a.pairs[1::2]):
        try:
            if a.post:
                r = c.post(url, content=a.post, headers={"Content-Type": "application/json"})
            else:
                r = c.get(url)
            (raw / name).write_bytes(r.content)
            print(f"{name}: HTTP {r.status_code}, {len(r.content)} bytes: {r.text[:a.show]!r}")
        except httpx.HTTPError as e:
            print(f"{name}: {type(e).__name__} {str(e)[:120]}")
        sys.stdout.flush()
        time.sleep(1.2)


if __name__ == "__main__":
    main()
