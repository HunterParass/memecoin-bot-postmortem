"""Is a BOOST coin pushed by its creator or a coordinated group, and does it matter for our trade? (Oct 6)

Earlier tape studies looked at the stretch from 75% to 85% (#198, #203), at farmer reputations (#180), at insider
selling after the buy (#179) and, in September, at trap signals on another strategy (trap_signals_study.py). This
one downloads each coin's WHOLE curve tape, from its creation to our fill, for the October BOOST rule's coins
(research/holdout_check.py rule_coins(): seen at 85%+ of the graduation price in the last 90 s, looked at again
15 s later, filled 7 s after that; graduates only), and asks who pushed it there. Markers, all known at the
decision (the look, 15 s after first sight of 85%; trades up to that second), shares of curve tokens are of the
793.1M tokens a pump.fun curve sells:

  creator_buy_sol    SOL the creator spent in the creation slot. The creator is the first buyer on the tape (the
                     dev buy rides in the creation transaction; checked on the funding sample by RPC)
  creator_hold_pct   the creator's net tokens at the decision (% of curve tokens)
  launch_pct         tokens bought by OTHER wallets in the creation slot or the 2 slots after it (% of curve tokens;
                     the launch bundle / snipers), and launch_wallets, how many
  launch_hold_pct    what the creator and those launch wallets still hold at the decision (%)
  sameslot_pct       share of the post-launch buy SOL (after the launch window, up to the decision) bought in slots
                     where 3+ different wallets bought (coordinated or busy)
  samesize_pct       share of that buy SOL in "repeated sizes": a buy of 0.05+ SOL whose amount (to 0.0001 SOL, not
                     a multiple of 0.05 SOL, i.e. not a UI preset) or token amount (to 1 token) was used by 3+
                     different wallets
  top1_pct           largest net holder at the decision (% of curve tokens); top10_pct the ten largest
  buyers             distinct wallets that bought up to the decision
  early_push_pct     share of the buy SOL after the first 30 s that came from wallets that had bought in the first
                     30 s (the launch crowd still pushing)
  climb_avg_buy      the bot's own small-buy skip (Ideas #203; 75% -> 85% stretch, memebot.strategy.boost)

Funding clusters (public RPC, a sample): for the 8 largest net holders at the decision, the funder is the source of
the latest incoming SOL transfer (system transfer of 0.05+ SOL, inner instructions included) before the coin's
creation, found with getSignaturesForAddress (paging back from the holder's first buy on the coin) and
getTransaction (up to 12 transactions a holder). A funder that sent 1,000+ transactions in the 2 hours before the
funding is a hub (an exchange or a bot's hot wallet) and links nothing. Holders are linked if they share a funder,
were funded by the creator, or funded one another; cluster_pct is the linked holders' tokens (% of curve tokens)
and cluster_n how many.

Outcomes (1 s candles, data/cliff*): the 300 s trade (sale / our fill), dump at graduation (price at g+60 under
0.7x the graduation price), jackpot (3x+ our fill at 300 s). Cuts are fixed on Oct 4-5 (data/cliff, a time-ordered
sample) and tested on Oct 5-6 (data/cliff_oct6) and Oct 6 (data/cliff_oct7): a marker counts only if it points
the same way on both later sets. The crowd's selling after the buy comes from data/wallets/ (another study's tapes
of Oct 5-6 rule coins, -120 s to +450 s around graduation), read only.

  python research/group_pump_study.py --download --out data/grouppump --rate 0.3        # tapes (resumes)
  python research/group_pump_study.py --funding --out data/grouppump --per-set 25       # funders (public RPC)
  python research/group_pump_study.py --out data/grouppump                              # the tables
"""

from __future__ import annotations

import argparse
import asyncio
import bisect
import json
import statistics as st
import sys
import time
from collections import defaultdict
from dataclasses import astuple
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from memebot.data.pumpfun import PumpSwapApi  # noqa: E402
from memebot.utils.http import ApiError  # noqa: E402

SETS = {"oct4-5": "data/cliff", "oct5-6": "data/cliff_oct6", "oct6": "data/cliff_oct7"}
TRAIN, TESTS = "oct4-5", ("oct5-6", "oct6")
TRAIN_SAMPLE = 100              # time-ordered sample of Oct 4-5's rule coins
LOOK_S, FILL_S = 15.0, 7.0
MAX_PAGES = 60                  # 6,000 trades; busier tapes are marked truncated (plus their launch minute)
CURVE_TOKENS = 793_100_000.0
LAUNCH_SLOTS = 2
EARLY_S = 30.0
DUMP_AT, DUMP_X = 60.0, 0.7
JACKPOT_X = 3.0
CLIFF, HELD = 0.3, 0.6
# trade rows saved: [slot, idx, wallet, is_buy, sol, tokens, tx, ts]
SLOT, IDX, WAL, BUY, SOL, TOK, TX, TS = range(8)


# ---------------------------------------------------------------- the rule's coins (as holdout_check.rule_coins)

def rule_coins(folder: Path) -> list[dict]:
    """Our rule's graduated coins with their candles, entry and outcomes, oldest graduation first."""
    out = []
    for f in folder.glob("*.json"):
        if f.name.endswith(".jsonl"):
            continue
        d = json.loads(f.read_text())
        cs = sorted({c[0]: c for c in d.get("candles") or []}.values())
        g = d.get("g")
        if not cs or not g or d.get("boost_mode") == "NONE" or g - d["created_ms"] / 1000 < 60:
            continue
        curve = [c for c in cs if c[0] < g]
        if not curve:
            continue
        gp = curve[-1][2]
        ts = [c[0] for c in cs]

        def at(t):
            i = bisect.bisect_right(ts, t) - 1
            return cs[i][2] if i >= 0 else None
        t85 = next((t for t, _, c in curve if t >= g - 90 and c >= 0.85 * gp), None)
        if t85 is None or g - t85 < LOOK_S + FILL_S:
            continue
        e = at(t85 + LOOK_S + FILL_S)
        if not e or not at(g + 300):
            continue
        cliff = None
        for t, low, c in cs:
            if t < g:
                continue
            if c / gp < CLIFF:
                cliff = t - g
                break
            if low / gp < HELD and c / gp < HELD:
                break
        out.append({"mint": d["mint"], "symbol": d.get("symbol", ""), "created_ms": d["created_ms"], "g": g,
                    "t85": t85, "look_t": t85 + LOOK_S, "fill_t": t85 + LOOK_S + FILL_S, "gp": gp, "entry": e,
                    "sale": at(g + 300) / e, "g60": (at(g + DUMP_AT) or gp) / gp, "cliff": cliff})
    return sorted(out, key=lambda r: r["g"])


def chosen(sets: dict[str, str] = SETS) -> dict[str, list[dict]]:
    """All rule coins of the two later sets and a time-ordered sample of Oct 4-5's."""
    out = {}
    for name, folder in sets.items():
        rows = rule_coins(Path(folder))
        if name == TRAIN and len(rows) > TRAIN_SAMPLE:
            rows = [rows[round(i * (len(rows) - 1) / (TRAIN_SAMPLE - 1))] for i in range(TRAIN_SAMPLE)]
        out[name] = rows
    return out


# ---------------------------------------------------------------- download

async def fetch(api: PumpSwapApi, mint: str, since: float, before: float, pages: int):
    for attempt in range(8):
        try:
            return await api.trades_detail(mint, since, before, pages)
        except ApiError as exc:
            if exc.status != 429 or attempt == 7:
                raise
            await asyncio.sleep(61)
    return [], False


async def download(out: Path, rate: float) -> None:
    out.mkdir(parents=True, exist_ok=True)
    picks = chosen()
    # the two test sets first, then the training sample, interleaved so a cut-short run still covers all three
    order, k = [], 0
    while any(k < len(v) for v in picks.values()):
        for name in ("oct6", "oct5-6", "oct4-5"):
            if k < len(picks[name]):
                order.append((name, picks[name][k]))
        k += 1
    todo = [(n, c) for n, c in order if not (out / f"{c['mint']}.json").exists()]
    print(f"{len(order)} coins ({', '.join(f'{n} {len(v)}' for n, v in picks.items())}), {len(todo)} to fetch",
          flush=True)
    api = PumpSwapApi(rate_per_s=rate)
    api.max_retry_wait_s, api.max_retries = 90.0, 8     # wait as long as pump.fun asks (Retry-After)
    n = 0
    try:
        for name, c in todo:
            created = c["created_ms"] / 1000
            try:
                trades, complete = await fetch(api, c["mint"], created - 2, c["fill_t"] + 1, MAX_PAGES)
                launch = None
                if not complete:      # the launch is what the markers need most: fetch its first minute too
                    launch, _ = await fetch(api, c["mint"], created - 2, created + 60, 3)
            except Exception as exc:
                print(f"{c['mint'][:6]}: {exc}", flush=True)
                continue
            rows = [list(astuple(t)) for t in trades]
            (out / f"{c['mint']}.json").write_text(json.dumps({
                "set": name, **{k: c[k] for k in ("mint", "symbol", "created_ms", "g", "t85", "look_t", "fill_t")},
                "complete": complete, "truncated": not complete, "trades": rows,
                "launch": [list(astuple(t)) for t in launch] if launch is not None else None}))
            n += 1
            print(f"{n}/{len(todo)} {name} {c['mint'][:6]}: {len(rows)} trades"
                  + ("" if complete else " TRUNCATED"), flush=True)
    finally:
        await api.close()


