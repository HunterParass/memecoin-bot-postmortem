"""Which archived copies exist (Amendment 2): the Internet Archive's availability API (archive.org/wayback/available,
reachable from here while web.archive.org itself is not) gives, for one URL and a target date, the closest archived
copy's timestamp. Metadata only: no archived page is read (that would need web.archive.org).

For each dead energy fund (and its candidate tickers): CEFConnect's fund page, closest to Mar 31, 2020 and to the
fund's delisting date. About one request every 3 s.

Usage: python -I -B ia_available.py <scratch-root>   -> <root>/ia_available/<ticker>.json
"""
import json
import os
import subprocess
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402


def avail(url, ts):
    r = subprocess.run(["curl", "-s", "-m", "60", "-A", common.UA,
                        f"https://archive.org/wayback/available?url={url}&timestamp={ts}"], capture_output=True)
    try:
        return json.loads(r.stdout)
    except ValueError:
        return {"error": r.stdout[:200].decode(errors="replace")}


def main(root):
    d = os.path.join(root, "ia_available")
    os.makedirs(d, exist_ok=True)
    funds = json.load(open(os.path.join(root, "lists", "dead_tickers.json")))
    for f in funds:
        if not f["energy"]:
            continue
        for t, _src in f["tickers"]:
            out = os.path.join(d, t + ".json")
            if os.path.exists(out):
                continue
            end = (f["nse_last"] or f["death"]).replace("-", "")
            res = {}
            for label, ts in (("2020-03-31", "20200331"), ("delisting", end)):
                res[label] = avail(f"www.cefconnect.com/fund/{t}", ts)
                time.sleep(3)
            json.dump(res, open(out, "w"))
    # summary (archive_check.json here): the closest archived copy to each target date; an answer that timed out
    # on the archive's side is asked once more
    summ = {}
    for f in funds:
        if not f["energy"]:
            continue
        for t, _src in f["tickers"]:
            res = json.load(open(os.path.join(d, t + ".json")))
            row = {"fund": f["name"], "delisting": f["nse_last"] or f["death"]}
            for label, v in res.items():
                if "error" in v:
                    time.sleep(3)
                    v = avail(f"www.cefconnect.com/fund/{t}", v["timestamp"])
                c = (v.get("archived_snapshots") or {}).get("closest") or {}
                row["closest_to_" + label] = c.get("timestamp", "")[:8] or ("error" if "error" in v else "none")
            summ[t] = row
    json.dump({"note": "archive.org/wayback/available: closest archived copy of www.cefconnect.com/fund/<ticker> to "
                       "Mar 31, 2020 and to the delisting date (timestamps only; no page read)", "funds": summ},
              open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "archive_check.json"), "w"), indent=1)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
