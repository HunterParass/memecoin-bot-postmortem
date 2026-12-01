"""Metadata-only exploration before the plan (titles, dates, volumes; never a price, quote or outcome).

    python -I explore.py gamma-events <tag_slug> [pages]
    python -I explore.py gamma-search <text>
    python -I explore.py kalshi-series <substring>
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import GAMMA, KALSHI, Client, blinded_out, names_model  # noqa: E402


def show_event(e):
    t = e.get("title") or ""
    if blinded_out(t + " " + (e.get("description") or "")) or names_model(t):
        return
    print((e.get("endDate") or "")[:16], (e.get("startDate") or "")[:16], (e.get("creationDate") or "")[:16],
          round(float(e.get("volume") or 0)), len(e.get("markets") or []), (e.get("slug") or "")[:55], "|", t[:70])


def main():
    cl = Client(1.0)
    cmd = sys.argv[1]
    if cmd == "gamma-events":
        pages = int(sys.argv[3]) if len(sys.argv) > 3 else 1
        for p in range(pages):
            j = cl.get(GAMMA + "/events", {"tag_slug": sys.argv[2], "closed": "true", "limit": 100,
                                           "offset": 100 * p, "order": "endDate", "ascending": "false"})
            for e in j or []:
                show_event(e)
    elif cmd == "gamma-search":
        j = cl.get(GAMMA + "/public-search", {"q": sys.argv[2], "events_status": "closed", "limit_per_type": 50})
        for e in (j or {}).get("events", []) or []:
            show_event(e)
    elif cmd == "kalshi-series":
        j = cl.get(KALSHI + "/series", {"include_volume": "true"})
        for s in (j or {}).get("series", []) or []:
            txt = (s.get("ticker") or "") + " " + (s.get("title") or "")
            if sys.argv[2].lower() in txt.lower() and not blinded_out(txt) and not names_model(txt):
                print(s.get("ticker"), "|", s.get("title"), "|", s.get("frequency"), "|", s.get("volume"),
                      "|", s.get("fee_type"), s.get("fee_multiplier"))


if __name__ == "__main__":
    main()
