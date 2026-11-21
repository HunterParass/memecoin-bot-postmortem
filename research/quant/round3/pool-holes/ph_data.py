"""Pool holes: the shared data (round 3, pool-holes). The eligible buys of the 48 days (x-audit's loader) with their
PumpSwap swaps re-read WITH their slots, so each swap can be put on two clocks:

- ts_recv: the dataset's own stamp. Slinky21's swap topic carries its collector's clock, not the chain's: a median
  ~1 s late, but tens of seconds late in a backlog, and the same swap can come twice, once a minute later.
- ts_chain: the block time of the swap's slot, read off the curve trades (pump.fun's own event times, whole seconds,
  on the chain's clock like g itself) and interpolated between their slots. It matches the public RPC's getBlockTime
  to the second on the slots checked.

A swap is one chain event per (slot, tx_index, wallet, side, SOL, tokens): duplicates collapse to it (its earliest
receive stamp is kept, as qlab and x-audit do). Swaps are kept from g to g+900 on EITHER clock.
"""

from __future__ import annotations

import os
import pickle
import sys
from pathlib import Path

os.environ.setdefault("QLAB_HOLDOUT_FROM", "2099-12-31")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "round2" / "x-audit"))
import numpy as np  # noqa: E402
import xa_load as L  # noqa: E402

lab = L.lab
CACHE = HERE / "cache"
V = 1
_MAP = None


def slot_map():
    """(slots, chain times) from every curve trade of the 48 days: the earliest stamp of each slot."""
    global _MAP
    if _MAP is None:
        f = CACHE / "slot_time.npz"
        if f.exists():
            z = np.load(f)
            _MAP = (z["s"], z["t"])
        else:
            c = lab.con(threads=2)
            src = ", ".join(f"'{lab.q(p)}'" for p in sorted((lab.DATA / "curve").glob("day_*.parquet")))
            df = c.sql(f"""SELECT slot, min(ts) AS ts FROM read_parquet([{src}]) WHERE kind = 't'
                           GROUP BY slot ORDER BY slot""").df()
            s, t = df["slot"].to_numpy(np.int64), df["ts"].to_numpy(float)
            t = np.maximum.accumulate(t)   # 8 of 7.6M steps run backwards by a second: keep the map monotone
            CACHE.mkdir(exist_ok=True)
            np.savez(f, s=s, t=t)
            _MAP = (s, t)
    return _MAP


def chain_time(slots):
    s, t = slot_map()
    return np.interp(np.asarray(slots, float), s.astype(float), t)


def _swaps(c, mints_g: dict):
    spans = L._pool_spans()
    lo, hi = min(mints_g.values()), max(mints_g.values()) + lab.POOL_AFTER_S
    fs = [f for f, s in spans.items() if s is None or (s[1] >= lo - 600 and s[0] <= hi + 600)]
    src = ", ".join(f"'{lab.q(f)}'" for f in fs)
    ms = ", ".join("'" + m + "'" for m in mints_g)
    return c.sql(f"""SELECT mint, slot, tx_index, wallet, is_buy, sol, tok, min(ts) AS ts_recv, count(*) AS copies,
                            max(ts) - min(ts) AS copy_spread, any_value(pool) AS pool
                     FROM read_parquet([{src}])
                     WHERE mint IN ({ms}) AND ts >= {lo - 5} AND ts <= {hi + 600}
                       AND sol >= {lab.MIN_POOL_SOL} AND tok > 0
                       AND sol / tok BETWEEN {lab.POOL_PX[0] * lab.G!r} AND {lab.POOL_PX[1] * lab.G!r}
                     GROUP BY mint, slot, tx_index, wallet, is_buy, sol, tok""").df()


def day(d: str, refresh: bool = False):
    f = CACHE / f"ph_{d}_v{V}.pkl"
    if f.exists() and not refresh:
        return pickle.loads(f.read_bytes())
    coins = L.day(d)
    mg = {x["mint"]: x["g"] for x in coins if x["g"] is not None}
    out = []
    if mg:
        df = _swaps(lab.con(threads=2), mg)
        df["ts_chain"] = chain_time(df["slot"].to_numpy())
        by = {m: g for m, g in df.groupby("mint")}
        for x in coins:
            y = dict(x)
            p = by.get(x["mint"])
            if x["g"] is not None and p is not None:
                g = x["g"]
                p = p[((p["ts_recv"] >= g) & (p["ts_recv"] <= g + lab.POOL_AFTER_S))
                      | ((p["ts_chain"] >= g) & (p["ts_chain"] <= g + lab.POOL_AFTER_S))]
                p = p.sort_values(["slot", "tx_index"])
                y["pool"] = p["pool"].mode().iloc[0] if p["pool"].notna().any() else None
                for k, col in (("slot", "slot"), ("txi", "tx_index"), ("trecv", "ts_recv"), ("tchain", "ts_chain"),
                               ("copies", "copies"), ("spread", "copy_spread")):
                    y["s_" + k] = p[col].to_numpy()
                y["s_px"] = (p["sol"] / p["tok"]).to_numpy(float)
                y["s_sol"] = p["sol"].to_numpy(float)
                y["s_buy"] = p["is_buy"].fillna(False).to_numpy(bool)
                y["s_wal"] = p["wallet"].astype(str).to_numpy()
            else:
                y["pool"] = None
                for k in ("slot", "txi", "trecv", "tchain", "copies", "spread", "px", "sol"):
                    y["s_" + k] = np.zeros(0)
                y["s_buy"] = np.zeros(0, bool)
                y["s_wal"] = np.zeros(0, str)
            out.append(y)
    else:
        out = [dict(x) for x in coins]
    CACHE.mkdir(exist_ok=True)
    f.write_bytes(pickle.dumps(out))
    return out


def all_coins(verbose=False):
    out = []
    for d in lab.days("all"):
        out += day(d)
        if verbose:
            print(d, len(out), flush=True)
    return out


def on_clock(x, clock: str):
    """A copy of coin x whose pool arrays (pts, ppx, psol, pbuy, pwal: x-audit's layout) are on the given clock:
    'recv' (the dataset's stamps, as every study so far) or 'chain' (block times), in time order, g..g+900."""
    y = dict(x)
    y.pop("_agent", None)
    if x["g"] is None or not len(x["s_slot"]):
        y["pts"], y["ppx"], y["psol"] = np.zeros(0), np.zeros(0), np.zeros(0)
        y["pbuy"], y["pwal"] = np.zeros(0, bool), np.zeros(0, str)
        return y
    t = x["s_trecv"] if clock == "recv" else x["s_tchain"]
    g = x["g"]
    keep = (t >= g) & (t <= g + lab.POOL_AFTER_S)
    o = np.lexsort((x["s_txi"][keep], x["s_slot"][keep], t[keep])) if clock == "recv" else \
        np.lexsort((x["s_txi"][keep], x["s_slot"][keep]))
    y["pts"] = t[keep][o].astype(float)
    y["ppx"], y["psol"] = x["s_px"][keep][o], x["s_sol"][keep][o]
    y["pbuy"], y["pwal"] = x["s_buy"][keep][o], x["s_wal"][keep][o]
    y["pslot"] = x["s_slot"][keep][o]
    y["ptxi"] = x["s_txi"][keep][o]
    return y


if __name__ == "__main__":
    xs = all_coins(verbose=True)
    print("buys", len(xs), "with pool swaps", sum(len(x["s_slot"]) > 0 for x in xs))
