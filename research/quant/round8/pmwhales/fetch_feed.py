"""Walk Polymarket's global trade feed back in time: every fill of $5,000+ on either side (PLAN.md section 1).

    python -I fetch_feed.py --out <empty scratch folder>     # resumable: re-run with the same folder

(Walking each side separately with side=BUY/SELL was tried and dropped: those queries were 4x slower or failed.)

Writes feed_NNNN.jsonl.gz (one compact row per fill, a gzip member a page; names and profile fields dropped;
blinded markets never stored)
and state.json (the cursor and progress). Stops when a page is older than FEED_STOP or the feed ends.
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

URL = "https://data-api.polymarket.com/v2/trades"
KEEP = ("proxy_wallet", "side", "token_id", "condition_id", "size", "price", "timestamp", "title", "slug",
        "event_slug", "outcome", "outcome_index", "transaction_hash")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--max-pages", type=int, default=100000)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    sp = os.path.join(a.out, "state.json")
    st = json.load(open(sp)) if os.path.exists(sp) else {"cursor": None, "pages": 0, "rows": 0, "blinded": 0,
                                                          "oldest": None, "done": False}
    if st["done"]:
        print("already done", st)
        return
    t0 = time.time()
    for _ in range(a.max_pages):
        p = {"limit": 1000, "filter_type": "CASH", "filter_amount": int(common.FLOOR), "taker_only": "false"}
        if st["cursor"]:
            p["cursor"] = st["cursor"]
        d = net.get(URL, p)
        rows = d.get("data") or []
        out, nb = [], 0
        for r in rows:
            if common.blinded(r.get("title"), r.get("slug"), r.get("event_slug")):
                nb += 1
                continue
            out.append({k: r.get(k) for k in KEEP})
        fn = os.path.join(a.out, f"feed_{st['pages'] // 200:04d}.jsonl.gz")
        with gzip.open(fn, "at") as f:
            for r in out:
                f.write(json.dumps(r, separators=(",", ":")) + "\n")
        st["pages"] += 1
        st["rows"] += len(out)
        st["blinded"] += nb
        if rows:
            st["oldest"] = min(r["timestamp"] for r in rows)
        pg = d.get("pagination") or {}
        st["cursor"] = pg.get("next_cursor")
        if not pg.get("has_more") or not st["cursor"] or (st["oldest"] and st["oldest"] < common.FEED_STOP):
            st["done"] = True
        json.dump(st, open(sp + ".tmp", "w"))
        os.replace(sp + ".tmp", sp)
        if st["pages"] % 50 == 0 or st["done"]:
            print(f"pages {st['pages']} rows {st['rows']} blinded {st['blinded']} oldest "
                  f"{time.strftime('%Y-%m-%d %H:%M', time.gmtime(st['oldest'] or 0))} ({time.time() - t0:.0f}s)")
            sys.stdout.flush()
        if st["done"]:
            break


if __name__ == "__main__":
    main()
