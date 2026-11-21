"""E120 on a lossy stream: how many of the early model's buy decisions change when the feed silently drops a share of
each coin's curve trades (round 3, free-feed).

Old history, the discovery days E120's parity uses (Aug - Sep 2026, before the blind). For every look of E120's
universe, the bot's own feature code (memebot/strategy/early_model.py) runs twice: on the coin's whole tape, and on
the tape with each trade dropped at random at the given rate (the free stream missed ~0.5% of curve trades, measured
Nov 21). Prints counts only: looks, buys, decisions that flip, and how far the forecast moves. No price or return.

  QLAB_DATA=/path/to/ClaudeBot-data python research/quant/round3/free-feed/ff_drop_e120.py [day ...]
"""

from __future__ import annotations

import json
import random
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))

import e120_parity as ep  # noqa: E402

from memebot.strategy import early_model as em  # noqa: E402
from memebot.strategy.gbm_text import TextGBM  # noqa: E402

RATES = (0.005, 0.01, 0.02)
OUT = Path(__file__).resolve().parent / "out" / "drop_e120.json"


def looks_of_day(lab, wild, day: str):
    """E120's looks of the day, built as e120_parity.day_rows builds them: (live, trades up to q + 1 s, q, market and
    regime features)."""
    cdf = wild.lab_coins(lab, day)
    if cdf.empty:
        return
    known = cdf[cdf["day"] <= day]
    uni = wild.universe(known)
    u = known[uni]
    market = em.Market([(float(a), ep._num(b), ep._num(c)) for a, b, c in zip(u["t60"], u["t85"], u["g"])])
    o = cdf[cdf["bought"] & cdf["ret"].notna() & cdf["exit_ts"].notna()] if "ret" in cdf else cdf.iloc[:0]
    o = o.sort_values("exit_ts")
    regime = em.Regime([(float(a), float(b)) for a, b in zip(o["exit_ts"], o["ret"])])
    earlier = set(known.loc[(known["day"] < day) & uni, "mint"])
    today = known[(known["day"] == day) & uni].sort_values("t60").drop_duplicates("mint")
    today = today[~today["mint"].isin(earlier)]
    c = lab.con()
    w = lab.wallets(day, c=c)
    if w.empty:
        c.close()
        return
    wt, cv = wild.coin_arrays(w), wild.coin_arrays(lab.curve(day, c=c))
    c.close()
    for coin in today.to_dict("records"):
        mint = coin["mint"]
        tape = wild.merge_trades(wt.get(mint), cv.get(mint))
        live = {"t60": float(coin["t60"]), "seen_ts": float(coin["seen_ts"]), "seen_px": float(coin["seen_px"]),
                "seen_high": float(coin["seen_high"]), "created": ep._num(coin["created"]),
                "t85": ep._num(coin["t85"]), "tape_vol": float(coin["tape_vol"]), "tape_n": int(coin["tape_n"])}
        if tape is None or not len(tape[0]) or not em.decides(live, ep._num(coin["g"])):
            continue
        q = em.decision_time(live["seen_ts"])
        n = int(np.searchsorted(tape[0], q + 1.0, side="right"))
        trades = list(zip(tape[0][:n].tolist(), tape[1][:n].tolist(), tape[2][:n].tolist(), tape[3][:n].tolist()))
        extra = {**market.features(q), **regime.features(q)}
        yield mint, live, trades, q, extra


def main(argv: list[str]) -> None:
    lab, fin = ep.labs()
    wild = fin.wild
    meta = json.loads((fin.MODELS / "early_look_gbm.json").read_text())
    out = {r: Counter() for r in RATES}
    for day in argv or lab.days():
        path = fin.MODELS / f"early_look_gbm_{day}.txt"
        if day < meta["start"] or not path.exists():
            continue
        model = TextGBM.load(path)
        for mint, live, trades, q, extra in looks_of_day(lab, wild, day):
            f = em.tape_features(live, trades, q)
            f.update(extra)
            pred, buy = em.decide(model, f)
            for r in RATES:
                rng = random.Random(f"{mint}:{r}")
                kept = [t for t in trades if rng.random() >= r]
                f2 = em.tape_features(live, kept, q)
                f2.update(extra)
                pred2, buy2 = em.decide(model, f2)
                c = out[r]
                c["looks"] += 1
                c["trades"] += len(trades)
                c["dropped"] += len(trades) - len(kept)
                c["buys_whole_tape"] += buy
                c["buys_lossy_tape"] += buy2
                c["flips"] += buy != buy2
                c["lost_buys"] += buy and not buy2
                c["new_buys"] += buy2 and not buy
                c["forecast_moved_over_0.001"] += abs(pred2 - pred) > 1e-3
        print(day, dict(out[RATES[0]]), flush=True)
    res = {str(r): dict(c) for r, c in out.items()}
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
