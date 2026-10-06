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
getTransaction (up to 10 transactions a holder). A funder that sent 1,000+ transactions in the 2 hours before the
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




# ---------------------------------------------------------------- markers from the tape

def load_tapes(out: Path) -> dict[str, dict]:
    tapes = {}
    for f in out.glob("*.json"):
        d = json.loads(f.read_text())
        if "trades" in d:
            tapes[d["mint"]] = d
    return tapes


def presets(tapes: dict[str, dict], share: float = 0.05) -> set[float]:
    """Buy sizes (to 0.0001 SOL) seen on 5%+ of the coins: front-end presets after fees (0.0988, 0.4938...),
    not coordination."""
    seen: dict[float, int] = defaultdict(int)
    for d in tapes.values():
        for x in {round(t[SOL], 4) for t in d["trades"] if t[BUY] and t[SOL] >= 0.05}:
            seen[x] += 1
    return {x for x, n in seen.items() if n >= max(3, share * len(tapes))}


def net_at(trades: list, t_s: float) -> dict[str, float]:
    net: dict[str, float] = defaultdict(float)
    for t in trades:
        if t[TS] <= t_s:
            net[t[WAL]] += t[TOK] if t[BUY] else -t[TOK]
    return net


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
    cf = climb_features([[t[TS], t[WAL], t[BUY], t[SOL], t[TOK]] for t in tr if t[TS] <= d["t85"]])
    m["climb_avg_buy"] = cf.get("climb_avg_buy")
    if not d["complete"]:
        return m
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
            sz[round(t[SOL], 4)].add(t[WAL])
            tk[round(t[TOK])].add(t[WAL])

    def repeated(t) -> bool:
        return t[SOL] >= 0.05 and ((round(t[SOL], 4) not in preset and len(sz[round(t[SOL], 4)]) >= 3)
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
        "age_s": look - created,
    })
    return m


# ---------------------------------------------------------------- funding clusters (public RPC)

RPC_URL = "https://api.mainnet-beta.solana.com"
TOP_N = 8
FUND_MIN_SOL = 0.05
MAX_TX = 10
HUB_N, HUB_S = 1000, 7200.0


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
        sigs = await rpc_call(rpc, "getSignaturesForAddress", [wallet, {"limit": 1000, "before": before}]) or []
        pre += [s for s in sigs if s.get("blockTime") and s["blockTime"] < created and not s.get("err")]
        if len(sigs) < 1000:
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
    """Every k-th rule coin of each set (time order), `per_set` of them."""
    out = []
    for name, rows in chosen().items():
        k = max(1, len(rows) // per_set)
        out += [(name, c) for c in rows[::k][:per_set]]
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
        todo = [(n, c) for n, c in sample_for_funding(per_set)
                if c["mint"] in tapes and tapes[c["mint"]]["complete"] and not (fdir / f"{c['mint']}.json").exists()]
        print(f"{len(todo)} coins to trace", flush=True)
        for name, c in todo:
            d = tapes[c["mint"]]
            m = markers(d, preset)
            if not m or not m.get("top_holders"):
                continue
            created = d["created_ms"] / 1000
            first_buy = {}
            for t in d["trades"]:
                if t[BUY] and t[WAL] not in first_buy:
                    first_buy[t[WAL]] = t[TX]
            try:
                ctx = await rpc_call(rpc, "getTransaction", [m["creation_tx"], {
                    "encoding": "jsonParsed", "maxSupportedTransactionVersion": 1, "commitment": "confirmed"}])
                logs = (ctx or {}).get("meta", {}).get("logMessages") or []
                keys = (ctx or {}).get("transaction", {}).get("message", {}).get("accountKeys") or [{}]
                creator_ok = {"create_in_tx": any("Instruction: Create" in x for x in logs),
                              "fee_payer_is_first_buyer": keys[0].get("pubkey") == m["creator"]}
                nodes = [w for w, _ in m["top_holders"][:TOP_N]]
                wallets = ([m["creator"]] if m["creator"] and m["creator"] not in nodes else []) + nodes
                funders = {}

                async def trace(w: str) -> None:
                    anchor = m["creation_tx"] if w == m["creator"] else first_buy.get(w)
                    if not anchor:
                        return
                    funders[w] = await funder_of(rpc, w, anchor, created)
                    f = funders[w].get("funder")
                    if f and f not in hubs:
                        hubs[f] = None
                        sigs = await rpc_call(rpc, "getSignaturesForAddress",
                                              [f, {"limit": HUB_N, "before": funders[w]["sig"]}]) or []
                        hubs[f] = bool(len(sigs) >= HUB_N and sigs[0]["blockTime"] - sigs[-1]["blockTime"] < HUB_S)
                await asyncio.gather(*(trace(w) for w in wallets))
            except Exception as exc:
                print(f"{c['mint'][:6]}: {exc}", flush=True)
                continue
            (fdir / f"{c['mint']}.json").write_text(json.dumps({
                "set": name, "mint": c["mint"], "creator": m["creator"], "creator_check": creator_ok,
                "holders": m["top_holders"][:TOP_N], "funders": funders}))
            hub_file.write_text(json.dumps(hubs))
            found = sum(v["status"] == "found" for v in funders.values())
            print(f"{name} {c['mint'][:6]}: {found}/{len(funders)} funders found, creator check {creator_ok}",
                  flush=True)
    finally:
        await rpc.close()


def clusters(rec: dict, hubs: dict[str, bool]) -> dict:
    """Link the creator and the top holders by shared (non-hub) funders, or one funding another."""
    creator, holders = rec["creator"], [w for w, _ in rec["holders"]]
    hold = {w: v for w, v in rec["holders"]}
    nodes = list(dict.fromkeys(([creator] if creator else []) + holders))
    parent = {w: w for w in nodes}

    def find(w):
        while parent[w] != w:
            parent[w] = parent[parent[w]]
            w = parent[w]
        return w

    def union(a, b):
        parent[find(a)] = find(b)
    by_funder: dict[str, list] = defaultdict(list)
    for w in nodes:
        f = (rec["funders"].get(w) or {}).get("funder")
        if not f or hubs.get(f):
            continue
        by_funder[f].append(w)
        if f in parent:
            union(w, f)
    for ws in by_funder.values():
        for w in ws[1:]:
            union(ws[0], w)
    size: dict[str, int] = defaultdict(int)
    for w in nodes:
        size[find(w)] += 1
    linked = [w for w in holders if size[find(w)] >= 2]
    known = [w for w in holders if (rec["funders"].get(w) or {}).get("status") == "found"]
    return {"cluster_n": len(linked), "members": linked, "cluster_pct": 100 * sum(hold[w] for w in linked) / CURVE_TOKENS,
            "creator_linked": sum(1 for w in holders if w != creator and creator and find(w) == find(creator)),
            "largest": max(size.values()) if size else 0, "known": len(known),
            "hub_funded": sum(1 for w in holders if hubs.get((rec["funders"].get(w) or {}).get("funder") or ""))}


# ---------------------------------------------------------------- analysis

MARKERS = ["creator_buy_sol", "creator_hold_pct", "launch_pct", "launch_hold_pct", "sameslot_pct", "samesize_pct",
           "top1_pct", "top10_pct", "buyers", "early_push_pct", "cluster_pct"]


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
        if len(train) < 20:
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
        print(f"\n   tally over {n} markers: " + ", ".join(f"{k} {v}" for k, v in tally.items())
              + f" (by chance about a quarter: {n / 4:.1f} each)")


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
                 "launch_hold_pct", "top1_pct", "top10_pct", "sameslot_pct", "samesize_pct", "early_push_pct"):
        q(name, "{:.2f}" if name == "creator_buy_sol" else "{:.1f}")
    c = [r for r in rows if r.get("creator_hold_pct") is not None]
    if c:
        print(f"   creator: bought at launch on {sum(r['creator_buy_sol'] > 0 for r in c) / len(c):.0%}, "
              f"sold some before our buy on {sum(r['creator_sold'] for r in c) / len(c):.0%}, still holds 1%+ of the "
              f"curve on {sum(r['creator_hold_pct'] >= 1 for r in c) / len(c):.0%}, is the top holder on "
              f"{sum(bool(r['top_holders']) and r['top_holders'][0][0] == r['creator'] for r in c) / len(c):.0%}")
        print(f"   launch bundle (2+ other wallets in the creation slot or the 2 after): "
              f"{sum(r['launch_wallets'] >= 2 for r in c) / len(c):.0%} of coins; launch crowd still holding 10%+ "
              f"of the curve at our buy: {sum(r['launch_hold_pct'] >= 10 for r in c) / len(c):.0%}")


def selling(tapes: dict[str, dict], rows: list[dict], wallets_dir: Path, fund: dict[str, dict]) -> None:
    """When the launch crowd and the top holders sell, against graduation and the cliff (data/wallets tapes)."""
    buckets = ("before graduation", "0-300 s (BOOST, to our sale)", "300 s to the cliff", "the cliff +-5 s",
               "after the cliff (to 450 s)")
    groups = {"creator": defaultdict(float), "launch crowd": defaultdict(float), "top-10 others": defaultdict(float),
              "funding cluster": defaultdict(float), "everyone else": defaultdict(float)}
    held = defaultdict(float)
    cliff_share, n = [], 0
    for r in rows:
        f = wallets_dir / f"{r['mint']}.json"
        if not f.exists() or not tapes[r["mint"]]["complete"] or r.get("top_holders") is None:
            continue
        w = json.loads(f.read_text())
        if not w.get("complete", True):
            continue
        n += 1
        d = tapes[r["mint"]]
        net = net_at([t for t in d["trades"] if t[TS] <= d["look_t"]], d["look_t"])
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
                return "top-10 others"
            return "everyone else"
        for x, v in net.items():
            if v > 0:
                held[role(x)] += v
        g, cl = r["g"], r["cliff"]
        seen, sold = set(), defaultdict(float)
        cl_sell = defaultdict(float)
        for t in sorted(w["trades"], key=lambda t: (t["slot"], t["idx"])):
            if (t["slot"], t["idx"]) in seen or t["ts"] <= d["look_t"] or t["is_buy"]:
                continue
            seen.add((t["slot"], t["idx"]))
            x = t["wallet"]
            if net.get(x, 0) <= 0:
                continue
            dt = t["ts"] - g
            if cl is not None and cl - 5 <= dt <= cl + 5:
                b = 3
            elif dt < 0:
                b = 0
            elif dt < 300:
                b = 1
            elif cl is not None and dt > cl + 5:
                b = 4
            else:
                b = 2
            take = min(t["tokens"], max(0.0, net[x] - sold[x]))
            sold[x] += take
            groups[role(x)][b] += take
            if cl is not None and cl - 5 <= dt <= cl + 5:
                cl_sell[role(x)] += t["sol"]
        if cl is not None and sum(cl_sell.values()):
            cliff_share.append(cl_sell)
    if not n:
        print("\n== selling after our buy: no coins with both tapes yet")
        return
    print(f"\n== who sells what they held at our buy, and when ({n} Oct 5-6 coins with data/wallets tapes; "
          f"share of each group's tokens at our buy, sold in each window)")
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
        print(f"   the cliff (+-5 s, {len(cliff_share)} coins): SOL sold by " +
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
    print(f"{len(tapes)} tapes ({sum(not d['complete'] for d in tapes.values())} truncated at {MAX_PAGES} pages), "
          f"{len(preset)} preset buy sizes left out of 'repeated sizes'")
    for name, coins in chosen().items():
        rows = []
        for c in coins:
            d = tapes.get(c["mint"])
            if not d:
                continue
            m = markers(d, preset)
            if not m:
                continue
            r = {**c, **m}
            if c["mint"] in fund:
                cl = clusters(fund[c["mint"]], hubs)
                r.update(cl)
            rows.append(r)
        skip = [r for r in rows if r.get("climb_avg_buy") is not None and r["climb_avg_buy"] < 0.3]
        print(f"   {name}: {len(rows)} of {len(coins)} rule coins downloaded "
              f"({sum(tapes[r['mint']]['complete'] for r in rows)} complete); {len(skip)} small-buy climbs "
              f"(the bot skips them) left out")
        rows = [r for r in rows if r not in skip]
        by_set[name] = rows
        all_rows += rows
    print("\n== outcomes of the coins kept (graduates; the 300 s trade before costs)")
    for name, rows in by_set.items():
        if rows:
            print(f"   {name:7s}: {fmt(outcome(rows))}")
    describe([r for r in all_rows if tapes[r["mint"]]["complete"]])
    test_markers(by_set, [m for m in MARKERS if m != "cluster_pct"])
    if fund:
        funding_report(by_set, fund, hubs)
    selling(tapes, by_set.get("oct5-6", []), wallets_dir, fund)


def funding_report(by_set: dict[str, list[dict]], fund: dict[str, dict], hubs: dict[str, bool]) -> None:
    rows = [r for rs in by_set.values() for r in rs if r["mint"] in fund]
    st_n = defaultdict(int)
    ages = []
    for r in rows:
        for w, v in fund[r["mint"]]["funders"].items():
            st_n[v["status"]] += 1
            if v.get("age_h") is not None and w != r["creator"]:
                ages.append(v["age_h"])
    cc = [fund[r["mint"]]["creator_check"] for r in rows]
    print(f"\n== funding clusters ({len(rows)} coins traced, top {TOP_N} holders at our buy and the creator)")
    print(f"   creator check: the first trade's transaction created the coin on "
          f"{sum(c['create_in_tx'] for c in cc)}/{len(cc)}, its fee payer was the first buyer on "
          f"{sum(c['fee_payer_is_first_buyer'] for c in cc)}/{len(cc)}")
    print(f"   funders: " + ", ".join(f"{k} {v}" for k, v in st_n.items())
          + f"; {sum(hubs.values())} of {len(hubs)} distinct funders are hubs (exchanges / hot wallets)")
    if ages:
        ages.sort()
        print(f"   holders with their whole history seen: {len(ages)}; first transaction a median "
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
    test_markers({k: [r for r in v if "cluster_n" in r] for k, v in by_set.items()}, ["cluster_pct", "cluster_n"])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/grouppump")
    ap.add_argument("--download", action="store_true")
    ap.add_argument("--rate", type=float, default=0.3)
    ap.add_argument("--funding", action="store_true")
    ap.add_argument("--per-set", type=int, default=25)
    ap.add_argument("--rpc-rate", type=float, default=2.5)
    ap.add_argument("--wallets", default="data/wallets")
    args = ap.parse_args()
    if args.download:
        asyncio.run(download(Path(args.out), min(args.rate, 0.3)))
    elif args.funding:
        asyncio.run(funding(Path(args.out), args.per_set, min(args.rpc_rate, 3.0)))
    else:
        analyse(Path(args.out), Path(args.wallets))


if __name__ == "__main__":
    main()
