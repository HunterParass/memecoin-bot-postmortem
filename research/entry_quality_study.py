"""Is "steady vs choppy at the buy" (Ideas #262 / #274) real? And the report's other entry lines (Oct 10)

Question. The home PC's report (14 days, 87 shadow trades with the feature) splits our buys by
memebot.strategy.boost.off_high_pct (how far the last 1-minute close sat under the highest 1-minute close of the 30
minutes before the buy; "steady" = within STEADY_CUT_PCT = 1.5%): steady +16.8% a trade, 95% graduated (56);
choppy -11.2%, 84% graduated (31). The October replay quoted next to it (graduates only) had steady +20% / choppy
+5%. Should #274 (half size on choppy coins) or a skip follow? And are the report's other lines (entry level 91-94%
-13% a trade; coin age 2 h+ -18%) anything?

Data (local only, nothing downloaded):
  A  the 272 October graduates the bot's full rule buys (research/skip_oct_study.bought: longwin V4 on 1-s candles;
     sets cliff / cliff_oct6 / cliff_oct7); trade = sale / buy at g+300 (the 120-min time stop for the few held
     longer). GRADUATES ONLY. NOT independent of the feature: research/entry_edge_study.py found the steady line
     (cut "~1.5%") on these same sets, on 1-s closes at the look, so A can only check that the bot's own
     definition carries it, not prove it
  W  the 21 live watch folders, Oct 6-8 (research/nongrad_study.replay, the bot's rule at the nominal graduation
     price; a coin in two watches counted once, at its earliest 85% crossing; the scan's coins; no small-buy skip,
     as the bot runs now): 54 buys, 45 graduated, never-graduates at their 120-min time stop. W-fresh = watch3+
     (34 buys): entry_edge_study and risk_reward_study read only data/nongrad + watch2, so W-fresh is the only
     data here never looked at for this feature

The feature, three ways (all from 1-minute closes built from the 1-s candles, minute = [T, T+60) as pump.fun's
candles; checked: the 1-min candle's close is the last 1-s close in [T, T+60) on 65 of 65 overlapping minutes):
  BOT    off_high_pct(candles, fill time), the function itself. Its last candle is the minute that CONTAINS the
         buy, and that minute closes after the buy: up to 59 s of the trade's own future is in the feature. In the
         shadow book it is worse: replay_variant's entry_ts is the start of a 1-minute candle (entry_on_close), so
         the "last close" is the price a full minute after the buy
  CLEAN  no future: the closes of complete minutes in the 30 min before the buy plus the price at the buy. The
         only version the engine could use to size a buy (#274)
  LA60   CLEAN measured 60 s after the buy (the price a minute later against the 30-min high): the shadow book's
         timing, to see how much the live line's split can come from the minute after the buy
  At least 5 closes in the window, as off_high_pct (else no feature: left out of the split, bought full size in
  the policies). Window coverage: A reaches creation (1-min candles before the 1-s window); W's candles start up to
  30 min before the first sighting, so for some buys the start of the 30-min window is missing (counted)

Pre-registered (fixed before any number below was computed):
  PRIMARY   steady (off <= 1.5%) vs choppy, BOT definition:
            (a) A: mean trade steady minus choppy, bootstrap 90% CI (coins resampled), per set and pooled; medians.
                "Holds" if the pooled CI is above 0 and 2+ of 3 sets agree in sign
            (b) W: graduation share per side (Wilson 95%, Fisher exact two-sided p) and the mean trade of every buy,
                never-graduates included (bootstrap 90% CI of the difference); W-fresh shown on its own
            The same two tests on CLEAN (the decision-relevant one) and LA60 are pre-registered checks, not extra
            chances to win: a split that lives in BOT / LA60 but not CLEAN is lookahead, not an entry signal
  POLICIES  on A and W, BOT and CLEAN: buy all / skip choppy / half size on choppy. Per coin (a skip counts 0, half
            size half the trade) and total in stakes, before costs and after a 4.6% round trip (audited, Ideas
            #268) charged on the size actually bought
  CUTS      0.5 / 1 / 1.5 / 3 / 5% shown on both sets as a check on the shape, NOT to choose a cut (choosing on
            the data that then scores it is in-sample)
  SECONDARY (exploratory; 4 features x 2 sets = 8 rank tests, Bonferroni: p < 0.05 / 8 = 0.006 needed):
            entry level (fill / nominal graduation price: <88, 88-91, 91-94, 94%+, the report's bins), coin age at
            the trigger (0-5, 5-30, 30-120, 120+ min, the report's bins), looks before the buy (1, 2, 3+), the last
            minute's price change before the buy (fill vs 60 s earlier: < -2%, -2..+2%, > +2%). Per bin: trades,
            mean, median (W: graduation share); per feature a Spearman rank correlation with the trade
  ALSO      the paper bot's new exit (#265: sale at g+30 unless at 1.1x+ the graduation price) on the graduates, by
            side, BOT and CLEAN

Results (Oct 10): see RESULTS below, filled in after the run.

  python research/entry_quality_study.py           # ~20 s, local files only
"""

from __future__ import annotations

import bisect
import json
import math
import random
import statistics as st
import sys
from pathlib import Path

from scipy.stats import spearmanr

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import longwin_study as lw  # noqa: E402
import nongrad_study as ng  # noqa: E402
from skip_oct_study import bought  # noqa: E402
from memebot.strategy.boost import (GRAD_PRICE_SOL, HYBRID_AT_S, HYBRID_HOLD_X, STEADY_CUT_PCT,  # noqa: E402
                                    TICK_DELAY_S, off_high_pct)

P = GRAD_PRICE_SOL
CUT = STEADY_CUT_PCT                      # 1.5
CUTS = (0.5, 1.0, 1.5, 3.0, 5.0)
WINDOW_S = 1800.0
COST = 0.046                              # audited round trip (Ideas #268)
WATCHES = Path("data/nongrad")
DISCOVERY = {"nongrad", "watch2"}         # the two watches entry_edge_study / risk_reward_study read
SETS = ("cliff", "cliff_oct6", "cliff_oct7")
LEVEL_BINS = ((0, .88, "<88%"), (.88, .91, "88-91%"), (.91, .94, "91-94%"), (.94, 9, "94%+"))
AGE_BINS = ((0, 5, "0-5 min"), (5, 30, "5-30 min"), (30, 120, "30-120 min"), (120, 1e9, "2 h+"))
LOOK_BINS = ((1, 2, "1 look"), (2, 3, "2 looks"), (3, 1e9, "3+ looks"))
MOM_BINS = ((-9, -0.02, "< -2%"), (-0.02, 0.02, "-2..+2%"), (0.02, 99, "> +2%"))
N_SECONDARY = 8
BOOT, SEED = 5000, 1


# ------------------------------------------------------------------------------------------- price tapes

class Tape:
    """One coin's prices: 1-s closes, 1-minute closes before the 1-s data, and how far back they reach."""

    def __init__(self, s1: list[tuple[float, float]], created: float, m1: list | None = None,
                 s1_from: float | None = None) -> None:
        self.ts = [t for t, _ in s1]
        self.px = [p for _, p in s1]
        self.created = created
        s1_from = self.ts[0] if s1_from is None else s1_from
        mins: dict[float, float] = {}
        for m in m1 or []:                               # (t, open, high, low, close), minute starts
            if m[0] < s1_from and m[4]:
                mins[m[0]] = m[4]
        for t, p in s1:                                  # the last 1-s close of each minute is its close
            if t >= s1_from and p:
                mins[t // 60 * 60] = p
        self.mins = sorted(mins.items())
        self.mts = [t for t, _ in self.mins]
        start = min([m[0] for m in m1 or []] + [s1_from])
        self.cover = -math.inf if start <= created + 2 else start

    def at(self, t: float) -> float | None:
        i = bisect.bisect_right(self.ts, t) - 1
        return self.px[i] if i >= 0 else None

    def candles(self) -> list[tuple]:
        return [(t, c, c, c, c) for t, c in self.mins]

    def full(self, t: float) -> bool:
        return self.cover <= t - WINDOW_S

    def off_bot(self, t: float) -> float | None:
        return off_high_pct(self.candles(), t, WINDOW_S)

    def off_clean(self, t: float) -> float | None:
        lo, hi = bisect.bisect_left(self.mts, t - WINDOW_S), bisect.bisect_right(self.mts, t - 60)
        p = self.at(t)
        closes = [c for _, c in self.mins[lo:hi]] + ([p] if p else [])
        if len(closes) < 5 or not p:
            return None
        return round((1 - p / max(closes)) * 100, 3)


def hybrid(tp: Tape, g: float, entry: float, ret300: float) -> float:
    """#265 on a graduate: sold at g+30 (+ reaction) unless already at 1.1x+ the graduation price, else at g+300."""
    seen = tp.at(g + HYBRID_AT_S)
    if seen is None or seen >= HYBRID_HOLD_X * P:
        return ret300
    return tp.at(g + HYBRID_AT_S + TICK_DELAY_S) / entry - 1


def features(tp: Tape, fill: float, trig: float) -> dict:
    p, p60 = tp.at(fill), tp.at(fill - 60)
    return {"BOT": tp.off_bot(fill), "CLEAN": tp.off_clean(fill), "LA60": tp.off_clean(fill + 60),
            "full": tp.full(fill), "age": (trig - tp.created) / 60, "mom": p / p60 - 1 if p and p60 else None}


# ------------------------------------------------------------------------------------------- the two data sets

def load_a() -> list[dict]:
    rows = []
    for c, r in bought():
        tp = Tape([(x[0], x[3]) for x in c.cs], c.created, c.m1, c.s1_from)
        trig = None                                      # longwin_study.run's trigger, at the nominal level
        if c.s1_from > c.created + 1:
            trig = next((m[0] + 59 for m in c.m1 if m[0] + 60 <= c.s1_from and m[4] >= lw.TRIGGER_FRAC * P), None)
        if trig is None:
            trig = c.sight(lw.TRIGGER_FRAC * P, c.s1_from, c.g, None)
        e = c.at(r["fill_t"])
        ret = r["ret"] - 1
        rows.append({"set": c.set, "mint": c.mint, "ret": ret, "grad": True, "level": r["entry_nom"],
                     "looks": r["looks"], "ret_h": ret if r["time_stop"] else hybrid(tp, c.g, e, ret),
                     **features(tp, r["fill_t"], trig)})
    return rows


def load_w() -> list[dict]:
    folders = [WATCHES] + sorted(p for p in WATCHES.glob("watch*") if p.is_dir())
    seen = []
    for out in folders:
        _, start, end = ng.window(out)
        for f in sorted((out / "coins").glob("*.json")):
            d = json.loads(f.read_text())
            r = ng.replay(d, start, end)
            if r.get("t85") and r["why"] != "first at 85% outside the watch":
                seen.append((r, d, out.name))
    first: dict[str, tuple] = {}
    for x in sorted(seen, key=lambda x: x[0]["t85"]):    # a coin in two watches: its earliest crossing
        first.setdefault(x[0]["mint"], x)
    rows = []
    for r, d, w in first.values():
        if r["why"] != "bought" or r["source"] != "scan" or r.get("pending"):
            continue
        cs = d["candles"]                                # [t, low, close, volume]
        created = (d.get("created_ms") or 0) / 1000 or cs[0][0]
        tp = Tape([(x[0], x[2]) for x in cs], created)
        curve = [x for x in cs if r["g"] is None or x[0] < r["g"]]
        trig = next((x[0] for x in curve if x[2] >= ng.TRACK_FRAC * P), r["t85"])   # nongrad_study.replay's
        rows.append({"set": "fresh" if w not in DISCOVERY else "discovery", "mint": r["mint"], "ret": r["ret"],
                     "grad": r["grad"], "level": r["level"], "looks": r["looks"],
                     "ret_h": hybrid(tp, r["g"], r["fill"], r["ret"]) if r["grad"] else r["ret"],
                     **features(tp, r["fill_ts"], trig)})
    return rows


# ------------------------------------------------------------------------------------------- statistics

def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if not n:
        return math.nan, math.nan
    p, d = k / n, 1 + z * z / n
    c, h = p + z * z / (2 * n), z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - h) / d, (c + h) / d


def fisher(k1: int, n1: int, k2: int, n2: int) -> float:
    """Two-sided Fisher exact p for k1/n1 vs k2/n2."""
    K, N = k1 + k2, n1 + n2

    def pr(k):
        return math.comb(K, k) * math.comb(N - K, n1 - k) / math.comb(N, n1)
    obs = pr(k1)
    return min(1.0, sum(pr(k) for k in range(max(0, K - n2), min(K, n1) + 1) if pr(k) <= obs * (1 + 1e-9)))


def diff_ci(a: list[float], b: list[float], rng: random.Random) -> tuple[float, float, float]:
    ds = sorted(st.mean(rng.choices(a, k=len(a))) - st.mean(rng.choices(b, k=len(b))) for _ in range(BOOT))
    return st.mean(a) - st.mean(b), ds[int(0.05 * BOOT)], ds[int(0.95 * BOOT) - 1]


def side(rows: list[dict], key: str, cut: float) -> tuple[list[dict], list[dict]]:
    s = [r for r in rows if r[key] is not None and r[key] <= cut]
    c = [r for r in rows if r[key] is not None and r[key] > cut]
    return s, c


def cell(rs: list[dict], field: str = "ret", grad: bool = False) -> str:
    if not rs:
        return "   -"
    xs = [r[field] for r in rs]
    out = f"{len(rs):3d} {st.mean(xs):+6.1%} (med {st.median(xs):+6.1%})"
    if grad:
        k = sum(r["grad"] for r in rs)
        lo, hi = wilson(k, len(rs))
        out += f" grad {k}/{len(rs)} {k / len(rs):4.0%} [{lo:.0%}-{hi:.0%}]"
    return out


def compare(label: str, rows: list[dict], key: str, rng: random.Random, grad: bool, cut: float = CUT) -> None:
    s, c = side(rows, key, cut)
    line = f"   {label:<16} steady {cell(s, grad=grad)} | choppy {cell(c, grad=grad)}"
    if len(s) >= 2 and len(c) >= 2:
        d, lo, hi = diff_ci([r["ret"] for r in s], [r["ret"] for r in c], rng)
        line += f" | diff {d:+6.1%} [{lo:+.1%}, {hi:+.1%}]"
        if grad:
            ks, kc = sum(r["grad"] for r in s), sum(r["grad"] for r in c)
            line += f" grad p {fisher(ks, len(s), kc, len(c)):.2f}"
    print(line)


def policies(label: str, rows: list[dict], key: str) -> None:
    n = len(rows)
    cells = []
    for name, w_choppy in (("buy all", 1.0), ("skip choppy", 0.0), ("half choppy", 0.5)):
        ws = [w_choppy if r[key] is not None and r[key] > CUT else 1.0 for r in rows]
        gross = sum(w * r["ret"] for w, r in zip(ws, rows))
        net = sum(w * (r["ret"] - COST) for w, r in zip(ws, rows))
        cells.append(f"{name} {gross / n:+6.1%}/coin {gross:+6.1f} st, net {net / n:+6.1%} {net:+6.1f} st")
    print(f"   {label:<12} " + " | ".join(cells))


def bins(label: str, rows: list[dict], key: str, edges, grad: bool) -> None:
    cells = []
    for lo, hi, name in edges:
        sel = [r for r in rows if r[key] is not None and lo <= r[key] < hi]
        if sel:
            xs = [r["ret"] for r in sel]
            cells.append(f"{name} {len(sel)} {st.mean(xs):+.1%} (med {st.median(xs):+.1%}"
                         + (f", {sum(r['grad'] for r in sel) / len(sel):.0%} grad)" if grad else ")"))
    ok = [r for r in rows if r[key] is not None]
    rho, p = spearmanr([r[key] for r in ok], [r["ret"] for r in ok])
    flag = "  <- passes Bonferroni" if p < 0.05 / N_SECONDARY else ""
    print(f"   {label:<13} " + "; ".join(cells) + f"   | rank corr {rho:+.2f} p {p:.3f}{flag}")


# ------------------------------------------------------------------------------------------- report

def main() -> None:
    rng = random.Random(SEED)
    A, W = load_a(), load_w()
    print(f"== A: {len(A)} October graduates the rule buys; feature BOT {sum(r['BOT'] is not None for r in A)}, "
          f"CLEAN {sum(r['CLEAN'] is not None for r in A)}; 30-min window fully covered {sum(r['full'] for r in A)}")
    fresh = [r for r in W if r["set"] == "fresh"]
    print(f"== W: {len(W)} watch buys, {sum(r['grad'] for r in W)} graduated ({len(fresh)} fresh, "
          f"{sum(r['grad'] for r in fresh)} graduated); feature BOT {sum(r['BOT'] is not None for r in W)}, "
          f"CLEAN {sum(r['CLEAN'] is not None for r in W)}; window fully covered {sum(r['full'] for r in W)}")
    for data, rows in (("A", A), ("W", W)):
        both = [r for r in rows if r["BOT"] is not None and r["CLEAN"] is not None]
        flips = sum((r["BOT"] <= CUT) != (r["CLEAN"] <= CUT) for r in both)
        rho = spearmanr([r["BOT"] for r in both], [r["CLEAN"] for r in both])[0]
        print(f"   {data}: BOT vs CLEAN rank corr {rho:+.2f}; {flips} of {len(both)} buys change side at {CUT}%; "
              f"steady share BOT {sum(r['BOT'] <= CUT for r in both) / len(both):.0%}, "
              f"CLEAN {sum(r['CLEAN'] <= CUT for r in both) / len(both):.0%}")

    print(f"\n== PRIMARY (a): A, graduates' trade at g+300, steady = off <= {CUT}% (bootstrap 90% CI of the diff)")
    for key in ("BOT", "CLEAN", "LA60"):
        print(f"  {key}")
        for s in SETS:
            compare(s, [r for r in A if r["set"] == s], key, rng, grad=False)
        compare("pooled", A, key, rng, grad=False)
    print(f"\n== PRIMARY (b): W, every buy (never-graduates at the time stop), graduation share (Wilson 95%, Fisher p)")
    for key in ("BOT", "CLEAN", "LA60"):
        print(f"  {key}")
        compare("all watches", W, key, rng, grad=True)
        compare("fresh (watch3+)", fresh, key, rng, grad=True)
        compare("discovery (1-2)", [r for r in W if r["set"] == "discovery"], key, rng, grad=True)
    print("\n== the paper bot's exit (#265, g+30 unless 1.1x+) on the graduates' trade, by side")
    for data, rows in (("A", A), ("W grads", [r for r in W if r["grad"]])):
        for key in ("BOT", "CLEAN"):
            s, c = side(rows, key, CUT)
            print(f"   {data:<8} {key:<6} steady {cell(s, 'ret_h')} | choppy {cell(c, 'ret_h')}"
                  f" | all {cell(rows, 'ret_h')}")

    print(f"\n== POLICIES (per coin: skip = 0, half = half; st = stakes; net = after {COST:.1%} on the size bought)")
    for data, rows in (("A", A), ("W", W), ("W fresh", fresh)):
        for key in ("BOT", "CLEAN"):
            policies(f"{data} {key}", rows, key)

    print("\n== CUTS (a check on the shape, not a choice): steady vs choppy at each cut")
    for key in ("BOT", "CLEAN"):
        for cut in CUTS:
            sA, cA = side(A, key, cut)
            sW, cW = side(W, key, cut)
            dA = st.mean(r["ret"] for r in sA) - st.mean(r["ret"] for r in cA) if sA and cA else math.nan
            print(f"   {key:<5} {cut:>3}%  A: steady {cell(sA)} choppy {cell(cA)} diff {dA:+6.1%} | W: steady "
                  f"{cell(sW, grad=True)} choppy {cell(cW, grad=True)}")

    print(f"\n== SECONDARY, exploratory ({N_SECONDARY} rank tests; Bonferroni p < {0.05 / N_SECONDARY:.3f})")
    for data, rows, g in (("A", A, False), ("W", W, True)):
        print(f"  {data}")
        bins("entry level", rows, "level", LEVEL_BINS, g)
        bins("age (trigger)", rows, "age", AGE_BINS, g)
        bins("looks", rows, "looks", LOOK_BINS, g)
        bins("last minute", rows, "mom", MOM_BINS, g)
    print("\n== how the features overlap (A + W, rank corr with CLEAN off-high; choppy share by bin)")
    AW = [r for r in A + W if r["CLEAN"] is not None]
    for key, edges in (("level", LEVEL_BINS), ("age", AGE_BINS), ("looks", LOOK_BINS), ("mom", MOM_BINS)):
        ok = [r for r in AW if r[key] is not None]
        rho = spearmanr([r[key] for r in ok], [r["CLEAN"] for r in ok])[0]
        sh = []
        for lo, hi, name in edges:
            sel = [r for r in ok if lo <= r[key] < hi]
            if sel:
                sh.append(f"{name} {sum(r['CLEAN'] > CUT for r in sel) / len(sel):.0%} of {len(sel)}")
        print(f"   {key:<6} rho {rho:+.2f}; choppy: " + ", ".join(sh))


if __name__ == "__main__":
    main()
