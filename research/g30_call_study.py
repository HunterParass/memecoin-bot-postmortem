"""Can the pool's first 30 s call the hybrid exit better than "1.1x the graduation price"? (Nov 8, G30_CALL)

The hybrid exit (memebot/portfolio/exits.py, Ideas #265) looks once, ~30 s after graduation: a coin under 1.1x the
nominal graduation price is sold, the rest is held to the ~300 s sale. This reads what else the pool shows by g+30
(how many trades, failed ones, snipers in the first slots, the SOL that came in net of the buyback agent) on F's own
graduated rule buys (research/shadow_oct16.csv, Sept 25 - Oct 16: already-read exploratory data) from the public RPC,
and asks whether any of it picks the ~300 s jackpots better than the price alone. The write-up:
research/G30_CALL_NOV08.md.

DATA (public RPC, read-only, one request every GAP_S; the migration and the pool found from the mint alone)
  collect  for each coin, 5+ requests: the boost vault's signatures (the migration is its first successful one, then
           the agent's buys), the pool's signatures between the migration and the agent's buy after g+33 (the pool's
           first 30 s: counts, failures, timing; no signers; busy pools take several pages of 1,000), the migration
           transaction (the pool's opening reserves from its token balances), the last pool transaction at or
           before g+30 (the reserves then: the price the hybrid judges) and the agent's buy our sale lands on
           (~294-306 s; the reserves before it: the ~300 s sale's price).
           Coins in a fixed random order (seed 30), so a run stopped early is a random sample of the period.
  deep     for a few coins, every pool transaction in g..g+30 decoded (PumpSwap Buy/SellEvents, as research/
           mev_probe.py reads them): distinct buyers, buy and sell SOL, the share through programs other than
           PumpSwap itself (trading apps, routers, bots), snipers (bought in the migration's slot or the next two)
           and how much they dumped by g+30.
  report   the tables.

FIXED BEFORE ANY RESULT WAS COMPUTED (the rules, the metric, the sets; see the write-up's section 2)
  price    (pool SOL + 17.584505 virtual) / pool tokens, as the bot prices a pool; x30 = price at g+30 over the
           nominal graduation price (GRAD_PRICE_SOL), the hybrid's own variable. p300 = the price before the agent's
           buy at 294-306 s (our sale lands 1-3 s after it, after the crowd sells into it).
  entry    GRAD_PRICE_SOL x the replay's fill (buy_fill_frac; F's median 0.893 when the export lacks it).
  metric   points a graduated buy against the plain 300 s sale: (p_exit - p300) / entry x 100 (0 for a held coin);
           the same sale costs on both sides, so prices only. Bootstrap 90% intervals over coins (2000 draws, seed 1).
  rules    today's H0: hold if x30 >= 1.1. Candidates, all judged at g+30:
             price only     hold if x30 >= X, X in 1.0 / 1.05 / 1.1 / 1.2
             price and flow hold if x30 >= X and n30 >= the training set's q-quantile of n30, q in 0.33 / 0.5 / 0.67
             flow only      hold if n30 >= that quantile
             price or flow  hold if x30 >= X or n30 >= that quantile
             net SOL        hold if net buyer SOL (agent left out) >= S, S in 0 / 2 / 5 / 10 SOL
           n30 = successful pool transactions in g..g+30 that aren't the agent's.
  walk-fwd pick the best mean on the training set, report it on the test set next to H0 with the paired difference
           and its 90% interval. Primary split: train Sept 25 - Oct 8, test Oct 9 - 16. Secondary (the topic's):
           train Sept 25 - Oct 1 (shadow_oct2's week), test Oct 2 - 16 (F). A candidate "beats H0" only if its
           out-of-sample paired difference has a 90% interval above 0.
  jackpot  p300 >= 3x entry (research/hybrid_exit_study.py) and >= 2x (test C's bar); how many each rule keeps.

BLINDING: coins graduated before 2026-10-17 00:00 UTC only (the script refuses later rows); F is already-read data.

  python research/g30_call_study.py collect [--hours 3] [--gap 3.4]
  python research/g30_call_study.py deep --coins 12 [--hours 2]
  python research/g30_call_study.py report
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import statistics as st
import struct
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))
import margin_study as ms  # noqa: E402

from memebot.constants import PUMP_AMM_PROGRAM, PUMP_PROGRAM, SOL_MINT, TOKEN_PROGRAM  # noqa: E402
from memebot.data.pool_price import canonical_pool  # noqa: E402
from memebot.data.solana_rpc import derive_ata, derive_pda  # noqa: E402
from memebot.strategy.boost import GRAD_PRICE_SOL  # noqa: E402

D = ROOT / "data" / "g30_call"
RPC_URL = "https://api.mainnet-beta.solana.com"
CUT = datetime(2026, 10, 17, tzinfo=timezone.utc).timestamp()
SPLIT_PRIMARY = datetime(2026, 10, 9, tzinfo=timezone.utc).timestamp()
SPLIT_TOPIC = datetime(2026, 10, 2, tzinfo=timezone.utc).timestamp()
BOOST_SOL = 17.584505          # the pool's virtual SOL (research/BOOST_MONITOR_OCT26.md): in every pool price
AGENT_BUY_SOL = BOOST_SOL / 29  # the agent's ~0.606 SOL a buy (used only to take its buys out of the net flow)
JUDGE_S, SALE_LO, SALE_HI = 30.0, 294.0, 306.0
FILL_DEFAULT = 0.893
SNIPE_SLOTS = 2
MAX_PAGES = 4                  # signature pages a pool (1,000 each); past that n30 is a lower bound
DEEP_MAX_TX = 250              # deep reads skip busier pools (the shared RPC)
TX_OPTS = {"encoding": "json", "maxSupportedTransactionVersion": 1, "commitment": "confirmed"}
BASE_PROGRAMS = {PUMP_PROGRAM, PUMP_AMM_PROGRAM, "ComputeBudget111111111111111111111111111111",
                 "11111111111111111111111111111111", TOKEN_PROGRAM, "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb",
                 "ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL", "MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr",
                 "Memo1UhkJRfHyvLMcVucJwxXeuD728EqVDDwQDxFMNo", "pfeeUxB6jkeY1Hxd7CsFCAjcbHA9rWtchMGdZ6VojVZ"}
# Programs seen at the top level of pool trades, best-effort names (REPORTED, from public explorers; unverified
# here). Anything else is printed by address.
PROGRAM_NAMES = {"JUP6LkbZbjS1jKKwapdHNy74zcZ3tLUZoi5QNyVTaV4": "Jupiter v6",
                 "BSfD6SHZigAfDWSjzD5Q41jw8LmKwtmjskPH9XW1mrRW": "Photon",
                 "b1oomGGqPKGD6errbyfbVMBuzSC8WtAAYo8MwNafWW1": "Bloom",
                 "MaestroAAe9ge5HTc64VbBQZ6fP77pwvrhM8i1XWSAx": "Maestro",
                 "6m2CDdhRgxpH4WjvdzxAYbGxwdGUz5MziiL5jek2kBma": "OKX DEX",
                 "BANANAjs7FJiPQqJTGFzkZJndT9o7UmKiYYGaJz6frGu": "Banana Gun"}
X_LEVELS, Q_LEVELS, S_LEVELS = (1.0, 1.05, 1.1, 1.2), (0.33, 0.5, 0.67), (0.0, 2.0, 5.0, 10.0)
H0 = ("price", 1.1, None)
BOOT, SEED = 2000, 1


def utc(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def jl_load(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text().splitlines() if x.strip()] if path.exists() else []


def jl_add(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as fh:
        fh.write(json.dumps(row) + "\n")


# ------------------------------------------------------------------------------------------------------ the RPC

class Chain:
    """The public RPC, one call every `gap` s (20 agents share it: 0.3 a second or less each), backing off on 429."""

    def __init__(self, gap: float) -> None:
        self.http = httpx.Client(timeout=40.0)
        self.gap, self.last, self.calls, self.limited = gap, 0.0, 0, 0

    def call(self, method: str, params: list):
        for attempt in range(40):
            wait = self.last + self.gap - time.time()
            if wait > 0:
                time.sleep(wait)
            self.last = time.time()
            self.calls += 1
            try:
                r = self.http.post(RPC_URL, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
                d = r.json() if r.status_code != 429 else {"error": {"code": 429}}
            except (httpx.HTTPError, ValueError) as exc:
                print(f"   ({method}: {type(exc).__name__}; retrying)", flush=True)
                time.sleep(5.0)
                continue
            err = d.get("error")
            if err is None:
                return d.get("result")
            if err.get("code") in (429, -32005, -32429):
                self.limited += 1
                time.sleep(10.0 + 5.0 * min(attempt, 6) + random.random() * 5.0)   # back off, as asked
                continue
            if err.get("code") == 413:
                self.limited += 1
                time.sleep(60.0)
                continue
            raise RuntimeError(f"{method}: {err}")
        raise RuntimeError(f"{method}: gave up")

    def tx(self, sig: str) -> dict | None:
        return self.call("getTransaction", [sig, TX_OPTS])

    def sigs(self, address: str, limit: int = 1000, before: str | None = None, until: str | None = None) -> list:
        opts: dict = {"limit": limit, "commitment": "confirmed"}
        if before:
            opts["before"] = before
        if until:
            opts["until"] = until
        return self.call("getSignaturesForAddress", [address, opts]) or []


def boost_vault(pool: str) -> str:
    """The pool's boost vault: the WSOL account of the PDA ["boost_vault", pool] (research/quote_boost_study.py)."""
    return derive_ata(derive_pda([b"boost_vault", pool], PUMP_AMM_PROGRAM), SOL_MINT, TOKEN_PROGRAM)


def order(s: dict) -> tuple:
    return (s.get("slot") or 0, s.get("transactionIndex") if s.get("transactionIndex") is not None else 10**9)


def keys_of(tx: dict) -> list[str]:
    msg = tx["transaction"]["message"]
    loaded = (tx.get("meta") or {}).get("loadedAddresses") or {}
    return list(msg["accountKeys"]) + list(loaded.get("writable") or []) + list(loaded.get("readonly") or [])


def pool_reserves(tx: dict, pool: str, mint: str, which: str) -> tuple[float, float] | None:
    """(SOL, tokens) the pool's two vaults held before ("pre") or after ("post") this transaction, from its token
    balances; None when the transaction doesn't touch both vaults."""
    sol = tok = None
    for b in (tx.get("meta") or {}).get(f"{which}TokenBalances") or []:
        if b.get("owner") != pool:
            continue
        amt = float((b.get("uiTokenAmount") or {}).get("uiAmount") or 0.0)
        if b.get("mint") == SOL_MINT:
            sol = amt
        elif b.get("mint") == mint:
            tok = amt
    return (sol, tok) if sol is not None and tok is not None else None


def price_x(res: tuple[float, float] | None) -> float | None:
    """The pool price as a multiple of the nominal graduation price, virtual SOL included (the bot's level)."""
    if not res or res[1] <= 0:
        return None
    return (res[0] + BOOST_SOL) / res[1] / GRAD_PRICE_SOL


# ------------------------------------------------------------------------------------------------------ the coins

def f_coins() -> list[dict]:
    """F's graduated rule buys (shadow_oct16.csv carries shadow_oct2's week too), with the export's results."""
    out = []
    with (ROOT / "research/shadow_oct16.csv").open() as fh:
        for r in csv.DictReader(fh):
            if r["bought_by_rule"] != "True" or r["graduated"] != "True":
                continue
            t = datetime.strptime(r["time_utc"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp()
            g = t + float(r["minutes_to_graduation"]) * 60.0
            if g >= CUT:
                raise SystemExit("a coin graduated at or after the cut: refusing (blinding)")
            out.append({"mint": r["mint"], "symbol": r["symbol"], "trigger_t": t, "g_export": g,
                        "fill": float(r["buy_fill_frac"]) if r["buy_fill_frac"] else None,
                        "ret": float(r["ret_pct"]) if r["ret_pct"] else None,
                        "policy_ret": float(r["policy_ret_pct"]) if r["policy_ret_pct"] else None})
    rnd = random.Random(30)
    rnd.shuffle(out)
    return out


def collect_one(ch: Chain, c: dict) -> dict:
    mint = c["mint"]
    pool = canonical_pool(mint)
    row = {"mint": mint, "pool": pool, "g_export": c["g_export"]}
    # the first SUCCESSFUL vault transaction is the migration (a failed attempt can come first and touch no pool)
    vs = sorted((s for s in ch.sigs(boost_vault(pool), 120) if s.get("blockTime") and s.get("err") is None),
                key=order)
    if not vs:
        return {**row, "state": "no vault history"}
    mig = vs[0]
    g = float(mig["blockTime"])
    if abs(g - c["g_export"]) > 900:
        return {**row, "state": f"migration time off by {g - c['g_export']:.0f} s"}
    agent = [{"t": s["blockTime"] - g, "slot": s["slot"], "sig": s["signature"]} for s in vs[1:]]
    anchor = next((a for a in agent if a["t"] >= JUDGE_S + 3), None)
    if anchor is None:
        return {**row, "state": "no agent buy after g+33"}
    # busy pools see 1,000+ transactions (most failed) in their first 30 s: page back to the migration
    sigs, before, truncated = [], anchor["sig"], True
    for _ in range(MAX_PAGES):
        page = ch.sigs(pool, 1000, before=before, until=mig["signature"])
        sigs += page
        if len(page) < 1000:
            truncated = False
            break
        before = page[-1]["signature"]
    tl = [{"t": (s.get("blockTime") or g) - g, "slot": s["slot"], "idx": s.get("transactionIndex"),
           "ok": s.get("err") is None, "sig": s["signature"]} for s in sigs]
    tl.sort(key=lambda s: (s["slot"], s["idx"] if s["idx"] is not None else 10**9))
    row["res0"] = pool_reserves(ch.tx(mig["signature"]) or {}, pool, mint, "post")
    if row["res0"] is None and tl and not truncated:
        # pump.fun sometimes funds the vault in one transaction and creates the pool in another (the same second):
        # then the vault's first transaction isn't in the pool's history, the page ran back to the pool's creation,
        # and that oldest transaction is the migration
        first = tl[0]
        row["res0"] = pool_reserves(ch.tx(first["sig"]) or {}, pool, mint, "post")
        if row["res0"] is not None:
            g = first["t"] + g
            mig = {"signature": first["sig"], "slot": first["slot"]}
            tl = tl[1:]
            for s in tl:
                s["t"] = s["t"] + float(vs[0]["blockTime"]) - g
            agent = [{**a, "t": a["t"] + float(vs[0]["blockTime"]) - g} for a in agent if a["sig"] != first["sig"]
                     and (a["slot"], 0) >= (first["slot"], 0)]
    agent_sigs = {a["sig"] for a in agent}
    tl = [s for s in tl if s["sig"] not in agent_sigs]
    row.update(g=g, mig_sig=mig["signature"], mig_slot=mig["slot"], agent=agent, truncated=truncated)
    win = [s for s in tl if s["t"] <= JUDGE_S]
    row.update(n30=sum(s["ok"] for s in win), n30_fail=sum(not s["ok"] for s in win),
               n_snipe=sum(1 for s in win if s["ok"] and s["slot"] <= mig["slot"] + SNIPE_SLOTS),
               n_snipe_fail=sum(1 for s in win if not s["ok"] and s["slot"] <= mig["slot"] + SNIPE_SLOTS),
               n_0_10=sum(1 for s in win if s["ok"] and s["t"] < 10), n_10_20=sum(1 for s in win if s["ok"] and
                                                                                 10 <= s["t"] < 20),
               t_first=min((s["t"] for s in win if s["ok"]), default=None),
               n_agent30=sum(1 for a in agent if a["t"] <= JUDGE_S), win=[(s["t"], s["slot"], s["ok"]) for s in win],
               sigs30=[s["sig"] for s in win if s["ok"]])
    last = next((s for s in reversed(win) if s["ok"]), None)
    if last is None:
        row["res30"] = row["res0"]        # nobody traded: the pool stands where it opened (the agent aside)
    else:
        row["res30"] = pool_reserves(ch.tx(last["sig"]) or {}, pool, mint, "post")
    sale = [a for a in agent if SALE_LO <= a["t"] <= SALE_HI] or sorted(agent, key=lambda a: abs(a["t"] - 300))[:1]
    if not sale:
        return {**row, "state": "no agent buy near 300 s"}
    stx = ch.tx(sale[0]["sig"]) or {}
    row.update(sale_t=sale[0]["t"], res300_pre=pool_reserves(stx, pool, mint, "pre"),
               res300_post=pool_reserves(stx, pool, mint, "post"))
    row["state"] = "ok" if row["res0"] and row["res30"] and row["res300_pre"] else "reserves unreadable"
    return row


def cmd_collect(args) -> None:
    ch = Chain(args.gap)
    out = D / "coins.jsonl"
    done = {r["mint"] for r in jl_load(out)}
    coins = [c for c in f_coins() if c["mint"] not in done]
    t_end = time.time() + args.hours * 3600
    print(f"{len(done)} coins done, {len(coins)} to go; running {args.hours} h at one request / {args.gap} s")
    for k, c in enumerate(coins):
        if time.time() > t_end:
            break
        try:
            row = collect_one(ch, c)
        except RuntimeError as exc:
            row = {"mint": c["mint"], "state": f"error: {exc}"[:200]}
        row.update(fill=c["fill"], ret=c["ret"], policy_ret=c["policy_ret"], symbol=c["symbol"])
        jl_add(out, row)
        if (k + 1) % 10 == 0:
            n_ok = sum(1 for r in jl_load(out) if r.get("state") == "ok")
            print(f"  {k + 1} read ({n_ok} ok of {len(done) + k + 1}); {ch.calls} calls, {ch.limited} limited",
                  flush=True)
    print(f"done: {ch.calls} calls, {ch.limited} rate-limited")


# ------------------------------------------------------------------------------------------------------ deep reads

def amm_trades(tx: dict) -> list[dict]:
    """PumpSwap Buy/SellEvents of a transaction (research/mev_probe.amm_trades' layout), SOL and tokens as floats."""
    out, seen = [], set()
    for raw in ms.event_payloads(tx):
        if raw in seen or raw[:8] not in (ms.BUY_EVENT, ms.SELL_EVENT) or len(raw) < 184:
            continue
        seen.add(raw)
        u64 = lambda off: struct.unpack_from("<Q", raw, off)[0]  # noqa: E731
        out.append({"buy": raw[:8] == ms.BUY_EVENT, "tok": u64(16) / 1e6, "sol": u64(112) / 1e9,
                    "pool": pk(raw, 120), "user": pk(raw, 152)})
    return out


def pk(raw: bytes, off: int) -> str:
    from solders.pubkey import Pubkey

    return str(Pubkey.from_bytes(raw[off:off + 32]))


def top_programs(tx: dict, keys: list[str]) -> list[str]:
    msg = tx["transaction"]["message"]
    out = []
    for ix in msg.get("instructions") or []:
        i = ix.get("programIdIndex")
        if i is not None and i < len(keys) and keys[i] not in BASE_PROGRAMS:
            out.append(keys[i])
    return sorted(set(out))


def deep_one(ch: Chain, c: dict) -> dict:
    trades, programs, failed_read = [], Counter(), 0
    for sig in c["sigs30"]:
        tx = ch.tx(sig)
        if not tx:
            failed_read += 1
            continue
        keys = keys_of(tx)
        slot = tx.get("slot")
        apps = top_programs(tx, keys)
        via = "direct" if not apps else "|".join(PROGRAM_NAMES.get(a, a[:8] + "..") for a in apps)
        for t in amm_trades(tx):
            if t["pool"] != c["pool"]:
                continue
            t.update(slot=slot, t=(tx.get("blockTime") or c["g"]) - c["g"], via=via, signer=keys[0])
            trades.append(t)
        programs[via] += 1
    buyers = {t["user"] for t in trades if t["buy"]}
    buy_sol = sum(t["sol"] for t in trades if t["buy"])
    sell_sol = sum(t["sol"] for t in trades if not t["buy"])
    snipers = {t["user"] for t in trades if t["buy"] and t["slot"] <= c["mig_slot"] + SNIPE_SLOTS}
    snipe_bought = sum(t["sol"] for t in trades if t["buy"] and t["user"] in snipers)
    snipe_sold = sum(t["sol"] for t in trades if not t["buy"] and t["user"] in snipers)
    via_sol = Counter()
    for t in trades:
        via_sol[t["via"]] += t["sol"]
    app_trades = sum(1 for t in trades if t["via"] != "direct")
    app_sol = sum(t["sol"] for t in trades if t["via"] != "direct")
    sizes = sorted(t["sol"] for t in trades if t["buy"])
    return {"mint": c["mint"], "n_tx": len(c["sigs30"]), "unread": failed_read, "n_trades": len(trades),
            "buyers": len(buyers), "sellers": len({t["user"] for t in trades if not t["buy"]}),
            "buy_sol": round(buy_sol, 3), "sell_sol": round(sell_sol, 3), "net_sol": round(buy_sol - sell_sol, 3),
            "snipers": len(snipers), "snipe_bought": round(snipe_bought, 3), "snipe_sold": round(snipe_sold, 3),
            "app_share_n": round(app_trades / len(trades), 3) if trades else None,
            "app_share_sol": round(app_sol / (buy_sol + sell_sol), 3) if buy_sol + sell_sol else None,
            "programs": dict(programs), "program_sol": {k: round(v, 3) for k, v in via_sol.items()},
            "median_buy_sol": sizes[len(sizes) // 2] if sizes else None,
            "x30": c.get("x30"), "gain300": c.get("gain300"), "n30": c["n30"]}


def cmd_deep(args) -> None:
    ch = Chain(args.gap)
    rows = [enrich(r) for r in jl_load(D / "coins.jsonl") if r.get("state") == "ok"]
    out = D / "deep.jsonl"
    done = {r["mint"] for r in jl_load(out)}
    rows = [r for r in rows if r["mint"] not in done and r.get("x30") is not None and len(r["sigs30"]) <= DEEP_MAX_TX]
    rnd = random.Random(31)
    held = [r for r in rows if r["x30"] >= 1.1]
    sold = [r for r in rows if r["x30"] < 1.1]
    rnd.shuffle(held)
    rnd.shuffle(sold)
    pick = []
    for a, b in zip(held, sold):      # half of each side of today's line, cheapest coins first within a side
        pick += [a, b]
    pick = sorted(pick[:args.coins], key=lambda r: len(r["sigs30"]))
    t_end = time.time() + args.hours * 3600
    print(f"{len(done)} deep reads done; reading {len(pick)} coins ({sum(len(r['sigs30']) for r in pick)} tx)")
    for r in pick:
        if time.time() > t_end:
            break
        d = deep_one(ch, r)
        jl_add(out, d)
        print(f"  {r['symbol']:>10}: {d['n_trades']} trades, {d['buyers']} buyers, buy {d['buy_sol']} sell "
              f"{d['sell_sol']} SOL, apps {d['app_share_n']}, snipers {d['snipers']} sold {d['snipe_sold']}; "
              f"x30 {d['x30']:.2f}, gain {d['gain300']:+.0f}", flush=True)
    print(f"done: {ch.calls} calls, {ch.limited} rate-limited")


# ------------------------------------------------------------------------------------------------------ the tables

def enrich(r: dict) -> dict:
    """x0, x30, p300 as multiples of the graduation price; the entry; the net flow; the 300 s sale's result."""
    r = dict(r)
    r["x0"], r["x30"], r["x300"] = price_x(r.get("res0")), price_x(r.get("res30")), price_x(r.get("res300_pre"))
    r["entry_x"] = r.get("fill") or FILL_DEFAULT
    if r.get("res0") and r.get("res30"):
        r["net_sol"] = (r["res30"][0] - r["res0"][0]) - r.get("n_agent30", 0) * AGENT_BUY_SOL
    if r.get("x300") is not None:
        r["ret300"] = (r["x300"] / r["entry_x"] - 1) * 100          # the plain 300 s sale, before costs
        r["gain300"] = r["ret300"]
        r["gain_sell30"] = (r["x30"] - r["x300"]) / r["entry_x"] * 100 if r.get("x30") is not None else None
        r["jack3"], r["jack2"] = r["x300"] >= 3 * r["entry_x"], r["x300"] >= 2 * r["entry_x"]
    return r


def holds(rule: tuple, r: dict, cuts: dict) -> bool:
    kind, x, q = rule
    n_ok = r["n30"] >= cuts.get(q, 10**9) if q is not None else False
    if kind == "price":
        return r["x30"] >= x
    if kind == "and":
        return r["x30"] >= x and n_ok
    if kind == "flow":
        return n_ok
    if kind == "or":
        return r["x30"] >= x or n_ok
    if kind == "net":
        return r.get("net_sol", -1e9) >= x
    raise ValueError(kind)


def points(rule: tuple, r: dict, cuts: dict) -> float:
    return 0.0 if holds(rule, r, cuts) else r["gain_sell30"]


def rules() -> list[tuple]:
    out = [("price", x, None) for x in X_LEVELS]
    out += [("and", x, q) for x in X_LEVELS for q in Q_LEVELS]
    out += [("flow", None, q) for q in Q_LEVELS]
    out += [("or", x, q) for x in X_LEVELS for q in Q_LEVELS]
    out += [("net", s, None) for s in S_LEVELS]
    return out


def name(rule: tuple) -> str:
    kind, x, q = rule
    px, flow = f"x30>={x:g}" if x is not None else "", f"n30>=q{q:.2f}" if q is not None else ""
    return {"price": f"hold if {px}", "and": f"{px} and {flow}", "flow": flow, "or": f"{px} or {flow}",
            "net": f"net SOL>={x}"}[kind]


def quantile_cuts(rows: list[dict]) -> dict:
    ns = sorted(r["n30"] for r in rows)
    return {q: ns[min(len(ns) - 1, int(q * len(ns)))] for q in Q_LEVELS}


def boot(xs: list[float], rng: random.Random) -> tuple[float, float]:
    ms_ = []
    for _ in range(BOOT):
        ms_.append(st.mean(rng.choice(xs) for _ in xs))
    ms_.sort()
    return ms_[int(0.05 * BOOT)], ms_[int(0.95 * BOOT) - 1]


def describe(rule: tuple, rows: list[dict], cuts: dict, rng: random.Random) -> str:
    pts = [points(rule, r, cuts) for r in rows]
    lo, hi = boot(pts, rng)
    sold = sum(1 for r in rows if not holds(rule, r, cuts))
    j3 = [r for r in rows if r["jack3"]]
    j2 = [r for r in rows if r["jack2"]]
    k3 = sum(1 for r in j3 if holds(rule, r, cuts))
    k2 = sum(1 for r in j2 if holds(rule, r, cuts))
    return (f"{st.mean(pts):+6.1f} [{lo:+5.1f}, {hi:+5.1f}]  median {st.median(pts):+5.1f}  sells "
            f"{sold / len(rows):.0%}  keeps {k3}/{len(j3)} 3x and {k2}/{len(j2)} 2x jackpots")


def paired(rule: tuple, rows: list[dict], cuts: dict, rng: random.Random) -> str:
    d = [points(rule, r, cuts) - points(H0, r, cuts) for r in rows]
    lo, hi = boot(d, rng)
    return f"{st.mean(d):+.1f} [{lo:+.1f}, {hi:+.1f}]"


def corr(xs: list[float], ys: list[float]) -> float:
    if len(xs) < 3 or st.pstdev(xs) == 0 or st.pstdev(ys) == 0:
        return float("nan")
    mx, my = st.mean(xs), st.mean(ys)
    return sum((a - mx) * (b - my) for a, b in zip(xs, ys)) / (len(xs) * st.pstdev(xs) * st.pstdev(ys))


def ranks(xs: list[float]) -> list[float]:
    s = sorted(range(len(xs)), key=lambda i: xs[i])
    out = [0.0] * len(xs)
    for k, i in enumerate(s):
        out[i] = k
    return out


def cmd_report(_args) -> None:
    raw = jl_load(D / "coins.jsonl")
    states = Counter(r.get("state", "?")[:40] for r in raw)
    print(f"coins read: {len(raw)}; states: {dict(states)}")
    rows = [enrich(r) for r in raw if r.get("state") == "ok"]
    rows = [r for r in rows if r.get("x30") is not None and r.get("gain_sell30") is not None]
    rows.sort(key=lambda r: r["g"])
    # a pool with 4,000+ transactions in 30 s keeps its n30 as a lower bound: busier than any cut anyway
    print(f"usable: {len(rows)} ({utc(rows[0]['g'])} .. {utc(rows[-1]['g'])}); n30 a lower bound (4 pages) on "
          f"{sum(1 for r in rows if r.get('truncated'))}")
    rng = random.Random(SEED)

    # 1. what the pool's first 30 s look like
    def q(xs, p):
        xs = sorted(xs)
        return xs[min(len(xs) - 1, int(p * len(xs)))]
    for k, lab in (("n30", "successful trades g..g+30 (agent out)"), ("n30_fail", "failed ones"),
                   ("n_snipe", "trades in the migration's slot +2"), ("n_agent30", "agent buys by g+30"),
                   ("x0", "pool opening x"), ("x30", "x30"), ("x300", "x300"), ("net_sol", "net buyer SOL by g+30"),
                   ("ret300", "300 s sale, % before costs")):
        xs = [r[k] for r in rows if r.get(k) is not None]
        print(f"  {lab:>40}: median {q(xs, .5):8.2f}  q10 {q(xs, .1):8.2f}  q90 {q(xs, .9):8.2f}  "
              f"mean {st.mean(xs):8.2f}")
    print(f"  jackpots: {sum(r['jack3'] for r in rows)} at 3x, {sum(r['jack2'] for r in rows)} at 2x of "
          f"{len(rows)}; x30 >= 1.1 on {sum(1 for r in rows if r['x30'] >= 1.1)}")

    # 2. F's own hybrid result against the on-chain one (a cross-check of the on-chain prices)
    both = [r for r in rows if r.get("policy_ret") is not None and r.get("ret") is not None]
    f_sold = [abs(r["policy_ret"] - r["ret"]) > 0.01 for r in both]    # the export rounds the two differently
    oc_sold = [r["x30"] < 1.1 for r in both]
    agree = sum(1 for a, b in zip(f_sold, oc_sold) if a == b)
    f_gain = [r["policy_ret"] - r["ret"] for r in both]
    oc_gain = [points(H0, r, {}) for r in both]
    print(f"  cross-check on {len(both)} coins: F's hybrid sold {sum(f_sold)}, the on-chain x30<1.1 rule "
          f"{sum(oc_sold)}, agree on {agree / len(both):.0%}; F's hybrid gain {st.mean(f_gain):+.1f} vs on-chain "
          f"{st.mean(oc_gain):+.1f} points a coin, rank correlation {corr(ranks(f_gain), ranks(oc_gain)):+.2f}")

    # 3. the flow features against the outcome (training set only, then the test set once)
    for lab, split in (("primary", SPLIT_PRIMARY), ("topic", SPLIT_TOPIC)):
        train = [r for r in rows if r["g"] < split]
        test = [r for r in rows if r["g"] >= split]
        if len(train) < 20 or len(test) < 20:
            print(f"\n== {lab} split: too few coins ({len(train)} / {len(test)})")
            continue
        cuts = quantile_cuts(train)
        print(f"\n== {lab} split: train {len(train)} coins to {utc(split)}, test {len(test)}; n30 cuts {cuts}")
        print("  rank correlations with the 300 s result (train):")
        y = ranks([r["ret300"] for r in train])
        for k in ("x30", "n30", "n30_fail", "n_snipe", "n_0_10", "net_sol", "x0"):
            xs = [r.get(k) or 0 for r in train]
            print(f"    {k:>9}: {corr(ranks(xs), y):+.2f}", end="")
        print()
        print("  jackpot (3x) rate by n30 third (train):")
        for lo, hi in ((0, .33), (.33, .67), (.67, 1.01)):
            a, b = q([r["n30"] for r in train], lo), q([r["n30"] for r in train], min(hi, .999))
            grp = [r for r in train if a <= r["n30"] <= b] if hi > 1 else [r for r in train if a <= r["n30"] < b]
            if grp:
                print(f"    n30 {a:>3}-{b:<3}: {sum(r['jack3'] for r in grp)}/{len(grp)} jackpots, x30>=1.1 on "
                      f"{sum(1 for r in grp if r['x30'] >= 1.1)}, mean 300 s result "
                      f"{st.mean(r['ret300'] for r in grp):+.0f}%")
        print("  the rules on the training set (points a graduated buy vs the 300 s sale):")
        scored = sorted(rules(), key=lambda ru: -st.mean(points(ru, r, cuts) for r in train))
        for ru in scored[:8] + [H0]:
            print(f"    {name(ru):>28}: {describe(ru, train, cuts, rng)}")
        best = scored[0]
        print(f"  TEST SET: picked {name(best)} on training")
        for ru in (H0, best):
            print(f"    {name(ru):>28}: {describe(ru, test, cuts, rng)}")
        print(f"    picked minus H0 on the test set: {paired(best, test, cuts, rng)} points a graduated buy")
        print("  every rule out of sample (paired vs H0), for the record:")
        for ru in rules():
            print(f"    {name(ru):>28}: train {st.mean(points(ru, r, cuts) for r in train):+5.1f}  test "
                  f"{st.mean(points(ru, r, cuts) for r in test):+5.1f}  paired {paired(ru, test, cuts, rng)}")

    # 4. deep reads
    deep = jl_load(D / "deep.jsonl")
    if deep:
        print(f"\n== deep reads: {len(deep)} coins, every pool transaction in g..g+30")
        print("   rows: x30, the 300 s result, trades, buyers, buy SOL, sell SOL, apps (share of trades), snipers, "
              "what they bought and dumped")
        for d in sorted(deep, key=lambda d: d["x30"]):
            print(f"    x30 {d['x30']:.2f} 300s {d['gain300']:+5.0f}%: {d['n_trades']:3} trades {d['buyers']:3} buyers "
                  f"buy {d['buy_sol']:6.2f} sell {d['sell_sol']:6.2f} apps {d['app_share_n'] or 0:.0%} snipers "
                  f"{d['snipers']:2} bought {d['snipe_bought']:5.2f} sold {d['snipe_sold']:5.2f}")
        progs = Counter()
        for d in deep:
            progs.update(d["programs"])
        print(f"   programs at the top level (transactions): {progs.most_common(12)}")
        for k in ("buyers", "buy_sol", "sell_sol", "net_sol", "app_share_n", "snipe_sold"):
            xs = [d[k] or 0 for d in deep]
            print(f"   {k:>12}: rank corr with n30 {corr(ranks(xs), ranks([d['n30'] for d in deep])):+.2f}, with the"
                  f" 300 s result {corr(ranks(xs), ranks([d['gain300'] for d in deep])):+.2f}")


def write_features(_args) -> None:
    """A compact per-coin table (mechanism features and the pre-cut outcomes) next to the write-up."""
    rows = [enrich(r) for r in jl_load(D / "coins.jsonl") if r.get("state") == "ok"]
    keep = ("mint", "symbol", "g", "x0", "x30", "x300", "entry_x", "n30", "n30_fail", "n_snipe", "n_0_10", "n_10_20",
            "n_agent30", "net_sol", "t_first", "truncated", "ret300", "ret", "policy_ret")
    path = ROOT / "research/g30_call_features.csv"
    with path.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(keep)
        for r in sorted(rows, key=lambda r: r["g"]):
            w.writerow([("" if r.get(k) is None else (round(r[k], 5) if isinstance(r[k], float) else r[k]))
                        for k in keep])
    print(f"wrote {path} ({len(rows)} rows)")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("collect")
    p.add_argument("--hours", type=float, default=3.0)
    p.add_argument("--gap", type=float, default=3.4)
    p.set_defaults(fn=cmd_collect)
    p = sub.add_parser("deep")
    p.add_argument("--coins", type=int, default=12)
    p.add_argument("--hours", type=float, default=2.0)
    p.add_argument("--gap", type=float, default=3.4)
    p.set_defaults(fn=cmd_deep)
    sub.add_parser("report").set_defaults(fn=cmd_report)
    sub.add_parser("features").set_defaults(fn=write_features)
    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
