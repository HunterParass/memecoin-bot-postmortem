"""Is there a jackpot predictor at the buy that survives out of sample? Walk-forward on the shadow book (Nov 8).

BOOST's money comes from ~1 buy in 13 that makes +100% or more (research/TAILS_OCT26.md). This study asks whether
anything the bot records AT THE BUY (nothing after it) tells those buys apart, chosen on one period and tested once
on a later one. The plain-English summary is research/JACKPOT_PREDICTOR_NOV08.md.

DATA (blinding): research/shadow_oct16.csv only (the home PC's export: triggers Sept 25 - Oct 16, already read).
Nothing on or after 2026-10-17 00:00 UTC is read; the loader refuses the file if it holds any such row. Rule buys
(bought_by_rule), closed, with a result; the fixed 300 s sale (ret_pct) re-netted to the AUDITED costs
(SideCosts.realistic, as research/tail_study.py). A jackpot is +100% or more after those costs. Day and night alike.
Periods, by the trigger's time:
  TRAIN  Sept 25 - Oct 1 (the shadow_oct2.csv part: 162 buys)    -> features, cuts, directions and the model
  TEST   Oct 2 - 16 (F)                                           -> one read, frozen
  H1 / H2  Oct 2-8 / Oct 9-14 (F's two halves)                    -> the same read in each half; and a second
           walk-forward that chooses on H1 and tests on H2 (more buys to choose on, one week to test)

FEATURES (all at or before the buy): the trigger's price fraction and the wait to the buy, the coin's age, how far
below its high, the curve tape before the trigger (distinct buyers, buyers in the last 5 min, trades, the average buy,
the biggest buy, volume in the last 1 / 5 min, net flow, selling share, flippers, the top 1 / 10 wallets' share,
trades a wallet, and ratios of these), the holders snapshot (creator, top 1, top 10, program), the creator's record
(launches, graduates, rugs seen), socials and flags (X, Telegram, website, livestream, NSFW, holder reward, replies),
the hour, a copycat flag (the symbol seen in the 24 h before), and, where recorded, the climb (buyers, average buy,
seconds, top buyer, bundle), the time held at the buy level, the insider watch, the graduation model's score.
CONTROL ONLY: the crowd score registered as test C (tape_buyers, crowd_buyers, farm_share; research/crowd_test.py).
It was chosen on F, so its F numbers are in sample; it is printed for comparison, never selected here.

METHOD
  1. Univariate screen, frozen on TRAIN: each feature split at its TRAIN median (flags at 0.5); the side with the
     higher TRAIN jackpot rate is the "good" side. Needs 40+ train buys with the value and 10+ a side.
  2. Out of sample: on TEST (and H1, H2) the good side's jackpot rate minus the bad side's, with a 90% / 95%
     bootstrap interval (buys resampled within each side), a one-sided permutation p in the TRAIN direction, and a
     Benjamini-Hochberg q over EVERY feature screened (the whole list, not the winners). A feature SURVIVES if it
     was picked on the choosing period (p < 0.10 there) AND its test interval is above 0 AND q < 0.10. Features
     strong later but not picked are listed apart: a walk-forward could not have chosen them.
  3. Models, frozen on TRAIN: (a) a sign count of the three features with the smallest TRAIN p; (b) an L2 logistic
     regression on the well-covered features (90%+ recorded in both periods), standardised, missing at the train
     median with an indicator. Out of sample: AUC for the jackpot with a bootstrap interval, a one-sided p from
     shuffling the jackpot labels WITHIN each day (jackpots cluster by day: a model that only picks busy days is
     worth nothing), the jackpot rate and the mean result a buy by predicted tercile, and the share of jackpots the
     predicted-better half keeps (TAILS' bar for skipping the worse half is ~89%).
  4. Walk-forward 2: the same screen and models chosen on H1 (Oct 2-8), read once on H2 (Oct 9-14).
  5. The tape's breadth by week at fixed cuts (test C's 140 buyers and the medians), to show whether the direction
     is stable; and how many features point the same way in TRAIN, H1 and H2 (chance: a quarter).
Deterministic (numpy default_rng(SEED)). About half a minute.

  python research/jackpot_predictor_study.py

RESULTS (Nov 8, seed 8; research/JACKPOT_PREDICTOR_NOV08.md has the tables): NO. 1,340 buys, 101 jackpots.
  TRAIN -> TEST: 0 of 33 features survive; TRAIN picked 8 at p < 0.10, 3 point the same way on TEST; the TRAIN
    logistic (in-sample AUC 0.85) reads 0.47 [0.42, 0.53] on TEST (within-day p 0.78), 0.42 on H2: backwards.
  H1 -> H2 and TRAIN+H1 -> H2: 0 survivors. Eight tape-breadth features are strong on H2 (q < 0.10) but were not
    picked on H1 (p 0.23-0.55 there). H1's logistic 0.63 [0.54, 0.72] on H2 (within-day p 0.008, better half keeps
    71% of the jackpots, +9.9% vs -10.6% a buy); TRAIN+H1's 0.59 [0.51, 0.68] (p 0.06).
  The flip: tape_buyers > 140 -> jackpots 6.7% vs 13.3% below in Sept 25 - Oct 1, 9.2 vs 7.1% in Oct 2-8, 10.7 vs
    2.7% in Oct 9-14. Test C's score (control): AUC 0.19 / 0.60 / 0.74 in the three weeks.
"""

from __future__ import annotations

import csv
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

EXPORT = ROOT / "research/shadow_oct16.csv"
F_END = "2026-10-17"                     # nothing on or after this is ever read
TRAIN = ("2026-09-25", "2026-10-02")
TEST = ("2026-10-02", "2026-10-17")
H1 = ("2026-10-02", "2026-10-09")
H2 = ("2026-10-09", "2026-10-15")
JACKPOT = 100.0
SEED, BOOT, SHUFFLES = 8, 4000, 4000
MIN_TRAIN, MIN_SIDE = 40, 10
PICK_P, Q_CUT, TOP_K = 0.10, 0.10, 3
MIN_COVER = 0.90                          # the model's features: recorded on 90%+ of the buys in both periods
CROWD_CUTS = {"tape_buyers": (">", 140.0), "crowd_buyers": (">", 52.0), "farm_share": ("<=", 3.67)}  # test C's
FLAGS = ("twitter", "telegram", "website", "live", "nsfw", "holder_reward", "copycat", "mayhem", "tape_complete")
RAW = ("frac", "minutes_to_buy", "age_min", "below_peak_pct", "replies", "hour",
       "tape_buyers", "tape_buyers_5m", "tape_n_trades", "tape_avg_buy_sol", "tape_big_buy_5m_sol",
       "tape_vol_1m_sol", "tape_vol_5m_sol", "tape_net_5m_sol", "tape_sell_share", "tape_flipper_share",
       "tape_top1_share", "tape_top10_share", "tape_churn_per_wallet", "tape_buy_count_share_5m",
       "holders_creator_pct", "holders_top1_pct", "holders_top10_pct", "holders_program_pct",
       "creator_launches_seen", "creator_graduated_seen", "creator_rugged_seen",
       "climb_buyers", "climb_avg_buy", "climb_s", "climb_top1_pct", "climb_bundle", "climb_sell_pct",
       "held_buy_level_s", "insider_watch_pct", "grad_p")
DERIVED = ("tape_vol_1m_over_5m", "tape_net_over_vol_5m", "tape_buyers_5m_share", "tape_trades_per_buyer",
           "tape_vol_5m_per_buyer", "creator_grad_rate", "age_per_tape_buyer")
CONTROL = ("crowd_buyers", "farm_share")   # test C's late crowd: loaded for the control line, never screened
NOT_SCREENED = ("mayhem", "tape_complete") + CONTROL
BREADTH = (("tape_buyers", 140.0), ("tape_buyers_5m", 124.0), ("tape_avg_buy_sol", 0.42),
           ("tape_trades_per_buyer", 2.1))     # the tape's breadth: C's cut for buyers, the TRAIN medians otherwise


def num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return None if np.isnan(v) else v


def ts_of(s: str) -> float:
    return datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp()


def flag(x) -> float | None:
    return {"True": 1.0, "False": 0.0}.get(x)


@dataclass
class Buy:
    t: str
    ret: float
    grad: bool
    look: bool
    f: dict = field(default_factory=dict)

    @property
    def jack(self) -> bool:
        return self.ret >= JACKPOT

    @property
    def day(self) -> str:
        return self.t[:10]


def features(r: dict, seen: dict[str, str]) -> dict:
    """Everything recorded at or before the buy, plus a few ratios; `seen` is the copycat memory (symbol -> last
    trigger time), fed by every trigger."""
    f = {k: num(r.get(k)) for k in RAW + CONTROL}
    for k in FLAGS:
        f[k] = flag(r.get(k))
    sym = (r.get("symbol") or "").upper()
    prev = seen.get(sym)
    f["copycat"] = None if not sym else float(prev is not None and 0 < ts_of(r["time_utc"]) - ts_of(prev) <= 86400)
    if sym:
        seen[sym] = r["time_utc"]
    v1, v5, n5, b, b5, tr = (f[k] for k in ("tape_vol_1m_sol", "tape_vol_5m_sol", "tape_net_5m_sol", "tape_buyers",
                                             "tape_buyers_5m", "tape_n_trades"))
    f["tape_vol_1m_over_5m"] = v1 / v5 if v1 is not None and v5 else None
    f["tape_net_over_vol_5m"] = n5 / v5 if n5 is not None and v5 else None
    f["tape_buyers_5m_share"] = b5 / b if b5 is not None and b else None
    f["tape_trades_per_buyer"] = tr / b if tr is not None and b else None
    f["tape_vol_5m_per_buyer"] = v5 / b if v5 is not None and b else None
    la, gr = f["creator_launches_seen"], f["creator_graduated_seen"]
    f["creator_grad_rate"] = gr / la if la and gr is not None else None
    f["age_per_tape_buyer"] = f["age_min"] / b if f["age_min"] is not None and b else None
    return f


def load(path: Path = EXPORT) -> list[Buy]:
    """Every closed rule buy Sept 25 - Oct 16, its fixed-sale result at the audited costs, and its features."""
    from memebot.config import Config
    from memebot.risk.costs import CostModel
    from memebot.strategy.boost import ShadowBook, decision_class

    cfg = Config()
    book = ShadowBook(cfg.strategies.boost, None, costs=CostModel(cfg.execution))
    real, c0 = book.realistic_costs, book.costs
    rows = []
    with path.open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["time_utc"] >= F_END:
                raise SystemExit(f"a trigger on or after {F_END} in {path.name}: this study never reads it")
            rows.append(r)
    rows.sort(key=lambda r: r["time_utc"])
    seen: dict[str, str] = {}
    out = []
    for r in rows:
        f = features(r, seen)          # every trigger feeds the copycat memory, only rule buys are kept
        if r.get("bought_by_rule") != "True" or r.get("closed") != "True" or num(r["ret_pct"]) is None:
            continue
        grad = r["graduated"] == "True"
        d = r.get("decision") or ""
        look = decision_class(d) in ("bought", "account") or d.startswith("small-buy climb")
        out.append(Buy(r["time_utc"], real.renet(c0, num(r["ret_pct"]), grad), grad, look, f))
    return out


def period(buys: list[Buy], span: tuple[str, str]) -> list[Buy]:
    return [b for b in buys if span[0] <= b.t < span[1]]


def arr(buys: list[Buy], k: str) -> np.ndarray:
    return np.array([np.nan if b.f.get(k) is None else b.f[k] for b in buys], dtype=float)


def jacks(buys: list[Buy]) -> np.ndarray:
    return np.array([b.jack for b in buys], dtype=float)


def rets(buys: list[Buy]) -> np.ndarray:
    return np.array([b.ret for b in buys], dtype=float)


def bh(p: np.ndarray) -> np.ndarray:
    """Benjamini-Hochberg q-values."""
    n = len(p)
    order = np.argsort(p)
    q = np.empty(n)
    running = 1.0
    for rank, i in enumerate(order[::-1], start=0):
        running = min(running, p[i] * n / (n - rank))
        q[i] = running
    return q


def gap_ci(good: np.ndarray, bad: np.ndarray, rng, levels=(5, 95, 2.5, 97.5)) -> tuple:
    g = rng.choice(good, (BOOT, good.size)).mean(1) - rng.choice(bad, (BOOT, bad.size)).mean(1)
    return tuple(np.percentile(g, levels))


def perm_p(j: np.ndarray, side: np.ndarray, rng) -> float:
    """One-sided permutation p of the good side's jackpot rate minus the bad side's (labels shuffled)."""
    obs = j[side].mean() - j[~side].mean()
    n_good = side.sum()
    ps = rng.permuted(np.tile(j, (SHUFFLES, 1)), axis=1)
    sim = ps[:, :n_good].mean(1) - ps[:, n_good:].mean(1)    # any fixed split of a shuffled vector is a draw
    return float((sim >= obs - 1e-12).mean())


# -------------------------------------------------------------------------------------------- 1-2. the screen

@dataclass
class Rule:
    name: str
    cut: float
    above_is_good: bool
    train_n: int
    train_gap: float
    train_p: float


def good_side(x: np.ndarray, rule: Rule) -> np.ndarray:
    side = x > rule.cut
    return side if rule.above_is_good else ~side


def screen(train: list[Buy], names: list[str], rng) -> list[Rule]:
    """Each feature's cut (the train median) and good side, decided on the choosing period alone."""
    j = jacks(train)
    rules = []
    for k in names:
        x = arr(train, k)
        m = ~np.isnan(x)
        if m.sum() < MIN_TRAIN:
            continue
        cut = 0.5 if k in FLAGS else float(np.median(x[m]))
        above = x[m] > cut
        if above.sum() < MIN_SIDE or (~above).sum() < MIN_SIDE:
            continue
        ra, rb = j[m][above].mean(), j[m][~above].mean()
        side = above if ra >= rb else ~above
        rules.append(Rule(k, cut, ra >= rb, int(m.sum()), abs(ra - rb), perm_p(j[m], side, rng)))
    return rules


def read(rules: list[Rule], buys: list[Buy], rng) -> list[dict]:
    """Each frozen rule on a later period: gap, intervals, one-sided p (the chosen direction), BH q over all."""
    j, out = jacks(buys), []
    for r in rules:
        x = arr(buys, r.name)
        m = ~np.isnan(x)
        row = {"rule": r, "n": int(m.sum()), "gap": np.nan, "p": 1.0, "lo90": np.nan, "hi90": np.nan, "rg": np.nan,
               "rb": np.nan}
        side = good_side(x[m], r)
        if m.sum() >= 20 and side.sum() >= 5 and (~side).sum() >= 5:
            g, b = j[m][side], j[m][~side]
            lo90, hi90 = gap_ci(g, b, rng)[:2]
            row.update(gap=g.mean() - b.mean(), p=perm_p(j[m], side, rng), lo90=lo90, hi90=hi90, rg=g.mean(),
                       rb=b.mean())
        out.append(row)
    for row, q in zip(out, bh(np.array([row["p"] for row in out]))):
        row["q"] = q
    return out


def print_screen(label: str, choose: str, rows: list[dict], halves: dict[str, list[dict]] | None = None) -> list:
    rows = sorted(rows, key=lambda r: r["p"])
    print(f"\n  {label}: {len(rows)} features; cut and good side from {choose}. Sorted by the out-of-sample p.")
    print(f"  feature                     good side       {choose[:5]} gap {choose[:5]} p |   n  good%  bad%   gap  "
          " [90%]            p      q" + ("   | H1 gap  H2 gap" if halves else ""))
    survivors, late = [], []
    for r in rows:
        ru = r["rule"]
        side = f"{'>' if ru.above_is_good else '<='} {ru.cut:g}"
        extra = ""
        if halves:
            parts = []
            for h in ("H1", "H2"):
                hr = next(x for x in halves[h] if x["rule"].name == ru.name)
                parts.append(f"{hr['gap'] * 100:+5.1f}" if not np.isnan(hr["gap"]) else "   na")
            extra = "   | " + "   ".join(parts)
        head = f"  {ru.name:27s} {side:15s} {ru.train_gap * 100:+6.1f}   {ru.train_p:.3f} | {r['n']:4d}"
        if np.isnan(r["gap"]):
            print(head + "  too few on one side" + extra)
            continue
        print(head + f"  {r['rg'] * 100:4.1f}  {r['rb'] * 100:4.1f}  {r['gap'] * 100:+5.1f}  [{r['lo90'] * 100:+5.1f}, "
              f"{r['hi90'] * 100:+5.1f}]  {r['p']:.3f}  {r['q']:.3f}" + extra)
        if r["lo90"] > 0 and r["q"] < Q_CUT:
            (survivors if ru.train_p < PICK_P else late).append(r)
    print(f"  SURVIVORS (picked on {choose} at p < {PICK_P}, then 90% interval above 0 and q < {Q_CUT} out of sample):"
          f" {', '.join(s['rule'].name for s in survivors) or 'none'}")
    print(f"  strong out of sample but NOT picked on {choose} (p >= {PICK_P} there, so a walk-forward could not have "
          f"chosen them): {', '.join(s['rule'].name for s in late) or 'none'}")
    picked = [r for r in rows if r["rule"].train_p < PICK_P]
    same = sum(1 for r in picked if not np.isnan(r["gap"]) and r["gap"] > 0)
    print(f"  {choose} picked {len(picked)} features at p < {PICK_P} "
          f"({', '.join(r['rule'].name for r in picked) or 'none'}); {same} point the same way out of sample "
          "(a coin flip gives half)")
    return survivors


# -------------------------------------------------------------------------------------------------- 3. models

def auc(score: np.ndarray, j: np.ndarray) -> float:
    pos, neg = score[j == 1], score[j == 0]
    if not pos.size or not neg.size:
        return float("nan")
    return float(stats.mannwhitneyu(pos, neg, alternative="greater").statistic / (pos.size * neg.size))


def auc_ci(score: np.ndarray, j: np.ndarray, rng) -> tuple[float, float]:
    vals = []
    for _ in range(BOOT // 4):
        i = rng.integers(0, score.size, score.size)
        if j[i].sum() and (1 - j[i]).sum():
            vals.append(auc(score[i], j[i]))
    return tuple(np.percentile(vals, [2.5, 97.5]))


def within_day_p(score: np.ndarray, j: np.ndarray, days: list[str], rng) -> float:
    """One-sided p of the AUC against jackpot labels shuffled within each day (the days' jackpot counts kept)."""
    obs = auc(score, j)
    idx = {}
    for i, d in enumerate(days):
        idx.setdefault(d, []).append(i)
    groups = [np.array(v) for v in idx.values()]
    hits = 0
    for _ in range(BOOT // 4):
        q = j.copy()
        for g in groups:
            q[g] = j[rng.permutation(g)]
        hits += auc(score, q) >= obs - 1e-12
    return hits / (BOOT // 4)


def by_group(score: np.ndarray, buys: list[Buy], label: str, rng) -> None:
    """AUC (bootstrap interval, within-day p), jackpots and the mean a buy by predicted tercile, the kept half."""
    j, r = jacks(buys), rets(buys)
    cuts = np.percentile(score, [100 / 3, 200 / 3])
    g = np.digitize(score, cuts)
    lo, hi = auc_ci(score, j, rng)
    print(f"    {label}: AUC {auc(score, j):.3f} [95% {lo:.3f}, {hi:.3f}] (0.5 = nothing), within-day p "
          f"{within_day_p(score, j, [b.day for b in buys], rng):.3f}, n {score.size}, jackpots {int(j.sum())}")
    for k, name in enumerate(("worst third", "middle third", "best third")):
        m = g == k
        if not m.any():
            continue
        lo, hi = np.percentile([rng.choice(r[m], m.sum()).mean() for _ in range(BOOT // 4)], [5, 95])
        grad = np.mean([b.grad for b, mm in zip(buys, m) if mm])
        print(f"      {name:13s} {m.sum():4d} buys, jackpots {j[m].mean():5.1%} ({int(j[m].sum()):2d}), mean "
              f"{r[m].mean():+6.1f}% a buy [90% {lo:+.1f}, {hi:+.1f}], graduated {grad:.0%}")
    half = score >= np.median(score)
    kept = j[half].sum() / j.sum() if j.sum() else float("nan")
    lo, hi = gap_ci(j[half], j[~half], rng)[:2]
    print(f"      better half keeps {kept:.0%} of the jackpots (TAILS' bar for a half-skip ~89%); half-gap "
          f"{(j[half].mean() - j[~half].mean()) * 100:+.1f} [90% {lo * 100:+.1f}, {hi * 100:+.1f}]; mean a buy "
          f"better half {r[half].mean():+.1f}% vs worse half {r[~half].mean():+.1f}%")


def sign_count(rules: list[Rule], buys: list[Buy]) -> np.ndarray:
    """How many of the rules' good sides hold (a missing value counts as half, so the score is comparable)."""
    s = np.zeros(len(buys))
    for r in rules:
        x = arr(buys, r.name)
        m = ~np.isnan(x)
        s[m] += good_side(x[m], r)
        s[~m] += 0.5
    return s


def design(buys: list[Buy], names: list[str], med: dict[str, float] | None = None):
    """Matrix: each feature imputed at the train median, plus a missing indicator for each (a fixed shape)."""
    cols, med_out = [], {}
    for k in names:
        x = arr(buys, k)
        m = np.isnan(x)
        mv = float(np.nanmedian(x)) if med is None else med[k]
        med_out[k] = mv
        cols.append(np.where(m, mv, x))
        cols.append(m.astype(float))
    return np.column_stack(cols), med_out


def logistic(train: list[Buy], later: dict[str, list[Buy]], names: list[str], rng) -> None:
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler

    xt, med = design(train, names)
    sc = StandardScaler().fit(xt)
    model = LogisticRegression(C=0.3, max_iter=2000).fit(sc.transform(xt), jacks(train))
    coefs = sorted(zip(names, model.coef_[0][::2]), key=lambda kv: -abs(kv[1]))
    print(f"    fitted on {len(train)} buys ({int(jacks(train).sum())} jackpots), C 0.3, {len(names)} features; "
          "biggest coefficients: " + ", ".join(f"{k} {v:+.2f}" for k, v in coefs[:6]))
    print(f"    in-sample AUC {auc(model.decision_function(sc.transform(xt)), jacks(train)):.3f}")
    for label, buys in later.items():
        x, _ = design(buys, names, med)
        by_group(model.decision_function(sc.transform(x)), buys, f"logistic on {label}", rng)


def well_covered(a: list[Buy], b: list[Buy], names: list[str]) -> list[str]:
    return [k for k in names if np.mean(~np.isnan(arr(a, k))) >= MIN_COVER
            and np.mean(~np.isnan(arr(b, k))) >= MIN_COVER and np.nanstd(arr(a, k)) > 0]


def crowd_score(buys: list[Buy]) -> np.ndarray:
    """Test C's score (how many of its three signs hold), NaN unless all three were recorded."""
    s = np.full(len(buys), np.nan)
    for i, b in enumerate(buys):
        vals = [b.f.get(k) for k in CROWD_CUTS]
        if any(v is None for v in vals):
            continue
        s[i] = sum((v > c) if op == ">" else (v <= c) for v, (op, c) in zip(vals, CROWD_CUTS.values()))
    return s


def crowd_control(buys: list[Buy], label: str, rng) -> None:
    s = crowd_score(buys)
    m = ~np.isnan(s)
    j = jacks(buys)[m]
    if m.sum() < 30 or not j.sum():
        print(f"    crowd score (control) on {label}: {int(m.sum())} scored buys, too few")
        return
    rates = "  ".join(f"{k} of 3: {j[s[m] == k].mean():.1%} ({int((s[m] == k).sum())})" for k in range(4)
                      if (s[m] == k).any())
    lo, hi = auc_ci(s[m], j, rng)
    print(f"    crowd score (control, chosen on F) on {label}: {int(m.sum())} scored buys, AUC {auc(s[m], j):.3f} "
          f"[95% {lo:.3f}, {hi:.3f}]; {rates}")


def breadth_by_period(periods: dict[str, list[Buy]], rng) -> None:
    """The tape's breadth at fixed cuts, period by period: does 'more buyers = more jackpots' hold every week?"""
    print("  feature (cut)                  period   n   above%  below%   gap  [90%]")
    for k, cut in BREADTH:
        for label, p in periods.items():
            x, j = arr(p, k), jacks(p)
            m = ~np.isnan(x)
            a = x[m] > cut
            if a.sum() < 5 or (~a).sum() < 5:
                continue
            lo, hi = gap_ci(j[m][a], j[m][~a], rng)[:2]
            print(f"  {k + f' ({cut:g})':30s} {label:7s} {int(m.sum()):4d}  {j[m][a].mean() * 100:5.1f}  "
                  f"{j[m][~a].mean() * 100:5.1f}  {(j[m][a].mean() - j[m][~a].mean()) * 100:+5.1f}  "
                  f"[{lo * 100:+5.1f}, {hi * 100:+5.1f}]")


def main() -> None:
    rng = np.random.default_rng(SEED)
    buys = load()
    train, test = period(buys, TRAIN), period(buys, TEST)
    h1, h2 = period(buys, H1), period(buys, H2)
    print(f"shadow_oct16.csv: {len(buys)} closed rule buys Sept 25 - Oct 16 at the audited costs, "
          f"{int(jacks(buys).sum())} jackpots")
    for label, p in (("TRAIN Sept 25 - Oct 1", train), ("TEST Oct 2-16", test), ("H1 Oct 2-8", h1),
                     ("H2 Oct 9-14", h2)):
        j, r = jacks(p), rets(p)
        print(f"  {label:22s} {len(p):4d} buys, {int(j.sum()):3d} jackpots ({j.mean():.1%}), mean {r.mean():+.1f}% "
              f"a buy, graduated {np.mean([b.grad for b in p]):.0%}, look-only {np.mean([b.look for b in p]):.0%}")
    names = [k for k in list(RAW) + list(DERIVED) + list(FLAGS) if k not in NOT_SCREENED]
    well = well_covered(train, test, names)
    thin = [f"{k} {np.mean(~np.isnan(arr(train, k))):.0%}/{np.mean(~np.isnan(arr(test, k))):.0%}"
            for k in names if k not in well]
    print(f"\n  {len(well)} features recorded on {MIN_COVER:.0%}+ of both periods' buys (the model's): "
          + ", ".join(well))
    print("  thinner (screened on the buys that have them; train/test coverage): " + "; ".join(thin))

    print("\n1-2. UNIVARIATE SCREEN: cuts and directions frozen on TRAIN, read once on TEST (and in each half)")
    rules = screen(train, names, rng)
    tested = read(rules, test, rng)
    halves = {"H1": read(rules, h1, rng), "H2": read(rules, h2, rng)}
    survivors = print_screen("TRAIN -> TEST (Oct 2-16)", "TRAIN", tested, halves)
    agree = [r["rule"].name for r in tested if not np.isnan(r["gap"]) and r["gap"] > 0
             and all(not np.isnan(h["gap"]) and h["gap"] > 0 for h in
                     (next(x for x in halves[k] if x["rule"].name == r["rule"].name) for k in ("H1", "H2")))]
    n_ok = sum(1 for r in tested if not np.isnan(r["gap"]))
    print(f"  5. STABILITY: {len(agree)} of {n_ok} features point the TRAIN way in both H1 and H2 (chance: a quarter,"
          f" ~{n_ok / 4:.0f}; binomial p {stats.binom.sf(len(agree) - 1, n_ok, 0.25):.2f}, and the tape features "
          f"are one dimension, so they count several times): {', '.join(agree) or 'none'}")

    print("\n3. MODELS frozen on TRAIN, read on TEST and its halves")
    top = sorted(rules, key=lambda r: r.train_p)[:TOP_K]
    print("  (a) sign count of TRAIN's top three: " + ", ".join(
        f"{r.name} {'>' if r.above_is_good else '<='} {r.cut:g} (train p {r.train_p:.3f})" for r in top))
    for label, p in (("TEST", test), ("H1", h1), ("H2", h2)):
        s = sign_count(top, p)
        j = jacks(p)
        rates = "  ".join(f"{k:g}: {j[s == k].mean():.1%} ({int((s == k).sum())})" for k in np.unique(s))
        print(f"    {label}: jackpots by count  {rates}")
        by_group(s + rng.uniform(0, 1e-6, s.size), p, f"sign count on {label}", rng)
    print("  (b) L2 logistic regression on the well-covered features")
    logistic(train, {"TEST": test, "H1": h1, "H2": h2}, well, rng)
    print("  (c) CONTROL: test C's crowd score (chosen on F after looking; in sample on F)")
    for label, p in (("TRAIN", train), ("TEST", test), ("H1", h1), ("H2", h2)):
        crowd_control(p, label, rng)

    print("\n4. WALK-FORWARD 2: chosen on H1 (Oct 2-8), read once on H2 (Oct 9-14)")
    rules2 = screen(h1, names, rng)
    tested2 = read(rules2, h2, rng)
    survivors2 = print_screen("H1 -> H2", "H1", tested2)
    top2 = sorted(rules2, key=lambda r: r.train_p)[:TOP_K]
    print("  (a) sign count of H1's top three: " + ", ".join(
        f"{r.name} {'>' if r.above_is_good else '<='} {r.cut:g} (H1 p {r.train_p:.3f})" for r in top2))
    by_group(sign_count(top2, h2) + rng.uniform(0, 1e-6, len(h2)), h2, "H1's sign count on H2", rng)
    well2 = well_covered(h1, h2, names)
    print(f"  (b) logistic on H1's {len(well2)} well-covered features, read on H2")
    logistic(h1, {"H2": h2}, well2, rng)

    print("\n4b. WALK-FORWARD 3: chosen on everything before H2 (TRAIN + H1, Sept 25 - Oct 8), read once on H2")
    pre = train + h1
    rules3 = screen(pre, names, rng)
    tested3 = read(rules3, h2, rng)
    survivors3 = print_screen("TRAIN+H1 -> H2", "TR+H1", tested3)
    well3 = well_covered(pre, h2, names)
    print(f"  logistic on TRAIN+H1's {len(well3)} well-covered features, read on H2")
    logistic(pre, {"H2": h2}, well3, rng)

    print("\n5. THE TAPE'S BREADTH BY WEEK at fixed cuts (C's 140 buyers; the TRAIN medians): is the direction stable?")
    breadth_by_period({"TRAIN": train, "H1": h1, "H2": h2, "Oct15-16": period(buys, ("2026-10-15", F_END))}, rng)
    print(f"\n  survivors over the three walk-forwards: TRAIN -> TEST {len(survivors)}, H1 -> H2 {len(survivors2)}, "
          f"TRAIN+H1 -> H2 {len(survivors3)}")


if __name__ == "__main__":
    main()
