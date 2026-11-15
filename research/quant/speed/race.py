"""The race at the end of the curve (speed's mechanism read; discovery days only, through qlab).

For every coin the scanner sees (strat-pool's universe: seen at 60%+, standard curve; poolsim.scanner_universe),
take the first curve trade at 99-101% of the graduation price within the bot's 2 h wait (strat-pool's buy signal)
and ask: how long does the curve stay open after it? Measured in slots (the data's timestamps are whole seconds;
slots are exact), and in seconds at each day's own slot length (fitted from the day's slot/second pairs: Solana's
slots were ~0.4 s until Aug 22 and ~0.35 s after, research/PUMP_CHANGES_NOV15.md).

Output: the share of 99% signals whose curve is still open L seconds after the signal trade, for L from 0.25 to 5 s,
i.e. the most a buy L seconds late could fill. No price or return is read: only slots, times and the trade order.

Usage: /home/user/ClaudeBot/.venv/bin/python research/quant/speed/race.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent / "strat-pool"))

import qlab  # noqa: E402
import poolsim as ps  # noqa: E402

G = qlab.G
WAIT_S = 7200.0
LAGS = (0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 4.0, 5.0, 10.0)


def day_slot_s(cur) -> float:
    """Seconds a slot on this day: the slope of block time on slot over the day's trades."""
    s = cur["slot"].to_numpy(dtype=float)
    t = cur["ts"].to_numpy(dtype=float)
    if len(s) < 100:
        return float("nan")
    return float(np.polyfit(s - s.min(), t - t.min(), 1)[0])


def main() -> None:
    rows = []
    c = qlab.con()
    for day in qlab.days("discovery"):
        uni = ps.scanner_universe(ps.day_rows(day, qlab))
        if uni.empty:
            continue
        cur = qlab.curve(day, list(uni["mint"].unique()), c=c)
        sps = day_slot_s(cur)
        by = {m: g for m, g in cur.groupby("mint", sort=False)}
        for r in uni.to_dict("records"):
            g = by.get(r["mint"])
            if g is None:
                continue
            t0 = float(r["seen_ts"])
            t1 = min(float(r["t60"]), t0) + WAIT_S
            seg = g[(g["ts"] >= t0) & (g["ts"] <= t1)]
            hit = seg[(seg["px"] >= 0.99 * G) & (seg["px"] <= 1.01 * G)]
            if hit.empty:
                continue
            h = hit.iloc[0]
            grad = r.get("g")
            done = grad is not None and not (isinstance(grad, float) and np.isnan(grad))
            if done:
                # the completing buy: the last curve trade at or before g
                fin = g[g["ts"] <= float(grad)].iloc[-1]
                same = int(fin["ord"]) == int(h["ord"])
                dslot = int(fin["slot"]) - int(h["slot"])
                n_between = int(((g["ord"] > h["ord"]) & (g["ord"] < fin["ord"])).sum())
            else:
                same, dslot, n_between = False, None, None
            rows.append({"day": day, "mint": r["mint"], "slot_s": sps, "done": bool(done), "same": bool(same),
                         "dslot": dslot, "dsec": None if dslot is None else dslot * sps,
                         "dts": None if not done else float(grad) - float(h["ts"]), "n_between": n_between,
                         "sol_in": float(h["sol"]) if bool(h["is_buy"]) else 0.0})
        print(day, f"slot {sps:.3f} s", len(rows), flush=True)
    c.close()
    out = HERE / "cache"
    out.mkdir(exist_ok=True)
    (out / "race.json").write_text(json.dumps(rows))
    summarize(rows)


def summarize(rows: list[dict]) -> None:
    n = len(rows)
    done = [r for r in rows if r["done"]]
    same = sum(r["same"] for r in done)
    print(f"\n{n} coins with a 99% signal on {len({r['day'] for r in rows})} days ({n / 29:.0f} a day); "
          f"{len(done)} graduated ({len(done) / n:.1%}); the signal trade was the completing buy on {same} "
          f"({same / n:.1%} of all signals)")
    ds = np.array([r["dsec"] for r in done])
    sl = np.array([r["dslot"] for r in done])
    print("open after the signal, graduates: slots p25/p50/p75/p90 "
          f"{np.percentile(sl, 25):.0f}/{np.percentile(sl, 50):.0f}/{np.percentile(sl, 75):.0f}/"
          f"{np.percentile(sl, 90):.0f}; seconds {np.percentile(ds, 25):.2f}/{np.percentile(ds, 50):.2f}/"
          f"{np.percentile(ds, 75):.2f}/{np.percentile(ds, 90):.2f}")
    print("\nshare of all signals whose curve is still open L s after the signal trade (a buy landing then could "
          "fill; never-graduates count as open):")
    for lag in LAGS:
        open_ = sum((not r["done"]) or (r["dsec"] is not None and r["dsec"] > lag) for r in rows)
        g_open = sum(r["done"] and r["dsec"] > lag for r in rows)
        print(f"  L = {lag:>5.2f} s: {open_ / n:.1%} open ({open_ / 29:.0f} a day); graduates still open "
              f"{g_open / max(1, len(done)):.1%} of graduates")
    # the period's slot length moved: same in slots at today's 0.215 s
    print("\nthe same in slots, read at today's 0.215 s a slot (what a faster chain does if traders' pace is "
          "per slot rather than per second):")
    for lag in LAGS:
        k = lag / 0.215
        open_ = sum((not r["done"]) or (r["dslot"] is not None and r["dslot"] > k) for r in rows)
        print(f"  L = {lag:>5.2f} s ({k:.1f} slots): {open_ / n:.1%} open")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "summary":
        summarize(json.loads((HERE / "cache" / "race.json").read_text()))
    else:
        main()
