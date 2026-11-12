"""Stock-market strategy families, adapted to the BOOST rule's buys and tested walk-forward on F (Nov 12; the owner
asked: the TikTok strategies "Session open momentum", "3x Speed", "3x Drop", and SSRN's catalogue of anomalies).

Each family becomes a yes/no condition at the buy (only what was known then). Its "keep" side is chosen on TRAIN
(Sept 25 - Oct 8), then scored once on TEST (Oct 9-16): the kept buys' mean minus all buys' mean, in points a buy at
the audited costs, with a one-sided p from 4,000 re-draws of the kept labels within each UTC day (seed 12). With 10
families, a family "holds" only at p < 0.005 (Bonferroni) and a positive test gap. F only (research/shadow_oct16.csv,
already read; research/jackpot_predictor_study.load refuses anything after Oct 16). The bot's own look's buys.

  python research/strategy_families_nov12.py
"""

from __future__ import annotations

import statistics
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))
import jackpot_predictor_study as jp  # noqa: E402

TRAIN, TEST = ("2026-09-25", "2026-10-09"), ("2026-10-09", "2026-10-17")
PERMS, SEED, ALPHA = 4000, 12, 0.05
LAG_S = 6 * 3600     # a buy's result is known within 6 h (the longest hold): only buys this old count as "known"


def ts(b) -> float:
    return datetime.strptime(b.t, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp()


def hour(b) -> float:
    d = datetime.strptime(b.t, "%Y-%m-%d %H:%M:%S")
    return d.hour + d.minute / 60


def thirds(buys, k):
    xs = sorted(b.f[k] for b in buys if b.f.get(k) is not None)
    return xs[len(xs) // 3], xs[2 * len(xs) // 3] if xs else (None, None)


def families(buys: list) -> dict:
    """name -> (what it is, condition(b) -> True / False / None). Cuts from TRAIN only."""
    train = [b for b in buys if TRAIN[0] <= b.t < TRAIN[1]]
    _, vol_hi = thirds(train, "tape_vol_5m_sol")
    _, big_hi = thirds(train, "tape_big_buy_5m_sol")
    _, drop_hi = thirds(train, "below_peak_pct")
    order = sorted(buys, key=ts)
    stamps = [ts(b) for b in order]
    by_day: dict = defaultdict(list)
    for b in order:
        by_day[b.day].append(b)

    def streak(b, n=3):
        """The n latest buys whose results were known (triggered LAG_S before) all lost: True; any won: False."""
        t = ts(b)
        known = [x for x, s in zip(order, stamps) if s <= t - LAG_S][-n:]
        return None if len(known) < n else all(x.ret < 0 for x in known)

    def morning(b):
        """Afternoon buys (from 16:00 UTC): did that day's buys triggered before 10:00 UTC average above 0?"""
        if hour(b) < 16:
            return None
        early = [x.ret for x in by_day[b.day] if hour(x) < 10]
        return None if len(early) < 5 else statistics.mean(early) > 0

    def yesterday(b):
        prev = datetime.strptime(b.day, "%Y-%m-%d").timestamp() - 86400
        rows = by_day.get(datetime.fromtimestamp(prev, tz=timezone.utc).strftime("%Y-%m-%d")) or []
        return None if len(rows) < 10 else statistics.mean(x.ret for x in rows) > 0

    def f(k, op, cut):
        return lambda b: None if b.f.get(k) is None or cut is None else op(b.f[k], cut)

    return {
        "session open": ("trigger in the US cash session's first hour (13:30-14:30 UTC in F's EDT weeks)",
                         lambda b: 13.5 <= hour(b) < 14.5),
        "US session": ("trigger while the US stock market is open (13:30-20:00 UTC)", lambda b: 13.5 <= hour(b) < 20),
        "3x speed": ("the last minute's volume at least 3x the 5-minute pace (tape_vol_1m_over_5m >= 0.6)",
                     f("tape_vol_1m_over_5m", lambda x, c: x >= c, 0.6)),
        "3x drop": ("far under its peak (below_peak_pct in TRAIN's top third)",
                    f("below_peak_pct", lambda x, c: x >= c, drop_hi)),
        "3 losses in a row": ("the bot's 3 latest buys with known results all lost", streak),
        "intraday momentum": ("afternoon buy on a day whose morning buys averaged above 0 (Gao et al. 2018)", morning),
        "time-series momentum": ("yesterday's buys averaged above 0", yesterday),
        "weekend": ("Saturday or Sunday (UTC)",
                    lambda b: datetime.strptime(b.day, "%Y-%m-%d").weekday() >= 5),
        "volume": ("5-minute volume in TRAIN's top third", f("tape_vol_5m_sol", lambda x, c: x >= c, vol_hi)),
        "lottery (MAX)": ("the biggest single buy in 5 minutes in TRAIN's top third (Bali et al.'s MAX effect)",
                          f("tape_big_buy_5m_sol", lambda x, c: x >= c, big_hi)),
    }


def side_gap(buys, cond):
    on = [b.ret for b in buys if cond(b) is True]
    off = [b.ret for b in buys if cond(b) is False]
    if len(on) < 15 or len(off) < 15:
        return None, len(on), len(off)
    return statistics.mean(on) - statistics.mean(off), len(on), len(off)


def test_gap(buys, keep_fn, rng):
    """Kept minus all on TEST and its within-day permutation p (a buy the condition can't judge is kept)."""
    ret = np.array([b.ret for b in buys])
    kept = np.array([keep_fn(b) for b in buys])
    days = np.array([b.day for b in buys])
    d = float(ret[kept].mean() - ret.mean())
    groups = [np.flatnonzero(days == x) for x in np.unique(days)]
    day_level = all(len(set(kept[g])) == 1 for g in groups)   # weekend, yesterday: the same answer all day
    hits = 0
    for _ in range(PERMS):
        k = np.zeros(len(ret), dtype=bool)
        if day_level:   # re-draw which days are kept (as many as the rule kept), whole days at a time
            n_days = sum(bool(kept[g][0]) for g in groups)
            for i in rng.choice(len(groups), n_days, replace=False):
                k[groups[i]] = True
        else:
            for g in groups:
                n = int(kept[g].sum())
                if n:
                    k[rng.choice(g, n, replace=False)] = True
        hits += (float(ret[k].mean() - ret.mean()) if k.any() else 0.0) >= d - 1e-9
    return d, (hits + 1) / (PERMS + 1), int(kept.sum())


def main() -> None:
    buys = [b for b in jp.load() if b.look]
    train = [b for b in buys if TRAIN[0] <= b.t < TRAIN[1]]
    test = [b for b in buys if TEST[0] <= b.t < TEST[1]]
    fams = families(buys)
    rng = np.random.default_rng(SEED)
    cut = ALPHA / len(fams)
    print(f"F, the bot's look's buys: TRAIN {len(train)} (mean {statistics.mean(b.ret for b in train):+.1f}% a buy), "
          f"TEST {len(test)} (mean {statistics.mean(b.ret for b in test):+.1f}%); a family holds at p < {cut:.3f}")
    held = 0
    for name, (what, cond) in fams.items():
        g, n_on, n_off = side_gap(train, cond)
        if g is None:
            print(f"- {name}: too few buys on one side in TRAIN ({n_on} / {n_off}): not tested. {what}")
            continue
        keep_on = g > 0

        def keep(b, cond=cond, keep_on=keep_on):
            c = cond(b)
            return True if c is None else (c if keep_on else not c)

        d, p, n_kept = test_gap(test, keep, rng)
        ok = p < cut and d > 0
        held += ok
        print(f"- {name}: TRAIN says keep the {'yes' if keep_on else 'no'} side ({g:+.1f} points a buy, {n_on} yes / "
              f"{n_off} no); TEST kept {n_kept} of {len(test)}: kept minus all {d:+.2f} points a buy, p {p:.3f}"
              f"{'  HOLDS' if ok else ''}. {what}")
    print(f"{held} of {len(fams)} families hold out of sample")
    # the detail of the volume family (it held): where the skipped buys' loss comes from, and other cuts (descriptive)
    _, vol_hi = thirds(train, "tape_vol_5m_sol")
    for part, rows in (("TRAIN", train), ("TEST", test)):
        hi = [b for b in rows if (b.f.get("tape_vol_5m_sol") or -1) >= vol_hi]
        lo = [b for b in rows if b.f.get("tape_vol_5m_sol") is not None and b.f["tape_vol_5m_sol"] < vol_hi]
        for lab, xs in (("top third (skipped)", hi), ("the rest (kept)", lo)):
            print(f"  {part} {lab}: {len(xs)} buys, mean {statistics.mean(b.ret for b in xs):+.1f}%, graduated "
                  f"{sum(b.grad for b in xs) / len(xs):.0%}, jackpots {sum(b.jack for b in xs) / len(xs):.1%}, median "
                  f"{statistics.median(b.ret for b in xs):+.1f}%")
    print(f"  the cut: tape_vol_5m_sol >= {vol_hi:.2f} SOL (TRAIN's top third)")


if __name__ == "__main__":
    main()
