"""Is the BOOST trade getting crowded? Late-curve buyers who sell into pump.fun's buyback, Jul 14 - Nov 6 (Nov 6)

THE QUESTION: our rule buys a coin on the curve at ~85% of its graduation price and sells it into pump.fun's BOOST
buyback (~17.58 SOL in ~29 buys 12 s apart, g+2 to ~g+345 s; research/BOOST_MONITOR_OCT26.md) at ~g+300 s. If more
wallets learn the same play, more SOL is sold into the same buyback before our sale and the exit price falls.
The write-up: research/BOOST_CROWDING_NOV06.md.

DATA AND METHOD (all on-chain, read-only, the public RPC at <= ~1.8 requests a second)
  sigs     pump.fun's main migration wallet (9C4nRv..., signs most migrations), paged back from now to Jul 14.
  sample   per period (a pre-BOOST week Jul 14-20, the launch days Jul 21-24, then 7-day periods that end at the
           blinding cut, Oct 17 00:00 UTC, and three after it), wallet transactions drawn at random (seed 6) and
           read until --per eligible coins: SOL-quoted, not Mayhem, and (from Jul 21) BOOST credited at migration.
  coins    for each sampled coin:
           - the agent's buys: the boost vault's transactions (memebot/strategy/buyback_watch.agent_rhythm's rule)
           - the last stretch of the curve: its transactions before the migration, newest first, each decoded
             (pump IDL TradeEvent) until a trade leaves the price under STOP_FRAC of the graduation price (or
             MAX_CURVE_TX transactions, or 2 h). A buy's level is its average fill price over the graduation price
             (k / 279.9M^2, the curve's own constant).
           - late buyers: wallets with a buy at 80-100% of the graduation price in that stretch. For each, its token
             account's transactions: those in g-0..g+420 s are decoded (pump_amm SellEvent / BuyEvent, or a balance
             drop without a sale: "moved"); later ones are kept as times only.
           A "BOOST trader" (dumper) is a late buyer that sold or moved half or more of what it held by g+360 s.
           Caps (the shared public RPC): the MAX_WALLETS biggest bags a coin are followed (the rest counted),
           MAX_MOVES decoded transactions a wallet, MAX_CURVE_TX curve transactions a coin.
  pool     signatures only: the pool's transactions between consecutive agent buys; how busy the slots right
           before and after each agent buy are against the window's average (front-running the 12 s rhythm). A
           page of 1,000 loses the slots right after the earlier buy, so such pools are left out. --decode reads the
           transactions 2 slots either side of each agent buy (heavy; not used in the Nov 6 run).
  q294     BEFORE THE CUT ONLY: the pool's SOL side after the agent's buy our sale would follow, and the agent's
           spend by then: everyone else's net SOL out by our sale. Skips any coin at or after the cut in code.
  report   per period and era: late buyers, dumpers, SOL on the curve at 80-100%, their bags (% of the pool's
           tokens), the share of the bag gone before g+294 s, net tokens and net SOL into / out of the pool before
           our sale, sale timing (seconds, agent buys done), pool buys / sales 0-2 slots around agent buys, repeat
           wallets. Means a coin with 90% intervals resampling coins; after the cut against all BOOST coins before.

BLINDING: mechanism only (who, how many, how much, when). For coins graduated at or after 2026-10-17 00:00 UTC no
price, return or pool reserve is computed: the late buyers' SOL flows are printed as era means only, and their
SOL-out over SOL-in (the dumpers' result) only for coins before the cut. q294 reads coins before the cut only.

RESULTS (Nov 6; 37 coins: the shared RPC's limits and two container restarts stopped it short of 8 a period; the
write-up has the tables)
  Every BOOST era: 20-50 wallets a coin buy the curve's 80-100% stretch; a median 8 (before Oct 17) / 14 (after)
  dump half+ by g+360 s, half their sale SOL by ~90-105 s, 86-98% before our sale; ~10-17 SOL a coin net out of the
  pool before g+294 s against the agent's ~15 SOL by then (before the cut everyone else took 22.1: late 12.0).
  After the cut vs all BOOST coins before: dumpers +3.3 [+0.2, +6.0]; share of the bag out before our sale +0.07
  [-0.09, +0.23] (median unchanged); net SOL out +4.7 [-4.2, +14.8]. Before the cut that SOL out goes with higher
  exits (r +0.42; -0.70 with everyone else's net): demand, not crowding; only the share of the bag out before our
  sale goes with lower ones (r -0.39). No front-running of the agent. 1 SOL more taken before our sale = ~2.45 points
  a graduated buy. Verdict: no measurable crowding beyond what F was measured with.

  python research/boost_crowding_study.py sigs
  python research/boost_crowding_study.py sample --per 8
  python research/boost_crowding_study.py coins [--only "Oct03,Oct17*"]   # resumable, round robin over periods
  python research/boost_crowding_study.py pool --per-period 2 --decode 0 --gap 1.5
  python research/boost_crowding_study.py q294
  python research/boost_crowding_study.py report
"""

from __future__ import annotations

import argparse
import json
import random
import statistics as st
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))
from quote_boost_study import boost_vault, events_of, rhythm  # noqa: E402

from memebot.constants import SOL_MINT  # noqa: E402

D = ROOT / "data" / "boost_crowding"
RPC_URL = "https://api.mainnet-beta.solana.com"
MIGRATION_WALLET = "9C4nRvhhVquCKATjDCx5FKvNS9PNgNqgyWy9AcoDjYv5"
CUT = datetime(2026, 10, 17, tzinfo=timezone.utc).timestamp()     # BLINDING: no price or profit at or after this
START = datetime(2026, 7, 14, tzinfo=timezone.utc).timestamp()
BOOST_START = datetime(2026, 7, 21, tzinfo=timezone.utc).timestamp()
DAY = 86400.0
GAP_S = 0.56                    # <= 1.8 requests a second
VT_END = 279_900_000_000_000    # every curve's virtual tokens at completion (raw, 6 decimals)
LATE_LO, LATE_HI = 0.80, 1.02   # a late buy: average fill at 80-100% of the graduation price (2% slack for fees)
STOP_FRAC = 0.76                # the stretch ends (going back) at a trade that leaves the price under this
MAX_CURVE_TX = 250
MAX_WALLETS = 20                # late buyers followed after graduation a coin (the biggest bags)
MAX_MOVES = 5                   # token-account transactions decoded a wallet in g..g+420 s
MAX_BACK_S = 7200.0
WINDOW_S = 360.0                # the buyback window
FETCH_S = 420.0                 # token-account transactions decoded up to here
OUR_SALE_S = 294.0              # our sale's earliest time (the agent's buy at 294-306 s)
SOLD_HALF = 0.5


def utc(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d %H:%M")


def periods() -> list[tuple[str, float, float]]:
    """(label, start, end): a pre-BOOST week, the launch days, 7-day periods ending at CUT, three after it."""
    out = [("pre Jul14-20", START, BOOST_START)]
    edges = [CUT - 7 * DAY * i for i in range(12, -1, -1)]        # Jul 25 ... Oct 17
    out.append(("Jul21-24", BOOST_START, edges[0]))
    for a, b in zip(edges, edges[1:]):
        out.append((datetime.fromtimestamp(a, timezone.utc).strftime("%b%d"), a, b))
    for i in range(3):
        a = CUT + 7 * DAY * i
        out.append((datetime.fromtimestamp(a, timezone.utc).strftime("%b%d") + "*", a, a + 7 * DAY))
    return out


def period_of(t: float) -> str | None:
    return next((lab for lab, a, b in periods() if a <= t < b), None)


def jl_load(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text().splitlines() if x.strip()] if path.exists() else []


def jl_add(path: Path, row: dict) -> None:
    with path.open("a") as fh:
        fh.write(json.dumps(row) + "\n")


class Chain:
    """The public RPC, one call every `gap` s. Other studies on this machine share its per-address limits, so a 429
    waits a few seconds and tries again (its 10-s Retry-After would leave us far below our share)."""

    def __init__(self, gap: float = GAP_S) -> None:
        self.http = httpx.Client(timeout=40.0)
        self.gap, self.last, self.calls, self.limited = gap, 0.0, 0, 0
        self._tx: dict[str, dict | None] = {}

    def call(self, method: str, params: list):
        for attempt in range(60):
            wait = self.last + self.gap - time.time()
            if wait > 0:
                time.sleep(wait)
            self.last = time.time()
            self.calls += 1
            try:
                r = self.http.post(RPC_URL, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
                d = r.json() if r.status_code != 429 else {"error": {"code": 429}}
            except (httpx.HTTPError, ValueError) as exc:
                print(f"   ({method}: {exc}; retrying)", flush=True)
                time.sleep(3.0)
                continue
            err = d.get("error")
            if err is None:
                return d.get("result")
            if err.get("code") in (429, -32005, -32429):
                self.limited += 1
                time.sleep(2.0 + random.random() * 2.0 + min(attempt, 10))
                continue
            if err.get("code") == 413:          # the address's data allowance: it refills within minutes
                self.limited += 1
                print(f"   ({method}: data allowance used up; waiting 60 s)", flush=True)
                time.sleep(60.0)
                continue
            raise RuntimeError(f"{method}: {err}")
        raise RuntimeError(f"{method}: gave up")

    def tx(self, sig: str) -> dict | None:
        if sig not in self._tx:
            if len(self._tx) > 3000:
                self._tx.clear()
            self._tx[sig] = self.call("getTransaction", [sig, {"encoding": "json", "commitment": "confirmed",
                                                                "maxSupportedTransactionVersion": 1}])
        return self._tx[sig]

    def sigs(self, address: str, limit: int = 1000, before: str | None = None, until: str | None = None) -> list:
        opts: dict = {"limit": limit}
        if before:
            opts["before"] = before
        if until:
            opts["until"] = until
        return self.call("getSignaturesForAddress", [address, opts]) or []


def keys_of(tx: dict) -> list[str]:
    msg = tx["transaction"]["message"]
    loaded = (tx.get("meta") or {}).get("loadedAddresses") or {}
    return list(msg["accountKeys"]) + list(loaded.get("writable") or []) + list(loaded.get("readonly") or [])


def balances(tx: dict, mint: str) -> dict[str, dict]:
    """{token account: {owner, pre, post}} for `mint` in a transaction (raw amounts; a missing side is 0)."""
    keys, out = keys_of(tx), {}
    for which in ("preTokenBalances", "postTokenBalances"):
        for b in (tx.get("meta") or {}).get(which) or []:
            if b.get("mint") != mint:
                continue
            acct = keys[b["accountIndex"]]
            row = out.setdefault(acct, {"owner": b.get("owner"), "pre": 0, "post": 0})
            row["pre" if which == "preTokenBalances" else "post"] = int(b["uiTokenAmount"]["amount"])
    return out


def order(s: dict) -> tuple:
    return (s.get("slot") or 0, s.get("transactionIndex") or 0)


# ------------------------------------------------------------------------------------------------------ sigs

def cmd_sigs(_args) -> None:
    ch = Chain()
    D.mkdir(parents=True, exist_ok=True)
    f = D / "mig_sigs.json"
    allsigs = json.loads(f.read_text()) if f.exists() else []
    if not allsigs:
        allsigs = [{k: s.get(k) for k in ("signature", "slot", "blockTime", "err")}
                   for s in ch.sigs(MIGRATION_WALLET, 1000)]
    while (allsigs[-1].get("blockTime") or 0) > START:
        page = ch.sigs(MIGRATION_WALLET, 1000, before=allsigs[-1]["signature"])
        if not page:
            break
        allsigs += [{k: s.get(k) for k in ("signature", "slot", "blockTime", "err")} for s in page]
        f.write_text(json.dumps(allsigs))
        if len(allsigs) % 10000 < 1000:
            print(f"  paged to {utc(allsigs[-1]['blockTime'])} ({len(allsigs)} signatures)", flush=True)
    f.write_text(json.dumps(allsigs))
    c = Counter(period_of(s["blockTime"]) for s in allsigs if s.get("err") is None and s.get("blockTime"))
    for lab, a, b in periods():
        print(f"  {lab:>13}: {c.get(lab, 0):>6} successful wallet transactions ({c.get(lab, 0) / ((b - a) / DAY):.0f}"
              " a day)")


# ------------------------------------------------------------------------------------------------------ sample

def migration_of(ch: Chain, sig: str) -> dict | None:
    tx = ch.tx(sig)
    if tx is None or (tx.get("meta") or {}).get("err") is not None:
        return None
    evs = events_of(tx)
    mig = next((d for n, d in evs if n == "CompletePumpAmmMigrationEvent"), None)
    if mig is None:
        return {"state": "not a migration"}
    boost = next((d for n, d in evs if n == "InitBoostEvent" and d.get("pool") == mig["pool"]), None)
    pool = next((d for n, d in evs if n == "CreatePoolEvent" and d.get("pool") == mig["pool"]), None)
    quote = mig.get("quote_mint")
    sol = quote in (None, SOL_MINT, "11111111111111111111111111111111")
    return {"state": "migration", "sig": sig, "slot": tx["slot"], "g": float(tx["blockTime"]), "mint": mig["mint"],
            "curve": mig["bonding_curve"], "pool": mig["pool"], "sol_quote": sol,
            "quote_in": mig["sol_amount"], "tokens_in": mig["mint_amount"],
            "boost": boost.get("virtual_quote_reserves") if boost else None,
            "mayhem": bool(pool.get("is_mayhem_mode")) if pool else None}


def cmd_sample(args) -> None:
    ch = Chain()
    allsigs = json.loads((D / "mig_sigs.json").read_text())
    out = D / "sample.jsonl"
    have = jl_load(out)
    done = {r["sig"] for r in have}
    rnd = random.Random(6)
    by = defaultdict(list)
    for s in allsigs:
        if s.get("err") is None and s.get("blockTime"):
            lab = period_of(s["blockTime"])
            if lab:
                by[lab].append(s)
    for lab, a, b in periods():
        xs = sorted(by.get(lab, []), key=lambda s: s["signature"])
        rnd.shuffle(xs)
        got = sum(1 for r in have if r.get("period") == lab and r.get("eligible"))
        for s in xs:
            if got >= args.per:
                break
            if s["signature"] in done:
                continue
            m = migration_of(ch, s["signature"]) or {"state": "unreadable"}
            m.setdefault("sig", s["signature"])
            m["period"] = lab
            m["eligible"] = (m.get("state") == "migration" and m["sol_quote"] and not m.get("mayhem")
                             and (bool(m.get("boost")) or m["g"] < BOOST_START))
            jl_add(out, m)
            got += m["eligible"]
        rows = [r for r in jl_load(out) if r.get("period") == lab]
        c = Counter("eligible" if r["eligible"] else ("Mayhem" if r.get("mayhem") else
                                                      "other quote" if r.get("state") == "migration" and
                                                      not r["sol_quote"] else
                                                      "no BOOST" if r.get("state") == "migration" else r["state"])
                    for r in rows)
        print(f"  {lab:>13}: {dict(c)}", flush=True)


# ------------------------------------------------------------------------------------------------------ coins

def agent_of(ch: Chain, pool: str) -> dict:
    """The boost vault's transactions: the migration (first), the agent's buys (rhythm), their slots and signatures."""
    v = boost_vault(pool, SOL_MINT)
    sigs = sorted((s for s in ch.sigs(v, 200) if s.get("err") is None and s.get("blockTime")), key=order)
    if not sigs:
        return {"buys": []}
    g = float(sigs[0]["blockTime"])
    later = sigs[1:]
    rel = rhythm([s["blockTime"] - g for s in later])
    keep, pool_sigs = set(rel), []
    for s in later:
        r = s["blockTime"] - g
        if r in keep:
            pool_sigs.append({"t": r, "slot": s["slot"], "idx": s.get("transactionIndex"), "sig": s["signature"]})
            keep.discard(r)
    return {"buys": pool_sigs, "mig_slot": sigs[0]["slot"]}


def curve_stretch(ch: Chain, c: dict) -> dict:
    """The curve's trades from the graduation back to the first that leaves the price under STOP_FRAC."""
    sigs = [s for s in ch.sigs(c["curve"], 1000, before=c["sig"]) if s.get("err") is None and s.get("blockTime")]
    sigs.sort(key=order, reverse=True)
    trades, n, stop = [], 0, "start"
    for s in sigs:
        if c["g"] - s["blockTime"] > MAX_BACK_S:
            stop = "time"
            break
        if n >= MAX_CURVE_TX:
            stop = "cap"
            break
        tx = ch.tx(s["signature"])
        n += 1
        if tx is None:
            continue
        bal = balances(tx, c["mint"])
        low = None
        for name, d in events_of(tx):
            if name != "TradeEvent" or d.get("mint") != c["mint"] or not d.get("virtual_token_reserves"):
                continue
            vs, vt = d["virtual_sol_reserves"], d["virtual_token_reserves"]
            frac = (VT_END / vt) ** 2
            lvl = d["sol_amount"] / d["token_amount"] * VT_END ** 2 / (vs * vt) if d["token_amount"] else None
            acct = next((a for a, b in bal.items() if b["owner"] == d["user"]), None)
            trades.append({"t": s["blockTime"] - c["g"], "slot": s["slot"], "buy": bool(d["is_buy"]),
                           "user": d["user"], "sol": d["sol_amount"], "tok": d["token_amount"], "frac": frac,
                           "lvl": lvl, "acct": acct, "post": bal.get(acct, {}).get("post") if acct else None,
                           "signer": keys_of(tx)[0]})
            low = frac if low is None else min(low, frac)
        if low is not None and low < STOP_FRAC:
            stop = "level"
            break
    else:
        if len(sigs) >= 999:
            stop = "page"
    return {"trades": trades, "curve_tx": n, "stop": stop}


def account_moves(ch: Chain, c: dict, acct: str, held: int | None) -> dict:
    """A late buyer's token account after the graduation: sales into the pool, buys there, other drops (moved)."""
    sigs = sorted((s for s in ch.sigs(acct, 100) if s.get("err") is None and s.get("blockTime")), key=order)
    after = [s for s in sigs if s["blockTime"] >= c["g"] and order(s) > (c["slot"], -1)]
    moves, later, unread = [], [], []
    for s in after:
        t = s["blockTime"] - c["g"]
        if t > FETCH_S:
            later.append(t)
            continue
        if len(moves) >= MAX_MOVES:     # a bot churning the pool: the rest are kept as times only
            unread.append(t)
            continue
        tx = ch.tx(s["signature"])
        if tx is None:
            continue
        bal = balances(tx, c["mint"]).get(acct, {"pre": 0, "post": 0})
        if held is None:
            held = bal["pre"]
        kind, tok, sol = "other", bal["pre"] - bal["post"], 0
        for name, d in events_of(tx):
            if name == "SellEvent" and d.get("user_base_token_account") == acct:
                kind, sol = "sell", sol + (d.get("user_quote_amount_out") or d.get("quote_amount_out") or 0)
            elif name == "BuyEvent" and d.get("user_base_token_account") == acct:
                kind, sol = "buy", sol - (d.get("user_quote_amount_in") or d.get("quote_amount_in") or 0)
        if kind == "other" and tok > 0:
            kind = "moved"
        moves.append({"t": t, "slot": s["slot"], "idx": s.get("transactionIndex"), "kind": kind, "tok": tok,
                      "sol": sol, "pool": c["pool"] in keys_of(tx)})
    return {"held": held, "moves": moves, "later": later[:20], "unread": unread, "n_sigs": len(sigs)}


def cmd_coins(args) -> None:
    ch = Chain()
    out = D / "coins.jsonl"
    done = {r["sig"] for r in jl_load(out)}
    # round robin over the periods (in sample order), so a run stopped early leaves them evenly read
    by = defaultdict(list)
    for r in jl_load(D / "sample.jsonl"):
        if r.get("eligible"):
            by[r["period"]].append(r)
    labs = args.only.split(",") if args.only else [p[0] for p in periods()]
    todo = sorted((r for lab in labs for r in by.get(lab, []) if r["sig"] not in done),
                  key=lambda r: (by[r["period"]].index(r), labs.index(r["period"])))
    if args.limit:
        todo = todo[:args.limit]
    print(f"{len(todo)} coins to read", flush=True)
    for i, c in enumerate(todo):
        t0, calls0 = time.time(), ch.calls
        try:
            row = {k: c[k] for k in ("sig", "slot", "g", "mint", "curve", "pool", "period", "boost", "quote_in",
                                     "tokens_in")}
            row["agent"] = agent_of(ch, c["pool"]) if c.get("boost") else {"buys": []}
            cs = curve_stretch(ch, c)
            row.update(cs)
            late = defaultdict(list)
            for tr in cs["trades"]:
                if tr["buy"] and tr["lvl"] is not None and LATE_LO <= tr["lvl"] <= LATE_HI:
                    late[tr["user"]].append(tr)
            wallets, follow = {}, []
            for user, buys in late.items():
                accts = {b["acct"] for b in buys if b["acct"]}
                if not accts:
                    wallets[user] = {"acct": None}
                    continue
                acct = sorted(accts)[0]
                # what the account held after its last curve trade (the trades list is newest first)
                held = next((tr["post"] for tr in cs["trades"] if tr["acct"] == acct and tr["post"] is not None),
                            None)
                if held == 0:           # sold out on the curve: nothing left to sell into the pool
                    wallets[user] = {"acct": acct, "held_curve": 0, "held": 0, "moves": [], "later": [],
                                     "n_sigs": None}
                    continue
                follow.append((held or 0, user, acct))
            # the biggest bags first; past MAX_WALLETS the rest are counted, not followed (their bags are reported)
            for k, (held, user, acct) in enumerate(sorted(follow, reverse=True)):
                if k >= MAX_WALLETS:
                    wallets[user] = {"acct": acct, "held_curve": held, "skipped": True}
                    continue
                wallets[user] = {"acct": acct, "held_curve": held, **account_moves(ch, c, acct, held)}
            row["wallets"] = wallets
        except RuntimeError as exc:
            print(f"  {i + 1}/{len(todo)} skipped: {exc}", flush=True)
            continue
        row["calls"] = ch.calls - calls0
        jl_add(out, row)
        print(f"  {i + 1}/{len(todo)} {c['period']:>13} {utc(c['g'])} curve tx {cs['curve_tx']} ({cs['stop']}), "
              f"late buyers {len(late)}, {row['calls']} calls ({ch.limited} limited so far), {time.time() - t0:.0f} s",
              flush=True)


# ------------------------------------------------------------------------------------------------------ pool

def cmd_pool(args) -> None:
    """Signatures only: the pool's transactions between consecutive agent buys, g to the last agent buy."""
    ch = Chain(args.gap)
    out = D / "pool.jsonl"
    done = {r["sig"] for r in jl_load(out)}
    by = defaultdict(list)
    for r in jl_load(D / "coins.jsonl"):
        if len(r["agent"]["buys"]) >= 20:
            by[r["period"]].append(r)
    rnd = random.Random(6)
    todo = []
    for lab, _a, _b in periods():
        xs = sorted(by.get(lab, []), key=lambda r: r["sig"])
        rnd.shuffle(xs)
        have = sum(1 for x in xs if x["sig"] in done)
        todo += [(x, i < args.decode) for i, x in enumerate(x for x in xs if x["sig"] not in done)
                 if i < args.per_period - have]
    print(f"{len(todo)} pools to read", flush=True)
    for c, decode in todo:
        t0, calls0 = time.time(), ch.calls
        buys = c["agent"]["buys"]
        try:
            txs = []
            anchors = [c["sig"]] + [b["sig"] for b in buys]
            for lo, hi in zip(anchors, anchors[1:]):
                page = ch.sigs(c["pool"], 1000, before=hi, until=lo)
                txs += [{"slot": s["slot"], "idx": s.get("transactionIndex"), "t": s["blockTime"] - c["g"],
                         "ok": s.get("err") is None, "sig": s["signature"]} for s in page]
            agent = {b["sig"] for b in buys}
            txs = [x for x in txs if x["sig"] not in agent]
            row = {"sig": c["sig"], "period": c["period"], "g": c["g"], "mig_slot": c["slot"],
                   "agent": [{"slot": b["slot"], "idx": b["idx"], "t": b["t"]} for b in buys],
                   "txs": [{k: x[k] for k in ("slot", "idx", "t", "ok")} for x in txs]}
            if decode:
                row["near"] = decode_near(ch, c, buys, txs)
        except RuntimeError as exc:
            print(f"  skipped: {exc}", flush=True)
            continue
        jl_add(out, row)
        print(f"  {c['period']:>13} {utc(c['g'])} {len(txs)} pool tx, decoded {decode}, "
              f"{ch.calls - calls0} calls, {time.time() - t0:.0f} s", flush=True)


def decode_near(ch: Chain, c: dict, buys: list[dict], txs: list[dict]) -> list[dict]:
    """Who trades in the 2 slots before each agent buy and the 2 slots after it (side, wallet, SOL)."""
    out = []
    for b in buys:
        near = [x for x in txs if x["ok"] and -2 <= x["slot"] - b["slot"] <= 2
                and (x["slot"], x["idx"] or 0) != (b["slot"], b["idx"] or 0)]
        for x in near:
            tx = ch.tx(x["sig"])
            if tx is None:
                continue
            for name, d in events_of(tx):
                if name in ("BuyEvent", "SellEvent") and d.get("pool") == c["pool"]:
                    sol = d.get("user_quote_amount_in") if name == "BuyEvent" else d.get("user_quote_amount_out")
                    out.append({"agent_t": b["t"], "dslot": x["slot"] - b["slot"],
                                "before": (x["slot"], x["idx"] or 0) < (b["slot"], b["idx"] or 0),
                                "side": "buy" if name == "BuyEvent" else "sell", "user": d.get("user"),
                                "sol": sol, "signer": keys_of(tx)[0]})
    return out


def cmd_q294(_args) -> None:
    """BEFORE THE CUT ONLY: the pool's SOL side after the agent's buy our sale would follow (the first at 294 s or
    later if by 306 s, else the last before 306 s), and what the agent had spent by then. Everyone else's net SOL out
    by then = the SOL side at graduation + the agent's spend - the SOL side then."""
    ch = Chain()
    out = D / "q294.jsonl"
    done = {r["sig"] for r in jl_load(out)}
    for c in jl_load(D / "coins.jsonl"):
        if c["sig"] in done or not c["agent"]["buys"] or c["g"] < BOOST_START:
            continue
        if c["g"] >= CUT:
            continue                         # BLINDING: never read for a coin graduated at or after the cut
        buys = c["agent"]["buys"]
        pick = next((b for b in buys if OUR_SALE_S <= b["t"] <= 306), None)
        pick = pick or ([b for b in buys if b["t"] < 306] or [None])[-1]
        if pick is None:
            continue
        tx = ch.tx(pick["sig"])
        ev = next((d for n, d in events_of(tx) if n == "BoostBuyAndBurnEvent"), None) if tx else None
        if ev is None:
            continue
        q = (ev["real_quote_reserves_after"] + ev["virtual_quote_reserves"]) / 1e9
        spent = (c["boost"] - ev["boost_vault_remaining"]) / 1e9
        jl_add(out, {"sig": c["sig"], "period": c["period"], "t": pick["t"], "q_g": c["quote_in"] / 1e9,
                     "q": q, "agent_spent": spent})
    print(f"{len(jl_load(out))} coins")


def pool_report() -> None:
    """Front-running the agent's rhythm: the pool's transactions per slot just before and after each agent buy,
    against the window's average slot (signatures only); who trades there, for the decoded coins."""
    rows = jl_load(D / "pool.jsonl")
    if not rows:
        return
    print("\nThe pool around the agent's buys (successful transactions a slot, as a multiple of the window's average"
          " slot; offsets in slots from each agent buy)")
    offs = range(-3, 4)
    for name, (a, b) in ERAS.items():
        xs = [r for r in rows if a <= r["g"] < b and len(r["agent"]) >= 20]
        if not xs:
            continue
        ratio, act, n_pairs, cut = defaultdict(list), [], 0, 0
        for r in xs:
            slots = sorted(x["slot"] for x in r["agent"])
            lo, hi = slots[0], slots[-1]
            # a page between two agent buys holds at most 1,000: a full one lost the slots right after the first
            edges = [r["mig_slot"]] + slots
            gaps = Counter(next((i for i, e in enumerate(edges[1:]) if x["slot"] <= e), len(slots)) for x in r["txs"])
            if max(gaps.values() or [0]) >= 990:
                cut += 1
                act.append(sum(1 for x in r["txs"] if x["ok"]))
                continue
            per = Counter(x["slot"] for x in r["txs"] if x["ok"] and lo <= x["slot"] <= hi)
            base = sum(per.values()) / (hi - lo + 1)
            act.append(sum(1 for x in r["txs"] if x["ok"]))
            if base <= 0:
                continue
            for d in offs:
                ratio[d].append(st.mean(per.get(s + d, 0) for s in slots) / base)
            n_pairs += len(slots)
        line = ", ".join(f"{d:+d}: {st.mean(ratio[d]):.2f}" for d in offs if ratio[d])
        print(f"  {name} ({len(xs)} pools, {cut} left out with a full page; {n_pairs} agent buys; median "
              f"{st.median(act):.0f} successful pool transactions from g to the last agent buy a coin): {line}")
    near = [(r, x) for r in rows for x in r.get("near") or []]
    if near:
        print("  decoded (2 slots either side of each agent buy):")
        for name, (a, b) in ERAS.items():
            xs = [(r, x) for r, x in near if a <= r["g"] < b]
            if not xs:
                continue
            n_agent = sum(len(r["agent"]) for r in rows if a <= r["g"] < b and r.get("near") is not None)
            pre_buys = [(r["sig"], x) for r, x in xs if x["before"] and x["side"] == "buy"]
            flips = 0
            for sig, x in pre_buys:
                flips += any(y["user"] == x["user"] and y["side"] == "sell" and not y["before"]
                             and y["agent_t"] == x["agent_t"] for r2, y in xs if r2["sig"] == sig)
            print(f"    {name}: {n_agent} agent buys; other buys in the 2 slots before {len(pre_buys)} "
                  f"({sum(x['sol'] or 0 for _, x in pre_buys) / 1e9:.2f} SOL), of which the same wallet sold in the 2 "
                  f"slots after: {flips}; sells in the 2 slots after "
                  f"{sum(1 for _, x in xs if not x['before'] and x['side'] == 'sell')}")


def q294_report(stats: list[dict]) -> None:
    rows = {r["sig"]: r for r in jl_load(D / "q294.jsonl")}
    if not rows:
        return
    print("\nBefore the cut only: everyone's net SOL out of the pool by our sale (q294), and the late buyers' share")
    by = defaultdict(list)
    for s in stats:
        r = rows.get(s["sig"])
        if r is None or s["g"] >= CUT:
            continue
        everyone = r["q_g"] + r["agent_spent"] - r["q"]
        by[s["period"]].append((everyone, s["late_out_294"], r["agent_spent"], r["q"]))
    for lab, _a, _b in periods():
        xs = by.get(lab)
        if xs:
            print(f"  {lab:>13}: {len(xs)} coins; agent spent {st.mean(x[2] for x in xs):.1f}, everyone else took "
                  f"{st.mean(x[0] for x in xs):.1f} net (late buyers {st.mean(x[1] for x in xs):.1f}, the rest "
                  f"{st.mean(x[0] - x[1] for x in xs):.1f}); SOL side mean {st.mean(x[3] for x in xs):.1f}")
    allx = [x for xs in by.values() for x in xs]
    print(f"  all: {len(allx)} coins; everyone else {st.mean(x[0] for x in allx):.1f}, late buyers "
          f"{st.mean(x[1] for x in allx):.1f}; the SOL side's mean {st.mean(x[3] for x in allx):.1f} (sets the cost of "
          "each extra SOL sold before our sale: 2 x SOL side / 84.99^2 / 0.88 points)")


# ------------------------------------------------------------------------------------------------------ report

def coin_stats(r: dict) -> dict:
    """One coin's crowd numbers (mechanism only: counts, SOL flows, times). SOL out is net of the same wallets' pool
    buys before that time: what they took from the pool (negative: they put SOL in)."""
    agent = r["agent"]["buys"]
    agent_t = [b["t"] for b in agent]
    agent_slots = sorted(b["slot"] for b in agent)
    late_buys = [t for t in r["trades"] if t["buy"] and t["lvl"] is not None and LATE_LO <= t["lvl"] <= LATE_HI]
    s = {"sig": r["sig"], "period": r["period"], "g": r["g"], "n_agent": len(agent_t), "stop": r["stop"],
         "n_late": len(r["wallets"]), "sol_late": sum(t["sol"] for t in late_buys) / 1e9,
         "n_hold": 0, "n_bt": 0, "sol_bt_in": 0.0, "late_out_294": 0.0, "late_out_360": 0.0, "bt_out_294": 0.0,
         "bt_out_360": 0.0, "late_sold_294": 0.0, "pool_in_294": 0.0, "n_pool_buy": 0, "n_moved": 0,
         "sale_t": [], "sale_sol": [], "sale_agent_n": [], "after_agent": 0, "in_span": 0, "exp_after": 0.0,
         "bt_users": [], "bt_sol_in": [], "bt_net": [], "tok_held": 0, "tok_out_294": 0, "bag_pct": 0.0,
         "net_tok_pct": 0.0, "buy_span": 0, "buy_before": 0, "exp_before": 0.0}
    span = (agent_slots[-1] - agent_slots[0]) if len(agent_slots) > 1 else 0
    s["n_skipped"], s["skipped_tok"], s["late_tok"] = 0, 0, 0
    for user, w in r["wallets"].items():
        if not w.get("acct"):
            continue
        s["late_tok"] += w.get("held_curve") or 0
        s["n_hold"] += (w.get("held_curve") or w.get("held") or 0) > 0
        if w.get("skipped"):
            s["n_skipped"] += 1
            s["skipped_tok"] += w.get("held_curve") or 0
            continue
        sol_in = sum(t["sol"] for t in late_buys if t["user"] == user) / 1e9
        held = w.get("held") or 0
        moves = [m for m in w.get("moves") or [] if m["t"] <= WINDOW_S]
        bought = sum(-m["tok"] for m in moves if m["kind"] == "buy")
        out_tok = sum(m["tok"] for m in moves if m["kind"] in ("sell", "moved") and m["tok"] > 0)

        def net(lim: float) -> float:
            return sum(m["sol"] for m in moves if m["kind"] in ("sell", "buy") and m["t"] < lim) / 1e9

        s["late_out_294"] += net(OUR_SALE_S)
        s["late_out_360"] += net(WINDOW_S + 1)
        s["late_sold_294"] += sum(m["sol"] for m in moves if m["kind"] == "sell" and m["t"] < OUR_SALE_S) / 1e9
        s["pool_in_294"] -= sum(m["sol"] for m in moves if m["kind"] == "buy" and m["t"] < OUR_SALE_S) / 1e9
        s["n_pool_buy"] += any(m["kind"] == "buy" for m in moves)
        for m in moves:                 # their pool buys just before an agent buy (front-running its rhythm)
            if m["kind"] == "buy" and span and agent_slots[0] - 2 <= m["slot"] <= agent_slots[-1]:
                s["buy_span"] += 1
                s["buy_before"] += any(0 <= a - m["slot"] <= 2 for a in agent_slots)
                s["exp_before"] += min(1.0, 3 * len(agent_slots) / (span + 3))
        # tokens (no prices): what the wallet held at graduation plus its pool buys before 294 s, and how much of it
        # left the account before 294 s
        own = held + sum(-m["tok"] for m in moves if m["kind"] == "buy" and m["t"] < OUR_SALE_S)
        gone = sum(m["tok"] for m in moves if m["kind"] in ("sell", "moved") and m["tok"] > 0 and m["t"] < OUR_SALE_S)
        s["tok_held"] += max(own, 0)
        s["tok_out_294"] += min(gone, max(own, 0))
        # net tokens pushed into the pool before 294 s (sold or moved, less bought there), % of the pool's tokens at
        # graduation: what moves our exit price (each 1% lowers it ~2%), and it needs no price
        net_tok = sum(m["tok"] for m in moves if m["kind"] in ("sell", "moved", "buy") and m["t"] < OUR_SALE_S)
        s["net_tok_pct"] += 100 * net_tok / r["tokens_in"] if r.get("tokens_in") else 0.0
        if held + bought <= 0 or out_tok < SOLD_HALF * (held + bought):
            continue
        s["n_bt"] += 1
        s["bt_users"].append(user)
        s["sol_bt_in"] += sol_in
        s["bt_out_294"] += net(OUR_SALE_S)
        s["bt_out_360"] += net(WINDOW_S + 1)
        s["n_moved"] += any(m["kind"] == "moved" for m in moves)
        for m in moves:
            if m["kind"] != "sell":
                continue
            s["sale_t"].append(m["t"])
            s["sale_sol"].append(m["sol"] / 1e9)
            s["sale_agent_n"].append(sum(1 for a in agent_t if a <= m["t"]))
            if span and agent_slots[0] <= m["slot"] <= agent_slots[-1]:
                s["in_span"] += 1
                s["after_agent"] += any(0 <= m["slot"] - a <= 2 for a in agent_slots)
                s["exp_after"] += min(1.0, 3 * len(agent_slots) / (span + 1))
        s["bt_sol_in"].append(sol_in)
        s["bt_net"].append(net(WINDOW_S + 1))
    s["tok_share_294"] = s["tok_out_294"] / s["tok_held"] if s["tok_held"] else 0.0
    # every late buyer's bag at graduation (the followed and the rest), % of the pool's tokens then
    s["bag_pct"] = 100 * s["late_tok"] / r["tokens_in"] if r.get("tokens_in") else 0.0
    return s


def boot(vals: list[float], f=st.mean, n: int = 2000, seed: int = 6) -> tuple[float, float]:
    rnd = random.Random(seed)
    if len(vals) < 2:
        return float("nan"), float("nan")
    xs = sorted(f([rnd.choice(vals) for _ in vals]) for _ in range(n))
    return xs[int(0.05 * n)], xs[int(0.95 * n) - 1]


def wq(xs: list[float], ws: list[float], p: float) -> float:
    """A weighted quantile."""
    if not xs or sum(ws) <= 0:
        return float("nan")
    pairs = sorted(zip(xs, ws))
    tot, acc = sum(w for _, w in pairs), 0.0
    for x, w in pairs:
        acc += w
        if acc >= p * tot:
            return x
    return pairs[-1][0]


ERAS = {"Jul14-20 (no BOOST)": (START, BOOST_START), "Jul21-Aug28": (BOOST_START, CUT - 7 * DAY * 7),
        "Aug29-Oct1": (CUT - 7 * DAY * 7, CUT - 7 * DAY * 2), "Oct3-16 (F)": (CUT - 7 * DAY * 2, CUT),
        "Oct17-Nov6*": (CUT, CUT + 21 * DAY)}
KEYS = ("n_late", "n_hold", "sol_late", "n_bt", "sol_bt_in", "bag_pct", "tok_share_294", "net_tok_pct",
        "late_out_294",
        "bt_out_294", "late_out_360", "late_sold_294", "pool_in_294")


def group_line(xs: list[dict]) -> list[str]:
    sale_t = [t for x in xs for t in x["sale_t"]]
    sale_w = [max(w, 0) for x in xs for w in x["sale_sol"]]
    agn = [n for x in xs for n in x["sale_agent_n"]]
    early = sum(w for x in xs for t, w in zip(x["sale_t"], x["sale_sol"]) if t < OUR_SALE_S and w > 0)
    inspan = sum(x["in_span"] for x in xs)

    def m(k: str) -> float:
        return st.mean(x[k] for x in xs)

    return [str(len(xs)), f"{m('n_agent'):.0f}", f"{m('n_late'):.1f}", f"{m('n_hold'):.1f}", f"{m('sol_late'):.1f}",
            f"{m('n_bt'):.1f}", f"{m('sol_bt_in'):.2f}", f"{m('late_out_294'):.2f}", f"{m('bt_out_294'):.2f}",
            f"{m('late_out_360'):.2f}", f"{wq(sale_t, sale_w, 0.5):.0f}" if sale_t else "-",
            f"{100 * early / sum(sale_w):.0f}" if sum(sale_w) else "-", f"{st.median(agn):.0f}" if agn else "-",
            f"{m('n_pool_buy'):.1f}",
            f"{sum(x['after_agent'] for x in xs)}/{inspan} ({sum(x['exp_after'] for x in xs):.0f})" if inspan else "-",
            f"{sum(x['buy_before'] for x in xs)}/{sum(x['buy_span'] for x in xs)} "
            f"({sum(x['exp_before'] for x in xs):.0f})" if sum(x['buy_span'] for x in xs) else "-"]


def cmd_report(_args) -> None:
    rows = jl_load(D / "coins.jsonl")
    stats = [coin_stats(r) for r in rows]
    by = defaultdict(list)
    for s in stats:
        by[s["period"]].append(s)
    print(f"{len(rows)} coins read; curve stretch stops: {dict(Counter(s['stop'] for s in stats))}; "
          f"calls a coin median {st.median([r.get('calls', 0) for r in rows]):.0f}")
    tot = sum(s["late_tok"] for s in stats)
    print(f"late buyers not followed (past the {MAX_WALLETS} biggest bags): {sum(s['n_skipped'] for s in stats)} "
          f"wallets on {sum(1 for s in stats if s['n_skipped'])} coins, "
          f"{100 * sum(s['skipped_tok'] for s in stats) / tot if tot else 0:.1f}% of the late buyers' tokens")
    hdr = ("period", "coins", "agent", "late", "holding", "SOL late", "BT", "BT SOL in", "late<294", "BT<294",
           "late<360", "sale t", "<294 %", "agent n", "pool buy", "after agent", "buy before")
    print("\nMeans a coin. late: wallets with a curve buy at 80-100% of the graduation price in the last stretch;"
          "\nholding: of them, still holding at graduation; BT: sold half+ by g+360 s; <294 / <360: SOL the late"
          "\nbuyers (or the BTs) took out of the pool before g+294 s / by g+360 s, net of their own pool buys;"
          "\nsale t: the BTs' SOL-weighted median sale second; <294 %: their sale SOL before 294 s; agent n: agent"
          "\nbuys done at the median sale; after agent: BT sales 0-2 slots after an agent buy (expected if random);"
          "\nbuy before: late buyers' pool buys 0-2 slots before an agent buy (expected if random)")
    print(" | ".join(f"{h:>9}" for h in hdr))
    for lab, _a, _b in periods():
        if by.get(lab):
            print(" | ".join(f"{c:>9}" for c in [lab] + group_line(by[lab])))
    print("\nEras pooled")
    era_rows = {name: [s for s in stats if a <= s["g"] < b] for name, (a, b) in ERAS.items()}
    for name, xs in era_rows.items():
        if xs:
            print(" | ".join(f"{c:>9}" for c in [name[:9]] + group_line(xs)) + f"   {name}")
    print("\nEra means a coin, 90% interval (coins resampled)")
    for k in KEYS:
        parts = []
        for name, xs in era_rows.items():
            v = [x[k] for x in xs]
            if v:
                lo, hi = boot(v)
                parts.append(f"{name.split(' ')[0]} {st.mean(v):.2f} [{lo:.2f}, {hi:.2f}]")
        print(f"  {k:>13}: " + "; ".join(parts))
    print("\nChange from F's weeks (Oct 3-16), a coin (90%, both sides resampled)")
    rnd = random.Random(7)
    for k in ("net_tok_pct", "late_out_294", "n_bt", "n_late", "n_hold", "sol_bt_in", "tok_share_294",
              "bag_pct"):
        base = [x[k] for x in era_rows["Oct3-16 (F)"]]
        for name in ("Jul21-Aug28", "Aug29-Oct1", "Oct17-Nov6*"):
            v = [x[k] for x in era_rows[name]]
            if len(v) > 1 and len(base) > 1:
                d = sorted(st.mean([rnd.choice(v) for _ in v]) - st.mean([rnd.choice(base) for _ in base])
                           for _ in range(2000))
                print(f"  {k} {name} minus Oct3-16: {st.mean(v) - st.mean(base):+.2f} [{d[100]:+.2f}, {d[1899]:+.2f}]")
    print("\nAfter the cut against every BOOST coin before it (Jul 21 - Oct 16), a coin (90%, both resampled)")
    pre_all = [x for x in stats if BOOST_START <= x["g"] < CUT]
    post = era_rows["Oct17-Nov6*"]
    for k in ("net_tok_pct", "tok_share_294", "late_out_294", "n_bt", "n_late", "n_hold", "sol_late", "sol_bt_in",
              "bag_pct"):
        v, base = [x[k] for x in post], [x[k] for x in pre_all]
        if len(v) > 1 and len(base) > 1:
            d = sorted(st.mean([rnd.choice(v) for _ in v]) - st.mean([rnd.choice(base) for _ in base])
                       for _ in range(2000))
            print(f"  {k}: before {st.mean(base):.2f} (median {st.median(base):.2f}), after {st.mean(v):.2f} (median "
                  f"{st.median(v):.2f}); after minus before {st.mean(v) - st.mean(base):+.2f} "
                  f"[{d[100]:+.2f}, {d[1899]:+.2f}]")
    # repeat wallets: the same BOOST trader on more than one sampled coin
    seen = defaultdict(set)
    for s in stats:
        for u in s["bt_users"]:
            seen[u].add(s["period"])
    coins_of = Counter(u for s in stats for u in s["bt_users"])
    print("\nRepeat BOOST traders (on 2+ sampled coins): "
          f"{sum(1 for n in coins_of.values() if n >= 2)} of {len(coins_of)} wallets")
    for name, xs in era_rows.items():
        inst = [u for x in xs for u in x["bt_users"]]
        if inst:
            rep = sum(1 for u in inst if coins_of[u] >= 2)
            print(f"  {name}: {len(inst)} BT instances, {rep} by a repeat wallet ({100 * rep / len(inst):.0f}%)")
    top = coins_of.most_common(8)
    print("  most seen: " + ", ".join(f"{u[:6]} {n} coins ({' '.join(sorted(seen[u]))})" for u, n in top))
    pool_report()
    q294_report(stats)
    # the copycats' own result: before the cut only (BLINDING)
    pre = [s for s in stats if BOOST_START <= s["g"] < CUT]
    sin = sum(sum(s["bt_sol_in"]) for s in pre)
    snet = sum(sum(s["bt_net"]) for s in pre)
    if sin:
        print(f"\nBefore the cut only ({len(pre)} coins): the BTs paid {sin:.1f} SOL on the curve at 80-100% and took "
              f"{snet:.1f} SOL net out of the pool by g+360 s ({100 * (snet / sin - 1):+.1f}%; fees, earlier buys "
              "and moved tokens not counted). After the cut: not computed (BLINDING).")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("sigs")
    p = sub.add_parser("sample")
    p.add_argument("--per", type=int, default=10)
    p = sub.add_parser("coins")
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--only", default="", help="periods to read, round robin in this order (comma-separated)")
    p = sub.add_parser("pool")
    p.add_argument("--per-period", type=int, default=4)
    p.add_argument("--decode", type=int, default=2)
    p.add_argument("--gap", type=float, default=GAP_S, help="seconds between calls (slower when another step runs)")
    sub.add_parser("q294")
    sub.add_parser("report")
    args = ap.parse_args()
    D.mkdir(parents=True, exist_ok=True)
    {"sigs": cmd_sigs, "sample": cmd_sample, "coins": cmd_coins, "pool": cmd_pool, "q294": cmd_q294,
     "report": cmd_report}[args.cmd](args)


if __name__ == "__main__":
    main()
