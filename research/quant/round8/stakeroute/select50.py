"""Fix the 50 validators (PLAN.md section 3): the 50 largest by activated stake at the epoch containing
Dec 1 2024 00:00 UTC, from the validator-history accounts (stake only: no reward, credit or MEV field is read).
Writes the list into frozen.json.

  python -I research/quant/round8/stakeroute/select50.py --raw <scratch>/r8stakeroute/hist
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
T_SPLIT = int(dt.datetime(2024, 12, 1, tzinfo=dt.timezone.utc).timestamp())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    a = ap.parse_args()
    raw = Path(a.raw)
    times = epoch_times(raw / "times" / "epoch_times.json")
    e0 = max(e for e, t in times.items() if t <= T_SPLIT)
    z = np.load(raw / "vh" / "vh.npz")
    votes, lens, rows = z["votes"], z["lens"], z["rows"]
    starts = np.concatenate([[0], np.cumsum(lens)[:-1]])
    stake = {}
    for v, s, n in zip(votes, starts, lens):
        r = rows[s:s + n]
        hit = r[r[:, 0] == e0]
        if len(hit) and hit[0, 1] >= 0:
            stake[str(v)] = int(hit[0, 1])
    top = sorted(stake, key=lambda v: -stake[v])[:50]
    f = HERE / "frozen.json"
    fz = json.loads(f.read_text()) if f.exists() else {}
    fz["validators"] = {"rule": "the 50 largest by activated stake at epoch e0 (contains Dec 1 2024 00:00 UTC), "
                                "from Jito's validator-history accounts", "e0": e0,
                        "e0_start_utc": dt.datetime.fromtimestamp(times[e0], dt.timezone.utc).isoformat(),
                        "accounts_with_e0_entry": len(stake), "votes": top,
                        "stake_sol_at_e0": [round(stake[v] / 1e9) for v in top]}
    f.write_text(json.dumps(fz, indent=1))
    print(f"e0 = {e0}; {len(stake)} validators have an entry; 50th largest: {stake[top[-1]] / 1e9:,.0f} SOL; "
          f"largest: {stake[top[0]] / 1e9:,.0f} SOL")


if __name__ == "__main__":
    main()
