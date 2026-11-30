"""Score variant 4 (native staking with the top-yield validator among the 50 largest) once on Dec 1 2024 -
Nov 30 2026, and the descriptive native tables (each validator held, by year). PLAN.md sections 4-8.

  python -I research/quant/round8/stakeroute/score_native.py --built <scratch>/r8stakeroute/built \
      --raw <scratch>/r8stakeroute/hist [--dry-run-on-fit]

Timing: the stake is delegated at Dec 1 2024 00:00 UTC (inside epoch e0) and earns from e0 + 1; the reward for epoch e
is credited at the start of e + 1. A re-delegation decided at the start of epoch d earns d with the old validator,
nothing in d + 1, and the new validator from d + 2. Decisions every 14 epochs (d = e0 + 14k), on the sum of the last
14 complete epochs' staker yields.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))      # -I drops the script's folder; add it back
from sim import block_bootstrap_p, load_lst, weekly_excess  # noqa: E402

HERE = Path(__file__).resolve().parent
WIN = 14
FEE = 0.00002                     # 0.0002 SOL of network fees on 10 SOL
K = 5
YEARS = {"Dec 2024-Nov 2025": (dt.date(2024, 12, 1), dt.date(2025, 12, 1)),
         "Dec 2025-Nov 2026": (dt.date(2025, 12, 1), dt.date(2026, 11, 30))}


def ts(d: dt.date) -> float:
    return dt.datetime(d.year, d.month, d.day, tzinfo=dt.timezone.utc).timestamp()


def path_rewards(y, eidx, e0, e_last, plan):
    """Per-epoch growth factors of 10 SOL that follows `plan` (decision epoch -> validator index; the entry at e0 is
    the first delegation). Returns {epoch: (1 + reward)} for epochs e0 + 1 .. e_last, and the switches."""
    hold, dead_until, out, sw = plan[e0], e0, {}, []
    for e in range(e0 + 1, e_last + 1):
        if e in plan and e != e0 and plan[e] != hold:
            sw.append((e, hold, plan[e]))
            hold, dead_until = plan[e], e + 1        # earns e with the old one, nothing in e + 1
            r = y[eidx[e], sw[-1][1]]
            out[e] = 1 + (0 if not np.isfinite(r) else r) - FEE
            continue
        if e <= dead_until:
            out[e] = 1.0
            continue
        r = y[eidx[e], hold] if e in eidx else np.nan
        out[e] = 1 + (0 if not np.isfinite(r) else r)
    return out, sw


def rule_plan(y, eidx, e0, e_last):
    """The rule: at e0 pick the best by the last 14 epochs; at each later decision move if the lead beats one epoch
    of the new validator's yield + the network fee."""
    def trail(d):
        rows = [eidx[e] for e in range(d - WIN, d) if e in eidx]
        return np.nansum(y[rows], axis=0) if len(rows) == WIN else None

    plan = {}
    t = trail(e0)
    hold = int(np.nanargmax(t))
    plan[e0] = hold
    for d in range(e0 + WIN, e_last, WIN):
        t = trail(d)
        if t is None:
            continue
        best = int(np.nanargmax(t))
        if best != hold and t[best] - t[hold] > t[best] / WIN + FEE:
            hold = best
        plan[d] = hold
    return plan


def daily_wealth(growth, t_credit_of, days_ts):
    """10 SOL compounded by each epoch's growth at its credit time, sampled at each day's 00:00 UTC."""
    ev = sorted((t_credit_of[e], g) for e, g in growth.items())
    out, w, k = [], 10.0, 0
    for t in days_ts:
        while k < len(ev) and ev[k][0] <= t:
            w *= ev[k][1]
            k += 1
        out.append(w)
    return np.array(out)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--built", required=True)
    ap.add_argument("--raw", required=True)
    ap.add_argument("--dry-run-on-fit", action="store_true")
    a = ap.parse_args()
    z = np.load(Path(a.built) / "native.npz")
    epochs, votes = z["epochs"], [str(v) for v in z["votes"]]
    y = np.nan_to_num(z["y_inf"], nan=0.0) + z["y_mev"] + z["y_pf"]
    eidx = {int(e): i for i, e in enumerate(epochs)}
    t_credit_of = {int(e): float(t) for e, t in zip(epochs, z["t_credit"]) if np.isfinite(t)}
    fz = json.loads((HERE / "frozen.json").read_text())
    days, vals = load_lst(Path(a.built) / "lst_daily.csv")
    if a.dry_run_on_fit:
        d0, d1 = dt.date(2024, 6, 3), dt.date(2024, 12, 1)
        n_paths, draws = 100, 500
    else:
        d0, d1 = dt.date(2024, 12, 1), dt.date(2026, 11, 30)
        n_paths, draws = 2000, 10_000
    i0, i1 = days.index(d0), days.index(d1)
    days_ts = [ts(d) for d in days[i0:i1 + 1]]
    # e0: the epoch containing d0 00:00 (from the credit times: epoch e starts at t_credit_of[e - 1])
    starts = {e + 1: t for e, t in t_credit_of.items()}
    e0 = max(e for e, t in starts.items() if t <= ts(d0))
    e_last = max(e for e, t in t_credit_of.items() if t <= ts(d1))
    bench = 10 * vals["JitoSOL"][i0:i1 + 1] / vals["JitoSOL"][i0]
    plan = rule_plan(y, eidx, e0, e_last)
    growth, sw = path_rewards(y, eidx, e0, e_last, plan)
    wealth = daily_wealth(growth, t_credit_of, days_ts)
    r = weekly_excess(wealth, bench)
    p = block_bootstrap_p(r, draws=draws)
    rng = np.random.default_rng(54321)
    decisions = list(range(e0 + WIN, e_last, WIN))
    comm = z["comm"]

    def public(d):
        """Validators an outside staker can earn from at decision epoch d: commission below 100% in epoch d - 1
        (amendment 4: the 100%-commission ones are private and pay delegators nothing)."""
        c = comm[eidx[d - 1]]
        return [j for j in range(len(votes)) if np.isfinite(c[j]) and c[j] < 1]

    finals = np.empty(n_paths)
    for k in range(n_paths):
        hold = int(rng.choice(public(e0)))
        rp = {e0: hold}
        for d in sorted(rng.choice(decisions, size=min(len(sw), len(decisions)), replace=False)) if sw else []:
            hold = int(rng.choice([j for j in public(int(d)) if j != hold]))
            rp[int(d)] = hold
        g, _ = path_rewards(y, eidx, e0, e_last, rp)
        finals[k] = 10 * np.prod(list(g.values()))
    share = float((finals >= wealth[-1] - 1e-12).mean())
    extra = float(wealth[-1] - bench[-1])
    res = {"period": f"{d0} 00:00 to {d1} 00:00 UTC", "e0": e0, "e_last_credited": e_last,
           "hold_JitoSOL_end_sol": round(float(bench[-1]), 5),
           "variant4": {"end_sol": round(float(wealth[-1]), 5), "extra_sol_vs_JitoSOL": round(extra, 5),
                        "first_pick": votes[plan[e0]], "switches": len(sw),
                        "path": [(int(e), votes[a_], votes[b]) for e, a_, b in sw], "weeks": len(r),
                        "bootstrap_p": round(p, 4), "random_paths": n_paths,
                        "random_share_at_least_as_good": round(share, 4),
                        "random_median_end_sol": round(float(np.median(finals)), 5),
                        "passes": bool(extra > 0 and p < 0.05 / K and share <= 0.05)}}
    # descriptive: each validator held from e0 (one activation epoch lost), and the stake-weighted mix
    held = {}
    for j, v in enumerate(votes):
        g, _ = path_rewards(y, eidx, e0, e_last, {e0: j})
        held[v] = float(10 * np.prod(list(g.values())))
    res["hold_each_validator_end_sol"] = {v: round(x, 5) for v, x in held.items()}
    sw_ = np.array(fz["validators"]["stake_sol_at_e0"], float)
    res["hold_stake_weighted_end_sol"] = round(float(np.dot(sw_ / sw_.sum(), list(held.values()))), 5)
    pub = public(e0)
    res["public_at_e0"] = [votes[j] for j in pub]
    hp = np.array([held[votes[j]] for j in pub])
    res["hold_public_end_sol"] = {"n": len(pub), "best": round(float(hp.max()), 5),
                                  "median": round(float(np.median(hp)), 5), "worst": round(float(hp.min()), 5),
                                  "beat_JitoSOL": int((hp > bench[-1]).sum())}
    if not a.dry_run_on_fit:
        per_year = {}
        for yname, (ya, yb) in YEARS.items():
            ea = max(e for e, t in starts.items() if t <= ts(ya))
            eb = max(e for e, t in t_credit_of.items() if t <= ts(yb))
            rows = [eidx[e] for e in range(ea + 1, eb + 1) if e in eidx]
            g = np.prod(1 + y[rows], axis=0) - 1
            per_year[yname] = {"epochs": [ea + 1, eb], "median_pct": round(float(np.median(g)) * 100, 3),
                               "best_pct": round(float(g.max()) * 100, 3), "worst_pct": round(float(g.min()) * 100, 3),
                               "stake_weighted_pct": round(float(np.dot(sw_ / sw_.sum(), g)) * 100, 3),
                               "public_median_pct": round(float(np.median(g[pub])) * 100, 3),
                               "public_worst_pct": round(float(g[pub].min()) * 100, 3),
                               "each": {v: round(float(x) * 100, 3) for v, x in zip(votes, g)}}
            ia, ib = days.index(ya), days.index(yb)
            per_year[yname]["JitoSOL_pct"] = round((vals["JitoSOL"][ib] / vals["JitoSOL"][ia] - 1) * 100, 3)
        res["per_year"] = per_year
        wy = {}
        for yname, (ya_, yb_) in YEARS.items():
            ia, ib = days.index(ya_) - i0, days.index(yb_) - i0
            wy[yname] = {"variant4_pct": round((wealth[ib] / wealth[ia] - 1) * 100, 3),
                         "JitoSOL_pct": round((bench[ib] / bench[ia] - 1) * 100, 3)}
        res["variant4"]["per_year"] = wy
        (HERE / "score_native.json").write_text(json.dumps(res, indent=1))
    print(json.dumps({k: v for k, v in res.items() if k not in ("hold_each_validator_end_sol", "per_year")}, indent=1))
    hv = np.array(list(held.values()))
    print(f"held validators: best {hv.max():.4f}, median {np.median(hv):.4f}, worst {hv.min():.4f} SOL; "
          f"stake-weighted {res['hold_stake_weighted_end_sol']}")


if __name__ == "__main__":
    main()
