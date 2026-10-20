"""B.2 (fourth outside review, Oct 20): how likely is each pending test to pass, and to pass by luck? (Oct 20)

Five pre-registered tests are waiting on new data: the night skip (research/night_test.py), P's forward check
(research/pace_week_study.py --confirm), and T, M and E on the next export (research/nevergrad_entry_study.py
--entities). Each has its own bar. This simulates each one many times BEFORE any of their data is read, on data that
was read already, to say (1) how often it passes if the effect is as big as when it was found, half that, or zero,
and (2) how often at least one of them passes when none of the effects is real.

DATA: only research/shadow_oct16.csv (F, the shadow book's buys Sep 25 - Oct 16, read already: T and M were found on
it). Nothing after its last trigger (Oct 16 22:18 UTC) is opened. The night test's own window starts Oct 10, so its
simulation draws only on F's DAYTIME buys from Oct 2-9 (06-24 UTC; nights never enter it) and on F's per-day buy
COUNTS (no outcomes). P's discovery window is Oct 2-16, read on Oct 16; its forward check reads Oct 17-30.

HOW AN EFFECT IS SIMULATED
  T1, T2, M1, E   draw n buys from F (with replacement). The flag is the real one with probability lambda, else the
                  flag of another random buy: the flagged group's mean (and never-graduate share) moves lambda of the
                  way from the average to F's flagged group. lambda 1 = the effect as found on F; T's cuts were chosen
                  on F, so that is its most optimistic size. M's frozen model was fitted on all of F, so in sample it
                  looks far better than out of sample: lambda is set so kept-minus-flagged matches the OUT-OF-SAMPLE
                  size research/ngrad_ceiling_study.py measured (+21 points: kept -2.3% vs flagged ~-22%, and +2.9%
                  vs ~-20%). E has no data yet: its stand-in is F's L3 (the biggest single holder, top third), the
                  closest feature F recorded, at the 200 counting snapshots E needs. Zero = the outcomes shuffled
                  across buys (so T1, T2 and M1 stay correlated with each other, as on one export).
  night           10 (or more) nights. For each, a source day from Oct 2-9; its REST and NIGHT buys both drawn from
                  that day's daytime buys (so day-to-day swings come along), the NIGHT ones shifted by delta: the
                  discovery's -14.4 points (research/hours_study.py P1 on O), half, zero. Buy counts per day as F's.
                  Re-costed to the audited costs as the test does. The base level (what the day makes) is F's, or
                  moved to break-even, because the night test's (b) and (c) ask whether NIGHT loses, not whether it
                  loses more than the day.
  P forward       14 days of daytime buys (the night skip on), drawn by source day from F's Oct 2-16; each hour of a
                  day is SLOW with probability 1/3 (P's frozen cut took a third), and SLOW buys are shifted by delta:
                  the discovery's -8.6, half, zero. The rule as written (point estimates only) and a stricter version
                  (its day-block 90% interval below 0, as the discovery needed) side by side.
Intervals inside a simulation use the normal approximation (checked against the tests' own bootstrap on a sample of
draws) so thousands of draws run in seconds; Fisher's test is exact.

RESULTS (Oct 20; chance to pass the bar that changes something, 2,000-4,000 draws each)
  T1, T2, M1 at 400 buys, the effect as found: 27%, 28%, 29% (M out of sample: never graduated 23% vs 15%, +15.9
  points kept minus flagged); at 1,200 buys 71%, 52%, 74%. At half the effect: 7-9% at 400, 19-25% at 1,200. No
  effect: ~1% each at any size, 2-3% for the three together. E at 200 counting snapshots: 3% if its clusters are like
  F's biggest-holder lead (L3 on F: never graduated 20% vs 15%, but no return gap), 13% even if as telling as T1 on F
  (25% at 400, 40% at 600, 52% at 800). The interval shortcut agreed with the tests' own bootstrap on 99-100% of 250
  draws.
  Night, as found (NIGHT 14.4 points under REST): 50% at 10 nights, 60% at 20, 68% at 30 (72 / 85 / 94% if the day
  breaks even); half that 22-25%; none 1-3% (11-12% if the day breaks even: the 10-night day-block interval is too
  narrow, but at break-even keeping the skip costs nothing).
  P forward, as written: holds 77% (as found), 54% (half), 26% with NO effect (31% at break-even). Adding its
  day-block interval below 0: 39% / 22% / 9% over 14 days, 58% / 26% / 7% over 28.
  All together, nothing real: at least one test passes 32-42% of the time, almost all of it P's forward check.
  AMENDED as a result, before any of their data was read: the night test needs 20 nights (research/night_test.py),
  P's forward check reads 28 days and needs its interval below 0 (research/pace_week_study.py), T and M read with
  1,200 buys and E with 800 counting snapshots (research/nevergrad_entry_study.py). With them, nothing real: at
  least one passes 13% of the time (23% if the day breaks even, where the night's extra passes cost nothing), and
  every pass still needs its own forward check or shadow-skip stage before a trade changes. With the second
  amendment (P's gain): 9% (20% at break-even, almost all the night's PASS, where keeping the skip costs nothing).
  AMENDED OCT 20 again (fifth outside review, Part B; rerun with the same seed, its draws now in another order: PASS
  reads 50 / 60 / 70%, 71 / 87 / 94% at break-even, within noise of the above): the night test's FAIL (everything not
  PASS, which turned the skip off) is now NIGHTS PAY (its interval above 0) or INCONCLUSIVE (the skip stays). At 20
  nights: with the night loss as found, PASS 60%, NIGHTS PAY 0% (FAIL threw a real effect away 40% of the time); no
  night effect, the day at F's level (+7.1, so nights pay too), PASS 2%, NIGHTS PAY 17%, INCONCLUSIVE 81% (the skip
  then costs the nights' +7: the price of not dropping a skip on no evidence); at break-even 11% / 1%; nights as much
  better as they were found worse, NIGHTS PAY 95%. P's forward check also needs the skip's own gain (SLOW's mean, its
  interval below 0): 28 days, holds and proposed 48% (as found), 19% (half), 3% (none); 54 / 24 / 5% at break-even.

  python research/power_study.py              # ~2 minutes
"""

from __future__ import annotations

import csv
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from scipy.stats import hypergeom

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

EXPORT = ROOT / "research/shadow_oct16.csv"
SIMS = 4000
SEED = 20
Z90 = 1.6449                       # one side of a 90% interval
NIGHT_DISCOVERY, P_DISCOVERY = -14.4, -8.6
PACE_START, NIGHT_SOURCE_END = "2026-10-02", "2026-10-10"   # F's 85%-rule days; the night test's window starts Oct 10


def num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(v) else v


def load() -> list[dict]:
    rows = []
    for r in csv.DictReader(EXPORT.open(encoding="utf-8")):
        if r.get("bought_by_rule") != "True" or r.get("closed") != "True" or num(r.get("ret_pct")) is None:
            continue
        res = next((num(r[k]) for k in ("policy_ret_pct", "tick_ret_pct", "ret_pct") if num(r.get(k)) is not None))
        bt = r.get("buy_time_utc") or r["time_utc"]
        hour = datetime.strptime(bt, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).hour
        rows.append({"ret": num(r["ret_pct"]), "res": res, "ng": r["graduated"] != "True", "day": bt[:10],
                     "hour": hour, "f": r})
    return rows


# ---------------------------------------------------------------- the flag tests: T1, T2, M1, E (stand-in)

def fisher_p(flag: np.ndarray, ng: np.ndarray) -> float:
    """One-sided Fisher p that the flagged buys never graduate more often (as nevergrad_entry_study.fisher_greater)."""
    n, n1, k = len(flag), int(flag.sum()), int(ng.sum())
    a = int((flag & ng).sum())
    return float(hypergeom.sf(a - 1, n, k, n1))


def skip_lo(flag: np.ndarray, ret: np.ndarray) -> float:
    """The lower end of the skip value's 90% interval (normal approximation of the tests' bootstrap)."""
    x = -np.where(flag, ret, 0.0)
    return x.mean() - Z90 * x.std(ddof=1) / math.sqrt(len(x))


def kmf_lo(flag: np.ndarray, ret: np.ndarray) -> tuple[float, float]:
    k, f = ret[~flag], ret[flag]
    d = k.mean() - f.mean()
    return d, d - Z90 * math.sqrt(k.var(ddof=1) / len(k) + f.var(ddof=1) / len(f))


def call(test: str, flag, ret, ng) -> bool:
    """The test's ADOPT bar (the one that changes something)."""
    if flag.sum() < 10 or (~flag).sum() < 10:
        return False
    p = fisher_p(flag, ng)
    if test in ("T1", "T2"):
        return p < 0.05 / 2 and skip_lo(flag, ret) > 0
    if test == "M1":
        return p < 0.05 and kmf_lo(flag, ret)[1] > 0
    if test == "E1":
        return p < 0.05 / 3 and skip_lo(flag, ret) > 0
    raise KeyError(test)


def flag_rows() -> tuple[list[dict], dict[str, np.ndarray]]:
    """F as the entry tests read it (nevergrad_entry_study's F window: triggers after S's last, S's coins left out, to
    8 h before the export's newest) and each test's flag on it: T1 and T2 at their frozen cuts, M1 OUT OF SAMPLE (the
    frozen settings fitted on one half of F in time and scored on the other, each half's cut its training scores'
    80th percentile, as M's frozen cut), and E's stand-in, L3 (holders_top1_pct, top third of F's own values)."""
    import ngrad_ceiling_study as ceil
    import nevergrad_entry_study as ne
    from sklearn.ensemble import HistGradientBoostingClassifier

    s_mints = {r["mint"] for r in csv.DictReader(open(ne.S_CSV, encoding="utf-8-sig"))} if ne.S_CSV.exists() else set()
    rows = ne.shadow_rows(EXPORT, after=ne.S_LAST, until_end=True, skip_mints=s_mints)
    out = {}
    for k in ("T1", "T2", "L3"):
        _, flag = ne.lead_flag(k, rows)
        fl = [flag(r) for r in rows]
        out[k] = np.array([bool(f) for f in fl])
        out[k + "_have"] = np.array([f is not None for f in fl])
    crow, X, y, _, _ = ceil.load()
    half, oos = len(crow) // 2, {}
    for tr, te in ((slice(0, half), slice(half, None)), (slice(half, None), slice(0, half))):
        m = HistGradientBoostingClassifier(**ceil.FROZEN).fit(X[tr], y[tr])
        cut = np.quantile(m.predict_proba(X[tr])[:, 1], 1 - ceil.M_SKIP_SHARE)
        for r, s in zip(crow[te], m.predict_proba(X[te])[:, 1]):
            oos[r["mint"]] = s >= cut
    out["M1"] = np.array([bool(oos.get(r["mint"], False)) for r in rows])
    out["M1_have"] = np.array([r["mint"] in oos for r in rows])
    out["E1"], out["E1_have"] = out["L3"], out["L3_have"]
    return rows, out


def effect(flag, ret) -> float:
    return ret[~flag].mean() - ret[flag].mean()


def simulate_flags(rows, flags, n: int, lam: dict[str, float], rng, sims=SIMS, e_n: int = 200) -> dict[str, float]:
    """Pass rates of T1, T2, M1 at n buys and E1 at e_n counting snapshots; lam per test (0 = the null, jointly)."""
    ret = np.array([r["ret"] for r in rows])
    ng = np.array([r["ng"] for r in rows])
    out = {k: 0 for k in ("T1", "T2", "M1", "E1", "any of T/M")}
    e_rows = np.flatnonzero(flags["E1_have"])
    for _ in range(sims):
        idx = rng.integers(0, len(rows), n)
        r, g = ret[idx], ng[idx]
        if all(lam[k] == 0 for k in ("T1", "T2", "M1")):
            perm = rng.permutation(n)              # the null: outcomes shuffled, the flags' links to each other kept
            r, g = r[perm], g[perm]
            fl = {k: flags[k][idx] for k in ("T1", "T2", "M1")}
        else:
            fl = {}
            for k in ("T1", "T2", "M1"):
                real = flags[k][idx]
                other = flags[k][rng.integers(0, len(rows), n)]
                fl[k] = np.where(rng.random(n) < lam[k], real, other)
        hits = {k: call(k, fl[k], r, g) for k in fl}
        for k, v in hits.items():
            out[k] += v
        out["any of T/M"] += any(hits.values())
        # E: its counting snapshots only (a missing snapshot adds 0 to the skip value over all buys: left out here,
        # which slightly flatters E's interval)
        ei = e_rows[rng.integers(0, len(e_rows), e_n)]
        er, eg, real = ret[ei], ng[ei], flags["E1"][ei]
        if lam["E1"] == 0:
            perm = rng.permutation(e_n)
            er, eg = er[perm], eg[perm]
            fe = real
        else:
            fe = np.where(rng.random(e_n) < lam["E1"], real, flags["E1"][e_rows[rng.integers(0, len(e_rows), e_n)]])
        out["E1"] += call("E1", fe, er, eg)
    return {k: v / sims for k, v in out.items()}


# ---------------------------------------------------------------- night and P: day-structured

def by_day(rows, days, hours) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for r in rows:
        if r["day"] in days and r["hour"] in hours:
            out.setdefault(r["day"], []).append(r)
    return out


def night_sim(rows, nights: int, delta: float, base_shift: float, rng, sims=SIMS, boot=400) -> tuple[float, float]:
    """The night test's (PASS rate, NIGHTS PAY rate). PASS: (a) median below the same day's REST on more than half
    the nights, (b) NIGHT mean below 0, (c) day-block 90% upper end below 0. NIGHTS PAY (amended Oct 20, fifth review
    Part B; it replaced FAIL): the lower end above 0. The rest is INCONCLUSIVE."""
    from memebot.cli import boost_book
    from memebot.config import Config

    book = boost_book(Config(), None, api=None)
    real, c0 = book.realistic_costs, book.costs
    src_days = sorted({r["day"] for r in rows if PACE_START <= r["day"] < NIGHT_SOURCE_END})
    day = by_day(rows, set(src_days), range(6, 24))
    pools = {d: np.array([real.renet(c0, r["res"], not r["ng"]) for r in v]) + base_shift for d, v in day.items()}
    # buys a day: F's own counts, daytime and night, from its 85%-rule days (counts only)
    counts = {}
    for r in rows:
        if r["day"] >= PACE_START:
            c = counts.setdefault(r["day"], [0, 0])
            c[r["hour"] < 6] += 1
    pairs = [(c[0], c[1]) for c in counts.values() if c[0] >= 3 and c[1] >= 3]
    wins = pays = 0
    for _ in range(sims):
        night_means, night_n, below = [], [], 0
        for _ in range(nights):
            d = src_days[rng.integers(0, len(src_days))]
            n_rest, n_night = pairs[rng.integers(0, len(pairs))]
            rest = rng.choice(pools[d], n_rest)
            night = rng.choice(pools[d], n_night) + delta
            below += np.median(night) < np.median(rest)
            night_means.append(night.sum())
            night_n.append(n_night)
        s, n = np.array(night_means), np.array(night_n)
        mean = s.sum() / n.sum()
        draws = rng.integers(0, nights, (boot, nights))
        lo, hi = np.percentile(s[draws].sum(1) / n[draws].sum(1), [5, 95])
        wins += bool(below > nights / 2 and mean < 0 and hi < 0)
        pays += bool(lo > 0)
    return wins / sims, pays / sims


def p_sim(rows, days: int, delta: float, base_shift: float, rng, sims=SIMS, strict=False,
          gain=False) -> float:
    """P's forward check HOLDS rate: SLOW mean below REST's, SLOW mean below 0, SLOW trails the same day's REST on
    more than half of the days with 3+ each. `strict`: also the day-block 90% interval of SLOW - REST below 0. `gain`
    (amended Oct 20, fifth review Part B): also SLOW's own mean's day-block interval below 0 (the skip is proposed)."""
    src_days = sorted({r["day"] for r in rows if r["day"] >= PACE_START and r["day"] <= "2026-10-16"})
    day = by_day(rows, set(src_days), range(6, 24))
    src = {d: (np.array([r["res"] for r in v]) + base_shift, np.array([r["hour"] for r in v]))
           for d, v in day.items() if len(v) >= 10}
    keys = sorted(src)
    holds = 0
    for _ in range(sims):
        per_day = []
        for _ in range(days):
            res, hrs = src[keys[rng.integers(0, len(keys))]]
            pick = rng.integers(0, len(res), len(res))
            r, h = res[pick], hrs[pick]
            slow_hours = rng.random(24) < 1 / 3
            slow = slow_hours[h]
            per_day.append((r + np.where(slow, delta, 0.0), slow))
        sl = np.concatenate([r[s] for r, s in per_day])
        rs = np.concatenate([r[~s] for r, s in per_day])
        if len(sl) < 10 or len(sl) + len(rs) < 30:
            continue
        ok_days = [(r[s].mean() < r[~s].mean()) for r, s in per_day if s.sum() >= 3 and (~s).sum() >= 3]
        if not (sl.mean() < rs.mean() and sl.mean() < 0 and sum(ok_days) > len(ok_days) / 2):
            continue
        if strict:
            sums = np.array([[r[s].sum(), s.sum(), r[~s].sum(), (~s).sum()] for r, s in per_day])
            draws = rng.integers(0, days, (400, days))
            t = sums[draws].sum(1)
            ok = (t[:, 1] > 0) & (t[:, 3] > 0)
            diff = t[ok, 0] / t[ok, 1] - t[ok, 2] / t[ok, 3]
            if np.percentile(diff, 95) >= 0:
                continue
            if gain and np.percentile(t[ok, 0] / t[ok, 1], 95) >= 0:
                continue
        holds += 1
    return holds / sims


# ---------------------------------------------------------------- the report

def main() -> None:
    rng = np.random.default_rng(SEED)
    rows = load()
    frows, flags = flag_rows()
    ret = np.array([r["ret"] for r in frows])
    ng = np.array([r["ng"] for r in frows])
    print(f"F as the entry tests read it: {len(frows)} buys, {ng.mean():.1%} never graduated, mean ret_pct "
          f"{ret.mean():+.1f}")
    for k, what in (("T1", "cut chosen on F: its in-sample size is the most it can be"),
                    ("T2", "cut chosen on F, likewise"), ("M1", "out of sample: fitted on the other half of F"),
                    ("E1", "E's stand-in, L3: the biggest single holder, top third")):
        have = flags[k + "_have"]
        f, r_, g_ = flags[k][have], ret[have], ng[have]
        print(f"   {k}: flags {f.mean():.0%} of {have.sum()}; never graduated {g_[f].mean():.0%} vs {g_[~f].mean():.0%}; "
              f"kept minus flagged {effect(f, r_):+.1f} points ({what})")

    null: dict[int, tuple[float, float]] = {}
    print("\n== T1, T2, M1 (one export, n buys) and E1 (its 200 counting snapshots at n 400, else 400): chance to pass "
          "the ADOPT bar")
    for label, scale in (("as found", 1.0), ("half that", 0.5), ("no effect", 0.0)):
        lam = {"T1": scale, "T2": scale, "M1": scale, "E1": scale}
        for n in (400, 800, 1200):
            p = simulate_flags(frows, flags, n, lam, rng, sims=SIMS if n == 400 else SIMS // 2,
                               e_n=200 if n == 400 else 400)
            print(f"   {label:<10} n {n:>4}: T1 {p['T1']:>4.0%}  T2 {p['T2']:>4.0%}  M1 {p['M1']:>4.0%}  any of the "
                  f"three {p['any of T/M']:>4.0%}   E1 {p['E1']:>4.0%}")
            if scale == 0.0:
                null[n] = (p["any of T/M"], p["E1"])
    # E with a bigger effect: T1's, at its counting snapshots
    big = dict(flags, E1=flags["T1"], E1_have=flags["T1_have"])
    for e_n in (200, 400, 800):
        p = simulate_flags(frows, big, 400, {"T1": 1.0, "T2": 1.0, "M1": 1.0, "E1": 1.0}, rng, sims=SIMS // 2, e_n=e_n)
        print(f"   E1 if its clusters were as telling as T1 on F: {e_n} counting snapshots {p['E1']:.0%}")

    print("\n== the night test: chance of PASS (keeps the skip) / NIGHTS PAY (turns it off; amended Oct 20, it was FAIL, "
          "everything not PASS); the rest is INCONCLUSIVE (the skip stays)")
    night = {}
    for base_label, base in (("F's level", 0.0), ("break-even", None)):
        if base is None:
            day = [r for r in rows if PACE_START <= r["day"] < NIGHT_SOURCE_END and r["hour"] >= 6]
            from memebot.cli import boost_book
            from memebot.config import Config
            b = boost_book(Config(), None, api=None)
            base = -float(np.mean([b.realistic_costs.renet(b.costs, r["res"], not r["ng"]) for r in day]))
            print(f"   (daytime buys Oct 2-9 at audited costs average {-base:+.1f}: break-even moves them by {base:+.1f})")
        for nights in (10, 20, 30):
            line = []
            for lab, d in (("as found", NIGHT_DISCOVERY), ("half", NIGHT_DISCOVERY / 2), ("none", 0.0),
                           ("opposite", -NIGHT_DISCOVERY)):
                ps, pay = night_sim(rows, nights, d, base, rng, sims=SIMS // 2)
                night[(base_label, nights, lab)] = ps
                line.append(f"{lab} ({d:+.1f}) {ps:.0%} / {pay:.0%}")
            print(f"   {base_label:<11} {nights} nights: " + ", ".join(line))

    print("\n== P's forward check (HOLDS turns the slow-market skip on at 40): chance to hold")
    pp = {}
    for base_label, base in (("F's level", 0.0), ("break-even", None)):
        if base is None:
            day = [r["res"] for r in rows if PACE_START <= r["day"] <= "2026-10-16" and r["hour"] >= 6]
            base = -float(np.mean(day))
        for days, strict, gain in ((14, False, False), (14, True, False), (28, False, False), (28, True, False),
                                   (28, True, True)):
            line = []
            for lab, d in (("as found", P_DISCOVERY), ("half", P_DISCOVERY / 2), ("none", 0.0)):
                pp[(base_label, days, strict, gain, lab)] = p_sim(rows, days, d, base, rng, sims=SIMS // 2,
                                                                  strict=strict, gain=gain)
                line.append(f"{lab} ({d:+.1f}) {pp[(base_label, days, strict, gain, lab)]:.0%}")
            what = "+ its gain below 0" if gain else "+ interval below 0" if strict else "as written"
            print(f"   {base_label:<11} {days} days, {what:<19}: " + ", ".join(line))

    # the family under "nothing is real": independent groups (T/M on one export, E, night, P); E's three leads at most
    # three times one lead's rate. As registered before Oct 20, and as amended (T/M 1,200 buys, E 800 snapshots, read
    # here at 400, night 20 nights, P 28 days with its interval)
    for rules, n, nights, days, strict, gain in (("as registered", 400, 10, 14, False, False),
                                                 ("as amended", 1200, 20, 28, True, True)):
        for base_label in ("F's level", "break-even"):
            tm, e = null[n][0], min(1.0, 3 * null[n][1])
            pn, pf = night[(base_label, nights, "none")], pp[(base_label, days, strict, gain, "none")]
            any_ = 1 - (1 - tm) * (1 - e) * (1 - pn) * (1 - pf)
            print(f"\n== with no real effect anywhere, {rules} ({base_label}): T1/T2/M1 {tm:.1%}, E {e:.1%}, night "
                  f"{pn:.1%}, P forward {pf:.1%}: at least one passes {any_:.0%}")


if __name__ == "__main__":
    main()
