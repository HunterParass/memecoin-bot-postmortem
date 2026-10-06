"""Is a BOOST coin pushed by its creator or a coordinated group, and does it matter for our trade? (Oct 6)

Earlier tape studies looked at the stretch from 75% to 85% (#198, #203), at farmer reputations (#180), at insider
selling after the buy (#179) and, in September, at trap signals on another strategy (trap_signals_study.py). This
one downloads each coin's WHOLE curve tape, from its creation to our fill, and asks who pushed it there. Tapes were
fetched for the old replay's coins (research/holdout_check.py rule_coins(): all of Oct 6 and Oct 5-6, a time-ordered
100 of Oct 4-5, interleaved; the download stopped at 119 of 291, the earlier part of each day). The analysis uses
the bot's corrected rule instead (research/longwin_study.py run(), V4: 85% of the NOMINAL graduation price, the
+15 s look must be at 85-97% else again every 60 s, the trigger's filters; fill 7 s after the look; graduates
only): coins it doesn't buy drop out, and tapes that ended before its decision were extended (--extend). Markers,
all known at the decision (the look that buys; trades up to that second), shares of curve tokens are of the
793.1M tokens a pump.fun curve sells:

  creator_buy_sol    SOL the creator spent in the creation slot. The creator is the first buyer on the tape (the
                     dev buy rides in the creation transaction; checked on the funding sample by RPC)
  creator_hold_pct   the creator's net tokens at the decision (% of curve tokens)
  launch_pct         tokens bought by OTHER wallets in the creation slot or the 2 slots after it (% of curve tokens;
                     the launch bundle / snipers), and launch_wallets, how many
  launch_hold_pct    what the creator and those launch wallets still hold at the decision (%)
  sameslot_pct       share of the post-launch buy SOL (after the launch window, up to the decision) bought in slots
                     where 3+ different wallets bought (coordinated or busy)
  samesize_pct       share of that buy SOL in "repeated sizes": a buy of 0.05+ SOL whose amount (to 0.000001 SOL,
                     and not a size seen on 5%+ of all coins, i.e. not a front-end preset) or token amount (to 1
                     token) was used by 3+ different wallets
  top1_pct           largest net holder at the decision (% of curve tokens); top10_pct the ten largest
  buyers             distinct wallets that bought up to the decision
  early_push_pct     share of the buy SOL after the first 30 s that came from wallets that had bought in the first
                     30 s (the launch crowd still pushing)
  early_hold_pct     what the wallets that bought in the first 30 s hold at the decision (% of curve tokens); with
                     top1_pct also tested at Ideas #172's own cuts (8% / 52%), fixed in September
  transfer_pct       tokens sold on the curve by wallets beyond what they bought there (% of curve tokens): bags moved
                     between wallets off the tape, then sold
  climb_avg_buy      the bot's own small-buy skip (Ideas #203; 75% -> 85% stretch as the bot reads it: the last 300
                     trades before its first sight, skipped under 0.3 SOL only if that shows the climb's start)

Funding clusters (public RPC, 20 coins a set, evenly spaced in time): for the creator, the 8 largest net holders at
the decision and the 4 largest launch-window buyers, the funder is the source of the latest incoming SOL transfer
(system transfer of 0.05+ SOL, inner instructions included) before the coin's creation, found with
getSignaturesForAddress (paging back from the wallet's first buy on the coin, or the creation transaction) and
getTransaction (up to 4 transactions a wallet; a busier wallet stays "busy", unknown). A funder that sent 1,000+
transactions in the 2 hours before the funding is a hub (an exchange or a hot wallet) and links nothing. Wallets
are linked if they share a funder, one funded another, or were funded within 60 s of each other (bundler tools
fund each wallet through its own fresh hop wallet: different funders, same minute); cluster_pct is the linked
top holders' tokens (% of curve tokens), cluster_n how many; launch_linked counts launch buyers linked to the
creator (the creator's own bundle). The same pass checks that the first trade's transaction created the coin and
was paid for by the first buyer.

Outcomes (data/longwin's 1 s candles): the 300 s trade (sale / our fill, before costs), dump at graduation (price
at g+60 under 0.7x the nominal graduation price), jackpot (3x+ our fill at 300 s). Cuts are fixed on Oct 4-5
(data/cliff's coins) as its median and tested on Oct 5-6 (data/cliff_oct6) and Oct 6 (data/cliff_oct7): a marker
counts only if it points the same way on both later sets; the tally is set against 500 within-set shuffles of the
outcomes. The crowd's selling after the buy comes from data/wallets/ (another study's tapes of Oct 5-6 rule coins,
-120 s to +450 s around graduation, read only), timed against the buyback agent's last buy (the cliff follows it).

Result (Oct 6; 71 corrected-rule graduates measured, 26 / 25 / 20; funders on 21): no marker separates the trades
reliably. Splitting 12 markers at Oct 4-5's medians, 4 point the same way on both later sets for the mean and 4
for the median, against ~2 with shuffled outcomes (as many or more 11% of the time). Repeated identical buy sizes
and the launch crowd still pushing went with worse trades in all three sets, but that is about what luck gives
with 12 markers; #172's leads (top wallet 8%+, first-30 s wallets 52%+) were mixed. Group control is the norm, not
a type: 94% of coins have 2+ other wallets buying with the creator's launch (9 a coin, 41% of the curve's tokens),
the creator has sold some on 66% and holds ~0 at our buy, the top 10 hold ~31%; 6 of 21 traced coins have 3-11 top
holders funded within the same minute 4-40 min before creation (distinct hop funders), but most top holders are
busy bot wallets whose funding isn't reachable on the public RPC. The groups sell into the buyback, like us: the
launch crowd sold 65% of its bag 0-300 s after graduation, 10% before, 12% after the buyback's end; the cliff's
sellers are mostly small holders and wallets that bought after our buy. Nothing to build.

  python research/group_pump_study.py --download --out data/grouppump --rate 0.3        # tapes (resumes)
  python research/group_pump_study.py --extend --out data/grouppump --rate 0.3          # to the corrected fills
  python research/group_pump_study.py --funding --out data/grouppump --per-set 20       # funders (public RPC)
  python research/group_pump_study.py --out data/grouppump                              # the tables
"""

from __future__ import annotations

import argparse
import asyncio
import bisect
import json
import statistics as st
import sys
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
CLIMB_TRADES = 300              # the bot's climb read: up to 3 pages of trades before its first sight
MIN_TRAIN = 12                  # training coins a marker needs for a cut
LATE_S = 90.0                   # a "late buyer" first bought within this many seconds before our decision
DUMP_AT, DUMP_X = 60.0, 0.7
JACKPOT_X = 3.0
CLIFF, HELD = 0.3, 0.6
AGENT_SOL = 17.58               # pump.fun's buyback agent buys this much in ~30 buys after graduation
TAPE_OK = (0.85, 1.05)          # net curve tokens sold at first sight of 85% (expected ~0.97)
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




# ---------------------------------------------------------------- the bot's rule, corrected (coordinator, Oct 6)

SET_NAME = {"cliff": "oct4-5", "cliff_oct6": "oct5-6", "cliff_oct7": "oct6"}


def corrected(longwin: str = "data/longwin") -> dict[str, dict]:
    """The bot's full buy rule (research/longwin_study.py run(), V4: 85% of the NOMINAL graduation price, the
    +15 s look must be at 85-97% else again every 60 s, the trigger's filters, fill 7 s after the look, sale at
    g+300) on 30-minute 1-second candles. mint -> its trade; coins the rule doesn't buy are absent."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import longwin_study as lw
    from memebot.strategy.boost import GRAD_PRICE_SOL
    _, old = lw.selection(list(lw.SETS))
    out = {}
    for c in lw.load(Path(longwin), old):
        r = lw.run(c, den="nominal")
        if not r["trade"]:
            continue
        p60 = c.at(c.g + DUMP_AT)
        out[c.mint] = {"mint": c.mint, "set": SET_NAME[c.set], "g": c.g, "created_ms": c.created * 1000,
                       "first_t": r["first_t"], "dec_t": r["fill_t"] - FILL_S, "fill_t": r["fill_t"],
                       "sale": r["ret"], "g60": p60 / GRAD_PRICE_SOL if p60 else 1.0, "entry_nom": r["entry_nom"]}
    return out


def tape_end(d: dict) -> float:
    """The tape holds every trade up to this second."""
    return d.get("tape_end", d["fill_t"])


async def extend(out: Path, rate: float) -> None:
    """Tapes end at the old replay's fill; where the corrected rule decides later, fetch the trades in between."""
    rule = corrected()
    api = PumpSwapApi(rate_per_s=rate)
    api.max_retry_wait_s, api.max_retries = 90.0, 8
    try:
        for f in sorted(out.glob("*.json")):
            d = json.loads(f.read_text())
            c = rule.get(d.get("mint", ""))
            if "trades" not in d or not c or not d["complete"] or c["fill_t"] <= tape_end(d):
                continue
            new, complete = await fetch(api, d["mint"], tape_end(d) + 1, c["fill_t"] + 1, 10)
            have = {(t[SLOT], t[IDX]) for t in d["trades"]}
            rows = d["trades"] + [list(astuple(t)) for t in new if (t.slot, t.idx) not in have]
            d["trades"] = sorted(rows, key=lambda t: (t[SLOT], t[IDX]))
            if complete:
                d["tape_end"] = c["fill_t"]
            f.write_text(json.dumps(d))
            print(f"{d['mint'][:6]}: +{len(new)} trades to the corrected fill" + ("" if complete else " (cut short)"),
                  flush=True)
    finally:
        await api.close()


# ---------------------------------------------------------------- markers from the tape

def load_tapes(out: Path) -> dict[str, dict]:
    tapes = {}
    for f in out.glob("*.json"):
        d = json.loads(f.read_text())
        if "trades" in d:
            tapes[d["mint"]] = d
    return tapes


def presets(tapes: dict[str, dict], share: float = 0.05) -> set[float]:
    """Buy sizes (to 0.000001 SOL) seen on 5%+ of the coins: front-end presets after fees (0.098765...),
    not coordination."""
    seen: dict[float, int] = defaultdict(int)
    for d in tapes.values():
        for x in {round(t[SOL], 6) for t in d["trades"] if t[BUY] and t[SOL] >= 0.05}:
            seen[x] += 1
    return {x for x, n in seen.items() if n >= max(3, share * len(tapes))}


def net_at(trades: list, t_s: float) -> dict[str, float]:
    """Each wallet's net curve tokens up to t_s; dust under one token (rounding left by a full sale) is zero."""
    net: dict[str, float] = defaultdict(float)
    for t in trades:
        if t[TS] <= t_s:
            net[t[WAL]] += t[TOK] if t[BUY] else -t[TOK]
    return defaultdict(float, {w: (v if abs(v) >= 1.0 else 0.0) for w, v in net.items()})


def markers(d: dict, preset: set[float]) -> dict | None:
    """The markers of the module docstring, from the trades up to the decision (the look). Holdings and the
    post-launch markers need the whole tape: None on a truncated one."""
    from memebot.strategy.boost import climb_features
    tr, look, created = d["trades"], d["look_t"], d["created_ms"] / 1000
    src = tr if d["complete"] else (d.get("launch") or [])
    if not src:
        return None
    s0, first = src[0][SLOT], src[0]
    creator = first[WAL] if first[BUY] else ""
    win = [t for t in src if t[SLOT] <= s0 + LAUNCH_SLOTS]
    others = [t for t in win if t[BUY] and t[WAL] != creator]
    launch_set = {t[WAL] for t in others}
    m = {"creator": creator, "creation_tx": first[TX], "launch_s0": s0,
         "creator_buy_sol": sum(t[SOL] for t in win if t[WAL] == creator and t[BUY] and t[SLOT] == s0),
         "launch_pct": 100 * sum(t[TOK] for t in others) / CURVE_TOKENS, "launch_wallets": len(launch_set),
         "launch_set": sorted(launch_set)}
    # as the bot reads it (BoostShadow.climb_at_buy): the last 100-300 trades before its first sight of 85%; it
    # skips only if that shows where the climb began (climb_seen)
    cf = climb_features([[t[TS], t[WAL], t[BUY], t[SOL], t[TOK]] for t in tr if t[TS] <= d["t85"]][-CLIMB_TRADES:])
    m["climb_avg_buy"] = cf.get("climb_avg_buy") if cf.get("climb_seen") else None
    if not d["complete"]:
        return m
    # at 85% of the graduation price ~97% of the curve's tokens are sold: a tape far off that has gaps
    sold = sum(t[TOK] if t[BUY] else -t[TOK] for t in tr if t[TS] <= d["t85"]) / CURVE_TOKENS
    m["tape_ok"] = TAPE_OK[0] <= sold <= TAPE_OK[1]
    upto = [t for t in tr if t[TS] <= look]
    net = net_at(upto, look)
    pos = sorted(((v, w) for w, v in net.items() if v > 0), reverse=True)
    early = {t[WAL] for t in upto if t[BUY] and t[TS] <= created + EARLY_S}
    post = [t for t in upto if t[BUY] and t[SLOT] > s0 + LAUNCH_SLOTS]
    tot = sum(t[SOL] for t in post) or 1e-9
    by_slot: dict[int, set] = defaultdict(set)
    sz: dict[float, set] = defaultdict(set)
    tk: dict[int, set] = defaultdict(set)
    for t in post:
        by_slot[t[SLOT]].add(t[WAL])
        if t[SOL] >= 0.05:
            sz[round(t[SOL], 6)].add(t[WAL])
            tk[round(t[TOK])].add(t[WAL])

    def repeated(t) -> bool:
        return t[SOL] >= 0.05 and ((round(t[SOL], 6) not in preset and len(sz[round(t[SOL], 6)]) >= 3)
                                   or len(tk[round(t[TOK])]) >= 3)
    later = [t for t in upto if t[BUY] and t[TS] > created + EARLY_S]
    m.update({
        "top1_pct": 100 * pos[0][0] / CURVE_TOKENS if pos else 0.0,
        "top10_pct": 100 * sum(v for v, _ in pos[:10]) / CURVE_TOKENS,
        "top_holders": [[w, v] for v, w in pos[:10]],
        "creator_hold_pct": 100 * max(0.0, net.get(creator, 0.0)) / CURVE_TOKENS,
        "creator_sold": any(t[WAL] == creator and not t[BUY] for t in upto),
        "launch_hold_pct": 100 * sum(max(0.0, net.get(w, 0.0)) for w in launch_set | {creator}) / CURVE_TOKENS,
        "buyers": len({t[WAL] for t in upto if t[BUY]}),
        "sameslot_pct": 100 * sum(t[SOL] for t in post if len(by_slot[t[SLOT]]) >= 3) / tot,
        "samesize_pct": 100 * sum(t[SOL] for t in post if repeated(t)) / tot,
        "early_push_pct": 100 * sum(t[SOL] for t in later if t[WAL] in early) / (sum(t[SOL] for t in later) or 1e-9),
        "early_hold_pct": 100 * sum(max(0.0, net.get(w, 0.0)) for w in early) / CURVE_TOKENS,
        "transfer_pct": 100 * sum(-v for v in net.values() if v < 0) / CURVE_TOKENS,
        "age_s": look - created,
    })
    first_buy: dict[str, float] = {}
    for t in upto:
        if t[BUY]:
            first_buy.setdefault(t[WAL], t[TS])
    top = [(w, v) for v, w in pos[:10]]
    m["first_buy"] = {w: first_buy.get(w) for w, _ in top}
    late = sum(v for w, v in top if (first_buy.get(w) or 0) >= look - LATE_S)
    m["top10_late_share"] = 100 * late / (sum(v for _, v in top) or 1e-9)
    m["top10_launch_share"] = 100 * sum(v for w, v in top if w in launch_set | {creator}) / (sum(v for _, v in top) or 1e-9)
    m["first_buy_all"] = first_buy
    return m


# ---------------------------------------------------------------- funding clusters (public RPC)

RPC_URL = "https://api.mainnet-beta.solana.com"
TOP_N = 8
LAUNCH_N = 4                    # and the largest launch-window buyers besides the creator
SIG_PAGE = 300
FUND_MIN_SOL = 0.05
MAX_TX = 4                      # transactions read a wallet (most funders found were in the first 1-4)
HUB_N, HUB_S = 1000, 7200.0
CO_FUND_S = 60.0


async def rpc_call(rpc, method: str, params: list):
    for attempt in range(8):
        try:
            return await rpc.call(method, params)
        except ApiError as exc:
            msg = str(exc).lower()
            if exc.status in (429, 500, 502, 503, 504) or "429" in msg or "too many" in msg or "timed out" in msg:
                await asyncio.sleep(min(60.0, 5.0 * (attempt + 1)))
                continue
            if exc.status == 413:       # the public RPC refuses some big answers: treat as missing
                return None
            raise
    raise ApiError(f"{method}: still failing after retries")


def incoming(tx: dict | None, wallet: str) -> tuple[str, int] | None:
    """The largest system transfer of 0.05+ SOL into `wallet` in a transaction (inner instructions too)."""
    if not tx or (tx.get("meta") or {}).get("err"):
        return None
    ins = list(tx["transaction"]["message"].get("instructions") or [])
    for inner in tx["meta"].get("innerInstructions") or []:
        ins += inner.get("instructions") or []
    best = None
    for i in ins:
        p = i.get("parsed")
        if i.get("program") != "system" or not isinstance(p, dict):
            continue
        info = p.get("info") or {}
        if p.get("type") not in ("transfer", "transferWithSeed", "createAccount", "createAccountWithSeed"):
            continue
        dest, src, lam = info.get("destination") or info.get("newAccount"), info.get("source"), int(info.get("lamports") or 0)
        if dest == wallet and src and src != wallet and lam >= FUND_MIN_SOL * 1e9 and (best is None or lam > best[1]):
            best = (src, lam)
    return best


async def funder_of(rpc, wallet: str, anchor: str, created: float) -> dict:
    """The latest incoming SOL transfer into `wallet` before `created`, paging back from `anchor` (a signature
    of its own: its first buy on the coin, or the creation transaction)."""
    out = {"status": "none", "checked": 0}
    before, pre, full = anchor, [], False
    for _ in range(3):
        sigs = await rpc_call(rpc, "getSignaturesForAddress", [wallet, {"limit": SIG_PAGE, "before": before}]) or []
        pre += [s for s in sigs if s.get("blockTime") and s["blockTime"] < created and not s.get("err")]
        if len(sigs) < SIG_PAGE:
            full = True
            break
        if pre:
            break
        before = sigs[-1]["signature"]
    out["pre_sigs"], out["full"] = len(pre), full
    if full and pre:
        out["age_h"] = (created - pre[-1]["blockTime"]) / 3600       # the wallet's whole history was seen
    for s in pre[:MAX_TX]:
        tx = await rpc_call(rpc, "getTransaction", [s["signature"], {
            "encoding": "jsonParsed", "maxSupportedTransactionVersion": 1, "commitment": "confirmed"}])
        out["checked"] += 1
        hit = incoming(tx, wallet)
        if hit:
            out.update(status="found", funder=hit[0], sol=hit[1] / 1e9, sig=s["signature"], t=s["blockTime"])
            return out
    out["status"] = "busy" if len(pre) > MAX_TX else ("no history" if not pre else "none")
    return out


def sample_for_funding(per_set: int) -> list[tuple[str, dict]]:
    """`per_set` rule coins of each set, evenly spaced in time order."""
    out = []
    for name, rows in chosen().items():
        n = min(per_set, len(rows))
        out += [(name, rows[round(i * (len(rows) - 1) / max(1, n - 1))]) for i in range(n)]
    return out


async def funding(out: Path, per_set: int, rate: float) -> None:
    from memebot.data.solana_rpc import SolanaRpc
    fdir = out / "funding"
    fdir.mkdir(exist_ok=True)
    tapes = load_tapes(out)
    hub_file = fdir / "hubs.json"
    hubs = json.loads(hub_file.read_text()) if hub_file.exists() else {}
    rpc = SolanaRpc(RPC_URL, rate)
    rpc.max_retry_wait_s, rpc.max_retries = 30.0, 4
    preset = presets(tapes)
    try:
        todo = []
        for n, c in sample_for_funding(per_set):
            f = fdir / f"{c['mint']}.json"
            if c["mint"] in tapes and tapes[c["mint"]]["complete"] and \
                    not (f.exists() and json.loads(f.read_text()).get("launch_traced")):
                todo.append((n, c))
        print(f"{len(todo)} coins to trace", flush=True)
        for name, c in todo:
            d = tapes[c["mint"]]
            m = markers(d, preset)
            if not m or not m.get("top_holders") or not m.get("tape_ok"):
                continue
            f = fdir / f"{c['mint']}.json"
            rec = json.loads(f.read_text()) if f.exists() else {}
            created = d["created_ms"] / 1000
            first_buy = {}
            for t in d["trades"]:
                if t[BUY] and t[WAL] not in first_buy:
                    first_buy[t[WAL]] = t[TX]
            bought: dict[str, float] = defaultdict(float)
            for t in d["trades"]:
                if t[BUY] and t[SLOT] <= m["launch_s0"] + LAUNCH_SLOTS and t[WAL] != m["creator"]:
                    bought[t[WAL]] += t[TOK]
            launch = [w for w, _ in sorted(bought.items(), key=lambda kv: -kv[1])[:LAUNCH_N]]
            try:
                creator_ok = rec.get("creator_check")
                if creator_ok is None:
                    ctx = await rpc_call(rpc, "getTransaction", [m["creation_tx"], {
                        "encoding": "jsonParsed", "maxSupportedTransactionVersion": 1, "commitment": "confirmed"}])
                    logs = (ctx or {}).get("meta", {}).get("logMessages") or []
                    keys = (ctx or {}).get("transaction", {}).get("message", {}).get("accountKeys") or [{}]
                    creator_ok = {"create_in_tx": any("Instruction: Create" in x for x in logs),
                                  "fee_payer_is_first_buyer": keys[0].get("pubkey") == m["creator"]}
                holders = rec.get("holders") or m["top_holders"][:TOP_N]
                funders = rec.get("funders") or {}
                wallets = [w for w in dict.fromkeys(([m["creator"]] if m["creator"] else [])
                                                    + [w for w, _ in holders] + launch) if w not in funders]

                async def trace(w: str) -> None:
                    anchor = m["creation_tx"] if w == m["creator"] else first_buy.get(w)
                    if not anchor:
                        return
                    funders[w] = await funder_of(rpc, w, anchor, created)
                    f_ = funders[w].get("funder")
                    if f_ and f_ not in hubs:
                        hubs[f_] = None
                        sigs = await rpc_call(rpc, "getSignaturesForAddress",
                                              [f_, {"limit": HUB_N, "before": funders[w]["sig"]}]) or []
                        hubs[f_] = bool(len(sigs) >= HUB_N and sigs[0]["blockTime"] - sigs[-1]["blockTime"] < HUB_S)
                await asyncio.gather(*(trace(w) for w in wallets))
            except Exception as exc:
                print(f"{c['mint'][:6]}: {exc}", flush=True)
                continue
            f.write_text(json.dumps({
                "set": name, "mint": c["mint"], "creator": m["creator"], "creator_check": creator_ok,
                "holders": holders, "launch": launch, "launch_traced": True, "funders": funders}))
            hub_file.write_text(json.dumps(hubs))
            found = sum(v["status"] == "found" for v in funders.values())
            print(f"{name} {c['mint'][:6]}: {found}/{len(funders)} funders found, creator check {creator_ok}",
                  flush=True)
    finally:
        await rpc.close()


def clusters(rec: dict, hubs: dict[str, bool], net: dict[str, float] | None = None) -> dict:
    """Link the creator and the top holders by shared (non-hub) funders, one funding another, or funding landing
    within a minute. Holdings: `net` (at the corrected decision) if given, else those at the trace."""
    creator, holders = rec["creator"], [w for w, _ in rec["holders"]]
    hold = {w: (max(0.0, net.get(w, 0.0)) if net is not None else v) for w, v in rec["holders"]}
    launch = [w for w in rec.get("launch") or [] if w in rec["funders"]]
    nodes = list(dict.fromkeys(([creator] if creator else []) + holders + launch))
    parent = {w: w for w in nodes}

    def find(w):
        while parent[w] != w:
            parent[w] = parent[parent[w]]
            w = parent[w]
        return w

    def union(a, b):
        parent[find(a)] = find(b)
    by_funder: dict[str, list] = defaultdict(list)
    fund = {w: v for w, v in rec["funders"].items() if v.get("status") == "found" and v["checked"] <= MAX_TX}
    for w in nodes:
        f = (fund.get(w) or {}).get("funder")
        if not f or hubs.get(f):
            continue
        by_funder[f].append(w)
        if f in parent:
            union(w, f)
    for ws in by_funder.values():
        for w in ws[1:]:
            union(ws[0], w)
    # funded within a minute of each other (bundler tools fund each wallet through its own fresh hop wallet,
    # so the funders differ but the funding lands together)
    timed = sorted((fund[w]["t"], w) for w in nodes if w in fund)
    for (ta, a), (tb, b) in zip(timed, timed[1:]):
        if tb - ta <= CO_FUND_S:
            union(a, b)
    size: dict[str, int] = defaultdict(int)
    for w in nodes:
        size[find(w)] += 1
    linked = [w for w in holders if size[find(w)] >= 2]
    known = [w for w in holders if w in fund]
    return {"cluster_n": len(linked), "members": linked, "cluster_pct": 100 * sum(hold[w] for w in linked) / CURVE_TOKENS,
            "creator_linked": sum(1 for w in holders if w != creator and creator and find(w) == find(creator)),
            "launch_traced": len(launch),
            "launch_linked": sum(1 for w in launch if creator and find(w) == find(creator)),
            "launch_grouped": sum(1 for w in launch if size[find(w)] >= 2),
            "largest": max(size.values()) if size else 0, "known": len(known),
            "hub_funded": sum(1 for w in holders if hubs.get((fund.get(w) or {}).get("funder") or ""))}


# ---------------------------------------------------------------- analysis

MARKERS = ["creator_buy_sol", "creator_hold_pct", "launch_pct", "launch_hold_pct", "sameslot_pct", "samesize_pct",
           "top1_pct", "top10_pct", "buyers", "early_push_pct", "early_hold_pct", "transfer_pct", "cluster_pct"]
# Ideas #172's leads (43 forward coins, Sept): cuts fixed there, so every October set is out of sample
PRIOR = [("top1_pct", 8.0, "top wallet holds 8%+ (#172)"), ("early_hold_pct", 52.0, "first-30 s wallets hold 52%+ (#172)")]


def spearman(xs: list[float], ys: list[float]) -> float | None:
    if len(xs) < 5:
        return None

    def ranks(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        i = 0
        while i < len(v):
            j = i
            while j + 1 < len(v) and v[order[j + 1]] == v[order[i]]:
                j += 1
            for k in range(i, j + 1):
                r[order[k]] = (i + j) / 2
            i = j + 1
        return r
    a, b = ranks(xs), ranks(ys)
    ma, mb = st.mean(a), st.mean(b)
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    den = (sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b)) ** 0.5
    return num / den if den else None


def outcome(rows: list[dict]) -> dict:
    s = [r["sale"] for r in rows]
    return {"n": len(rows), "mean": st.mean(s) - 1, "median": st.median(s) - 1,
            "dump": sum(r["g60"] < DUMP_X for r in rows) / len(rows),
            "jack": sum(r["sale"] >= JACKPOT_X for r in rows) / len(rows)}


def fmt(o: dict) -> str:
    return (f"{o['n']:3d} coins {o['mean']:+7.1%} avg {o['median']:+7.1%} med, dump {o['dump']:4.0%}, "
            f"3x+ {o['jack']:4.0%}")


def cut_of(vals: list[float]) -> tuple[float, str]:
    """The training set's median; a marker that is mostly zero splits zero vs above."""
    med = st.median(vals)
    if med <= min(vals):
        return min(vals), ">"
    return med, ">="


def test_markers(by_set: dict[str, list[dict]], names: list[str]) -> None:
    print("\n== each marker split at Oct 4-5's median (cut fixed there), high vs low; 'same way' = the 300 s "
          "trade's high-minus-low difference has Oct 4-5's sign on BOTH later sets")
    tally = defaultdict(int)
    for name in names:
        train = [r for r in by_set[TRAIN] if r.get(name) is not None]
        if len(train) < MIN_TRAIN:
            print(f"\n   {name}: too few training coins ({len(train)})")
            continue
        cut, op = cut_of([r[name] for r in train])

        def hi(r):
            return r[name] > cut if op == ">" else r[name] >= cut
        print(f"\n   {name} (high: {op} {cut:.3g})")
        signs = {}
        for s, rows in by_set.items():
            rows = [r for r in rows if r.get(name) is not None]
            h, lo = [r for r in rows if hi(r)], [r for r in rows if not hi(r)]
            if len(h) < 5 or len(lo) < 5:
                print(f"      {s:7s}: too few on one side ({len(h)} / {len(lo)})")
                continue
            oh, ol = outcome(h), outcome(lo)
            rho = spearman([r[name] for r in rows], [r["sale"] for r in rows])
            signs[s] = {k: (oh[k] - ol[k]) for k in ("mean", "median", "dump", "jack")}
            print(f"      {s:7s}: high {fmt(oh)} | low {fmt(ol)} | rank corr with the trade {rho:+.2f}")
        if TRAIN in signs and all(t in signs for t in TESTS):
            same = {k: all((signs[t][k] > 0) == (signs[TRAIN][k] > 0) and signs[t][k] != 0 for t in TESTS)
                    for k in ("mean", "median", "dump", "jack")}
            for k, v in same.items():
                tally[k] += v
            print("      same way on both later sets: " + ", ".join(f"{k} {'YES' if v else 'no'}" for k, v in same.items()))
    if tally:
        n = sum(1 for _ in names)
        null = shuffled_tally(by_set, names)
        print(f"\n   tally over {n} markers: " + ", ".join(f"{k} {v}" for k, v in tally.items()))
        if null:
            print("   with the outcomes shuffled within each set (500 times; markers keep their correlations): "
                  + ", ".join(f"{k} {st.mean(v):.1f} on average, as many or more {sum(x >= tally[k] for x in v) / len(v):.0%}"
                              f" of the time" for k, v in null.items()))


def shuffled_tally(by_set: dict[str, list[dict]], names: list[str], n: int = 500, seed: int = 7) -> dict:
    """How many markers point the same way on both later sets when the outcomes are shuffled within each set."""
    import random
    rnd = random.Random(seed)
    masks = {}
    for name in names:
        train = [r for r in by_set[TRAIN] if r.get(name) is not None]
        if len(train) < MIN_TRAIN:
            continue
        cut, op = cut_of([r[name] for r in train])
        masks[name] = {s: [(r[name] > cut if op == ">" else r[name] >= cut) if r.get(name) is not None else None
                           for r in rows] for s, rows in by_set.items()}
    if not masks:
        return {}
    keys = ("mean", "median", "dump", "jack")
    vals = {s: [(r["sale"], r["g60"] < DUMP_X, r["sale"] >= JACKPOT_X) for r in rows] for s, rows in by_set.items()}

    def diffs(mask, out):
        h = [o for m, o in zip(mask, out) if m is True]
        lo = [o for m, o in zip(mask, out) if m is False]
        if len(h) < 5 or len(lo) < 5:
            return None
        return {"mean": st.mean(o[0] for o in h) - st.mean(o[0] for o in lo),
                "median": st.median(o[0] for o in h) - st.median(o[0] for o in lo),
                "dump": st.mean(o[1] for o in h) - st.mean(o[1] for o in lo),
                "jack": st.mean(o[2] for o in h) - st.mean(o[2] for o in lo)}
    res = {k: [] for k in keys}
    for _ in range(n):
        sh = {s: rnd.sample(v, len(v)) for s, v in vals.items()}
        count = dict.fromkeys(keys, 0)
        for name, mk in masks.items():
            d = {s: diffs(mk[s], sh[s]) for s in by_set}
            if any(v is None for v in d.values()):
                continue
            for k in keys:
                count[k] += all((d[t][k] > 0) == (d[TRAIN][k] > 0) and d[t][k] != 0 for t in TESTS)
        for k in keys:
            res[k].append(count[k])
    return res


def describe(rows: list[dict]) -> None:
    print("\n== the typical climbed BOOST coin's crowd at our buy (all sets, complete tapes; median [25%-75%])")

    def q(name, fmt_s="{:.1f}"):
        v = sorted(r[name] for r in rows if r.get(name) is not None)
        if not v:
            return
        p = lambda f: v[min(len(v) - 1, int(f * len(v)))]
        print(f"   {name:17s} {fmt_s.format(st.median(v))} [{fmt_s.format(p(0.25))}-{fmt_s.format(p(0.75))}] "
              f"({len(v)} coins)")
    for name in ("age_s", "buyers", "creator_buy_sol", "creator_hold_pct", "launch_wallets", "launch_pct",
                 "launch_hold_pct", "top1_pct", "top10_pct", "top10_late_share", "top10_launch_share",
                 "sameslot_pct", "samesize_pct", "early_push_pct", "early_hold_pct", "transfer_pct"):
        q(name, "{:.2f}" if name == "creator_buy_sol" else "{:.1f}")
    c = [r for r in rows if r.get("creator_hold_pct") is not None]
    if c:
        print(f"   creator: bought at launch on {sum(r['creator_buy_sol'] > 0 for r in c) / len(c):.0%}, "
              f"sold some before our buy on {sum(r['creator_sold'] for r in c) / len(c):.0%}, still holds 1%+ of the "
              f"curve on {sum(r['creator_hold_pct'] >= 1 for r in c) / len(c):.0%}, is the top holder on "
              f"{sum(bool(r['top_holders']) and r['top_holders'][0][0] == r['creator'] for r in c) / len(c):.0%}")
        seen: dict[str, int] = defaultdict(int)
        for r in c:
            for w, _ in r["top_holders"]:
                seen[w] += 1
        rep = [sum(v for w, v in r["top_holders"] if seen[w] >= 3) / (sum(v for _, v in r["top_holders"]) or 1e-9)
               for r in c]
        print(f"   top-10 holders that are also top-10 holders on 2+ other coins of these sets (farm wallets; uses "
              f"later coins, so a description, not a marker): {st.mean(rep):.0%} of top-10 holdings (median coin "
              f"{st.median(rep):.0%}); {sum(v >= 3 for v in seen.values())} such wallets")
        print(f"   launch bundle (2+ other wallets in the creation slot or the 2 after): "
              f"{sum(r['launch_wallets'] >= 2 for r in c) / len(c):.0%} of coins; launch crowd still holding 10%+ "
              f"of the curve at our buy: {sum(r['launch_hold_pct'] >= 10 for r in c) / len(c):.0%}")


def selling(tapes: dict[str, dict], rows: list[dict], wallets_dir: Path, fund: dict[str, dict]) -> None:
    """When the launch crowd and the top holders sell, against graduation and the cliff (data/wallets tapes)."""
    buckets = ("before graduation", "0-300 s (to our sale)", "300 s to the buyback's end",
               "the 30 s after its end (the cliff)", "later (to 450 s)")
    groups = {k: defaultdict(float) for k in ("creator", "launch crowd", "funding cluster", "top-10 early buyers",
                                              "top-10 late buyers", "everyone else")}
    held = defaultdict(float)
    cliff_share, n, ends, cliff_all = [], 0, [], [0.0, 0.0]
    for r in rows:
        f = wallets_dir / f"{r['mint']}.json"
        if not f.exists() or not tapes[r["mint"]]["complete"] or r.get("top_holders") is None:
            continue
        w = json.loads(f.read_text())
        if not w.get("complete", True) or r["dec_t"] < r["g"] - 120:
            continue                                # the wallets tape starts 120 s before graduation
        n += 1
        d = tapes[r["mint"]]
        net = net_at([t for t in d["trades"] if t[TS] <= r["dec_t"]], r["dec_t"])
        launch = set(r["launch_set"])
        top = {x for x, _ in r["top_holders"]}
        clus = set(r.get("members") or [])

        def role(x):
            if x == r["creator"]:
                return "creator"
            if x in launch:
                return "launch crowd"
            if x in clus:
                return "funding cluster"
            if x in top:
                late = (r["first_buy"].get(x) or 0) >= r["dec_t"] - LATE_S
                return "top-10 late buyers" if late else "top-10 early buyers"
            return "everyone else"
        g = r["g"]
        agent: dict[str, list] = defaultdict(list)
        for t in w["trades"]:
            if t["is_buy"] and 0 <= t["ts"] - g <= 420:
                agent[t["wallet"]].append(t)
        cand = [v for v in agent.values() if len(v) >= 20]
        if not cand:
            continue
        best = min(cand, key=lambda v: abs(sum(t["sol"] for t in v) - AGENT_SOL))
        if abs(sum(t["sol"] for t in best) - AGENT_SOL) > 3:
            continue
        cl = max(t["ts"] for t in best) - g      # the buyback's last buy; the farmers dump right after
        ends.append(cl)
        for x, v in net.items():
            if v > 0:
                held[role(x)] += v
        seen, sold = set(), defaultdict(float)
        cl_sell = defaultdict(float)
        for t in sorted(w["trades"], key=lambda t: (t["slot"], t["idx"])):
            if (t["slot"], t["idx"]) in seen or t["ts"] <= r["dec_t"] or t["is_buy"]:
                continue
            seen.add((t["slot"], t["idx"]))
            x = t["wallet"]
            dt = t["ts"] - g
            if cl <= dt <= cl + 30:
                cliff_all[0] += t["sol"]
                cliff_all[1] += t["sol"] if net.get(x, 0) > 0 else 0.0
            if net.get(x, 0) <= 0:
                continue
            b = 0 if dt < 0 else 1 if dt < 300 else 2 if dt < cl else 3 if dt <= cl + 30 else 4
            if cl <= dt <= cl + 30:
                b = 3
            take = min(t["tokens"], max(0.0, net[x] - sold[x]))
            sold[x] += take
            groups[role(x)][b] += take
            if cl <= dt <= cl + 30:
                cl_sell[role(x)] += t["sol"]
        if sum(cl_sell.values()):
            cliff_share.append(cl_sell)
    if not n:
        print("\n== selling after our buy: no coins with both tapes yet")
        return
    if not ends:
        print("\n== selling after our buy: no coins with both tapes yet")
        return
    print(f"\n== who sells what they held at our buy, and when ({len(ends)} Oct 5-6 coins with data/wallets tapes and "
          f"the buyback found; its last buy a median {st.median(ends):.0f} s after graduation; share of each group's "
          f"tokens at our buy, sold in each window; holders at our buy only, later buys not counted)")
    for role_, b in groups.items():
        if held[role_] <= 0:
            continue
        cells = ", ".join(f"{name} {b[i] / held[role_]:.0%}" for i, name in enumerate(buckets))
        print(f"   {role_:16s} ({100 * held[role_] / CURVE_TOKENS / n:4.1f}% of the curve a coin): {cells}")
    if cliff_share:
        tot = defaultdict(float)
        for c in cliff_share:
            for k, v in c.items():
                tot[k] += v
        s = sum(tot.values())
        print(f"   the 30 s after the buyback's end: {cliff_all[0] / len(ends):.1f} SOL sold a coin, "
              f"{cliff_all[1] / (cliff_all[0] or 1e-9):.0%} of it by wallets that held at our buy; theirs by role: " +
              ", ".join(f"{k} {v / s:.0%}" for k, v in sorted(tot.items(), key=lambda kv: -kv[1])))


def analyse(out: Path, wallets_dir: Path) -> None:
    tapes = load_tapes(out)
    preset = presets(tapes)
    fdir = out / "funding"
    hubs = json.loads((fdir / "hubs.json").read_text()) if (fdir / "hubs.json").exists() else {}
    fund = {}
    for f in fdir.glob("*.json") if fdir.exists() else []:
        if f.name != "hubs.json":
            rec = json.loads(f.read_text())
            fund[rec["mint"]] = rec
    by_set, all_rows = {}, []
    rule = corrected()
    print(f"{len(tapes)} tapes of the old replay's coins ({sum(not d['complete'] for d in tapes.values())} truncated "
          f"at {MAX_PAGES} pages), {len(preset)} preset buy sizes left out of 'repeated sizes'; the bot's corrected "
          f"rule buys {sum(m in rule for m in tapes)} of them")
    for name in SETS:
        rows, why = [], defaultdict(int)
        for mint, d in sorted(tapes.items(), key=lambda kv: kv[1]["g"]):
            if d["set"] != name:
                continue
            c = rule.get(mint)
            if c is None:
                why["not bought by the corrected rule"] += 1
                continue
            if c["dec_t"] > tape_end(d):
                why["decision after the tape's end"] += 1
                continue
            m = markers({**d, "look_t": c["dec_t"], "t85": c["first_t"]}, preset)
            if not m:
                why["no tape"] += 1
                continue
            if d["complete"] and not m.get("tape_ok"):
                why["gaps in the tape"] += 1
                continue
            r = {**c, **m}
            if mint in fund and d["complete"]:
                net = net_at([t for t in d["trades"] if t[TS] <= c["dec_t"]], c["dec_t"])
                r.update(clusters(fund[mint], hubs, net))
            rows.append(r)
        for r in rows:
            r["small"] = r.get("climb_avg_buy") is not None and r["climb_avg_buy"] < 0.3
        print(f"   {name}: {len(rows)} coins measured at the corrected decision; left out: "
              + ", ".join(f"{k} {v}" for k, v in why.items()))
        by_set[name] = rows
        all_rows += rows
    print("\n== outcomes (graduates the corrected rule buys; the 300 s trade before costs; dump: under 0.7x the "
          "nominal graduation price at g+60)")
    for name, rows in by_set.items():
        if rows:
            sm, rest = [r for r in rows if r["small"]], [r for r in rows if not r["small"]]
            print(f"   {name:7s}: {fmt(outcome(rows))}   | the bot's small-buy skip (#203, as the bot reads the climb) "
                  f"would drop {len(sm)}: " + (fmt(outcome(sm)) if sm else "-") + " | kept " + (fmt(outcome(rest)) if rest else "-"))
    print("   markers below are tested on all of them (the skip is not part of the corrected rule's replay)")
    describe([r for r in all_rows if tapes[r["mint"]]["complete"]])
    test_markers(by_set, [m for m in MARKERS if m != "cluster_pct"])
    print("\n== Ideas #172's leads at their own September cuts (no tuning: every set is out of sample)")
    for name, cut, label in PRIOR:
        print(f"   {label}:")
        for s_, rows in by_set.items():
            rows = [r for r in rows if r.get(name) is not None]
            h, lo = [r for r in rows if r[name] >= cut], [r for r in rows if r[name] < cut]
            print(f"      {s_:7s}: yes " + (fmt(outcome(h)) if h else "  0 coins") + " | no "
                  + (fmt(outcome(lo)) if lo else "0 coins"))
    if fund:
        funding_report(by_set, fund, hubs)
    selling(tapes, by_set.get("oct5-6", []), wallets_dir, fund)


def funding_report(by_set: dict[str, list[dict]], fund: dict[str, dict], hubs: dict[str, bool]) -> None:
    rows = [r for rs in by_set.values() for r in rs if r["mint"] in fund]
    st_n = defaultdict(int)
    ages = []
    for r in rows:
        for w, v in fund[r["mint"]]["funders"].items():
            st_n["busy" if v["status"] == "found" and v["checked"] > MAX_TX else v["status"]] += 1
            if v.get("age_h") is not None and w != r["creator"]:
                ages.append(v["age_h"])
    cc = [fund[r["mint"]]["creator_check"] for r in rows]
    print(f"\n== funding clusters ({len(rows)} coins traced, top {TOP_N} holders at our buy and the creator)")
    print(f"   creator check: the first trade's transaction created the coin on "
          f"{sum(c['create_in_tx'] for c in cc)}/{len(cc)}, its fee payer was the first buyer on "
          f"{sum(c['fee_payer_is_first_buyer'] for c in cc)}/{len(cc)}")
    print("   funders: " + ", ".join(f"{k} {v}" for k, v in st_n.items())
          + f"; {sum(hubs.values())} of {len(hubs)} distinct funders are hubs (exchanges / hot wallets)")
    if ages:
        ages.sort()
        print(f"   traced wallets (not the creator) with their whole history seen: {len(ages)}; first transaction a median "
              f"{st.median(ages):.1f} h before the coin's creation; under 24 h old: "
              f"{sum(a < 24 for a in ages) / len(ages):.0%}")
    for name, rs in by_set.items():
        rs = [r for r in rs if "cluster_n" in r]
        if not rs:
            continue
        print(f"   {name:7s} ({len(rs)}): linked holders a coin median {st.median(r['cluster_n'] for r in rs):.0f} "
              f"(coins with 2+: {sum(r['cluster_n'] >= 2 for r in rs) / len(rs):.0%}), holding "
              f"{st.median(r['cluster_pct'] for r in rs):.1f}% of the curve (median; mean "
              f"{st.mean(r['cluster_pct'] for r in rs):.1f}%); linked to the creator "
              f"{sum(r['creator_linked'] > 0 for r in rs) / len(rs):.0%} of coins; funders found for "
              f"{st.mean(r['known'] for r in rs):.1f} of {TOP_N} holders")
        big = sorted(r["largest"] for r in rs)
        print(f"            largest linked group among the traced wallets: median {st.median(big):.0f}, "
              f"5+ wallets on {sum(b >= 5 for b in big) / len(big):.0%} of coins, sizes {big}")
        lt = [r for r in rs if r.get("launch_traced")]
        if lt:
            print(f"            launch buyers traced {sum(r['launch_traced'] for r in lt)} on {len(lt)} coins: linked to "
                  f"the creator {sum(r['launch_linked'] for r in lt)} (coins with 1+: "
                  f"{sum(r['launch_linked'] > 0 for r in lt) / len(lt):.0%}), linked to anyone "
                  f"{sum(r['launch_grouped'] for r in lt)} (coins with 2+: "
                  f"{sum(r['launch_grouped'] >= 2 for r in lt) / len(lt):.0%})")
    test_markers({k: [r for r in v if "cluster_n" in r] for k, v in by_set.items()}, ["cluster_pct", "cluster_n"])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/grouppump")
    ap.add_argument("--download", action="store_true")
    ap.add_argument("--rate", type=float, default=0.3)
    ap.add_argument("--funding", action="store_true")
    ap.add_argument("--extend", action="store_true")
    ap.add_argument("--per-set", type=int, default=20)
    ap.add_argument("--rpc-rate", type=float, default=1.5)
    ap.add_argument("--wallets", default="data/wallets")
    args = ap.parse_args()
    if args.download:
        asyncio.run(download(Path(args.out), min(args.rate, 0.3)))
    elif args.extend:
        asyncio.run(extend(Path(args.out), min(args.rate, 0.3)))
    elif args.funding:
        asyncio.run(funding(Path(args.out), args.per_set, min(args.rpc_rate, 3.0)))
    else:
        analyse(Path(args.out), Path(args.wallets))


if __name__ == "__main__":
    main()
