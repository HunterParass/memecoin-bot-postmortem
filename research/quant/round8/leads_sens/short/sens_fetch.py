"""Downloads for the short-rule sensitivities (POST-HOC; see ../RESULTS.md). Public, keyless, about one request a
second, User-Agent "research-script" (shortnew's common.get, copied unchanged).

  python -I -B sens_fetch.py listings   USD-M 1d klines + funding of shortnew's 168 scored listings, only the months
                                         around each entry (30 days before for the volume median, 9 days after for
                                         the one-day-later entry) -> <scratch>/um_listing/
  python -I -B sens_fetch.py actpnut    ACT and PNUT only (the owner's lead decided they may be priced): their USD-M
                                         1d klines and funding and their spot 1d klines, listing month Nov 2024
                                         -> <scratch>/um_actpnut/, <scratch>/spot_actpnut/
  python -I -B sens_fetch.py tbills     US Treasury bill rates (shortnew's fetch.py tbills) -> <scratch>/treasury/

<scratch> = R8SN_SCRATCH (set it to .../scratchpad/r8leadsens/short). Nothing about pump.fun beyond these two
coins, and nothing about the owner's bot, is opened.
"""
import csv
import json
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, __import__("os").path.dirname(__file__))
import fetch  # noqa: E402  (shortnew's fetch.py, copied unchanged)
from common import SCRATCH, newdir  # noqa: E402

SHORTNEW = Path(__file__).resolve().parents[2] / "shortnew"
NEW = {"ACTUSDT": "2024-11", "PNUTUSDT": "2024-11"}


def months(a: date, b: date):
    out, y, m = [], a.year, a.month
    while (y, m) <= (b.year, b.month):
        out.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def cmd_listings():
    rows = [r for r in csv.DictReader(open(SHORTNEW / "listings_entry.csv", encoding="utf-8"))
            if r["status"].startswith("ok") and r["period"] == "score"]
    plan = set()
    for r in rows:
        e = date.fromisoformat(r["entry_day"])
        for m in months(e - timedelta(days=31), e + timedelta(days=10)):
            plan.add((r["perp"], "klines1d", m))
        for m in months(e, e + timedelta(days=10)):
            plan.add((r["perp"], "funding", m))
    plan = sorted(plan)
    work = newdir("work")
    (work / "plan_listings.json").write_text(json.dumps(plan))
    print(len(rows), "listings,", len(plan), "files", flush=True)
    fetch.cmd_zips(str(work / "plan_listings.json"), "um_listing")


def cmd_actpnut():
    plan = sorted({(s, k, m) for s, m in NEW.items() for k in ("klines1d", "funding")})
    work = newdir("work")
    (work / "plan_actpnut.json").write_text(json.dumps(plan))
    fetch.cmd_zips(str(work / "plan_actpnut.json"), "um_actpnut")
    d = newdir("spot_actpnut")
    for s, m in NEW.items():
        fetch.fetch_zip(d, f"data/spot/monthly/klines/{s}/1d/{s}-1d-{m}.zip")
    print(sorted(p.name for p in (SCRATCH / "um_actpnut").iterdir()), sorted(p.name for p in d.iterdir()))


if __name__ == "__main__":
    {"listings": cmd_listings, "actpnut": cmd_actpnut, "tbills": fetch.cmd_tbills}[sys.argv[1]]()
