"""Pick each month's top 20 wallets by realised profit (rule A) and by profit per dollar (rule B), PLAN.md section 3.

    python -I select_wallets.py --work <build folder> --pnl <pnl folder>

Reads feed.npz, ids.json, pools.json (build_pool.py) and pnl.jsonl (fetch_pnl.py); writes selections.json:
{D: {"A": [[wallet, realised, volume], ...], "B": [...], "pool": n}}. Only data stamped before each D is used:
PnL points at or before D - 2 days, fills before D (rule B's market count: fills before D - 30 days).
"""
import argparse
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder; ours is trusted
import common  # noqa: E402


def load_pnl(path):
    """wallet -> (timestamps, realised, unrealised, volume_usdc) arrays."""
    out = {}
    for line in open(path):
        r = json.loads(line)
        pts = [p for p in r["pts"] if p[1] is not None]
        if not pts:
            continue
        a = np.array([[p[0], p[1], p[2] or 0.0, p[3] or 0.0] for p in pts], dtype=float)
        a = a[np.argsort(a[:, 0], kind="stable")]
        out[r["w"]] = a
    return out


def value_at(a, t, col):
    """The series' value at the last point stamped at or before t, or None."""
    i = np.searchsorted(a[:, 0], t, side="right") - 1
    return None if i < 0 else float(a[i, col])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True)
    ap.add_argument("--pnl", required=True)
    a = ap.parse_args()
    f = dict(np.load(os.path.join(a.work, "feed.npz")))
    ids = json.load(open(os.path.join(a.work, "ids.json")))
    wid = ids["wallet"]
    pools = json.load(open(os.path.join(a.work, "pools.json")))
    pnl = load_pnl(os.path.join(a.pnl, "pnl.jsonl"))
    print("wallets with a PnL series:", len(pnl))
    sel = {}
    for d in common.SELECTION_DATES:
        cut = d - 2 * common.DAY
        rows = []
        early = f["ts"] < d - 30 * common.DAY
        for w in pools[str(d)]:
            s = pnl.get(w)
            if s is None:
                continue
            rp, vol = value_at(s, cut, 1), value_at(s, cut, 3)
            if rp is None:
                continue
            rows.append((w, rp, vol))
        a_list = sorted(rows, key=lambda r: -r[1])[:common.TOP]
        # rule B: distinct markets with a $5,000+ fill before D - 30 days
        wset = {wid[w] for w, _, _ in rows}
        m = early & np.isin(f["w"], list(wset))
        pairs = np.unique(np.stack([f["w"][m], f["cond"][m]]), axis=1)
        nmk = np.bincount(pairs[0], minlength=len(wid)) if pairs.size else np.zeros(len(wid), int)
        elig = [r for r in rows if nmk[wid[r[0]]] >= common.MIN_MARKETS and r[2] >= common.MIN_VOLUME and r[1] > 0]
        b_list = sorted(elig, key=lambda r: -(r[1] / r[2]))[:common.TOP]
        sel[str(d)] = {"A": a_list, "B": [list(r) + [int(nmk[wid[r[0]]])] for r in b_list], "pool": len(rows),
                       "eligible_B": len(elig)}
        day = time.strftime("%Y-%m-%d", time.gmtime(d))
        print(f"{day}: pool with series {len(rows)}, rule-B eligible {len(elig)}; A line ${a_list[-1][1]:,.0f}; "
              f"B line {b_list[-1][1] / b_list[-1][2]:.3f} per $" if b_list else f"{day}: no B")
    json.dump(sel, open(os.path.join(a.work, "selections.json"), "w"))
    short = {time.strftime("%Y-%m", time.gmtime(int(d))): {
        "pool": v["pool"], "eligible_B": v["eligible_B"],
        "A": [[common.short(w), round(rp), round(vol)] for w, rp, vol in v["A"]],
        "B": [[common.short(r[0]), round(r[1]), round(r[2]), r[3]] for r in v["B"]]} for d, v in sel.items()}
    here = os.path.dirname(os.path.abspath(__file__))
    json.dump(short, open(os.path.join(here, "selections_short.json"), "w"), indent=0)  # short addresses only
    ua = {w for v in sel.values() for w, *_ in v["A"]}
    ub = {r[0] for v in sel.values() for r in v["B"]}
    print(f"distinct wallets ever selected: A {len(ua)}, B {len(ub)}, both {len(ua & ub)}")


if __name__ == "__main__":
    main()
