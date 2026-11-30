"""Before any rate is read: each pool's dates and size (DefiLlama tvlUsd) only, to fix the lender list and floor.

Prints no APY column. Usage: .venv/bin/python -I research/quant/round8/lendrotate/inspect_tvl.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch import POOLS, RAW  # noqa: E402

DATES = ["2023-06-30", "2023-12-31", "2024-06-30", "2024-11-30", "2025-06-30", "2025-12-31", "2026-03-31",
         "2026-06-30", "2026-11-29"]


def main() -> None:
    print("tvlUsd in $M on each date ('-' = no row); fields in a row:", end=" ")
    first = True
    for name in POOLS:
        f = RAW / "llama_charts" / f"{name}.json"
        rows = json.loads(f.read_text())["data"]
        if first:
            print(sorted(rows[0].keys()))
            print(f"{'pool':28s} {'first':10s} {'last':10s} {'rows':>5s} " + " ".join(d[2:7] for d in DATES))
            first = False
        tvl = {r["timestamp"][:10]: r.get("tvlUsd") for r in rows}
        cells = []
        for d in DATES:
            v = tvl.get(d)
            cells.append(f"{v / 1e6:5.0f}" if v is not None else "    -")
        print(f"{name:28s} {rows[0]['timestamp'][:10]} {rows[-1]['timestamp'][:10]} {len(rows):5d} " + " ".join(cells))


if __name__ == "__main__":
    main()
