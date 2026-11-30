"""Shared loaders and the weekly simulation for the lending-rotation study (rules in PLAN.md)."""
from __future__ import annotations

import csv
import datetime as dt
import glob
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch import POOLS, RAW  # noqa: E402

HERE = Path(__file__).resolve().parent
FIT_END = pd.Timestamp("2024-12-01")          # last Sunday of the fit period
SCORE_START = pd.Timestamp("2024-12-02")      # first scored Monday
SCORE_END = pd.Timestamp("2026-11-29")        # last scored Sunday (104 weeks)
SEED = 20261130

GROUPS = {
    "usdc_sol": {"pools": ["sol_usdc_kamino", "sol_usdc_save", "sol_usdc_jupiter", "sol_usdc_marginfi"],
                 "stay": "sol_usdc_kamino", "chain": "solana", "floor": 5e6, "unit": "USD"},
    "sol_sol": {"pools": ["sol_sol_kamino", "sol_sol_save", "sol_sol_jupiter", "sol_sol_marginfi"],
                "stay": "sol_sol_kamino", "chain": "solana", "floor": 5e6, "unit": "SOL"},
    "usdc_eth": {"pools": [p for p in POOLS if p.startswith("eth_usdc_")],
                 "stay": "eth_usdc_aave", "chain": "ethereum", "floor": 20e6, "unit": "USD"},
}
LABEL = {
    "sol_usdc_kamino": "Kamino", "sol_usdc_save": "Save", "sol_usdc_jupiter": "Jupiter Lend",
    "sol_usdc_marginfi": "MarginFi", "sol_sol_kamino": "Kamino", "sol_sol_save": "Save",
    "sol_sol_jupiter": "Jupiter Lend", "sol_sol_marginfi": "MarginFi", "eth_usdc_aave": "Aave v3",
    "eth_usdc_compound": "Compound v3", "eth_usdc_sparklend": "SparkLend", "eth_usdc_sparksavings": "Spark Savings",
    "eth_usdc_morpho_steak1": "Morpho Steakhouse (1)", "eth_usdc_morpho_steak2": "Morpho Steakhouse (2)",
    "eth_usdc_morpho_gtprime": "Morpho Gauntlet Prime", "eth_usdc_morpho_arm": "Morpho ARM",
    "eth_usdc_morpho_bbq": "Morpho BBQ", "eth_usdc_morpho_rox": "Morpho ROX", "eth_usdc_morpho_pendle": "Morpho Pendle",
    "eth_usdc_morpho_gtfrontier": "Morpho Gauntlet Frontier", "eth_usdc_morpho_kpkyield": "Morpho KPK Yield",
    "eth_usdc_morpho_kpkprime": "Morpho KPK Prime",
}

# costs (PLAN.md section 3)
SOL_SWITCH, SOL_ENTER, SOL_EXIT = 0.001, 0.0005, 0.0005          # SOL
GAS_SWITCH, GAS_ENTER, GAS_EXIT = 450_000, 250_000, 200_000       # gas units
JITO_ENTER, JITO_EXIT = 0.0005, 0.0005                            # share of the money

DAYS = pd.date_range("2022-05-01", "2026-11-30", freq="D")


# ----------------------------------------------------------------------------------------------------------------
# loaders
def load_pool(name: str) -> pd.DataFrame:
    """Daily apyBase, apyReward, tvlUsd, pricePerShare on the full day grid (last row of each UTC date)."""
    rows = json.loads((RAW / "llama_charts" / f"{name}.json").read_text())["data"]
    df = pd.DataFrame(rows)
    df["date"] = pd.to_datetime(df["timestamp"].str[:10])
    df = df.sort_values("timestamp").groupby("date").last()
    for c in ("apy", "apyBase", "apyReward", "tvlUsd", "pricePerShare"):
        if c not in df:
            df[c] = np.nan
        df[c] = pd.to_numeric(df[c], errors="coerce")
    base = df["apyBase"].copy()
    # apyBase missing but apy present with no rewards: use apy (PLAN.md section 1)
    use_apy = base.isna() & df["apy"].notna() & (df["apyReward"].fillna(0) == 0)
    base[use_apy] = df.loc[use_apy, "apy"]
    out = pd.DataFrame(index=DAYS)
    out["base_raw"] = base.reindex(DAYS)
    out["reward"] = df["apyReward"].reindex(DAYS)
    out["tvl"] = df["tvlUsd"].reindex(DAYS)
    out["pps"] = df["pricePerShare"].reindex(DAYS)
    out["has_row"] = df.index.to_series().reindex(DAYS).notna()
    bad = (out["base_raw"] > 200) | (out["base_raw"] < -50)
    out["bad"] = bad
    out.loc[bad, "base_raw"] = np.nan
    first = out.index[out["has_row"]].min()
    last = out.index[out["has_row"]].max()
    out["live"] = (out.index >= first) & (out.index <= last)
    # filled up to 3 days for trailing averages; unlimited (inside its life) for earnings while held
    out["base_f3"] = out["base_raw"].ffill(limit=3)
    out["base_earn"] = out["base_raw"].ffill().where(out.index >= first)
    out["tvl_f3"] = out["tvl"].ffill(limit=3)
    rw = out["reward"].fillna(0).where(out["has_row"])
    out["rew_f3"] = rw.ffill(limit=3)
    out["rew_earn"] = rw.ffill().where(out.index >= first).fillna(0)
    return out


def load_tbills() -> pd.Series:
    """Daily T-bill yield in % a year: the last 13-week coupon-equivalent yield published BEFORE each day."""
    vals = {}
    for f in sorted(glob.glob(str(RAW / "treasury" / "bills_*.csv"))):
        with open(f, newline="") as fh:
            for r in csv.DictReader(fh):
                v = r.get("13 WEEKS COUPON EQUIVALENT")
                if v:
                    vals[pd.Timestamp(dt.datetime.strptime(r["Date"], "%m/%d/%Y"))] = float(v)
    s = pd.Series(vals).sort_index()
    return s.reindex(DAYS.union(s.index)).ffill().shift(1).reindex(DAYS)


def load_prices(name: str) -> pd.Series:
    vals = {}
    for f in sorted(glob.glob(str(RAW / "prices" / f"{name}_*.json"))):
        c = json.loads(Path(f).read_text())["coins"]
        for p in next(iter(c.values()))["prices"]:
            vals[pd.Timestamp(dt.datetime.fromtimestamp(p["timestamp"], dt.timezone.utc).date())] = p["price"]
    return pd.Series(vals).sort_index().reindex(DAYS).ffill()


def load_jito() -> pd.Series:
    """SOL per JitoSOL at the end of each UTC day (the pool API's daily point, taken ~23:00)."""
    d = json.loads((RAW / "jito" / "stake_pool_stats.json").read_text())
    tvl = {a["date"][:10]: a["data"] for a in d["tvl"]}
    sup = {a["date"][:10]: a["data"] for a in d["supply"]}
    s = pd.Series({pd.Timestamp(k): tvl[k] / 1e9 / sup[k] for k in tvl if k in sup and sup[k]}).sort_index()
    return s.reindex(DAYS)


def load_gas_daily() -> pd.DataFrame:
    """Per day: mean base fee and mean median tip (gwei) over the 1,024-block window ending near 16:00 UTC."""
    rows = {}
    for f in sorted(glob.glob(str(RAW / "gas" / "*.json"))):
        r = json.loads(Path(f).read_text())["result"]
        base = np.array([int(x, 16) for x in r["baseFeePerGas"][:-1]]) / 1e9
        tips = np.array([int(x[0], 16) for x in r.get("reward", []) if x]) / 1e9
        rows[pd.Timestamp(Path(f).stem)] = {"base": base.mean(), "tip": tips.mean() if len(tips) else np.nan,
                                            "blocks": len(base)}
    df = pd.DataFrame(rows).T.sort_index()
    # a window fetched without tips: that month's median tip from the other days (else the overall median)
    df["tip_estimated"] = df["tip"].isna()
    month_med = df.groupby(df.index.to_period("M"))["tip"].transform("median")
    df["tip"] = df["tip"].fillna(month_med).fillna(df["tip"].median())
    return df


# ----------------------------------------------------------------------------------------------------------------
# the market each week
@dataclass
class Market:
    group: str
    pools: dict[str, pd.DataFrame]
    sol_px: pd.Series
    eth_px: pd.Series
    gas_week: pd.Series | None   # gwei (base + tip), indexed by Monday
    rewards: bool = False        # sensitivity: apyBase + 0.5 x apyReward
    _cache: dict = field(default_factory=dict)

    def rate_f3(self, p: str) -> pd.Series:
        df = self.pools[p]
        return df["base_f3"] + (0.5 * df["rew_f3"] if self.rewards else 0)

    def rate_earn(self, p: str) -> pd.Series:
        df = self.pools[p]
        return df["base_earn"] + (0.5 * df["rew_earn"] if self.rewards else 0)

    def trailing(self, monday: pd.Timestamp) -> dict[str, tuple[float, float]]:
        """{pool: (trailing 7-day mean rate, trailing 7-day mean tvlUsd)} from the 7 days before `monday`."""
        key = (monday, self.rewards)
        if key in self._cache:
            return self._cache[key]
        w = pd.date_range(monday - pd.Timedelta(days=7), monday - pd.Timedelta(days=1))
        out = {}
        for p in self.pools:
            r = self.rate_f3(p).reindex(w)
            t = self.pools[p]["tvl_f3"].reindex(w)
            if r.notna().sum() >= 5 and t.notna().sum() >= 5:
                out[p] = (float(r.mean()), float(t.mean()))
        self._cache[key] = out
        return out

    def eligible(self, monday: pd.Timestamp) -> dict[str, float]:
        floor = GROUPS[self.group]["floor"]
        return {p: r for p, (r, t) in self.trailing(monday).items() if t >= floor}

    def week_growth(self, p: str, monday: pd.Timestamp) -> np.ndarray:
        """Daily growth factors for Monday..Sunday in pool p (its rate in the row dated that day)."""
        w = pd.date_range(monday, monday + pd.Timedelta(days=6))
        r = self.rate_earn(p).reindex(w).to_numpy(dtype=float)
        if np.isnan(r).any():
            r = np.where(np.isnan(r), 0.0, r)     # no data at all yet/after: earns nothing (counted in checks)
        return (1 + r / 100) ** (1 / 365)

    def week_mean_rate(self, p: str, monday: pd.Timestamp) -> float:
        w = pd.date_range(monday, monday + pd.Timedelta(days=6))
        return float(self.rate_earn(p).reindex(w).mean())

    def cost(self, kind: str, monday: pd.Timestamp) -> float:
        """Cost of one action in the group's unit (US$ or SOL)."""
        chain, unit = GROUPS[self.group]["chain"], GROUPS[self.group]["unit"]
        if chain == "solana":
            sol = {"switch": SOL_SWITCH, "enter": SOL_ENTER, "exit": SOL_EXIT}[kind]
            return sol if unit == "SOL" else sol * float(self.sol_px.loc[monday])
        gas = {"switch": GAS_SWITCH, "enter": GAS_ENTER, "exit": GAS_EXIT}[kind]
        return gas * float(self.gas_week.loc[monday]) * 1e-9 * float(self.eth_px.loc[monday])


def mondays(start: pd.Timestamp, end_sunday: pd.Timestamp) -> list[pd.Timestamp]:
    return list(pd.date_range(start, end_sunday - pd.Timedelta(days=6), freq="W-MON"))


@dataclass
class Run:
    weekly_log: np.ndarray
    value_end: float
    days: int
    switches: list[dict]
    held: list[str]
    costs: float
    daily_value: pd.Series


def simulate(m: Market, weeks: list[pd.Timestamp], capital: float, mode: str = "rotate", x: float = 0.0,
             rng: np.random.Generator | None = None, split: list[str] | None = None) -> Run:
    """mode: 'rotate' (top trailing rate, gap X), 'stay' (the group's stay-put lender), 'random' (uniform pick
    among the eligible each week, moves whenever it differs), 'split' (equal parts in `split`, never moved)."""
    stay = GROUPS[m.group]["stay"]
    v = capital
    held: str | None = None
    weekly, held_log, sw, vals = [], [], [], {}
    paid = 0.0
    parts: dict[str, float] = {}
    for i, mon in enumerate(weeks):
        v0 = v
        if mode == "split":
            if i == 0:
                c = m.cost("enter", mon) * len(split)
                paid += c
                parts = {p: (v - c) / len(split) for p in split}
            for p in list(parts):
                if p != stay and not bool(m.pools[p]["live"].loc[mon]):
                    # a pool that stopped reporting: its part moves to the stay-put lender
                    c = m.cost("switch", mon)
                    paid += c
                    parts[stay] = parts.get(stay, 0) + parts.pop(p) - c
            g = {p: m.week_growth(p, mon) for p in parts}
            for k in range(7):
                for p in parts:
                    parts[p] *= g[p][k]
                vals[mon + pd.Timedelta(days=k)] = sum(parts.values())
            v = sum(parts.values())
            if i == len(weeks) - 1:
                c = m.cost("exit", mon) * len(parts)
                paid += c
                v -= c
            weekly.append(np.log(v / v0))
            held_log.append("split")
            continue
        el = m.eligible(mon)
        if mode == "stay":
            target = stay
        else:
            if not el:
                target = held if held is not None else stay
            elif mode == "rotate":
                top = max(el, key=lambda p: (el[p], p == held))
                if held is None or held not in el:
                    target = top
                else:
                    target = top if el[top] - el[held] > x else held
            else:   # random
                opts = sorted(el)
                target = opts[int(rng.integers(len(opts)))]
        if held is None:
            c = m.cost("enter", mon)
            v -= c
            paid += c
        elif target != held:
            c = m.cost("switch", mon)
            v -= c
            paid += c
            tr = m.trailing(mon)
            sw.append({"monday": mon, "from": held, "to": target,
                       "trail_from": tr.get(held, (np.nan, np.nan))[0], "trail_to": tr.get(target, (np.nan, 0))[0],
                       "next_from": m.week_mean_rate(held, mon), "next_to": m.week_mean_rate(target, mon),
                       "cost": c, "value": v0})
        held = target
        g = m.week_growth(held, mon)
        for k in range(7):
            v *= g[k]
            vals[mon + pd.Timedelta(days=k)] = v
        if i == len(weeks) - 1:
            c = m.cost("exit", mon)
            v -= c
            paid += c
        weekly.append(np.log(v / v0))
        held_log.append(held)
    return Run(np.array(weekly), v, 7 * len(weeks), sw, held_log, paid, pd.Series(vals))


def bench_tbill(tb: pd.Series, weeks: list[pd.Timestamp], capital: float) -> Run:
    v, weekly, vals = capital, [], {}
    for mon in weeks:
        v0 = v
        for k in range(7):
            d = mon + pd.Timedelta(days=k)
            v *= 1 + float(tb.loc[d]) / 36500
            vals[d] = v
        weekly.append(np.log(v / v0))
    return Run(np.array(weekly), v, 7 * len(weeks), [], ["tbill"] * len(weeks), 0.0, pd.Series(vals))


def bench_jito(jr: pd.Series, weeks: list[pd.Timestamp], capital: float) -> Run:
    """SOL held as JitoSOL; growth over a week = ratio at the end of Sunday / ratio at the end of the Sunday before."""
    jr = jr.interpolate(limit=3)
    v, weekly, vals = capital * (1 - JITO_ENTER), [], {}
    paid = capital * JITO_ENTER
    first = True
    for i, mon in enumerate(weeks):
        v0 = capital if first else v
        first = False
        for k in range(7):
            d = mon + pd.Timedelta(days=k)
            v *= float(jr.loc[d] / jr.loc[d - pd.Timedelta(days=1)])
            vals[d] = v
        if i == len(weeks) - 1:
            paid += v * JITO_EXIT
            v *= 1 - JITO_EXIT
        weekly.append(np.log(v / v0))
    return Run(np.array(weekly), v, 7 * len(weeks), [], ["jitosol"] * len(weeks), paid, pd.Series(vals))


def yearly(run: Run, capital: float) -> float:
    """Net yield, % a year, compounded."""
    return 100 * ((run.value_end / capital) ** (365 / run.days) - 1)


def block_bootstrap_p(diff: np.ndarray, block: int = 4, n: int = 10_000, seed: int = SEED) -> float:
    """One-sided, centred paired circular block bootstrap: P(mean diff <= 0)."""
    rng = np.random.default_rng(seed)
    t = len(diff)
    d = diff.mean()
    nb = int(np.ceil(t / block))
    starts = rng.integers(0, t, size=(n, nb))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]).reshape(n, -1)[:, :t] % t
    means = diff[idx].mean(axis=1)
    return float((1 + np.sum(means - d >= d)) / (n + 1))


def load_market(group: str, rewards: bool = False) -> Market:
    pools = {p: load_pool(p) for p in GROUPS[group]["pools"]}
    sol_px, eth_px = load_prices("SOL"), load_prices("ETH")
    gw = None
    if GROUPS[group]["chain"] == "ethereum":
        g = load_gas_daily()
        per_day = (g["base"] + g["tip"].fillna(0)).reindex(DAYS)
        wk = {}
        prev = np.nan
        for mon in pd.date_range("2023-01-02", "2026-11-30", freq="W-MON"):
            s = per_day.reindex(pd.date_range(mon, mon + pd.Timedelta(days=6))).dropna()
            prev = float(s.mean()) if len(s) else prev     # a week with no sample uses the previous week's
            wk[mon] = prev
        gw = pd.Series(wk)
    return Market(group, pools, sol_px, eth_px, gw, rewards)


def stay_start(m: Market, end_sunday: pd.Timestamp) -> pd.Timestamp:
    """First Monday on which the group's stay-put lender is eligible."""
    stay = GROUPS[m.group]["stay"]
    for mon in pd.date_range("2022-06-06", end_sunday, freq="W-MON"):
        if stay in m.eligible(mon):
            return mon
    raise RuntimeError("stay-put never eligible")


def top3_split(m: Market, start: pd.Timestamp) -> list[str]:
    """V5: the 3 eligible pools with the largest mean tvlUsd over the 30 days to the start."""
    el = m.eligible(start)
    w = pd.date_range(start - pd.Timedelta(days=30), start - pd.Timedelta(days=1))
    size = {p: float(m.pools[p]["tvl"].reindex(w).mean()) for p in el}
    return sorted(size, key=size.get, reverse=True)[:3]


def save_json(name: str, obj) -> None:
    (HERE / name).write_text(json.dumps(obj, indent=1, default=str) + "\n")
