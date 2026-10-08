"""Cutting the never-graduates' losses on the curve without selling coins that would have graduated (Oct 7)

The question: a buy that never graduates is held on the curve until the 120-min time stop and loses ~70-90% (live
watch: -69% at the stop); can a rule acting while the coin is still on the curve cut that loss without selling coins
that would have graduated? Jul-Sep history said yes (Ideas #216 / #217: 30% under the fill for 5 s caught the crashes
and no graduate went that low; built as the measured dead-coin line and the switchable exit dead_coin_pct, off).
This checks it on October, where the cost side can now be measured second by second.

Data (local only, nothing downloaded):
  graduates (the cost side)   sets 1-3 (data/longwin, 1-s candles from 30 min before graduation; Oct 4-5, Oct 5-6,
                              Oct 6 morning): the bot's full rule, longwin_study.run(den="nominal") V4 (look at
                              +15 s, retries every 60 s, fill 7 s later, 120-min limits): 270 graduates while held
                              (2 more were held to the time stop and graduated later: counted on the curve side);
                              plus the live watches' graduates (research/nongrad_study.py replay). Set 4 (Oct 6
                              evening, data/cliff_oct7b, 90-s windows, holdout_check.rule_coins) only has coins
                              bought within ~70 s of graduation: a separate check, with a like-for-like cut of sets 1-3
  coins on the curve          the live watches' buys that never graduated while held (nongrad_study replay, 1-s
  (the benefit side)          candles to 4 h); as checks: the Oct sets' 2 time-stop coins and the live watches'
                              never-bought non-graduates ("data ends before a buy", "never at 85-97% at a look"),
                              given a pretend fill at their first 85% + 22 s; and the Jul-Sep numbers of #216 / #217
Method, fixed before the results:
  - prices: the 1-s close (last one carried forward); every rule acts from the fill to graduation (or the time stop)
    and fills 2 s after the second that set it off (TICK_DELAY_S), at the close then; the same rules on the 1-s lows
    as a check. Book costs at 0.053 SOL (buy 3.34%, PumpSwap sale 2.31%, curve sale 3.34%, fixed 0.42%); realistic
    4.6% as a check. Each rule against today's exit (g+300, or the 120-min stop), paired, per coin.
  - net a trade = s x (mean change on graduates) + (1 - s) x (mean change on coins left on the curve), at the live
    graduation share s = 81-85% (75-90% as sensitivity); bootstrap 90% CI (each side resampled).
  - families (33 rows, 31 distinct rules, every one counted): 1 dead coin, X% under the fill for S s, X 20/25/30/40%
    x S 5/30/120 s (#217 is 30%/5 s, #216 ~30%/2 min); 2 crash guard, the first close X% under (30/40/50%), sold 2 s
    later; 3 curve time stop 20/30/60 min; 4 time and price, after T min (10/30) under Y (50/70%) of the graduation
    price for 5 s. Added after the first results (post hoc): 5 slow dead coin, 30/40/50% x 2/5/10 min; 6 two
    combinations (30%/5 s + a 30-min stop; 40%/5 min + a 60-min stop).
  - walk-forward: fit on sets 1-2's graduates + the curve coins that are not our live buys (pretend fills, the Oct
    time-stop coins); test on set 3 + the live graduates and the live buys that never graduated. (a) money: each
    family's best net a trade; (b) slot: the least slot time among rules selling <= 1% of the fit's graduates.
    Chance: the same picks on 400 random halves of the graduates: how much a pick flatters itself in-sample.
  - slot time: a coin on the curve holds one of the 2 BOOST slots for 120 min today; slot minutes a trade, and trades
    a day with 2 slots for 60 / 108 / 168 rule coins a day (random arrivals; a coin finding both slots busy is
    dropped, so both books undercount alike).

Results (Oct 8, 00:45 UTC; live watches nongrad, watch2, watch3, watch6: 22 live buys, 18 graduated, 4 did not; watch6
added one graduate and no never-graduate; watch7 had no data yet):
  - October graduates dip deep, the history's didn't. 30%+ under our fill (1-s close) before graduating: 15/157,
    4/75, 2/38 on sets 1-3 and 4/18 live: 25 of 288 (8.7%), vs 0 of 385 in Jul-Sep. They are the coins that wait:
    20 of 143 (14%) that first saw 85% more than 90 s before graduation, 1 of 127 that saw it in the last 90 s (set 4,
    which only has those: 0 of 53). The dips are real (sells of up to 42 SOL); the price sits 30-50% under the fill for
    0.5-6 min, then a big buy takes the coin to graduation (2qf4Sc -73% 8 s after our fill, graduated 2.8 min later;
    the live AM -32..-39% for 6 min, graduated, +394% at g+300).
  - The coins left on the curve: the 4 live buys -18/+5/+6/-17% at 1 min, -76/-27/+4/-82% at 2 min, at the time stop
    -90/-92/-32/-63% (cummies came back and graduated 130 min after the buy); the 9 never-bought non-graduates and
    the 2 Oct time-stop coins look the same. All 13 curve coins went 30% / 40% under the fill for 10+ min, starting
    0.1-31 min after the buy.
  - #217 as built, 30% for 5 s: sells 23 of 288 graduates (8.0%, 95% upper 11.7%): 14/157, 3/75, 2/38, 4/18; their
    300 s result -4% / -25% / -13% / +101% (with AM); -2.4 / -0.5 / -1.1 / -28.3 points a graduate, pooled -3.4 (one
    3x+ coin of 7, AM). Saves +30.3 points a live never-graduate (4/4 sold, slot freed ~118 min), +17.5 on the
    never-bought, history ~+25. Net a trade at 75 / 81 / 85 / 90% graduating: +5.0 / +3.0 / +1.7 / 0.0 points
    (81%: 90% CI -1.8..+7.5); with the history's save +2.0 / +0.9 at 81 / 85%. The crash guard is the same rule
    (30% first close: 25 sold, +2.2 / +0.9; 40%: 15 sold (5.2%), +3.5 / +2.3, the best in-sample row of 33).
    Slower holds sell fewer graduates and save much less (30%/120 s: 8 sold, +3.4 a never-graduate, -1.6 / -1.8).
  - Time stops: 20 min sells 7 (AM among them), 30 min 4, 60 min 2; net -1.7 / -2.0 / -0.1 at 81% (the live
    never-graduates bounce off their lows: a 30-min stop does 8.7 points worse on them than 120 min).
    Time and price: -0.1 to -2.1 at 81%. Nothing on the money side clears its noise.
  - Walk-forward (fit sets 1-2 + curve coins that aren't our buys; test set 3 + live): every family's money pick
    fails: dead coin 20%/5 s fit +2.1 -> test -1.9, crash 30% +2.1 -> -3.4, time stop 30 min +0.5 -> -2.8, time and
    price +0.4 -> -2.8, slow 30%/2 min +0.8 -> -8.6, combined +1.0 -> -3.0 (the test's live graduates include AM).
    Chance: a pick on half the graduates flatters itself by +1.5 points a trade, the size of every in-sample gain
    above. The slot pick (least slot time selling <= 1% of the fit's graduates) is 30% for 5 min: test sells 2 of
    56 incl. AM (6.3 min under 30%); on random halves it sells >1% of the other half 38% of the time.
  - Slot time (2 slots; a curve coin holds one 120 min today): 27 slot-min a trade today; a fast rule 5.7, a slow
    one ~8; trades a day at 60 / 108 / 168 rule coins a day 46 / 65 / 78 today, ~57 / 96 / 134 with a slow rule
    (+50% at 108). It multiplies the edge, which is ~0 in October.
  - Slow lines with a margin: apart from two coins that revived and graduated 95 min after the buy (GPPYbJ +32%,
    CNn1zv +23%, sold by every slot-freeing rule incl. the 60-min stop), no graduate stayed under 40% of the fill
    for more than 2.4 min (live HIROI, BACKERS) or under 50% for more than 1.4 min; 12 of 13 curve coins stay under
    50% for 10+ min. 50% for 5 min: 2 of 288 graduates (0.7%, upper 2.5%), 0/53 on set 4, net -0.6 a trade (81%:
    -3.6..+2.4), -0.7 on the live never-graduates, slot 27 -> 8.3 min a trade. Chosen after seeing the data.

Verdict: no curve rule makes money in October. The history's clean line is gone: ~9% of graduates sit 30%+ under
the fill and come back, so every rule fast enough to save money on the 15-19% never-graduates sells 5-9% of the
graduates (among them the live watch's +394% coin), and nets +1 to +3 points a trade in-sample at 81-85%, inside the
noise, zero at 90%, and negative out of sample. Keep the #217 exit off (dead_coin_pct 0) and keep measuring it
(the report's dead-coin line). For the slot only: dead_coin_pct 50, dead_coin_hold_s 300 is money-neutral, sells
only coins that revive 1.5 h later, and frees a never-graduate's slot ~110 min sooner; reasonable to run in paper
(the shadow book keeps the baseline), not a reason for anything in real money.

  python research/curve_loss_study.py              # --detail lists every graduate each rule sells
"""

from __future__ import annotations

import argparse
import bisect
import json
import random
import statistics as st
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))
import longwin_study as lw  # noqa: E402
import nongrad_study as ng  # noqa: E402
from holdout_check import rule_coins  # noqa: E402
from memebot.config import ExecutionConfig  # noqa: E402
from memebot.risk.costs import CostModel  # noqa: E402
from memebot.strategy.boost import GRAD_PRICE_SOL as GP, TICK_DELAY_S, SideCosts  # noqa: E402

SET_NAMES = {"cliff": "set 1 Oct 4-5", "cliff_oct6": "set 2 Oct 5-6", "cliff_oct7": "set 3 Oct 6 am",
             "cliff_oct7b": "set 4 Oct 6 pm (90 s)"}
FOURTH = "data/cliff_oct7b"
NONGRAD = "data/nongrad"
TIME_STOP_S = 120 * 60.0         # exit_overrides.boost time_stop_minutes
SALE_S = 300.0                   # graduates sell 300 s after graduation
DELAY = TICK_DELAY_S             # a conditional sale lands this long after the price that set it off (2 s)
PSEUDO_FILL_S = 22.0             # never-bought coins: a pretend fill at the first 85% + look 15 s + fill 7 s
MIN_FOLLOW_S = 600.0             # a live buy still on the curve counts once its data reach 10 min after the buy
REF_SIZE = 0.053                 # the bot's trade at 0.8 SOL (research/bankroll_sim_study.py)
SHARES = (0.75, 0.81, 0.85, 0.90)
BOOT, SEED = 4000, 7
# Jul-Sep history (Ideas #216 / #217, research/crash_seconds_study.py and dip_recovery_study.py), points a trade
# vs holding, H1 / H2 / F, and the share of trades that never graduated; there the rule sold no graduates.
HISTORY = {
    "dead 30% / 0 s": ((2.9, 5.7, 0.6), 45 / 430, "ticks, #217 (sold 1 graduate)"),
    "dead 30% / 5 s": ((2.2, 5.0, 0.6), 45 / 430, "ticks, #217"),
    "dead 30% / 120 s": ((0.8, 2.5, -0.9), 45 / 430, "ticks, #217"),
    "#216 30% / 2 min on 1-min closes": ((1.5, 3.3, 2.3), 56 / 441, "1-min closes, #216"),
}


# ------------------------------------------------------------------------------------------------- the paths

@dataclass
class Trade:
    src: str                 # which set / watch
    mint: str
    symbol: str
    grad: bool               # graduated while held (within the 120-min time stop)
    fill_t: float
    entry: float             # SOL a token at the fill
    end: float               # the rules act on the curve until this: graduation, or the time stop
    base_px: float           # today's exit price (g+300, or the time stop / the data's end)
    base_amm: bool           # today's exit is after graduation (PumpSwap fees) or on the curve
    ts: list = field(repr=False, default_factory=list)   # 1-s candles with trades: time, low, close
    lo: list = field(repr=False, default_factory=list)
    cl: list = field(repr=False, default_factory=list)
    note: str = ""           # "short": data end before the time stop (valued at the end); "pseudo": never bought
    g: float | None = None
    first_t: float | None = None   # first sight at 85% (sets 1-3), for the like-for-like check against set 4

    def at(self, t: float) -> float:
        i = bisect.bisect_right(self.ts, t) - 1
        return self.cl[i] if i >= 0 else self.entry

    def wait(self) -> float:
        return self.end - self.fill_t


def october_sets() -> tuple[list[Trade], list[Trade]]:
    """The bot's full rule (longwin V4: nominal level, look, retries, filters, 120-min limits) on sets 1-3.
    Returns (graduated while held, held to the time stop and graduated later)."""
    _order, old = lw.selection(list(lw.SETS))
    grads, late = [], []
    for c in lw.load(ROOT / "data/longwin", old):
        r = lw.run(c, den="nominal")
        if not r["trade"]:
            continue
        f = r["fill_t"]
        e = c.at(f)
        held = c.g <= f + TIME_STOP_S
        t = Trade(SET_NAMES[c.set], c.mint, c.mint[:6], held, f, e, c.g if held else f + TIME_STOP_S,
                  c.at(c.g + SALE_S) if held else c.at(f + TIME_STOP_S), held,
                  c.ts, [x[2] for x in c.cs], [x[3] for x in c.cs], g=c.g, first_t=r["first_t"])
        (grads if held else late).append(t)
    return grads, late


def fourth_set() -> list[Trade]:
    """Set 4 (Oct 6 afternoon-evening) has only 90 s of candles before graduation: holdout_check.rule_coins (the
    corrected rule inside the last 90 s), so only the coins bought within ~70 s of graduation (short waits)."""
    out = []
    for r in rule_coins(ROOT / FOURTH):
        d = json.loads((ROOT / FOURTH / f"{r['mint']}.json").read_text())
        cs = sorted({c[0]: c for c in d["candles"]}.values())
        t = Trade(SET_NAMES["cliff_oct7b"], r["mint"], d.get("symbol") or r["mint"][:6], True, r["te"], 0.0, r["g"],
                  0.0, True, [c[0] for c in cs], [c[1] for c in cs], [c[2] for c in cs], g=r["g"])
        t.entry, t.base_px = t.at(r["te"]), t.at(r["g"] + SALE_S)
        out.append(t)
    return out


def watch_folders() -> tuple[list[Path], list[str]]:
    """Every live watch (data/nongrad and its watch* folders) with resolved coins; and the ones still unresolved."""
    base = ROOT / NONGRAD
    have, wait = [], []
    for p in [base] + sorted(base.glob("watch*")):
        if (p / "watch.json").exists() and (p / "coins").is_dir() and any((p / "coins").glob("*.json")):
            have.append(p)
        elif (p / "coins.jsonl").exists():
            wait.append(p.name)
    return have, wait


def live() -> tuple[list[Trade], list[Trade], list[Trade], dict]:
    """The live watches (research/nongrad_study.py: the bot's scan every 5 s, the full rule replayed on 1-s candles).
    Returns (graduates, never-graduates the rule bought, never-bought non-graduates as pretend buys, counts)."""
    grads, ngs, pseudo = [], [], []
    info = {"pending": 0, "small_climb": 0, "folders": [], "waiting": []}
    have, info["waiting"] = watch_folders()
    for out in have:
        _meta, start, end = ng.window(out)
        info["folders"].append(out.name)
        for f in sorted((out / "coins").glob("*.json")):
            d = json.loads(f.read_text())
            r = ng.replay(d, start, end)
            cs = d.get("candles") or []
            if not cs or r.get("source") != "scan":
                continue
            ts, lo, cl = [c[0] for c in cs], [c[1] for c in cs], [c[2] for c in cs]
            sym = d.get("symbol") or d["mint"][:6]
            src = f"live {out.name}"
            if r["why"] == "bought":
                info["small_climb"] += bool(r.get("small_climb"))
                fill_t, e, g = r["fill_ts"], r["fill"], r["g"]
                if r["grad"]:
                    if d["t1"] < g + SALE_S:
                        info["pending"] += 1
                        continue
                    t = Trade(src, d["mint"], sym, True, fill_t, e, g, 0.0, True, ts, lo, cl, g=g)
                    t.base_px = t.at(g + SALE_S)
                    grads.append(t)
                    continue
                stop = fill_t + TIME_STOP_S
                if d["t1"] < fill_t + MIN_FOLLOW_S:
                    info["pending"] += 1
                    continue
                t = Trade(src, d["mint"], sym, False, fill_t, e, min(stop, d["t1"]), 0.0, False, ts, lo, cl,
                          note="" if d["t1"] >= stop else "short", g=g)
                t.base_px = t.at(t.end)
                ngs.append(t)
            elif r["why"] in ("data ends before a buy", "never at 85-97% at a look within 120 min") and not d.get("g"):
                fill_t = r["t85"] + PSEUDO_FILL_S
                t = Trade(src, d["mint"], sym, False, fill_t, 0.0, min(fill_t + TIME_STOP_S, d["t1"]), 0.0, False,
                          ts, lo, cl, note="pseudo", g=None)
                t.entry = t.at(fill_t)
                t.base_px = t.at(t.end)
                if t.end > fill_t + MIN_FOLLOW_S:
                    pseudo.append(t)
    return grads, ngs, pseudo, info


# ------------------------------------------------------------------------------------------------- the rules

def dead(pct: float, hold: float, start_s: float = 0.0, level: str = "entry"):
    """Sell once the price has stayed `pct` below our entry (or, level="grad", under `pct` x the nominal graduation
    price) for `hold` seconds, counting from `start_s` after the fill; a print back above the line starts over.
    Fills DELAY s after the trigger at the close then (memebot.strategy.boost.dead_coin_sale on 1-s candles)."""
    def rule(t: Trade, use_low: bool = False):
        line = t.entry * (1 - pct) if level == "entry" else pct * GP
        t0 = t.fill_t + max(1.0, start_s)
        i = bisect.bisect_left(t.ts, t0)
        prices = t.lo if use_low else t.cl
        since = None
        if i > 0 and t.cl[i - 1] <= line:     # already under the line when the clock starts (start_s > 0)
            since = t0
        for j in range(i, len(t.ts)):
            x = t.ts[j]
            if x >= t.end:
                break
            if since is not None and x >= since + hold:
                break
            if prices[j] <= line:
                since = x if since is None else since
            else:
                since = None
        if since is None or since + hold >= t.end:
            return None
        sell = since + hold + DELAY
        return sell, t.at(sell)
    return rule


def time_stop(minutes: float):
    def rule(t: Trade, use_low: bool = False):
        s = t.fill_t + minutes * 60
        return (s, t.at(s)) if s < t.end else None
    return rule


def first_of(*rules):
    def rule(t: Trade, use_low: bool = False):
        hits = [h for r in rules if (h := r(t, use_low)) is not None]
        return min(hits) if hits else None
    return rule


# Pre-registered (fixed before the results were read; every variant counted)
RULES: list[tuple[str, str, object]] = []
for _p in (0.20, 0.25, 0.30, 0.40):
    for _h in (5, 30, 120):
        RULES.append(("1 dead coin", f"dead {_p:.0%} / {_h} s", dead(_p, _h)))
for _p in (0.30, 0.40, 0.50):
    RULES.append(("2 crash guard", f"crash {_p:.0%} (first close under, 0 s)", dead(_p, 0)))
for _m in (20, 30, 60):
    RULES.append(("3 curve time stop", f"time stop {_m} min", time_stop(_m)))
for _m in (10, 30):
    for _y in (0.5, 0.7):
        RULES.append(("4 time and price", f"after {_m} min under {_y:.0%} of grad. (5 s)",
                      dead(_y, 5, start_s=_m * 60, level="grad")))
# Added after the first results (post hoc, counted): graduates' dips under the fill came back within ~1-6 min while
# the coins left on the curve stayed down, so slow lines that only free the slot; and two combinations.
for _p in (0.30, 0.40, 0.50):
    for _m in (2, 5, 10):
        RULES.append(("5 slow dead coin", f"dead {_p:.0%} / {_m} min", dead(_p, _m * 60)))
RULES += [("6 combined", "dead 30% / 5 s + time stop 30 min", first_of(dead(0.30, 5), time_stop(30))),
          ("6 combined", "dead 40% / 5 min + time stop 60 min", first_of(dead(0.40, 300), time_stop(60)))]
DISTINCT = len({n.replace(" / 120 s", " / 2 min") for _f, n, _r in RULES})   # 30% and 40% at 2 min are in families 1 and 5


# ------------------------------------------------------------------------------------------------- accounting

@dataclass
class Costs:
    name: str
    b: float
    s_amm: float
    s_curve: float
    fixed: float

    def net(self, ratio: float, amm: bool) -> float:
        """Net return (fraction) of a trade with sale / buy `ratio`."""
        return ratio * (1 - self.b) * (1 - (self.s_amm if amm else self.s_curve)) - self.fixed - 1


def costs() -> tuple[Costs, Costs]:
    cm = CostModel(ExecutionConfig())
    out = []
    for name, sc in (("book", SideCosts.from_model(cm, REF_SIZE, 150.0, 0.0001)),
                     ("realistic", SideCosts.realistic(cm, REF_SIZE))):
        out.append(Costs(f"{name} {sc.round_trip_pct:.1f}%", sc.buy_pct / 100, sc.sell_amm_pct / 100,
                         sc.sell_curve_pct / 100, sc.fixed_pct / 100))
    return out[0], out[1]


def outcome(rule, t: Trade, c: Costs, use_low: bool = False) -> dict:
    """The rule against today's exit on one trade: fired, sale time, net change (fraction), slot time (s)."""
    base = c.net(t.base_px / t.entry, t.base_amm)
    base_hold = t.g + SALE_S - t.fill_t if t.grad else TIME_STOP_S   # slot time: a coin on the curve holds it 2 h
    h = rule(t, use_low)
    if h is None:
        return {"hit": False, "d": 0.0, "base": base, "net": base, "hold": base_hold, "base_hold": base_hold}
    s_t, px = h
    new = c.net(px / t.entry, False)
    return {"hit": True, "d": new - base, "base": base, "net": new, "hold": s_t - t.fill_t, "base_hold": base_hold,
            "sale": px / t.entry - 1, "base_ret": t.base_px / t.entry - 1, "at_s": s_t - t.fill_t}


def mean(xs) -> float:
    xs = list(xs)
    return sum(xs) / len(xs) if xs else 0.0


def boot_net(dg: list[float], dn: list[float], s: float, rng: random.Random) -> tuple[float, float, float]:
    """s x mean change on graduates + (1 - s) x mean change on never-graduates; bootstrap 90% CI (each side
    resampled on its own)."""
    point = s * mean(dg) + (1 - s) * mean(dn)
    if not dg or not dn:
        return point, float("nan"), float("nan")
    v = sorted(s * mean(rng.choices(dg, k=len(dg))) + (1 - s) * mean(rng.choices(dn, k=len(dn)))
               for _ in range(BOOT))
    return point, v[int(0.05 * BOOT)], v[int(0.95 * BOOT) - 1]


def wilson_hi(k: int, n: int) -> float:
    return ng.wilson(k, n)[1] if n else float("nan")




# ------------------------------------------------------------------------------------------------- slots

def trades_a_day(lam_h: float, s: float, g_holds: list[float], n_holds: list[float], slots: int = 2,
                 days: int = 60, seed: int = SEED) -> float:
    """Rule coins arrive at random (lam_h an hour, graduates with probability s), each holds a slot from its look
    for a hold drawn from the lists; a coin that finds every slot busy is dropped (the bot now lets it wait while it
    still passes the look, so this undercounts both books alike). Trades taken a day."""
    rng = random.Random(seed)
    t, busy, n = 0.0, [], 0
    end = days * 86400.0
    while True:
        t += rng.expovariate(lam_h / 3600)
        if t > end:
            return n / days
        busy = [b for b in busy if b > t]
        if len(busy) < slots:
            busy.append(t + 7 + (rng.choice(g_holds) if rng.random() < s else rng.choice(n_holds)))
            n += 1


# ------------------------------------------------------------------------------------------------- report

def pts(x: float) -> str:
    return f"{100 * x:+.1f}"


def dips(ts_: list[Trade], x: float, low: bool = False) -> int:
    return sum(1 for t in ts_ if min((p for tt, p in zip(t.ts, t.lo if low else t.cl) if t.fill_t < tt < t.end),
                                     default=t.entry) <= t.entry * (1 - x))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--detail", action="store_true", help="list every graduate each rule sells")
    args = ap.parse_args()
    book, real = costs()
    rng = random.Random(SEED)

    oct_g, oct_late = october_sets()
    s4 = fourth_set()
    lg, lng, pseudo, info = live()
    S1, S2, S3, S4 = (SET_NAMES[k] for k in ("cliff", "cliff_oct6", "cliff_oct7", "cliff_oct7b"))
    sets: dict[str, list[Trade]] = {S1: [], S2: [], S3: [], S4: s4, "live": lg}
    for t in oct_g:
        sets[t.src].append(t)
    main_g = [S1, S2, S3, "live"]                      # the bot's full rule (set 4 has only 90 s of candles)
    short = [t for k in (S1, S2, S3) for t in sets[k] if t.first_t >= t.g - 90]   # like set 4: 85% in the last 90 s
    ngs = {"live buys": lng, "Oct sets, time stop": oct_late, "live, never bought": pseudo}
    all_g = [t for k in main_g for t in sets[k]]
    top = max(all_g, key=lambda t: t.base_px / t.entry)          # the biggest graduate (a jackpot), for a check
    top_g = all_g

    print(f"costs: {book.name} (buy {book.b:.2%}, PumpSwap sale {book.s_amm:.2%}, curve sale {book.s_curve:.2%}, "
          f"fixed {book.fixed:.2%} at {REF_SIZE} SOL); {real.name}")
    print(f"live watches: {', '.join(info['folders'])} resolved; not resolved yet: {', '.join(info['waiting']) or 'none'}; "
          f"{info['pending']} live buys too fresh to count; {info['small_climb']} live buys are small-buy climbs (kept)")
    print(f"graduates: " + ", ".join(f"{k} {len(v)}" for k, v in sets.items())
          + f"; never-graduates: " + ", ".join(f"{k} {len(v)}" for k, v in ngs.items()))

    # ---- A
    print("\n== A. how deep the rule's graduates dip between our fill and graduation (1-s closes / lows)")
    for k, ts_ in list(sets.items()) + [("sets 1-3, 85% first seen in the last 90 s", short),
                                         ("sets 1-3, 85% first seen earlier", [t for k in (S1, S2, S3) for t in sets[k]
                                                                               if t.first_t < t.g - 90])]:
        waits = sorted(t.wait() for t in ts_)
        print(f"   {k:<44}{len(ts_):4}: " + ", ".join(f"{x:.0%}+ {dips(ts_, x)}/{dips(ts_, x, True)}"
                                                    for x in (0.2, 0.3, 0.4, 0.5))
              + f"; wait to graduation median {st.median(waits) / 60:.1f} min, 90% {waits[int(0.9 * len(waits))] / 60:.1f}, "
                f"{sum(w > 1800 for w in waits)} over 30 min")
    print("   (Jul-Sep history on every trade's price: 0 of 385 graduates went 30%+ under the fill, 5 went 20-30%)")
    print("\n   the never-graduates, price vs our fill at +1 / 2 / 3 / 5 / 10 / 30 min, and today's exit:")
    for lab, ts_ in ngs.items():
        for t in ts_:
            p = " ".join(f"{t.at(t.fill_t + m * 60) / t.entry - 1:+4.0%}" for m in (1, 2, 3, 5, 10, 30))
            print(f"   {lab:<20} {t.symbol[:9]:<9} fill {t.entry / GP:.2f}x: {p}; today {t.base_px / t.entry - 1:+.0%}"
                  + (" (data end)" if t.note == "short" else "")
                  + (f"; graduated {(t.g - t.fill_t) / 60:.0f} min after the buy" if t.g else ""))

    # ---- evaluate every rule
    R = {}
    for fam, name, rule in RULES:
        R[name] = {"fam": fam,
                   "g": {k: [outcome(rule, t, book) for t in v] for k, v in sets.items()},
                   "g_low": {k: [outcome(rule, t, book, True) for t in v] for k, v in sets.items()},
                   "g_real": [outcome(rule, t, real) for k in main_g for t in sets[k]],
                   "short": [outcome(rule, t, book) for t in short],
                   "n": {k: [outcome(rule, t, book) for t in v] for k, v in ngs.items()},
                   "n_real": [outcome(rule, t, real) for t in lng]}

    # ---- B
    print("\n== B. graduates sold before graduation: sold / n (their 300 s result), points a graduate trade (book "
          "costs) [sold, on 1-s lows]")
    print(f"   {'rule':<40}" + "".join(f"{k[:13]:>25}" for k in (S1, S2, S3, "live"))
          + "   sets 1-3 + live: sold, 95% upper, pts | set 4 / like-for-like")
    for name, r in R.items():
        cells, pool, nlow = [], [], 0
        for k in main_g:
            o = r["g"][k]
            hit = [x for x in o if x["hit"]]
            r300 = f"({mean(x['base_ret'] for x in hit) * 100:+.0f}%)" if hit else ""
            nl = sum(x["hit"] for x in r["g_low"][k])
            cells.append(f"{len(hit):>3}/{len(o):<3}{r300:>7} {pts(mean(x['d'] for x in o)):>6} [{nl}]")
            pool += o
            nlow += nl
        kk = sum(x["hit"] for x in pool)
        big2 = [x for x in pool if x["base"] >= 1.0]
        big3 = [x for x in pool if x["base"] >= 2.0]
        cells[-1] += f"  2x+ {sum(x['hit'] for x in big2)}/{len(big2)}, 3x+ {sum(x['hit'] for x in big3)}/{len(big3)}"
        print(f"   {name:<40}" + "".join(f"{c:>25}" for c in cells)
              + f"   {kk:3}/{len(pool)} ({kk / len(pool):4.1%}, <{wilson_hi(kk, len(pool)):5.1%}) {pts(mean(x['d'] for x in pool)):>5}"
              + f" [{nlow}] | {sum(x['hit'] for x in r['g'][S4])}/{len(s4)} / {sum(x['hit'] for x in r['short'])}/{len(short)}")
        if args.detail:
            for k in main_g + [S4]:
                for t, x in zip(sets[k], r["g"][k]):
                    if x["hit"]:
                        print(f"        {k[:13]:<13} {t.symbol[:8]:<8} sold {x['at_s']:5.0f} s after the buy at "
                              f"{x['sale']:+.0%} instead of {x['base_ret']:+.0%} at g+300; graduated "
                              f"{t.wait() / 60:.1f} min after the buy")

    # ---- C
    print("\n== C. coins still on the curve: sold / n, points per coin vs today's exit (book costs), median minutes "
          "of slot freed")
    print(f"   {'rule':<40}" + "".join(f"{k:>30}" for k in ngs))
    for name, r in R.items():
        cells = []
        for k in ngs:
            o = r["n"][k]
            cells.append(f"{sum(x['hit'] for x in o)}/{len(o)} {pts(mean(x['d'] for x in o)):>6} pts {st.median((x['base_hold'] - x['hold']) / 60 for x in o):4.0f} min"
                         if o else "-")
        print(f"   {name:<40}" + "".join(f"{c:>30}" for c in cells))
    print("   Jul-Sep history (no graduate sold), points a trade H1 / H2 / F -> per never-graduate (period mean / share):")
    for name, (v, share, how) in HISTORY.items():
        print(f"      {name:<36} {v[0]:+.1f} / {v[1]:+.1f} / {v[2]:+.1f} -> ~{mean(v) / share:+.0f} a never-graduate ({how})")

    # ---- D
    print("\n== D. net a trade = s x (graduates' change) + (1 - s) x (never-graduates' change), points [bootstrap 90%]: "
          "graduates sets 1-3 + live, never-graduates the live buys; book costs (realistic at 83% in the last column)")
    print(f"   {'rule':<40}" + "".join(f"{'s = ' + format(s, '.0%'):>24}" for s in SHARES)
          + "  real.83  w/o top coin 83  live+never-bought 83")
    for name, r in R.items():
        dg = [x["d"] for k in main_g for x in r["g"][k]]
        dn = [x["d"] for x in r["n"]["live buys"]]
        cells = []
        for s in SHARES:
            p, lo, hi = boot_net(dg, dn, s, rng)
            cells.append(f"{pts(p):>5} [{pts(lo)}, {pts(hi)}]")
        dg_wo = [d for d, t in zip(dg, top_g) if t is not top]
        realv = 0.83 * mean(x["d"] for x in r["g_real"]) + 0.17 * mean(x["d"] for x in r["n_real"])
        both = dn + [x["d"] for x in r["n"]["live, never bought"]]
        print(f"   {name:<40}" + "".join(f"{c:>24}" for c in cells)
              + f"  {pts(realv):>6}  {pts(0.83 * mean(dg_wo) + 0.17 * mean(dn)):>14}  {pts(0.83 * mean(dg) + 0.17 * mean(both)):>18}")
    print("   with the history's never-graduate saves (the 30% rules), at s = 81% / 85%:")
    for hname, rname in (("dead 30% / 0 s", "crash 30% (first close under, 0 s)"), ("dead 30% / 5 s", "dead 30% / 5 s"),
                         ("dead 30% / 120 s", "dead 30% / 120 s")):
        v, share, _ = HISTORY[hname]
        save = mean(v) / share / 100
        cg = mean(x["d"] for k in main_g for x in R[rname]["g"][k])
        print(f"      {rname:<36} graduates {pts(cg)} a graduate, never-graduates ~{pts(save)}: "
              + " / ".join(pts(s * cg + (1 - s) * save) for s in (0.81, 0.85)))

    # ---- E
    s = 0.83
    print(f"\n== E. walk-forward at s = {s:.0%}. Fit: sets 1-2's graduates + the coins on the curve that are not our live "
          "buys (the never-bought live non-graduates, pretend fills; the Oct sets' time-stop coins). Test: set 3 + the "
          "live graduates, and the live buys that never graduated")
    fit = ([S1, S2], ["live, never bought", "Oct sets, time stop"])
    test = ([S3, "live"], ["live buys"])

    def score(name: str, gk: list[str], nk: list[str]) -> tuple[float, int, int, float]:
        """(net a trade, graduates sold, graduates, slot minutes a trade)."""
        r = R[name]
        og = [x for k in gk for x in r["g"][k]]
        on = [x for k in nk for x in r["n"][k]]
        return (s * mean(x["d"] for x in og) + (1 - s) * mean(x["d"] for x in on), sum(x["hit"] for x in og), len(og),
                (s * mean(x["hold"] for x in og) + (1 - s) * mean(x["hold"] for x in on)) / 60)
    fams: dict[str, list[str]] = {}
    for name, r in R.items():
        fams.setdefault(r["fam"], []).append(name)
    every = f"all {DISTINCT}"
    print("   a) money: each family's variant with the best net a trade in the fit (none if none beats 0)")
    for fam, names in list(fams.items()) + [(every, list(R))]:
        best = max(names, key=lambda n: score(n, *fit)[0])
        f_, fk, fn, _ = score(best, *fit)
        if f_ <= 0:
            print(f"      {fam:<18} nothing beats today's exit in the fit (best {best}: {pts(f_)})")
            continue
        t_, tk, tn, _ = score(best, *test)
        print(f"      {fam:<18} picks {best:<38} fit {pts(f_):>5} ({fk}/{fn} sold)  test {pts(t_):>5} ({tk}/{tn} sold; "
              f"set 3 alone {pts(score(best, [S3], test[1])[0])}; set 4 {sum(x['hit'] for x in R[best]['g'][S4])}/{len(s4)} sold)")
    print("   b) slot: the variant with the least slot time a trade among those selling at most 1% of the fit's graduates")
    ok = [n for n in R if score(n, *fit)[1] <= 0.01 * score(n, *fit)[2]]
    best = min(ok, key=lambda n: score(n, *fit)[3])
    f_, fk, fn, fs = score(best, *fit)
    t_, tk, tn, ts_ = score(best, *test)
    base_slot = (s * mean(x["base_hold"] for k in test[0] for x in R[best]["g"][k]) + (1 - s) * TIME_STOP_S) / 60
    print(f"      picks {best} ({len(ok)} of {len(R)} qualify): fit {fk}/{fn} sold, {fs:.1f} slot min a trade, net {pts(f_)}; "
          f"test {tk}/{tn} sold, {ts_:.1f} slot min a trade (today {base_slot:.1f}), net {pts(t_)}; set 4 "
          f"{sum(x['hit'] for x in R[best]['g'][S4])}/{len(s4)} sold")
    # chance: the same picks on random halves of the graduates (never-graduates fixed): how much a pick flatters itself
    pool = [(k, i) for k in main_g for i in range(len(sets[k]))]
    dn_fix = {n: mean(x["d"] for x in R[n]["n"]["live buys"]) for n in R}
    print("   chance: picks made on a random half of the graduates (never-graduates: the live buys), scored on the "
          "other half, 400 splits")
    for fam, names in list(fams.items()) + [(every, list(R))]:
        gaps, wins = [], 0
        for _ in range(400):
            rng.shuffle(pool)
            a_, b_ = pool[: len(pool) // 2], pool[len(pool) // 2:]

            def sc(n: str, idx) -> float:
                return s * mean(R[n]["g"][k][i]["d"] for k, i in idx) + (1 - s) * dn_fix[n]
            pick = max(names, key=lambda n: sc(n, a_))
            gaps.append(sc(pick, a_) - sc(pick, b_))
            wins += sc(pick, b_) > 0
        print(f"      money, {fam:<18} in-sample minus out-of-sample {pts(mean(gaps))} points a trade; beats today's exit "
              f"out of sample in {wins / 4:.0f}% of splits")
    over, sold = 0, []
    for _ in range(400):
        rng.shuffle(pool)
        a_, b_ = pool[: len(pool) // 2], pool[len(pool) // 2:]
        cand = [n for n in R if sum(R[n]["g"][k][i]["hit"] for k, i in a_) <= 0.01 * len(a_)]
        pick = min(cand, key=lambda n: s * mean(R[n]["g"][k][i]["hold"] for k, i in a_)
                   + (1 - s) * mean(x["hold"] for x in R[n]["n"]["live buys"]))
        k_ = sum(R[pick]["g"][k][i]["hit"] for k, i in b_)
        sold.append(k_ / len(b_))
        over += k_ > 0.01 * len(b_)
    print(f"      slot pick: sells {pts(mean(sold))[1:]}% of the other half's graduates on average, more than 1% in "
          f"{over / 4:.0f}% of splits")

    # ---- F: how close the graduates come to the slow lines
    print("\n== F. the longest unbroken stretch each coin spends under a line (1-s closes): graduates (sets 1-3 + live) "
          "vs coins on the curve (live buys + never bought); a slow rule is safe only with a margin")
    curve_c = lng + pseudo

    def dwell(t: Trade, line: float) -> tuple[float, float | None]:
        """(longest stretch under `line` before t.end, seconds; when the first stretch of 10+ min began)."""
        best, since, ten = 0.0, None, None
        for x, p in zip(t.ts, t.cl):
            if x <= t.fill_t:
                continue
            if x >= t.end:
                break
            if p <= line:
                since = x if since is None else since
                best = max(best, x - since)
                if ten is None and x - since >= 600:
                    ten = since
            else:
                since = None
        if since is not None:
            best = max(best, t.end - since)
            if ten is None and t.end - since >= 600:
                ten = since
        return best, ten
    for x in (0.3, 0.4, 0.5, 0.6):
        dg_ = sorted(((dwell(t, t.entry * (1 - x))[0], t) for t in all_g), key=lambda z: -z[0])
        dn_ = [dwell(t, t.entry * (1 - x)) for t in curve_c]
        print(f"   {x:.0%} under the fill: graduates over 1 / 2 / 5 / 10 min: "
              + " / ".join(str(sum(d >= m * 60 for d, _ in dg_)) for m in (1, 2, 5, 10))
              + "; longest: " + ", ".join(f"{t.symbol[:7]} {d / 60:.1f} min (waited {t.wait() / 60:.0f})" for d, t in dg_[:4])
              + f"\n      coins on the curve: under it for 10+ min {sum(n is not None for _, n in dn_)}/{len(dn_)}, "
              + "starting " + ", ".join(f"{(n - t.fill_t) / 60:.1f}" for (_, n), t in zip(dn_, curve_c) if n is not None)
              + " min after the buy")

    # ---- G
    print(f"\n== G. slot time at s = {s:.0%} (a coin on the curve holds a slot for the 120-min time stop today), and trades "
          "a day with 2 slots (rule coins at random times; graduates' holds from sets 1-3 + live, coins on the curve "
          "from the live buys + never-bought; a coin finding both slots busy is dropped)")
    lams = (2.5, 4.5, 7.0)
    gh0 = [x["base_hold"] for k in main_g for x in R["dead 30% / 5 s"]["g"][k]]
    print(f"   {'rule':<40} slot min a trade (today -> rule)   trades a day at {', '.join(f'{x * 24:.0f}' for x in lams)} rule coins a day")
    nh0 = [TIME_STOP_S] * 12
    base_line = [trades_a_day(lam, s, gh0, nh0) for lam in lams]
    print(f"   {'today (120-min time stop)':<40} {(s * mean(gh0) + (1 - s) * TIME_STOP_S) / 60:5.1f}"
          + " " * 30 + "  ".join(f"{x:5.0f}" for x in base_line))
    for name, r in R.items():
        gh = [x["hold"] for k in main_g for x in r["g"][k]]
        nh = [x["hold"] for k in ("live buys", "live, never bought") for x in r["n"][k]]
        slot1 = s * mean(gh) + (1 - s) * mean(nh)
        print(f"   {name:<40} {(s * mean(gh0) + (1 - s) * TIME_STOP_S) / 60:5.1f} -> {slot1 / 60:5.1f}" + " " * 21
              + "  ".join(f"{trades_a_day(lam, s, gh, nh):5.0f}" for lam in lams))


if __name__ == "__main__":
    main()
