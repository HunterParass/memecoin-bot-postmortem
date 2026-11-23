"""What every graduated coin does in the 24 h after it graduates (the owner, Oct 22: "track the data in every way we
can"). Measured, never traded. The bot sells its own coins by ~300 s after graduation; this keeps what the rest of
the day did, for every graduation the stream reports, ours and all the others. It answers questions the shadow book
can't: would holding longer have paid, how the rule's picks compare with every graduate, whether a coin the bot gave
up on (the 2 h time stop) graduated after all, and how the market's graduates behave day to day.

pump.fun's 1-minute candles (the shadow book's own request), read 24 h after the graduation in two windows of at most
900 minutes each: under the request's 1,000-candle limit, so each window comes back whole whichever end the API keeps.
Kept per coin, in multiples of the graduation price (GRAD_PRICE_SOL): the price at 5 min, 30 min, 1 h, 6 h and 24 h,
the 24 h high and the minute it came, the low, the last minute the coin traded and how many minutes it traded, and a
close every 15 minutes (~1.5 KB a coin, kept forever in the journal's graduates table)."""

from __future__ import annotations

import bisect
import logging

from .boost import GRAD_PRICE_SOL

log = logging.getLogger(__name__)

FOLLOW_S = 24 * 3600.0
WINDOW_S = 900 * 60.0            # one request's window: 900 one-minute candles at most
DUE_AFTER_S = FOLLOW_S + 600.0   # read once the day's last candles have settled
CHECKPOINTS = (("x5m", 300.0), ("x30m", 1800.0), ("x1h", 3600.0), ("x6h", 6 * 3600.0), ("x24h", FOLLOW_S))
STEP_S = 900.0                   # the kept series: a close every 15 minutes
TRIES = 6                        # answers without candles before it's given up
RETRY_S = 3600.0                 # a failed read waits an hour: a site block (Cloudflare, Oct 22) passes
MAX_RETRY_S = 6 * 3600.0         # ...doubling to this while the site stays blocked
GIVE_UP_S = 7 * 86400.0          # a request that keeps failing is given up a week after the graduation
PICK_FROM = 200                  # Nov 23: the due rows looked at for the shadow book's coins first
SUMMARY_VERSION = 2


def _r(x: float | None) -> float | None:
    return None if x is None else float(f"{x:.4g}")


def summarize(candles: list[tuple], graduated_at: float) -> dict | None:
    """The 24 h after `graduated_at` from 1-minute candles [(t, open, high, low, close)], or None with none in it. A
    price at a moment is the last close at or before it (an AMM's price only moves on trades): a candle's close is at
    its start + 60 s (v2, the Oct 26 audit: v1 read the minute starting at the moment, up to 60 s late)."""
    g = graduated_at
    pts = sorted(c for c in candles if g - 60 <= c[0] <= g + FOLLOW_S)
    after = [c for c in pts if c[0] >= g]
    if not after:
        return None
    closes = [c[0] + 60 for c in pts]

    def x_at(t: float) -> float | None:
        i = bisect.bisect_right(closes, t) - 1
        return _r(pts[i][4] / GRAD_PRICE_SOL) if i >= 0 else None
    hi = max(after, key=lambda c: c[2])
    out: dict = {"v": SUMMARY_VERSION, **{name: x_at(g + s) for name, s in CHECKPOINTS}}
    out.update(max_x=_r(hi[2] / GRAD_PRICE_SOL), max_at_min=round((hi[0] - g) / 60, 1),
               min_x=_r(min(c[3] for c in after) / GRAD_PRICE_SOL), last_min=round((after[-1][0] - g) / 60, 1),
               minutes=len(after), c15=[x_at(g + k * STEP_S) for k in range(1, int(FOLLOW_S / STEP_S) + 1)])
    return out


async def followups_once(store, api, now: float, max_n: int = 2, prefer=None) -> int:
    """Read the 24 h follow-up of up to `max_n` graduations that are due; returns how many got one. An answer without
    candles is tried again RETRY_S later, TRIES times in all, then given up. A failed request (a site block) waits
    RETRY_S, doubling to MAX_RETRY_S, and is given up only GIVE_UP_S after the graduation (the twelfth review, Oct 26:
    six hourly tries lost every graduate that came due in a block longer than 6 h, as Oct 16's 16 h one). Nov 23:
    GeckoTerminal's budget skipping one (GtBusy: nothing sent) ends the pass with nothing counted; the mints in
    `prefer` (the shadow book's) go first among the due ones."""
    if api is None or not hasattr(api, "candles"):
        return 0
    from ..utils.gt_budget import FOLLOWUP, GT_PRIORITY, GtBusy

    got = 0
    due = store.graduates_due(now - DUE_AFTER_S, now, max(max_n, PICK_FROM))
    if prefer:   # Nov 23: the coins the bot's rule triggered on first (the graduates test, #351, reads those)
        due.sort(key=lambda row: row[0] not in prefer)
    # Nov 23: GeckoTerminal's budget gives these only what the shadow book's trades leave (utils/gt_budget.py)
    prio = GT_PRIORITY.set(FOLLOWUP)
    try:
        for mint, g, data in due[:max_n]:
            try:
                first = await api.candles(mint, int(g * 1000), g + WINDOW_S)
                second = await api.candles(mint, int((g + WINDOW_S) * 1000), g + FOLLOW_S + 60)
            except GtBusy:
                break   # no request was sent: nothing counted, the row is due again at the next pass
            except Exception as exc:
                log.debug("graduate follow-up of %s: %s", mint, exc)
                data["fails"] = int(data.get("fails", 0)) + 1
                wait = min(MAX_RETRY_S, RETRY_S * 2 ** (data["fails"] - 1))
                store.graduate_update(mint, data, done=now - g >= GIVE_UP_S, next_try=now + wait)
                continue
            summary = summarize(list({c[0]: c for c in list(first) + list(second)}.values()), g)
            if summary is None:
                data["tries"] = int(data.get("tries", 0)) + 1
                store.graduate_update(mint, data, done=data["tries"] >= TRIES, next_try=now + RETRY_S)
                continue
            data["after24"] = summary
            store.graduate_update(mint, data, done=True)
            got += 1
    finally:
        GT_PRIORITY.reset(prio)
    return got
