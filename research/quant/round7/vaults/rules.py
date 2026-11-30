"""The monthly panel and the selection rules (PLAN.md section 3). Shared by train.py and score.py."""
import datetime as dt
import gzip
import json
import os

import numpy as np

from common import DAY_MS, MONTHLY_COST, PROFIT_SHARE, SEED, Vault, load_details, load_list, ms

GRID_N = (3, 5, 10)
GRID_AGE = (30, 90, 180)
GRID_TVL = (10_000, 100_000, 1_000_000)


def load_vaults(raw, cut_ms):
    """Every listed vault with its history cut at cut_ms; returns (vaults, missing addresses, guard counts)."""
    guards, vaults, missing = {}, [], []
    for m in load_list(raw):
        det = load_details(raw, m["addr"])
        if det is None:
            missing.append(m["addr"])
            continue
        v = Vault(m, det, cut_ms=cut_ms, guards=guards)
        v.leader_commission = det.get("leaderCommission")
        v.allow_deposits = det.get("allowDeposits")
        v.details_closed = det.get("isClosed")
        vaults.append(v)
    return vaults, missing, guards


def build_panel(vaults, starts, end_ms):
    """Per (vault, month) arrays known at each month start t, and the gross holding return to the next start.

    starts: month starts (datetime); the last month is held to end_ms."""
    user = [v for v in vaults if v.user]
    T = [ms(s) for s in starts]
    T_next = T[1:] + [end_ms]
    V, M = len(user), len(T)
    p = {k: np.full((V, M), np.nan) for k in ("tvl", "age", "tr30", "tr90", "hold")}
    p["emptied_in"] = np.zeros((V, M), bool)
    for i, v in enumerate(user):
        for j, (t, tn) in enumerate(zip(T, T_next)):
            if v.meta["create_ms"] > t or len(v.ts) == 0 or v.ts[0] > t:
                continue
            p["tvl"][i, j] = v.tvl_at(t)
            p["age"][i, j] = (t - v.meta["create_ms"]) / DAY_MS
            p["tr30"][i, j] = v.trailing(t, 30)
            p["tr90"][i, j] = v.trailing(t, 90)
            p["hold"][i, j] = v.hold(t, tn)
            p["emptied_in"][i, j] = bool(not np.isnan(v.emptied_ms) and t < v.emptied_ms <= tn)
    p["vaults"] = user
    p["T"], p["T_next"] = T, T_next
    return p


def eligible(p, j, min_age, min_tvl, rank, mask=None):
    ok = (p["age"][:, j] >= min_age) & (p["tvl"][:, j] >= min_tvl) & ~np.isnan(p["hold"][:, j])
    if rank in ("tr30", "tr90"):
        ok &= ~np.isnan(p[rank][:, j])
    if mask is not None:
        ok &= mask
    return np.nonzero(ok)[0]


def net_arr(r):
    return r - PROFIT_SHARE * np.maximum(r, 0.0)


def run_rule(p, rank, n, min_age, min_tvl, null_min_tvl=None, months=None, mask=None):
    """Monthly net returns of the rule, its random-pick null, and per-pick details.

    rank: "tr30", "tr90" (highest trailing return) or "tvl" (largest). Equal parts in the top n eligible; empty
    slots are cash at 0. The null: n drawn at random from the eligible set (for "tvl": age >= min_age and
    TVL >= null_min_tvl); its expected value is (min(n, m) / n) x the mean net return of the m eligible vaults."""
    months = range(len(p["T"])) if months is None else months
    out = {"net": [], "null": [], "n_elig": [], "n_null": [], "picks": []}
    for j in months:
        el = eligible(p, j, min_age, min_tvl, rank, mask)
        key = p["tvl"][el, j] if rank == "tvl" else p[rank][el, j]
        order = np.lexsort((-p["tvl"][el, j], -key))          # by the key, ties by TVL
        pick = el[order[:n]]
        r = net_arr(p["hold"][pick, j])
        out["net"].append(float(r.sum() / n) - MONTHLY_COST)
        nel = el if rank != "tvl" else eligible(p, j, min_age, null_min_tvl, "tvl", mask)
        if len(nel):
            nr = net_arr(p["hold"][nel, j])
            out["null"].append(float(min(n, len(nel)) / n * nr.mean()) - MONTHLY_COST)
        else:
            out["null"].append(-MONTHLY_COST)
        out["n_elig"].append(int(len(el)))
        out["n_null"].append(int(len(nel)))
        out["picks"].append([{"i": int(i), "gross": float(p["hold"][i, j]), "net": float(net_arr(p["hold"][i, j])),
                              "emptied": bool(p["emptied_in"][i, j])} for i in pick])
    return out


def random_paths(p, rank, n, min_age, min_tvl, null_min_tvl=None, months=None, sims=10_000, seed=SEED):
    """Simulated random picks (n from the null's eligible set each month): monthly net returns (sims x months)
    and the share of picked vault-months that lost more than 20%."""
    months = list(range(len(p["T"]))) if months is None else list(months)
    rng = np.random.default_rng(seed)
    res = np.zeros((sims, len(months)))
    big_loss, total = 0, 0
    for c, j in enumerate(months):
        el = eligible(p, j, min_age, null_min_tvl if rank == "tvl" else min_tvl, rank)
        if len(el) == 0:
            res[:, c] = -MONTHLY_COST
            continue
        r = net_arr(p["hold"][el, j])
        k = min(n, len(el))
        keys = rng.random((sims, len(el)))
        sel = np.argpartition(keys, k - 1, axis=1)[:, :k] if k < len(el) else np.tile(np.arange(len(el)), (sims, 1))
        rr = r[sel]
        res[:, c] = rr.sum(axis=1) / n - MONTHLY_COST
        big_loss += int((rr < -0.20).sum())
        total += rr.size
    return res, (big_loss / total if total else np.nan)


def kamino_monthly(raw, starts, end_ms):
    """Kamino USDC supply: daily APY averaged over each month -> monthly growth (1 + APY)^(1/12) - 1; 5% a year
    where Kamino has no data (before Oct 12, 2023). Returns (monthly returns, monthly APY in %, source flags)."""
    rows = {}
    d = os.path.join(raw, "kamino")
    for f in sorted(os.listdir(d)):
        js = json.load(open(os.path.join(d, f)))
        for h in js["history"]:
            rows[h["timestamp"][:10]] = float(h["metrics"]["supplyInterestAPY"])
    T = [ms(s) for s in starts] + [end_ms]
    out, apys, src = [], [], []
    for a, b in zip(T[:-1], T[1:]):
        vals = [v for k, v in rows.items()
                if a <= ms(dt.datetime.fromisoformat(k).replace(tzinfo=dt.timezone.utc)) < b]
        if vals:
            apy = float(np.mean(vals))
            src.append("kamino")
        else:
            apy = 0.05
            src.append("flat5")
        frac = (b - a) / (365.25 / 12 * DAY_MS)
        out.append((1 + apy) ** (frac / 12) - 1)
        apys.append(100 * apy)
    return out, apys, src


def jitosol_usd_monthly(raw, starts, end_ms):
    """JitoSOL's dollar return month by month from DefiLlama's daily prices (price on or just before each date)."""
    d = os.path.join(raw, "llama")
    px = {}
    for f in sorted(os.listdir(d)):
        if f.startswith("jitosol_usd_"):
            js = json.load(open(os.path.join(d, f)))
            for c in js["coins"].values():
                for q in c["prices"]:
                    px[int(q["timestamp"]) * 1000] = float(q["price"])
    ts = np.array(sorted(px))
    pr = np.array([px[t] for t in ts])
    T = [ms(s) for s in starts] + [end_ms]

    def at(t):
        j = int(np.searchsorted(ts, t, side="right")) - 1
        return pr[j] if j >= 0 else np.nan

    return [at(b) / at(a) - 1 for a, b in zip(T[:-1], T[1:])]


def summarize(monthly, picks=None):
    from common import cagr, max_drawdown
    m = np.asarray(monthly, float)
    s = {"months": int(len(m)), "yearly_pct": 100 * cagr(m), "mean_month_pct": 100 * float(m.mean()),
         "worst_month_pct": 100 * float(m.min()), "best_month_pct": 100 * float(m.max()),
         "losing_months": int((m < 0).sum()), "max_drawdown_pct": 100 * max_drawdown(m),
         "dollars_on_2000": 2000 * float(np.prod(1 + m))}
    if picks is not None:
        allp = [x for mo in picks for x in mo]
        s["pick_months"] = len(allp)
        s["picks_lost_over_20pct"] = int(sum(x["net"] < -0.20 for x in allp))
        s["picks_emptied_in_month"] = int(sum(x["emptied"] for x in allp))
    return s


def save_gz_json(obj, path):
    with gzip.open(path, "wt") as f:
        json.dump(obj, f)
