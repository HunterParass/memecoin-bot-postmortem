"""The trade size our own trades support (Ideas #294, #298). A measurement: nothing here changes how the bot trades.

Ideas #294 (research/pause_rule_study.py): at ~+0.8% a trade after costs, 5% of the bankroll a trade shrinks the
bankroll and 1-2% grows it. The share of the bankroll that grows it fastest over many trades is the one that
maximises the average of log(1 + share x a trade's return) (the Kelly share, roughly the edge over the variance):
bigger shares let the -90% coins cost more than the winners pay. Ideas #298 (research/bankroll_floor_study.py): real
money skips a trade under risk.min_position_sol (0.05 SOL) instead of raising it, so a bankroll trades at a share f
only while bankroll x f clears the minimum; started at exactly minimum / f it freezes after its first losses, and it
needs ~2x that to trade through the 30-50% drawdowns these coins produce.

`report_lines` reads that share off the very trades the real-money gate counts (ShadowBook.readiness: the closed
shadow trades of the last live_min_shadow_days, the second-by-second replay where there is one, after the book's
costs), next to the share the bot trades today (portfolio/capacity.py position_fraction: risk_per_trade_pct /
sizing_stop_pct, 1.5 / 30 = 5%). The returns carry the book's fees at strategies.boost.shadow_size_sol; a trade
of another size pays a different share in fixed fees (#298), so the size is a guide, not a setting.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

MIN_TRADES = 50        # fewer and the best share is mostly noise
GRID_STEP = 0.0025     # shares searched: 0, 0.25%, 0.5%, ... 20%
GRID_MAX = 0.20
RESAMPLES = 300        # bootstrap resamples for the 80% range (seeded: the same trades give the same range)
SEED = 7
FREEZE_MULT = 2.0      # Ideas #298: a bankroll needs ~2x min_position_sol / share to trade through its drawdowns
_RUIN = 1e-12          # a trade that would cost more than the whole bankroll: as bad as it gets, not a math error


def grid(step: float = GRID_STEP, top: float = GRID_MAX) -> list[float]:
    return [round(i * step, 10) for i in range(int(round(top / step)) + 1)]


def _log_mult(f: float, r: float) -> float:
    return math.log(max(1.0 + f * r, _RUIN))


def log_growth(returns: list[float], f: float) -> float:
    """The bankroll's average log growth a trade at share `f` of it: the mean of log(1 + f x r)."""
    if not returns:
        return 0.0
    return math.fsum(_log_mult(f, r) for r in returns) / len(returns)


def _steps(returns: list[float], fracs: list[float]) -> list[list[float]]:
    """steps[k][i]: what moving from fracs[k] to fracs[k + 1] adds to trade i's log growth."""
    logs = [[_log_mult(f, r) for r in returns] for f in fracs]
    return [[b - a for a, b in zip(lo, hi)] for lo, hi in zip(logs, logs[1:])]


def _best(steps: list[list[float]], fracs: list[float], idx: list[int] | None = None) -> float:
    """The grid share with the most log growth on the trades (or on the resample `idx` of them). log(1 + f r) is
    concave in f, so the gain of one more step only falls as f rises: the answer is the first step that gains
    nothing, found by halving (ties go to the smaller share)."""
    lo, hi = 0, len(steps)
    while lo < hi:
        mid = (lo + hi) // 2
        s = steps[mid]
        gain = sum(map(s.__getitem__, idx)) if idx is not None else sum(s)
        if gain > 0:
            lo = mid + 1
        else:
            hi = mid
    return fracs[lo]


def best_fraction(returns: list[float], step: float = GRID_STEP, top: float = GRID_MAX) -> float:
    """The share of the bankroll a trade (on the grid) that grows it fastest on these returns (fractions)."""
    fracs = grid(step, top)
    return _best(_steps(list(returns), fracs), fracs) if returns else 0.0


@dataclass
class SizeFit:
    n: int
    mean: float              # a trade's average return (fraction)
    best: float              # the growth-best share f*
    low: float               # 80% bootstrap range of f*
    high: float
    growth_best: float       # the bankroll's average log growth a trade at f*
    current: float           # the share the bot trades
    growth_current: float
    min_position_sol: float
    top: float = GRID_MAX
    all_won: bool = False
    all_lost: bool = False

    @property
    def at_top(self) -> bool:
        return self.best >= self.top - 1e-12

    @property
    def bankroll_sol(self) -> float | None:
        """The smallest bankroll that trades at f* with real money without freezing (Ideas #298)."""
        return FREEZE_MULT * self.min_position_sol / self.best if self.best > 0 else None


def fit(returns: list[float], current: float, min_position_sol: float, resamples: int = RESAMPLES,
        seed: int = SEED, step: float = GRID_STEP, top: float = GRID_MAX) -> SizeFit:
    """f*, its seeded bootstrap 80% range, and the growth at f* and at the bot's share, from per-trade returns
    after costs as fractions (-0.9 lost 90% of the stake, +0.25 made 25%)."""
    rets = [float(r) for r in returns]
    if not rets:
        raise ValueError("no returns")
    fracs = grid(step, top)
    steps = _steps(rets, fracs)
    best = _best(steps, fracs)
    rng, n = random.Random(seed), len(rets)
    population = range(n)
    boots = sorted(_best(steps, fracs, rng.choices(population, k=n)) for _ in range(resamples))
    low = boots[max(0, math.ceil(0.1 * resamples) - 1)] if boots else best
    high = boots[max(0, math.ceil(0.9 * resamples) - 1)] if boots else best
    return SizeFit(n, math.fsum(rets) / n, best, low, high, log_growth(rets, best), current,
                   log_growth(rets, current), min_position_sol, top,
                   all_won=all(r > 0 for r in rets), all_lost=all(r < 0 for r in rets))


def _pct(f: float) -> str:
    return f"{round(f * 100, 2):g}%"


def _growth(g: float) -> str:
    """A trade's average log growth as the bankroll's change over 100 trades (a trade's alone rounds to 0.00%)."""
    mult = math.exp(min(100 * g, 50.0))
    return "more than x10" if mult > 10 else f"{mult - 1:+.1%}"


def size_lines(returns: list[float], current: float, min_position_sol: float, label: str = "",
               min_trades: int = MIN_TRADES, **kw) -> list[str]:
    """The report's size lines. `label` says which trades these are (e.g. " in the last 14 days")."""
    n = len(returns)
    if n < min_trades:
        return [f"Size: not enough trades yet: {n} of {min_trades} shadow trades{label} to say which trade size grows "
                f"the bankroll most (the bot trades {_pct(current)} of it a trade)"]
    s = fit(returns, current, min_position_sol, **kw)
    trades = f"our {n} shadow trades{label}"
    rng = (_pct(s.high) if s.low == s.high else f"{round(s.low * 100, 2):g}-{_pct(s.high)}") \
        + ("+" if s.high >= s.top - 1e-12 else "")
    bot = f"{_growth(s.growth_current)} at the bot's {_pct(current)}"
    if s.all_won:
        return [f"Size: every one of {trades} won, so on them no size is too big (the best is the top of the "
                f"0-{_pct(s.top)} range searched); that says nothing about the right size until losses show up. "
                f"The bot trades {_pct(current)}."]
    if s.best <= 0:
        why = "every one lost" if s.all_lost else f"they average {s.mean:+.1%} a trade after costs"
        extra = f"; 80% range of the best size {rng}" if s.high > 0 else ""
        return [f"Size: no size grows the bankroll on {trades} ({why}{extra}); the bot trades {_pct(current)}.",
                f"  per 100 trades the bankroll goes {bot}"]
    if s.at_top:
        return [f"Size: {trades} grow the bankroll most at {_pct(s.top)} or more a trade, the top of the range "
                f"searched (80% range {rng}): a few big winners carry them, too few losses to size by; the bot "
                f"trades {_pct(current)}.",
                f"  per 100 trades the bankroll goes {_growth(s.growth_best)} at {_pct(s.best)} and {bot}"]
    where = ("inside that range" if s.low <= current <= s.high
             else "above that range" if current > s.high else "below that range")
    return [f"Size: {trades} grow the bankroll most at ~{_pct(s.best)} a trade (80% range {rng}); the bot trades "
            f"{_pct(current)}, {where}.",
            f"  per 100 trades the bankroll goes {_growth(s.growth_best)} at ~{_pct(s.best)} and {bot}. "
            f"At ~{_pct(s.best)}, real money needs ~{s.bankroll_sol:.1f} SOL to start (2 x the {min_position_sol:g} "
            f"SOL minimum / {_pct(s.best)}; less and it stops trading after its first losses)."]


def gate_returns(book, now: float) -> list[float]:
    """The returns (fractions) of the trades the real-money gate averages, chosen exactly as
    ShadowBook.readiness chooses them: closed shadow trades with an exit in the last live_min_shadow_days, the
    second-by-second replay where there is one, else the candle replay; both after the book's costs."""
    days = book.cfg.live_min_shadow_days
    closed = [t for t in book.trades if t.closed and t.exit_ts is not None]
    return [(t.tick_ret_pct if t.tick_ret_pct is not None else t.ret_pct) / 100.0
            for t in closed if now - t.exit_ts <= days * 86400]


def report_lines(book, cfg, now: float) -> list[str]:
    """`memebot report` and the daily email: the size the gate's trades support, under the gate's line."""
    from .capacity import position_fraction

    try:
        return size_lines(gate_returns(book, now), position_fraction(cfg), cfg.risk.min_position_sol,
                          label=f" in the last {book.cfg.live_min_shadow_days:.0f} days")
    except Exception as exc:   # a measurement: never worth losing the report or the email over
        return [f"Size: not available ({exc})"]
