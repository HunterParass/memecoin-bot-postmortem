"""Probe which keyless sources answer, and their shape and date range (no rate, yield or return is computed here).

  python -I research/quant/round8/multiply/probe.py --raw <scratch>/r8multiply/probe NAME URL [NAME URL ...]
  python -I research/quant/round8/multiply/probe.py --raw <dir> --paths FILE KEYWORD [KEYWORD ...]

Each answer is saved as <raw>/<NAME>; a line per probe gives the HTTP status, the size and the JSON's shape (keys,
list lengths), not its numbers. With --paths, it lists the endpoint paths of a saved OpenAPI document that contain a
keyword (paths only). Requests go out about one every 1.2 s with a generic User-Agent.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import httpx

UA = {"User-Agent": "research-script"}


def shape(x, depth: int = 0) -> str:
    """Keys and lengths only; numbers are never shown, strings only if they look like dates."""
    if depth > 3:
        return "..."
    if isinstance(x, dict):
        items = list(x.items())[:40]
        return "{" + ", ".join(f"{k}: {shape(v, depth + 1)}" for k, v in items) + (", ..." if len(x) > 40 else "") + "}"
    if isinstance(x, list):
        return f"[{len(x)} x {shape(x[0], depth + 1) if x else ''}]"
    if isinstance(x, str):
        return repr(x[:25]) if x[:2] in ("20", "19") else "str"
    return type(x).__name__


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--paths", nargs="+", help="FILE KEYWORD...: list matching OpenAPI paths of a saved file")
    ap.add_argument("pairs", nargs="*")
    a = ap.parse_args()
    raw = Path(a.raw)
    if a.paths:
        doc = json.loads((raw / a.paths[0]).read_text())
        keys = [k.lower() for k in a.paths[1:]]
        for p in sorted(doc.get("paths", {})):
            if not keys or any(k in p.lower() for k in keys):
                print(p, sorted(doc["paths"][p]))
        return
    raw.mkdir(parents=True, exist_ok=True)
    c = httpx.Client(timeout=90, headers=UA, follow_redirects=True)
    for name, url in zip(a.pairs[::2], a.pairs[1::2]):
        try:
            r = c.get(url)
            (raw / name).write_bytes(r.content)
            try:
                s = shape(r.json())
            except ValueError:
                s = "non-JSON " + repr(r.text[:80])
            print(f"{name}: HTTP {r.status_code}, {len(r.content)} bytes: {s[:900]}")
        except httpx.HTTPError as e:
            print(f"{name}: {type(e).__name__} {str(e)[:120]}")
        sys.stdout.flush()
        time.sleep(1.2)


if __name__ == "__main__":
    main()
