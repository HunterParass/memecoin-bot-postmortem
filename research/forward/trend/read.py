"""TREND forward read (research/forward/REGISTER.md, section TREND). Frozen on Dec 1, 2026.

Two rules from round6/trend, unchanged, each read on its own claim ("safer for less": a smaller worst fall than
holding, beyond what random timing with the same time in the market gives):
  A  the 200-day line on SPY: hold SPY (total return) while its close is above its 200-day average, else T-bills;
     signal at a close, trade at the next close; 2 bps a side on the fund and on the T-bill fund.
  B  volatility targeting on QQQ: at each month-end close set the weight min(1, 10% / the last 21 trading days'
     volatility x sqrt(252)), traded at the next close, the rest in T-bills; 4 bps x the change in weight.
Each enters the window in the state its signal says (signals use prices before the window). Bar per rule (final
read): worst fall smaller than holding's with P = max(P_boot, P_rand) < 0.025 (0.05 split over the 2 rules); P_boot
is the source's paired circular block bootstrap (63-day blocks, 10,000), P_rand its 10,000 random timings. Sharpe
against holding is reported (test 1), not required.

  python -I read.py --read 1|2|...|final          the registered reads (refuse to run before their dates)
  python -I read.py --historical START END        validation on a past window (END before 2026-12-01)
Options: --raw DIR (downloads; default <scratch>/trend_<mode>), --b N (resamples; default 10,000).

Copied byte for byte from research/quant/round6/trend/: common.py (loading, signals, backtest, metrics, tests) and
rules.py (assets and the variant runner); tests() below is score.py's, copied (score.py runs on import).
Data as in the source: Yahoo's chart API (SPY, QQQ: closes and dividends; one request each), the Ken French daily
factors (cash until its last day), the US Treasury's 13-week bill rate after it.
"""
import argparse
import datetime as dt
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import common as C  # noqa: E402
import rules as R  # noqa: E402

import fwcommon as fw  # noqa: E402

RULES = {"A_MA200_SPY": ("MA", {"n": 200}, "SPY"), "B_VOL21_10pct_QQQ": ("VOL", {"window": 21, "target": 0.10}, "QQQ")}
WINDOW_START = dt.date(2026, 12, 1)
FINAL_YEARS = 7
READS = {str(n): {"end": dt.date(2026 + n, 11, 30), "not_before": dt.date(2026 + n, 12, 10)}
         for n in range(1, FINAL_YEARS)}
READS["final"] = {"end": dt.date(2026 + FINAL_YEARS, 11, 30), "not_before": dt.date(2026 + FINAL_YEARS, 12, 10)}
ALPHA_EACH, ALPHA_EARLY = 0.025, 0.001
FRENCH = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_Factors_daily_CSV.zip"


def fetch(raw: Path, end: dt.date, historical: bool):
    """Yahoo's daily history of SPY and QQQ (to the end day), the French daily factors, the Treasury's bill rates."""
    y = fw.newdir(raw, "yahoo")
    p2 = int(dt.datetime(end.year, end.month, end.day, tzinfo=dt.timezone.utc).timestamp()) + 86400
    if historical:
        p2 = min(p2, int(dt.datetime(2026, 11, 30, tzinfo=dt.timezone.utc).timestamp()))
    for t in ("SPY", "QQQ"):
        f = y / f"{t}.json"
        if not f.exists():
            for k in range(6):
                try:
                    body = fw.get(f"https://query{1 + k % 2}.finance.yahoo.com/v8/finance/chart/{t}?period1=0"
                                  f"&period2={p2}&interval=1d&events=div,split", gap=3.0, tries=2)
                    json.loads(body)["chart"]["result"][0]
                    f.write_bytes(body)
                    break
                except (RuntimeError, ValueError, KeyError, TypeError):
                    time.sleep(300)     # Yahoo is shared: wait 5 minutes, same User-Agent
            else:
                sys.exit(f"Yahoo did not answer for {t}: run again later")
    fr = fw.newdir(raw, "french")
    if not (fr / "F-F_Research_Data_Factors_daily_CSV.zip").exists():
        (fr / "F-F_Research_Data_Factors_daily_CSV.zip").write_bytes(fw.get(FRENCH, gap=3.0))
    tr = fw.newdir(raw, "treasury")
    for yr in range(2025, end.year + 1):
        f = tr / f"bills_{yr}.csv"
        if not f.exists() or f.stat().st_size == 0:
            f.write_bytes(fw.treasury_year_csv(yr))   # Amendment 1 (Dec 1, 2026): the Treasury's new archive files


def asset(raw: Path, t: str, end: dt.date):
    C.RAW = str(raw)                       # common.py reads its paths and data end at call time
    C.STOCK_END = end.isoformat()
    return R.stock_asset(t)


def tests(fam, pr, ann, block, B, N):
    """round6/trend score.py's tests(), copied: paired block bootstrap and random timing, Sharpe and drawdown."""
    net, hold, cash = pr["net"], pr["hold"], pr["cash"]
    obs_s, obs_d = C.sharpe(net, cash, ann), C.max_dd(net)
    pb_s, pb_d = C.block_bootstrap(net, hold, cash, ann, block, B=B)
    kind = {"VOL": "blocks", "CVOL": "blocks", "GEM": "spells"}.get(fam, "binary")
    pr_s, pr_d = C.random_timing(pr["held"], kind, pr["make"], cash, ann, obs_s, obs_d, N=N, block_id=pr["block"])
    return {"sharpe_minus_hold": obs_s - C.sharpe(hold, cash, ann), "dd_minus_hold": obs_d - C.max_dd(hold),
            "P_boot_sharpe": pb_s, "P_rand_sharpe": pr_s, "P_sharpe": max(pb_s, pr_s),
            "P_boot_dd": pb_d, "P_rand_dd": pr_d, "P_dd": max(pb_d, pr_d)}


def evaluate(fam, params, a, start, end, b=10_000, early=False):
    o = R.run(fam, params, a)
    pr = R.period_returns(fam, a, o, pd.Timestamp(start), pd.Timestamp(end))
    ann = a.attrs["ann"]
    binary = fam not in ("VOL", "CVOL")
    rule = C.summarize(pr["dates"], pr["net"], pr["cash"], pr["held"], ann, pr["hold"], pr["level"], 20, binary)
    hold = C.summarize(pr["dates"], pr["hold"], pr["cash"], np.ones(len(pr["hold"])), ann, pr["hold"], binary=False)
    t = tests(fam, pr, ann, 63, b, b)
    a_ = ALPHA_EARLY if early else ALPHA_EACH
    passes = bool(t["dd_minus_hold"] > 0 and t["P_dd"] < a_)
    return {"rule": rule, "hold": hold, "tests": t, "alpha_used": a_, "passes": passes,
            "verdict": "PASS (safer for less)" if passes else ("FAIL" if not early else "no early claim"),
            "_daily": {"dates": [str(x.date()) for x in pr["dates"]], "net": pr["net"].tolist(),
                       "hold": pr["hold"].tolist()}}


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--read", choices=list(READS))
    g.add_argument("--historical", nargs=2, metavar=("START", "END"))
    ap.add_argument("--raw")
    ap.add_argument("--b", type=int, default=10_000)
    a = ap.parse_args()
    if a.read:
        start, end = WINDOW_START, READS[a.read]["end"]
        fw.guard("forward", end, READS[a.read]["not_before"])
        mode, early = f"read{a.read}", a.read != "final"
    else:
        start, end = (dt.date.fromisoformat(x) for x in a.historical)
        fw.guard("historical", end)
        mode, early = "historical", False
    raw = Path(a.raw) if a.raw else fw.newdir(fw.SCRATCH, f"trend_{mode}")
    fetch(raw, end, mode == "historical")
    res = {"mode": mode, "window": [str(start), str(end)], "rules": {}}
    for name, (fam, params, t) in RULES.items():
        x = evaluate(fam, params, asset(raw, t, end), start, end, b=a.b, early=early)
        res["rules"][name] = x
        print(name, json.dumps({k: v for k, v in x.items() if k != "_daily"}, default=float), flush=True)
    (raw / "result.json").write_text(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    main()
