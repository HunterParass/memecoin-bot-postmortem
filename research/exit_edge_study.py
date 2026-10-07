"""Can a better exit turn the graduates' results around? (Oct 7)

About half of our rule's graduates still lose at the 300 s sale (~-18 points a trade, the biggest leak). The sale
comes after graduation, so an exit only changes graduates' trades, and the four sets of 1-second candles test it
directly. Coins: the corrected rule (holdout_check.rule_coins: 85-97% of the nominal graduation price at the +15 s
look, fill 7 s later), graduates only, before costs. Sets 1-4: data/cliff (Oct 4-5, 141 coins), cliff_oct6 (Oct 5-6,
71), cliff_oct7 (Oct 6 morning, 32), cliff_oct7b (Oct 6 afternoon-evening, 53); 297 in all, 300 s sale +17.1% mean,
+5.7% median.

Method, fixed before looking at results:
  - prices: the 1-s close at each second (the last one carried forward). A timer sale at g+t (test 1 and 3) gets
    the close at g+t; a conditional sale or stop (tests 2 and 4) decided on the close at g+k fills at the close at
    g+k+3 s (runner_exit's lag). Every sale before 300 s is also multiplied by the fill penalty measured on the
    tapes (below), never credited.
  - 13 families, 390 variants (every variant counted):
      1 fixed sale time: 10, 15, 20, 30, 45, 60, 90 ... 285, 315, 330 s (16)
      2 conditional, sell at g+t (t = 15/30/45/60/90/120 s) if, else hold to 300 s (306 in 9 families): price under /
        over x our fill; under / over x the nominal graduation price; fell / rose since the close at graduation;
        share of seconds with trades since graduation under / over x; under x the post-graduation high
      3 partial: 25 / 50 / 75% at 15-240 s, the rest at 300 s, 0.2 points for the second sale's fee (24)
      4 a trailing stop armed at g+0/15/30/60 s, 10-50% under the high since then; a stop at 0.6-0.9x our fill armed
        at the same times; both only fire if the sale fills before 300 s (44)
  - walk-forward: in each family the variant with the best min(mean gain, median gain) over the 300 s sale on sets
    1+2 is tested on 3+4, and the reverse. A family PASSES only if its picks beat the 300 s sale on both test halves
    by mean AND median.
  - chance: (a) swap null: each coin's rule and 300 s results swapped at random (no rule has an edge), the whole
    walk-forward rerun 500 times; (b) exit-time shuffle (conditional and stop families): each coin sells when another
    coin of its set would have, so the timing is kept and the information removed.
  - real fills: 51 complete trade tapes of set-2 coins (data/wallets, every trade -120..+450 s). Small sells
    (<= 0.5 SOL) stand for ours: what they got against the candle close the replay uses, by seconds after graduation;
    then each family's two picks re-priced on the 40 tape coins of the rule with those real fills on both sides
    (our sale and the 300 s sale).

Results (Oct 7):
  - Real fills: a small sell gets 0.985-0.989 of the replay's close at every time from g+0 to g+320 s (the ~1.2% pool
    fee, already in our costs); real / replay by landing time 0.989 (0-30 s), 0.986 (30-60), 0.985 (60-90), 0.987
    (280-320). So the measured early-sale penalty is 0-0.2 points. Sells at g+30-90 s of any size got 0.993 of their
    own second's close but 0.954 of the close 3 s before: the flippers' losses are the price falling under them, which
    the replay's 3 s lag already charges (a sale landing at g+30-60 s: the close then is 1.0 point under the decision
    price, vs +0.2 at 300 s).
  - Test 1, fixed times (mean / median / w/o best 2%, half 1+2 | half 3+4): 300 s +19.8 / +7.4 / +10.9 | +10.5 /
    +3.1 / +4.2; 15 s +15.4 / +13.2 / +13.9 | +18.0 / +14.1 / +16.0; 30 s +16.4 / +14.3 / +14.6 | +17.3 / +15.3 /
    +14.5; 60 s +12.9 / +11.9 / +10.6 | +15.3 / +10.9 / +10.8; 120 s +11.8 / +7.9 / +7.3 | +12.7 / +10.3 / +5.9;
    240 s +18.4 / +7.6 / +10.5 | +14.5 / +10.1 / +8.1; 330 s +21.2 / +7.3 / +9.2 | +13.9 / +5.8 / +7.3. Walk-forward:
    1+2 picks 285 s (3+4: +1.6 mean, +2.7 median), 3+4 picks 10 s (1+2: -4.4 mean, +5.9 median): fail.
  - Walk-forward, all families: 1 of 13 passes: "sell at g+15 s (filled +3 s) if under 1.1x the graduation price,
    else hold to 300 s" (picked in both directions; test gains 3+4 +3.6 mean / +2.2 median, 1+2 +0.6 / +0.9; sells
    ~65% of coins). Chance: swap null 1.66 families pass on average (P(>= 1) = 0.58), exit-time shuffle 0.91 (P(>= 1)
    = 0.58). It is a knife edge: 1.0x and 1.05x at 15 s lose on the median on 3 of the 4 sets, 1.1x at 30 s on set 2
    (and on the mean on sets 1-2), 1.1x at 45-120 s on 2-4 sets; the near-identical "fell since the close at
    graduation" family loses on the median on 3 of 4 sets; one more point off early sales and it fails; on the 40
    tape coins its median is -2.2 (candles) / -1.9 (real fills). Not a winner.
  - Everything else fails on a test half, mostly the same way: a rule that sells most coins in the first 15-90 s
    gains on the median and loses on the mean in half 1+2 (Oct 4-5's jackpots). Stops lose: the stop under our fill
    on both measures in both halves, the trailing stop on the median in 3+4 and the mean in 1+2 (graduates' dips come
    back). In-sample (all 297 coins) the best of the 390 variants ("over 1.1x the graduation price at 45 s") shows
    +1.4 mean / +16.2 median: what selection alone finds.
  - Real-fill check of the picks on the 40 tape coins: real-fill gains match the candles within ~1-2 points on the
    mean and ~0-3 on the median in every case (e.g. sell at 10 s: candles -5.8 / +3.5, real -4.9 / +4.6).
  - The early sale's trade-off (descriptive): selling at g+15-30 s instead of 300 s raises the median on all four
    sets (+5 to +19 points; pooled at 30 s +8.9, 90% CI +3.6 to +12.6), and the mean on sets 2-4 (+5 to +8) but not
    set 1 (-8 to -10); pooled mean -0.5 to -1.1 (90% CI about -8 to +6). Losers 44% -> 24-26% (their cost -18.1 ->
    -2.5 to -4.1 points a trade), 2x+ 10.1% -> 0.7%, spread (sd) 82 -> 24-30 points. Same expected value, far less
    lottery: it trades the jackpots for the losers. It doesn't pass, and it doesn't change the break-even after costs.

Nothing beats the 300 s sale out of sample. exit_after_s stays at 300. What's left to measure on our own trades:
the report's "selling at other times after graduation" line (#210) could add 15 and 30 s; and with the same mean
but a third of the spread, a bankroll run on the 30 s distribution would show whether the kill switch trips less.

  python research/exit_edge_study.py            # ~20 s; --reps 1000 for tighter chance counts
"""

from __future__ import annotations

import argparse
import bisect
import json
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))
from holdout_check import rule_coins  # noqa: E402

SETS = (("1", "data/cliff"), ("2", "data/cliff_oct6"), ("3", "data/cliff_oct7"), ("4", "data/cliff_oct7b"))
TAPES, TAPE_SET = "data/wallets", "data/cliff_oct6"      # complete trade tapes, -120..+450 s, of set-2 coins
SALE = 300            # the bot's sale, seconds after graduation
H = 340               # price paths kept to g+H
D = 3                 # a conditional sale fills D s after the price that set it off (runner_exit's lag)
SMALL_SELL = 0.5      # sells of at most this many SOL stand for our own sale on the tapes
EXTRA_TX = 0.002      # a partial exit's second sale: ~0.0001 SOL fixed fee on a ~0.05 SOL trade
STRESS = 0.01         # stress test: one more point off every sale before 300 s
GAP_BUCKETS = ((0, 30), (30, 60), (60, 90), (90, 120), (120, 200), (200, 280), (280, 320), (320, H + 1))
REF_BUCKET = (280, 320)

FIXED_T = (10, 15, 20, 30, 45, 60, 90, 120, 150, 180, 210, 240, 270, 285, 315, 330)
PARTIAL_F = (0.25, 0.5, 0.75)
PARTIAL_T = (15, 30, 45, 60, 90, 120, 180, 240)
COND_T = (15, 30, 45, 60, 90, 120)
ARM_T = (0, 15, 30, 60)


# ---------------------------------------------------------------------------------------------- data

def load_coins() -> dict:
    """The corrected rule's graduates of the four sets as arrays: R[i, k] = 1-s close at g+k / our fill (k = 0..H,
    the last close carried forward), A[i, k] = a candle (trades) in second g+k, the fill's level (fill / nominal
    graduation price), the set, and the 300 s sale."""
    rows, Rs, As = [], [], []
    for sid, folder in SETS:
        for r in rule_coins(ROOT / folder):
            d = json.loads((ROOT / folder / f"{r['mint']}.json").read_text())
            cs = sorted({c[0]: c for c in d["candles"]}.values())
            ts = [c[0] for c in cs]

            def at(t: float) -> float | None:
                i = bisect.bisect_right(ts, t) - 1
                return cs[i][2] if i >= 0 else None
            g, e = r["g"], at(r["te"])
            path = [at(g + k) / e for k in range(H + 1)]
            assert abs(path[SALE] - r["sale"]) < 1e-9
            have = {int(c[0] - g) for c in cs if 0 < c[0] - g <= H}
            rows.append({"mint": r["mint"], "set": sid, "g": g, "e": e, "level": r["level"], "cs": cs})
            Rs.append(path)
            As.append([k in have for k in range(H + 1)])
    return {"rows": rows, "R": np.array(Rs), "A": np.array(As), "level": np.array([x["level"] for x in rows]),
            "set": np.array([x["set"] for x in rows]), "base": np.array(Rs)[:, SALE]}


def at_close(cs: list, ts: list, t: float) -> float:
    return cs[max(bisect.bisect_right(ts, t) - 1, 0)][2]


def load_tapes(coins: dict) -> list[dict]:
    """Every complete tape, with its candles and its small sells' prices by second."""
    out = []
    by_mint = {r["mint"]: i for i, r in enumerate(coins["rows"])}
    for f in sorted((ROOT / TAPES).glob("*.json")):
        d = json.loads(f.read_text())
        cf = ROOT / TAPE_SET / f"{d['mint']}.json"
        if not d.get("complete") or not cf.exists():
            continue
        cs = sorted({c[0]: c for c in json.loads(cf.read_text())["candles"]}.values())
        sells: dict[int, list] = defaultdict(list)
        all_sells = []
        for t in d["trades"]:
            if t["is_buy"] or t["tokens"] <= 0 or t["sol"] <= 0:
                continue
            all_sells.append((t["ts"], t["sol"], t["sol"] / t["tokens"]))
            if t["sol"] <= SMALL_SELL:
                sells[int(t["ts"])].append(t["sol"] / t["tokens"])
        out.append({"mint": d["mint"], "g": d["g"], "cs": cs, "ts": [c[0] for c in cs], "sells": sells,
                    "all_sells": all_sells, "rule_i": by_mint.get(d["mint"])})
    return out


def real_fill(tp: dict, k: int) -> tuple[float, bool]:
    """What a small seller got for a sale landing at g+k: the median small sell in that second and the next, else the
    first small sell in the 10 s after, else the candle close less the typical sell gap (flagged)."""
    g = int(tp["g"])
    v = tp["sells"].get(g + k, []) + tp["sells"].get(g + k + 1, [])
    if v:
        return st.median(v), True
    for j in range(k + 2, k + 11):
        if tp["sells"].get(g + j):
            return st.median(tp["sells"][g + j]), True
    return at_close(tp["cs"], tp["ts"], g + k) * 0.9876, False


# ---------------------------------------------------------------------------------------------- the fill check

def fill_gaps(tapes: list[dict]) -> tuple[np.ndarray, list[str]]:
    """Real small-sell prices against the candle close the replay uses, by seconds after graduation. Returns the
    penalty multiplier for a sale landing at g+k (k = 0..H): the bucket's mean gap over the 280-320 s bucket's,
    capped at 1 (an early sale never gets a better fill than the 300 s sale), and the report lines."""
    same, dec_real, dec_cand, gap = (defaultdict(list) for _ in range(4))
    flippers = defaultdict(list)
    for tp in tapes:
        g, cs, ts = tp["g"], tp["cs"], tp["ts"]
        for t, sol, px in tp["all_sells"]:          # every sell against the close of its own second
            x = t - g
            for b in GAP_BUCKETS:
                if b[0] <= x < b[1] and sol <= SMALL_SELL:
                    same[b].append(px / at_close(cs, ts, t))
            if 30 <= x < 90:
                flippers["all"].append(px / at_close(cs, ts, t))
                flippers["3 s before"].append(px / at_close(cs, ts, t - D))
        for k in range(5, 330):                      # our sale decided at g+k on the close then, landing at g+k+D
            v = tp["sells"].get(int(g) + k + D, []) + tp["sells"].get(int(g) + k + D + 1, [])
            if not v:
                continue
            real, dec, cand = st.median(v), at_close(cs, ts, g + k), at_close(cs, ts, g + k + D)
            for b in GAP_BUCKETS:
                if b[0] <= k + D < b[1]:
                    dec_real[b].append(real / dec)
                    dec_cand[b].append(cand / dec)
                    gap[b].append(real / cand)
    lines = [f"{len(tapes)} complete tapes (set 2); small sells (<= {SMALL_SELL} SOL) stand for our sale",
             "  landing at g+   | each small sell / close of its second | sale decided D s earlier: real / decision,"
             " replay (close at landing) / decision, real / replay"]
    ref = st.mean(gap[REF_BUCKET])
    pen = np.ones(H + 1)
    for b in GAP_BUCKETS:
        lines.append(f"  {b[0]:3d}-{b[1]:3d} s      |  n {len(same[b]):5d}  median {st.median(same[b]):.4f}  mean "
                     f"{st.mean(same[b]):.4f}   |  n {len(gap[b]):4d}  {st.mean(dec_real[b]):.4f} / "
                     f"{st.mean(dec_cand[b]):.4f} / {st.mean(gap[b]):.4f} (median {st.median(gap[b]):.4f})")
        pen[b[0]:min(b[1], H + 1)] = min(1.0, st.mean(gap[b]) / ref)
    lines.append(f"  sells at g+30-90 s (any size, n {len(flippers['all'])}): mean {st.mean(flippers['all']):.4f} of "
                 f"their second's close, {st.mean(flippers['3 s before']):.4f} of the close {D} s before")
    lines.append("  penalty used for a sale landing at g+k (x the candle close, relative to the 300 s sale): "
                 + ", ".join(f"{b[0]}-{b[1]} s {pen[b[0]]:.4f}" for b in GAP_BUCKETS))
    return pen, lines


# ---------------------------------------------------------------------------------------------- the rules

def build_rules(c: dict, pen: np.ndarray, extra: float = 0.0) -> list[dict]:
    """Every pre-registered rule variant. A variant is {family, test, label, r (value a coin, x our buy), tau
    (decision second of an early sale, -1 = held to 300 s; None for unconditional rules), V (value of an early sale
    decided at second k, for the permutation null)}. `extra` is taken off every sale before 300 s (stress test)."""
    R, A, level, base = c["R"], c["A"], c["level"], c["base"]
    n = len(base)
    early = np.where(np.arange(H + 1) < SALE, extra, 0.0)
    Vt = R * pen - early                                         # timer sale at g+k (no reaction lag, as at 300 s)
    V = np.full((n, H + 1), np.nan)
    V[:, :H + 1 - D] = (R * pen - early)[:, D:]                  # decided at g+k, filled at g+k+D
    out: list[dict] = []
    for t in FIXED_T:
        out.append({"family": "fixed sale time", "test": 1, "label": f"sell at {t} s", "r": Vt[:, t], "tau": None})
    for f in PARTIAL_F:
        for t in PARTIAL_T:
            out.append({"family": "partial exit", "test": 3, "label": f"{f:.0%} at {t} s, rest at 300 s",
                        "r": f * Vt[:, t] + (1 - f) * base - EXTRA_TX, "tau": None})

    def cond(family: str, label: str, t: int, mask: np.ndarray) -> None:
        tau = np.where(mask, t, -1)
        out.append({"family": family, "test": 2, "label": f"{label} at {t} s", "tau": tau, "V": V,
                    "r": np.where(mask, V[:, t], base)})
    for t in COND_T:
        p = R[:, t]
        for x in (0.7, 0.8, 0.9, 0.95, 1.0, 1.05, 1.1):
            cond("below our fill", f"< {x:g}x fill", t, p < x)
        for x in (1.0, 1.1, 1.2, 1.3, 1.5, 2.0):
            cond("above our fill", f"> {x:g}x fill", t, p > x)
        for x in (0.8, 0.9, 0.95, 1.0, 1.05, 1.1):
            cond("below graduation price", f"< {x:g}x grad. price", t, p * level < x)
        for x in (1.0, 1.1, 1.2, 1.3, 1.5, 2.0):
            cond("above graduation price", f"> {x:g}x grad. price", t, p * level > x)
        for x in (0.8, 0.9, 0.95, 1.0, 1.05):
            cond("fell since graduation", f"< {x:g}x close at g", t, p / R[:, 0] < x)
        for x in (1.05, 1.1, 1.2, 1.3, 1.5):
            cond("rose since graduation", f"> {x:g}x close at g", t, p / R[:, 0] > x)
        busy = A[:, 1:t + 1].mean(1)
        for x in (0.2, 0.3, 0.4, 0.5, 0.6):
            cond("quiet (seconds with trades)", f"< {x:.0%} of seconds traded", t, busy < x)
        for x in (0.5, 0.6, 0.7, 0.8, 0.9):
            cond("busy (seconds with trades)", f"> {x:.0%} of seconds traded", t, busy > x)
        drop = p / R[:, :t + 1].max(1)
        for x in (0.6, 0.7, 0.8, 0.85, 0.9, 0.95):
            cond("off the post-graduation high", f"< {x:g}x the high", t, drop < x)

    last = SALE - D                                              # the last second whose sale fills before 300 s
    for a in ARM_T:
        seg = R[:, a:last]
        run = np.maximum.accumulate(seg, axis=1)
        for x in (0.1, 0.15, 0.2, 0.25, 0.3, 0.4, 0.5):
            hit = seg <= (1 - x) * run
            tau = np.where(hit.any(1), a + hit.argmax(1), -1)
            out.append({"family": "trailing stop", "test": 4, "label": f"{x:.0%} trailing, armed at {a} s",
                        "tau": tau, "V": V, "r": np.where(tau >= 0, V[np.arange(n), np.maximum(tau, 0)], base)})
        for x in (0.6, 0.7, 0.8, 0.9):
            hit = seg <= x
            tau = np.where(hit.any(1), a + hit.argmax(1), -1)
            out.append({"family": "stop under our fill", "test": 4, "label": f"< {x:g}x fill, armed at {a} s",
                        "tau": tau, "V": V, "r": np.where(tau >= 0, V[np.arange(n), np.maximum(tau, 0)], base)})
    return out


# ---------------------------------------------------------------------------------------------- statistics

def summary(x: np.ndarray) -> tuple[float, float, float]:
    """(mean, median, mean without the best 2%) in points, of value multiples x."""
    s = np.sort(x)
    keep = max(1, int(len(s) * 0.98))
    return (s.mean() - 1) * 100, (np.median(s) - 1) * 100, (s[:keep].mean() - 1) * 100


def walk_forward(rule: np.ndarray, base: np.ndarray, halves: tuple[np.ndarray, np.ndarray]) -> dict:
    """rule (variants, reps, coins), base broadcastable to it. In each direction the variant with the best
    min(mean gain, median gain) over the 300 s sale on the training half is taken to the other half. Gains in points.
    Returns per direction (pick, train score, test mean gain, test median gain), and the pass mask (reps): gains > 0
    on both test halves, mean and median."""
    base = np.broadcast_to(base, rule.shape)
    res, ok = {}, None
    for name, tr, te in (("A", halves[0], halves[1]), ("B", halves[1], halves[0])):
        def gains(m):
            dm = (rule[..., m].mean(-1) - base[..., m].mean(-1)) * 100
            dd = (np.median(rule[..., m], -1) - np.median(base[..., m], -1)) * 100
            return dm, dd
        dm, dd = gains(tr)
        score = np.minimum(dm, dd)
        pick = score.argmax(0)
        ar = np.arange(rule.shape[1])
        tm, td = gains(te)
        res[name] = (pick, score[pick, ar], tm[pick, ar], td[pick, ar])
        p = (tm[pick, ar] > 0) & (td[pick, ar] > 0)
        ok = p if ok is None else ok & p
    res["pass"] = ok
    return res


def families(rules: list[dict]) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for r in rules:
        out.setdefault(r["family"], []).append(r)
    return out


def boot_gain(x: np.ndarray, b: np.ndarray, reps: int = 2000, seed: int = 7) -> tuple:
    """90% intervals of the mean and median gain over the 300 s sale, coins resampled."""
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(x), (reps, len(x)))
    dm = (x[idx].mean(1) - b[idx].mean(1)) * 100
    dd = (np.median(x[idx], 1) - np.median(b[idx], 1)) * 100
    return tuple(np.percentile(dm, [5, 95])), tuple(np.percentile(dd, [5, 95]))


# ---------------------------------------------------------------------------------------------- report

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=500, help="null repetitions")
    ap.add_argument("--seed", type=int, default=1)
    args = ap.parse_args()
    c = load_coins()
    sets, base, n = c["set"], c["base"], len(c["base"])
    halves = (np.isin(sets, ["1", "2"]), np.isin(sets, ["3", "4"]))
    hname = ("1+2", "3+4")

    print(f"== THE COINS: the corrected rule's graduates (holdout_check.rule_coins), 1-s closes, before costs; "
          f"sale at {SALE} s as the baseline")
    for sid, folder in SETS:
        m = sets == sid
        mn, md, tr = summary(base[m])
        print(f"   set {sid} ({folder}): {m.sum():3d} coins, mean {mn:+.1f}%, median {md:+.1f}%, w/o best 2% "
              f"{tr:+.1f}%, losers {np.mean(base[m] < 1):.0%}")
    for h, m in zip(hname, halves):
        mn, md, tr = summary(base[m])
        print(f"   half {h}: {m.sum()} coins, mean {mn:+.1f}%, median {md:+.1f}%, w/o best 2% {tr:+.1f}%")
    mn, md, tr = summary(base)
    print(f"   all: {n} coins, mean {mn:+.1f}%, median {md:+.1f}%, w/o best 2% {tr:+.1f}%")

    print("\n== REAL FILLS ON THE TAPES")
    tapes = load_tapes(c)
    pen, lines = fill_gaps(tapes)
    print("\n".join("   " + x for x in lines))

    rules = build_rules(c, pen)
    fam = families(rules)

    print("\n== TEST 1: FIXED SALE TIMES (a timer sale at g+t, the close then x the fill penalty), points a trade")
    print("   t      | half 1+2: mean / median / w/o best 2%  | half 3+4: mean / median / w/o best 2% | all: gain over "
          "300 s, mean [90%] / median [90%]")
    for r in fam["fixed sale time"][:-2] + [{"label": f"sell at {SALE} s", "r": base}] + fam["fixed sale time"][-2:]:
        parts = []
        for m in halves:
            mn, md, tr = summary(r["r"][m])
            parts.append(f"{mn:+6.1f} / {md:+6.1f} / {tr:+6.1f}")
        (lm, hm), (ld, hd) = boot_gain(r["r"], base)
        g_m, g_d = (r["r"].mean() - base.mean()) * 100, (np.median(r["r"]) - np.median(base)) * 100
        print(f"   {r['label'][8:]:>6} | {parts[0]:>26}            | {parts[1]:>26}           | {g_m:+5.1f} "
              f"[{lm:+5.1f}, {hm:+5.1f}] / {g_d:+5.1f} [{ld:+5.1f}, {hd:+5.1f}]")

    print("\n== WALK-FORWARD, every family: pick the variant with the best min(mean gain, median gain) over the 300 s "
          "sale on one half, test it on the other (gains in points a trade; PASS = both test halves, mean and median)")
    observed = {}
    n_var = 0
    for name, vs in fam.items():
        n_var += len(vs)
        rule = np.stack([v["r"] for v in vs])[:, None, :]
        wf = walk_forward(rule, base[None, None, :], halves)
        observed[name] = wf
        print(f"   [{vs[0]['test']}] {name} ({len(vs)} variants): {'PASS' if wf['pass'][0] else 'fail'}")
        for d, (tr, te) in (("A", (0, 1)), ("B", (1, 0))):
            pick, sc, tm, td = (x[0] for x in wf[d])
            v = vs[pick]
            sold = "" if v["tau"] is None else f", sells early {np.mean(v['tau'][halves[te]] >= 0):.0%} of test coins"
            trim = summary(v["r"][halves[te]])[2] - summary(base[halves[te]])[2]
            print(f"       train {hname[tr]} -> {v['label']:<40} train score {sc:+5.1f} | test {hname[te]}: mean "
                  f"{tm:+5.1f}, median {td:+5.1f}, w/o best 2% {trim:+5.1f}{sold}")
    n_pass = sum(bool(w["pass"][0]) for w in observed.values())
    print(f"   {n_pass} of {len(fam)} families pass; {n_var} variants tried in all")

    # in-sample: the best variant on all four sets, to show what selection alone can find
    best = max(rules, key=lambda v: min((v["r"].mean() - base.mean()), (np.median(v["r"]) - np.median(base))))
    print(f"   in-sample (all {n} coins) the best variant of all {n_var}: {best['family']}: {best['label']}, mean gain "
          f"{(best['r'].mean() - base.mean()) * 100:+.1f}, median gain {(np.median(best['r']) - np.median(base)) * 100:+.1f}"
          f" points")

    # ------------------------------------------------------------------ chance
    rng = np.random.default_rng(args.seed)
    R = args.reps
    print(f"\n== CHANCE ({R} repetitions of the whole walk-forward)")
    swap = rng.random((R, n)) < 0.5
    counts = np.zeros(R, int)
    per_fam = {}
    for name, vs in fam.items():
        rv = np.stack([v["r"] for v in vs])[:, None, :]
        r2 = np.where(swap[None], base[None, None, :], rv)
        b2 = np.where(swap[None], rv, base[None, None, :])
        p = walk_forward(r2, b2, halves)["pass"]
        per_fam[name] = p.mean()
        counts += p
    print(f"   swap null (each coin's rule and 300 s results swapped at random: no rule has an edge): families "
          f"passing a repetition mean {counts.mean():.2f}, 95th pct {np.percentile(counts, 95):.0f}; "
          f"P(>= {n_pass} pass) = {np.mean(counts >= n_pass):.2f}; per family "
          + ", ".join(f"{k} {v:.0%}" for k, v in per_fam.items()))
    perm = np.tile(np.arange(n), (R, 1))
    for sid, _ in SETS:
        idx = np.flatnonzero(sets == sid)
        for k in range(R):
            perm[k, idx] = rng.permutation(idx)
    cfam = {k: v for k, v in fam.items() if v[0]["tau"] is not None}
    counts2 = np.zeros(R, int)
    per_fam2 = {}
    n_cpass = sum(bool(observed[k]["pass"][0]) for k in cfam)
    for name, vs in cfam.items():
        rv = []
        for v in vs:
            tau = v["tau"][perm]                                         # coin i gets coin perm(i)'s exit time
            val = v["V"][np.arange(n)[None, :], np.maximum(tau, 0)]
            rv.append(np.where(tau >= 0, val, base[None, :]))
        p = walk_forward(np.stack(rv), base[None, None, :], halves)["pass"]
        per_fam2[name] = p.mean()
        counts2 += p
    print(f"   exit-time shuffle (each coin sells when another coin of its set would have: same timing, no "
          f"information) over the {len(cfam)} conditional and stop families: passing mean {counts2.mean():.2f}, "
          f"95th pct {np.percentile(counts2, 95):.0f}; observed {n_cpass}, P(>= observed) = "
          f"{np.mean(counts2 >= n_cpass):.2f}; per family "
          + ", ".join(f"{k} {v:.0%}" for k, v in per_fam2.items()))

    # ------------------------------------------------------------------ the passes, up close
    by = {(v["family"], v["label"]): v for v in rules}

    def per_set(v: np.ndarray) -> str:
        return "  ".join(f"set {sid} {(v[sets == sid].mean() - base[sets == sid].mean()) * 100:+5.1f} / "
                         f"{(np.median(v[sets == sid]) - np.median(base[sets == sid])) * 100:+5.1f}" for sid, _ in SETS)
    for name, w in observed.items():
        if not w["pass"][0]:
            continue
        v = fam[name][int(w["A"][0][0])]
        fam_, lab = v["family"], v["label"]
        print(f"\n== THE PASS UP CLOSE: {fam_}: {lab}; gain over 300 s by set, mean / median, and its neighbours")
        t = int(lab.split(" at ")[-1].split(" s")[0])
        for (f2, l2), v2 in by.items():
            if f2 in (fam_, "fell since graduation") and l2.endswith(f" at {t} s") or (f2 == fam_ and l2 == lab):
                print(f"   {f2}: {l2:<26} {per_set(v2['r'])}")
        for t2 in COND_T:
            l2 = lab.replace(f" at {t} s", f" at {t2} s")
            if t2 != t and (fam_, l2) in by:
                print(f"   {fam_}: {l2:<26} {per_set(by[(fam_, l2)]['r'])}")

    # ------------------------------------------------------------------ the early sale's trade-off
    print("\n== THE EARLY SALE'S TRADE-OFF (descriptive, not a rule): a timer sale right after graduation vs 300 s")
    for t in (10, 15, 20, 30, 45, 60):
        print(f"   sell at {t:2d} s, gain mean / median: {per_set(by[('fixed sale time', f'sell at {t} s')]['r'])}")
    for t in (15, 30, SALE):
        x = base if t == SALE else by[("fixed sale time", f"sell at {t} s")]["r"]
        print(f"   sale at {t:3d} s: losers {np.mean(x < 1):.0%} (their loss {np.minimum(x - 1, 0).mean() * 100:+.1f} "
              f"points a trade), 2x+ {np.mean(x >= 2):.1%}, under 0.5x {np.mean(x < 0.5):.1%}, spread (sd) "
              f"{x.std() * 100:.0f} points, mean {(x.mean() - 1) * 100:+.1f}%, median {(np.median(x) - 1) * 100:+.1f}%")

    # ------------------------------------------------------------------ stress
    stress = families(build_rules(c, pen, STRESS))
    sp = [k for k, vs in stress.items()
          if walk_forward(np.stack([v["r"] for v in vs])[:, None, :], base[None, None, :], halves)["pass"][0]]
    nopen = families(build_rules(c, np.ones(H + 1)))
    np_ = [k for k, vs in nopen.items()
           if walk_forward(np.stack([v["r"] for v in vs])[:, None, :], base[None, None, :], halves)["pass"][0]]
    print(f"\n== SENSITIVITY: no fill penalty at all: {len(np_)} pass {np_}; one more point off every early sale: "
          f"{len(sp)} pass {sp}")

    # ------------------------------------------------------------------ real fills on the tapes
    print(f"\n== REAL-FILL CHECK: each family's two picks on the {sum(tp['rule_i'] is not None for tp in tapes)} tape "
          f"coins of the rule (set 2), candle replay vs what small sellers really got at the same seconds (both "
          f"sides real: our sale and the 300 s sale), gains over the 300 s sale in points")
    tp_rule = [tp for tp in tapes if tp["rule_i"] is not None]
    fb = 0
    base_real = []
    for tp in tp_rule:
        px, ok = real_fill(tp, SALE)
        fb += not ok
        base_real.append(px / c["rows"][tp["rule_i"]]["e"])
    base_real = np.array(base_real)
    ii = np.array([tp["rule_i"] for tp in tp_rule])
    for name, vs in fam.items():
        seen = set()
        for d in ("A", "B"):
            v = vs[int(observed[name][d][0][0])]
            if v["label"] in seen:
                continue
            seen.add(v["label"])
            real = []
            for j, tp in enumerate(tp_rule):
                i = tp["rule_i"]
                e = c["rows"][i]["e"]
                if v["tau"] is not None:
                    k = int(v["tau"][i])
                    if k < 0:
                        real.append(base_real[j])
                        continue
                    px, ok = real_fill(tp, k + D)
                    fb += not ok
                    real.append(px / e)
                else:
                    t = int(v["label"].split(" at ")[1].split(" s")[0])
                    f = 1.0 if name == "fixed sale time" else float(v["label"].split("%")[0]) / 100
                    px, ok = real_fill(tp, t)
                    fb += not ok
                    real.append(f * px / e + (1 - f) * base_real[j] - (EXTRA_TX if f < 1 else 0))
            real = np.array(real)
            cand = v["r"][ii]
            print(f"   {name}: {v['label']:<40} candles mean {(cand.mean() - base[ii].mean()) * 100:+5.1f} median "
                  f"{(np.median(cand) - np.median(base[ii])) * 100:+5.1f} | real fills mean "
                  f"{(real.mean() - base_real.mean()) * 100:+5.1f} median "
                  f"{(np.median(real) - np.median(base_real)) * 100:+5.1f}")
    print(f"   (300 s sale on these coins: candles mean {(base[ii].mean() - 1) * 100:+.1f}%, real "
          f"{(base_real.mean() - 1) * 100:+.1f}% incl. the ~1.2% pool fee; {fb} fills fell back to the candle)")


if __name__ == "__main__":
    main()
