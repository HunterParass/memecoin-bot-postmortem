"""SKIP_RULES (round 6, Nov 8): which of the rule's skips cost buys, and does each earn its keep out of sample?

Reads research/shadow_oct16.csv (Sept 25 - Oct 16, already-read exploratory data; nothing after Oct 16 is touched).
Every trigger the scanner handed to the shadow book is a row; its `decision` says why the bot didn't buy it. The
skips split in three kinds:

  scanner   judged before a row exists (BoostScanner.scan): first seen past 97%, older than 12 h, 15%+ below its
            high, Mayhem, not a plain SOL curve. The export has NO rows for these, so their value can only be read
            indirectly: how the buys just inside each cut did against the rest (a dose-response check).
  look      the bot's own look couldn't buy it (CANT_BUY): never reached 85%, graduated before 85% or during the
            15 s wait, back under 85% / past 97% at the buy. research/entry_bias_study.py (B.1) covers these.
  rule      today's rule refuses it after the look (RULE_DECISIONS): the small-buy climb (on Sept 30 - Oct 8 at 0.3
            SOL, off since), the night skip and the slow market (both have registered tests: counts only here),
            creator fee, unsafe mint, blacklist, Mayhem at the buy.
  account   paper's own state refused a coin the rule passed (slots full, size too small, kill switch, order
            failed): volume lost, not a rule. The slot count is Ideas #344's registered test.

The result of a buy is the bot's own exits (policy_ret_pct: the 30 s hybrid and the ~300 s sale), the fixed sale
(ret_pct) where that is missing (22 of 1,340). "The rule's buys" are bot_would_buy's population: decision class
bought or account. A skip's value is the mean result of the coins it skips minus the kept coins' mean, with a 90%
percentile bootstrap interval, per period: P0 Sept 25 - Oct 1 (before F), F1 Oct 2-8, F2 Oct 9-16. The cuts (0.3
SOL, 15%, 12 h, 97%) were all chosen on Jul-Sep history, so every period here is out of sample for them.

Usage: python research/skip_rules_study.py [research/shadow_oct16.csv]
"""

from __future__ import annotations

import csv
import random
import statistics
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from memebot.strategy.boost import CANT_BUY, decision_class  # noqa: E402

SMALL_CUT = 0.3          # the small-buy skip's cut while it was on (Ideas #203)
PERIODS = (("P0 Sept 25 - Oct 1", "2026-09-25", "2026-10-02"), ("F1 Oct 2-8", "2026-10-02", "2026-10-09"),
           ("F2 Oct 9-16", "2026-10-09", "2026-10-17"))
BOOT, SEED = 4000, 1


def num(x) -> float | None:
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def result(r: dict) -> float | None:
    """The buy's result under the bot's own exits, else the fixed sale's."""
    p = num(r.get("policy_ret_pct"))
    return p if p is not None else num(r.get("ret_pct"))


def period_of(r: dict) -> str | None:
    day = r["time_utc"][:10]
    return next((name for name, a, z in PERIODS if a <= day < z), None)


def kind(r: dict) -> str:
    """bought / account / look / rule / unknown, from the bot's recorded decision."""
    d = r.get("decision") or ""
    if d.startswith("past 97% before the bot saw it"):   # a scanner-era skip recorded as a decision
        return "look"
    return decision_class(d)


def buyable(r: dict) -> bool:
    return kind(r) in ("bought", "account") and result(r) is not None


def small_climb(r: dict, cut: float = SMALL_CUT) -> bool:
    """The small-buy skip (#203) refuses it: skipped as such, or a measured climb averaging under `cut` SOL a buy."""
    if (r.get("decision") or "").startswith("small-buy climb"):
        return True
    avg = num(r.get("climb_avg_buy"))
    return r.get("climb_seen") == "True" and avg is not None and avg < cut


def mean_ci(xs: list[float], boot: int = BOOT, seed: int = SEED, level: float = 0.9) -> tuple[float, float, float]:
    """(mean, low, high): a percentile bootstrap of the mean."""
    if not xs:
        return float("nan"), float("nan"), float("nan")
    rng = random.Random(seed)
    n = len(xs)
    means = sorted(statistics.fmean(rng.choices(xs, k=n)) for _ in range(boot))
    lo, hi = means[int((1 - level) / 2 * boot)], means[min(boot - 1, int((1 + level) / 2 * boot))]
    return statistics.fmean(xs), lo, hi


def diff_ci(a: list[float], b: list[float], boot: int = BOOT, seed: int = SEED,
            level: float = 0.9) -> tuple[float, float, float]:
    """(mean(a) - mean(b), low, high): the skipped set a against the kept set b, each resampled."""
    if not a or not b:
        return float("nan"), float("nan"), float("nan")
    rng = random.Random(seed)
    ds = sorted(statistics.fmean(rng.choices(a, k=len(a))) - statistics.fmean(rng.choices(b, k=len(b)))
                for _ in range(boot))
    return (statistics.fmean(a) - statistics.fmean(b), ds[int((1 - level) / 2 * boot)],
            ds[min(boot - 1, int((1 + level) / 2 * boot))])


def grad_share(rows: list[dict]) -> float:
    return 100.0 * sum(1 for r in rows if r.get("graduated") == "True") / len(rows) if rows else float("nan")


def compare(name: str, skipped: list[dict], kept: list[dict]) -> list[str]:
    """One skip's value in one period: the skipped coins' mean against the kept, volume and graduation shares, and
    the same without each side's best coin (a jackpot-driven edge turns on one coin)."""
    a, b = [result(r) for r in skipped], [result(r) for r in kept]
    out = []
    if not a or not b:
        return [f"  {name}: skipped {len(a)}, kept {len(b)}: too few to compare"]
    ma, la, ha = mean_ci(a)
    mb, lb, hb = mean_ci(b)
    d, dl, dh = diff_ci(a, b)
    vol = 100.0 * len(a) / (len(a) + len(b))
    out.append(f"  {name}: skips {len(a)} of {len(a) + len(b)} ({vol:.0f}% of the volume)")
    out.append(f"    skipped {ma:+.1f}% a buy [{la:+.1f}, {ha:+.1f}], {grad_share(skipped):.0f}% graduated; "
               f"kept {mb:+.1f}% [{lb:+.1f}, {hb:+.1f}], {grad_share(kept):.0f}% graduated")
    out.append(f"    skipped minus kept: {d:+.1f} points [{dl:+.1f}, {dh:+.1f}]"
               + ("  (the skip PROTECTS: skipped coins clearly worse)" if dh < 0 else
                  "  (the skip COSTS: skipped coins clearly better)" if dl > 0 else "  (not decided)"))
    if len(a) > 1 and len(b) > 1:
        a2, b2 = sorted(a)[:-1], sorted(b)[:-1]
        d2 = statistics.fmean(a2) - statistics.fmean(b2)
        out.append(f"    without each side's best coin: skipped {statistics.fmean(a2):+.1f}%, kept "
                   f"{statistics.fmean(b2):+.1f}%, difference {d2:+.1f}")
    return out


def funnel(rows: list[dict]) -> list[str]:
    """Where the triggers went, by class and by decision."""
    out = []
    by_kind = Counter(kind(r) for r in rows)
    out.append("  by class: " + ", ".join(f"{k} {v} ({100 * v / len(rows):.0f}%)" for k, v in by_kind.most_common()))
    def stem(r: dict) -> str:
        return (r.get("decision") or "(none)").split(":")[0].split(" at the buy")[0]

    dec = Counter(stem(r) for r in rows)
    for d, n in dec.most_common():
        scored = sum(1 for r in rows if stem(r) == d and result(r) is not None)
        out.append(f"    {n:5d}  {d}  ({scored} with a replay result)")
    return out


def below_bucket(r: dict) -> str:
    b = num(r.get("below_peak_pct")) or 0.0
    return "0%" if b == 0 else "0-5%" if b < 5 else "5-10%" if b < 10 else "10-15%"


def age_bucket(r: dict) -> str:
    a = num(r.get("age_min"))
    if a is None:
        return "unknown"
    return "< 1 h" if a < 60 else "1-3 h" if a < 180 else "3-6 h" if a < 360 else "6-12 h"


def by_bucket(name: str, rows: list[dict], key) -> list[str]:
    groups: dict[str, list[float]] = {}
    grads: dict[str, list[dict]] = {}
    for r in rows:
        groups.setdefault(key(r), []).append(result(r))
        grads.setdefault(key(r), []).append(r)
    out = [f"  {name}:"]
    for k in sorted(groups, key=lambda k: statistics.fmean([num(x.get(name.split()[0])) or 0 for x in grads[k]])):
        m, lo, hi = mean_ci(groups[k])
        out.append(f"    {k:>8}: {len(groups[k]):4d} buys, {m:+.1f}% a buy [{lo:+.1f}, {hi:+.1f}], "
                   f"{grad_share(grads[k]):.0f}% graduated")
    return out


def hour_utc(r: dict) -> int | None:
    t = r.get("buy_time_utc") or r.get("time_utc")
    try:
        return datetime.strptime(t, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).hour
    except (TypeError, ValueError):
        return None


def run(path: Path) -> list[str]:
    rows = [r for r in csv.DictReader(open(path, encoding="utf-8")) if period_of(r)]
    out = [f"{path.name}: {len(rows)} triggers, {sum(1 for r in rows if result(r) is not None)} with a replay "
           f"result, {sum(1 for r in rows if buyable(r))} the bot's own look could buy (bot_would_buy)"]
    out.append("\n== 1. The funnel: where the triggers went ==")
    for name, a, z in PERIODS:
        sub = [r for r in rows if period_of(r) == name]
        out.append(f"{name} ({len(sub)} triggers):")
        out += funnel(sub)
    out.append("\n== 2. Skips with no row at all (judged in the scanner) ==")
    out.append("  first seen past 97%, older than 12 h, 15%+ below its high, Mayhem, not a plain SOL curve: the export "
               "has no rows for these, so their cost in buys can't be counted here. The only mechanism check: the "
               "buys just inside each cut against the rest (section 4).")
    out.append("\n== 3. The small-buy climb skip (#203; on Sept 30 - Oct 8 at 0.3 SOL, off since; recorded always) ==")
    out.append("  skipped: the bot's 'small-buy climb' decisions plus, with the skip off, the rule's buys whose "
               "measured climb averaged under 0.3 SOL; kept: the rule's other buys with a measured climb")
    for name, _, _ in PERIODS:
        sub = [r for r in rows if period_of(r) == name and result(r) is not None
               and (buyable(r) or (r.get("decision") or "").startswith("small-buy climb"))]
        measured = [r for r in sub if r.get("climb_seen") == "True" or
                    (r.get("decision") or "").startswith("small-buy climb")]
        out.append(f"{name}: {len(sub)} rule buys, {len(measured)} with the climb measured")
        out += compare("small-buy climb < 0.3 SOL", [r for r in measured if small_climb(r)],
                       [r for r in measured if not small_climb(r)])
    allm = [r for r in rows if result(r) is not None and (buyable(r) or (r.get("decision") or "")
                                                          .startswith("small-buy climb"))
            and (r.get("climb_seen") == "True" or (r.get("decision") or "").startswith("small-buy climb"))]
    out.append("All three periods:")
    out += compare("small-buy climb < 0.3 SOL", [r for r in allm if small_climb(r)],
                   [r for r in allm if not small_climb(r)])
    out.append("\n== 4. The scanner's cuts, read from the buys just inside them (indirect) ==")
    buys = [r for r in rows if buyable(r)]
    for name, _, _ in PERIODS:
        sub = [r for r in buys if period_of(r) == name]
        out.append(f"{name} ({len(sub)} of the rule's buys):")
        out += by_bucket("below_peak_pct (below the coin's high at the trigger; the cut is 15%)", sub, below_bucket)
        out += compare("10-15% below the high (the band next to the cut)", [r for r in sub if
                                                                              below_bucket(r) == "10-15%"],
                       [r for r in sub if below_bucket(r) != "10-15%"])
        out += by_bucket("age_min (the coin's age at the trigger; the cut is 12 h)", sub, age_bucket)
        out += compare("1 h+ old (the 11 h next to the cut)", [r for r in sub if age_bucket(r) != "< 1 h"],
                       [r for r in sub if age_bucket(r) == "< 1 h"])
    out.append("All three periods:")
    out += by_bucket("below_peak_pct (below the coin's high at the trigger; the cut is 15%)", buys, below_bucket)
    out += compare("10-15% below the high", [r for r in buys if below_bucket(r) == "10-15%"],
                   [r for r in buys if below_bucket(r) != "10-15%"])
    out += by_bucket("age_min (the coin's age at the trigger; the cut is 12 h)", buys, age_bucket)
    out += compare("1 h+ old", [r for r in buys if age_bucket(r) != "< 1 h"],
                   [r for r in buys if age_bucket(r) == "< 1 h"])
    out += compare("6-12 h old (the band next to the cut)", [r for r in buys if age_bucket(r) == "6-12 h"],
                   [r for r in buys if age_bucket(r) != "6-12 h"])
    old, far = [r for r in buys if age_bucket(r) != "< 1 h"], [r for r in buys if below_bucket(r) == "10-15%"]
    both = [r for r in old if r in far]
    out.append(f"  overlap: {len(both)} of the {len(old)} 1 h+ coins are also 10-15% below the high "
               f"({len(far)} such coins in all)")
    out += compare("1 h+ old but under 10% below the high", [r for r in old if r not in far],
                   [r for r in buys if r not in old])
    out += compare("10-15% below the high but under 1 h old", [r for r in far if r not in old],
                   [r for r in buys if r not in far])
    out.append("\n== 5. The account's refusals (the rule passed; paper's own state said no): volume, not a rule ==")
    for d in ("slots full", "size too small", "kill switch", "order failed"):
        sub = [r for r in rows if (r.get("decision") or "").startswith(d)]
        scored = [r for r in sub if result(r) is not None]
        days = sorted(Counter(r["time_utc"][:10] for r in sub).items())
        out.append(f"  {d}: {len(sub)} triggers ({len(scored)} scored), {days[0][0]} to {days[-1][0]}"
                   if days else f"  {d}: 0")
        if d == "slots full":
            out.append("    (how many slots: Ideas #344's registered replay decides; its window starts Oct 23)")
    out.append("\n== 6. Registered tests' coins: counts only (the night test and P's forward check read them) ==")
    night = [r for r in buys if (h := hour_utc(r)) is not None and h < 6]
    out.append(f"  buys at 00-05 UTC (the night skip, #285): {len(night)} of {len(buys)} rule buys "
               f"({100 * len(night) / len(buys):.0f}%)")
    pace = [r for r in buys if num(r.get("grads_1h")) is not None]
    out.append(f"  slow market (#157): the export carries grads_1h on {len(pace)} buys only; nothing to read here")
    out.append("\n== 7. Skips that never fired in this data ==")
    for d in ("creator fee too high", "unsafe mint", "blacklisted", "Mayhem coin", "no on-chain price",
              "already holding it"):
        out.append(f"  {d}: {sum(1 for r in rows if (r.get('decision') or '').startswith(d))} decisions")
    out.append(f"  Mayhem flagged at the trigger: {sum(1 for r in rows if r.get('mayhem') == 'True')} triggers "
               f"({sum(1 for r in buys if r.get('mayhem') == 'True')} among the rule's buys)")
    out.append("\n== 8. The look's refusals (CANT_BUY): the entry-bias study's ground, listed for the volume ==")
    for d in CANT_BUY:
        sub = [r for r in rows if (r.get("decision") or "").startswith(d)]
        out.append(f"  {d.strip():40s} {len(sub):5d} triggers, {sum(1 for r in sub if result(r) is not None)} the "
                   "replay scored anyway")
    return out


if __name__ == "__main__":
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "research" / "shadow_oct16.csv"
    print("\n".join(run(src)))
