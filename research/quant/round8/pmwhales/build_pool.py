"""Load $5,000+ fills compactly, and list each selection date's wallet pool (PLAN.md section 3 and amendment).

    python -I build_pool.py --feed <event fills folder> --out <empty scratch folder>
    python -I build_pool.py --feed <wallet fills folder> --out <another empty folder> --no-pool   # signals' fills

Writes feed.npz (one row per fill: wallet, token, market ids, side, dollars, price, time), ids.json (the id maps
and each market's title), pools.json ({D: [1,000 wallets]}) and pool_wallets.txt (their union), and prints the
feed's coverage. Each pool uses only fills before its D. Streams the files, so memory stays small.
"""
import argparse
import glob
import gzip
import json
import os
import sys
import time
from array import array

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder; ours is trusted
import common  # noqa: E402


def load_feed(folders):
    ids = {"wallet": {}, "token": {}, "cond": {}}
    title, outcome = {}, {}
    cols = {k: array("q") for k in ("w", "tok", "cond", "ts", "h", "oi")}
    buy, usd, price = array("b"), array("d"), array("d")
    for fn in sorted(fn for folder in folders for fn in glob.glob(os.path.join(folder, "*.jsonl.gz"))):
        with gzip.open(fn, "rt") as f:
            for line in f:
                r = json.loads(line)
                w = ids["wallet"].setdefault(r["proxy_wallet"], len(ids["wallet"]))
                t = ids["token"].setdefault(r["token_id"], len(ids["token"]))
                c = ids["cond"].setdefault(r["condition_id"], len(ids["cond"]))
                if c not in title:
                    title[c] = (r.get("title") or "", r.get("slug") or "", r.get("event_slug") or "")
                outcome.setdefault(t, (r.get("outcome") or "", c, r.get("outcome_index")))
                cols["w"].append(w)
                cols["tok"].append(t)
                cols["cond"].append(c)
                cols["ts"].append(int(r["timestamp"]))
                cols["h"].append(hash(line.strip()))
                cols["oi"].append(int(r.get("outcome_index") if r.get("outcome_index") is not None else -1))
                buy.append(1 if r["side"] == "BUY" else 0)
                usd.append(float(r["size"]) * float(r["price"]))
                price.append(float(r["price"]))
    a = {k: np.frombuffer(v, dtype=np.int64) for k, v in cols.items()}
    a["buy"] = np.frombuffer(buy, dtype=np.int8)
    a["usd"] = np.frombuffer(usd, dtype=np.float64)
    a["price"] = np.frombuffer(price, dtype=np.float64)
    n0 = len(a["ts"])
    _, keep = np.unique(a["h"], return_index=True)  # identical rows (a page boundary) count once
    keep = keep[a["usd"][keep] >= common.FLOOR - 1]
    keep = keep[np.argsort(a["ts"][keep], kind="stable")]
    a = {k: v[keep] for k, v in a.items() if k != "h"}
    return a, ids, title, outcome, n0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--feed", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--no-pool", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    f, ids, title, outcome, n0 = load_feed(a.feed)
    day = lambda t: time.strftime("%Y-%m-%d %H:%M", time.gmtime(t))  # noqa: E731
    print(f"rows read {n0}, kept {len(f['ts'])}; from {day(f['ts'].min())} to {day(f['ts'].max())}; wallets "
          f"{len(np.unique(f['w']))}, markets {len(np.unique(f['cond']))}, tokens {len(np.unique(f['tok']))}; "
          f"buys {int(f['buy'].sum())}, dollars ${f['usd'].sum() / 1e9:.2f}bn")
    months = (f["ts"] // 86400).astype("datetime64[D]").astype("datetime64[M]")
    for m in np.unique(months):
        s = months == m
        print(f"  {m}: fills {int(s.sum())}, ${f['usd'][s].sum() / 1e6:.0f}m, wallets {len(np.unique(f['w'][s]))}")
    np.savez(os.path.join(a.out, "feed.npz"), **f)
    json.dump({"wallet": ids["wallet"], "token": ids["token"], "cond": ids["cond"],
               "title": {str(k): v for k, v in title.items()}, "outcome": {str(k): v for k, v in outcome.items()}},
              open(os.path.join(a.out, "ids.json"), "w"))
    if a.no_pool:
        return
    inv_w = {v: k for k, v in ids["wallet"].items()}
    pools, union = {}, set()
    for d in common.SELECTION_DATES:
        s = f["ts"] < d
        tot = np.bincount(f["w"][s], weights=f["usd"][s], minlength=len(inv_w))
        order = np.argsort(-tot)
        order = order[tot[order] > 0][:common.POOL]
        pools[str(d)] = [inv_w[int(i)] for i in order]
        union.update(pools[str(d)])
        print(day(d)[:10], "wallets with large fills before D:", int((tot > 0).sum()),
              "| pool line $", int(tot[order[-1]]) if len(order) else 0)
    json.dump(pools, open(os.path.join(a.out, "pools.json"), "w"))
    with open(os.path.join(a.out, "pool_wallets.txt"), "w") as fh:
        fh.write("\n".join(sorted(union)) + "\n")
    print("pool union:", len(union))


if __name__ == "__main__":
    main()
