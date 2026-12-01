"""Download lists from names, dates and blinding decisions only (no price is read).

  python -I lists.py hl        Hyperliquid coins allowed by the blinding -> work/hl_coins.txt
  python -I lists.py keys V    candidate keys of venue V (okx/hl) -> work/keys_V.txt (for blinding.py)
"""
import csv
import sys

sys.path.insert(0, __import__("os").path.dirname(__file__))
from blinding import decide, gecko_by_symbol, load_decisions  # noqa: E402
from common import HERE, WORK, clean  # noqa: E402


def rows(venue):
    return [r for r in csv.DictReader(open(HERE / "universe.csv", encoding="utf-8"))
            if r["venue"] == venue and r["status"] == "candidate"]


def cmd_hl():
    by, dec = gecko_by_symbol(), load_decisions()
    ok, bad = [], []
    for r in rows("hl"):
        (ok if decide(r["key"], by, dec)[0] else bad).append(r["inst"])
    (WORK / "hl_coins.txt").write_text("\n".join(ok) + "\n")
    print(len(ok), "allowed;", len(bad), "blinded:", " ".join(clean(b) for b in bad))


def cmd_keys(venue):
    ks = sorted({r["key"] for r in rows(venue)})
    (WORK / f"keys_{venue}.txt").write_text("\n".join(ks) + "\n")
    print(len(ks), "keys")


if __name__ == "__main__":
    if sys.argv[1] == "hl":
        cmd_hl()
    else:
        cmd_keys(sys.argv[2])
