"""Print the shape of a downloaded JSON file: keys, list lengths, first and last timestamps. No yield values.

Used before the plan to see what each public source offers. Usage: python -I probe_shape.py <file.json> [time_key]
"""

import json
import sys

HIDE = ("apy", "apr", "fee", "yield", "return", "pnl", "share", "price", "volume", "reward")


def shape(x, depth=0, key=""):
    pad = "  " * depth
    if isinstance(x, dict):
        print(f"{pad}{key} dict({len(x)}): {list(x)[:40]}")
        if depth < 3:
            for k, v in list(x.items())[:40]:
                if isinstance(v, (dict, list)):
                    shape(v, depth + 1, k)
    elif isinstance(x, list):
        print(f"{pad}{key} list({len(x)})")
        if x and isinstance(x[0], (dict, list)) and depth < 3:
            shape(x[0], depth + 1, key + "[0]")


def main() -> None:
    d = json.load(open(sys.argv[1]))
    shape(d)
    if len(sys.argv) > 2:
        tk = sys.argv[2]
        rows = d
        for part in ("data", "history", "result"):
            if isinstance(rows, dict) and part in rows:
                rows = rows[part]
        if isinstance(rows, list) and rows and isinstance(rows[0], dict):
            ts = [r.get(tk) for r in rows if r.get(tk) is not None]
            print("n", len(rows), "first", ts[0] if ts else None, "last", ts[-1] if ts else None)
            safe = {k: v for k, v in rows[-1].items() if not any(h in k.lower() for h in HIDE)}
            print("last row, non-yield fields:", safe)


if __name__ == "__main__":
    main()
