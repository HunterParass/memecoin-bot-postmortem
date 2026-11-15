"""The paper wallet's arithmetic on the already-read buys (research/PAPER_GAP_NOV15.md, Nov 15).

    python research/paper_gap_study.py [research/shadow_oct16.csv]

Reads F only (Sept 25 - Oct 16) and refuses any row triggered on or after 2026-10-17 (blinding). Results are the
shadow book's (the book's costs); the wallet is sized and banked as the engine does it (risk/manager.size_position,
the real portfolio/vault.ProfitVault). Prints: the paper buys without a shadow twin, the vault's effect on the shown
equity, a resampled month's luck, the cost of sizing by a share of the wallet, and what 1-5 slots take.
"""

from __future__ import annotations

import csv
import math
import random
import statistics as st
import sys
from datetime import datetime, timezone

from memebot.config import Config, ProfitSweepConfig
from memebot.portfolio.store import Store
from memebot.portfolio.vault import ProfitVault
from memebot.strategy.boost import decision_class

BLIND_FROM = "2026-10-17"
START_SOL = 10.0
SKIPPED_HOURS = (0, 1, 2, 3, 4, 5)


def num(x) -> float | None:
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def result(r: dict) -> float:
    """A closed row's result under the bot's exits: the policy result, else the tick replay, else the candles."""
    p, t, c = num(r["policy_ret_pct"]), num(r["tick_ret_pct"]), num(r["ret_pct"])
    return p if p is not None else (t if t is not None else c)


def ts(s: str) -> float:
    return datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp()


def load(path: str) -> list[dict]:
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    late = [r for r in rows if r["time_utc"][:10] >= BLIND_FROM]
    if late:
        raise SystemExit(f"{len(late)} rows triggered on or after {BLIND_FROM}: blinded, not read")
    return rows


def wallet(rets: list[float], frac: float, cap: float | None = None, vault: bool = True, rule: str = "now") -> dict:
    """The trades one after another: a stake of `frac` of the trading equity (at most `cap` SOL), the profit vault
    as the engine runs it (half of each win queued, swept while the equity is above the start). `rule`, the two
    proposals: "above start" queues a win only when the close leaves the equity at or above the start; "new highs"
    queues half of what lifts equity + vault above its highest so far."""
    v = ProfitVault(ProfitSweepConfig(enabled=vault), Store(":memory:"))
    reserve = Config().risk.reserve_sol
    eq = peak = low = high = START_SOL
    for r in rets:
        size = eq * frac if cap is None else min(eq * frac, cap)
        pnl = size * r
        eq += pnl
        if rule == "now" or (rule == "above start" and eq >= START_SOL):
            v.on_close(pnl)
        elif rule == "new highs":
            v.on_close(max(0.0, eq + v.state.swept_sol - high))
            high = max(high, eq + v.state.swept_sol)
        amount = v.sweep_amount(eq, START_SOL, eq, reserve)
        if amount > 0:
            eq -= amount
            v.record_sweep(amount, 0.0, 0.0, None, True)
        peak, low = max(peak, eq), min(low, eq)
    return {"equity": eq, "banked": v.state.swept_sol, "queued": v.state.pending_sol, "peak": peak, "low": low}


def quantile(xs: list[float], p: float) -> float:
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(p * len(xs)))]


def twins(rows: list[dict]) -> None:
    bought = [r for r in rows if decision_class(r["decision"]) == "bought"]
    have = [r for r in bought if r["closed"] == "True"]
    miss = [r for r in bought if r["closed"] != "True"]
    rets = [result(r) for r in have]
    print(f"paper buys: {len(bought)}; with a shadow result {len(have)} (mean {st.mean(rets):+.2f}%, median "
          f"{st.median(rets):+.2f}%, sd {st.pstdev(rets):.1f}%, wins {sum(x > 0 for x in rets) / len(rets):.0%}); "
          f"without one {len(miss)} ({sum(r['graduated'] == 'True' for r in miss)} graduated)")
    print(f"  graduated: with a twin {sum(r['graduated'] == 'True' for r in have) / len(have):.0%}, without "
          f"{sum(r['graduated'] == 'True' for r in miss) / len(miss):.0%}")


def vault_lines(rets: list[float]) -> None:
    print(f"\nthe same buys in order, {START_SOL:g} SOL:")
    for label, frac, cap, on in (("5% of equity, vault on", 0.05, None, True),
                                 ("5% of equity, vault off", 0.05, None, False),
                                 ("flat 0.12 SOL, vault on", 0.0667, 0.12, True),
                                 ("flat 0.12 SOL, vault off", 0.0667, 0.12, False),
                                 ("5%, wins above the start", 0.05, None, "above start"),
                                 ("5%, half of new highs", 0.05, None, "new highs")):
        w = wallet(rets, frac, cap, bool(on), on if isinstance(on, str) else "now")
        print(f"  {label:<26} equity shown {w['equity']:6.2f}  vault {w['banked']:5.2f}  queued {w['queued']:5.2f}  "
              f"total {w['equity'] + w['banked']:6.2f}  (shown peak {w['peak']:.2f}, low {w['low']:.2f})")


def luck_lines(rets: list[float], runs: int = 1000, seed: int = 7) -> None:
    rng, mean = random.Random(seed), st.mean(rets)
    print("\na month drawn from the same buys (% of the start; total = equity + vault):")
    for edge in (mean, 0.03, 0.0):
        for label, frac, cap in (("5% of equity", 0.05, None), ("flat 0.12 SOL", 0.0667, 0.12)):
            tot, shown = [], []
            for _ in range(runs):
                w = wallet([rng.choice(rets) + edge - mean for _ in range(400)], frac, cap)
                tot.append((w["equity"] + w["banked"] - START_SOL) / START_SOL * 100)
                shown.append((w["equity"] - START_SOL) / START_SOL * 100)
            print(f"  edge {edge:+.1%}, {label:<14} 400 trades: total median {st.median(tot):+6.1f} "
                  f"[{quantile(tot, .1):+6.1f}, {quantile(tot, .9):+6.1f}], P(total <= -20%) "
                  f"{sum(x <= -20 for x in tot) / runs:.1%}; equity shown median {st.median(shown):+6.1f}")
    print("\nsizing by a share of the wallet (growth a trade against the plain average):")
    for frac in (0.012, 0.05, 0.0667):
        drag = st.mean(math.log(1 + frac * r) for r in rets) - frac * mean
        print(f"  stake {frac:.1%}: {drag / frac * 100:+.2f} points of a stake a buy")


def slot_lines(rows: list[dict]) -> None:
    """The coins the rule passed (bought, or refused by the account only), outside the skipped hours, through 1-5
    slots at the bot's own hold times: g+32 s for a hybrid sale, g+302 s for a kept coin, 2 h for a never-graduate."""
    trades = []
    for r in rows:
        passed = r["closed"] == "True" and decision_class(r["decision"]) in ("bought", "account")
        if not passed or not r["buy_time_utc"] or int(r["buy_time_utc"][11:13]) in SKIPPED_HOURS:
            continue
        entry, grad = ts(r["buy_time_utc"]), r["graduated"] == "True" and num(r["minutes_to_graduation"]) is not None
        end = entry + 7200.0
        if grad:
            g = ts(r["time_utc"]) + num(r["minutes_to_graduation"]) * 60
            fixed = num(r["tick_ret_pct"]) if num(r["tick_ret_pct"]) is not None else num(r["ret_pct"])
            sold = num(r["policy_ret_pct"]) is not None and abs(num(r["policy_ret_pct"]) - fixed) > 1e-6
            end = max(entry + 1, g + (32 if sold else 302))
        trades.append((entry, end, result(r), grad))
    trades.sort()
    hold = [e - a for a, e, _, _ in trades]
    dead = sum(h for h, t in zip(hold, trades) if not t[3])
    print(f"\nslots: {len(trades)} passing coins, mean {st.mean(t[2] for t in trades):+.2f}%; never-graduates are "
          f"{sum(not t[3] for t in trades) / len(trades):.0%} of them and hold {dead / sum(hold):.0%} of the slot time")
    for slots in (1, 2, 3, 5, None):
        held, taken, missed = [], [], []
        for a, e, r, _ in trades:
            held = [x for x in held if x > a]
            if slots is None or len(held) < slots:
                held.append(e)
                taken.append(r)
            else:
                missed.append(r)
        line = (f"  {slots or 'no limit':>8} slots: takes {len(taken)} ({len(taken) / len(trades):.0%}), mean "
                f"{st.mean(taken):+.2f}%, sum {sum(taken) / 100:+.1f} stakes")
        print(line + (f"; misses {len(missed)}, mean {st.mean(missed):+.2f}%" if missed else ""))


def main(path: str = "research/shadow_oct16.csv") -> None:
    rows = load(path)
    twins(rows)
    scored = sorted((r for r in rows if r["closed"] == "True" and decision_class(r["decision"]) == "bought"),
                    key=lambda r: r["buy_time_utc"])
    rets = [result(r) / 100 for r in scored]
    vault_lines(rets)
    luck_lines(rets)
    slot_lines(rows)


if __name__ == "__main__":
    main(*sys.argv[1:2])
