"""The day after graduation: the ONE registered test on the journal's graduates table (research/GRADUATES_PREREG.md,
Ideas #346), written out in full on Oct 26, before any day of its window, from research/day_after_study.py's
exploratory run on Oct 2-16.

The journal's `graduates` table (memebot/strategy/followup.py) keeps every graduation the stream reports and, 24 h
later, its price path in multiples of the graduation price (x5m, x30m, x1h, x6h, x24h, max_x, max_at_min, min_x,
last_min, minutes, c15). The shadow book keeps every coin the BOOST rule picked. The test joins the two by mint.

H1  PARK THE GIVE-UPS. The bot sells a rule buy that hasn't graduated 2 h after the buy (the time stop) on the curve,
    mostly near the curve's floor. Some of those coins graduate later, and a graduate gets the buyback. Would keeping
    the tokens for 24 h (the slot freed at the time stop as now) beat that sale?

EVERY CHOICE, fixed now (the prereg has the why, the effect size and the power):
- DATA: the home PC's journal (config's storage.db_path, or --db), copied first (a consistent sqlite backup); the
  curve's price 24 h after each kept non-graduate's buy, read on-chain through config's api.rpc_url (or --rpc; the
  address is never printed).
- WINDOW: rule buys from START (2026-10-28 00:00 UTC, the first UTC midnight after the registration), and from the
  graduates table's first row (a buy before the update that added the table can't have its late graduation in it).
  A buy counts once the journal's newest graduation is 2 days + SETTLE_S after it (by then a late graduation's
  follow-up is due), and only if the scanner's "up" records cover at least MIN_COVER of its 24 h (a graduation the
  stream never reported would read as none); the others are left out and counted.
- GIVE-UP: a rule buy (boost.bot_would_buy, strict) the shadow book sold on the curve (no graduation by its sale).
- LATE GRADUATE: a give-up with a row in `graduates` (the same mint) graduating after the buy and at most 24 h after it.
- PER GIVE-UP, in stakes, at the audited costs (SideCosts.realistic, as research/slot_test.py):
    sell  the book's result under the bot's exits (the time-stop sale): 1 + result / 100
    keep  a late graduate: sold at x5m (5 min after graduation, in the buyback) on PumpSwap
          any other give-up: sold on the curve at its price 24 h after the buy (curve_reader: the curve's last
          successful transaction before then)
          valued at the curve's floor (FLOOR_X, the lowest a bonding curve can go, so never above the truth): a late
          graduate whose follow-up was given up, a kept coin whose curve can't be read, and one whose curve had sold
          out by 24 h without a row in the table (a graduation the stream missed)
    d     keep - sell
- THE NUMBER: G = the mean d over the give-ups, in stakes a give-up; its 95% interval resampling the buys' UTC days
  (DRAWS, SEED).
- N: H1_N give-ups. INSUFFICIENT also when over MAX_MISSING of the late graduates have no follow-up (waiting or given
  up), or over MAX_MISSING of the kept non-graduates have no curve price (unread or sold out unseen).
- VERDICT:
    INSUFFICIENT  run it again later; nothing changes.
    PARK          G's interval above 0: build the parked give-up as a shadow line (at the time stop sell nothing, free
                  the slot, sell into the buyback if it graduates within 24 h of the buy, else on the curve at 24 h);
                  paper after the shadow line's own check, live after paper.
    SELL          G at or below 0: the time-stop sale stays; parking is dropped.
    INCONCLUSIVE  G above 0, its interval reaching 0: the time-stop sale stays; nothing built.
- READ ONCE: the first run that isn't INSUFFICIENT is the verdict, written to graduates_test_verdict.json next to the
  journal (research/registry.py); a later run prints it first and its own numbers only as "after the verdict".
- Reported only, never decided, and printed only with the verdict (amended Oct 26 by the thirteenth review, before
  any of the window's data existed): G with every kept non-graduate at the floor (the bound the journal alone
  gives), the late graduates' share and value, and the owner's descriptive questions on the window's graduations
  (dead by 6 h and by 23 h; the rule's graduates against the others that held the buyback at 1 h, 6 h and 24 h).
  AMENDED OCT 26 too, before the window opened (registered-test audit, research/TEST_CALENDAR_OCT26.md bug 4): until
  N give-ups a run prints only how many there are and how many were left out, not how many graduated late.

  python research/graduates_test.py                 # on the home PC (reads config.yaml's journal and RPC)
  python research/graduates_test.py --db copy.db    # a copied journal
"""

from __future__ import annotations

import argparse
import json
import random
import shutil
import sqlite3
import statistics as st
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import registry  # noqa: E402

from memebot.constants import PUMP_INITIAL_VIRTUAL_SOL, PUMP_INITIAL_VIRTUAL_TOKENS  # noqa: E402
from memebot.strategy.boost import GRAD_PRICE_SOL  # noqa: E402

START = datetime(2026, 10, 28, tzinfo=timezone.utc).timestamp()
DAY = 86400.0
SETTLE_S = 2 * 3600.0          # a follow-up is read 24 h + 10 min after its graduation, retried hourly
MIN_COVER = 0.9
MAX_MISSING = 0.1
DRAWS = 5000
SEED = 346
FLOOR_X = PUMP_INITIAL_VIRTUAL_SOL / PUMP_INITIAL_VIRTUAL_TOKENS / GRAD_PRICE_SOL   # 0.068
H1_N = 400
VERDICT_FILE = "graduates_test_verdict.json"
TEST = "graduates_h1"


def day_of(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")


def merge(spans: list[tuple[float, float]]) -> list[tuple[float, float]]:
    out: list[list[float]] = []
    for a, b in sorted(spans):
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [(a, b) for a, b in out]


def cover(spans: list[tuple[float, float]], a: float, b: float) -> float:
    """The share of [a, b] inside the (merged) spans."""
    if b <= a:
        return 0.0
    return sum(max(0.0, min(z, b) - max(x, a)) for x, z in spans) / (b - a)


def ci_days(by_day: dict[str, list[float]], draws: int | None = None, seed: int = SEED) -> tuple[float, float]:
    """The 95% interval of the pooled mean, the days resampled with replacement."""
    draws = draws or DRAWS
    rnd = random.Random(seed)
    names = sorted(by_day)
    ms = []
    for _ in range(draws):
        xs = [x for _ in names for x in by_day[names[rnd.randrange(len(names))]]]
        ms.append(st.mean(xs) if xs else 0.0)
    ms.sort()
    return ms[int(0.025 * draws)], ms[int(0.975 * draws) - 1]


def first_kept(grads: dict[str, dict]) -> float:
    """The window's start: START, or the graduates table's first row if later (the update that added it)."""
    return max(START, min((g["ts"] for g in grads.values()), default=float("inf")))


# ------------------------------------------------------------------------------------------------ H1

def give_ups(trades: list, grads: dict[str, dict], spans: list, newest: float, real, c0,
             curve_at=None) -> tuple[list, int, int]:
    """(the window's give-ups as dicts, late graduates still waiting for their follow-up, left out for coverage).
    `trades`: the shadow book's trades (each closed one with .result, the book's result under the bot's exits);
    `grads`: mint -> {"ts", "done", "after24" or None}; `real`, `c0`: the audited and the book's SideCosts;
    `curve_at(mint, ts)`: the curve's price at `ts` as ("x", multiple of the graduation price), ("complete", None)
    when the curve had sold out by then, or (None, None) when it couldn't be read (curve_reader: on-chain)."""
    from memebot.strategy.boost import bot_would_buy

    rows, pending, uncovered = [], 0, 0
    cst = real if real is not None else c0
    first = first_kept(grads)
    for t in trades:
        buy = t.entry_ts or t.ts
        if t.no_entry or not t.closed or not t.exit_ts or buy < first or not bot_would_buy(t, strict=True):
            continue
        if t.graduated_at is not None and t.graduated_at <= t.exit_ts:
            continue                                   # graduated while held: not a give-up
        if newest < buy + 2 * DAY + SETTLE_S:
            continue                                   # a late graduate's follow-up isn't due yet: not counted yet
        if cover(spans, buy, buy + DAY) < MIN_COVER:
            uncovered += 1
            continue
        entry = t.entry_price or t.price_sol
        g = grads.get(t.mint)
        late = g is not None and buy < g["ts"] <= buy + DAY
        a = g.get("after24") if late else None
        if late and not g.get("done"):
            pending += 1
            continue
        ret = real.renet(c0, t.result, False) if real is not None and c0 is not None else t.result
        sell = 1 + ret / 100
        on_curve = (1 - cst.buy_pct / 100) * (1 - cst.sell_curve_pct / 100)
        floor = FLOOR_X * GRAD_PRICE_SOL / entry * on_curve - cst.fixed_pct / 100
        how = "late"
        if late and a and a.get("x5m"):
            keep = a["x5m"] * GRAD_PRICE_SOL / entry * (1 - cst.buy_pct / 100) * (1 - cst.sell_amm_pct / 100) \
                - cst.fixed_pct / 100
        elif late:
            keep, how = floor, "follow-up failed"
        else:
            kind, x = curve_at(t.mint, buy + DAY) if curve_at is not None else (None, None)
            if kind == "x":
                keep, how = x * GRAD_PRICE_SOL / entry * on_curve - cst.fixed_pct / 100, "curve at 24 h"
            else:
                keep, how = floor, ("graduation missed" if kind == "complete" else "curve unread")
        rows.append({"mint": t.mint, "day": day_of(buy), "late": late, "how": how, "sell": sell, "keep": keep,
                     "floor": floor, "d": keep - sell, "d_floor": (keep if how == "late" else floor) - sell})
    return rows, pending, uncovered


def h1(rows: list[dict], pending: int, uncovered: int) -> tuple[str, list[str]]:
    how = {k: sum(r["how"] == k for r in rows) for k in ("late", "follow-up failed", "curve at 24 h",
                                                         "graduation missed", "curve unread")}
    n_late = how["late"] + how["follow-up failed"] + pending
    n_kept = how["curve at 24 h"] + how["graduation missed"] + how["curve unread"]
    if len(rows) < H1_N:   # counts only until N (AMENDED OCT 26): the late share is H1's driver
        return "INSUFFICIENT", [f"  H1 park the give-ups: {len(rows)} give-ups so far ({uncovered} left out: the "
                                f"scanner up under {MIN_COVER:.0%} of their 24 h); {H1_N} needed: run it again later"]
    lines = [f"  H1 park the give-ups: {len(rows)} give-ups ({uncovered} left out: the scanner up under "
             f"{MIN_COVER:.0%} of their 24 h); {n_late} graduated within 24 h ({how['follow-up failed']} without a "
             f"follow-up, {pending} waiting for it); the others' curve at 24 h read on {how['curve at 24 h']}, sold "
             f"out without a graduation in the table on {how['graduation missed']}, unread on {how['curve unread']}"]
    if n_late and (pending + how["follow-up failed"]) / n_late > MAX_MISSING:
        return "INSUFFICIENT", lines + [f"  {pending + how['follow-up failed']} of the {n_late} late graduates have no "
                                        f"follow-up: run it again later (or mend the follow-up reads: memebot doctor)"]
    if n_kept and (how["curve unread"] + how["graduation missed"]) / n_kept > MAX_MISSING:
        return "INSUFFICIENT", lines + [f"  {how['curve unread'] + how['graduation missed']} of the {n_kept} kept "
                                        f"non-graduates have no curve price at 24 h: run it again (the RPC node: "
                                        f"memebot net-check)"]
    by_day: dict[str, list[float]] = {}
    for r in rows:
        by_day.setdefault(r["day"], []).append(r["d"])
    g = st.mean(r["d"] for r in rows)
    lo, hi = ci_days(by_day)
    late = [r for r in rows if r["how"] == "late"]
    lines += [f"  late graduates within 24 h: {len(late)} ({len(late) / len(rows):.1%}); sold at g+5 min they made "
              f"{st.mean(r['keep'] for r in late) if late else 0:.2f} stakes on average against "
              f"{st.mean(r['sell'] for r in late) if late else 0:.2f} at the time stop",
              f"  G, keep minus sell: {g:+.3f} stakes a give-up [{lo:+.3f}, {hi:+.3f}] (95%, {len(by_day)} days "
              f"resampled); reported only: with every kept non-graduate at the floor "
              f"{st.mean(r['d_floor'] for r in rows):+.3f}"]
    if lo > 0:
        verdict = "PARK: build the parked give-up as a shadow line (no time-stop sale, the slot freed, 24 h)"
    elif g <= 0:
        verdict = "SELL: the time stop stays"
    else:
        verdict = "INCONCLUSIVE: the time stop stays; nothing built"
    return verdict, lines


def curve_reader(rpc_url: str, pages: int = 6, gap_s: float = 0.25):
    """curve_at(mint, ts) for give_ups, from the chain: the curve's last successful transaction before `ts` and its
    token account's balance after it (the account holds the 793.1M sellable tokens and the 206.9M kept for the pool,
    so virtual tokens = balance + 73M; price = k / virtual tokens^2; under 207M left: the curve had sold out). The RPC
    address is never printed (it can hold an API key)."""
    import httpx

    from memebot.constants import PUMP_CURVE_K
    from memebot.data.pool_price import bonding_curve_address

    client = httpx.Client(timeout=40)
    last = [0.0]

    def call(method, params):
        for k in range(8):
            wait = last[0] + gap_s - time.time()
            if wait > 0:
                time.sleep(wait)
            last[0] = time.time()
            try:
                r = client.post(rpc_url, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
                if r.status_code == 429 or r.status_code >= 500:
                    time.sleep(2 + 3 * k)
                    continue
                j = r.json()
            except (httpx.HTTPError, ValueError):
                time.sleep(2 + 3 * k)
                continue
            if "error" in j:
                time.sleep(2 + 3 * k)
                continue
            return j.get("result")
        return None

    def curve_at(mint: str, ts: float):
        curve = bonding_curve_address(mint)
        sigs, cursor = [], None
        for _ in range(pages):
            page = call("getSignaturesForAddress", [curve, {"limit": 1000, **({"before": cursor} if cursor else {})}])
            if not page:
                break
            sigs += page
            cursor = page[-1]["signature"]
            if page[-1].get("blockTime") is not None and page[-1]["blockTime"] < ts:
                break
        for s in [s for s in sigs if s.get("err") is None and s.get("blockTime") and s["blockTime"] < ts][:5]:
            tx = call("getTransaction", [s["signature"], {"encoding": "json", "commitment": "confirmed",
                                                          "maxSupportedTransactionVersion": 1}])
            for b in ((tx or {}).get("meta") or {}).get("postTokenBalances") or []:
                if b.get("owner") == curve and b.get("mint") == mint:
                    left = float(b["uiTokenAmount"]["uiAmount"] or 0.0)
                    if left < 207_000_000:
                        return "complete", None
                    return "x", PUMP_CURVE_K / (left + 73_000_000) ** 2 / GRAD_PRICE_SOL
        return None, None

    return curve_at


READER = curve_reader            # tests put a made-up chain here


# ------------------------------------------------------------------------------------------------ reported only

def described(trades: list, grads: dict[str, dict], newest: float) -> list[str]:
    """The owner's descriptive questions on the window's graduations with a follow-up (never decided on)."""
    from memebot.strategy.boost import bot_would_buy

    first = first_kept(grads)
    due = {m: g["after24"] for m, g in grads.items() if g["ts"] >= first and newest >= g["ts"] + DAY + SETTLE_S
           and g.get("after24") and g["after24"].get("last_min") is not None}
    if not due:
        return ["  reported only: no graduation of the window has its follow-up yet"]
    ours = {t.mint for t in trades if not t.no_entry and t.graduated_at is not None and t.exit_ts
            and t.graduated_at <= t.exit_ts and bot_would_buy(t, strict=True)} & set(due)
    held = [a for m, a in due.items() if m not in ours and (a.get("x5m") or 0) >= 0.3]

    def line(name, xs):
        if not xs:
            return f"    {name}: none"
        up = [sum((a.get(k) or 0) >= 1 for a in xs) / len(xs) for k in ("x1h", "x6h", "x24h")]
        return (f"    {name}: {len(xs)}; at 1x+ at 1 h / 6 h / 24 h {up[0]:.1%} / {up[1]:.1%} / {up[2]:.1%}; no trade "
                f"after 6 h {sum(a['last_min'] < 360 for a in xs) / len(xs):.1%}, after 23 h "
                f"{sum(a['last_min'] < 1380 for a in xs) / len(xs):.1%}")
    return ["  reported only (the window's graduations with a follow-up):",
            line("every graduation", list(due.values())),
            line("  dumped by 5 min (x5m under 0.05: Mayhem coins and one-buy dumps)",
                 [a for a in due.values() if (a.get("x5m") or 0) < 0.05]),
            line("the rule's graduates", [due[m] for m in ours]),
            line("the other graduates that held the buyback (x5m 0.3+)", held)]


# ------------------------------------------------------------------------------------------------ reading

def graduates_of(store) -> tuple[dict[str, dict], float]:
    """(mint -> {"ts", "done", "after24" or None}, the newest graduation's time) from the journal's graduates table.
    done: the follow-up was read or given up (followup.py: 6 tries an hour apart)."""
    out, newest = {}, 0.0
    for r in store.query("SELECT mint, ts, done, data FROM graduates", ()):
        try:
            d = json.loads(r["data"])
        except (TypeError, ValueError):
            d = {}
        a = d.get("after24") if isinstance(d, dict) else None
        out[r["mint"]] = {"ts": float(r["ts"]), "done": bool(r["done"]), "after24": a if isinstance(a, dict) else None}
        newest = max(newest, float(r["ts"]))
    return out, newest


def up_spans(store) -> list[tuple[float, float]]:
    """The scanner's "up" records as merged (from, to) spans."""
    spans = []
    for r in store.query("SELECT data FROM events WHERE kind = 'opp' AND message = 'up'", ()):
        try:
            d = json.loads(r["data"])
            spans.append((float(d["from"]), float(d["to"])))
        except (TypeError, ValueError, KeyError):
            continue
    return merge(spans)


def load(db: str, config: str | None) -> dict:
    """Everything the test reads, from a consistent copy of the journal."""
    from memebot.cli import boost_book
    from memebot.config import load_config
    from memebot.portfolio.store import Store

    cfg = load_config(config or str(ROOT / "config.yaml"))
    tmp = Path(tempfile.mkdtemp()) / "journal.db"
    src = sqlite3.connect(Path(db).resolve().as_uri() + "?mode=ro", uri=True)
    dst = sqlite3.connect(str(tmp))
    src.backup(dst)
    src.close()
    dst.close()
    try:
        store = Store(str(tmp))
        book = boost_book(cfg, store, api=None)
        book.trades = book.all_trades()
        book.policy_once(time.time(), max_n=10**6, persist=False)
        for t in book.trades:
            if t.closed:
                t.result = book.result(t)
        grads, newest = graduates_of(store)
        out = {"trades": book.trades, "grads": grads, "newest": newest, "spans": up_spans(store),
               "real": book.realistic_costs, "c0": book.costs, "rpc_url": cfg.api.rpc_url}
        store.conn.close()
    finally:
        shutil.rmtree(tmp.parent, ignore_errors=True)
    return out


def run_test(d: dict, curve_at=None) -> tuple[str, list[str]]:
    rows, pending, uncovered = give_ups(d["trades"], d["grads"], d["spans"], d["newest"], d["real"], d["c0"],
                                        curve_at)
    verdict, lines = h1(rows, pending, uncovered)
    if verdict.startswith("INSUFFICIENT"):
        # the rule's own graduates' holding shares are results inside other tests' windows (the slot and buy-level
        # tests): printed with this test's verdict, not on every run before it (the thirteenth review, Oct 26)
        return verdict, lines + ["  reported only: printed with the verdict"]
    return verdict, lines + described(d["trades"], d["grads"], d["newest"])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", help="the journal (default: config's storage.db_path)")
    ap.add_argument("--config", help="config.yaml (default: the repo's)")
    ap.add_argument("--rpc", help="a Solana RPC address for the curve reads (default: config's api.rpc_url)")
    a = ap.parse_args(argv)
    db = a.db
    if not db:
        from memebot.config import load_config
        try:
            db = load_config(str(registry.config_file(a.config, ROOT / "config.yaml"))).storage.db_path
        except registry.RegistryError as exc:
            print(f"NOT READ: {exc}")
            return 1
    if not Path(db).exists():
        print(f"no journal at {db}")
        return 1
    record = Path(db).resolve().parent / VERDICT_FILE
    try:
        with registry.lock(record):
            return _read(a, db, record)
    except registry.RegistryError as exc:
        print(f"NOT READ: {exc}")
        return 1


def _read(a, db: str, record: Path) -> int:
    first = registry.first(record, TEST)
    if first:
        print(f"THE VERDICT (first decisive run, {first['run_utc']}, {first['window']}): {first['verdict']}")
        print("The numbers below are after the verdict: reported only.\n")
    d = load(db, a.config)
    if d["newest"]:
        print(f"graduations kept: {len(d['grads'])}, the newest "
              f"{datetime.fromtimestamp(d['newest'], tz=timezone.utc):%Y-%m-%d %H:%M} UTC; the window from "
              f"{day_of(first_kept(d['grads']))}")
    else:
        print("no graduation kept yet (the update that adds the graduates table isn't running)")
    verdict, lines = run_test(d, READER(a.rpc or d["rpc_url"]))
    print("\n".join(lines))
    print(f"  VERDICT: {verdict}" + (" (after the verdict: not a decision)" if first else ""))
    if not first and not verdict.startswith("INSUFFICIENT"):
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
        registry.save(record, TEST, {"verdict": verdict, "window": f"buys from {day_of(first_kept(d['grads']))}",
                                     "run_utc": now})
        print(f"  written to {record}: later runs repeat it")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
