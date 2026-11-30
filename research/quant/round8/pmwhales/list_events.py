"""List the pool's event universe (PLAN.md amendment of Nov 30): Gamma events with lifetime volume >= $1,000,000
that ended on or after 2023-12-01 (closed) or are still open. Keyset pages of 100.

    python -I list_events.py --out <empty scratch folder>

Writes events.jsonl (id, title, slug, volume, end date, closed). Events tripping the blinding filter are skipped.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder; ours is trusted
import common  # noqa: E402
import net  # noqa: E402

URL = "https://gamma-api.polymarket.com/events/keyset"
VMIN = 1000000


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    seen, blinded = set(), 0
    with open(os.path.join(a.out, "events.jsonl"), "w") as f:
        for extra in ({"closed": "true", "end_date_min": "2023-12-01T00:00:00Z"}, {"closed": "false"}):
            cur, pages = None, 0
            while True:
                p = dict(extra, volume_min=VMIN, limit=100)
                if cur:
                    p["after_cursor"] = cur
                d = net.get(URL, p)
                evs = d.get("events") if isinstance(d, dict) else d
                for e in evs or []:
                    if e["id"] in seen:
                        continue
                    seen.add(e["id"])
                    if common.blinded(e.get("title"), e.get("slug")):
                        blinded += 1
                        continue
                    f.write(json.dumps({"id": e["id"], "title": e.get("title"), "slug": e.get("slug"),
                                        "volume": e.get("volume"), "endDate": e.get("endDate"),
                                        "closed": e.get("closed")}, separators=(",", ":")) + "\n")
                pages += 1
                cur = d.get("next_cursor") if isinstance(d, dict) else None
                if not cur or not evs:
                    break
            print(extra, "pages", pages, "events so far", len(seen), "blinded", blinded)
            sys.stdout.flush()


if __name__ == "__main__":
    main()
