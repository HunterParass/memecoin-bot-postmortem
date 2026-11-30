"""Shared code for the sports value-betting study (football-data.co.uk 1X2 odds): loading, the rules, the statistics.

Everything here follows PLAN.md. A bet is one outcome (home win H, draw D or away win A) of one match. Profit of a
flat 1-unit bet: odds - 1 if the outcome happens, else -1. Return on stake = total profit / total staked.
"""
import os

import numpy as np
import pandas as pd

LEAGUES = ["E0", "E1", "E2", "E3", "EC", "SC0", "SC1", "SC2", "SC3", "D1", "D2", "I1", "I2", "SP1", "SP2",
           "F1", "F2", "N1", "B1", "P1", "T1", "G1"]
TOP5 = ["E0", "D1", "I1", "SP1", "F1"]
FIT_SEASONS = ["1213", "1314", "1415", "1516", "1617", "1718", "1819", "1920"]
TEST_SEASONS = ["2021", "2122", "2223", "2324", "2425", "2526"]
OUT = ["H", "D", "A"]
EDGE_CAP = 0.25          # best odds more than 25% above Pinnacle's fair odds: treated as a likely price error
KAUNITZ_ALPHA = 0.05     # the paper's own value (Kaunitz, Zhong & Kreiner 2017, Eq. 7), not refit
X_GRID = [0.0, 0.005, 0.01, 0.015, 0.02, 0.03, 0.04, 0.05, 0.06, 0.08, 0.10]
T_GRID = [1.10, 1.15, 1.20, 1.25, 1.30, 1.40, 1.50, 1.60, 1.80, 2.00]
KELLY_FRACTION = 0.25    # quarter Kelly
KELLY_CAP = 0.05         # never more than 5% of the bankroll on one bet
NBOOT = 10000
NNULL = 2000

# (snapshot, role) -> per-season candidate column triples, first found wins
COLS = {
    ("close", "pin"): [("PSCH", "PSCD", "PSCA")],
    ("close", "max"): [("MaxCH", "MaxCD", "MaxCA")],
    ("close", "avg"): [("AvgCH", "AvgCD", "AvgCA")],
    ("close", "bfe"): [("BFECH", "BFECD", "BFECA")],
    ("pre", "pin"): [("PSH", "PSD", "PSA"), ("PH", "PD", "PA")],
    ("pre", "max"): [("BbMxH", "BbMxD", "BbMxA"), ("MaxH", "MaxD", "MaxA")],
    ("pre", "avg"): [("BbAvH", "BbAvD", "BbAvA"), ("AvgH", "AvgD", "AvgA")],
}
# named bookmakers' closing columns (home-win name; D and A swap the last letter), for the exchange check
NAMED_CLOSE = ["B365CH", "BWCH", "IWCH", "PSCH", "WHCH", "VCCH", "1XBCH", "BFCH", "BFDCH", "BMGMCH", "BVCH", "CLCH",
               "LBCH"]


def _num(s):
    return pd.to_numeric(s, errors="coerce")


def load(root, seasons):
    """One row per match: league, season, date, teams, result and every odds triple the plan uses (NaN if absent)."""
    frames = []
    for season in seasons:
        for lg in LEAGUES:
            path = os.path.join(root, season, f"{lg}.csv")
            if not os.path.exists(path) or os.path.getsize(path) == 0:
                continue
            df = pd.read_csv(path, encoding="latin-1", on_bad_lines="skip", low_memory=False)
            df.columns = [str(c).strip() for c in df.columns]
            df = df[df.get("HomeTeam").notna() & df.get("Date").notna()].copy() if "HomeTeam" in df else df.iloc[0:0]
            if df.empty:
                continue
            o = pd.DataFrame({"league": lg, "season": season, "home": df["HomeTeam"].astype(str).str.strip(),
                              "away": df["AwayTeam"].astype(str).str.strip(),
                              "date": pd.to_datetime(df["Date"].astype(str).str.strip(), dayfirst=True,
                                                     errors="coerce", format="mixed"),
                              "time": df["Time"].astype(str) if "Time" in df else "",
                              "ftr": df["FTR"].astype(str).str.strip() if "FTR" in df else np.nan})
            for (snap, role), alts in COLS.items():
                found = next((c for c in alts if all(x in df.columns for x in c)), None)
                for k, out in enumerate(OUT):
                    o[f"{snap}_{role}_{out}"] = _num(df[found[k]]) if found else np.nan
            for name in NAMED_CLOSE:
                for out in OUT:
                    col = name[:-1] + out
                    o[f"named_{name[:-2]}_{out}"] = _num(df[col]) if col in df.columns else np.nan
            frames.append(o.reset_index(drop=True))
    m = pd.concat(frames, ignore_index=True)
    m = m[m["date"].notna()].drop_duplicates(["league", "date", "home", "away"]).reset_index(drop=True)
    iso = m["date"].dt.isocalendar()
    m["week"] = (iso["year"].astype(int) * 100 + iso["week"].astype(int)).values
    m["order"] = m["time"].fillna("").astype(str)
    m = m.sort_values(["date", "order", "league", "home"]).reset_index(drop=True)
    return m


def triple(m, snap, role):
    return m[[f"{snap}_{role}_{o}" for o in OUT]].to_numpy(float)


def valid_triple(a):
    return np.isfinite(a).all(axis=1) & (a > 1.0).all(axis=1)


def fair_probs(pin):
    """Proportional margin removal: p_i = (1/o_i) / sum_j (1/o_j)."""
    inv = 1.0 / pin
    return inv / inv.sum(axis=1, keepdims=True)


def pin_ok(pin):
    over = (1.0 / pin).sum(axis=1)
    return valid_triple(pin) & (over >= 1.0) & (over <= 1.10)


def won_matrix(m):
    ftr = m["ftr"].to_numpy(str)
    return np.stack([ftr == o for o in OUT], axis=1)


def result_ok(m):
    return m["ftr"].isin(OUT).to_numpy()


def bets_from_mask(m, mask, price, stake=None, extra=None):
    """Long table of bets: one row per (match, outcome) where mask is True."""
    i, j = np.nonzero(mask)
    won = won_matrix(m)[i, j]
    odds = price[i, j]
    st = np.ones(len(i)) if stake is None else stake[i, j]
    b = pd.DataFrame({"mi": i, "oi": j, "league": m["league"].to_numpy()[i], "season": m["season"].to_numpy()[i],
                      "date": m["date"].to_numpy()[i], "week": m["week"].to_numpy()[i], "odds": odds, "stake": st,
                      "won": won})
    b["profit"] = b["stake"] * np.where(b["won"], b["odds"] - 1.0, -1.0)
    if extra:
        for k, v in extra.items():
            b[k] = v[i, j]
    return b.sort_values(["mi", "oi"]).reset_index(drop=True)  # m is in kick-off order, so mi is time order


# ---------- the rules (each returns a boolean match x outcome mask; returns are never computed here) ----------

def rule_pinnacle(m, snap, x, cap=EDGE_CAP):
    """Best odds above Pinnacle's no-margin odds by more than x (and by no more than the price-error cap)."""
    pin, best = triple(m, snap, "pin"), triple(m, snap, "max")
    ok = pin_ok(pin) & valid_triple(best) & result_ok(m)
    edge = best * fair_probs(np.where(ok[:, None], pin, 2.0)) - 1.0
    mask = ok[:, None] & (edge > x)
    if cap is not None:
        mask &= edge <= cap
    return mask, edge


def rule_kaunitz(m, snap="close", alpha=KAUNITZ_ALPHA, cap=EDGE_CAP):
    """Kaunitz et al. Eq. 7: bet when max odds > 1 / (1/average odds - alpha); plus the shared price-error cap."""
    avg, best, pin = triple(m, snap, "avg"), triple(m, snap, "max"), triple(m, snap, "pin")
    ok = valid_triple(avg) & valid_triple(best) & result_ok(m)
    pc = 1.0 / np.where(ok[:, None], avg, 2.0) - alpha
    mask = ok[:, None] & (pc > 0) & (best > 1.0 / np.where(pc > 0, pc, 1.0))
    if cap is not None:  # the cap needs Pinnacle's fair odds at the same moment; matches without them keep the bet
        pok = pin_ok(pin)
        edge = best * fair_probs(np.where(pok[:, None], pin, 2.0)) - 1.0
        mask &= ~(pok[:, None] & (edge > cap))
    return mask


def rule_favourite(m, t, snap="close"):
    """Back every outcome whose Pinnacle odds (with margin) are at or below t."""
    pin = triple(m, snap, "pin")
    ok = pin_ok(pin) & result_ok(m)
    return ok[:, None] & (pin <= t)


def kelly_fraction(p, odds, frac=KELLY_FRACTION, cap=KELLY_CAP):
    f = (p * odds - 1.0) / (odds - 1.0)
    return np.clip(frac * f, 0.0, cap)


# ---------- statistics ----------

def roi(b):
    s = b["stake"].sum()
    return float(b["profit"].sum() / s) if s > 0 else float("nan")


def week_bootstrap(b, nboot=NBOOT, seed=1):
    """Resample calendar weeks with replacement. Returns (roi, one-sided P for roi <= 0, 5th pct, 95th pct)."""
    if len(b) == 0:
        return float("nan"), float("nan"), float("nan"), float("nan")
    g = b.groupby("week")[["profit", "stake"]].sum()
    p, s = g["profit"].to_numpy(), g["stake"].to_numpy()
    obs = p.sum() / s.sum()
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(g), size=(nboot, len(g)))
    bs = p[idx].sum(axis=1) / s[idx].sum(axis=1)
    pval = (1 + np.sum(bs - obs >= obs)) / (nboot + 1)
    return float(obs), float(pval), float(np.percentile(bs, 5)), float(np.percentile(bs, 95))


def cluster_t(b):
    """Week-clustered t statistic of the return on stake (used only to pick X and T on the fit seasons)."""
    if len(b) < 2:
        return float("-inf")
    r = roi(b)
    g = b.assign(e=b["profit"] - r * b["stake"]).groupby("week")["e"].sum().to_numpy()
    se = np.sqrt((g ** 2).sum()) / b["stake"].sum()
    return float(r / se) if se > 0 else float("-inf")


def random_null(m, b, price, nnull=NNULL, seed=2):
    """Same matches and stakes, a uniformly random outcome of each match, at the same price column."""
    rng = np.random.default_rng(seed)
    won = won_matrix(m)
    mi, st = b["mi"].to_numpy(), b["stake"].to_numpy()
    pr = price[mi]                       # n x 3
    w = won[mi]
    pay = np.where(w, pr - 1.0, -1.0)    # n x 3 profit per unit
    out = np.empty(nnull)
    tot = st.sum()
    for k in range(nnull):
        j = rng.integers(0, 3, size=len(mi))
        out[k] = (st * pay[np.arange(len(mi)), j]).sum() / tot
    return out


def null_p(rule_roi, null):
    return float((1 + np.sum(null >= rule_roi)) / (len(null) + 1))


def worst_losing_run(b):
    run = best = 0
    for w in b["won"].to_numpy():
        run = 0 if w else run + 1
        best = max(best, run)
    return int(best)


def max_drawdown_units(b):
    c = np.concatenate([[0.0], np.cumsum(b["profit"].to_numpy())])
    return float((np.maximum.accumulate(c) - c).max())


def kelly_path(b, start, frac_col="kf"):
    """Compounding bankroll: each calendar week's bets are sized from the bankroll at the week's start.

    Returns (final bankroll, lowest bankroll, worst peak-to-trough fall as a negative fraction)."""
    bank = peak = low = start
    fall = 0.0
    for _, g in b.groupby("week", sort=True):
        stakes = g[frac_col].to_numpy() * bank
        mult = np.where(g["won"].to_numpy(), g["odds"].to_numpy() - 1.0, -1.0)
        bank = bank + float((stakes * mult).sum())
        low, peak = min(low, bank), max(peak, bank)
        fall = min(fall, bank / peak - 1.0)
        if bank <= 0:
            return 0.0, 0.0, -1.0
    return float(bank), float(low), float(fall)
