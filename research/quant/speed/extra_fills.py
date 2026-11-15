"""Which trades a faster buy adds, and what they do (the check behind FEASIBILITY.md B5; discovery only, through qlab
and strat-pool's code). Not a variant: nothing is chosen from it.

For strat-pool's tp1.7 daytime finalist with the pool sales at the lab's 2 s, it compares the buy at L = 0.5 s with
1 s, and 1 s with 2 s. It reports the extra fills the faster buy gets and the fills both get, as seen at the faster L:
mean and median net return, median fill (x the graduation price), share graduated, median hold.
Usage: /home/user/ClaudeBot/.venv/bin/python research/quant/speed/extra_fills.py <strat-pool cache dir>
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import latency_stress as ls  # noqa: E402

ps, qlab = ls.ps, ls.qlab


def stats(ts: list[dict]) -> str:
    r = np.array([t["ret"] for t in ts])
    x = np.array([t["x_in"] for t in ts])
    g = np.array([bool(t["grad"]) for t in ts])
    hold = np.array([t["exit_ts"] - t["entry_ts"] for t in ts])
    return (f"n={len(ts)} mean ret {r.mean():+.2f}% median {np.median(r):+.2f}% fill x median {np.median(x):.3f} "
            f"graduated {g.mean():.1%} hold median {np.median(hold):.0f}s")


def main() -> None:
    ps.CACHE = Path(sys.argv[1])
    mk = ls.RULES["late-curve-99 stop20 tp1.7 day"]
    res: dict[float, dict] = {0.5: {}, 1.0: {}, 2.0: {}}
    for day in qlab.days("discovery"):
        coins = ps.load_day(day, qlab)
        for lag in res:
            ls.set_lag(lag, 2.0)
            for t in mk()(coins):
                res[lag][(t["mint"], t["day"])] = t
        ls.set_lag(2.0)
    for a, b in ((0.5, 1.0), (1.0, 2.0)):
        extra = [res[a][k] for k in res[a] if k not in res[b]]
        both = [res[a][k] for k in res[a] if k in res[b]]
        print(f"buy L={a} vs {b}: extra fills {stats(extra)}")
        print(f"   common fills (at L={a}) {stats(both)}")
        print(f"   the same common fills (at L={b}) {stats([res[b][k] for k in res[a] if k in res[b]])}")


if __name__ == "__main__":
    main()
