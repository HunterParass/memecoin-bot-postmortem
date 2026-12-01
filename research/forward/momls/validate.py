"""MOMLS validation on past windows that end by Aug 1, 2024 (downloads into --raw). Writes validation.json.

A. The source's own numbers. round9/mlquant's 30-day momentum long/short baseline (test T2's "momentum" row: daily
   at 00:00 UTC, its monthly top 20 from universe.csv, long the top fifth and short the bottom fifth at +-0.5/n,
   gross, normal and doubled costs, real funding) on its development months (decisions Jan 1, 2021 - Jul 31, 2024),
   rebuilt with read.py's engine, cost model and data path (daily candles and funding files from data.binance.vision),
   compared with mlquant's TABLES.md. mlquant used 4-hour candles; the 00:00 closes are the same trades.
B. The registered rule (weekly, top 5 and bottom 5 of read.py's own weekly top 20, 1x a side) on Jun 1, 2020 -
   Jul 29, 2024 (217 weeks), exactly as read.py runs it: members, picks, turnover, costs, funding, and how its weekly
   top 20 overlaps mlquant's monthly one. These years were the source's development years, not the lead's scored
   months (Aug 2024 - Nov 2026), which are never read here.

  python -I validate.py --raw <a scratch folder>        (about 2 hours of downloads the first time)
"""
import argparse
import csv
import datetime as dt
import importlib.util
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import fwcommon as fw  # noqa: E402
import read as R  # noqa: E402

SRC = HERE.parent.parent / "quant" / "round9" / "mlquant"
DEV = (dt.date(2021, 1, 1), dt.date(2024, 8, 1))        # decisions Jan 1, 2021 - Jul 31, 2024
HIST = (dt.date(2020, 6, 1), dt.date(2024, 7, 29))
# mlquant's PLAN.md amendment (Dec 1, ~15:55): member-months dropped by its 5%-missing-candles rule
DROPPED = {"2022-04": {"LUNAUSDT", "SOLUSDT", "FTMUSDT", "WAVESUSDT", "XRPUSDT", "NEARUSDT", "SANDUSDT", "MANAUSDT"}}
# mlquant TABLES.md, "Development (2021-01 to 2024-07)", T2 momentum: CAGR, $2,000, Sharpe, worst drop, turnover a
# year, costs a year, funding a year
SOURCE = {"gross": (0.140, 3196, 0.34, -0.32, 142, 0.0, -0.027),
          "base": (-0.083, 1463, -0.22, -0.52, 142, 0.218, -0.027),
          "double": (-0.263, 669, -0.78, -0.74, 142, 0.436, -0.027)}


def mlquant_masked():
    """mlquant's own ticker filter (it maps a few tickers to codes in universe.csv); used in memory only."""
    spec = importlib.util.spec_from_file_location("mlq_common", SRC / "common.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.masked


def source_members(listing):
    masked = mlquant_masked()
    code = {masked(s): s for s in listing}
    uni = defaultdict(list)
    for r in csv.DictReader(open(SRC / "universe.csv", encoding="utf-8")):
        uni[r["month"]].append(code.get(r["symbol"], r["symbol"]))
    return uni


def part_a(raw: Path, listing):
    uni = source_members(listing)
    d0 = DEV[0] - dt.timedelta(days=31)
    n_days = (DEV[1] - d0).days
    months = R.months_of(DEV[0], DEV[1] - dt.timedelta(days=1))
    needs = defaultdict(set)
    fneeds = defaultdict(set)
    for M in months:
        for s in uni[M]:
            needs[s].update({R.month_add(M, -1), M})
            # a settlement at 00:00 on the 1st is the last day's: the next month's file too, but never Aug 2024's
            # (the 00:00 Aug 1, 2024 settlement of the last decision is left out: the scored months stay unread)
            fneeds[s].update(m for m in (M, R.month_add(M, 1)) if m <= "2024-07")
    kf = R.fetch_klines(raw, needs, listing)
    ff, fmiss = R.fetch_funding(raw, fneeds, listing)
    syms = sorted(needs)
    close, qv = R.load_daily(kf, syms, d0, n_days)
    F = R.load_funding(ff, syms, d0, n_days)
    cf = pd.DataFrame(close).ffill().to_numpy()
    Rr = np.zeros_like(close)
    with np.errstate(divide="ignore", invalid="ignore"):
        Rr[1:] = np.nan_to_num(cf[1:] / cf[:-1] - 1.0, nan=0.0, posinf=0.0, neginf=0.0)
    pos = {s: j for j, s in enumerate(syms)}
    k_first = (DEV[0] - d0).days
    days = list(range(k_first, n_days))
    W, C = np.zeros((len(days), len(syms))), np.zeros((len(days), len(syms)))
    name_rank = np.argsort(np.argsort(np.array(syms)))
    for i, k0 in enumerate(days):
        t = d0 + dt.timedelta(days=k0)
        M = f"{t:%Y-%m}"
        c = close[k0 - 1]
        lag = np.where(np.isfinite(close[k0 - 31]), close[k0 - 31], close[k0 - 32])  # mlquant: the last close
        with np.errstate(invalid="ignore", divide="ignore"):                       # within a day of t - 30 days
            score = np.log(c) - np.log(lag)
        mem = np.zeros(len(syms), bool)
        mem[[pos[s] for s in uni[M] if s in pos and s not in DROPPED.get(M, set())]] = True
        ok = np.nonzero(mem & np.isfinite(c) & np.isfinite(score))[0]
        if len(ok) >= 2:
            n = max(1, len(ok) // 5)
            srt = ok[np.lexsort((name_rank[ok], -score[ok]))]
            W[i, srt[:n]], W[i, srt[-n:]] = 0.5 / n, -0.5 / n
        C[i] = R.FEE + R.slippage(np.nan_to_num(qv[k0 - 30:k0], nan=0.0).mean(0))
    out = {"funding_files_missing": fmiss, "decisions": len(days)}
    for name, mult in (("gross", 0.0), ("base", 1.0), ("double", 2.0)):
        v, turn, cost, fund = R.simulate(iter(W[:, None, :]), Rr[k_first:], F[k_first:], C * mult,
                                         list(range(len(days))), len(days))
        lr = np.diff(np.log(v[0]))
        yrs = len(lr) / 365
        eq = np.exp(np.cumsum(lr))
        mine = (float(np.exp(lr.sum() / yrs) - 1), float(2000 * np.exp(lr.sum())),
                float(lr.mean() / lr.std(ddof=1) * np.sqrt(365)), float((eq / np.maximum.accumulate(eq) - 1).min()),
                float(turn.sum() / yrs), float(cost.sum() / yrs), float(fund.sum() / yrs))
        keys = ("cagr", "usd_2000", "sharpe", "worst_drop", "turnover_per_year", "costs_per_year", "funding_per_year")
        out[name] = {"read_py": dict(zip(keys, mine)), "source_tables_md": dict(zip(keys, SOURCE[name])),
                     "abs_diff": dict(zip(keys, (abs(a - b) for a, b in zip(mine, SOURCE[name]))))}
        print(name, {k: round(x, 4) for k, x in zip(keys, mine)}, flush=True)
    return out, uni


def part_b(raw: Path, uni):
    n_weeks = (HIST[1] - HIST[0]).days // 7
    b = R.build(raw, HIST[0], n_weeks)
    res = R.evaluate(b)
    sizes = [len(p["members"]) for p in b["per"]]
    overlap = []
    for p in b["per"]:
        M = p["t"][:7]
        if M in uni:
            ours = {r[0] for r in p["members"]}
            overlap.append(len(ours & set(uni[M])) / max(len(ours), 1))
    always = set.intersection(*({r[0] for r in p["members"]} for p in b["per"]))
    # the pre-filter's recall: the worst trade-count rank among each week's top 20 (150 = the cut)
    worst = [max(b["prefilter"][p["t"][:7]].index(r[0]) + 1 for r in p["members"]) for p in b["per"]]
    out = {k: v for k, v in res.items() if not k.startswith("_")}
    out["mechanics"] = {
        "weeks": len(b["per"]), "top20_size_min": min(sizes), "top20_size_median": float(np.median(sizes)),
        "weeks_with_fewer_than_20": int(sum(s < 20 for s in sizes)),
        "perps_ever_in_top20": len(b["used"]), "always_in_top20": sorted(fw.safe(s) for s in always),
        "overlap_with_mlquant_monthly_top20_mean": float(np.mean(overlap)) if overlap else None,
        "overlap_min": float(np.min(overlap)) if overlap else None,
        "prefilter_worst_member_rank_max": int(max(worst)),
        "prefilter_worst_member_rank_median": float(np.median(worst)),
        "weeks_with_a_member_ranked_beyond_100": int(sum(w > 100 for w in worst)),
        "funding_files_missing": b["funding_missing"],
        "excluded_by_name": b["excluded_by_name"],
        "first_picks": [{"t": p["t"], "long": [fw.safe(s) for s in p["long"]],
                         "short": [fw.safe(s) for s in p["short"]]} for p in b["per"][:2]]}
    print(json.dumps({k: v for k, v in out.items() if k != "mechanics"}, indent=1, default=float), flush=True)
    print(json.dumps(out["mechanics"], indent=1), flush=True)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    a = ap.parse_args()
    raw = Path(a.raw)
    fw.guard("historical", max(DEV[1], HIST[1]))
    assert max(DEV[1], HIST[1]) <= R.HIST_END_MAX
    listing = R.fetch_listing(raw)
    out = {"note": "every window ends by 2024-08-01; nothing from the lead's scored months or later is read"}
    out["A_source_momentum_dev"], uni = part_a(raw, listing)
    out["B_registered_rule_2020_06_to_2024_07"] = part_b(raw, uni)
    (HERE / "validation.json").write_text(json.dumps(out, indent=1, default=float))


if __name__ == "__main__":
    main()
