"""Probe which keyless sources answer, and their shape and date range (no yield or return is computed here).

  python -I research/quant/round8/stakeroute/probe.py --raw <scratch>/r8stakeroute/probe NAME URL [NAME URL ...]

Each answer is saved as <raw>/<NAME>; a line per probe gives the HTTP status, the size and the JSON's shape (keys,
list lengths), not its numbers, so nothing about yields is seen before the plan is committed.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import httpx

UA = {"User-Agent": "research-script"}


def shape(x, depth: int = 0) -> str:
    """Keys and lengths only; strings that look like dates or ids are shown, numbers are not."""
    if depth > 3:
        return "..."
    if isinstance(x, dict):
        items = list(x.items())[:25]
        return "{" + ", ".join(f"{k}: {shape(v, depth + 1)}" for k, v in items) + (", ..." if len(x) > 25 else "") + "}"
    if isinstance(x, list):
        return f"[{len(x)} x {shape(x[0], depth + 1) if x else ''}]"
    if isinstance(x, str):
        return repr(x[:40])
    return type(x).__name__


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--post", help="a JSON body: POST instead of GET")
    ap.add_argument("pairs", nargs="+")
    a = ap.parse_args()
    raw = Path(a.raw)
    raw.mkdir(parents=True, exist_ok=True)
    c = httpx.Client(timeout=60, headers=UA, follow_redirects=True)
    for name, url in zip(a.pairs[::2], a.pairs[1::2]):
        try:
            if a.post:
                r = c.post(url, content=a.post, headers={"Content-Type": "application/json"})
            else:
                r = c.get(url)
            (raw / name).write_bytes(r.content)
            try:
                s = shape(r.json())
            except ValueError:
                s = repr(r.text[:120])
            print(f"{name}: HTTP {r.status_code}, {len(r.content)} bytes: {s[:700]}")
        except httpx.HTTPError as e:
            print(f"{name}: {type(e).__name__} {str(e)[:120]}")
        sys.stdout.flush()
        time.sleep(1.2)


if __name__ == "__main__":
    main()
