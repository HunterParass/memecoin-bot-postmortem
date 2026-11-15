"""The simulator against `ret` (today's hybrid, as the paper system's replay scored it) on discovery: the mean gap,
the share within 5 points, by kind of trade. Also the same sale priced from the replay's own tick entry (the median
curve price within a second of entry_ts + 2 s), which is how `ret` was priced, to tell fills from entries."""

from __future__ import annotations

import statistics
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import exitsim as xs  # noqa: E402
import qlab as lab  # noqa: E402


def tick_entry(coin):
    """The tick replay's entry: the median of each second's last curve price within a second of entry_ts + 2."""
    cts, cpx = coin["cts"], coin["cpx"]
    t = coin["entry_ts"] + 2.0
    sec = np.floor(cts)
    m = (sec >= t - 1) & (sec <= t + 1)
    if m.any():
        last = {}
        for s, p in zip(sec[m], cpx[m]):
            last[s] = p
        return statistics.median(last.values())
    return xs.px_at(cts, cpx, t)


def main():
    days = lab.days()
    coins = xs.load(lab, days)
    cost = lab.costs()
    base = xs.P()
    rows = {r["mint"]: r for r in xs.run(lab, coins, base, cost)}
    gaps, gaps_t, kinds = [], [], {}
    for c in coins:
        r = rows.get(c["mint"])
        if r is None or c["ret"] is None:
            kinds.setdefault("unpriced", []).append(c["mint"])
            continue
        gap = r["ret"] - c["ret"]
        te = tick_entry(c)
        rt = (1 + r["ret"] / 100 + cost["fixed_pct"] / 100) * c["entry_px"] / te - 1 - cost["fixed_pct"] / 100 if te \
            else None
        gt = rt * 100 - c["ret"] if rt is not None else None
        long = c["base_exit_ts"] is not None and c["base_exit_ts"] - c["seen_ts"] > 3600
        k = ("never-grad" if c["g"] is None or "time stop" in r["why"] else
             ("grad, slow (>1 h: candle-scored)" if long else "grad"))
        kinds.setdefault(k, []).append((gap, gt, c["mint"], r["why"], c["reason"]))
        gaps.append(gap)
        if gt is not None:
            gaps_t.append(gt)
    print(f"coins {len(coins)}, simulated {len(rows)}")

    def line(name, g):
        g = [x for x in g if x is not None]
        if not g:
            return f"{name}: none"
        return (f"{name}: n {len(g)}, mean gap {statistics.mean(g):+.2f}, median {statistics.median(g):+.2f}, "
                f"within 5 points {sum(abs(x) <= 5 for x in g) / len(g):.1%}, within 1 {sum(abs(x) <= 1 for x in g) / len(g):.1%}")
    print(line("all, entry_px", gaps))
    print(line("all, tick entry", gaps_t))
    for k, v in sorted(kinds.items()):
        if k == "unpriced":
            print("unpriced", len(v))
            continue
        print(line(f"  {k}, entry_px", [x[0] for x in v]))
        print(line(f"  {k}, tick entry", [x[1] for x in v]))
    bad = sorted((x for k, v in kinds.items() if k != "unpriced" for x in v), key=lambda x: -abs(x[0]))[:15]
    for b in bad:
        print("  worst", round(b[0], 1), None if b[1] is None else round(b[1], 1), b[2][:8], b[3], "|", b[4])
    print("sim  :", lab.report("sim hybrid", list(rows.values()), 1))
    print("base :", lab.report("baseline", lab.baseline(), 1))


if __name__ == "__main__":
    main()
