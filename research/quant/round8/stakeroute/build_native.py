"""Each of the 50 validators' staker yield per epoch (PLAN.md section 4), and the mechanical checks of the model.

  python -I research/quant/round8/stakeroute/build_native.py --raw <scratch>/r8stakeroute/hist --out <scratch>/.../built

Staker yield of validator v in epoch e (S = its activated stake at e, from the validator-history account):
  inflation: c > 0: (A / c) x (1 - c) / S, A = its vote account's commission reward (getInflationReward, exact);
             c = 0: P_e x credits, P_e = median over c > 0 validators of A / (c x S x credits)
             (or P_e x credits / S if that form has the smaller spread: the credit units changed with vote account v4)
  MEV:       kobe mev_rewards x (1 - MEV commission) x (1 - 3% TipRouter fee from Jan 30 2025) / S
  priority fees shared through Jito: priority_fee_rewards x (1 - its commission) x (1 - 1.5%) / S
Writes <out>/native.npz (epochs, votes, the three parts, flags) and <out>/native_build.json (checks).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))      # -I drops the script's folder; add it back
from common import epoch_times  # noqa: E402

HERE = Path(__file__).resolve().parent
TIPROUTER = dt.datetime(2025, 1, 30, tzinfo=dt.timezone.utc).timestamp()
SENT = 0xFFFF_FFF0


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    raw, out = Path(a.raw), Path(a.out)
    votes = json.loads((HERE / "frozen.json").read_text())["validators"]["votes"]
    times = epoch_times(raw / "times" / "epoch_times.json")
    rew_files = sorted((raw / "rewards").glob("*.json"), key=lambda f: int(f.stem))
    epochs = np.array([int(f.stem) for f in rew_files])
    ne, nv = len(epochs), len(votes)
    eidx = {e: i for i, e in enumerate(epochs)}
    A = np.full((ne, nv), np.nan)
    C = np.full((ne, nv), np.nan)
    for i, f in enumerate(rew_files):
        d = json.loads(f.read_text())
        for j, v in enumerate(votes):
            x = d.get(v)
            if x:
                A[i, j], C[i, j] = x["amount"], x["commission"]
    # validator-history: stake, credits, commission, MEV earned (0.01 SOL)
    z = np.load(raw / "vh" / "vh.npz")
    starts = np.concatenate([[0], np.cumsum(z["lens"])[:-1]])
    where = {str(v): (s, n) for v, s, n in zip(z["votes"], starts, z["lens"])}
    S = np.full((ne, nv), np.nan)
    CR = np.full((ne, nv), np.nan)
    VHC = np.full((ne, nv), np.nan)
    VHM = np.full((ne, nv), np.nan)
    for j, v in enumerate(votes):
        s, n = where[v]
        for row in z["rows"][s:s + n]:
            e = int(row[0])
            if e not in eidx:
                continue
            i = eidx[e]
            if row[1] >= 0:
                S[i, j] = row[1]
            if row[2] < SENT:
                CR[i, j] = row[2]
            if row[3] <= 100:
                VHC[i, j] = row[3]
            if row[5] < SENT:
                VHM[i, j] = row[5] * 1e7          # 0.01 SOL -> lamports
    # credits after the validator-history gap: the vote account's own list (last 64 epochs)
    va = json.loads((raw / "credits" / "vote_accounts.json").read_text())
    CR4 = np.full((ne, nv), np.nan)
    for j, v in enumerate(votes):
        for x in (va.get(v) or {}).get("epochCredits") or []:
            e = int(x["epoch"])
            if e in eidx:
                CR4[eidx[e], j] = int(x["credits"]) - int(x["previousCredits"])
    # stake gaps: carried from the nearest epoch with a value (flagged)
    s_filled = np.zeros((ne, nv), bool)
    for j in range(nv):
        ok = np.isfinite(S[:, j])
        if ok.any() and not ok.all():
            S[~ok, j] = np.interp(epochs[~ok], epochs[ok], S[ok, j])
            s_filled[~ok, j] = True
    comm = np.where(np.isfinite(C), C, VHC) / 100
    # P_e: which credit series, and which form (per stake-credit or per credit / S), by the smaller spread
    pe = np.full(ne, np.nan)
    pe_form, pe_spread, pe_n = [""] * ne, np.full(ne, np.nan), np.zeros(ne, int)
    use_cr = np.where(np.isfinite(CR), CR, CR4)
    for i in range(ne):
        m = (comm[i] > 0) & np.isfinite(A[i]) & (A[i] > 0) & np.isfinite(use_cr[i]) & (use_cr[i] > 0) & (S[i] > 0)
        if m.sum() < 3:
            continue
        cands = {"per stake-credit": A[i, m] / (comm[i, m] * S[i, m] * use_cr[i, m]),
                 "per credit (credits scale with stake)": A[i, m] / (comm[i, m] * use_cr[i, m])}
        spreads = {k: (np.percentile(x, 75) - np.percentile(x, 25)) / np.median(x) for k, x in cands.items()}
        best = min(spreads, key=spreads.get)
        pe[i], pe_form[i], pe_spread[i], pe_n[i] = np.median(cands[best]), best, spreads[best], m.sum()
    y_inf = np.full((ne, nv), np.nan)
    how = np.zeros((ne, nv), int)          # 1 exact (c > 0), 2 model (c = 0), 3 no reward (0), 0 unknown
    for i in range(ne):
        stake_scaled = pe_form[i].startswith("per credit")
        for j in range(nv):
            c = comm[i, j]
            if np.isfinite(A[i, j]) and c > 0 and S[i, j] > 0:
                y_inf[i, j] = A[i, j] / c * (1 - c) / S[i, j]
                how[i, j] = 1
            elif c == 0 and np.isfinite(pe[i]) and np.isfinite(use_cr[i, j]) and S[i, j] > 0:
                y_inf[i, j] = pe[i] * use_cr[i, j] / (S[i, j] if stake_scaled else 1.0)
                how[i, j] = 2
            elif np.isfinite(c) and c > 0 and not np.isfinite(A[i, j]):
                y_inf[i, j] = 0.0            # c > 0 and no commission paid: it earned nothing that epoch
                how[i, j] = 3
    # the model on the c > 0 validators too, against their exact figure (a check of P_e and the credits)
    scaled = np.array([f.startswith("per credit") for f in pe_form])[:, None]
    model = np.where(scaled, pe[:, None] * use_cr / S, pe[:, None] * use_cr) * (1 - comm)
    both = (how == 1) & np.isfinite(model) & (y_inf > 0)
    rel = (model[both] / y_inf[both] - 1)
    # MEV and priority fees from kobe
    y_mev = np.zeros((ne, nv))
    y_pf = np.zeros((ne, nv))
    kobe_mev = np.full((ne, nv), np.nan)
    pf_seen = []
    for j, v in enumerate(votes):
        f = raw / "mev" / f"{v}.json"
        d = json.loads(f.read_text()) if f.exists() else []
        if not isinstance(d, list):
            continue
        for x in d:
            e = int(x["epoch"])
            if e not in eidx:
                continue
            i = eidx[e]
            fee = 0.03 if times.get(e, 0) >= TIPROUTER else 0.0
            mr = x.get("mev_rewards") or 0
            kobe_mev[i, j] = mr
            mc = min(max((x.get("mev_commission_bps") or 0) / 1e4, 0), 1)
            y_mev[i, j] = mr * (1 - mc) * (1 - fee) / S[i, j] if S[i, j] > 0 else 0.0
            pr = x.get("priority_fee_rewards") or 0
            pc = x.get("priority_fee_commission_bps")
            pc = 1.0 if pc is None else min(max(pc / 1e4, 0), 1)
            if pr:
                pf_seen.append(pc)
            y_pf[i, j] = pr * (1 - pc) * (1 - 0.015) / S[i, j] if S[i, j] > 0 else 0.0
    both_m = np.isfinite(kobe_mev) & np.isfinite(VHM) & (kobe_mev > 1e8)
    mev_ratio = VHM[both_m] / kobe_mev[both_m]
    t_credit = np.array([times.get(int(e) + 1, np.nan) for e in epochs])
    out.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out / "native.npz", epochs=epochs, votes=np.array(votes), y_inf=y_inf, y_mev=y_mev,
                        y_pf=y_pf, how=how, stake=S, stake_filled=s_filled, comm=comm, t_credit=t_credit)
    # a small copy for the repo: each validator's total staker yield per epoch (empty = unknown)
    tot = np.where(np.isfinite(y_inf), y_inf, np.nan) + y_mev + y_pf
    with (HERE / "native_epochs.csv").open("w") as f:
        f.write("epoch,credited_utc," + ",".join(votes) + "\n")
        for i, e in enumerate(epochs):
            when = dt.datetime.fromtimestamp(t_credit[i], dt.timezone.utc).strftime("%Y-%m-%d %H:%M") \
                if np.isfinite(t_credit[i]) else ""
            f.write(f"{e},{when}," + ",".join("" if not np.isfinite(x) else f"{x:.3e}" for x in tot[i]) + "\n")
    info = {
        "epochs": [int(epochs[0]), int(epochs[-1])],
        "epoch_start_utc": {str(e): dt.datetime.fromtimestamp(times[int(e)], dt.timezone.utc).isoformat()
                            for e in (epochs[0], epochs[-1]) if int(e) in times},
        "inflation_how_counts": {"exact (c > 0)": int((how == 1).sum()), "model (c = 0)": int((how == 2).sum()),
                                 "no reward (0)": int((how == 3).sum()), "unknown": int((how == 0).sum())},
        "stake_filled_from_neighbours": int(s_filled.sum()),
        "P_e_form_counts": {k: pe_form.count(k) for k in set(pe_form)},
        "P_e_spread_iqr_over_median": {"median": float(np.nanmedian(pe_spread)),
                                       "p90": float(np.nanpercentile(pe_spread, 90))},
        "P_e_validators_used_median": float(np.median(pe_n[pe_n > 0])) if (pe_n > 0).any() else 0,
        "model_vs_exact_on_c_gt_0": {"n": int(both.sum()), "median_rel": float(np.median(rel)) if len(rel) else None,
                                     "p10_p90_rel": [float(np.percentile(rel, 10)), float(np.percentile(rel, 90))]
                                     if len(rel) else None},
        "mev_vh_over_kobe": {"n": int(both_m.sum()), "median": float(np.median(mev_ratio)) if len(mev_ratio) else None,
                             "p10_p90": [float(np.percentile(mev_ratio, 10)), float(np.percentile(mev_ratio, 90))]
                             if len(mev_ratio) else None},
        "priority_fee_sharing": {"validator_epochs_with_rewards": len(pf_seen),
                                 "share_with_commission_100pct": float(np.mean(np.array(pf_seen) >= 1))
                                 if pf_seen else None},
    }
    (out / "native_build.json").write_text(json.dumps(info, indent=1))
    print(json.dumps(info, indent=1))


if __name__ == "__main__":
    main()
