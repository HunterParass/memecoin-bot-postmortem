"""farm-free (round 3): shared paths, constants and helpers.

The question: can a farmer registry built only from what the bot already reads (free on Helius's plan) keep the
farmer half of candidate B? B = A or "farmer-held" (r2-nevergrad); B' = (e) or a free farmer rule.

All old history (Aug 10 - Oct 6, QLAB_HOLDOUT_FROM=2099-12-31). Other agents' caches are read, never written:
r2-nevergrad's feature table and farmer facts, r2-audit's labels, (e) table and look-universe returns."""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QLAB_HOLDOUT_FROM", "2099-12-31")
sys.dont_write_bytecode = True   # the round-2 code below is imported read only
HERE = Path(__file__).resolve().parent
QUANT = HERE.parents[1]
sys.path.insert(0, str(QUANT))
sys.path.insert(0, str(QUANT / "round2" / "nevergrad"))
sys.path.insert(0, str(QUANT / "round2" / "audit"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import qlab  # noqa: E402

CACHE = HERE / "cache"
CACHE.mkdir(exist_ok=True)
_WT = Path("/home/user/ClaudeBot/.claude/worktrees")
NG_CACHE = _WT / "agent-ad820b8dbe7cc7ab9" / "research/quant/round2/nevergrad/cache"   # r2-nevergrad's (read only)
AU_CACHE = _WT / "agent-ae489b5cbf0006acb" / "research/quant/round2/audit/cache"       # r2-audit's (read only)

FOLDS = ["2026-08-17", "2026-08-24", "2026-08-31", "2026-09-07", "2026-09-14", "2026-09-21", "2026-09-28",
         "2026-10-05"]
LOOKBACK = 7 * 86400.0          # the farmer record's window (r2-nevergrad's f_farm_held)
WIN = 330.0                     # the buyback window the full registry reads: g to g + 330 s
V4_WINDOWS = ((28.0, 44.0), (292.0, 322.0))   # the decision-path recorder's pool reads (boost.CHAIN_*_WINDOW)
# a v4 record is read once the longest hold is over: last pass + the 2 h stop + its margin + the graduation window
# + 120 s (boost.dpath_due)
V4_DELAY = 7200.0 + 180.0 + 420.0 + 120.0
STOP_REACH = 7200.0 + 180.0     # the v4 reads a graduation window only for a graduation this soon after the pass
FINALIZED_LAG = 13.0            # the crowd read asks `finalized`: the last ~13 s of trades aren't in it
CROWD_N, CROWD_BACK = 100, 180.0   # the crowd read: the latest 100 trades, buyers in its last 180 s
CROWD_MIN = 3                   # the store's farmer: a late buyer of 3+ other coins (store.late_buyer_counts)
LIST_N = 300                    # SD300's list: the last 300 curve trades before the look
TOP_N = 19                      # getTokenLargestAccounts' 20 accounts less the curve's
DENSITY = 0.40                  # live ~58 rule-passed looks a day against this data's ~145 (SD300's density check)
SEEDS = (1, 2, 3)


def week_of(d: str) -> str:
    return qlab.week_of(d)


def wallet_hash(a) -> np.ndarray:
    return pd.util.hash_array(np.asarray(a, dtype=object)).view(np.int64)


def base_rows() -> pd.DataFrame:
    """r2-nevergrad's population (7,123 rows: every look that said bought, plus the eligible buys), with the eligible
    buys' outcomes, my labels (r2-audit's sudden-death label), and the look universe's returns (r2-audit's)."""
    p = CACHE / "rows.parquet"
    if p.exists():
        return pd.read_parquet(p)
    fa = pd.read_parquet(NG_CACHE / "feats_all.parquet", columns=["mint", "day", "eligible", "D", "standard"])
    co = qlab.coins("discovery")
    b = co[co["eligible"]][["mint", "day", "ret", "ret_look", "exit_ts", "grad"]].assign(eligible=True)
    x = fa.merge(b, on=["mint", "day", "eligible"], how="left")
    x = x.merge(pd.read_parquet(AU_CACHE / "my_labels.parquet"), on=["mint", "day"], how="left")
    lu = pd.read_parquet(AU_CACHE / "lookuni_ret.parquet")[["mint", "day", "ret_lk"]]
    x = x.merge(lu, on=["mint", "day"], how="left").reset_index(drop=True)
    x["week"] = [week_of(d) for d in x["day"]]
    x.to_parquet(p, index=False)
    return x


def sample_looks(looks: pd.DataFrame, seed: int, density: float = DENSITY) -> np.ndarray:
    """Which looks the live bot would have made: each (mint, day) look kept at random with `density` (the live scanner
    sees part of the market; its looks are ~40% of this data's)."""
    order = looks.sort_values(["day", "mint"]).index.to_numpy()
    u = np.random.default_rng(seed).random(len(order))
    keep = np.zeros(len(looks), bool)
    keep[order] = u < density
    return keep


class Facts:
    """A farmer record: (wallet hash, coin code, the time the fact is public). Lookups count each wallet's facts in
    the 7 days before a cut, never the judged coin's own."""

    def __init__(self, wh, mc, known):
        o = np.argsort(wh, kind="stable")
        self.wh = np.asarray(wh, np.int64)[o]
        self.mc = np.asarray(mc, np.int32)[o]
        self.known = np.asarray(known, float)[o]

    def count(self, whs: np.ndarray, cut: float, mcode_x: int, lookback: float | None = LOOKBACK) -> np.ndarray:
        nw = len(whs)
        lo, hi = np.searchsorted(self.wh, whs, "left"), np.searchsorted(self.wh, whs, "right")
        cnt = hi - lo
        if not cnt.any():
            return np.zeros(nw)
        idx = np.repeat(np.arange(nw), cnt)
        rr = np.repeat(lo, cnt) + (np.arange(int(cnt.sum())) - np.repeat(np.cumsum(cnt) - cnt, cnt))
        ok = (self.known[rr] < cut) & (self.mc[rr] != mcode_x)
        if lookback is not None:
            ok &= self.known[rr] >= cut - lookback
        return np.bincount(idx[ok], None, nw)


def share(net: np.ndarray, mask: np.ndarray) -> float:
    s = net.sum()
    return float(net[mask].sum() / s) if s > 0 else np.nan


def lift_stats(r: np.ndarray, keep: np.ndarray, days: np.ndarray, wk: np.ndarray, boot: int = 2000) -> dict:
    """The amended bar's numbers for one return column: lift (kept mean minus all), its 90% interval resampling whole
    days (the ratio of resampled sums, as r2-audit), per-fold lifts, kept share and the kept buys' own mean."""
    m = ~np.isnan(r)
    r, keep, days, wk = r[m], keep[m], days[m], wk[m]
    lv = float(r[keep].mean() - r.mean())
    keys = sorted(set(days))
    di = {d: i for i, d in enumerate(keys)}
    idx = np.array([di[d] for d in days])
    s_kr, s_k = np.bincount(idx, keep * r, len(keys)), np.bincount(idx, keep, len(keys))
    s_r, s_n = np.bincount(idx, r, len(keys)), np.bincount(idx, None, len(keys))
    pick = np.random.default_rng(7).integers(0, len(keys), (boot, len(keys)))
    bs = np.sort(s_kr[pick].sum(1) / np.maximum(s_k[pick].sum(1), 1) - s_r[pick].sum(1) / s_n[pick].sum(1))
    fl = [float(r[(wk == w) & keep].mean() - r[wk == w].mean()) if ((wk == w) & keep).any() else np.nan
          for w in FOLDS]
    q = np.quantile(r, 0.99)
    top = r <= q
    return {"n": int(len(r)), "kept": float(keep.mean()), "kept_mean": float(r[keep].mean()),
            "all_mean": float(r.mean()), "lift": lv, "lo90": float(bs[int(0.05 * boot)]),
            "hi90": float(bs[int(0.95 * boot)]), "folds": fl, "folds_pos": int(sum(v > 0 for v in fl)),
            "lift_wo_top1": float(r[keep & top].mean() - r[top].mean())}


def line(name: str, s: dict) -> str:
    return (f"{name}: n {s['n']}, kept {s['kept']:.1%} (kept mean {s['kept_mean']:+.2f} vs all {s['all_mean']:+.2f}), "
            f"LIFT {s['lift']:+.2f} (90% {s['lo90']:+.2f} to {s['hi90']:+.2f}), folds + {s['folds_pos']}/8 "
            f"[{' '.join(f'{v:+.1f}' for v in s['folds'])}], w/o top 1% {s['lift_wo_top1']:+.2f}")
