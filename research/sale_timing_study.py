"""Where inside the buyback to sell: the agent's k-th-from-last buy, or a fixed time (Nov 8, SALE_TIMING).

WHY. pump.fun sped its buyback agent up on Nov 4 (a buy every ~11.3 s, the last ~327 s after the migration; it was
~11.9 s and ~339 s): the bot's sale (on the agent's buy from 294 s, by 306 s at the latest, Ideas #263) now lands
11-32 s before the agent's last buy instead of 25-50 s. One more step like Nov 4's would put the end of the buyback
inside the sale window. This measures what selling earlier inside the buyback costs or gains, on F's own coins.

DATA (public RPC, read-only; F = research/shadow_oct16.csv, the rule's graduates of Sept 25 - Oct 16, all graduated
before Oct 17, so nothing blinded is touched). For a random sample of them (seed 1): the boost vault's signatures
(the agent's buys, as memebot.strategy.buyback_watch reads them) and the transactions of the agent's last 13 buys
plus the one nearest g+30 s. Each agent buy's transaction carries the pool's token balances before and after it, so
the pool's price just before and just after every late agent buy is exact (effective reserves: real + 17.584505 SOL of
virtual SOL, the BOOST credited at the migration), and the vault's SOL left after it. ~15 requests a coin.

PRICING. The stake's tokens are the same whatever the sale time, so a sale rule's result against today's rule is
(P_rule - P_today) / P_entry x (1 - sell fee) in points of the stake; P_entry is the coin's recorded fill where F has
it (buy_fill_frac x the nominal graduation price), else F's median fill (0.893x). A sale on an agent buy, seen by the
bot's 2 s poll and landed ~2 s later, gets the pre-buy price plus a share LAMBDA of that buy's lift (research/
margin_study.py: the +1.87% lift decays over ~3-5 s; 2-4 s after the buy about 0.6 of it is left); LAMBDA 0 and 1 are
the bounds. A sale at a fixed time T takes the sawtooth between the post-price of the last buy before T and the
pre-price of the next buy (300 s falls at a random phase, so this is the cycle's mean on average). Today's rule: the
first agent buy at or after g+294 (block time), else the price at 306 s. The sale's own impact (~0.07% of a ~80 SOL
pool) is the same for every rule and ignored. Intervals: bootstrap over coins, 5,000 draws, seed 1, 90%.

  python research/sale_timing_study.py download --n 120 --out data/sale_timing    # ~100 min at 0.3 requests a second
  python research/sale_timing_study.py analyze --data data/sale_timing              # the tables
  python research/sale_timing_study.py fixed                                        # F's csv: 180/240/300/360 s
  python research/sale_timing_study.py risk --data data/sale_timing                 # if the agent speeds up again

Mechanism and F-only prices: nothing after Oct 17 is read.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import statistics as st
import sys
import time
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from memebot.constants import PUMP_TOKEN_DECIMALS, SOL_MINT  # noqa: E402
from memebot.data.pool_price import canonical_pool  # noqa: E402
from memebot.strategy.boost import GRAD_PRICE_SOL  # noqa: E402
from memebot.strategy.buyback_watch import agent_rhythm, boost_vault, split_sigs  # noqa: E402

RPC = "https://api.mainnet-beta.solana.com"
GAP_S = 3.4                    # 0.3 requests a second: the public RPC is shared
VIRTUAL_SOL = 17.584505        # the BOOST credited to every boosted pool (14/14 on Nov 5-6, 62/62 Oct 25-26)
LAST_N = 13                    # agent buys read back from the last one (k = 1..13 covers ~200 s on)
HYBRID_S = 30.0                # the hybrid judges the coin at g+30: under 1.1x it is sold there
HYBRID_X = 1.1
FROM_S, DEADLINE_S = 294.0, 306.0
LAMBDA = 0.6                   # share of an agent buy's lift still there when our sale lands (~3 s after it)
SELL_FEE = 0.0125
MEDIAN_FILL = 0.893            # F's median buy_fill_frac where recorded (289 coins)
FIXED_T = list(range(200, 301, 10)) + [306]
BOOT, SEED = 5000, 1
F_CSV = ROOT / "research/shadow_oct16.csv"
_last = [0.0]


# ---------------------------------------------------------------------------------------------- the RPC

def call(method: str, params: list, tries: int = 8):
    err = None
    for i in range(tries):
        wait = GAP_S - (time.time() - _last[0])
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
        req = urllib.request.Request(RPC, data=body, headers={"content-type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                d = json.loads(r.read())
        except Exception as e:  # noqa: BLE001  (429s and timeouts: back off, retry)
            err = e
            time.sleep(min(90, 10 * 2 ** i))
            continue
        if "error" in d:
            err = d["error"]
            if "429" not in str(err) and "Too many" not in str(err):
                break
            time.sleep(min(90, 10 * 2 ** i))
            continue
        return d.get("result")
    raise RuntimeError(f"{method}: {err}")


def f_graduates() -> list[dict]:
    """F's rule-bought graduates (trigger and graduation before Oct 17), with the recorded fill where there is one."""
    rows = list(csv.DictReader(open(F_CSV, encoding="utf-8")))
    out = []
    cut = datetime(2026, 10, 17)
    for r in rows:
        if r["bought_by_rule"] != "True" or r["graduated"] != "True":
            continue
        t = datetime.strptime(r["time_utc"], "%Y-%m-%d %H:%M:%S")
        g = t + timedelta(minutes=float(r["minutes_to_graduation"]))
        if t >= cut or g >= cut:
            continue
        fill = float(r["buy_fill_frac"]) if r.get("buy_fill_frac") else None
        out.append({"mint": r["mint"], "trigger": r["time_utc"], "fill_frac": fill,
                    "ret_300": float(r["ret_pct"]) if r["ret_pct"] else None})
    return out


def balances(tx: dict, pool: str, mint: str, vault: str) -> dict | None:
    """The pool's token and SOL vault amounts before and after the transaction, and the boost vault's SOL."""
    msg = tx["transaction"]["message"]
    loaded = tx["meta"].get("loadedAddresses") or {}
    keys = list(msg["accountKeys"]) + list(loaded.get("writable") or []) + list(loaded.get("readonly") or [])
    out = {"signer": keys[0], "slot": tx["slot"], "ts": tx["blockTime"]}
    for which, tag in (("preTokenBalances", "pre"), ("postTokenBalances", "post")):
        for b in tx["meta"].get(which) or []:
            amt = int(b["uiTokenAmount"]["amount"])
            if b.get("owner") == pool and b["mint"] == mint:
                out[f"base_{tag}"] = amt
            elif b.get("owner") == pool and b["mint"] == SOL_MINT:
                out[f"quote_{tag}"] = amt
            elif keys[b["accountIndex"]] == vault:
                out[f"vault_{tag}"] = amt
    if any(k not in out for k in ("base_pre", "base_post", "quote_pre", "quote_post")):
        return None
    return out


def download(n: int, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    coins = f_graduates()
    random.Random(SEED).shuffle(coins)
    done = {p.stem for p in out.glob("*.json")}
    todo = [c for c in coins[:n] if c["mint"] not in done]
    print(f"{len(coins)} F graduates; sample {n}; {len(done)} on disk; {len(todo)} to read", flush=True)
    for i, c in enumerate(todo):
        mint = c["mint"]
        pool, vault = canonical_pool(mint), boost_vault(canonical_pool(mint))
        rec = {**c, "pool": pool, "vault": vault, "buys": [], "error": None}
        try:
            sigs = call("getSignaturesForAddress", [vault, {"limit": 200}]) or []
            mig, later, failed = split_sigs(sigs)
            if mig is None:
                rec["error"] = "no vault history"
            else:
                rec["mig_ts"], rec["mig_slot"], rec["failed"] = mig["blockTime"], mig.get("slot"), failed
                times = [s["blockTime"] for s in later]
                chain = set(agent_rhythm(times))
                buys = [s for s in later if s["blockTime"] in chain]
                rec["n_buys"] = len(buys)
                rec["buy_times"] = [s["blockTime"] - mig["blockTime"] for s in buys]
                near30 = min(buys, key=lambda s: abs(s["blockTime"] - mig["blockTime"] - HYBRID_S)) if buys else None
                want = buys[-LAST_N:] + ([near30] if near30 and near30 not in buys[-LAST_N:] else [])
                for s in want:
                    opts = {"encoding": "json", "maxSupportedTransactionVersion": 1}
                    tx = call("getTransaction", [s["signature"], opts])
                    b = balances(tx, pool, mint, vault) if tx else None
                    if b is None:
                        rec["buys"].append({"sig": s["signature"], "ts": s["blockTime"], "unreadable": True})
                        continue
                    b["sig"], b["t"] = s["signature"], s["blockTime"] - mig["blockTime"]
                    rec["buys"].append(b)
        except Exception as e:  # noqa: BLE001
            rec["error"] = str(e)[:200]
        (out / f"{mint}.json").write_text(json.dumps(rec))
        print(f"[{i + 1}/{len(todo)}] {mint[:8]} buys {rec.get('n_buys')} read {len(rec['buys'])} "
              f"last {rec.get('buy_times', [None])[-1]} s err {rec['error']}", flush=True)


# ---------------------------------------------------------------------------------------------- the prices

def price(quote: int, base: int) -> float:
    """SOL a token from the pool's effective reserves (real + virtual SOL)."""
    return (quote / 1e9 + VIRTUAL_SOL) / (base / 10 ** PUMP_TOKEN_DECIMALS)


def load(data: Path) -> list[dict]:
    coins = []
    for p in sorted(data.glob("*.json")):
        rec = json.loads(p.read_text())
        if rec.get("error") or not rec.get("buys"):
            continue
        buys = sorted((b for b in rec["buys"] if not b.get("unreadable")), key=lambda b: (b["slot"], b["t"]))
        for b in buys:
            b["p_pre"], b["p_post"] = price(b["quote_pre"], b["base_pre"]), price(b["quote_post"], b["base_post"])
            b["vault_left"] = (b.get("vault_post") or 0) / 1e9
        late = [b for b in buys if b["t"] >= 150]
        if len(late) < 8 or rec["buy_times"][-1] < 294:
            continue    # a ragged or short buyback: too few late buys read, or none inside today's window
        for j, b in enumerate(late):
            b["k"] = len(late) - j    # k = 1 is the agent's last buy; the last LAST_N buys were read, in order
        rec["late"] = late
        rec["entry"] = (rec.get("fill_frac") or MEDIAN_FILL) * GRAD_PRICE_SOL
        near = min(buys, key=lambda b: abs(b["t"] - HYBRID_S))
        rec["held"] = near["p_pre"] >= HYBRID_X * GRAD_PRICE_SOL if abs(near["t"] - HYBRID_S) <= 12 else None
        coins.append(rec)
    return coins


def sale_on_buy(b: dict, lam: float = LAMBDA) -> float:
    return b["p_pre"] + lam * (b["p_post"] - b["p_pre"])


def price_at(late: list[dict], t: float) -> float | None:
    """The sawtooth price at a fixed time: between the last buy's post-price and the next buy's pre-price."""
    before = [b for b in late if b["t"] <= t]
    after = [b for b in late if b["t"] > t]
    if not after:
        return None
    if not before:
        return after[0]["p_pre"]
    a, c = before[-1], after[0]
    w = (t - a["t"]) / max(c["t"] - a["t"], 1e-9)
    return a["p_post"] + w * (c["p_pre"] - a["p_post"])


def today(rec: dict, lam: float = LAMBDA) -> float | None:
    """Today's rule: the first agent buy at or after 294 s, else the price at 306 s."""
    late = rec["late"]
    hit = [b for b in late if FROM_S <= b["t"] <= DEADLINE_S]
    if hit:
        return sale_on_buy(hit[0], lam)
    return price_at(late, DEADLINE_S)


def kth(rec: dict, k: int, lam: float = LAMBDA) -> float | None:
    b = [b for b in rec["late"] if b["k"] == k]
    return sale_on_buy(b[0], lam) if b else None


def kth_time(rec: dict, k: int) -> float | None:
    b = [b for b in rec["late"] if b["k"] == k]
    return b[0]["t"] if b else None


def from_rule(rec: dict, from_s: float, lam: float = LAMBDA) -> float | None:
    """Today's rule with its window moved: the first agent buy at or after `from_s`, else the price 12 s later (the
    config knobs boost_agent_from_s / boost_agent_deadline_s, no new code)."""
    hit = [b for b in rec["late"] if from_s <= b["t"] <= from_s + 12]
    return sale_on_buy(hit[0], lam) if hit else price_at(rec["late"], from_s + 12)


def vault_rule(rec: dict, left_sol: float, lam: float = LAMBDA) -> float | None:
    """Sell on the first late agent buy after which the boost vault holds `left_sol` SOL or less."""
    for b in rec["late"]:
        if b["vault_left"] <= left_sol:
            return sale_on_buy(b, lam)
    return None


def points(rec: dict, p_rule: float | None, p_base: float | None) -> float | None:
    if p_rule is None or p_base is None:
        return None
    return (p_rule - p_base) / rec["entry"] * 100 * (1 - SELL_FEE)


def boot_ci(xs: list[float], seed: int = SEED) -> tuple[float, float, float]:
    a = np.asarray(xs, dtype=float)
    rng = np.random.default_rng(seed)
    means = rng.choice(a, size=(BOOT, len(a)), replace=True).mean(axis=1)
    return float(a.mean()), float(np.percentile(means, 5)), float(np.percentile(means, 95))


def table(coins: list[dict], rule, label: str, grad_share: float, held_only: bool = False) -> dict:
    """Points a graduate against today's rule (coins the hybrid sold at 30 s count 0 when held_only)."""
    xs = []
    for rec in coins:
        if held_only and rec["held"] is False:
            xs.append(0.0)
            continue
        d = points(rec, rule(rec), today(rec))
        if d is not None:
            xs.append(d)
    m, lo, hi = boot_ci(xs)
    return {"rule": label, "n": len(xs), "mean": m, "lo": lo, "hi": hi, "median": float(np.median(xs)),
            "per_buy": m * grad_share, "per_buy_lo": lo * grad_share, "per_buy_hi": hi * grad_share}


def fmt(r: dict) -> str:
    return (f"{r['rule']:<34s} n={r['n']:3d}  {r['mean']:+6.2f} [{r['lo']:+6.2f}, {r['hi']:+6.2f}] a graduate, "
            f"median {r['median']:+6.2f};  {r['per_buy']:+5.2f} [{r['per_buy_lo']:+5.2f}, {r['per_buy_hi']:+5.2f}] "
            "a buy")


def analyze(data: Path, grad_share: float = 1132 / 1340) -> dict:
    coins = load(data)
    allrec = [json.loads(p.read_text()) for p in sorted(data.glob("*.json"))]
    errs = sum(1 for r in allrec if r.get("error"))
    print(f"{len(allrec)} coins read, {errs} errors, {len(coins)} usable (8+ late buys, a buy at 294 s+)")
    lasts = [r["buy_times"][-1] for r in coins]
    gaps = [st.mean(np.diff(r["buy_times"][-LAST_N:])) for r in coins]
    nb = [r["n_buys"] for r in coins]
    print(f"agent buys a coin: median {st.median(nb):.0f} ({min(nb)}-{max(nb)}); last buy median "
          f"{st.median(lasts):.0f} s ({min(lasts)}-{max(lasts)}); late gap median {st.median(gaps):.2f} s")
    lifts = [b["p_post"] / b["p_pre"] - 1 for r in coins for b in r["late"]]
    print(f"an agent buy's lift: median {100 * st.median(lifts):.2f}% (5-95% {100 * np.percentile(lifts, 5):.2f} "
          f"to {100 * np.percentile(lifts, 95):.2f})")
    held = [r["held"] for r in coins]
    print(f"the hybrid at 30 s: held {sum(1 for h in held if h)} of {sum(1 for h in held if h is not None)} "
          f"({sum(1 for h in held if h is None)} unknown)")
    base_t = []
    for r in coins:
        hit = [b for b in r["late"] if FROM_S <= b["t"] <= DEADLINE_S]
        base_t.append(hit[0]["t"] if hit else DEADLINE_S)
    base_k = [[b["k"] for b in r["late"] if FROM_S <= b["t"] <= DEADLINE_S] for r in coins]
    base_k = [k[0] for k in base_k if k]
    print(f"today's rule sells at median {st.median(base_t):.0f} s, on the agent's k-th-from-last buy: "
          + ", ".join(f"k={k}: {sum(1 for x in base_k if x == k)}" for k in sorted(set(base_k))))
    out = {"n": len(coins), "k": [], "fixed": [], "vault": [], "k_held": [], "lambda": {}}
    print("\nA. Sell on the agent's k-th-from-last buy (k=1 its last buy), against today's rule; points of the stake")
    for k in range(1, 12):
        t_med = st.median([kth_time(c, k) or 0 for c in coins])
        r = table(coins, lambda rec, k=k: kth(rec, k), f"k={k} (~{t_med:.0f} s on F)", grad_share)
        out["k"].append({**r, "k": k, "t_median": t_med})
        print("  " + fmt(r))
    print("\nB. The same, under the hybrid (coins sold at 30 s count 0)")
    for k in range(1, 12):
        r = table(coins, lambda rec, k=k: kth(rec, k), f"k={k}, hybrid", grad_share, held_only=True)
        out["k_held"].append({**r, "k": k})
        print("  " + fmt(r))
    print("\nC. Sell at a fixed time T (the cycle's mean price at T), against today's rule")
    for t in FIXED_T:
        r = table(coins, lambda rec, t=t: price_at(rec["late"], t), f"T={t} s", grad_share)
        out["fixed"].append({**r, "t": t})
        print("  " + fmt(r))
    print("\nD. Sell on the first agent buy that leaves X SOL or less in the boost vault (what the bot can read live)")
    for x in (0.7, 1.3, 1.9, 2.5, 3.1, 3.7, 4.3, 4.9):
        r = table(coins, lambda rec, x=x: vault_rule(rec, x), f"vault <= {x:.1f} SOL", grad_share)
        ks = []
        for rec in coins:
            for b in rec["late"]:
                if b["vault_left"] <= x:
                    ks.append(b["k"])
                    break
        out["vault"].append({**r, "x": x, "k_dist": {int(k): ks.count(k) for k in sorted(set(ks))}})
        print("  " + fmt(r) + f"   (k picked: {out['vault'][-1]['k_dist']})")
    print("\nG. Today's rule with its window moved: the first agent buy at or after S (deadline S+12), against today")
    out["from"] = []
    for s_from in (246, 258, 270, 282, 294, 306):
        r = table(coins, lambda rec, s=s_from: from_rule(rec, s), f"from {s_from} s", grad_share)
        out["from"].append({**r, "from_s": s_from})
        print("  " + fmt(r))
    print("\nE. Sensitivity to the share of the lift our sale keeps (k=4 against today)")
    for lam in (0.0, 0.3, 0.6, 1.0):
        xs = [points(rec, kth(rec, 4, lam), today(rec, lam)) for rec in coins]
        xs = [x for x in xs if x is not None]
        m, lo, hi = boot_ci(xs)
        out["lambda"][lam] = {"mean": m, "lo": lo, "hi": hi}
        print(f"  lambda={lam:.1f}: {m:+.2f} [{lo:+.2f}, {hi:+.2f}] a graduate")
    print("\nF. The price's drift inside the late buyback (pre-buy prices, % a buy, median over coins)")
    drifts = []
    for rec in coins:
        pre = [b["p_pre"] for b in rec["late"] if 200 <= b["t"] <= 320]
        if len(pre) >= 5:
            drifts.append(100 * (pre[-1] / pre[0] - 1) / (len(pre) - 1))
    print(f"  median {st.median(drifts):+.3f}% a buy over 200-320 s (n={len(drifts)}), mean {st.mean(drifts):+.3f}%")
    out["drift_median_pct_per_buy"] = st.median(drifts)
    return out


def retimed(times: list[float], last_median_target: float, last_median_now: float) -> list[float]:
    """The same buyback with the agent's gaps scaled so the sample's median last buy moves to the target (pump.fun's
    Nov 4 step changed the gap, not the first buy or the count)."""
    first = times[0]
    scale = (last_median_target - first) / max(last_median_now - first, 1e-9)
    return [first + (t - first) * scale for t in times]


def risk(data: Path, land_s: float = 2.0) -> dict:
    """If pump.fun speeds the agent up again: for each regime (the median last buy at 340 s = F's, 327 s = since Nov
    4, 308 and 293 s = one and two more Nov 4-sized steps), the share of today's sales that land after the agent's
    last buy, the same for fixed times and for the k-th-from-last rule, and the median margin left. Buy times only."""
    recs = [json.loads(p.read_text()) for p in sorted(data.glob("*.json"))]
    sched = [r["buy_times"] for r in recs if not r.get("error") and len(r.get("buy_times") or []) >= 20]
    now_med = st.median(s[-1] for s in sched)
    print(f"{len(sched)} buybacks' schedules; median last buy {now_med:.0f} s, median gap "
          f"{st.median(st.mean(np.diff(s)) for s in sched):.2f} s")
    out = {}
    print(f"{'regime (median last buy)':<26s} {'today: after end':>16s} {'margin':>8s} | T=280: after | T=300: after | "
          "k=3 margin | k=4 margin")
    for target in (340.0, 327.0, 308.0, 293.0):
        rows = []
        for s in sched:
            t = retimed(s, target, now_med)
            last = t[-1]
            hit = [x for x in t if FROM_S <= x <= DEADLINE_S]
            sale = (hit[0] if hit else DEADLINE_S) + land_s
            rows.append({"today_after": sale > last, "today_margin": last - sale,
                         "t280_after": 280 + land_s > last, "t300_after": 300 + land_s > last,
                         "k3_margin": last - (t[-3] + land_s), "k4_margin": last - (t[-4] + land_s)})
        share = lambda key: 100 * sum(r[key] for r in rows) / len(rows)  # noqa: E731
        med = lambda key: st.median(r[key] for r in rows)  # noqa: E731
        out[target] = {k: (share(k) if k.endswith("after") else med(k)) for k in rows[0]}
        print(f"{target:>5.0f} s{'':<20s} {share('today_after'):>15.0f}% {med('today_margin'):>7.0f}s | "
              f"{share('t280_after'):>11.0f}% | {share('t300_after'):>11.0f}% | {med('k3_margin'):>9.0f}s | "
              f"{med('k4_margin'):>9.0f}s")
    return out


def fixed_from_f() -> None:
    """F's csv: the recorded fixed-time variants (180, 240, 360 s) against the plain 300 s sale, paired, after costs."""
    rows = list(csv.DictReader(open(F_CSV, encoding="utf-8")))
    g = [r for r in rows if r["bought_by_rule"] == "True" and r["graduated"] == "True"]
    n_buys = sum(1 for r in rows if r["bought_by_rule"] == "True")
    share = len(g) / n_buys
    print(f"F: {n_buys} rule buys, {len(g)} graduates ({100 * share:.1f}%); returns after costs, % of the stake")
    base = [float(r["ret_pct"]) for r in g]
    m, lo, hi = boot_ci(base)
    print(f"  300 s (the plain sale): {m:+.2f} [{lo:+.2f}, {hi:+.2f}] a graduate, median {st.median(base):+.2f}")
    for t in (180, 240, 360):
        col = f"variant: sell {t} s after grad."
        pairs = [(float(r[col]), float(r["ret_pct"])) for r in g if r[col] not in ("", "no trade")]
        d = [a - b for a, b in pairs]
        m, lo, hi = boot_ci(d)
        print(f"  {t} s vs 300 s: {m:+.2f} [{lo:+.2f}, {hi:+.2f}] a graduate (n={len(d)}), median {st.median(d):+.2f}; "
              f"{m * share:+.2f} [{lo * share:+.2f}, {hi * share:+.2f}] a buy; "
              f"better on {100 * sum(1 for x in d if x > 0) / len(d):.0f}% of coins")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=("download", "analyze", "fixed", "risk"))
    ap.add_argument("--n", type=int, default=120)
    ap.add_argument("--out", default="data/sale_timing")
    ap.add_argument("--data", default="data/sale_timing")
    ap.add_argument("--json", default=None, help="analyze: write the tables here")
    a = ap.parse_args()
    if a.mode == "download":
        download(a.n, Path(a.out))
    elif a.mode == "analyze":
        out = analyze(Path(a.data))
        if a.json:
            Path(a.json).write_text(json.dumps(out, indent=1))
    elif a.mode == "risk":
        risk(Path(a.data))
    else:
        fixed_from_f()


if __name__ == "__main__":
    main()
