"""Every research component on the old history (Ideas #400, Nov 15; the owner: "while we have the backtest data, test
all of our research components on it, and code that into the commands").

OLD HISTORY, REPORTED ONLY: NOT A REGISTERED TEST'S READ. The registered tests read the bot's own journal on their own
windows; nothing here is their read, changes a verdict or writes a verdict file. The days are the free dataset's
(research/history_v2.py builds them: Aug 10 - Oct 6 2026). Aug-Sep is not fresh for the 85% rule (the Sept 28 sweep
chose it on Jul-Sep), and F (Sep 25 - Oct 16) is already read: these are second looks, not tests.

ONE replay (research/history_backtest.py: load_days, then replay: the paper system's own ShadowBook on a scratch journal
under today's defaults), then each component's own question on it, with its own definitions where the data allows (its
pure functions where they import). Results at the audited costs (SideCosts.realistic) unless a section says otherwise.
"Day-block" intervals draw whole UTC days with replacement (every buy of a drawn day along), as the studies do; here
in numpy (the same method, another random stream), so a run over ~10,000 buys stays fast.

- NIGHT (#285, research/night_test.py): every closed buy, any hour (the live rule skips 00-05 UTC; the shadow book
  scores them anyway), by the BUY's hour; NIGHT 00-05 vs REST 06-23 of the same UTC day; qualifying nights 3+ each
  side; (a) the night median under the same day's REST on more than half, (b) the night mean under 0, (c) its 90%
  day-block interval under 0; NIGHT - REST reported. Result: the bot's exits (book.result). As registered, a coin over
  the creator-fee cut still counts (the test asks only that the entry replay bought it). Deviation: all loaded days.
- P (#157, research/pace_week_study.py): the rule's daytime buys at the BOOK's own costs (as registered). G = coins of
  the loaded day files that graduated (the curve's completing buy) in the 60 min before the buy: every graduating coin
  crosses 60% first, so the files' coins are the market's graduations (live: PumpPortal's migration feed). A buy is
  covered when its day and the day PACE_LOOKBACK_S before its hour are loaded (a file holds the graduations of its own
  coins up to 6.25 h after its day). SLOW = the bottom third by G (ties kept), the discovery's LEAD rule; the frozen
  cut G <= 40 with the forward check's HOLDS rule and the skip's gain, on all the days (not a 28-day period). Not here:
  L (launches) and G / L (the files hold only the coins that reached 60%).
- WEEKEND (#156, the same file): the same buys and costs; WEEKEND Sat/Sun UTC vs weekdays, the 90% day-block interval,
  each ISO week's weekend against its own weekdays, the LEAD rule as registered.
- V (research/busy_test.py): the certification's buys (certify.eligible: daytime, the rule's checks passed), the fixed
  sale re-netted (as registered), skip tape_vol_5m_sol >= 100.6: D = kept minus all, its within-day permutation p
  (busy_test.kept_minus_all). Deviations: every buy, not the first 800; the volume is the dataset's curve trades in the
  5 minutes before the coin's first 60% trade (the scanner's look comes 0-5 s later).
- LEVELS (#347, research/entry_level_test.py): every trigger the rule doesn't skip; 85% is the shadow trade, 87.5% and
  90% the shadow book's own variants of the same replay (1-minute candles, the fixed sale; the replay records them on
  every trigger); the look rule (at most 97%, on the curve 20 s after); per trigger, no buy = 0; 10,000 day draws
  (seed 347), Bonferroni 95% for the two. Deviation: every loaded day counts, no 28-day / 6,000-trigger stop.
- SLOTS (#344, research/slot_test.py): the certification's buys, each holding a slot from its buy to boost.slot_end
  (a never-graduate to the 2 h stop, a hybrid sale to g+30), boost.slot_replay with 1, 2, 3 and unlimited slots; each
  minus 2 slots in stakes with a 95% interval resampling days (5,000, seed 344). The registered test asks 3 vs 2 only.
- EXITS (#265): the certification's buys; the hybrid (sell at g+30 under 1.1x, else the g+300 sale: book.result) against
  the fixed 300 s sale scored the same way (second by second, else 1-minute candles), paired a buy, 90% day-block.
- W (research/week_pattern_test.py): its learn-3-use-2 blocks from the first loaded day and the owner's Mon-Wed ->
  Thu-Fri, read with its own read() (4,000 draws within blocks, p < 0.025 each). Deviation: 5 of its 43 features exist
  here (W_FEATURES); the rest need wallets, holders, replies, creator history or the 1-minute tape. tape_n_trades and
  below_peak_pct are left out: here they are the 5-minute count and a constant 0, not what the bot records.
- C (research/crowd_test.py): not run: its three signs need wallets the day files don't keep (C_NEEDS says what).

BLINDING: no day on or after 2026-10-17 is ever loaded (history_backtest.window refuses it; the loaded rows are checked
again); nothing reads the bot's journal; the replay writes a scratch journal in a temporary folder, deleted after.

  python research/history_research.py                              # every built day (research/history_backtest/raw)
  python research/history_research.py --days 2026-08-10 2026-09-06  # some of them
"""

from __future__ import annotations

import argparse
import asyncio
import bisect
import random
import shutil
import statistics as st
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))

import busy_test as bt  # noqa: E402
import entry_level_test as el  # noqa: E402
import history_backtest as hb  # noqa: E402
import night_test as nt  # noqa: E402
import pace_week_study as pw  # noqa: E402
import slot_test as sl  # noqa: E402
import week_pattern_test as wp  # noqa: E402

LABEL = "old history, reported only: not a registered test's read"
DAY = 86400.0
DRAWS, SEED = 5000, 400          # the day-block draws (pace_week_study and night_test draw 5,000)
PACE_LOOKBACK_S = 6 * 3600.0     # the hour before a buy needs the day file this far back loaded too
FROZEN_CUT = 40                  # P's cut, frozen Oct 16 (research/pace_week_study.py, RESULTS)
SLOTS = (1, 2, 3, None)
JACKPOT = 100.0
W_FEATURES = ("frac", "minutes_to_buy", "age_min", "hour", "tape_vol_5m_sol")
C_NEEDS = ("tape_buyers (distinct buyers in up to 300 curve trades before the trigger), crowd_buyers (distinct buyers "
           "in the 180 s before the buy) and farm_share (the SOL share of those buyers seen buying late on 3+ earlier "
           "coins). The day files keep no wallet: history_v2.py's curve pass reads each trade's trade_user and drops "
           "it. Needed: keep the wallet on the curve trades from 15 min before the trigger to the buy (or per coin: "
           "the buyers before the trigger and in the 180 s before the 85% buy), across every day, so the late-buyer "
           "history behind farm_share can be rebuilt in order")


def day_of(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")


def head(title: str) -> str:
    return f"\n== {title} ({LABEL})"


def ci_text(ci, digits: int = 1) -> str:
    return f"[{ci[0]:+.{digits}f}, {ci[1]:+.{digits}f}]" if ci else "[n/a]"


def block(rows: list[dict], sel, key: str = "ret", diff: bool = True, q: float = 0.05, draws: int = DRAWS,
          seed: int = SEED):
    """(point, (lo, hi) or None): the selected buys' mean minus the rest's (`diff`) or the selected buys' mean, with
    the day-block interval at the q and 1 - q quantiles. As pace_week_study.day_block / mean_block and night_test's
    intervals: draws without a side are dropped, and a difference kept on fewer than half has no interval."""
    if not rows:
        return None, None
    names = sorted({r["day"] for r in rows})
    ix = {d: i for i, d in enumerate(names)}
    d = np.array([ix[r["day"]] for r in rows], dtype=int)
    x = np.array([r[key] for r in rows], dtype=float)
    s = np.array([bool(sel(r)) for r in rows])
    n = len(names)
    if not s.any() or (diff and s.all()):
        return None, None
    sa, na = np.bincount(d[s], weights=x[s], minlength=n), np.bincount(d[s], minlength=n)
    pick = np.random.default_rng(seed).integers(0, n, size=(draws, n))
    a, an = sa[pick].sum(1), na[pick].sum(1)
    if diff:
        sb, nb = np.bincount(d[~s], weights=x[~s], minlength=n), np.bincount(d[~s], minlength=n)
        b, bn = sb[pick].sum(1), nb[pick].sum(1)
        ok = (an > 0) & (bn > 0)
        vals = np.sort(a[ok] / an[ok] - b[ok] / bn[ok])
        point = float(x[s].mean() - x[~s].mean())
    else:
        ok = an > 0
        vals = np.sort(a[ok] / an[ok])
        point = float(x[s].mean())
    if (diff and len(vals) < draws // 2) or not len(vals):   # mean_block keeps any draw with a selected buy
        return point, None
    return point, (float(vals[int(q * len(vals))]), float(vals[int((1 - q) * len(vals)) - 1]))


def side(ci) -> str:
    if ci is None:
        return "no interval"
    return "below 0" if ci[1] < 0 else "above 0" if ci[0] > 0 else "includes 0"


# ------------------------------------------------------------------------------------------------------ the buys

def buys_of(book, trades: list) -> tuple[list[dict], int]:
    """(every buy the entry replay made, at any hour, closed, as a row; the buys still open). `rule`: today's rule
    doesn't skip it (the night skip); `cert`: the certification counts it (certify.eligible, history_backtest.scored's
    buys). ret: the bot's exits at the audited costs; ret_book: the same at the book's costs; fixed: the fixed sale on
    1-minute candles, audited (V, W and C score that); ref: the fixed sale scored as the hybrid's own result was."""
    from memebot.strategy.boost import bot_would_buy

    real, c0, key = book.realistic_costs, book.costs, book.policy_key

    def net(x: float, grad: bool) -> float:
        return real.renet(c0, x, grad) if real is not None and c0 is not None else x
    rows, still_open = [], 0
    for t in trades:
        if t.no_entry:
            continue
        if not t.closed or t.exit_ts is None:
            still_open += 1
            continue
        buy, grad = t.entry_ts or t.ts, t.graduated_at is not None
        res = book.result(t)
        scored = bool(key) and t.policy_key == key and t.policy_ret_pct is not None
        tick = t.tick_ret_pct if t.tick_ret_pct is not None else t.ret_pct
        ref = t.ret_pct if t.policy_src == "candles" else tick     # boost._policy_result's own reference
        rule = not book.rule_skips(t)
        rows.append({"t": t, "mint": t.mint, "trig": t.ts, "ts": buy, "day": day_of(buy), "night": nt.is_night(buy),
                     "rule": rule, "cert": rule and bot_would_buy(t, strict=True), "grad": grad, "exit": t.exit_ts,
                     "ret": net(res, grad), "ret_book": res, "fixed": net(t.ret_pct, grad), "ref": net(ref, grad),
                     "scored": scored, "sold30": scored and (t.policy_reason or "").startswith("hybrid exit"),
                     "vol": bt.volume(t), "src": t.features.get("tape_src") or "unknown"})
    return rows, still_open


def mean(xs) -> float:
    xs = list(xs)
    return st.mean(xs) if xs else float("nan")


def pct(xs) -> str:
    """'+1.2% a buy', or 'none' for no buys."""
    xs = list(xs)
    return f"{st.mean(xs):+.1f}% a buy" if xs else "none"


# ------------------------------------------------------------------------------------------------------ sections

def night_section(rows: list[dict], still_open: int = 0) -> list[str]:
    days = nt.by_day(rows)
    qual = {d: v for d, v in sorted(days.items()) if len(v["night"]) >= nt.MIN_SIDE and len(v["rest"]) >= nt.MIN_SIDE}
    n_night = sum(len(v["night"]) for v in days.values())
    out = [head("NIGHT, #285: research/night_test.py"),
           f"  {len(rows)} buys at any hour on {len(days)} days, {n_night} at night (00-05 UTC by the buy's hour); "
           f"{len(qual)} qualifying nights ({nt.MIN_SIDE}+ buys each side; the test needs {nt.MIN_NIGHTS}); "
           f"{still_open} still open (left out)"]
    if not qual:
        return out + ["  no qualifying night: nothing to compare"]
    q_rows = [r for v in qual.values() for r in v["night"] + v["rest"]]
    below = sum(st.median(r["ret"] for r in v["night"]) < st.median(r["ret"] for r in v["rest"]) for v in qual.values())
    night = [r["ret"] for r in q_rows if r["night"]]
    rest = [r["ret"] for r in q_rows if not r["night"]]
    m, mr = st.mean(night), st.mean(rest)
    _, ci = block(q_rows, lambda r: r["night"], diff=False)
    d, dci = block(q_rows, lambda r: r["night"])
    a, b, c = below > len(qual) / 2, m < 0, ci is not None and ci[1] < 0
    grad_n = sum(r["grad"] for r in q_rows if r["night"]) / len(night)
    grad_r = sum(r["grad"] for r in q_rows if not r["night"]) / len(rest)
    out += [f"  (a) NIGHT median below the same day's REST median on {below} of {len(qual)} nights: "
            f"{'yes' if a else 'no'}",
            f"  (b) NIGHT mean {m:+.1f}% a buy over {len(night)} buys: {'below 0' if b else 'not below 0'}",
            f"  (c) its 90% day-block interval {ci_text(ci)}: {side(ci)}",
            f"  REST {mr:+.1f}% a buy over {len(rest)}; NIGHT - REST {d:+.1f} points a buy {ci_text(dci)} (90%); "
            f"graduated NIGHT {grad_n:.0%}, REST {grad_r:.0%}; NIGHT without its best buy "
            f"{mean(sorted(night)[:-1]):+.1f}%"]
    if len(qual) < nt.MIN_NIGHTS:
        reading = f"too few nights ({nt.MIN_NIGHTS} needed)"
    elif a and b and c:
        reading = "PASS (nights lose)"
    elif ci is not None and ci[0] > 0:
        reading = "NIGHTS PAY (nights make money on their own)"
    else:
        reading = "INCONCLUSIVE (nothing claimed either way)"
    if c:
        plain = f"nights lost money on their own, so the skip saved about {-m:.1f}% of a stake a skipped buy."
    elif ci is not None and ci[0] > 0:
        plain = f"nights made money on their own, so the skip cost about {m:.1f}% of a stake a skipped buy."
    else:
        plain = "the night mean's interval includes 0: these days can't say whether the skip pays."
    out += [f"  by the test's own rule these numbers would read: {reading}",
            f"  In plain English: night buys made {m:+.1f}% a buy, the same days' other buys {mr:+.1f}%; {plain}"]
    return out


def compared(ci, worse: str, better: str) -> str:
    return worse if ci and ci[1] < 0 else better if ci and ci[0] > 0 else "showed no clear difference."


def pace_rows(rows: list[dict], grads: list[float], loaded: set[str]) -> list[dict]:
    """P's buys with G (graduations in the 60 min before the buy) and whether that hour can be counted."""
    out = []
    for r in rows:
        i, j = bisect.bisect_left(grads, r["ts"] - 3600), bisect.bisect_left(grads, r["ts"])
        cov = r["day"] in loaded and day_of(r["ts"] - 3600 - PACE_LOOKBACK_S) in loaded
        out.append(dict(r, ret=r["ret_book"], G=j - i, covered=cov))
    return out


def pace_section(rows: list[dict], grads: list[float], loaded: set[str]) -> list[str]:
    prs = pace_rows(rows, grads, loaded)
    cov = [r for r in prs if r["covered"]]
    out = [head("P, the slow market, #157: research/pace_week_study.py"),
           f"  {len(prs)} daytime rule buys, {len(cov)} with the hour before them in the loaded days; results at the "
           f"book's own costs (as P registered); G = coins graduating in the 60 min before the buy, from the day files"]
    if len(cov) < 30 or len({r["day"] for r in cov}) < 5:
        return out + ["  not enough covered buys (30 on 5 days needed)"]
    gs = [r["G"] for r in cov]
    cut = pw.bottom_third(gs)
    slow = [r for r in cov if r["G"] <= cut]
    rest = [r for r in cov if r["G"] > cut]
    out.append(f"  G ranges {min(gs)}-{max(gs)} graduations an hour, median {st.median(gs):g}")
    if not slow or not rest:
        return out + [f"  every covered buy has G <= {cut}: no split"]
    point, ci = block(cov, lambda r: r["G"] <= cut)
    worse, ndays = pw.per_day_trails(cov, lambda r: r["G"] <= cut)
    lead = (ci is not None and ci[1] < 0 and point < 0 and st.mean(r["ret"] for r in slow) < 0
            and ndays > 0 and worse > ndays / 2)
    out += [f"  SLOW = the bottom third, G <= {cut:g}: " + pw.describe("SLOW", slow),
            "  " + pw.describe("REST", rest),
            f"  SLOW - REST {point:+.1f} points a buy {ci_text(ci)} (90% day-block); SLOW trails the same day's REST "
            f"on {worse} of {ndays} days with 3+ buys each",
            f"  by the discovery's own rule: {'LEAD' if lead else 'NO'}"]
    s40, r40 = [r for r in cov if r["G"] <= FROZEN_CUT], [r for r in cov if r["G"] > FROZEN_CUT]
    if s40 and r40:
        p40, c40 = block(cov, lambda r: r["G"] <= FROZEN_CUT)
        m40, g40 = block(cov, lambda r: r["G"] <= FROZEN_CUT, diff=False)
        w40, n40 = pw.per_day_trails(cov, lambda r: r["G"] <= FROZEN_CUT)
        holds = (m40 < st.mean(r["ret"] for r in r40) and m40 < 0 and n40 > 0 and w40 > n40 / 2
                 and c40 is not None and c40[1] < 0)
        gain = g40 is not None and g40[1] < 0
        reading = ("HOLDS" if holds and gain else "HOLDS, NO GAIN SHOWN" if holds else "NO")
        out += [f"  the frozen cut G <= {FROZEN_CUT}: " + pw.describe("SLOW", s40) + "; " + pw.describe("REST", r40),
                f"    SLOW - REST {p40:+.1f} {ci_text(c40)}; SLOW's own mean {m40:+.1f}% {ci_text(g40)}: {side(g40)}; "
                f"trails on {w40} of {n40} days; by the forward check's rule: {reading}"]
    else:
        out.append(f"  the frozen cut G <= {FROZEN_CUT}: every covered buy is on one side")
    s3 = sorted(gs)
    lo3, hi3 = s3[len(s3) // 3], s3[2 * len(s3) // 3]
    for name, sel in ((f"G < {lo3}", lambda r: r["G"] < lo3), (f"{lo3} <= G < {hi3}", lambda r: lo3 <= r["G"] < hi3),
                      (f"G >= {hi3}", lambda r: r["G"] >= hi3)):
        out.append("    " + pw.describe(name, [r for r in cov if sel(r)]))
    out.append(f"  In plain English: buys after a slow hour made {st.mean(r['ret'] for r in slow):+.1f}% a buy, the "
               f"rest {st.mean(r['ret'] for r in rest):+.1f}%: slow hours "
               + compared(ci, "did worse.", "did better."))
    return out


def weekend_section(rows: list[dict]) -> list[str]:
    prs = [dict(r, ret=r["ret_book"]) for r in rows]
    we, wd = [r for r in prs if pw.is_weekend(r)], [r for r in prs if not pw.is_weekend(r)]
    days_we, days_wd = {r["day"] for r in we}, {r["day"] for r in wd}
    out = [head("WEEKEND, #156: research/pace_week_study.py"),
           f"  {len(prs)} daytime rule buys on {len(days_we)} weekend days and {len(days_wd)} weekdays; results at the "
           f"book's own costs (as registered)"]
    if len(days_we) < pw.MIN_WEEKEND_DAYS or len(days_wd) < pw.MIN_WEEKDAYS:
        return out + [f"  not enough days ({pw.MIN_WEEKEND_DAYS} weekend days and {pw.MIN_WEEKDAYS} weekdays needed)"]
    point, ci = block(prs, pw.is_weekend)
    wk = pw.weeks(prs)
    pairs = [(k, st.mean(v["we"]), st.mean(v["wd"])) for k, v in wk.items() if v["ok"]]
    worse = sum(a < b for _, a, b in pairs)
    lead = (ci is not None and ci[1] < 0 and point < 0 and st.mean(r["ret"] for r in we) < 0
            and len(pairs) >= pw.MIN_WEEKS and worse > len(pairs) / 2)
    out += ["  " + pw.describe("WEEKEND", we), "  " + pw.describe("WEEKDAY", wd),
            f"  WEEKEND - WEEKDAY {point:+.1f} points a buy {ci_text(ci)} (90% day-block); each weekend vs its own "
            f"week's weekdays: worse on {worse} of {len(pairs)} whole weeks"]
    for k, v in wk.items():
        a = f"{st.mean(v['we']):+.1f}% ({len(v['we'])})" if v["we"] else "-"
        b = f"{st.mean(v['wd']):+.1f}% ({len(v['wd'])})" if v["wd"] else "-"
        out.append(f"    {k}: weekend {a}, weekdays {b}" + ("" if v["ok"] else " (not a whole week)"))
    out += [f"  by the discovery's own rule: {'LEAD' if lead else 'NO'}",
            f"  In plain English: weekend buys made {st.mean(r['ret'] for r in we):+.1f}% a buy, weekday buys "
            f"{st.mean(r['ret'] for r in wd):+.1f}%: weekends " + compared(ci, "did worse.", "did better.")]
    return out


def busy_section(rows: list[dict]) -> list[str]:
    vrows = [r for r in sorted(rows, key=lambda r: r["trig"]) if r["vol"] is not None]
    out = [head("V, the busiest coins: research/busy_test.py"),
           f"  {len(vrows)} of the certification's buys with a 5-minute volume; skip tape_vol_5m_sol >= {bt.CUT_SOL:g} "
           f"SOL; the fixed sale's result (as registered)"]
    ret = np.array([r["fixed"] for r in vrows], dtype=float)
    kept = np.array([r["vol"] < bt.CUT_SOL for r in vrows])
    if not kept.any() or kept.all():
        return out + ["  every buy is on one side of the cut: nothing to compare"]
    d, p = bt.kept_minus_all(ret, kept, np.array([r["day"] for r in vrows]))
    for lab, m in (("skipped (busy)", ~kept), ("kept", kept)):
        sub = [r for r, x in zip(vrows, m) if x]
        out.append(f"  {lab}: {int(m.sum())} buys, mean {ret[m].mean():+.1f}% a buy, graduated "
                   f"{sum(r['grad'] for r in sub) / len(sub):.0%}, jackpots "
                   f"{sum(r['fixed'] >= JACKPOT for r in sub) / len(sub):.1%}")
    reading = (f"too few buys ({bt.MIN_N} needed)" if len(vrows) < bt.MIN_N else
               "SKIP BUSY PAYS" if p < bt.P_CUT and d > 0 else "NOT SHOWN")
    out += [f"  kept minus all {d:+.2f} points a buy, p {p:.4f} (within-day permutation, one-sided)",
            f"  by the test's own rule these numbers would read: {reading}",
            f"  In plain English: skipping the busiest {int((~kept).sum())} coins would have moved the average buy by "
            f"{d:+.1f} points (busy ones {ret[~kept].mean():+.1f}%, the rest {ret[kept].mean():+.1f}%); "
            + ("more than chance would." if p < bt.P_CUT else "within what chance does.")]
    return out


def levels_section(book, trades: list, loaded: set[str]) -> list[str]:
    real, c0 = book.realistic_costs, book.costs
    rows, unresolved = [], 0
    for t in trades:
        if day_of(t.ts) not in loaded or book.rule_skips(t):
            continue
        sides = {el.BASE: el.base_side(t), **{n: el.alt_side(t, n) for n in el.ALTS}}
        if any(s is None for s in sides.values()):
            unresolved += 1
            continue
        rows.append((day_of(t.ts), sides))
    out = [head("LEVELS, #347: research/entry_level_test.py"),
           f"  {len(rows)} triggers the rule doesn't skip ({unresolved} without every level's result, left out); "
           f"85% is the shadow trade, 87.5% and 90% the shadow book's variants of the same replay; a buy counts where "
           f"the bot's look could make it (at most {el.MAX_BUY_FRAC:.0%}, on the curve {el.LOOK_S:g} s later)"]
    if not rows:
        return out + ["  no trigger: nothing to compare"]
    days = sorted({d for d, _ in rows})
    draws = el._draws(len(days))
    index = {d: i for i, d in enumerate(days)}
    base_buys = sum(s[el.BASE]["ret"] is not None and el.could_buy(s[el.BASE]) for _, s in rows)
    stats, plain = {}, []
    for name in el.ALTS:
        per_day = [[0.0, 0] for _ in days]
        for day, s in rows:
            per_day[index[day]][0] += el.value(s[name], real, c0) - el.value(s[el.BASE], real, c0)
            per_day[index[day]][1] += 1
        total = sum(x[0] for x in per_day)
        m = total / len(rows)
        dist = el.day_interval([tuple(x) for x in per_day], draws)
        lo, hi = el._quantile(dist, el.Q_LO), el._quantile(dist, el.Q_HI)
        plo, phi = el._quantile(dist, 0.025), el._quantile(dist, 0.975)
        stats[name] = (m, lo)
        a_buy = total / base_buys if base_buys else float("nan")
        out.append(f"  {el.level_name(name)} minus 85%: {m:+.2f} points a trigger [{lo:+.2f}, {hi:+.2f}] (95% for the "
                   f"two levels together, {len(days)} days resampled; plain 95% [{plo:+.2f}, {phi:+.2f}]); about "
                   f"{a_buy:+.1f} points a buy at 85%'s {base_buys} buys")
        plain.append(f"at {el.level_name(name)} made {a_buy:+.1f} points a buy"
                     + (" (better than chance)" if lo > 0 else " (worse than chance)" if hi < 0 else
                        " (within chance)"))
    out += el.level_lines(rows, days, real, c0)
    wins = [n for n, (_, lo) in stats.items() if lo > 0]
    reading = (f"{el.level_name(max(wins, key=lambda n: stats[n][0]))} AHEAD" if wins else
               "KEEP 85%" if all(m <= 0 for m, _ in stats.values()) else "INCONCLUSIVE")
    out += [f"  by the test's own rule these numbers would read: {reading}",
            "  In plain English: against buying at 85%, buying " + " and ".join(plain) + "."]
    return out


def slots_section(rows: list[dict], hold: tuple, now: float) -> list[str]:
    from memebot.strategy.boost import slot_replay

    out = [head("SLOTS, #344: research/slot_test.py"),
           f"  {len(rows)} of the certification's buys in buy order, each holding its slot to the bot's own release "
           f"(a never-graduate to the 2 h stop, a hybrid sale to g+30); the bot has 2"]
    if not rows:
        return out + ["  no buys"]
    days = sorted({r["day"] for r in rows})
    by = {id(r["t"]): r for r in rows}
    trades = [r["t"] for r in rows]
    taken = {k: slot_replay(trades, k, now, *hold) for k in SLOTS}
    stakes = {k: {d: 0.0 for d in days} for k in SLOTS}
    for k, ts in taken.items():
        for t in ts:
            r = by[id(t)]
            stakes[k][r["day"]] += r["ret"] / 100
    base = {id(t) for t in taken[2]}
    plain = []
    for k in SLOTS:
        name = "unlimited" if k is None else f"{k} slot{'s' if k > 1 else ''}"
        xs = [by[id(t)]["ret"] for t in taken[k]]
        line = (f"  {name}: {len(xs)} buys ({len(xs) / len(rows):.0%} of the rule's, {len(xs) / len(days):.1f} a day), "
                f"{sum(xs) / 100:+.2f} stakes, {pct(xs)}")
        if k != 2:
            vals = [stakes[k][d] - stakes[2][d] for d in days]
            rnd = random.Random(sl.SEED)
            draws = sorted(sum(rnd.choice(vals) for _ in vals) for _ in range(sl.DRAWS))
            lo, hi = draws[int(0.025 * sl.DRAWS)], draws[int(0.975 * sl.DRAWS) - 1]
            ids = {id(t) for t in taken[k]}
            only_k = [by[id(t)]["ret"] for t in taken[k] if id(t) not in base]
            only_2 = [by[id(t)]["ret"] for t in taken[2] if id(t) not in ids]
            line += (f"; minus 2 slots {sum(vals):+.2f} stakes [{lo:+.2f}, {hi:+.2f}] (95%, days resampled); buys only "
                     f"it takes {len(only_k)} ({pct(only_k)}), only 2 slots take {len(only_2)} ({pct(only_2)})")
            plain.append(f"{name} {sum(vals):+.1f} stakes" + (" (clear)" if lo > 0 or hi < 0 else " (within chance)"))
        out.append(line)
    out.append("  In plain English: against the bot's 2 slots, over these days: " + ", ".join(plain) + ".")
    return out


def exits_section(rows: list[dict]) -> list[str]:
    sc = [dict(r, diff=r["ret"] - r["ref"]) for r in rows if r["scored"]]
    out = [head("EXITS, #265: the hybrid at g+30 vs the fixed 300 s sale"),
           f"  {len(rows)} of the certification's buys, {len(sc)} scored under the bot's exits "
           f"({len(rows) - len(sc)} the replay couldn't score under them: left out)"]
    if not sc:
        return out + ["  nothing scored under the hybrid"]
    grads = [r for r in sc if r["grad"]]
    sold = [r for r in sc if r["sold30"]]
    d, ci = block(sc, lambda r: True, key="diff", diff=False)
    hyb, fix = mean(r["ret"] for r in sc), mean(r["ref"] for r in sc)
    out += [f"  the hybrid {hyb:+.1f}% a buy, the fixed 300 s sale {fix:+.1f}% (scored the same way); hybrid minus "
            f"fixed {d:+.2f} points a buy {ci_text(ci, 2)} (90% day-block)",
            f"  {len(grads)} graduated; the hybrid sold {len(sold)} at g+30 (under 1.1x): "
            f"{pct(r['ret'] for r in sold)} sold there against {pct(r['ref'] for r in sold)} at the 300 s sale; the "
            f"other {len(grads) - len(sold)} held to the sale",
            "  In plain English: selling the weak graduates at g+30 instead of holding them to g+300 "
            + ("helped" if ci and ci[0] > 0 else "hurt" if ci and ci[1] < 0 else "made no clear difference")
            + f" ({d:+.1f} points a buy over all buys)."]
    return out


def pattern_rows(rows: list[dict]) -> list[dict]:
    """W's rows (week_pattern_test.rows_of) with the features this data has: W_FEATURES, the rest None."""
    out = []
    for r in rows:
        t = r["t"]
        f = {k: t.features.get(k) for k in W_FEATURES}
        f["age_min"] = (t.ts - t.created_at) / 60 if t.created_at else None
        f["hour"] = datetime.fromtimestamp(t.ts, tz=timezone.utc).hour
        feats = wp.features(SimpleNamespace(features=f, frac=t.frac, entry_ts=t.entry_ts, ts=t.ts))
        feats = {k: (v if k in W_FEATURES else None) for k, v in feats.items()}
        out.append({"buy": r["ts"], "day": r["day"], "closed": True, "exit": r["exit"], "ret": r["fixed"],
                    "jack": r["fixed"] >= wp.JACKPOT, "f": feats})
    return sorted(out, key=lambda r: r["buy"])


def pattern_blocks(rows: list[dict], start: float, end: float) -> list[dict]:
    """week_pattern_test.blocks from `start` (its START is the registered window's): learn on 3 days' buys that
    closed before the use days began, use on the next 2."""
    out = []
    d = start + wp.LEARN_DAYS * DAY
    while d < end:
        learn = [r for r in rows if d - wp.LEARN_DAYS * DAY <= r["buy"] < d and r["exit"] is not None and r["exit"] < d]
        use = [r for r in rows if d <= r["buy"] < d + wp.USE_DAYS * DAY]
        pat = wp.pattern(learn)
        out.append({"from": day_of(d), "pattern": pat, "learned_on": len(learn),
                    "use": [dict(r, keep=wp.keep(r, pat)) for r in use]})
        d += wp.USE_DAYS * DAY
    return out


def pattern_section(rows: list[dict]) -> list[str]:
    prs = pattern_rows(rows)
    out = [head("W, the week's jackpot pattern: research/week_pattern_test.py"),
           f"  {len(prs)} of the certification's buys, the fixed sale's result; REDUCED: {len(W_FEATURES)} of its "
           f"{len(wp.FEATURES)} features exist here ({', '.join(W_FEATURES)})"]
    if not prs:
        return out + ["  no buys"]
    start = hb.utc(prs[0]["day"])
    bl = pattern_blocks(prs, start, hb.utc(prs[-1]["day"]) + DAY)
    use = [(i, r) for i, b in enumerate(bl) for r in b["use"]]
    verdict, lines = wp.read(use, bl)
    out += lines
    if verdict != "INSUFFICIENT":
        ret = np.array([r["ret"] for _, r in use])
        kept = np.array([r["keep"] for _, r in use])
        d = float(ret[kept].mean() - ret.mean()) if kept.any() else 0.0
        out.append(f"  by the test's own rule these numbers would read: {verdict}")
        out.append(f"  In plain English: keeping only the buys on the side the last 3 days' jackpots favoured changed "
                   f"the average by {d:+.1f} points a buy; "
                   + ("that beat chance." if verdict == "PATTERN PAYS" else "within what chance does."))
    return out


def crowd_section() -> list[str]:
    return [head("C, the crowd: research/crowd_test.py"), "  NOT RUN: its three signs need wallets: " + C_NEEDS + "."]


# ------------------------------------------------------------------------------------------------------ the read

def analyse(book, trades: list, coins: dict, loaded: set[str]) -> list[str]:
    """Every section on one replay's trades. `coins`: history_backtest.load_days' coins (their graduations give G)."""
    rows, still_open = buys_of(book, trades)
    rule = [r for r in rows if r["rule"]]
    cert = [r for r in rows if r["cert"]]
    grads = sorted(float(c["g"]) for c in coins.values() if c.get("g") is not None)
    hold = (book.curve_time_stop_s, book.hybrid_at_s, book.policy_key)
    now = max((r["exit"] for r in rows), default=0.0) + DAY
    sections = [("night", night_section(rows, still_open)), ("P", pace_section(rule, grads, loaded)),
                ("weekend", weekend_section(rule)), ("V", busy_section(cert)),
                ("levels", levels_section(book, trades, loaded)), ("slots", slots_section(cert, hold, now)),
                ("exits", exits_section(cert)), ("W", pattern_section(cert)), ("C", crowd_section())]
    out = [x for _, lines in sections for x in lines]
    out.append(head("SUMMARY: each section's plain-English line"))
    for name, lines in sections:
        plain = next((x.split("In plain English: ", 1)[1] for x in lines if "In plain English: " in x), None)
        out.append(f"  {name}: " + (plain or ("not run (needs wallets)" if name == "C" else lines[-1].strip())))
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--days", nargs=2, metavar=("FROM", "TO"),
                    help="the UTC days to read, both included (default: every built day file)")
    a = ap.parse_args(argv)
    lo, hi = a.days or (hb.FIRST_DAY, day_of(hb.LAST_TRIGGER))
    try:
        for d in (lo, hi):
            datetime.strptime(d, "%Y-%m-%d")
            hb.window(d)            # refuses a day whose data would reach the blinded window (Oct 17 on)
        if hi >= day_of(hb.BLIND_FROM):
            raise hb.Blinded(f"{hi}: on or after {day_of(hb.BLIND_FROM)} (the blinded window)")
        if lo > hi:
            raise ValueError(f"FROM {lo} is after TO {hi}")
    except (hb.Blinded, ValueError) as exc:
        print(f"REFUSED: {exc}")
        return 1
    paths = [p for p in sorted(hb.RAW.glob("day_*.json.gz")) if lo <= p.name[4:14] <= hi]
    if not paths:
        print(f"no built day files from {lo} to {hi} in {hb.RAW}: run research/history_v2.py first")
        return 1
    print(f"OLD HISTORY, REPORTED ONLY: NOT A REGISTERED TEST'S READ (no verdict file is written)\n"
          f"loading and replaying {len(paths)} days ({paths[0].name[4:14]} to {paths[-1].name[4:14]}): the slow part",
          flush=True)
    t0 = time.time()
    # Nov 16: one day in memory at a time (the reviewer's replay_paths: all 58 days at once is several GB on a
    # laptop). A first pass keeps only each coin's first 60% trade and graduation (P's G) and checks the blind.
    coins: dict[str, dict] = {}
    latest = 0.0
    for path in paths:
        day_coins, minutes, seconds = hb.load_days([path])
        for m, c in day_coins.items():
            coins.setdefault(m, {"t60": c["t60"], "g": c.get("g")})
        latest = max([latest] + [c["t60"] for c in day_coins.values()]
                     + [b[-1][0] for d in (minutes, seconds) for b in d.values() if b])
        del day_coins, minutes, seconds
    if latest >= hb.BLIND_FROM:
        print(f"REFUSED: the loaded rows reach {hb.stamp(latest)} UTC, the blinded window: nothing replayed")
        return 1
    tmp = Path(tempfile.mkdtemp(prefix="history_research_"))
    try:
        book, store = asyncio.run(hb.replay_paths(paths, str(tmp / "scratch_journal.db")))
        try:
            trades = book.all_trades()
            loaded = {p.name[4:14] for p in paths}
            rows = hb.scored(book)
            hc = getattr(book, "history_counts", {})
            print(f"{len(paths)} days, {len(coins):,} coins crossing 60%, {len(trades):,} triggers seen by the "
                  f"scanner's look, {len(rows):,} of the rule's buys scored (history_backtest.scored: mean "
                  f"{mean(r['ret'] for r in rows):+.1f}% a buy); replayed in {(time.time() - t0) / 60:.1f} min")
            if hc:
                print("  the scanner's checks: " + ", ".join(f"{k} {v:,}" for k, v in hc.items()))
            print("\n".join(analyse(book, trades, coins, loaded)))
        finally:
            store.conn.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"\n{LABEL}: the registered tests read only the bot's own journal; no verdict file was written. "
          f"({(time.time() - t0) / 60:.1f} min in all)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
