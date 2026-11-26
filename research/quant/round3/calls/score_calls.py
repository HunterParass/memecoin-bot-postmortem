"""Score public call channels' calls as a follower would have traded them (PLAN.md, fixed before scoring, and its
Nov 26 amendment: prices from the public sources around each call, fetch_prices.py, since the packs keep a pool for
its first 15 minutes only).

  QLAB_DATA=/home/user/claudebot-data-combined QLAB_HOLDOUT_FROM=2099-12-31 QLAB_FINAL_EXAM=1 \\
  python research/quant/round3/calls/score_calls.py --prices SCRATCH/prices --rows SCRATCH/rows.parquet \\
      --out research/quant/round3/calls/results.json

BLINDING: only calls posted Aug 10 - Oct 16 are read (fetch_prices.py drops the rest before any price is read); every
price lookup asserts a time before 2026-10-17 00:00 UTC; the pack is refused if it holds a day after Oct 16.
QLAB_FINAL_EXAM=1 only opens Oct 7 - 16 (the fresh pack, a spent test), for the chain clock and the bot's looks.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "research" / "quant"))
sys.path.insert(0, str(ROOT))

import qlab  # noqa: E402

CUT = datetime(2026, 10, 17, tzinfo=timezone.utc).timestamp()
DELAYS = (5, 15, 30)
HOLDS = {"1m": 60, "5m": 300, "30m": 1800, "60m": 3600, "24h": 86400}
PRE = {"1m": 60, "5m": 300, "15m": 900}
MIN_SOL = 0.001                      # a dust swap gives any price at all (the packs' filter)
POOL_FEE = 0.0125                    # PumpSwap's fee in a swap's SOL (sensitivity only: the "mid" prices)
CURVE_BEFORE_S, CURVE_AFTER85_S, POOL_KNOWN_S = 900.0, 245 * 60.0, 890.0     # the packs' windows (coverage count)
# the audited model at a 0.05 SOL stake (SideCosts.realistic; research/COSTS_CUT_NOV08.md): ~3.1 points a round trip
COST = {"buy_curve": 1.333, "buy_amm": 1.309, "sell_curve": 1.333, "sell_amm": 1.309, "fixed": 0.44, "extra": 0.21}
VARIANTS = [f"r_{d}_{k}" for d in DELAYS for k in list(HOLDS) + ["half2x"]]


def net(pe: float, legs: list[tuple[float, float, str]], venue_in: str) -> float:
    """Net % of a buy at pe and sales given as (share, price, venue), at the audited costs."""
    back = sum(s * p * (1 - COST["sell_" + v] / 100) for s, p, v in legs) / pe
    extra = (len(legs) - 1) * COST["extra"]
    return (back * (1 - COST["buy_" + venue_in] / 100) - COST["fixed"] / 100 - extra / 100 - 1) * 100


class Series:
    """One call's prices: curve trades (the curve's price after each) before graduation and PumpSwap swaps (SOL over
    tokens) after it, on the chain's clock, known only inside the fetched windows and outside the sources' gaps."""

    def __init__(self, g, ts, px, wins, gaps):
        self.g, self.ts, self.px, self.wins, self.gaps = g, ts, px, wins, gaps

    def venue(self, t: float) -> str:
        return "amm" if self.g is not None and t >= self.g else "curve"

    def price(self, t: float):
        assert t < CUT, "a price at or after the blind"
        w = next(((lo, hi) for lo, hi in self.wins if lo <= t <= hi), None)
        if w is None or any(a <= t and b >= w[0] for a, b in self.gaps):
            return None
        i = int(np.searchsorted(self.ts, t, side="right")) - 1
        return float(self.px[i]) if i >= 0 and self.ts[i] >= w[0] else None

    def first_after(self, t0: float, t1: float):
        """The first trade's price in [t0, t1] (the window's own start has no trade before it to read)."""
        i = int(np.searchsorted(self.ts, t0, side="left"))
        return float(self.px[i]) if i < len(self.ts) and self.ts[i] <= t1 and self.price(t1) is not None else None

    def first_at_or_above(self, t0: float, t1: float, level: float):
        a, b = np.searchsorted(self.ts, t0, side="right"), np.searchsorted(self.ts, t1, side="right")
        hit = np.nonzero(self.px[a:b] >= level)[0]
        return (float(self.ts[a + hit[0]]), float(self.px[a + hit[0]])) if len(hit) else None


def follow(s: Series, post: float) -> dict:
    out = {"stage": s.venue(post + DELAYS[0])}
    p0 = s.price(post)
    for k, sec in PRE.items():
        # 15 min is the window's start: its reference is the first trade in the window's first minute
        pb = s.price(post - sec) if sec < 900 else s.first_after(post - 900, post - 840)
        out[f"pre_{k}"] = (p0 / pb - 1) * 100 if p0 and pb else None
    for d in DELAYS:
        te = post + d
        pe = s.price(te)
        if not pe:
            continue
        vin = s.venue(te)
        for k, h in HOLDS.items():
            tx = te + h
            px = s.price(tx) if tx < CUT else None
            out[f"r_{d}_{k}"] = net(pe, [(1.0, px, s.venue(tx))], vin) if px else None
        p60 = s.price(te + 3600) if te + 3600 < CUT else None
        if p60:
            hit = s.first_at_or_above(te, te + 3600, 2 * pe)
            legs = [(0.5, hit[1], s.venue(hit[0])), (0.5, p60, s.venue(te + 3600))] if hit else \
                [(1.0, p60, s.venue(te + 3600))]
            out[f"r_{d}_half2x"] = net(pe, legs, vin)
            out[f"hit2x_{d}"] = bool(hit)
    # an insider's trade on the same call: bought 5 (or 1) minutes before the post, sold 1 or 5 minutes after it
    for kb, sb in (("5m", 300), ("1m", 60)):
        pb = s.price(post - sb)
        if not pb:
            continue
        for ks, ss in (("1m", 60), ("5m", 300)):
            px = s.price(post + ss)
            out[f"ins_{kb}_{ks}"] = net(pb, [(1.0, px, s.venue(post + ss))], s.venue(post - sb)) if px else None
    return out


def groups_pnl(tr: pd.DataFrame, post: float, end_px) -> dict:
    """Wallets by when they first bought in the window: in the 15 minutes before the post ('pre') or the 5 minutes after
    it ('post'). Each group's SOL spent from its first buy to the post + 60 min, SOL got back, and what it still held
    valued at the price then (no fees beyond those in the amounts)."""
    if end_px is None or tr.empty:
        return {}
    tr = tr[tr["ts"] <= post + 3600]
    first = tr[tr["is_buy"]].groupby("wallet")["ts"].min()
    out = {}
    for tag, lo, hi in (("pre", post - 900, post), ("post", post, post + 300)):
        ws = set(first[(first >= lo) & (first < hi)].index)
        if not ws:
            continue
        x = tr[tr["wallet"].isin(ws)]
        x = x[x["ts"] >= x["wallet"].map(first)]
        bought, sold = float(x.loc[x["is_buy"], "tok"].sum()), float(x.loc[~x["is_buy"], "tok"].sum())
        out.update({f"{tag}_wallets": len(ws), f"{tag}_spent": float(x.loc[x["is_buy"], "sol"].sum()),
                    f"{tag}_got": float(x.loc[~x["is_buy"], "sol"].sum()),
                    f"{tag}_value": max(bought - sold, 0.0) * end_px,
                    f"{tag}_sold_share": min(1.0, sold / bought) if bought > 0 else None})
    return out


def summarize(rows: list[dict]) -> dict:
    if not rows:
        return {"n": 0}
    e = qlab.evaluate(rows)
    r = np.array([x["ret"] for x in rows])
    return {"n": e["n"], "days": e["days"], "mean": round(e["mean"], 2), "median": round(e["median"], 2),
            "lo90": round(e["lo90"], 2), "hi90": round(e["hi90"], 2), "p_mean_le_0": e["p_mean_le_0"],
            "mean_wo_top1pct": round(e["mean_wo_top1pct"], 2),
            # under 100 calls the top 1% is no call at all: the mean without the single best call says the same
            "mean_wo_best": round(float(np.sort(r)[:-1].mean()), 2) if len(r) > 1 else None,
            "lost50": int((r <= -50).sum()),
            "lost50_share": round(float((r <= -50).mean()), 3), "won100": int((r >= 100).sum()),
            "max": round(float(r.max()), 1), "min": round(float(r.min()), 1)}


def rr(x: pd.DataFrame, col: str) -> list[dict]:
    if col not in x:
        return []
    x = x[x[col].notna()]
    return [{"day": d, "ret": float(v)} for d, v in zip(x["day"], x[col])]


def source_gaps(pack: Path) -> list[tuple[float, float]]:
    """Gaps over 120 s between the old source's consecutive swap or trade files (no rows there)."""
    cov = json.loads((pack / "meta" / "coverage.json").read_text())
    out = []
    for topic in ("swap", "trade"):
        fs = sorted((f for f in cov if f["topic"] == topic and f.get("first")), key=lambda f: f["first"])
        hi = fs[0]["last"] if fs else None
        for f in fs[1:]:
            if f["first"] - hi > 120:
                out.append((hi, f["first"]))
            hi = max(hi, f["last"])
    return out


def pack_coverage(calls: pd.DataFrame, coins: pd.DataFrame) -> pd.Series:
    """Whether the research pack alone would price the 5 s buy and the 5 min sale (the plan's first source)."""
    by = {m: x.sort_values("t60") for m, x in coins.groupby("mint")}
    out = []
    for r in calls.itertuples():
        x = by.get(r.coin)
        if x is None:
            out.append("not in the pack")
            continue
        x = x[x["t60"] - CURVE_BEFORE_S <= r.ts + 5]
        if x.empty:
            out.append("before the coin crossed 60%")
            continue
        c = x.iloc[-1]
        t0, t1 = r.ts + 5, r.ts + 305
        g = None if pd.isna(c["g"]) else float(c["g"])
        if g is not None and t0 >= g:
            out.append("pool, in its first 15 min" if t1 <= g + POOL_KNOWN_S else "pool, after its first 15 min")
        elif pd.isna(c["t85"]):
            out.append("curve, never reached 85%")
        elif t1 <= min(g or math.inf, float(c["t85"]) + CURVE_AFTER85_S) or (g is not None and t1 <= g + POOL_KNOWN_S):
            out.append("curve, in the window")
        else:
            out.append("curve, past the window")
    return pd.Series(out, index=calls.index)


def channel_info(x: pd.DataFrame) -> dict:
    info = {"calls": int(len(x)), "pump_suffix": int(x["pump_suffix"].sum()),
            "matched_as": x["matched_as"].value_counts().to_dict(),
            "with_trades": int(x["has_trades"].sum()), "graduated_by_post": int((x["min_since_grad"] > 0).sum()),
            "pack_alone": x["pack"].value_counts().to_dict(),
            "stage_at_buy": x["stage"].value_counts().to_dict() if "stage" in x else {},
            "hours_since_grad_median": round(float(x["min_since_grad"].median() / 60), 1)
            if x["min_since_grad"].notna().any() else None,
            "mc_sol_post_median": round(float(x["mc_sol_post"].median()), 1)
            if "mc_sol_post" in x and x["mc_sol_post"].notna().any() else None,
            "variants": {v: summarize(rr(x, v)) for v in VARIANTS},
            "mid_prices_r_5": {v: summarize(rr(x, "mid_" + v)) for v in VARIANTS if v.startswith("r_5_")},
            "pre_rise": {k: summarize(rr(x, f"pre_{k}")) for k in PRE},
            "insider": {v: summarize(rr(x, v)) for v in ("ins_5m_1m", "ins_5m_5m", "ins_1m_1m", "ins_1m_5m")}}
    for k in ("1m", "5m", "30m", "half2x"):
        cols = [f"r_{d}_{k}" for d in DELAYS]
        if all(cc in x for cc in cols):
            s = x.dropna(subset=cols)
            info[f"same_calls_{k}"] = {cc: summarize(rr(s, cc)) for cc in cols}
    if "pre_spent" in x and "post_spent" in x:
        b = x.dropna(subset=["pre_spent", "post_spent"])
        b = b[(b["pre_spent"] > 0) & (b["post_spent"] > 0)]
        if len(b):
            pre_r = (b["pre_got"] + b["pre_value"]) / b["pre_spent"]
            post_r = (b["post_got"] + b["post_value"]) / b["post_spent"]
            info["wallet_groups"] = {
                "calls": int(len(b)), "pre_wallets": int(b["pre_wallets"].sum()),
                "post_wallets": int(b["post_wallets"].sum()),
                "pre_spent_sol": round(float(b["pre_spent"].sum()), 2),
                "pre_result_pct": round(float((b["pre_got"] + b["pre_value"]).sum() / b["pre_spent"].sum() * 100
                                              - 100), 1),
                "post_spent_sol": round(float(b["post_spent"].sum()), 2),
                "post_result_pct": round(float((b["post_got"] + b["post_value"]).sum() / b["post_spent"].sum()
                                               * 100 - 100), 1),
                "pre_median_call_pct": round(float(pre_r.median() * 100 - 100), 1),
                "post_median_call_pct": round(float(post_r.median() * 100 - 100), 1),
                "pre_sold_share_median": round(float(b["pre_sold_share"].median()), 3),
                "post_sold_share_median": round(float(b["post_sold_share"].median()), 3),
                "calls_pre_beat_post": int((pre_r > post_r).sum())}
    bl = x[x["boost_look"]]
    info["boost_look_bought"] = {"calls": int(len(bl)), "call_before_look": int((bl["look_minus_post"] > 0).sum()),
                                 "r_5_5m": summarize(rr(bl, "r_5_5m")), "r_5_half2x": summarize(rr(bl, "r_5_half2x")),
                                 "rest_r_5_5m": summarize(rr(x[~x["boost_look"]], "r_5_5m"))}
    return info


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--prices", required=True, help="fetch_prices.py's folder")
    ap.add_argument("--pack", default="/home/user/claudebot-data", help="the old pack (its sources' file spans)")
    ap.add_argument("--rows", required=True, help="per-call rows (scratch; pre-Oct 17 calls only)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--channels", help="parse_calls.py's --summary (per-channel counts) to fold into --out")
    a = ap.parse_args(argv)
    if any(d > "2026-10-16" for d in qlab.all_days()):
        raise SystemExit("the pack holds a day after Oct 16: refusing (blinding)")
    P = Path(a.prices)
    calls = pd.read_parquet(P / "calls_resolved.parquet")
    assert calls["ts"].max() < CUT
    calls["day"] = [datetime.fromtimestamp(t, tz=timezone.utc).strftime("%Y-%m-%d") for t in calls["ts"]]
    calls["key"] = [f"{c}/{p}/{m}" for c, p, m in zip(calls["channel"], calls["post_id"], calls["mint"])]
    sw = pd.read_parquet(P / "swap.parquet")
    cv = pd.read_parquet(P / "curve.parquet")
    gaps = source_gaps(Path(a.pack))

    # the chain's clock for the old source's swaps (stamped on receipt); the fresh source's are block times
    if len(sw):
        sw = sw.drop_duplicates(["key", "slot", "tx_index", "is_buy", "sol", "tok", "wallet"])
        sw["ts"] = np.where(sw["src"] == "slinky", qlab.chain_time(sw["slot"].to_numpy()), sw["ts"])
        sw = sw[(sw["sol"] >= MIN_SOL) & (sw["tok"] > 0)].copy()
        sw["px"] = sw["sol"] / sw["tok"]
        # a broken row (a swap priced 10x away from the median of its 10 neighbours in the same pool) is left out
        sw = sw.sort_values(["key", "ts", "slot", "tx_index"])
        med = sw.groupby("key")["px"].transform(lambda v: v.rolling(11, center=True, min_periods=3).median())
        odd = (sw["px"] > 10 * med) | (sw["px"] < med / 10)
        print(f"swaps: {len(sw):,}, broken rows left out: {int(odd.sum())}")
        sw = sw[~odd]
        sw["px_mid"] = np.where(sw["is_buy"], sw["px"] / (1 + POOL_FEE), sw["px"] / (1 - POOL_FEE))
    if len(cv):
        cv = cv.drop_duplicates(["key", "slot", "tx_index", "is_buy", "sol", "tok", "wallet"])
        cv["px_mid"] = cv["px"]
    sw_by = {k: x.sort_values(["ts", "slot", "tx_index"]) for k, x in sw.groupby("key")} if len(sw) else {}
    cv_by = {k: x.sort_values(["ts", "slot", "tx_index"]) for k, x in cv.groupby("key")} if len(cv) else {}

    coins = qlab.coins("all")
    calls["pack"] = pack_coverage(calls, coins)
    looks = coins[coins["look"] == "bought"].groupby("mint")["look_ts"].min()

    rows = []
    for r in calls.itertuples():
        g = None if r.g is None or r.g != r.g else float(r.g)
        w1 = (r.ts - 900, min(r.ts + 3660, CUT - 1))
        w2 = (r.ts + 86400 - 6 * 3600, min(r.ts + 86400 + 35, CUT - 1))
        wins = [w for w in (w1, w2) if w[0] < w[1]]
        c_ = cv_by.get(r.coin)
        s_ = sw_by.get(r.pool) if isinstance(r.pool, str) else None
        if c_ is not None and g is not None:
            c_ = c_[c_["ts"] < g]
        if s_ is not None and g is not None:
            s_ = s_[s_["ts"] >= g]
        parts = [x for x in (c_, s_) if x is not None and len(x)]
        row = {"key": r.key, "channel": r.channel, "day": r.day, "ts": r.ts, "coin": r.coin, "matched_as": r.matched_as,
               "graduated": g is not None, "pack": r.pack, "pump_suffix": r.coin.endswith("pump"),
               "has_trades": bool(parts), "boost_look": r.coin in looks.index,
               "look_minus_post": float(looks[r.coin] - r.ts) if r.coin in looks.index else None,
               "min_since_grad": (r.ts - g) / 60 if g is not None else None}
        if parts:
            tr = pd.concat(parts).sort_values("ts")
            tsa = tr["ts"].to_numpy(float)
            s = Series(g, tsa, tr["px"].to_numpy(float), wins, gaps)
            row.update(follow(s, float(r.ts)))
            sm = Series(g, tsa, tr["px_mid"].to_numpy(float), wins, gaps)
            row.update({"mid_" + k: v for k, v in follow(sm, float(r.ts)).items() if k.startswith("r_5_")})
            p0 = s.price(float(r.ts))
            row["mc_sol_post"] = p0 * 1e9 if p0 else None
            row.update(groups_pnl(tr[tr["ts"] >= r.ts - 900], float(r.ts), s.price(float(r.ts) + 3600)))
        rows.append(row)
    rows = pd.DataFrame(rows)
    rows.to_parquet(a.rows, index=False)

    out = {"calls_in_window": int(len(calls)), "channels": {}, "preview": {}}
    if a.channels:
        for ch, v in json.loads(Path(a.channels).read_text()).items():
            ids = v.get("id_span") or [0, 0]
            out["preview"][ch] = {k: v.get(k) for k in ("info", "posts_visible", "id_span", "first", "last",
                                                         "posts_per_day", "posts_with_mint", "calls_first",
                                                         "calls_pump_suffix", "forwards")}
            out["preview"][ch]["deleted_share_of_ids"] = round(v["ids_missing_in_span"] / max(1, ids[1] - ids[0] + 1),
                                                              3)
    for name, x in [(ch, rows[rows["channel"] == ch]) for ch in sorted(rows["channel"].unique())] + [("POOLED", rows)]:
        out["channels"][name] = channel_info(x)
    Path(a.out).write_text(json.dumps(out, indent=1, default=str))
    p = out["channels"]["POOLED"]
    print(json.dumps({k: p[k] for k in ("calls", "with_trades", "pack_alone", "stage_at_buy")}, default=str))
    for v in ("r_5_1m", "r_5_5m", "r_5_60m", "r_5_24h", "r_5_half2x", "r_30_5m"):
        print(v, p["variants"][v])
    return 0


if __name__ == "__main__":
    sys.exit(main())
