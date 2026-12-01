"""Download $5,000+ fills (both sides) by event (the pool) or by wallet (the signals); PLAN.md amendment of Nov 30.

    python -I fetch_fills.py --events <events.jsonl> --out <empty scratch folder>     # 20 events a request
    python -I fetch_fills.py --wallets <wallets.txt> --out <empty scratch folder>     # each wallet's full history

Writes fills_NNNN.jsonl.gz (the same compact rows as fetch_feed.py: names and profile fields dropped, blinded markets
never stored) and state.json. Resumable: re-run with the same folder.
"""
import argparse
import gzip
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder; ours is trusted
import common  # noqa: E402
import net  # noqa: E402
from fetch_feed import KEEP, URL  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--events")
    ap.add_argument("--wallets")
    ap.add_argument("--out", required=True)
    ap.add_argument("--first", type=int, default=0, help="first job (two walkers can split the list)")
    ap.add_argument("--last", type=int, default=None, help="stop before this job")
    ap.add_argument("--batch", type=int, default=20, help="events a request (1 for a batch the API keeps failing)")
    ap.add_argument("--windows", action="store_true", help="walk each wallet a month at a time (for heavy wallets)")
    ap.add_argument("--days", help="JSON lines of {user, start, end} windows to walk one day at a time")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    if a.events:
        ev = [json.loads(x) for x in open(a.events)]
        ev.sort(key=lambda e: (e.get("endDate") or "9999", e["id"]))
        b = a.batch
        jobs = [{"event_id": ",".join(str(e["id"]) for e in ev[i:i + b])} for i in range(0, len(ev), b)]
    elif a.days:  # one day a request, for the wallet-months the API refused month by month
        jobs = []
        for line in open(a.days):
            j = json.loads(line)
            jobs += [{"user": j["user"], "start": t, "end": t + common.DAY - 1}
                     for t in range(j["start"], j["end"] + 1, common.DAY)]
    elif a.windows:  # everything before 2024, then one month a request, to Dec 2, 2026
        edges = [1] + common.month_starts(2024, 1, 2026, 12) + [common.utc(2026, 12, 2)]
        jobs = [{"user": w.strip(), "start": lo, "end": hi - 1} for w in open(a.wallets) if w.strip()
                for lo, hi in zip(edges, edges[1:])]
    else:
        jobs = [{"user": w.strip(), "start": 1} for w in open(a.wallets) if w.strip()]
    last = len(jobs) if a.last is None else min(a.last, len(jobs))
    sp = os.path.join(a.out, "state.json")
    st = json.load(open(sp)) if os.path.exists(sp) else {"job": a.first, "cursor": None, "pages": 0, "rows": 0,
                                                          "blinded": 0}
    print(f"{len(jobs)} jobs; this walker {st['job']} to {last - 1}")
    t0 = time.time()
    while st["job"] < last:
        p = dict(jobs[st["job"]], limit=1000, filter_type="CASH", filter_amount=int(common.FLOOR),
                 taker_only="false")
        if st["cursor"]:
            p["cursor"] = st["cursor"]
        try:
            d = net.get(URL, p)
        except RuntimeError as e:
            print("skip job", st["job"], str(e)[:160])
            d = {"data": [], "pagination": {}}
        out, nb = [], 0
        for r in d.get("data") or []:
            if common.blinded(r.get("title"), r.get("slug"), r.get("event_slug")):
                nb += 1
                continue
            out.append({k: r.get(k) for k in KEEP})
        with gzip.open(os.path.join(a.out, f"fills_{st['pages'] // 500:04d}.jsonl.gz"), "at") as f:
            for r in out:
                f.write(json.dumps(r, separators=(",", ":")) + "\n")
        st["pages"] += 1
        st["rows"] += len(out)
        st["blinded"] += nb
        pg = d.get("pagination") or {}
        st["cursor"] = pg.get("next_cursor") if pg.get("has_more") else None
        if not st["cursor"]:
            st["job"] += 1
        json.dump(st, open(sp + ".tmp", "w"))
        os.replace(sp + ".tmp", sp)
        if st["pages"] % 100 == 0 or st["job"] == last:
            print(f"job {st['job']}/{len(jobs)} pages {st['pages']} rows {st['rows']} blinded {st['blinded']} "
                  f"({time.time() - t0:.0f}s)")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
