"""LP with idle SOL vs staking it (round 6): loaders, the position simulator, Kamino vaults, benchmarks, the test.

Everything here follows PLAN.md. Commands (the raw folder comes from fetch.py):

  python -I lp.py --raw RAW measure   # data checks + the pools' concentration C from today's snapshots
  python -I lp.py --raw RAW train     # period T only: every variant, the choices -> frozen_choices.json
  python -I lp.py --raw RAW score     # period S once, using frozen_choices.json -> results.json, monthly.csv

Units. A (SOL-USDC): price P = US$ per SOL, the quote token is US$. B (JitoSOL-SOL): price X = SOL per JitoSOL, the
quote token is SOL. The simulator is written once for "base token priced in quote token".
"""

from __future__ import annotations

import argparse
import datetime as dt
import glob
import io
import json
import math
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
T_START, T_END = pd.Timestamp("2025-02-01"), pd.Timestamp("2025-12-01")
S_START, S_END = pd.Timestamp("2025-12-01"), pd.Timestamp("2026-11-30")
GRID_START = T_START
START_SOL = 10.0
REWARD_SALE_COST = 0.01
NET_ENDS_SOL = 0.0005                     # network cost at entry and at exit
SPIKE_X = 20.0                            # apyBase above 20x its trailing 30-day median is replaced (PLAN 4)
BOOT_N, BOOT_SEED = 20000, 20261130

BRACKETS = {   # C multiplier, swap cost (SOL-USDC, JitoSOL-SOL) in bps, network SOL per re-center
    "optimistic": (0.5, 3.0, 0.5, 0.0002),
    "central": (1.0, 5.0, 1.0, 0.0005),
    "pessimistic": (2.0, 15.0, 3.0, 0.002),
}
WIDTHS_A = {"full": None, "25": 0.25, "10": 0.10, "5": 0.05}
WIDTHS_B = {"full": None, "2": 0.02, "0.5": 0.005}
VARIANTS = {}
for i, (wk, w) in enumerate(WIDTHS_A.items()):
    VARIANTS[f"A{i + 1}"] = ("A", "orca_sol_usdc", wk, w)
    VARIANTS[f"A{i + 5}"] = ("A", "ray_clmm_sol_usdc", wk, w)
VARIANTS["A9"] = ("A", "ray_amm_sol_usdc", "full", None)
for i, (wk, w) in enumerate(WIDTHS_B.items()):
    VARIANTS[f"B{i + 1}"] = ("B", "orca_sol_jitosol", wk, w)
    VARIANTS[f"B{i + 4}"] = ("B", "ray_clmm_jitosol_sol", wk, w)
POOL_LABEL = {
    "orca_sol_usdc": "Orca SOL-USDC 0.04%", "ray_clmm_sol_usdc": "Raydium CLMM SOL-USDC 0.04%",
    "ray_amm_sol_usdc": "Raydium standard AMM SOL-USDC 0.25%", "orca_sol_jitosol": "Orca SOL-JitoSOL 0.01%",
    "ray_clmm_jitosol_sol": "Raydium CLMM JitoSOL-SOL 0.01%",
}
SNAP_POOLS = {   # DefiLlama name -> (where its state comes from, pool address)
    "orca_sol_usdc": ("orca", "Czfq3xZZDmsdGdUyrNLtRhGc47cXcZtLG4crryfu44zE"),
    "ray_clmm_sol_usdc": ("ray", "3ucNos4NbumPLZNWztqGHNFFgkHeRMBQAVemeeomsUxv"),
    "orca_sol_jitosol": ("orca", "Hp53XEtt4S8SvPCXarsLSdGfZBuUr5mMmZmX2DRNXQKp"),
    "ray_clmm_jitosol_sol": ("ray", "2uoKbPEidR7KAMYtY4x7xdkHXWqYib5k4CutJauSL3Mc"),
}
LP_SHARE = {   # the LPs' share of the trading fee (Amendment 1: DefiLlama's apyBase is the whole fee)
    "orca_sol_usdc": 0.87, "orca_sol_jitosol": 0.87,           # Orca: protocolFeeRate 1300 = 13% (pool account)
    "ray_clmm_sol_usdc": 0.84, "ray_clmm_jitosol_sol": 0.84,   # Raydium CLMM: 12% buybacks + 4% treasury
    "ray_amm_sol_usdc": 0.88,                                  # Raydium standard AMM: 12% buybacks
}
LLAMA_ID = {
    "orca_sol_usdc": "a5c85bc8-eb41-45c0-a520-d18d7529c0d8",
    "ray_clmm_sol_usdc": "709f121d-d3b4-44da-b3d0-47bc16f5400b",
    "ray_amm_sol_usdc": "12edc6f3-4926-4b4f-b97c-38ef6a458574",
    "orca_sol_jitosol": "923d43c8-455e-4196-9b5d-afcc966c934f",
    "ray_clmm_jitosol_sol": "ce89c76d-e6d5-4de0-9706-df3f33d309c7",
}


# ----------------------------------------------------------------------------------------------- loaders

def load_llama(raw: Path, name: str) -> tuple[pd.DataFrame, dict]:
    """Daily TVL, apyBase, apyReward with the plan's data rules; returns the frame and what the rules changed."""
    d = json.load(open(raw / "llama" / f"chart_{name}.json"))["data"]
    rows = {}
    for r in d:
        rows[pd.Timestamp(r["timestamp"]).tz_localize(None).floor("D")] = (r.get("tvlUsd"), r.get("apyBase"),
                                                                            r.get("apyReward"))
    df = pd.DataFrame.from_dict(rows, orient="index", columns=["tvl", "base", "rew"]).sort_index().astype(float)
    full = pd.date_range(df.index.min(), S_END - pd.Timedelta(days=1), freq="D")
    log = {"days_in_source": int(len(df)), "first": str(df.index.min().date())}
    df = df.reindex(full)
    inwin = (df.index >= T_START) & (df.index < S_END)
    log["days_missing_filled"] = int(df["tvl"].isna().sum())
    log["days_missing_in_T_and_S"] = int(df.loc[inwin, "tvl"].isna().sum())
    log["null_base_filled"] = int(df["base"].isna().sum())
    df["rew"] = df["rew"].fillna(0.0)
    df = df.ffill()
    log["negative_set_0"] = int((df["base"] < 0).sum() + (df["rew"] < 0).sum())
    df[["base", "rew"]] = df[["base", "rew"]].clip(lower=0)
    df["base_raw"] = df["base"]
    med = df["base"].shift(1).rolling(30, min_periods=10).median()
    spike = (df["base"] > SPIKE_X * med) & med.notna()
    rep = (df["tvl"].diff() == 0) & (df["base"].diff() == 0)
    run_id = (~rep).cumsum()
    run_len = rep.groupby(run_id).transform("sum") + 1
    stale = run_len >= 3                         # Amendment 2: 3+ days with identical TVL and apyBase
    log["stale_days_in_T"] = int((stale & (df.index >= T_START) & (df.index < T_END)).sum())
    log["stale_days_in_S"] = int((stale & (df.index >= S_START) & (df.index < S_END)).sum())
    log["spikes_replaced"] = [str(t.date()) for t in df.index[spike]]
    log["spikes_in_T_and_S"] = [str(t.date()) for t in df.index[spike & inwin]]
    df.loc[spike, "base"] = med[spike]
    df["fee_usd"] = df["base"] / 100 / 365 * df["tvl"] * LP_SHARE[name]
    df["fee_usd_raw"] = df["base_raw"] / 100 / 365 * df["tvl"] * LP_SHARE[name]
    df["rew_usd"] = df["rew"] / 100 / 365 * df["tvl"]
    return df, log


def load_binance(raw: Path) -> tuple[pd.DataFrame, dict]:
    """SOLUSDT 1-minute closes and quote volume on a full minute grid (GRID_START to S_END)."""
    parts = []
    for f in sorted(glob.glob(str(raw / "binance" / "SOLUSDT-1m-*.zip"))):
        with zipfile.ZipFile(f) as z:
            raw_csv = z.read(z.namelist()[0])
        t = pd.read_csv(io.BytesIO(raw_csv), header=None, usecols=[0, 4, 7])
        if isinstance(t.iloc[0, 0], str):          # a header row
            t = t.iloc[1:].astype(float)
        parts.append(t)
    k = pd.concat(parts, ignore_index=True)
    k.columns = ["t", "close", "qvol"]
    unit = np.where(k["t"] > 1e14, "us", "ms")
    ts = pd.to_datetime(np.where(unit == "us", k["t"] // 1000, k["t"]), unit="ms")
    k.index = ts
    k = k[~k.index.duplicated(keep="last")].sort_index()
    grid = pd.date_range(GRID_START, S_END - pd.Timedelta(minutes=1), freq="min")
    k = k.reindex(grid)
    log = {"minutes": int(len(grid)), "missing_filled": int(k["close"].isna().sum())}
    k["close"] = k["close"].ffill().bfill()
    k["qvol"] = k["qvol"].fillna(0.0)
    return k[["close", "qvol"]], log


def load_jito(raw: Path) -> pd.Series:
    d = json.load(open(raw / "jito" / "stake_pool_stats.json"))
    rate = {}
    for a, b in zip(d["tvl"], d["supply"]):
        rate[pd.Timestamp(a["date"]).tz_localize(None)] = a["data"] / 1e9 / b["data"]   # SOL per JitoSOL
    s = pd.Series(rate).sort_index()
    return s[~s.index.duplicated(keep="last")]


def jito_at(jito: pd.Series, when: pd.DatetimeIndex) -> np.ndarray:
    """JitoSOL's value in SOL at any times: linear between Jito's daily points."""
    x = jito.index.values.astype("datetime64[s]").astype(np.int64)
    return np.interp(when.values.astype("datetime64[s]").astype(np.int64), x, jito.values)


def load_kamino_vault(raw: Path, addr: str) -> pd.DataFrame:
    rows = []
    for f in sorted(glob.glob(str(raw / "kamino" / "history" / f"{addr}_*.json"))):
        try:
            rows += json.load(open(f))
        except (ValueError, TypeError):
            continue
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows)
    # Amendment 3: Kamino's row dated D holds the values at the end of D (its SOL price matches Binance's at
    # D+1 00:00 within 0.1%, and is 2.5% off at D 00:00), so each row is indexed at D+1 00:00
    df.index = pd.to_datetime(df["timestamp"]).dt.tz_localize(None) + pd.Timedelta(days=1)
    df = df[~df.index.duplicated(keep="last")].sort_index()
    for c in df.columns:
        if c != "timestamp":
            df[c] = pd.to_numeric(df[c], errors="coerce")
    # Amendment 5: a closed vault (no shares left) reports a placeholder share price of 1; its history has ended
    closed = ~(df["sharesIssued"] > 0)
    df.loc[closed, ["sharePrice", "tokenAAmounts", "tokenBAmounts", "sharesIssued"]] = np.nan
    return df


# ----------------------------------------------------------------------------------------------- concentration

B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def b58(b: bytes) -> str:
    n = int.from_bytes(b, "big")
    s = ""
    while n:
        n, r = divmod(n, 58)
        s = B58[r] + s
    return "1" * (len(b) - len(b.lstrip(b"\0"))) + s


def raydium_state(data: bytes) -> dict:
    """Raydium CLMM PoolState: mints, decimals, active liquidity and sqrt price (8-byte discriminator first)."""
    return {"mint0": b58(data[73:105]), "mint1": b58(data[105:137]), "dec0": data[233], "dec1": data[234],
            "liquidity": int.from_bytes(data[237:253], "little"),
            "sqrt_x64": int.from_bytes(data[253:269], "little")}


def measure_c(raw: Path) -> dict:
    """C = active liquidity / (TVL as if full range) for each pool, per snapshot read; the median is used."""
    import base64
    out = {k: [] for k in SNAP_POOLS}
    for d in sorted(glob.glob(str(raw / "snap" / "2*"))):
        d = Path(d)
        llama = {p["pool"]: p["tvlUsd"] for p in json.load(open(d / "llama_today.json"))}
        ray_acc = json.load(open(d / "ray_accounts.json"))
        accs = dict(zip(ray_acc["ids"], ray_acc["resp"]["result"]["value"]))
        sol_usd = None
        for p in json.load(open(d / "orca_sol_usdc.json"))["data"]:
            if p["address"] == SNAP_POOLS["orca_sol_usdc"][1]:
                sol_usd = float(p["price"])
        for name, (src, addr) in SNAP_POOLS.items():
            if src == "orca":
                f = "orca_sol_usdc.json" if "usdc" in name else "orca_sol_jitosol.json"
                p = next(q for q in json.load(open(d / f))["data"] if q["address"] == addr)
                liq, sqrt_x64 = int(p["liquidity"]), int(p["sqrtPrice"])
                dec_a, dec_b = p["tokenA"]["decimals"], p["tokenB"]["decimals"]
                sym_b = p["tokenB"]["symbol"].upper()
                tvl_api = float(p["tvlUsdc"])
                fee24 = float(p["stats"]["24h"]["fees"] or 0)
            else:
                st = raydium_state(base64.b64decode(accs[addr]["data"][0]))
                liq, sqrt_x64, dec_a, dec_b = st["liquidity"], st["sqrt_x64"], st["dec0"], st["dec1"]
                sym_b = {"EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v": "USDC",
                         "J1toso1uCk3RLmjorhTtrVwY9HJ7X8V9yYac6Y7kGCPn": "JITOSOL",
                         "So11111111111111111111111111111111111111112": "SOL"}[st["mint1"]]
                f = "ray_sol_usdc.json" if "usdc" in name else "ray_jitosol_sol.json"
                q = next(q for q in json.load(open(d / f))["data"]["data"] if q["id"] == addr)
                tvl_api, fee24 = q["tvl"], float(q["day"]["volumeFee"] or 0)
            sqrt_raw = sqrt_x64 / 2 ** 64                  # sqrt(token B raw per token A raw)
            price_b_per_a = sqrt_raw ** 2 * 10 ** (dec_a - dec_b)
            # token B's US$ price: USDC = 1; JitoSOL = SOL / (JitoSOL per SOL); SOL = the SOL price
            if sym_b == "USDC":
                usd_b = 1.0
            elif sym_b == "JITOSOL":
                usd_b = sol_usd / price_b_per_a
            else:
                usd_b = sol_usd
            row = {"read": d.name, "price_b_per_a": price_b_per_a, "liquidity": liq}
            for which, tvl in (("llama", llama.get(LLAMA_ID[name])), ("api", tvl_api)):
                tvl_b_raw = tvl / usd_b * 10 ** dec_b
                l_full = tvl_b_raw / (2 * sqrt_raw)
                row[f"C_{which}"] = liq / l_full
                row[f"tvl_{which}"] = tvl
            # LP fees of the last 24 h per dollar of liquidity working at the price, % a year (a consistency
            # check: LPs move money between pools of the same pair until this is about equal)
            row["fee_per_active_24h"] = fee24 * LP_SHARE[name] * 365 / (row["C_api"] * tvl_api)
            out[name].append(row)
    res = {}
    for name, rows in out.items():
        cs = [r["C_llama"] for r in rows]
        res[name] = {"reads": rows, "C": float(np.median(cs)) if cs else None}
    return res


# ----------------------------------------------------------------------------------------------- the simulator

def range_amounts(L: float, P: np.ndarray | float, pa: float | None, pb: float | None):
    """Base and quote amounts of a position with liquidity L at price P (full range when pa is None)."""
    if pa is None:
        sp = np.sqrt(P)
        return L / sp, L * sp
    sp, sa, sb = np.sqrt(P), math.sqrt(pa), math.sqrt(pb)
    sp = np.clip(sp, sa, sb)
    return L * (1 / sp - 1 / sb), L * (sp - sa)


def unit_value(P: float, pa: float | None, pb: float | None) -> tuple[float, float]:
    """Value (in quote) of L = 1 at price P, and the base token's share of that value."""
    x, y = range_amounts(1.0, P, pa, pb)
    v = x * P + y
    return v, (x * P / v if v > 0 else 0.0)


def simulate(P: np.ndarray, g_fee: np.ndarray, g_rew: np.ndarray, check: np.ndarray, rec_idx: np.ndarray,
             width: float | None, C: float, swap_bps: float, net_quote: np.ndarray, start_base: float,
             start_quote: float) -> dict:
    """One LP position over one period.

    P[i]       price at step i (base in quote).
    g_fee[i]   the pool's LP fees in step i x 2 sqrt(P) / TVL, so my fee = L / C x g_fee[i] while in range.
    g_rew[i]   the same for rewards (already net of the sale cost).
    check[i]   True where the re-center rule looks (each hour's close).
    rec_idx    the steps whose closing value is recorded (each day's last step).
    net_quote  network cost of one re-center, in quote, at each step.
    Returns the recorded values (in quote) and the pieces of the result.
    """
    n = len(P)
    base, quote = start_base, start_quote          # loose holdings (start, then fees folded in at re-centers)
    vals = np.full(len(rec_idx), np.nan)
    st = {"recenters": 0, "fees_q": 0.0, "fees_sol_units": 0.0, "rew_q": 0.0, "il_q": 0.0, "cost_q": 0.0,
          "out_steps": 0, "recenter_cost_q": 0.0, "il_over_p": 0.0, "cost_over_p": 0.0, "rc_cost_over_p": 0.0}
    s = 0
    first = True
    check_idx = np.flatnonzero(check)
    while True:
        p0 = P[s]
        if width is None:
            pa = pb = None
        else:
            pa, pb = p0 * (1 - width), p0 * (1 + width)
        v_unit, base_share = unit_value(p0, pa, pb)
        value = base * p0 + quote
        swap_amt = abs(base * p0 - base_share * value)
        cost = swap_bps / 1e4 * swap_amt + (0.0 if first else net_quote[s])
        st["cost_q"] += cost
        st["cost_over_p"] += cost / p0
        if not first:
            st["recenter_cost_q"] += cost
            st["rc_cost_over_p"] += cost / p0
        value -= cost
        L = value / v_unit
        x0, y0 = range_amounts(L, p0, pa, pb)
        # where this segment ends: the first hourly check after s with the price outside the range
        e = n - 1
        if width is not None:
            later = check_idx[check_idx > s]
            if len(later):
                pc = P[later]
                out = (pc < pa) | (pc > pb)
                if out.any():
                    e = int(later[np.argmax(out)])
        seg = slice(s + 1, e + 1)
        Pseg = P[seg]
        inr = np.ones(len(Pseg), bool) if width is None else (Pseg >= pa) & (Pseg <= pb)
        st["out_steps"] += int((~inr).sum())
        f = L / C * g_fee[seg] * inr
        r = L / C * g_rew[seg] * inr
        st["fees_q"] += float(f.sum())
        st["rew_q"] += float(r.sum())
        st["fees_sol_units"] += float(((f + r) / Pseg).sum())     # only meaningful for A (quote = US$)
        fb = np.cumsum((f + r) / 2 / Pseg)                         # fees held half in base ...
        fq = np.cumsum((f + r) / 2)                                # ... and half in quote
        # record the days that close inside this segment
        m = (rec_idx > s) & (rec_idx <= e) if not first else (rec_idx >= s) & (rec_idx <= e)
        if m.any():
            ri = rec_idx[m]
            xb, yq = range_amounts(L, P[ri], pa, pb)
            k = ri - (s + 1)
            k_ok = k >= 0
            fbv = np.where(k_ok, fb[np.clip(k, 0, None)] if len(fb) else 0.0, 0.0)
            fqv = np.where(k_ok, fq[np.clip(k, 0, None)] if len(fq) else 0.0, 0.0)
            vals[m] = xb * P[ri] + yq + fbv * P[ri] + fqv
        xe, ye = range_amounts(L, P[e], pa, pb)
        il = float((x0 * P[e] + y0) - (xe * P[e] + ye))
        st["il_q"] += il
        st["il_over_p"] += il / P[e]
        base = float(xe + (fb[-1] if len(fb) else 0.0))
        quote = float(ye + (fq[-1] if len(fq) else 0.0))
        first = False
        if e >= n - 1:
            break
        st["recenters"] += 1
        s = e
    st["end_base"], st["end_quote"] = base, quote
    st["steps"] = n
    st["vals"] = vals
    return st


# ----------------------------------------------------------------------------------------------- one variant

class Data:
    def __init__(self, raw: Path):
        self.raw = raw
        self.k, self.binance_log = load_binance(raw)
        self.jito = load_jito(raw)
        self.llama, self.llama_log = {}, {}
        for name in LLAMA_ID:
            self.llama[name], self.llama_log[name] = load_llama(raw, name)


def period_minutes(D: Data, a: pd.Timestamp, b: pd.Timestamp) -> pd.DataFrame:
    return D.k.loc[(D.k.index >= a) & (D.k.index < b)]


_PREP: dict = {}


def prep(D: Data, fam: str, pool: str, a: pd.Timestamp, b: pd.Timestamp, raw_fees: bool) -> dict:
    """The per-step arrays of one pool and period (cached: the bisection reuses them)."""
    key = (fam, pool, a, b, raw_fees)
    if key in _PREP:
        return _PREP[key]
    lla = D.llama[pool]
    fee_col = "fee_usd_raw" if raw_fees else "fee_usd"
    if fam == "A":
        k = period_minutes(D, a, b)
        P = k["close"].to_numpy()
        day = k.index.floor("D")
        dl = lla.reindex(day)
        tvl = dl["tvl"].to_numpy()
        qv = k["qvol"].to_numpy()
        tot = pd.Series(qv, index=k.index).groupby(day).transform("sum").to_numpy()
        cnt = pd.Series(1.0, index=k.index).groupby(day).transform("sum").to_numpy()
        wgt = np.where(tot > 0, qv / np.where(tot > 0, tot, 1), 1 / cnt)
        g_fee = dl[fee_col].to_numpy() * wgt * 2 * np.sqrt(P) / tvl
        g_rew = dl["rew_usd"].to_numpy() * wgt * 2 * np.sqrt(P) / tvl * (1 - REWARD_SALE_COST)
        out = {"P": P, "g_fee": g_fee, "g_rew": g_rew, "check": np.asarray(k.index.minute == 59),
               "rec": np.flatnonzero((k.index.hour == 23) & (k.index.minute == 59))}
        out["sol_usd_rec"] = P[out["rec"]]
    else:
        hours = pd.date_range(a, b - pd.Timedelta(hours=1), freq="h") + pd.Timedelta(minutes=59)
        X = jito_at(D.jito, hours)                  # SOL per JitoSOL
        sol = D.k["close"].reindex(hours).ffill().to_numpy()
        day = hours.floor("D")
        dl = lla.reindex(day)
        tvl_sol = dl["tvl"].to_numpy() / sol
        g_fee = dl[fee_col].to_numpy() / 24 / sol * 2 * np.sqrt(X) / tvl_sol
        g_rew = dl["rew_usd"].to_numpy() / 24 / sol * 2 * np.sqrt(X) / tvl_sol * (1 - REWARD_SALE_COST)
        out = {"P": X, "g_fee": g_fee, "g_rew": g_rew, "check": np.ones(len(X), bool),
               "rec": np.flatnonzero(hours.hour == 23), "sol": sol}
        out["sol_usd_rec"] = sol[out["rec"]]
    _PREP[key] = out
    return out


def run_variant(D: Data, vid: str, C_meas: dict, bracket: str, a: pd.Timestamp, b: pd.Timestamp,
                C_override: float | None = None, raw_fees: bool = False) -> dict:
    fam, pool, wk, width = VARIANTS[vid]
    c_mult, bps_a, bps_b, net_sol = BRACKETS[bracket]
    if pool == "ray_amm_sol_usdc":
        C = 1.0                                     # every LP there is full range
    else:
        C = C_meas[pool] * c_mult
    if C_override is not None:
        C = C_override
    q = prep(D, fam, pool, a, b, raw_fees)
    P, g_fee, g_rew, check, rec, sol_usd_rec = q["P"], q["g_fee"], q["g_rew"], q["check"], q["rec"], q["sol_usd_rec"]
    if fam == "A":
        net_q = net_sol * P
        bps = bps_a
        p_start = P[0]
        start_base, start_quote = START_SOL - NET_ENDS_SOL, 0.0
    else:
        net_q = np.full(len(P), net_sol)
        bps = bps_b
        # starting holdings: 10 SOL is the quote token here
        start_base, start_quote = 0.0, START_SOL - NET_ENDS_SOL
    st = simulate(P, g_fee, g_rew, check, rec, width, C, bps, net_q, start_base, start_quote)
    # exit: swap the non-SOL part back to SOL, plus network
    pe = P[-1]
    if fam == "A":
        end_sol = st["end_base"] + st["end_quote"] * (1 - bps / 1e4) / pe - NET_ENDS_SOL
        vals_sol = st["vals"] / P[rec]
        fees_sol = st["fees_sol_units"]
        il_sol = st["il_over_p"]          # each re-center's loss valued at that moment's price
        cost_sol = st["cost_over_p"]
    else:
        end_sol = st["end_base"] * pe * (1 - bps / 1e4) + st["end_quote"] - NET_ENDS_SOL
        vals_sol = st["vals"]
        fees_sol = st["fees_q"] + st["rew_q"]
        il_sol = st["il_q"]
        cost_sol = st["cost_q"]
    vals_sol = vals_sol.copy()
    vals_sol[-1] = end_sol
    days = (b - a).days
    out = {
        "id": vid, "family": fam, "pool": pool, "width": wk, "bracket": bracket, "C": C,
        "end_sol": end_sol, "ret_sol": end_sol / START_SOL - 1,
        "vals_sol": vals_sol, "sol_usd": sol_usd_rec, "rec_days": days,
        "fees_rew_sol": fees_sol, "rew_q": st["rew_q"], "p_start": float(p_start) if fam == "A" else None,
        "il_sol": il_sol, "cost_sol": cost_sol + 2 * NET_ENDS_SOL,
        "recenters": st["recenters"], "recenters_per_month": st["recenters"] / (days / 30.44),
        "recenter_cost_sol": (st["rc_cost_over_p"] if fam == "A" else st["recenter_cost_q"]),
        "out_of_range_share": st["out_steps"] / max(1, st["steps"] - 1),
    }
    if fam == "A":
        out["fees_usd"] = st["fees_q"] + st["rew_q"]
        out["il_usd"] = st["il_q"]
    return out


# ----------------------------------------------------------------------------------------------- benchmarks

def benchmarks(D: Data, a: pd.Timestamp, b: pd.Timestamp) -> dict:
    k = period_minutes(D, a, b)
    rec_t = k.index[(k.index.hour == 23) & (k.index.minute == 59)]
    P = k["close"].reindex(rec_t).to_numpy()
    p0 = k["close"].iloc[0]
    X = jito_at(D.jito, rec_t)
    x0 = jito_at(D.jito, pd.DatetimeIndex([a]))[0]
    out = {}
    hold = np.full(len(rec_t), START_SOL)
    out["hold_sol"] = hold
    js = (START_SOL - NET_ENDS_SOL) * (1 - 1e-4) / x0 * X
    js[-1] = js[-1] * (1 - 1e-4) - NET_ENDS_SOL
    out["jitosol"] = js
    half = (START_SOL - NET_ENDS_SOL) / 2
    usd = half * p0 * (1 - 5e-4)
    ff = half + usd / P
    ff[-1] = half + usd * (1 - 5e-4) / P[-1] - NET_ENDS_SOL
    out["fifty_fifty"] = ff
    return {"vals": out, "sol_usd": P, "days": rec_t, "p0": p0, "x0": x0}


# ----------------------------------------------------------------------------------------------- Kamino vaults

KAMINO_PAIRS = ("sol_usdc", "jitosol_sol", "msol_sol")


def kamino_candidates(raw: Path) -> list[dict]:
    return json.load(open(raw / "kamino" / "candidates.json"))


def kamino_choose(raw: Path) -> dict:
    """The plan's rule: per pair, the highest TVL on 2025-11-30 among vaults with history all through Sep-Nov 2025."""
    day = pd.Timestamp("2025-12-01")             # = Kamino's row for Nov 30 (end of the day; Amendment 3)
    table = {p: [] for p in KAMINO_PAIRS}
    for s in kamino_candidates(raw):
        df = load_kamino_vault(raw, s["address"])
        if df.empty:
            continue
        span = df.loc[(df.index >= "2025-09-01") & (df.index <= day)]
        ok = (len(span) > 0 and span.index.min() <= pd.Timestamp("2025-09-01") and span.index.max() >= day
              and span.index.to_series().diff().max() <= pd.Timedelta(days=3))
        tvl = float(df["totalValueLocked"].get(day, np.nan)) if day in df.index else float("nan")
        table[s["pair"]].append({"address": s["address"], "status": s["status"], "ok": bool(ok),
                                 "tvl_2025_11_30": tvl, "first": str(df.index.min().date()),
                                 "last": str(df.index.max().date())})
    chosen = {}
    for p, rows in table.items():
        rows.sort(key=lambda r: -(r["tvl_2025_11_30"] if r["tvl_2025_11_30"] == r["tvl_2025_11_30"] else -1))
        ok = [r for r in rows if r["ok"] and r["tvl_2025_11_30"] == r["tvl_2025_11_30"]]
        chosen[p] = ok[0]["address"] if ok else None
    return {"chosen": chosen, "table": table}


def kamino_decompose(dd: pd.DataFrame) -> dict:
    """Fees the vault collected vs holding its starting tokens, per share, in US$ (from Kamino's own counters).

    sp_end = hold_end + fees - loss, so loss (price moves inside the range, re-centering, Kamino's own fees)
    = hold_end + fees - sp_end. Each as a share of the starting share price.
    """
    d = dd.dropna(subset=["sharePrice"])
    if len(d) < 2:
        return {}
    a_ps = d["tokenAAmounts"].iloc[0] / d["sharesIssued"].iloc[0]
    b_ps = d["tokenBAmounts"].iloc[0] / d["sharesIssued"].iloc[0]
    hold_end = a_ps * d["tokenAPrice"].iloc[-1] + b_ps * d["tokenBPrice"].iloc[-1]
    usd = (d["feesCollectedCumulativeA"].diff() * d["tokenAPrice"]
           + d["feesCollectedCumulativeB"].diff() * d["tokenBPrice"])
    for i in range(3):
        c, pc = f"rewardsCollectedCumulative{i}", f"reward{i}Price"
        if c in d and pc in d:
            usd = usd + (d[c].diff() * d[pc]).fillna(0)
    fees_ps = float((usd / d["sharesIssued"]).iloc[1:].clip(lower=0).sum())
    sp0, sp1 = float(d["sharePrice"].iloc[0]), float(d["sharePrice"].iloc[-1])
    return {"fees_pct_usd": fees_ps / sp0, "hold_start_tokens_pct_usd": hold_end / sp0 - 1,
            "vault_pct_usd": sp1 / sp0 - 1, "loss_pct_usd": (hold_end + fees_ps - sp1) / sp0,
            "start_value_share_tokenA": float(a_ps * d["tokenAPrice"].iloc[0] / sp0)}


def kamino_series(D: Data, addr: str, pair: str, a: pd.Timestamp, b: pd.Timestamp) -> dict:
    """Daily value in SOL of 10 SOL put into a Kamino vault at a (00:00) and taken out at b (00:00)."""
    df = load_kamino_vault(D.raw, addr)
    days = pd.date_range(a, b, freq="D")
    dd = df.reindex(days)
    sp_sol = (dd["sharePrice"] / dd["solPrice"]).to_numpy().copy()
    last_ok = int(np.flatnonzero(~np.isnan(sp_sol)).max()) if (~np.isnan(sp_sol)).any() else -1
    note = None
    if last_ok < len(days) - 1:
        note = f"history ends {days[last_ok].date()}; held as its two tokens after that"
        # per-share token amounts on the last day, valued with Binance SOL and Jito's value afterwards
        row = dd.iloc[last_ok]
        a_ps, b_ps = row["tokenAAmounts"] / row["sharesIssued"], row["tokenBAmounts"] / row["sharesIssued"]
        rest = days[last_ok + 1:]
        sol = D.k["close"].reindex(rest, method="ffill").to_numpy()
        px = {"SOL": np.ones(len(rest)), "USDC": 1 / sol, "JITOSOL": jito_at(D.jito, rest)}
        mints = {"So11111111111111111111111111111111111111112": "SOL",
                 "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v": "USDC",
                 "J1toso1uCk3RLmjorhTtrVwY9HJ7X8V9yYac6Y7kGCPn": "JITOSOL"}
        cand = next(c for c in kamino_candidates(D.raw) if c["address"] == addr)
        ta, tb = mints.get(cand["tokenAMint"]), mints.get(cand["tokenBMint"])
        if ta in px and tb in px:
            sp_sol[last_ok + 1:] = a_ps * px[ta] + b_ps * px[tb]
        else:                                    # mSOL has no price path here: keep the last value
            sp_sol[last_ok + 1:] = sp_sol[last_ok]
            note += " (mSOL: last value kept)"
    bps = 5.0 if pair == "sol_usdc" else 1.0
    shares = (START_SOL - NET_ENDS_SOL) * (1 - 0.5 * bps / 1e4) / sp_sol[0]
    v = shares * sp_sol
    v[-1] = v[-1] * (1 - 0.5 * bps / 1e4) - NET_ENDS_SOL
    chk = {}
    if "totalValueLocked" in dd:
        rat = (dd["totalValueLocked"] / dd["sharesIssued"] / dd["sharePrice"]).dropna()
        chk["tvl_over_shares_vs_shareprice_median"] = float(rat.median()) if len(rat) else None
    sol_b = D.k["close"].reindex(days, method="ffill")
    rel = (dd["solPrice"] / sol_b - 1).dropna()
    chk["solprice_vs_binance_median_abs"] = float(rel.abs().median()) if len(rel) else None
    rew_cols = [c for c in dd.columns if c.startswith("kaminoRewardsIssuedCumulative")]
    chk["kamino_rewards_outside_share_price"] = float(np.nansum([dd[c].iloc[-1] - dd[c].iloc[0] for c in rew_cols
                                                                if dd[c].notna().any()]))
    tvl0 = float(dd["totalValueLocked"].iloc[0]) if "totalValueLocked" in dd else None
    tvl1 = float(dd["totalValueLocked"].iloc[last_ok]) if last_ok >= 0 else None
    return {"vals_daily_from_start": v, "days": days, "note": note, "checks": chk, "tvl_start": tvl0,
            "tvl_end": tvl1, "decomp": kamino_decompose(dd)}


# ----------------------------------------------------------------------------------------------- statistics

def log_returns(v: np.ndarray, v0: float = START_SOL) -> np.ndarray:
    return np.diff(np.log(np.concatenate([[v0], v])))


def block_boot_p(excess: np.ndarray, block: int = 7, n: int = BOOT_N, seed: int = BOOT_SEED) -> float:
    """One-sided p: the share of week-resampled yearly sums at or below 0."""
    nb = len(excess) // block
    w = excess[: nb * block].reshape(nb, block).sum(axis=1)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, nb, size=(n, nb))
    sums = w[idx].sum(axis=1)
    return float((sums <= 0).mean())


def monthly(vals: np.ndarray, days: pd.DatetimeIndex, v0: float = START_SOL) -> pd.Series:
    s = pd.Series(vals, index=days.floor("D"))
    me = s.groupby(s.index.to_period("M")).last()
    prev = me.shift(1)
    prev.iloc[0] = v0
    return me / prev - 1


def annualize(r: float, days: int) -> float:
    return (1 + r) ** (365 / days) - 1


# ----------------------------------------------------------------------------------------------- commands

def cmd_measure(raw: Path) -> None:
    D = Data(raw)
    res = {"concentration": measure_c(raw), "binance": D.binance_log, "llama": D.llama_log}
    jito = D.jito
    res["jito"] = {"first": str(jito.index.min()), "last": str(jito.index.max()), "points": int(len(jito)),
                   "max_gap_days": float(jito.index.to_series().diff().max() / pd.Timedelta(days=1))}
    print(json.dumps({k: ({n: {"C": v["C"], "reads": [(r["read"], round(r["C_llama"], 1), round(r["C_api"], 1))
                                                       for r in v["reads"]]} for n, v in res["concentration"].items()}
                          if k == "concentration" else res[k]) for k in res}, indent=1, default=str))
    (HERE / "measure.json").write_text(json.dumps(res, indent=1, default=str))


def summarize(r: dict) -> dict:
    keep = {k: v for k, v in r.items() if not isinstance(v, np.ndarray)}
    return keep


def cmd_train(raw: Path) -> None:
    D = Data(raw)
    meas = json.load(open(HERE / "measure.json"))
    C_meas = {k: v["C"] for k, v in meas["concentration"].items()}
    bm = benchmarks(D, T_START, T_END)
    days = (T_END - T_START).days
    bench_ret = {k: v[-1] / START_SOL - 1 for k, v in bm["vals"].items()}
    rows = []
    for vid in VARIANTS:
        for br in BRACKETS:
            r = run_variant(D, vid, C_meas, br, T_START, T_END)
            s = summarize(r)
            s["ret_sol_ann"] = annualize(r["ret_sol"], days)
            s["minus_jitosol"] = math.log(1 + r["ret_sol"]) - math.log(1 + bench_ret["jitosol"])
            s["minus_5050"] = math.log(1 + r["ret_sol"]) - math.log(1 + bench_ret["fifty_fifty"])
            rows.append(s)
            print(vid, br, f"{r['ret_sol']:+.4f}", f"vsJ {s['minus_jitosol']:+.4f}", f"vs50 {s['minus_5050']:+.4f}",
                  f"rc {r['recenters']}", flush=True)
    cen = [r for r in rows if r["bracket"] == "central"]
    # Amendment 2: DefiLlama's Orca history is frozen for most of T, so the choice is made among Raydium's pools
    cen = [r for r in cen if not r["pool"].startswith("orca")]
    a_rows = sorted([r for r in cen if r["family"] == "A"],
                    key=lambda r: (-round(r["minus_5050"], 10), -(WIDTHS_A[r["width"]] or 9)))
    b_rows = sorted([r for r in cen if r["family"] == "B"],
                    key=lambda r: (-round(r["minus_jitosol"], 10), -(WIDTHS_B[r["width"]] or 9)))
    kc = kamino_choose(raw)
    frozen = {
        "written_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "A_star": a_rows[0]["id"], "B_star": b_rows[0]["id"],
        "C1_sol_usdc": kc["chosen"]["sol_usdc"], "C2_jitosol_sol": kc["chosen"]["jitosol_sol"],
        "C3_msol_sol": kc["chosen"]["msol_sol"],
        "C_measured": C_meas,
        "k": 5, "alpha_each": 0.01,
        "rule": "PLAN.md section 6; S = 2025-12-01 to 2026-11-30, scored once",
    }
    (HERE / "frozen_choices.json").write_text(json.dumps(frozen, indent=1))
    train = {"period": [str(T_START.date()), str(T_END.date())], "benchmarks_ret_sol": bench_ret,
             "benchmarks_ret_sol_ann": {k: annualize(v, days) for k, v in bench_ret.items()},
             "sol_usd_start_end": [float(bm["p0"]), float(bm["sol_usd"][-1])],
             "variants": rows, "kamino_candidates": kc["table"]}
    (HERE / "train_results.json").write_text(json.dumps(train, indent=1, default=float))
    print(json.dumps(frozen, indent=1))


def fee_vs_swings(D: Data, pool: str, C: float, a: pd.Timestamp, b: pd.Timestamp) -> dict:
    """Month by month: the LP fees paid per dollar of liquidity working at the price (pool LP fees / (C x TVL)),
    vs what SOL's price swings cost that liquidity (realized variance / 8, both % a year; Amendment 4)."""
    lla = D.llama[pool]
    d = lla.loc[(lla.index >= a) & (lla.index < b)]
    fee = (d["fee_usd"] * 365 / (C * d["tvl"])).groupby(d.index.to_period("M")).mean()
    k = period_minutes(D, a, b)["close"]
    r = np.log(k).diff().dropna()
    var = (r ** 2).groupby(r.index.to_period("M")).sum()
    n = r.groupby(r.index.to_period("M")).size()
    swings = var * (525600 / n) / 8
    return {str(m): {"fee_per_active": float(fee.get(m, np.nan)), "swing_cost": float(swings.get(m, np.nan))}
            for m in fee.index}


def breakeven_c(D: Data, vid: str, C_meas: dict, a, b, target_sol: float) -> float | None:
    """The concentration C at which the central case would end exactly at target_sol (bisection on log C)."""
    lo, hi = math.log(0.05), math.log(1e6)
    def f(lc: float) -> float:
        return run_variant(D, vid, C_meas, "central", a, b, C_override=math.exp(lc))["end_sol"] - target_sol
    flo, fhi = f(lo), f(hi)
    if flo < 0:
        return None                       # can't reach the target even at a tiny C
    if fhi > 0:
        return float("inf")
    for _ in range(22):
        mid = (lo + hi) / 2
        if f(mid) > 0:
            lo = mid
        else:
            hi = mid
    return math.exp((lo + hi) / 2)


def cmd_score(raw: Path, dry_t: bool = False) -> None:
    """Scores S once. With dry_t, runs the same code on T instead (a test of the machinery; nothing of S is read)."""
    D = Data(raw)
    frozen = json.load(open(HERE / "frozen_choices.json"))
    C_meas = frozen["C_measured"]
    a, b = (T_START, T_END) if dry_t else (S_START, S_END)
    out_file = (raw / "dry_t_results.json") if dry_t else (HERE / "results.json")
    days = (b - a).days
    bm = benchmarks(D, a, b)
    bdays = bm["days"]
    bvals = bm["vals"]
    lr = {k: log_returns(v) for k, v in bvals.items()}
    p_end, p0 = float(bm["sol_usd"][-1]), float(bm["p0"])
    res = {"period": [str(a.date()), str(b.date())], "days": days, "sol_usd_start": p0, "sol_usd_end": p_end,
           "frozen": frozen, "benchmarks": {}, "variants": [], "kamino": {}, "monthly": {}}
    for k, v in bvals.items():
        mo = monthly(v, bdays)
        res["benchmarks"][k] = {"end_sol": float(v[-1]), "ret_sol": float(v[-1] / START_SOL - 1),
                                "ret_usd": float(v[-1] * p_end / (START_SOL * p0) - 1),
                                "worst_month_sol": float(mo.min()), "worst_month_name": str(mo.idxmin())}
        res["monthly"][k] = {str(i): float(x) for i, x in mo.items()}
    contenders = {frozen["A_star"], frozen["B_star"]}
    k_all = None
    for vid in VARIANTS:
        for br in BRACKETS:
            r = run_variant(D, vid, C_meas, br, a, b)
            v = r["vals_sol"]
            e = log_returns(v)
            s = summarize(r)
            s["ret_usd"] = float(v[-1] * p_end / (START_SOL * p0) - 1)
            s["minus_jitosol"] = float(e.sum() - lr["jitosol"].sum())
            s["minus_5050"] = float(e.sum() - lr["fifty_fifty"].sum())
            s["minus_hold"] = float(e.sum() - lr["hold_sol"].sum())
            s["p_vs_jitosol"] = block_boot_p(e - lr["jitosol"])
            s["p_vs_5050"] = block_boot_p(e - lr["fifty_fifty"])
            mo = monthly(v, bdays)
            ex = mo - monthly(bvals["jitosol"], bdays)
            s["worst_month_sol"], s["worst_month_name"] = float(mo.min()), str(mo.idxmin())
            s["worst_month_vs_jitosol"] = float(ex.min())
            s["usd_on_10_sol_start"] = float(v[-1] * p_end - START_SOL * p0)
            s["sol_gain_on_10"] = float(v[-1] - START_SOL)
            s["contender"] = vid in contenders
            if br == "central":
                res["monthly"][vid] = {str(i): float(x) for i, x in mo.items()}
                rr = run_variant(D, vid, C_meas, "central", a, b, raw_fees=True)
                s["ret_sol_no_spike_rule"] = rr["ret_sol"]
                if vid != "A9":
                    s["breakeven_C_vs_jitosol"] = breakeven_c(D, vid, C_meas, a, b, float(bvals["jitosol"][-1]))
                    if r["family"] == "A":
                        s["breakeven_C_vs_5050"] = breakeven_c(D, vid, C_meas, a, b, float(bvals["fifty_fifty"][-1]))
            res["variants"].append(s)
            print(vid, br, f"{r['ret_sol']:+.4f}", f"vsJ {s['minus_jitosol']:+.4f} p {s['p_vs_jitosol']:.4f}",
                  f"vs50 {s['minus_5050']:+.4f} p {s['p_vs_5050']:.4f}", flush=True)
    # Kamino: C1-C3 and every other candidate with >= $100k on 2025-11-30
    train = json.load(open(HERE / "train_results.json"))
    others = []
    for pair, rows in train["kamino_candidates"].items():
        for row in rows:
            if row["tvl_2025_11_30"] == row["tvl_2025_11_30"] and row["tvl_2025_11_30"] >= 1e5:
                others.append((pair, row["address"]))
    chosen = {frozen["C1_sol_usdc"]: "C1", frozen["C2_jitosol_sol"]: "C2", frozen["C3_msol_sol"]: "C3"}
    for pair, addr in others:
        ks = kamino_series(D, addr, pair, a, b)
        v = ks["vals_daily_from_start"]
        vd = v[1:]                                # values at each day's end (00:00 of the next day)
        e = log_returns(vd, v0=START_SOL)
        # Kamino's points are at 00:00; the benchmarks' at 23:59 of the day before: the same instants
        s = {"id": chosen.get(addr, "C-other"), "pair": pair, "address": addr, "note": ks["note"],
             "checks": ks["checks"], "tvl_start": ks["tvl_start"], "tvl_end": ks["tvl_end"],
             "end_sol": float(vd[-1]), "ret_sol": float(vd[-1] / START_SOL - 1),
             "ret_usd": float(vd[-1] * p_end / (START_SOL * p0) - 1),
             "minus_jitosol": float(e.sum() - lr["jitosol"].sum()),
             "minus_5050": float(e.sum() - lr["fifty_fifty"].sum()),
             "p_vs_jitosol": block_boot_p(e - lr["jitosol"]), "p_vs_5050": block_boot_p(e - lr["fifty_fifty"]),
             "contender": addr in chosen, "decomp": ks["decomp"]}
        mo = monthly(vd, bdays)
        s["worst_month_sol"], s["worst_month_name"] = float(mo.min()), str(mo.idxmin())
        s["worst_month_vs_jitosol"] = float((mo - monthly(bvals["jitosol"], bdays)).min())
        s["usd_on_10_sol_start"] = float(vd[-1] * p_end - START_SOL * p0)
        s["sol_gain_on_10"] = float(vd[-1] - START_SOL)
        res["kamino"][addr] = s
        res["monthly"][s["id"] + ":" + addr[:6]] = {str(i): float(x) for i, x in mo.items()}
        print(s["id"], pair, addr[:8], f"{s['ret_sol']:+.4f} vsJ {s['minus_jitosol']:+.4f} p {s['p_vs_jitosol']:.4f}",
              f"vs50 {s['minus_5050']:+.4f}", ks["note"] or "", flush=True)
    res["fee_vs_swings"] = {pool: fee_vs_swings(D, pool, C_meas[pool], a, b)
                            for pool in ("orca_sol_usdc", "ray_clmm_sol_usdc")}
    res["fee_vs_swings"]["ray_amm_sol_usdc"] = fee_vs_swings(D, "ray_amm_sol_usdc", 1.0, a, b)
    k_all = len(VARIANTS) + len(others)
    res["k_all"] = k_all
    out_file.write_text(json.dumps(res, indent=1, default=float))
    print("k_all", k_all, "->", out_file)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("cmd", choices=["measure", "train", "score", "dry-t"])
    a = ap.parse_args()
    raw = Path(a.raw)
    if a.cmd == "dry-t":
        cmd_score(raw, dry_t=True)
        return
    {"measure": cmd_measure, "train": cmd_train, "score": cmd_score}[a.cmd](raw)


if __name__ == "__main__":
    sys.exit(main())
