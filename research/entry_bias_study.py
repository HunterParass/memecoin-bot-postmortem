"""B.1 (fourth outside review, Oct 20): does the shadow book's ENTRY match the bot's? (Oct 20)

The shadow book (memebot/strategy/boost.py ShadowBook.resolve_once) replays every trigger with replay_variant on
pump.fun's 1-minute candles: it enters at the OPEN of the minute after the first minute that CLOSES at 85%+ of the
nominal graduation price, if that minute ended before graduation (entry_on_close). The bot (memebot/engine.py
_boost_pending_check) sees the coin at 85% on a scan, looks 15 s later, buys only at 85-97%, else looks again every
60 s for up to 120 min after the trigger, and fills ~7 s after the look, on the curve. Three ways they can differ:

  late     the replay waits for a minute to close, so it buys up to a minute (or more) after the bot
  pool     the minute after that close can be after graduation: the replay "buys" in the pool a coin the bot
           never could (it graduated during the bot's 15 s wait), and every such buy graduated
  no cap   the replay has no 97% cap at the look and no 120-min limit, so it buys coins the bot skips

On the paper journal (F, Oct 2-16, exploratory) 294 of the replay's 1,178 buys graduated during the bot's wait and
113 were coins the bot never saw at 85%; the replay skipped 96 of the bot's 407 buys. That journal mixes the
replay's rule with the bot's scan gaps. This study separates them on coins where both can be read on the same
trades:

  W   the never-graduate watches (research/nongrad_study.py, Oct 6-11; every coin first seen at 80%+ in a watch,
      graduates and never-graduates, 1-second candles from 30 min before first sight): the bot's rule is
      nongrad_study.replay (1-second closes; the trigger filters, look, cap, 120-min wait, time stop)
  O   the October graduates (research/longwin_study.py, data/longwin, Oct 4-7; 1-second candles from 30 min before
      graduation, earlier minutes from 1-minute candles): the bot's rule is longwin_study.run(den="nominal") (V4)

For each coin the shadow side is replay_variant itself, on the real 1-minute candles fetched as the shadow book
fetches them (from max(creation, trigger - 1 h) to trigger + 6 h + 120 s; cached in data/entry_bias/), from the
same trigger (the first 1-second close at 60%+; coins whose trigger the bot's filters skip are left out on both
sides). Both sides' returns are gross (no costs), and each is also scored with ONE exit on 1-second prices (sale at
graduation + 300 s, or the 120-min time stop on the curve), so the difference is the entry alone.

F (--f): the paper journal's rule buys of Oct 2-16 split by the bot's own recorded decision at its look, and pump.fun's
1-second prices around the replay's entry where it still has them (exploratory: F was read before).

RESULTS (Oct 20)
  W  138 coins (22 never graduated). Both buy 45; the bot only 13 (a brief spike its look caught, no minute closed at
     85%+: 62% graduated, -0.8% gross); the shadow only 11 (8 graduated before the bot's look found them in range, 2
     before its fill; 90% graduated, +13.1%), 1 of them in the pool. On the 45 both buy, the shadow buys a median 2 s
     earlier, at a +0.7% higher price: -0.9 points a buy on the same exit. Books (gross): the bot +13.4% on 58 buys
     (83% graduated), the shadow as it scores +14.8% on 56 (89%).
  O  593 graduates. Both buy 188; the bot only 70 (+17.2%); the shadow only 77, 73 of them coins that graduated before
     the bot's look found them in range or before its fill (+39.3%), 3 in the pool. On the 188: +1.9% higher price,
     -1.7 points a buy. Books: the bot +13.7% on 258, the shadow +18.7% on 265.
  The look four ways on the same 1-second prices: the 97% cap changes nothing (W 59 buys instead of 58, O 259 instead
  of 258, same results); a look at each minute's close (filled 7 s later) buys fewer coins that do better each (W 47
  at +14.2%, 89% graduated; O 208 at +19.6%) but makes about the same per trigger (W +4.9 vs +5.6 points, O +6.9 vs
  +5.9) and no more jackpots (3x+: W 2 vs 3, O 5 vs 6). The shadow's extra O buys over that (265 vs 208) are coins it
  "buys" at a minute's open seconds before graduation, which no bot could fill.
  F  1,178 replay buys: 498 the bot's own look couldn't make (-10.7% each under the bot's exits, 18% never graduated):
     294 graduated during its 15 s wait (+5.0%, none failed), 113 it never saw at 85% in 120 min (-63.1%, 80% never
     graduated), 81 graduated before 85% (+4.7%), 10 others. The 680 it could make: +5.8% (15%). The book reads -1.2%
     a buy where the bot's own buys made +5.8%. The 113 are brief spikes: on the 18 with 1-second prices, the price
     was at 85%+ for a median 16 s in all (the bot's buys: 66 s), and only 6 of 18 were still there 15 s after the
     replay's entry (83 of 105 of the bot's buys): the replay enters at the open after a minute that closed on the
     spike, which the bot's look would refuse. 30% of F's jackpot points (+3,544 of +11,340 at +100%+) were coins the
     bot's look couldn't buy, nearly all fast graduates; the bot-buyable buys made +3,936 points, -3,861 without
     their 43 jackpots (all at the book's costs; at the audited costs +6,202, -2,690 without their 50 jackpots: 7.4%
     of the 680 rather than 6.3%, fifth outside review). The 680 are the replay's buys filtered to the coins the look
     could make, not the bot's own buys: 96 of those the replay never bought.
  ANSWER: the shadow book's entry differs from the bot's in two ways that pull in opposite directions. On clean data
  (no spikes in O, few in W) it reads 1.4-5 points a buy too HIGH (fast graduates no bot can fill in time). On our own
  triggers the brief spikes dominate and it reads ~7 points a buy too LOW. The report's decision lines now show the
  split every day (ShadowBook.decision_lines, "couldn't make (B.1)"). Not changed: the gate, the certification and the
  pre-registered tests still read the replay's buys as registered; making them read only the buys the bot's own look
  could make is a decision for the next review (Ideas #329).

RERUN Oct 21 (fifth outside review, Part A, findings 3, 7, 8), the same data:
  - The clock. The look had read the second starting at the look time, whose close comes a second later. Now a
    decision reads only seconds that have closed, and a fill or sale trades at the price of the second it lands in
    (THE CLOCK in the code). Buy-or-not changes on 1 of 138 W coins and 6 of 593 O coins.
    - The bot's rule: W 57 buys, +12.5%, +5.2 points a trigger (was +5.6); O 252 buys, +13.6%, +5.8 (was +5.9).
    - The 97% cap still changes nothing.
    - A minute-close look: W +4.9, O +7.0 a trigger.
    - Jackpots (3x+): W 3 vs 2, O 5 vs 5.
  - The check against the reference replays now compares the whole record, not just buy-or-not. With the Oct 20
    clock they agree on buy-or-not on 138/138 and 593/593 coins, and on every coin both buy (58 and 258) the fill is
    within 1 s and the entry price within 0.5%. Both replays share that clock and the corrected study no longer
    matches them second for second, which is why the 1-second change is reported, not hidden.
  - The bot's 5-second scans (a new row: its first sight of 85% on the scan grid, phase 0-4 s):
    - W: +4.9 to +6.6 points a trigger (52-58 buys);
    - O: +6.9 to +7.6 (231-240 buys, 3x+ 4-7).
    The unknown phase moves the result by up to ~1.7 points. A minute-close look still makes no more than the bot's
    own look on its grid.
  - The common exit is now applied to both sides. The bot's numbers are the same as under its replays' own exit: none
    of its buys here were valued at the end of their data. On shared buys the replay's entry still costs -0.9 (W) and
    -1.7 (O) points a buy.
  - F by the certification's explicit decision classes (memebot.strategy.boost.decision_class; F's small-buy climbs
    counted, as today's rule buys them): the bot would buy 677 at +5.9% (3 without a decision left out, -25.6%).
  - Seconds at 85%+, not candles: a second without trades keeps the last price. The brief spikes sat at 85%+ for a
    median 28 s (not 16), the bot's own buys 122 s (not 66), the fast graduates 97 s. 8 of the 18 spike coins have a
    30 s+ gap without trades, so theirs is rough.
  - F's times are read as UTC whatever the machine's time zone; this machine is on UTC, so nothing moved.
  The ANSWER stands.

  python research/entry_bias_study.py --download --rate 1.0     # resumable
  python research/entry_bias_study.py
  python research/entry_bias_study.py --f [--download]
"""

from __future__ import annotations

import argparse
import asyncio
import bisect
import calendar
import json
import random
import statistics as st
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import longwin_study as lw  # noqa: E402
import nongrad_study as ng  # noqa: E402

from memebot.config import Config  # noqa: E402
from memebot.data.pumpfun import PumpSwapApi  # noqa: E402
from memebot.strategy.boost import GRAD_PRICE_SOL, HOLD_S, ShadowVariant, SideCosts, replay_variant  # noqa: E402

OUT = Path("data/entry_bias")
NONGRAD = Path("data/nongrad")
FAR = 4e9                        # "now": long after every coin
SALE_S, TIME_STOP_S = 300.0, 120 * 60.0
LOOK_S, FILL_S, WAIT_S = 15.0, 7.0, 120 * 60.0
TRIGGER_FRAC, BUY_FRAC = 0.60, 0.85
ZERO = SideCosts(0.0, 0.0, 0.0, 0.0, 0.0)
SEED, BOOT = 1, 4000
SCAN_S = 5.0                     # the bot's scan interval: its first sight of 85% is on this grid (phase unknown)
# the bot's own skips at the trigger: the scanner never hands these to the shadow book either
TRIGGER_SKIPS = ("first seen past 97%", "older than 12 h", "15%+ below its high", "Mayhem", "one-buy launch",
                 "not a standard SOL curve", "no candles", "no curve candle", "never at 60%")


# ---------------------------------------------------------------- the coins and their triggers

def w_coins(root: Path = NONGRAD) -> list[dict]:
    """Every W coin first at 85% inside a watch (each once, at its earliest crossing), with the bot's replay."""
    outs = [root] + sorted(p for p in root.glob("watch*") if p.is_dir() and (p / "watch.json").exists())
    first: dict[str, dict] = {}
    for out in outs:
        _, start, end = ng.window(out)
        for f in sorted((out / "coins").glob("*.json")):
            d = json.loads(f.read_text())
            r = ng.replay(d, start, end)
            if not r.get("t85") or r["why"] == "first at 85% outside the watch":
                continue
            old = first.get(d["mint"])
            if old is None or r["t85"] < old["bot"]["t85"]:
                first[d["mint"]] = {"set": "W", "mint": d["mint"], "d": d, "bot": r}
    out = []
    for c in first.values():
        d, r = c["d"], c["bot"]
        if any(r["why"].startswith(s) for s in TRIGGER_SKIPS) or r.get("before_data") or r.get("pending"):
            continue
        cs, g = d["candles"], d.get("g")
        curve = [x for x in cs if g is None or x[0] < g]
        trig = next(x for x in curve if x[2] >= TRIGGER_FRAC * GRAD_PRICE_SOL)
        out.append({"set": "W", "mint": d["mint"], "g": g, "created": (d.get("created_ms") or 0) / 1000 or None,
                    "trig": trig[0], "price": trig[2], "t85": r["t85"], "s1": [(x[0], x[2]) for x in cs],
                    "s1_end": d["t1"],
                    "trigger_before_data": r.get("trigger_before_data", False),
                    "bot": {"buy": r["why"] == "bought", "why": r["why"], "fill_t": r.get("fill_ts"),
                            "entry": r.get("level"), "ret": r.get("ret")}})
    return out


def o_trigger(c: lw.Coin) -> tuple[float, float] | None:
    """longwin_study.run's trigger on the nominal level (its first sight at 60%, from the minutes before the 1-s
    window if there): (time, price)."""
    d = GRAD_PRICE_SOL
    if c.s1_from > c.created + 1:
        for m in c.m1:
            if m[0] + 60 <= c.s1_from and m[4] >= TRIGGER_FRAC * d:
                return m[0] + 59, m[4]
    t = c.sight(TRIGGER_FRAC * d, c.s1_from, c.g, None)
    return (t, c.at(t)) if t is not None else None


def o_coins() -> list[dict]:
    order, old = lw.selection(list(lw.SETS))
    coins = lw.load(Path("data/longwin"), old)
    out = []
    for c in coins:
        if c.g - c.created < lw.CLIMB_S:
            continue                                  # one-buy launches: the scanner never triggers on them
        r = lw.run(c, den="nominal")
        if any(r["why"].startswith(s) for s in TRIGGER_SKIPS) or r["why"] == "uncovered":
            continue
        tp = o_trigger(c)
        if tp is None:
            continue
        t85 = c.sight(BUY_FRAC * GRAD_PRICE_SOL, max(tp[0], c.s1_from), c.g, None)
        out.append({"set": "O", "mint": c.mint, "g": c.g, "created": c.created, "trig": tp[0], "price": tp[1],
                    "t85": t85,
                    "s1": [(x[0], x[3]) for x in c.cs], "s1_end": c.g + lw.AFTER_S, "s1_from": c.s1_from,
                    "trigger_before_data": False,
                    "bot": {"buy": r["trade"], "why": r["why"], "fill_t": r.get("fill_t"),
                            "entry": r.get("entry_nom"), "ret": r["ret"] - 1 if r["trade"] else None}})
    return out


# ---------------------------------------------------------------- the 1-minute candles, as the shadow book reads them

def m1_file(mint: str) -> Path:
    return OUT / f"{mint}.json"


async def download(coins: list[dict], rate: float) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    api = PumpSwapApi(rate_per_s=rate)
    api.max_retry_wait_s, api.max_retries = 180.0, 8
    n, t0 = 0, time.time()
    try:
        for c in coins:
            f = m1_file(c["mint"])
            if f.exists():
                continue
            created_ms = int(max(c["created"] or 0.0, c["trig"] - 3600) * 1000)
            try:
                rows = await api.candles(c["mint"], created_ms, c["trig"] + HOLD_S + 120)
            except Exception as exc:
                print(f"{c['mint'][:8]}: {exc}", flush=True)
                continue
            f.write_text(json.dumps({"mint": c["mint"], "created_ms": created_ms, "candles": rows}))
            n += 1
            if n % 25 == 0:
                print(f"{n} coins, {time.time() - t0:.0f} s", flush=True)
    finally:
        await api.close()


# ---------------------------------------------------------------- the two entries, and one exit for both

def shadow(c: dict, m1: list[tuple]) -> dict:
    """The shadow book's own replay (gross): {"buy", "why", "entry_t", "entry", "ret"} (ret on its own 1-min exit)."""
    ex = Config().exits_for("boost")
    r = replay_variant(c["trig"], c["price"], c["price"] / GRAD_PRICE_SOL, {}, ShadowVariant(), m1, c["g"], FAR,
                       ZERO, ex.stop_loss_pct, ex.boost_sell_after_s, ex.time_stop_minutes * 60, with_exit=True,
                       default_entry_frac=BUY_FRAC, entry_on_close=True)
    if r is None or r["ret"] is None:
        return {"buy": False, "why": (r or {}).get("reason", "still open")}
    return {"buy": True, "why": "", "entry_t": r["entry_ts"], "entry": r["entry_px"] / GRAD_PRICE_SOL,
            "ret": r["ret"] / 100, "exit_t": r["exit_ts"]}


# THE CLOCK (fifth outside review, Part A, finding 3): a 1-second candle is stamped with the START of its second, so
# its close is known only when the second is over. A DECISION at time t reads the last second that closed by t
# (known); a FILL or a SALE at time t trades at the price of the second it lands in (traded). One rule throughout.

def _ts(c: dict) -> list[float]:
    if "_ts" not in c:
        c["_ts"] = [x[0] for x in c["s1"]]
    return c["_ts"]


def known(c: dict, t: float) -> float | None:
    """The price a decision at `t` can see: the close of the last second that ended by `t`."""
    i = bisect.bisect_right(_ts(c), t - 1) - 1
    return c["s1"][i][1] if i >= 0 else None


def traded(c: dict, t: float) -> float | None:
    """The price an order landing at `t` trades at: the close of the second it lands in (the last one before)."""
    i = bisect.bisect_right(_ts(c), t) - 1
    return c["s1"][i][1] if i >= 0 else None


def one_exit(c: dict, entry_t: float, entry_frac: float) -> float | None:
    """A buy at `entry_t` and price `entry_frac` x nominal, sold as the bot sells (1-second prices): 300 s after
    graduation if it graduates within the time stop, else 120 min after the buy, on the curve. Gross. The common exit
    of both sides (g+300 or the time stop), not the bot's current hybrid."""
    at = lambda t: traded(c, t)  # noqa: E731
    g = c["g"]
    exit_t = g + SALE_S if g is not None and g <= entry_t + TIME_STOP_S else entry_t + TIME_STOP_S
    if exit_t > c["s1_end"] or (g is not None and exit_t < entry_t):
        return None
    p = at(exit_t)
    return p / (entry_frac * GRAD_PRICE_SOL) - 1 if p else None


def graduated_held(c: dict, entry_t: float) -> bool:
    return c["g"] is not None and c["g"] <= entry_t + TIME_STOP_S


def first_sight(c: dict, phase: float | None = None) -> float | None:
    """When the bot first sees 85%: the end of the first second at 85%+ after the trigger, or on a 5-s scan grid at
    `phase` the first scan whose known price is there. None if never before graduation or the 120-min wait."""
    g, end = c["g"], c["trig"] + WAIT_S
    if phase is None:
        for t, p in c["s1"]:
            if t + 1 > c["trig"] and p >= BUY_FRAC * GRAD_PRICE_SOL:
                t85 = t + 1
                return t85 if (g is None or t85 < g) and t85 <= end else None
        return None
    tau = c["trig"] + (phase - c["trig"]) % SCAN_S
    while tau <= end and (g is None or tau < g):
        p = known(c, tau)
        if p is not None and p >= BUY_FRAC * GRAD_PRICE_SOL:
            return tau
        tau += SCAN_S
    return None


def rule_1s(c: dict, cap: float = 0.97, minute: bool = False, phase: float | None = None,
            legacy: bool = False) -> dict:
    """The bot's rule after the trigger on 1-second closes: a look 15 s after the first 85%, then every 60 s, buying
    at 85%..`cap`, filled 7 s later, until graduation or 120 min after the trigger. `minute`: the looks are at each
    minute's end instead (the first minute that CLOSES at 85%+, as the shadow book reads candles), the fill 7 s
    after it. `phase`: the first sight on the bot's 5-s scan grid at that phase (else every second). Decisions read
    known prices, the fill the traded one (THE CLOCK above). `legacy`: the Oct 20 version (the look read the second
    starting at the look, a second early; the first sight from the reference replay), for the comparison. Gross,
    with one_exit."""
    t85 = c["t85"] if legacy else first_sight(c, phase)
    if t85 is None:
        return {"buy": False, "why": "never at 85%"}
    g = c["g"]

    def at(t):
        if minute:
            return known(c, t)
        return traded(c, t) if legacy else known(c, t)
    due = (t85 // 60 + 1) * 60 if minute else t85 + LOOK_S
    while True:
        if g is not None and due >= g:
            return {"buy": False, "why": "graduated before a look in range"}
        if due > c["trig"] + WAIT_S:
            return {"buy": False, "why": "120 min passed"}
        p = at(due)
        if p is not None and BUY_FRAC <= p / GRAD_PRICE_SOL <= cap:
            break
        due += 60.0
    fill_t = due + FILL_S
    if g is not None and fill_t > g:
        return {"buy": False, "why": "graduated before the fill"}
    e = traded(c, fill_t)
    r = one_exit(c, fill_t, e / GRAD_PRICE_SOL)
    return {"buy": r is not None, "why": "" if r is not None else "no exit price", "fill_t": fill_t,
            "entry": e / GRAD_PRICE_SOL, "ret": r, "grad": graduated_held(c, fill_t)}


RULES = (("the bot's rule (look at +15 s, 85-97%)", {}), ("the same, no 97% cap", {"cap": 9.9}),
         ("a minute's close at 85-97%", {"minute": True}), ("a minute's close, no cap", {"minute": True, "cap": 9.9}))


def rules_table(name: str, coins: list[dict], rng: random.Random) -> None:
    """Each version of the look on the same 1-second prices: buys, graduated, mean, the jackpots (3x+ a buy)."""
    print(f"\n== {name}: the look, four ways, on 1-second prices (gross, sale at g+300 or the 120-min time stop)")
    base = {c["mint"]: rule_1s(c) for c in coins}
    old = {c["mint"]: rule_1s(c, legacy=True) for c in coins}
    # the check against the reference replay, the whole record and not only "bought or not" (finding 3)
    agree = sum(old[c["mint"]]["buy"] == c["bot"]["buy"] for c in coins)
    both = [c for c in coins if old[c["mint"]]["buy"] and c["bot"]["buy"] and c["bot"].get("fill_t")]
    same_t = sum(abs(old[c["mint"]]["fill_t"] - c["bot"]["fill_t"]) <= 1 for c in both)
    same_p = sum(abs(old[c["mint"]]["entry"] / c["bot"]["entry"] - 1) <= 0.005 for c in both if c["bot"]["entry"])
    print(f"   (check, the Oct 20 clock against the reference replay of the bot: the same buy-or-not on {agree} of "
          f"{len(coins)} coins; of the {len(both)} both buy, the fill within 1 s on {same_t}, the entry price within "
          f"0.5% on {same_p})")
    moved = [c for c in coins if base[c["mint"]]["buy"] != old[c["mint"]]["buy"]
             or (base[c["mint"]]["buy"] and abs(base[c["mint"]]["fill_t"] - old[c["mint"]]["fill_t"]) > 0.5)]
    print(f"   (the clock fixed: decisions read only closed seconds; {len(moved)} of {len(coins)} coins change "
          f"(buy or not, or the fill time), {sum(base[c['mint']]['buy'] != old[c['mint']]['buy'] for c in coins)} "
          f"of them buy-or-not)")
    for label, kw in RULES:
        rs = [r for r in (rule_1s(c, **kw) for c in coins) if r["buy"]]
        xs = [r["ret"] for r in rs]
        jack = sum(x >= 2.0 for x in xs)
        print(f"   {label:<40} {len(rs):>4} buys, graduated {sum(r['grad'] for r in rs) / max(1, len(rs)):.0%}, mean "
              f"{mean_ci(xs, rng)}, median {st.median(xs) if xs else float('nan'):+.1%}, 3x+ {jack}, "
              f"points over all {len(coins)} coins {sum(xs) / len(coins) * 100:+.1f}")
    # the bot sees 85% on a 5-s scan whose phase nobody controls: the spread over the five phases
    cells = []
    for ph in range(int(SCAN_S)):
        rs = [r for r in (rule_1s(c, phase=float(ph)) for c in coins) if r["buy"]]
        xs = [r["ret"] for r in rs]
        cells.append(f"{len(rs)} buys {st.mean(xs) if xs else float('nan'):+.1%} ({sum(xs) / len(coins) * 100:+.1f} "
                     f"pts, 3x+ {sum(x >= 2.0 for x in xs)})")
    print("   the bot's rule on its 5-s scans, phase 0-4 s: " + "; ".join(cells))


# ---------------------------------------------------------------- analysis

def mean_ci(xs: list[float], rng: random.Random) -> str:
    if not xs:
        return "n/a"
    if len(xs) < 3:
        return f"{st.mean(xs):+.1%}"
    v = sorted(st.mean(rng.choices(xs, k=len(xs))) for _ in range(BOOT))
    return f"{st.mean(xs):+.1%} [{v[int(.05 * BOOT)]:+.1%}, {v[int(.95 * BOOT) - 1]:+.1%}]"


def book_line(label: str, rows: list[dict], key: str, rng: random.Random) -> str:
    rs = [r for r in rows if r.get(key) is not None]
    grads = [r for r in rs if r[key + "_grad"]]
    xs = [r[key] for r in rs]
    trim = sorted(xs)[:len(xs) - max(1, len(xs) // 50)] if len(xs) >= 50 else xs
    return (f"   {label:<46} {len(rs):>4} buys, graduated {len(grads) / max(1, len(rs)):.0%}, mean "
            f"{mean_ci(xs, rng)}, median {st.median(xs) if xs else float('nan'):+.1%}, without the best 2% "
            f"{st.mean(trim) if trim else float('nan'):+.1%}")


def analyse_set(name: str, coins: list[dict], rng: random.Random) -> dict:
    rows = []
    for c in coins:
        f = m1_file(c["mint"])
        if not f.exists():
            continue
        m1 = [tuple(x) for x in json.loads(f.read_text())["candles"]]
        b, s = c["bot"], shadow(c, m1)
        r = {"mint": c["mint"], "g": c["g"], "bot": b, "sh": s, "tbd": c["trigger_before_data"],
             "bot_ret": b["ret"] if b["buy"] else None,
             "bot_ret_grad": b["buy"] and graduated_held(c, b["fill_t"]),
             "sh_ret": s["ret"] if s["buy"] else None,
             "sh_ret_grad": s["buy"] and graduated_held(c, s["entry_t"]),
             "sh1": one_exit(c, s["entry_t"], s["entry"]) if s["buy"] else None,
             # finding 7: the bot's side through the same exit too (its replay's own exit can value a never-graduate
             # at the end of the data, flagged short)
             "bot1": one_exit(c, b["fill_t"], b["entry"]) if b["buy"] and b.get("entry") else None,
             "short": bool(b.get("short"))}
        r["sh1_grad"], r["bot1_grad"] = r["sh_ret_grad"], r["bot_ret_grad"]
        if s["buy"]:
            r["pool"] = c["g"] is not None and s["entry_t"] >= c["g"]
            r["late_s"] = s["entry_t"] - b["fill_t"] if b["buy"] else None
        rows.append(r)
    print(f"\n== {name}: {len(rows)} coins with a trigger the bot's filters pass and the 1-minute candles read "
          f"({sum(r['g'] is not None for r in rows)} graduated, {sum(r['g'] is None for r in rows)} never did)")
    both = [r for r in rows if r["bot"]["buy"] and r["sh"]["buy"]]
    bot_only = [r for r in rows if r["bot"]["buy"] and not r["sh"]["buy"]]
    sh_only = [r for r in rows if r["sh"]["buy"] and not r["bot"]["buy"]]
    neither = [r for r in rows if not r["bot"]["buy"] and not r["sh"]["buy"]]
    print(f"   who buys: both {len(both)}, the bot only {len(bot_only)}, the shadow only {len(sh_only)}, "
          f"neither {len(neither)}")

    def why(rs, side):
        w: dict[str, int] = {}
        for r in rs:
            w[r[side]["why"]] = w.get(r[side]["why"], 0) + 1
        return ", ".join(f"{k} {v}" for k, v in sorted(w.items(), key=lambda kv: -kv[1]))
    if bot_only:
        print(f"   the bot buys, the shadow doesn't ({len(bot_only)}): {why(bot_only, 'sh')}; graduated "
              f"{sum(r['bot_ret_grad'] for r in bot_only) / len(bot_only):.0%}, the bot made "
              f"{mean_ci([r['bot_ret'] for r in bot_only], rng)}")
    if sh_only:
        pool = [r for r in sh_only if r["pool"]]
        print(f"   the shadow buys, the bot doesn't ({len(sh_only)}): the bot's reason {why(sh_only, 'bot')}")
        print(f"      {len(pool)} of them are bought in the POOL (the minute after the close was after graduation): "
              f"graduated {sum(r['sh_ret_grad'] for r in pool) / max(1, len(pool)):.0%}, the shadow says "
              f"{mean_ci([r['sh_ret'] for r in pool], rng)}")
        rest = [r for r in sh_only if not r["pool"]]
        if rest:
            print(f"      the other {len(rest)}: graduated {sum(r['sh_ret_grad'] for r in rest) / len(rest):.0%}, "
                  f"the shadow says {mean_ci([r['sh_ret'] for r in rest], rng)}")
    if both:
        late = sorted(r["late_s"] for r in both)
        dlev = [r["sh"]["entry"] / r["bot"]["entry"] - 1 for r in both]
        print(f"   bought by both ({len(both)}): the shadow buys a median {st.median(late):+.0f} s after the bot "
              f"(q10 {late[len(late) // 10]:+.0f}, q90 {late[len(late) * 9 // 10]:+.0f}); its entry price is "
              f"{st.mean(dlev):+.1%} on average vs the bot's (median {st.median(dlev):+.1%}); "
              f"{sum(r['pool'] for r in both)} of them in the pool")
        pairs = [r for r in both if r["sh1"] is not None and r["bot1"] is not None]
        diff = [r["sh1"] - r["bot1"] for r in pairs]
        print(f"      the same 1-second exit on both sides: the shadow's entry makes {mean_ci(diff, rng)} a buy vs the "
              f"bot's ({len(pairs)} pairs; {len(both) - len(pairs)} without an exit price on a side, left out)")
    print("   the books (gross; graduated = while held):")
    print(book_line("the bot's rule (1-second)", rows, "bot_ret", rng))
    print(book_line("the bot's entry, the common 1-s exit", rows, "bot1", rng))
    print(book_line("the shadow's entry, the common 1-s exit", rows, "sh1", rng))
    if any(r["short"] for r in rows):
        print(f"   ({sum(r['short'] for r in rows)} of the bot's buys are valued at the end of their data by its own "
              f"replay (short): the common exit leaves them out instead)")
    print(book_line("the shadow book as it scores (1-min exit)", rows, "sh_ret", rng))
    nopool = [r for r in rows if not (r["sh"]["buy"] and r["pool"])]
    print(book_line("the shadow book without its pool buys", nopool, "sh_ret", rng))
    if any(r["tbd"] for r in rows):
        clean = [r for r in rows if not r["tbd"]]
        print(f"   ({sum(r['tbd'] for r in rows)} coins' triggers were before their candles start; without them:)")
        print(book_line("the bot's rule (1-second)", clean, "bot_ret", rng))
        print(book_line("the shadow book as it scores (1-min exit)", clean, "sh_ret", rng))
    return {"rows": rows}


# ---------------------------------------------------------------- F: the paper journal's own decisions (read already)

F_EXPORT = Path("research/shadow_oct16.csv")
F_S1 = Path("data/entry_bias_s1")
from memebot.strategy.boost import decision_class  # noqa: E402  (fifth review, Part A: the certification's classes)


def would_buy(decision: str) -> bool:
    """Today's rule buys it with a free account: the certification's own classes, with F's small-buy climbs counted
    (that week's rule refused them; today's, with the skip off, buys them)."""
    return decision_class(decision) in ("bought", "account") or decision.startswith("small-buy climb")


def f_rows() -> list[dict]:
    """F's rule buys from Oct 2 (the 85% rule), each with the bot's own decision and the book's result."""
    import csv

    def num(x):
        try:
            return float(x)
        except (TypeError, ValueError):
            return None
    out = []
    for r in csv.DictReader(F_EXPORT.open(encoding="utf-8-sig")):
        if r["bought_by_rule"] != "True" or num(r["ret_pct"]) is None or r["time_utc"] < "2026-10-02":
            continue
        res = next(num(r[k]) for k in ("policy_ret_pct", "tick_ret_pct", "ret_pct") if num(r[k]) is not None)
        # UTC whatever the machine's time zone (finding 8: mktime read local time, and time.timezone ignores DST)
        trig = calendar.timegm(time.strptime(r["time_utc"], "%Y-%m-%d %H:%M:%S"))
        buy = (calendar.timegm(time.strptime(r["buy_time_utc"], "%Y-%m-%d %H:%M:%S"))
               if r.get("buy_time_utc") else trig + (num(r["minutes_to_buy"]) or 0) * 60)
        out.append({"mint": r["mint"], "decision": r["decision"], "res": res, "ng": r["graduated"] != "True",
                    "trig": trig, "buy": buy})
    return out


async def download_f(rows: list[dict], rate: float) -> None:
    """1-second candles around the replay's entry, for the bot's buys and the two groups it couldn't buy."""
    F_S1.mkdir(parents=True, exist_ok=True)
    api = PumpSwapApi(rate_per_s=rate)
    api.max_retry_wait_s, api.max_retries = 120.0, 6
    try:
        for r in rows:
            f = F_S1 / f"{r['mint']}.json"
            if f.exists() or not r["decision"].startswith(("bought", "never reached", "graduated during")):
                continue
            seen, before = {}, int(r["buy"] + 180)
            for _ in range(4):
                page = await api.get(f"/v2/coins/{r['mint']}/candles", params={
                    "interval": "1s", "currency": "SOL", "limit": 1000, "createdTs": int((r["trig"] - 60) * 1000),
                    "beforeTs": before})
                xs = [(int(x["timestamp"]) / 1000, float(x["low"]), float(x["high"]), float(x["close"]))
                      for x in page or []]
                seen.update((x[0], x) for x in xs)
                if len(xs) < 1000 or min(x[0] for x in xs) <= r["trig"] - 60:
                    break
                before = int(min(x[0] for x in xs))
            f.write_text(json.dumps({"mint": r["mint"], "trigger": r["trig"], "buy": r["buy"],
                                     "decision": r["decision"], "s1": sorted(seen.values())}))
    finally:
        await api.close()


def analyse_f(rows: list[dict]) -> None:
    print(f"\n== F, the paper journal's rule buys Oct 2-16 ({len(rows)}), by the bot's own decision at its look")
    cant = [r for r in rows if decision_class(r["decision"]) == "look"]
    can = [r for r in rows if would_buy(r["decision"])]
    other = [r for r in rows if r not in cant and r not in can]
    for label, rs in (("all the replay's buys", rows), ("the bot's look couldn't buy", cant),
                      ("the bot would buy", can), ("no decision, or the rule's", other)):
        if not rs:
            continue
        print(f"   {label:<30} {len(rs):>5}, avg {st.mean(r['res'] for r in rs):+.1f}% under the bot's exits, "
              f"{sum(r['ng'] for r in rs) / len(rs):.0%} never graduated")
    groups: dict[str, list[dict]] = {}
    for r in cant:
        groups.setdefault(r["decision"], []).append(r)
    for d, rs in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        print(f"      {d:<40} {len(rs):>4}, avg {st.mean(r['res'] for r in rs):+.1f}%, "
              f"{sum(r['ng'] for r in rs) / len(rs):.0%} never graduated")
    jack = [r for r in rows if r["res"] >= 100]
    jc = [r for r in jack if decision_class(r["decision"]) == "look"]
    print(f"   jackpots (+100%+): {len(jack)}, {len(jc)} of them coins the bot's look couldn't buy, carrying "
          f"{sum(r['res'] for r in jc):+.0f} of their {sum(r['res'] for r in jack):+.0f} points; the bot-buyable "
          f"buys total {sum(r['res'] for r in can):+.0f} points, "
          f"{sum(r['res'] for r in can if r['res'] < 100):+.0f} without their jackpots")
    # the spike check: how long the price stayed at 85%+ around the replay's entry (the minute's open)
    print("   1-second prices around the replay's entry (where pump.fun still has them):")
    by: dict[str, list[dict]] = {}
    for f in sorted(F_S1.glob("*.json")):
        d = json.loads(f.read_text())
        s1, b = d["s1"], d["buy"]
        if not s1 or s1[0][0] > b - 60:
            continue
        ts = [x[0] for x in s1]

        def at(t):
            i = bisect.bisect_right(ts, t) - 1
            return s1[i][3] / GRAD_PRICE_SOL if i >= 0 else 0.0
        # finding 8: seconds, not candles. A second without trades has no candle and keeps the last price, so each
        # candle's close holds until the next one (or the window's end); a gap over 30 s inside it is counted apart
        a, z = d["trigger"], b + 120
        inside = [x for x in s1 if a <= x[0] < z]
        above = gap = 0.0
        for k, x in enumerate(inside):
            nxt = inside[k + 1][0] if k + 1 < len(inside) else z
            gap = max(gap, nxt - x[0])
            if x[3] >= BUY_FRAC * GRAD_PRICE_SOL:
                above += min(nxt, z) - x[0]
        by.setdefault(d["decision"], []).append({"above": above, "rows": sum(x[3] >= BUY_FRAC * GRAD_PRICE_SOL
                                                                            for x in inside),
                                                 "gappy": gap > 30, "e": at(b - 0.001), "p15": at(b + 15)})
    for dec, rs in sorted(by.items(), key=lambda kv: -len(kv[1])):
        print(f"      {dec:<40} {len(rs):>4} coins: seconds at 85%+ from the trigger to the entry + 120 s, median "
              f"{st.median(r['above'] for r in rs):.0f} (candles at 85%+ {st.median(r['rows'] for r in rs):.0f}; "
              f"{sum(r['gappy'] for r in rs)} coins with a gap over 30 s); entry {st.median(r['e'] for r in rs):.3f}x, "
              f"15 s later {st.median(r['p15'] for r in rs):.3f}x; still at 85%+ 15 s later "
              f"{sum(r['p15'] >= BUY_FRAC for r in rs)}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--download", action="store_true")
    ap.add_argument("--rate", type=float, default=0.5)
    ap.add_argument("--sets", default="W,O")
    ap.add_argument("--f", action="store_true", help="F's decisions and the spike check (with --download: fetch)")
    args = ap.parse_args()
    if args.f:
        rows = f_rows()
        if args.download:
            asyncio.run(download_f(rows, args.rate))
        analyse_f(rows)
        return
    sets = {"W": w_coins, "O": o_coins}
    coins = {k: sets[k]() for k in args.sets.split(",")}
    if args.download:
        asyncio.run(download([c for k in coins for c in coins[k]], args.rate))
        return
    rng = random.Random(SEED)
    names = {"W": "W, the never-graduate watches (Oct 6-11)", "O": "O, the October graduates (Oct 4-7)"}
    for k, cs in coins.items():
        analyse_set(names[k], cs, rng)
    for k, cs in coins.items():
        rules_table(names[k], cs, rng)


if __name__ == "__main__":
    main()
