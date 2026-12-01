"""Build the daily table the simulation reads, and the data checks (PLAN.md section 2 and amendment 1). Prints
mechanics only: counts, gaps, and how far two sources disagree; never a rate level, spread or return.

  python -I research/quant/round8/multiply/build.py --raw <scratch>/r8multiply --out <scratch>/r8multiply/built
         --checks research/quant/round8/multiply/checks.json

Kamino's reserve history carries the borrow index (cumulativeBorrowRate), utilisation and fees only until Jun 3
2024 (its schema changed then). The stated borrow APY understates a real debt's growth (by 0.46% over those
234 days), so the debt grows by what lenders really received (the deposits' exchange rate), grossed up by
utilisation x (1 - take rate) (amendment 2, chosen on those fit-period days; it matched the index to 0.02%).

Output: <out>/daily.csv, one row per UTC day, columns:
  V_<LST>              SOL per token at 00:00 UTC (stakeroute's lst_daily.csv)
  <res>_idx            debt index from lenders' real growth grossed up to borrowers (amendment 2; used)
  <res>_idxapy         debt index from the day's mean stated borrow APY: x (1 + APY_t)^(1/365) (sensitivity)
  <res>_rawidx         Kamino's own borrow index, where it exists (Oct 12 2023 - Jun 3 2024, main market)
  <res>_apy, _util, _supply, _take, _ltv, _liq   borrow APY, utilisation (borrowed / deposited value), lenders' APY,
                       Kamino's take rate, the reserve's own LTV and liquidation threshold (not the elevation group's)
  R_<res>              Kamino's recorded LST oracle / SOL oracle (same market), for the LST reserves
  stk_<LST>, bsb_<LST> Kamino's stakingApy and borrowInterestApy (borrow-and-staking-apys), daily means
  llama_supply         DefiLlama's lenders' apyBase for Kamino's main-market SOL
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
LST_CSV = HERE.parent / "stakeroute" / "lst_daily.csv"
SOL_OF = {"main_JitoSOL": "main_SOL", "main_mSOL": "main_SOL", "main_jupSOL": "main_SOL", "jito_JitoSOL": "jito_SOL",
          "mnde_mSOL": "mnde_SOL"}
LST_OF = {"main_JitoSOL": "JitoSOL", "main_mSOL": "mSOL", "main_jupSOL": "jupSOL", "jito_JitoSOL": "JitoSOL",
          "mnde_mSOL": "mSOL"}
RES = ["main_SOL", "main_JitoSOL", "main_mSOL", "main_jupSOL", "jito_SOL", "jito_JitoSOL", "mnde_SOL", "mnde_mSOL"]


def num(x) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return np.nan


def load_hist(raw: Path, name: str) -> pd.DataFrame:
    rows = []
    for f in sorted((raw / "kamino_hist").glob(f"{name}_*.json")):
        for h in json.loads(f.read_text())["history"]:
            m = h["metrics"]
            ltv = m.get("loanToValuePct", m.get("loanToValue"))
            rows.append({"date": pd.Timestamp(h["timestamp"][:10]), "rawidx": num(m.get("cumulativeBorrowRate")),
                         "apy": num(m.get("borrowInterestAPY")), "util_old": num(m.get("utilizationRatio")),
                         "util": num(m.get("borrowTvl")) / num(m.get("depositTvl")) if num(m.get("depositTvl"))
                         else np.nan,
                         "supply": num(m.get("supplyInterestAPY")), "take": num(m.get("protocolTakeRate")),
                         "bfee": num(m.get("borrowFeePercentage")), "ffee": num(m.get("flashLoanFeePercentage")),
                         "ltv": num(ltv), "liq": num(m.get("liquidationThreshold")),
                         "oracle": num(m.get("assetOraclePriceUSD")), "curve": json.dumps(m.get("borrowCurve")),
                         "xr": num(m.get("exchangeRate"))})
    return pd.DataFrame(rows).drop_duplicates("date", keep="last").set_index("date").sort_index()


def apy_index(df: pd.DataFrame, name: str, checks: dict) -> pd.Series:
    """Debt index from the daily mean APY; a day without an APY uses the previous day's (counted)."""
    days = pd.date_range(df.index[0], df.index[-1], freq="D")
    apy = df["apy"].reindex(days).to_numpy(dtype=float)
    bad = int(np.sum(np.isfinite(apy) & ((apy < 0) | (apy > 10))))
    apy = np.where(np.isfinite(apy) & (apy >= 0) & (apy <= 10), apy, np.nan)
    missing = int(np.isnan(apy).sum())
    filled = pd.Series(apy, index=days).ffill().fillna(0).to_numpy()
    idx = np.cumprod(np.r_[1.0, (1 + filled[1:]) ** (1 / 365)])
    checks[name] = {"first": str(days[0].date()), "last": str(days[-1].date()), "days": len(days),
                    "apy_rows": int(df["apy"].notna().sum()), "apy_out_of_range_days": bad,
                    "apy_missing_days_filled_with_previous": missing,
                    "raw_index_days": int(df["rawidx"].notna().sum())}
    return pd.Series(idx, index=days)


def real_index(df: pd.DataFrame, name: str, checks: dict) -> pd.Series:
    """Debt index from what lenders really got (amendment 2): the deposits' daily growth (1 / exchangeRate) divided
    by utilisation x (1 - take rate). Interest paid by borrowers, less Kamino's cut, is what lenders receive, so this
    is the borrowers' real rate; on Oct 2023 - Jun 2024 it matched Kamino's own borrow index to 0.02% (the stated
    APY missed by 0.46%). A day where it is missing, negative or over 1,000% a year uses the stated APY (counted)."""
    days = pd.date_range(df.index[0], df.index[-1], freq="D")
    x = df.reindex(days)
    s = (1 / x["xr"]).interpolate(limit_area="inside")
    lb = np.log(s / s.shift(1)) / (x["util"].ffill() * (1 - x["take"].ffill()))
    ok = np.isfinite(lb) & (lb >= 0) & (lb <= np.log(11) / 365)
    lb_apy = np.log1p(x["apy"].ffill().fillna(0)) / 365
    lb = lb.where(ok, lb_apy)
    lb.iloc[0] = 0.0
    checks[name]["real_rate_days_from_stated_apy"] = int((~ok).sum() - 1)
    return pd.Series(np.exp(np.cumsum(lb.to_numpy())), index=days)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--checks", required=True)
    a = ap.parse_args()
    raw, out = Path(a.raw), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    checks: dict = {"index": {}, "apy_index_vs_kamino_index": {}, "util_vs_old_field": {},
                    "oracle_ratio_vs_pool_value": {}, "fees_while_recorded": {}, "curves": {}}
    lst = pd.read_csv(LST_CSV, parse_dates=["date"]).set_index("date")[["JitoSOL", "mSOL", "jupSOL"]]
    table = lst.add_prefix("V_")
    hist = {name: load_hist(raw, name) for name in RES}
    for name in RES:
        df = hist[name]
        if name.endswith("_SOL"):
            idx_apy = apy_index(df, name, checks["index"])
            idx = real_index(df, name, checks["index"])
            table = table.join(idx.rename(f"{name}_idx"), how="outer")
            table = table.join(idx_apy.rename(f"{name}_idxapy"), how="outer")
            for col in ["rawidx", "apy", "util", "supply", "take", "ltv", "liq"]:
                table = table.join(df[col].rename(f"{name}_{col}"), how="outer")
            # the APY-built index against Kamino's own index, over 7-day windows where both exist (points a year)
            r = df["rawidx"].dropna()
            if r.size > 30:
                for lab, cand in [("stated_apy", idx_apy), ("lenders_grossed_up (used)", idx)]:
                    both = pd.concat([r, cand], axis=1, keys=["raw", "c"], sort=True).dropna()
                    g = (both / both.shift(7)) ** (365 / 7) - 1
                    d = ((g["c"] - g["raw"]) * 100).dropna()
                    tot = (both["c"].iloc[-1] / both["c"].iloc[0]) / (both["raw"].iloc[-1] / both["raw"].iloc[0]) - 1
                    checks["apy_index_vs_kamino_index"][f"{name} {lab}"] = {
                        "from": str(both.index[0].date()), "to": str(both.index[-1].date()), "weeks": int(d.size),
                        "median_abs_points": round(float(d.abs().median()), 3),
                        "p95_abs_points": round(float(d.abs().quantile(0.95)), 3),
                        "whole_span_debt_growth_difference_pct": round(float(tot * 100), 4)}
                u = (df["util"] - df["util_old"]).dropna()
                checks["util_vs_old_field"][name] = {"days": int(u.size),
                                                     "median_abs_points": round(float(u.abs().median() * 100), 3)}
                checks["fees_while_recorded"][name] = {
                    "days": int(df["bfee"].notna().sum()), "borrow_fee_values": sorted(df["bfee"].dropna().unique()),
                    "flash_fee_values": sorted(df["ffee"].dropna().unique())}
            curves = df["curve"].ne(df["curve"].shift()).cumsum()
            checks["curves"][name] = [{"from": str(g.index[0].date()), "curve": json.loads(g["curve"].iloc[0])}
                                      for _, g in df.groupby(curves)]
        else:
            for col in ["ltv", "liq"]:
                table = table.join(df[col].rename(f"{name}_{col}"), how="outer")
    for name, sol in SOL_OF.items():
        table = table.join((hist[name]["oracle"] / hist[sol]["oracle"]).rename(f"R_{name}"), how="outer")
        dev = ((table[f"R_{name}"] / table[f"V_{LST_OF[name]}"] - 1) * 1e4).dropna()
        per = {}
        for lab, lo, hi in [("2023", "2023-01-01", "2023-12-31"), ("2024H1", "2024-01-01", "2024-06-30"),
                            ("2024H2", "2024-07-01", "2024-12-31"), ("2025", "2025-01-01", "2025-12-31"),
                            ("2026", "2026-01-01", "2026-12-31")]:
            x = dev[lo:hi]
            if x.size:
                per[lab] = {"days": int(x.size), "median_bps": round(float(x.median()), 2),
                            "min_bps": round(float(x.min()), 1), "max_bps": round(float(x.max()), 1),
                            "days_abs_over_50bps": int((x.abs() > 50).sum())}
        checks["oracle_ratio_vs_pool_value"][name] = per
    checks["oracle_ratio_vs_pool_value"]["note"] = (
        "Only JitoSOL's is an independent check (Jito's own pool value). The mSOL and jupSOL values come from the "
        "same Kamino oracles (stakeroute's method), so their rows repeat JitoSOL's by construction.")
    for n in ["JitoSOL", "mSOL", "jupSOL"]:
        rows = []
        for f in sorted((raw / "kamino_bs").glob(f"main_{n}_*.json")):
            rows += [{"date": pd.Timestamp(x["createdOn"][:10]), f"stk_{n}": num(x.get("stakingApy")),
                      f"bsb_{n}": num(x.get("borrowInterestApy"))} for x in json.loads(f.read_text())]
        table = table.join(pd.DataFrame(rows).groupby("date").mean(), how="outer")
    ll = json.loads((raw / "llama" / "kamino_sol_supply.json").read_text())["data"]
    lls = pd.DataFrame([{"date": pd.Timestamp(x["timestamp"][:10]), "llama_supply": num(x.get("apyBase"))}
                        for x in ll]).groupby("date").last()["llama_supply"] / 100
    table = table.join(lls, how="outer")
    # DefiLlama's lenders' rate (a third-party copy) and Kamino's own against the stated borrow APY x utilisation x
    # (1 - take rate): differences only (points a year). The borrow-and-staking endpoint's borrow APY is the LST
    # reserve's own (borrowing JitoSOL), not SOL's, so only its stakingApy is used.
    implied = table["main_SOL_apy"] * table["main_SOL_util"] * (1 - table["main_SOL_take"])
    d2 = ((table["llama_supply"] - implied) * 100).dropna()
    d3 = ((table["main_SOL_supply"] - implied) * 100).dropna()
    checks["borrow_sources"] = {
        "llama_supply_vs_borrow_x_util_x_(1-take)": {"days": int(d2.size), "median_abs_points":
                                                     round(float(d2.abs().median()), 3),
                                                     "p95_abs_points": round(float(d2.abs().quantile(0.95)), 3)},
        "kamino_supply_vs_borrow_x_util_x_(1-take)": {"days": int(d3.size), "median_abs_points":
                                                      round(float(d3.abs().median()), 3),
                                                      "p95_abs_points": round(float(d3.abs().quantile(0.95)), 3)}}
    table.index.name = "date"
    table.to_csv(out / "daily.csv", float_format="%.12g")
    Path(a.checks).write_text(json.dumps(checks, indent=1, default=float))
    print(f"daily.csv: {len(table)} days, {table.index[0].date()} - {table.index[-1].date()}")
    for k in ["index", "apy_index_vs_kamino_index", "util_vs_old_field", "fees_while_recorded", "borrow_sources"]:
        print(k, json.dumps(checks[k], default=float))
    print("oracle ratio vs pool value, JitoSOL:", json.dumps(checks["oracle_ratio_vs_pool_value"]["main_JitoSOL"]))
    for k, v in checks["curves"].items():
        print("curve changes", k, len(v))


if __name__ == "__main__":
    main()
