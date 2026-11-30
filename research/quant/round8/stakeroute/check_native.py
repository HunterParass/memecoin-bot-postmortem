"""Check the native model against exact rewards of real stake accounts (PLAN.md section 4): for 6 of the 50
validators, the 32 largest stake accounts delegated to each now, their getInflationReward at sampled epochs.

  python -I research/quant/round8/stakeroute/check_native.py --raw <scratch>/r8stakeroute/hist --built <...>/built

Two exact yields per account and epoch:
  recent (epochs 1060-1100, every epoch fetched): reward / delegated stake, the delegated stake backed out from today's
    (today's minus every reward since), valid for accounts not split or merged since (the median over accounts);
  older (every 10th epoch): reward / (balance after - reward), only for accounts whose undelegated lamports today are
    under 0.1% of the balance (MEV tips land as undelegated lamports and would bias it down).
Writes check_native.json.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
RENT = 2_282_880


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--built", required=True)
    a = ap.parse_args()
    raw = Path(a.raw)
    z = np.load(Path(a.built) / "native.npz")
    epochs, votes = [int(e) for e in z["epochs"]], [str(v) for v in z["votes"]]
    eidx = {e: i for i, e in enumerate(epochs)}
    out = {}
    for f in sorted((raw / "exact").glob("*_accounts.json")):
        v = f.name.split("_")[0]
        j = votes.index(v)
        acc = json.loads(f.read_text())
        keys, states = acc["keys"], acc["state"]
        info = {}
        for k, s in zip(keys, states):
            try:
                st = s["data"]["parsed"]["info"]["stake"]["delegation"]
                info[k] = {"delegated": int(st["stake"]), "lamports": int(s["lamports"]),
                           "act": int(st["activationEpoch"]), "deact": int(st["deactivationEpoch"])
                           if int(st["deactivationEpoch"]) < 2**63 else 10**9}
            except (KeyError, TypeError, ValueError):
                continue
        rew = {}
        for g in (raw / "exact").glob(f"{v}_*.json"):
            if g.name.endswith("_accounts.json"):
                continue
            e = int(g.stem.split("_")[1])
            r = json.loads(g.read_text())
            if isinstance(r, list):
                rew[e] = dict(zip(keys, r))
        recent, older = [], []
        for e in sorted(rew):
            if e not in eidx or not np.isfinite(z["y_inf"][eidx[e], j]):
                continue
            model = z["y_inf"][eidx[e], j]
            ys = []
            for k, x in rew[e].items():
                if not x or k not in info or not info[k]["act"] < e < info[k]["deact"]:
                    continue
                if e >= 1060:
                    later = [rew[ee][k]["amount"] for ee in range(e, 1101) if ee in rew and rew[ee].get(k)]
                    if len(later) != len([ee for ee in range(e, 1101) if ee in rew]):
                        continue
                    base = info[k]["delegated"] - sum(later)
                    ys.append(x["amount"] / base if base > 0 else np.nan)
                else:
                    excess = info[k]["lamports"] - info[k]["delegated"] - RENT
                    if excess > 0.001 * info[k]["lamports"]:
                        continue
                    ys.append(x["amount"] / (x["postBalance"] - x["amount"]))
            ys = [y for y in ys if np.isfinite(y) and y > 0]
            if len(ys) >= 3:
                (recent if e >= 1060 else older).append((e, float(np.median(ys)), float(model), len(ys)))
        res = {}
        for name, rows in (("recent_1060_1100", recent), ("older_every_10th", older)):
            if rows:
                rel = np.array([m / x - 1 for _, x, m, _ in rows])
                res[name] = {"epochs": len(rows), "accounts_median": float(np.median([n for *_, n in rows])),
                             "model_over_exact_median": round(float(np.median(rel)), 5),
                             "p10_p90": [round(float(np.percentile(rel, 10)), 5),
                                         round(float(np.percentile(rel, 90)), 5)],
                             "model_minus_exact_pct_a_year": round(float(np.median(
                                 [(m - x) * 365 / 2.1 * 100 for _, x, m, _ in rows])), 4)}
        res["how_model"] = int(np.bincount(z["how"][:, j], minlength=4)[2])
        out[v] = res
        print(v[:8], json.dumps(res))
    (HERE / "check_native.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
