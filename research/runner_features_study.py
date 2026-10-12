"""Runner features at the sale: does anything seen by graduation + 300 s tell which BOOST graduates keep their value
or run for hours? (Oct 11, Ideas #308, the second question of research/runner_study.py)

Why: research/runner_study.py (O24, the rule's 157 Oct 4-5 buys) found every holding policy loses: 21 coins had a
1-minute close 3x+ their sale price within 24 h but only 1 was still 3x+ at 24 h, and by price the runners looked
like nothing at the sale (0.8-1.2x the graduation price). This asks whether the pool's order flow and price up to our
sale (g+300 s) pick out the coins that keep their value (1 h) or run (24 h), so a runner slice could be kept only on
those.

PRE-REGISTERED (Oct 11, written before any outcome below was computed; the design as given, plus the data notes it
needed)
  Coins   the Oct 4-5 BOOST graduates of data/market_map (SOL-paired, with the buyback, 60 s+ on the curve), joined by
          mint with data/cliff's 1-second candles and data/flow's tape and kept under research/flow_study.py's rules
          (a complete tape that shows the pool's start, 1-second candles to g+300), with the buyback agent's wallet
          identified on that tape (flow_study.pool_of; the bot could tell it by the burn; coins without one are left
          out and counted). Every such graduate, not only the rule's buys (flow_study's population A): the entry is
          flow_study's 0.91 x the graduation price.
  DATA NOTES (checked before writing this)
    - data/flow's tapes end at g+31 s (all 1,026: g-2 .. g+24-31 s; a few early data/cliff tapes reach g+120), so
      f3-f8 can't be read from them. The pool's trades g+30 .. g+301 are downloaded for this study (`download`,
      the same pump.fun endpoint and 429-safe wrapper as flow_study.fetch_trades, into --data/tapes; pump.fun's
      Cloudflare limit bans for 60 s past ~30 requests a minute, so it runs at 0.4 a second) and joined with
      data/flow's tape by slot and index. The pool's start is found on the joined tape with flow_study.pool_of; the
      agent's wallet is the one flow_study found on data/flow's tape (its rule asks for 9-15 s between ALL of the
      agent's buys, which one late block in 300 s would break). A coin whose download doesn't page back to g+30 is
      left out and counted.
    - data/market_map was fetched on Oct 5, 1-22 h after these graduations: its complete minutes are joined with the
      minutes after its fetch from data/runner_o24 (runner_study's top-up, the rule's buys) or, for the other coins,
      this study's top-up with the same request (--data/minutes), merged as runner_study.o24() does.
    - flow_study's split puts every one of these coins in its DEV (data/cliff; its TEST / HOLDOUT days have no
      1-minute prices to 24 h), so no split exists here: DEV = the earlier half by graduation time (the median coin
      in DEV), TEST = the later half. There is no HOLDOUT.
  Prices  P = GRAD_PRICE_SOL (memebot.strategy.boost). p_s = the 1-second close at g+300. A 1-minute price "at T" is
          the close of the last minute that ended by T, carried forward (runner_study.Minutes).
  Outcomes, relative to p_s
    KEEP  the 1-minute close at g+1 h >= p_s
    RUN   the best 1-minute close of the minutes ending in (g+300, g+24 h] >= 3 p_s AND the close at g+24 h >= 1.5 p_s
          (a hold gets the close, not the peak)
  Features, data up to g+300 only. Pool trades = after the curve's completing buy; "g .. g+300" = block time g ..
  g+299 s (a trade is read ~1 s after its block, flow_study); non-agent = every wallet but the agent's.
    f1  p_s / P
    f2  the best 1-second close g .. g+300 / P
    f3  net SOL bought by non-agent wallets (bought - sold)
    f4  distinct non-agent buyers
    f5  non-agent SOL sold / non-agent SOL traded (0.5 if none)
    f6  the largest single non-agent sell, SOL (0 if none)
    f7  f3 over the last 60 s (block time g+240 .. g+299)
    f8  the agent's pool buys (count)
  Test
    DEV   per feature per outcome: AUC (score = the raw feature; above 0.5 = high values go with the outcome) and a
          two-sided permutation p (the outcome shuffled among DEV's coins 2,000 times; |AUC - 0.5| at least as
          large). The single best feature per outcome (largest |AUC - 0.5| on DEV, a tie to the lower number) is the
          only one carried to TEST, with its direction and a cut fixed on DEV: its DEV top quartile in that
          direction (>= DEV's 75th percentile, or <= its 25th when low values go with the outcome).
    TEST  for each carried feature: AUC in the DEV direction, a one-sided permutation p (2,000 shuffles), and the
          policy "sell 80% at the 300 s sale, keep 20% to g+24 h only on coins in the flagged quartile (DEV's cut)":
          the change vs selling everything at g+300 in points of the stake a coin (every TEST coin; 0 when not
          flagged) = 0.2 x [100 x (close at 24 h - p_s) / entry - 2.25] (the extra sale costs 2.25 points of the
          slice); bootstrap 90% interval (coins resampled 5,000 times). For reference only, not in the verdict: the
          same slice kept on every TEST coin.
    Verdict  a lead only if TEST's p < 0.05 AND the policy's interval is above 0. An outcome with fewer than 10
          positives in DEV or TEST is reported but the verdict rests on KEEP.
  Check   the download against data/flow's tape where they overlap (block time g+30 .. g+31): the share found again.

RESULTS (Oct 12): no lead.
  Coins: 314 Oct 4-5 BOOST graduates (left out: 487 one-buy launches, 154 not BOOST / not SOL, 5 tapes without the
  pool's start, 23 without the agent found). Check: all 5,825 of data/flow's trades at g+30 .. g+31 found again in the
  download. DEV 157 coins (KEEP 13, RUN 3), TEST 157 (KEEP 22, RUN 5): the median coin is at 0.13-0.25x its 300 s
  price an hour later and 0.07-0.08x at 24 h. On DEV nothing reached p < 0.08 for either outcome.
  KEEP: carried f2 (the best 1-second price by g+300, high), flag >= 1.80x the graduation price. TEST: AUC 0.648, p 0.010
    (flagged 22% KEEP vs 12%): the coins that spiked higher in the first 5 minutes hold up better for an hour, but
    the 20% slice kept to 24 h on them makes -7.4 points a coin [-10.6, -3.9] (their median close at 24 h is 0.05x
    p_s; kept on every coin -16.5). Not a lead: it picks the slower fallers, not money.
  RUN: 3 and 5 positives, too few; the carried f7 pointed the wrong way on TEST (AUC 0.31). Reported only.
ANSWER: no. What the pool shows by our sale tells, weakly, which coins fall slower over the next hour, not which run
  and stay up, so no runner slice pays (research/runner_study.py: neither does any price rule).

  python research/runner_features_study.py download --data data/runner_features   # resumable
  python research/runner_features_study.py analyse --data data/runner_features
"""

from __future__ import annotations

import argparse
import asyncio
import bisect
import json
import sys
import time
from collections import Counter
from dataclasses import asdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))
import flow_study as fs  # noqa: E402
from memebot.strategy.boost import GRAD_PRICE_SOL  # noqa: E402

CLIFF, MARKET_MAP, FLOW = ROOT / "data/cliff", ROOT / "data/market_map", ROOT / "data/flow"
TOP_UP = ROOT / "data/runner_o24"          # runner_study's minutes after market_map's fetch (the rule's buys)
DATA = ROOT / "data/runner_features"       # this study's downloads: tapes/ and minutes/
SOL_MINT = fs.SOL_MINT
DAY, HOUR, SALE, LAST = 86400.0, 3600.0, 300.0, 60.0
TAPE, PAGES = (30.0, 301.0), 200
SLICE, COST = 0.20, 2.25
ENTRY = 0.91 * GRAD_PRICE_SOL
PERM, BOOT = 2000, 5000
FEATS = ("f1", "f2", "f3", "f4", "f5", "f6", "f7", "f8")
NAMES = {"f1": "p_s / P", "f2": "best 1-s close to g+300 / P", "f3": "net SOL bought, non-agent",
         "f4": "distinct non-agent buyers", "f5": "sell share of non-agent SOL", "f6": "largest non-agent sell, SOL",
         "f7": "net SOL bought, last 60 s", "f8": "agent's buys"}
OUTCOMES = ("KEEP", "RUN")


class Minutes:
    """runner_study.Minutes: (minute start, close); the price at T = the close of the last minute that ended by T."""

    def __init__(self, rows):
        self.rows = sorted((float(t), float(p)) for t, p in rows)
        self.ts = [t for t, _ in self.rows]

    def at(self, T: float) -> float | None:
        i = bisect.bisect_right(self.ts, T - 60.0) - 1
        return self.rows[i][1] if i >= 0 else None

    def closes(self, a: float, b: float) -> list[float]:
        i, j = bisect.bisect_right(self.ts, a - 60.0), bisect.bisect_right(self.ts, b - 60.0)
        return [p for _, p in self.rows[i:j]]


def candidates() -> tuple[list[dict], Counter]:
    """The coins before this study's downloads: market_map x data/cliff x data/flow under flow_study's rules."""
    out, why = [], Counter()
    for f in sorted(CLIFF.glob("*.json")):
        d = json.loads(f.read_text())
        g = d.get("g")
        if d.get("skipped") or not g or not d.get("candles"):
            why["no graduation / candles"] += 1
            continue
        mf = MARKET_MAP / f.name
        if not mf.exists():
            why["not in market_map"] += 1
            continue
        m = json.loads(mf.read_text())
        if m.get("g") != g:
            why["graduation time differs"] += 1
            continue
        if d.get("boost_mode") == "NONE" or (d.get("quote_mint") or SOL_MINT) != SOL_MINT:
            why["not BOOST / not SOL"] += 1
            continue
        if g - d["created_ms"] / 1000 < fs.CLIMB_S:
            why["one-buy launch"] += 1
            continue
        tf = FLOW / f.name
        if not tf.exists():
            why["no flow tape"] += 1
            continue
        tape = json.loads(tf.read_text())
        got = fs.pool_of(tape, g) if tape.get("complete") else None
        if got is None:
            why["flow tape cut / no pool start"] += 1
            continue
        _, agent = got
        if agent is None:
            why["agent not identified"] += 1
            continue
        cs, at = fs.candles_of(d)
        p_s = at(g + SALE)
        if not p_s or cs[-1][0] < g + SALE:
            why["1-s candles short of g+300"] += 1
            continue
        hi = max([c[2] for c in cs if g <= c[0] <= g + SALE] + [p_s])
        out.append({"mint": d["mint"], "g": g, "agent": agent, "p_s": p_s, "hi": hi, "tape0": tape["trades"],
                    "fetched": m["fetched"], "mm": m["candles"]})
    return out, why


async def download(data: Path, rate: float, workers: int) -> None:
    from memebot.data.pumpfun import PumpSwapApi

    coins, why = candidates()
    (data / "tapes").mkdir(parents=True, exist_ok=True)
    (data / "minutes").mkdir(parents=True, exist_ok=True)
    todo = [c for c in coins if not (data / "tapes" / f"{c['mint']}.json").exists()
            or (c["fetched"] < c["g"] + DAY and not (TOP_UP / f"{c['mint']}.json").exists()
                and not (data / "minutes" / f"{c['mint']}.json").exists())]
    print(f"{len(coins)} coins (left out: {dict(why)}); {len(todo)} to fetch", flush=True)
    api = PumpSwapApi(rate_per_s=rate)
    api.max_retry_wait_s, api.max_retries = 90.0, 8
    done = 0

    async def one(c: dict) -> None:
        mint, g = c["mint"], c["g"]
        tf = data / "tapes" / f"{mint}.json"
        if not tf.exists():
            trades, complete = await fs.fetch_trades(api, mint, g + TAPE[0], g + TAPE[1], PAGES)
            tf.write_text(json.dumps({"mint": mint, "g": g, "complete": complete,
                                      "trades": [asdict(t) for t in trades]}))
        mf = data / "minutes" / f"{mint}.json"
        if c["fetched"] < g + DAY and not (TOP_UP / mf.name).exists() and not mf.exists():
            now, seen, before = time.time(), {}, int(g + DAY)       # runner_study.download_o24's request
            for _ in range(4):
                page = await api.get(f"/v2/coins/{mint}/candles", params={
                    "interval": "1m", "currency": "SOL", "limit": 1000, "createdTs": int((g - 120) * 1000),
                    "beforeTs": before})
                page = [[int(x["timestamp"]) / 1000, float(x["close"])] for x in page or []]
                seen.update((t, [t, p]) for t, p in page)
                if len(page) < 1000 or min(t for t, _ in page) <= g - 120:
                    break
                before = int(min(t for t, _ in page))
            mf.write_text(json.dumps({"mint": mint, "g": g, "fetched": now, "candles": sorted(seen.values())}))

    async def worker() -> None:
        nonlocal done
        while todo:
            c = todo.pop(0)
            try:
                await one(c)
            except Exception as exc:                 # retried on the next run
                print(f"{c['mint'][:8]}: {exc}", flush=True)
            done += 1
            if done % 20 == 0:
                print(f"{done} fetched, {len(todo)} to go", flush=True)

    try:
        await asyncio.gather(*(worker() for _ in range(workers)))
    finally:
        await api.close()


def load(data: Path) -> tuple[list[dict], Counter, tuple[int, int]]:
    coins, why = candidates()
    rows, seen_old, found_old = [], 0, 0
    for c in coins:
        mint, g, agent = c["mint"], c["g"], c["agent"]
        tf = data / "tapes" / f"{mint}.json"
        if not tf.exists():
            why["no 300 s tape"] += 1
            continue
        tape = json.loads(tf.read_text())
        if not tape.get("complete"):
            why["download short of g+30"] += 1
            continue
        keys = {(t["slot"], t["idx"]) for t in tape["trades"]}
        old = [(t["slot"], t["idx"]) for t in c["tape0"] if t["ts"] >= g + TAPE[0]]
        seen_old += len(old)
        found_old += sum(k in keys for k in old)
        joined = {(t["slot"], t["idx"]): t for t in c["tape0"]}
        joined.update({(t["slot"], t["idx"]): t for t in tape["trades"]})
        got = fs.pool_of({"trades": list(joined.values())}, g)
        if got is None:
            why["joined tape shows no pool start"] += 1
            continue
        pool = got[0]
        mins = [(t, p) for t, p in c["mm"] if t + 60.0 <= c["fetched"]]
        if c["fetched"] < g + DAY:
            src = next((p for p in (TOP_UP / f"{mint}.json", data / "minutes" / f"{mint}.json") if p.exists()), None)
            if src is None:
                why["no 1-minute top-up"] += 1
                continue
            u = json.loads(src.read_text())
            if u["fetched"] < g + DAY:
                why["top-up short of 24 h"] += 1
                continue
            mins += [(t, p) for t, p in u["candles"] if t + 60.0 > c["fetched"]]
        M = Minutes(mins)
        c1, c24 = M.at(g + HOUR), M.at(g + DAY)
        if c1 is None or c24 is None:
            why["no 1-minute price at 1 h / 24 h"] += 1
            continue
        p_s = c["p_s"]
        best = max(M.closes(g + SALE, g + DAY) + [c24])
        win = [t for t in pool if g <= t["ts"] <= g + SALE - 1]
        na = [t for t in win if t["wallet"] != agent]
        last = [t for t in na if t["ts"] >= g + SALE - LAST]
        bought = sum(t["sol"] for t in na if t["is_buy"])
        sold = sum(t["sol"] for t in na if not t["is_buy"])
        f = {"f1": p_s / GRAD_PRICE_SOL, "f2": c["hi"] / GRAD_PRICE_SOL, "f3": bought - sold,
             "f4": len({t["wallet"] for t in na if t["is_buy"]}),
             "f5": sold / (bought + sold) if bought + sold > 0 else 0.5,
             "f6": max([t["sol"] for t in na if not t["is_buy"]] or [0.0]),
             "f7": sum(t["sol"] if t["is_buy"] else -t["sol"] for t in last),
             "f8": sum(1 for t in win if t["wallet"] == agent and t["is_buy"])}
        rows.append({"mint": mint, "g": g, "p_s": p_s, "c1": c1, "c24": c24, "best": best, "f": f,
                     "KEEP": c1 >= p_s, "RUN": best >= 3 * p_s and c24 >= 1.5 * p_s,
                     "gain": SLICE * (100 * (c24 - p_s) / ENTRY - COST)})
    gs = sorted(r["g"] for r in rows)
    mid = gs[(len(gs) - 1) // 2] if gs else 0
    for r in rows:
        r["split"] = "DEV" if r["g"] <= mid else "TEST"
    return rows, why, (found_old, seen_old)


def ranks(x: np.ndarray) -> np.ndarray:
    from scipy.stats import rankdata
    return rankdata(x)


def auc_r(r: np.ndarray, y: np.ndarray) -> float:
    n1 = int(y.sum())
    n0 = len(y) - n1
    if not n1 or not n0:
        return float("nan")
    return float((r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def perm(r: np.ndarray, y: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    return np.array([auc_r(r, rng.permutation(y)) for _ in range(PERM)])


def analyse(data: Path) -> None:
    rows, why, (found, seen) = load(data)
    t0 = time.strftime("%m-%d %H:%M", time.gmtime(min(r["g"] for r in rows)))
    t1 = time.strftime("%m-%d %H:%M", time.gmtime(max(r["g"] for r in rows)))
    print(f"coins: {len(rows)} (graduated {t0} .. {t1} UTC); left out: {dict(why)}")
    print(f"check: data/flow's trades at g+30 .. g+31 found again in the download: {found} of {seen} "
          f"({found / max(seen, 1):.1%})")
    sp = {s: [r for r in rows if r["split"] == s] for s in ("DEV", "TEST")}
    for s, rs in sp.items():
        print(f"  {s}: {len(rs)} coins; KEEP {sum(r['KEEP'] for r in rs)} ({np.mean([r['KEEP'] for r in rs]):.1%}), "
              f"RUN {sum(r['RUN'] for r in rs)} ({np.mean([r['RUN'] for r in rs]):.1%}); p_s median "
              f"{np.median([r['f']['f1'] for r in rs]):.2f} P; close at 1 h / 24 h over p_s, median "
              f"{np.median([r['c1'] / r['p_s'] for r in rs]):.2f} / {np.median([r['c24'] / r['p_s'] for r in rs]):.2f}")
    rng = np.random.default_rng(308)
    dev, test = sp["DEV"], sp["TEST"]
    print("\n== DEV: AUC (two-sided permutation p, 2,000 shuffles); above 0.5 = high values go with the outcome")
    print(f"   {'feature':<36}" + "".join(f"{o:>18}" for o in OUTCOMES) + f"{'DEV median':>12}")
    table = {}
    for k in FEATS:
        x = np.array([r["f"][k] for r in dev], float)
        rx = ranks(x)
        cells = []
        for o in OUTCOMES:
            y = np.array([r[o] for r in dev], bool)
            a = auc_r(rx, y)
            pa = perm(rx, y, rng)
            p = (1 + np.sum(np.abs(pa - 0.5) >= abs(a - 0.5) - 1e-12)) / (1 + PERM)
            table[k, o] = (a, p)
            cells.append(f"{a:.3f} (p {p:.3f})")
        print(f"   {k} {NAMES[k]:<33}" + "".join(f"{c:>18}" for c in cells) + f"{np.median(x):>12.3g}")
    verdict = {}
    for o in OUTCOMES:
        k = max(FEATS, key=lambda f_: (abs(table[f_, o][0] - 0.5), -FEATS.index(f_)))
        a_dev, p_dev = table[k, o]
        sign = 1.0 if a_dev >= 0.5 else -1.0
        xd = np.array([r["f"][k] for r in dev], float)
        cut = float(np.quantile(xd, 0.75 if sign > 0 else 0.25))
        flag_of = (lambda v: v >= cut) if sign > 0 else (lambda v: v <= cut)
        npos = {s: sum(r[o] for r in rs) for s, rs in sp.items()}
        print(f"\n== {o}: carried {k} ({NAMES[k]}), {'high' if sign > 0 else 'low'} values; DEV AUC {a_dev:.3f} "
              f"(p {p_dev:.3f}); flag = {k} {'>=' if sign > 0 else '<='} {cut:.4g} (DEV's "
              f"{'top' if sign > 0 else 'bottom'} quartile; flags {sum(flag_of(v) for v in xd)} of {len(dev)} DEV "
              f"coins)" + (f"  [fewer than 10 positives: DEV {npos['DEV']}, TEST {npos['TEST']}]"
                           if min(npos.values()) < 10 else ""))
        x = np.array([r["f"][k] for r in test], float)
        y = np.array([r[o] for r in test], bool)
        r_ = ranks(sign * x)
        a = auc_r(r_, y)
        pa = perm(r_, y, rng)
        p = (1 + np.sum(pa >= a - 1e-12)) / (1 + PERM)
        fl = np.array([flag_of(v) for v in x], bool)
        gain = np.array([r["gain"] for r in test])
        d = np.where(fl, gain, 0.0)
        bs = np.array([d[rng.integers(0, len(d), len(d))].mean() for _ in range(BOOT)])
        lo, hi = np.percentile(bs, 5), np.percentile(bs, 95)
        ball = np.array([gain[rng.integers(0, len(gain), len(gain))].mean() for _ in range(BOOT)])
        yk = np.array([r["KEEP"] for r in test], bool)
        yr = np.array([r["RUN"] for r in test], bool)
        print(f"   TEST ({len(test)} coins, {int(y.sum())} {o}): AUC {a:.3f}, one-sided permutation p {p:.3f}")
        print(f"   flagged {int(fl.sum())}: KEEP {yk[fl].mean() if fl.any() else float('nan'):.0%} vs "
              f"{yk[~fl].mean():.0%} unflagged, RUN {int(yr[fl].sum())} vs {int(yr[~fl].sum())}; flagged coins' close "
              f"at 24 h over p_s: median {np.median([r['c24'] / r['p_s'] for r, f_ in zip(test, fl) if f_] or [np.nan]):.2f}")
        print(f"   policy (20% kept to 24 h on the flagged): {d.mean():+.2f} points a coin [90% {lo:+.2f}, {hi:+.2f}] "
              f"vs selling all at g+300; reference, 20% kept on every coin: {gain.mean():+.2f} "
              f"[{np.percentile(ball, 5):+.2f}, {np.percentile(ball, 95):+.2f}]")
        lead = p < 0.05 and lo > 0
        verdict[o] = (lead, min(npos.values()) >= 10)
        print(f"   -> {'LEAD' if lead else 'not a lead'}")
    keep_lead = verdict["KEEP"][0]
    run_lead = verdict["RUN"][0] and verdict["RUN"][1]
    print(f"\nVERDICT: {'a lead' if keep_lead or run_lead else 'no lead'} "
          f"(KEEP: {'lead' if keep_lead else 'no'}; RUN: "
          f"{'lead' if run_lead else 'no' if verdict['RUN'][1] else 'too few positives, reported only'}). No HOLDOUT.")


def main() -> None:
    import logging
    logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    logging.getLogger("memebot.utils.http").setLevel(logging.DEBUG)      # shows each 429 wait
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("download")
    d.add_argument("--data", type=Path, default=DATA)
    d.add_argument("--rate", type=float, default=0.4)
    d.add_argument("--workers", type=int, default=1)
    a = sub.add_parser("analyse")
    a.add_argument("--data", type=Path, default=DATA)
    args = ap.parse_args()
    if args.cmd == "download":
        asyncio.run(download(args.data, args.rate, args.workers))
    else:
        analyse(args.data)


if __name__ == "__main__":
    main()
