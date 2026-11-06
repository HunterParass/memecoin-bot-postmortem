"""Do retail-attention proxies at the buy separate BOOST's jackpots? An exploratory screen on F, and the power of a
forward test (Nov 6; research/RETAIL_BEHAVIOUR_NOV06.md, section 4).

EXPLORATORY, on F only: research/shadow_oct16.csv (triggers Oct 2-16, already read). Nothing on or after
2026-10-17 00:00 UTC is read; the loader refuses the file if it holds any such row. Same population as
research/tail_study.py: the rule's closed daytime buys (hour >= 6 UTC) on F's whole days Oct 2-14, re-costed to the
audited costs, the fixed 300 s sale. A jackpot is +100% or more (TAILS_OCT26.md).

The question comes from the retail-behaviour literature: a coin pays a jackpot only if new buyers keep arriving after
graduation, beyond the buyback; attention effects last minutes, so the audience that matters is the one already on the
curve at the buy. Proxies the bot records at the buy (no outcome, nothing after the buy): the socials and livestream
flags, a crude copycat flag (the symbol seen among triggers in the 24 h before), the curve tape's breadth and buy size,
the climb's buyers and average buy, and the late crowd (crowd_buyers: distinct buyers in the 180 s before the buy;
farm_share: the share of that volume from wallets seen buying late on 3+ other coins, the BOOST farmers). Each split
at its median on F (binary flags at 0.5); permutation p (4,000 shuffles, seed 6) for the jackpot-rate gap; BH q over
the 19 features. Then one score, chosen AFTER the screen: how many of tape_buyers > 140, crowd_buyers > 52 and
farm_share <= 3.67 (F's medians) hold.

  python research/retail_crowd_screen.py            # the screen (~1 minute)
  python research/retail_crowd_screen.py --power    # also simulates a forward test's power (~5 minutes)

RESULTS (Nov 6): 957 buys, 75 jackpots (7.8%), mean +4.6% a buy.
  Promotion flags: Telegram link 0 jackpots in 29 buys (mean -26.5%), livestream 0 in 13 (-22.7%), a website
  6.8% vs 10.4%, an X link 7.4% vs 13.1%; none significant alone (p 0.08-0.42). Copycat flag: nothing (p 0.59).
  The crowd, strongest first: crowd_buyers above the median +7.0 points of jackpot rate (p 0.006, q 0.078),
  farm_share above it -6.8 (p 0.010, q 0.078), climb_avg_buy above it -6.1 (p 0.012, q 0.078), tape_buyers +4.4
  (p 0.018, q 0.084); each the same way in Oct 2-8 and Oct 9-14 (tape_buyers mostly in the second). The tape's
  average buy, volume, flipper share, age, distance below the high, the climb's speed: nothing (p 0.22-0.64).
  The score (486 buys with all three recorded): 0 / 1 / 2 / 3 of 3 -> jackpots 2.5% / 5.8% / 9.3% / 15.0% (n 119 /
  137 / 97 / 133), mean -5.4 / -10.3 / +20.6 / +32.1% a buy; rising in both halves (Oct 2-8 5.9 / 8.5 / 9.3 / 15.6%,
  Oct 9-14 1.2 / 3.8 / 9.3 / 14.5%). 3 of 3 minus 0 of 3: +12.5 points [90% +7.2, +18.5]. It is not the graduation
  share (84 / 79 / 91 / 87% graduated): among graduates 3.0 / 7.4 / 10.2 / 17.2% jackpots, a graduate's mean +8.4% /
  +8.9% / +31.4% / +50.4%. The top two groups hold 29 of the 40 jackpots in 230 of the 486 buys (TAILS' bar for a
  half-skip is ~89%); skipping 0 of 3 would have made +10.0% a buy instead of +8.7% (37 of 40 jackpots kept).
  The late crowd (crowd_buyers, farm_share) was recorded on 495 of the 957 buys, all three on 486 (7 of 28 on Oct 2,
  ~40-70% a day later); the jackpot rate where the score is missing is 7.4%. The five crowd/tape numbers are mostly
  one dimension (Spearman |r| 0.30-0.82), though the tape's average buy alone shows nothing.
  Caveats: F was read before, and screened before for never-graduates (T and M were chosen on it); the three were
  picked from 19 after looking and cut at F's medians; similar crowd measures flipped between the summer history and
  October before (#180, #203); so this is a lead, nothing more.
POWER (--power; 4,000 runs a cell; the score's group shares and F's rates, shrunk toward the pooled 8.2%): a one-sided
  trend test (p < 0.05) AND the 3-of-3 minus 0-of-3 jackpot gap's 90% bootstrap interval above 0. No effect: passes
  3.2-3.6% of the time at any size. Half of F's effect: 47% at 400 buys with all three recorded, 72% at 800, 87% at
  1,200, 94% at 1,600. F's full effect: 96% at 400.
"""

from __future__ import annotations

import argparse
import csv
import math
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from memebot.config import Config  # noqa: E402
from memebot.risk.costs import CostModel  # noqa: E402
from memebot.strategy.boost import ShadowBook  # noqa: E402

EXPORT = ROOT / "research/shadow_oct16.csv"
F_START, F_END = "2026-10-02", "2026-10-17"          # nothing on or after F_END is ever read
WHOLE_DAYS = {f"2026-10-{d:02d}" for d in range(2, 15)}
SPLIT = "2026-10-09"                                   # the two halves: Oct 2-8 and Oct 9-14
JACKPOT = 100.0
SEED, SHUFFLES = 6, 4000
# the score's cuts: F's medians, as found by the screen (a proposal would freeze these)
CROWD_CUTS = {"tape_buyers": (">", 140.0), "crowd_buyers": (">", 52.0), "farm_share": ("<=", 3.67)}
FLAGS = ("live", "telegram", "website", "twitter", "holder_reward")
NUMBERS = ("tape_buyers_5m", "tape_buyers", "tape_avg_buy_sol", "tape_vol_5m_sol", "tape_buy_count_share_5m",
           "tape_flipper_share", "climb_s", "climb_buyers", "climb_avg_buy", "age_min", "below_peak_pct",
           "farm_share", "crowd_buyers")


def num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(v) else v


def ts_of(s: str) -> float:
    return datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp()


def flag(x: str):
    return 1.0 if x == "True" else 0.0 if x == "False" else None


def load() -> list[dict]:
    """F's daytime rule buys on its whole days at the audited costs, with the proxies known at the buy."""
    cfg = Config()
    book = ShadowBook(cfg.strategies.boost, None, costs=CostModel(cfg.execution))
    real, c0 = book.realistic_costs, book.costs
    rows = []
    with EXPORT.open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["time_utc"] >= F_END:
                raise SystemExit(f"a trigger on or after {F_END} in {EXPORT.name}: this study reads F only")
            if r["time_utc"] >= F_START:
                rows.append(r)
    seen = defaultdict(list)                  # symbol -> trigger times, for the copycat flag
    for r in rows:
        seen[r["symbol"].strip().lower()].append(ts_of(r["time_utc"]))
    out = []
    for r in rows:
        if r.get("bought_by_rule") != "True" or r.get("closed") != "True" or num(r["ret_pct"]) is None:
            continue
        bt = r.get("buy_time_utc") or r["time_utc"]
        if bt[:10] not in WHOLE_DAYS or int(bt[11:13]) < 6:
            continue
        grad = r["graduated"] == "True"
        t0 = ts_of(r["time_utc"])
        f = {k: flag(r[k]) for k in FLAGS}
        f["symbol_seen_24h"] = 1.0 if any(0 < t0 - t <= 86400 for t in seen[r["symbol"].strip().lower()]) else 0.0
        f.update({k: num(r[k]) for k in NUMBERS})
        out.append({"day": bt, "ret": real.renet(c0, num(r["ret_pct"]), grad), "grad": grad, "f": f})
    return out


def bh(ps: list[float]) -> list[float]:
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    q, prev = [0.0] * len(ps), 1.0
    for rank in range(len(ps), 0, -1):
        i = order[rank - 1]
        prev = min(prev, ps[i] * len(ps) / rank)
        q[i] = prev
    return q


def screen(buys: list[dict], rng) -> None:
    ret = np.array([b["ret"] for b in buys])
    jack = ret >= JACKPOT
    first = np.array([b["day"] < SPLIT for b in buys])
    print(f"F, daytime rule buys Oct 2-14: {len(buys)}, jackpots {jack.sum()} ({jack.mean():.1%}), "
          f"mean {ret.mean():+.1f}% a buy (Oct 2-8: {first.sum()}, Oct 9-14: {(~first).sum()})\n")
    names = list(buys[0]["f"])
    res = []
    for name in names:
        v = np.array([np.nan if b["f"][name] is None else b["f"][name] for b in buys], dtype=float)
        ok = ~np.isnan(v)
        cut = 0.5 if len(np.unique(v[ok])) <= 2 else float(np.median(v[ok]))
        hi, lo = ok & (v > cut), ok & ~(v > cut)
        halves = []
        for h in (first, ~first):
            halves.append((jack[hi & h].mean() if (hi & h).any() else math.nan, int((hi & h).sum()),
                           jack[lo & h].mean() if (lo & h).any() else math.nan, int((lo & h).sum())))
        j, s0 = jack[ok].astype(float), hi[ok]
        obs = j[s0].mean() - j[~s0].mean()
        perm = np.empty(SHUFFLES)
        for k in range(SHUFFLES):
            s = rng.permutation(s0)
            perm[k] = j[s].mean() - j[~s].mean()
        p = (np.sum(np.abs(perm) >= abs(obs)) + 1) / (SHUFFLES + 1)
        res.append((name, cut, obs, p, halves, ret[hi].mean(), ret[lo].mean(), int((~ok).sum())))
    qs = bh([r[3] for r in res])
    print("feature (above the cut vs at or below), jackpot rate Oct 2-8 | Oct 9-14, gap, permutation p, BH q, "
          "mean a buy above / below")
    for (name, cut, obs, p, halves, mh, ml, miss), q in sorted(zip(res, qs), key=lambda x: x[0][3]):
        h = " | ".join(f"{a:5.1%} n{na} vs {b:5.1%} n{nb}" for a, na, b, nb in halves)
        print(f"  {name:24s} >{cut:<7.3g} {h}  gap {obs * 100:+5.1f}  p {p:.3f}  q {q:.3f}  "
              f"{mh:+6.1f} / {ml:+6.1f}%  (missing {miss})")


def crowd_score(f: dict) -> int | None:
    """How many of the three crowd conditions hold; None unless all three were recorded."""
    n = 0
    for k, (op, cut) in CROWD_CUTS.items():
        v = f[k]
        if v is None:
            return None
        n += (v > cut) if op == ">" else (v <= cut)
    return n


def score_table(buys: list[dict], rng) -> None:
    sc = [crowd_score(b["f"]) for b in buys]
    keep = [i for i, s in enumerate(sc) if s is not None]
    score = np.array([sc[i] for i in keep])
    ret = np.array([buys[i]["ret"] for i in keep])
    grad = np.array([buys[i]["grad"] for i in keep])
    first = np.array([buys[i]["day"] < SPLIT for i in keep])
    jack = ret >= JACKPOT
    print(f"\nthe crowd score ({len(keep)} buys with all three recorded): "
          + ", ".join(f"{k} {op} {c:g}" for k, (op, c) in CROWD_CUTS.items()))
    for k in range(4):
        m = score == k
        g = m & grad
        h1, h2 = m & first, m & ~first
        print(f"  {k} of 3: jackpots {jack[m].mean():5.1%} n {m.sum():3d}, mean {ret[m].mean():+6.1f}% | "
              f"Oct 2-8 {jack[h1].mean():5.1%} n {h1.sum():3d}, Oct 9-14 {jack[h2].mean():5.1%} "
              f"n {h2.sum():3d} | graduated {g.sum() / m.sum():5.1%}, jackpots among graduates "
              f"{jack[g].mean():5.1%}, a graduate's mean {ret[g].mean():+6.1f}%")
    it, ib = np.flatnonzero(score == 3), np.flatnonzero(score == 0)
    gaps = [jack[rng.choice(it, it.size)].mean() - jack[rng.choice(ib, ib.size)].mean() for _ in range(SHUFFLES)]
    lo, hi = np.percentile(gaps, [5, 95])
    print(f"  3 of 3 minus 0 of 3: {jack[score == 3].mean() - jack[score == 0].mean():+.3f} [90% {lo:+.3f}, {hi:+.3f}]")
    print(f"  top two groups: {jack[score >= 2].sum()} of {jack.sum()} jackpots in {(score >= 2).sum()} of "
          f"{len(score)} buys; skipping 0 of 3: {np.where(score > 0, ret, 0.0).mean():+.2f}% a buy vs "
          f"{ret.mean():+.2f}% (jackpots kept {jack[score > 0].sum()} of {jack.sum()})")
    have = Counter(buys[i]["day"][:10] for i in keep)
    alls = Counter(b["day"][:10] for b in buys)
    missing = np.array([s is None for s in sc])
    all_jack = np.array([b["ret"] >= JACKPOT for b in buys])
    print("  recorded by day: " + ", ".join(f"{d[5:]} {have[d]}/{alls[d]}" for d in sorted(alls))
          + f"; jackpot rate where missing {all_jack[missing].mean():.1%}")
    cols = ["tape_buyers", "crowd_buyers", "farm_share", "climb_avg_buy", "tape_avg_buy_sol"]
    m = np.array([[b["f"][c] for c in cols] for b in buys if all(b["f"][c] is not None for c in cols)], dtype=float)
    r = np.corrcoef(np.array([np.argsort(np.argsort(m[:, i])) for i in range(len(cols))], dtype=float))
    print(f"  Spearman ({len(m)} buys): " + "; ".join(f"{cols[i]}~{cols[j]} {r[i, j]:+.2f}"
                                                   for i in range(len(cols)) for j in range(i + 1, len(cols))))


def trend_z(score: np.ndarray, jack: np.ndarray) -> float:
    """Cochran-Armitage trend statistic: higher score, more jackpots."""
    p = jack.mean()
    if p in (0.0, 1.0):
        return 0.0
    t = score - score.mean()
    return float((t * jack).sum() / math.sqrt(p * (1 - p) * (t ** 2).sum()))


def power(buys: list[dict], rng, sims: int = SHUFFLES) -> None:
    sc = np.array([s for s in (crowd_score(b["f"]) for b in buys) if s is not None])
    jk = np.array([b["ret"] >= JACKPOT for b in buys if crowd_score(b["f"]) is not None], dtype=float)
    share = np.array([(sc == k).mean() for k in range(4)])
    rates = np.array([jk[sc == k].mean() for k in range(4)])
    pooled = float((share * rates).sum())
    print(f"\npower of a forward test (trend z > 1.645 AND the 3-vs-0 gap's 90% bootstrap interval above 0); "
          f"shares {np.round(share, 3)}, F's rates {np.round(rates, 3)}, pooled {pooled:.3f}")
    for shrink, label in ((0.0, "no effect"), (0.5, "half of F's"), (1.0, "F's full")):
        r = pooled + shrink * (rates - pooled)
        for n in (400, 800, 1200, 1600):
            ok = 0
            for _ in range(sims):
                s = rng.choice(4, n, p=share)
                j = (rng.random(n) < r[s]).astype(float)
                if trend_z(s, j) <= 1.645:
                    continue
                top, bot = j[s == 3], j[s == 0]
                if top.size and bot.size:
                    g = [rng.choice(top, top.size).mean() - rng.choice(bot, bot.size).mean() for _ in range(200)]
                    ok += np.percentile(g, 5) > 0
            print(f"  {label:12s} {n:5d} buys: passes {ok / sims:6.1%}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--power", action="store_true", help="also simulate a forward test's power (~5 minutes)")
    args = ap.parse_args()
    rng = np.random.default_rng(SEED)
    buys = load()
    screen(buys, rng)
    score_table(buys, rng)
    if args.power:
        power(buys, rng)


if __name__ == "__main__":
    main()
