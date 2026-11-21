"""The quant round's shared lab (Ideas #404, Nov 16): one loader, one cost model and one score for every research
agent, so their numbers can be compared and none of them can peek at the final exam.

The data: research/quant_pack.py's repo (<owner>/ClaudeBot-data), cloned at QLAB_DATA (default: ClaudeBot-data next
to this repo). Old history, Aug 9 - Oct 8 2026, all before the blind (2026-10-17).

THE SPLIT (fixed before any agent ran; never moved):
- DISCOVERY: trigger days before 2026-09-14. Everything the agents learn, tune and choose comes from these.
- HOLDOUT (the final exam): 2026-09-14 on. Every loader here refuses those days unless QLAB_FINAL_EXAM=1, which only
  the lead session sets, once, to score the frozen finalists. An agent never sets it, nor reads those days another way.

THE HONESTY RULES (built in where they can be):
- An entry is never before the scanner first sees the coin at 60%+ (`seen_ts`): every coin here is one that crossed
  60%, so an earlier entry knows the future (survivorship). `check_entry` raises.
- A decision at time t fills at the price LATENCY_S later (the audited costs were measured that way).
- Pool prices exist only from the graduation to 15 min after it (`POOL_AFTER_S`); an exit later than that can't be
  priced and `pool_px_at` raises.
- Costs: the audited round trip (COSTS; ~3.1% at the bot's 0.07 SOL). `net()` applies them to every trade.

Interfaces:
- coins(split): one row a trigger coin (the curve pass's row, the scanner's look, the bot's look, and the rule's
  outcome as it runs today: `ret` at the audited costs; `bought` the bot's look bought it; `eligible` the
  certification counts it (daytime)).
- curve(days, mints): curve trades ('t' rows); wallets(days, mints): the same with wallet and tokens (once pushed);
  pools(mints): PumpSwap swaps 0-15 min after graduation; bars(day): history_backtest's 1-minute and 1-second bars.
- evaluate(rows) / report(name, rows, tried): the one score (by day, bootstrapped by day, with the number of
  variants tried).
"""

from __future__ import annotations

import gzip
import json
import math
import os
import random
import statistics
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))

import history_backtest as hb  # noqa: E402

# next to the repo; from an agent's worktree (inside the repo) the main checkout's neighbour
DATA = Path(os.environ.get("QLAB_DATA") or next(
    (p for p in (ROOT.parent / "ClaudeBot-data", Path("/home/user/ClaudeBot-data")) if p.exists()),
    ROOT.parent / "ClaudeBot-data"))
# Nov 21 (filter round 2): the holdout was scored once (EXAM_FINAL.md) and is spent; round 2 sets QLAB_HOLDOUT_FROM
# past the data so every day is discovery, judged by a rolling walk-forward and then a forward paper test
HOLDOUT_FROM = os.environ.get("QLAB_HOLDOUT_FROM") or "2026-09-14"
# Nov 21 (round 3): Oct 7 - 16 (research/fresh_data.py) are a one-shot test of frozen rules: locked like the holdout
# whatever QLAB_HOLDOUT_FROM says, so only the lead session's single scoring run (QLAB_FINAL_EXAM=1) reads them
FRESH_FROM = "2026-10-07"
FIRST_DAY = "2026-08-09"
G = hb.GRAD_PRICE_SOL
LATENCY_S = 2.0
POOL_AFTER_S = 900.0
MIN_POOL_SOL, POOL_PX = 0.001, (0.05, 50.0)    # history_v2's dust filters (a dust swap gives any price at all)
SIZE_SOL = 0.07                                # the bot's shadow size
JACKPOT = hb.JACKPOT


class HoldoutLocked(RuntimeError):
    pass


def unlocked() -> bool:
    return os.environ.get("QLAB_FINAL_EXAM") == "1"


def split_of(day: str) -> str:
    return "holdout" if day >= HOLDOUT_FROM or day >= FRESH_FROM else "discovery"


def guard(days) -> list[str]:
    days = sorted(set(days))
    bad = [d for d in days if split_of(d) == "holdout"]
    if bad and not unlocked():
        raise HoldoutLocked(f"{bad[0]}{' and more' if len(bad) > 1 else ''}: the holdout (from {HOLDOUT_FROM}) is "
                            "the final exam; only the lead session scores it, once, on frozen rules")
    return days


def all_days() -> list[str]:
    return sorted(p.name[4:14] for p in (DATA / "days").glob("day_*.json.gz"))


def days(split: str = "discovery") -> list[str]:
    """The days with data: 'discovery' (default), 'holdout' (the exam: locked) or 'all' (locked past the split)."""
    ds = all_days()
    if split == "discovery":
        return [d for d in ds if split_of(d) == "discovery"]
    if split == "holdout":
        return guard([d for d in ds if split_of(d) == "holdout"])
    if split == "all":
        return guard(ds)
    raise ValueError(split)


def week_of(day: str) -> str:
    d = datetime.strptime(day, "%Y-%m-%d")
    return (d - timedelta(days=d.weekday())).strftime("%Y-%m-%d")


def day_of(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")


# ------------------------------------------------------------------ data


def con(threads: int = 2, memory_gb: float = 2.0):
    """DuckDB, small: seven agents share four cores and 15 GB."""
    import duckdb

    c = duckdb.connect()
    c.sql(f"SET threads TO {threads}; SET memory_limit = '{memory_gb:g}GB'; SET preserve_insertion_order = false; "
          "SET enable_progress_bar = false;")
    return c


def q(p) -> str:
    return Path(p).as_posix().replace("'", "''")


def _files(sub: str, ds: list[str]) -> list[Path]:
    out = []
    for d in ds:
        out += sorted((DATA / sub).glob(f"day_{d}.parquet")) + sorted((DATA / sub).glob(f"day_{d}_p*.parquet"))
    return out


def _df(c, sql: str):
    return c.sql(sql).df()


def _mints_sql(mints) -> str:
    if mints is None:
        return ""
    ms = list(mints)
    if not ms:
        return " AND false"
    return " AND mint IN (" + ", ".join("'" + m.replace("'", "''") + "'" for m in ms) + ")"


def curve(ds, mints=None, c=None):
    """Curve trades (kind 't') of the days' trigger coins that reached 85% within the wait: ts, slot, tx_index, ord,
    px (the curve's price after the trade, SOL a token), sol, is_buy (null in the source for some sells: read as
    false). From 15 min before the trigger to 245 min after the first 85%."""
    ds = guard([ds] if isinstance(ds, str) else ds)
    fs = _files("curve", ds)
    if not fs:
        return _empty(["mint", "ts", "slot", "tx_index", "ord", "px", "sol", "is_buy"])
    c = c or con()
    src = ", ".join(f"'{q(f)}'" for f in fs)
    return _df(c, f"""SELECT mint, ts, slot, tx_index, ord, px, sol, coalesce(is_buy, false) AS is_buy
                      FROM read_parquet([{src}]) WHERE kind = 't'{_mints_sql(mints)} ORDER BY mint, ord""")


def wallets(ds, mints=None, c=None):
    """Every curve trade of the days' trigger coins up to 1 h after the trigger, with the wallet: ts, slot,
    tx_index, ord, wallet, is_buy, sol, tok, px, done (the completing buy), k (constant product / standard), cfee.
    Empty until the laptop's wallets step is pushed (has_wallets())."""
    ds = guard([ds] if isinstance(ds, str) else ds)
    fs = _files("wallets", ds)
    if not fs:
        return _empty(["mint", "ts", "slot", "tx_index", "ord", "wallet", "is_buy", "sol", "tok", "px", "done", "k",
                       "cfee"])
    c = c or con()
    src = ", ".join(f"'{q(f)}'" for f in fs)
    return _df(c, f"""SELECT mint, ts, slot, tx_index, ord, wallet, is_buy, sol, tok, px, done, k, cfee
                      FROM read_parquet([{src}]) WHERE true{_mints_sql(mints)} ORDER BY mint, ord""")


def has_wallets() -> bool:
    return any((DATA / "wallets").glob("day_*.parquet"))


def pools(mints, c=None):
    """PumpSwap swaps of graduated trigger coins, 0-15 min after graduation (dust left out): mint, ts, slot,
    tx_index, is_buy, sol, tok, px (SOL a token), wallet. Only coins of unlocked days."""
    ms = set(mints)
    allowed = _allowed_mints()
    if ms - allowed:
        raise HoldoutLocked("a coin outside the unlocked days' triggers: pools() takes coins from coins() only")
    fs = sorted((DATA / "pools").glob("*.parquet"))
    if not fs or not ms:
        return _empty(["mint", "ts", "slot", "tx_index", "is_buy", "sol", "tok", "px", "wallet"])
    c = c or con()
    src = ", ".join(f"'{q(f)}'" for f in fs)
    # Nov 15 (exits): the source swap files overlap in time, so a coin near a file's edge had each swap twice
    return _df(c, f"""SELECT DISTINCT mint, ts, slot, tx_index, is_buy, sol, tok, sol / tok AS px, wallet
                      FROM read_parquet([{src}])
                      WHERE sol >= {MIN_POOL_SOL} AND tok > 0
                        AND sol / tok BETWEEN {POOL_PX[0] * G!r} AND {POOL_PX[1] * G!r}{_mints_sql(ms)}
                      ORDER BY mint, ts, slot, tx_index""")


_ALLOWED: dict = {}


def _allowed_mints() -> set:
    key = unlocked()
    if key not in _ALLOWED:
        df = coins("all" if unlocked() else "discovery")
        _ALLOWED[key] = set(df["mint"]) if "mint" in df else set()
    return _ALLOWED[key]


def bars(day: str):
    """history_backtest's day file: (coins, minutes, seconds); bars are (t, open, high, low, close, volume, pool?)."""
    guard([day])
    return hb.load_days([DATA / "days" / f"day_{day}.json.gz"])


def _empty(cols):
    import pandas as pd

    return pd.DataFrame({k: [] for k in cols})


def coins(split: str = "discovery"):
    """One row a trigger coin of the split's days: the curve pass's row (t60 the first trade at 60%+, px60, created,
    t85 the first 85% within the 2 h wait, g the completing buy or NaN, k60 the curve's constant product over the
    standard one, cfee60, seen_ts/seen_px/seen_high the scanner's first look), the bot's look (look, look_ts), and
    the rule's outcome as it runs today where it traded (outcomes.parquet: bought, eligible, ret, ret_fixed,
    reason, entry_ts, entry_px), and decision_ts: the latest time a filter's features may see (the earlier of the
    bot's look and the priced entry, less the fill's 2 s)."""
    return _coins(days(split))


def day_coins(day: str):
    """coins() for one day: what a finalist calls on each day (on an exam day coins('discovery') is empty, and
    coins('all') is locked for the agents). Cached by day."""
    if day not in _DAY_COINS:
        _DAY_COINS.clear() if len(_DAY_COINS) > 8 else None
        _DAY_COINS[day] = _coins(guard([day]))
    return _DAY_COINS[day].copy()


_DAY_COINS: dict = {}


def _coins(ds: list[str]):
    import pandas as pd

    fs = _files("curve", ds)
    c = con()
    src = ", ".join(f"'{q(f)}'" for f in fs)
    df = _df(c, f"""SELECT mint, ts AS t60, px AS px60, created, t85, g, tape_vol, tape_n, k60, cfee60, seen_ts,
                           seen_px, seen_high FROM read_parquet([{src}]) WHERE kind = 'c'""") if fs else _empty([])
    if df.empty:
        return df
    df["day"] = [day_of(t) for t in df["t60"]]
    df = df[df["day"].isin(ds)]
    looks = {}
    for d in ds:
        for r in json.loads(gzip.decompress((DATA / "days" / f"day_{d}.json.gz").read_bytes())):
            if r["kind"] == "c" and r.get("look"):
                looks[r["mint"]] = r["look"]
    df["look"] = [looks.get(m, [None, None])[0] for m in df["mint"]]
    df["look_ts"] = [looks.get(m, [None, None])[1] for m in df["mint"]]
    out = _outcomes(ds)
    if out is not None:
        df = df.merge(out, on="mint", how="left")
        # Nov 15 (filter-ml): a coin with trigger rows on several days carried its one trade on each. The trade
        # stays on its own trigger row only: the latest t60 at or before its entry (+1 s)
        has = df["entry_ts"].notna() & (df["t60"] <= df["entry_ts"] + 1.0)
        own = df[has].groupby("mint")["t60"].transform("max")
        keep = pd.Series(False, index=df.index)
        keep.loc[own.index] = df.loc[own.index, "t60"] == own
        cols = [c for c in out.columns if c != "mint"]
        df.loc[~keep, cols] = None
        df["bought"] = df["bought"].astype("boolean").fillna(False).astype(bool)
        df["eligible"] = df["eligible"].astype("boolean").fillna(False).astype(bool)
    else:
        df["entry_ts"] = float("nan")
    # Nov 15 (filter-ml): the shadow book prices its buy from the candle rule's entry, which comes before the bot's
    # look decision on ~44% of the rule's buys: a feature at look_ts could see trades after the priced entry. A
    # filter decides at decision_ts, the earlier of the two (less the fill's 2 s)
    lt = pd.to_numeric(df["look_ts"], errors="coerce")
    df["decision_ts"] = pd.concat([lt, df["entry_ts"] - LATENCY_S], axis=1).min(axis=1)
    # Nov 15 (the auditor): the book prices ~44% of the rule's buys before the bot's look decides, so a filter on
    # timing can keep buys whose book price no live look could get. ret_look: the same exit, bought at the look's
    # own fill (the curve 2 s after look_ts; first order in the costs). A filter must hold up on both.
    lp = _look_prices(ds)
    if lp is not None and "ret" in df:
        df = df.merge(lp, on=["mint", "day"], how="left")
        df["ret_look"] = ((1 + df["ret"] / 100) * df["entry_px"] / df["look_px"] - 1) * 100
    df["standard"] = (df["k60"] - 1).abs() <= hb.STANDARD_K_TOL
    return pd.DataFrame(df).sort_values("t60").reset_index(drop=True)


def _look_prices(ds: list[str]):
    import pandas as pd

    parts = [pd.read_parquet(DATA / n) for n in ("look_prices_discovery.parquet", "look_prices_holdout.parquet")
             if (DATA / n).exists() and ("holdout" not in n or unlocked())]
    if not parts:
        return None
    lp = pd.concat(parts)
    return lp[lp["day"].isin(ds)].drop_duplicates(["mint", "day"])


def build_look_prices(which: str = "discovery") -> int:
    """The curve price 2 s after the bot's look for every buy with an outcome (what coins()'s ret_look reads).
    which='all' needs QLAB_FINAL_EXAM=1 (the lead session, at the exam)."""
    import pandas as pd

    ds = days("discovery") if which == "discovery" else days("all")
    rows = []
    c = con()
    for d in ds:
        b = _coins([d])
        b = b[b["entry_ts"].notna() & pd.to_numeric(b["look_ts"], errors="coerce").notna()]
        if b.empty:
            continue
        tr = curve(d, list(b["mint"]), c=c)
        by = {m: g for m, g in tr.groupby("mint")}
        for r in b.itertuples():
            t = by.get(r.mint)
            g = None if r.g != r.g else r.g
            px = fill_curve(t["ts"].to_numpy(float), t["px"].to_numpy(float), float(r.look_ts), g) \
                if t is not None else None
            rows.append({"mint": r.mint, "day": r.day, "look_px": px})
    df = pd.DataFrame(rows)
    for split, name in (("discovery", "look_prices_discovery.parquet"), ("holdout", "look_prices_holdout.parquet")):
        part = df[[split_of(x) == split for x in df["day"]]] if len(df) else df
        if split == "holdout" and which == "discovery":
            continue
        part.to_parquet(DATA / (name + ".tmp"), index=False)
        os.replace(DATA / (name + ".tmp"), DATA / name)
    return len(df)


def _outcomes(ds: list[str]):
    import pandas as pd

    parts = []
    for name in ("outcomes_discovery.parquet", "outcomes_holdout.parquet"):
        p = DATA / name
        if not p.exists() or ("holdout" in name and not unlocked()):
            continue
        parts.append(pd.read_parquet(p))
    if not parts:
        return None
    o = pd.concat(parts)
    return o[o["day"].isin(ds)].drop(columns=["day"]).drop_duplicates("mint")


# ------------------------------------------------------------------ outcomes (the lead session builds these once)


def build_outcomes(out_dir: Path | None = None, which: str = "all") -> dict:
    """The rule as it runs today, through the paper system's own ShadowBook (history_backtest's replay), as one row a
    traded coin: what `coins()` joins. Discovery and holdout go to separate files. which='all' reads every day and
    needs QLAB_FINAL_EXAM=1 (the lead session only); which='discovery' replays the discovery days alone (the replay
    goes forward a day at a time, so their rows are the same as in the full replay) and writes only their file."""
    import asyncio
    import tempfile

    import pandas as pd

    from memebot.strategy.certify import eligible, final_result

    if which == "all" and not unlocked():
        raise HoldoutLocked("build_outcomes reads every day: the lead session only")
    out_dir = out_dir or DATA
    ds = all_days() if which == "all" else days("discovery")
    paths = [DATA / "days" / f"day_{d}.json.gz" for d in ds]
    with tempfile.TemporaryDirectory() as tmp:
        book, store = asyncio.run(hb.replay_paths(paths, str(Path(tmp) / "j.db")))
        trades = book.all_trades()
        elig = {id(t) for t in eligible(book, trades)}
        real, c0 = book.realistic_costs, book.costs
        rows = []
        for t in trades:
            if t.no_entry or not t.closed or t.decision == hb.NO_POOL:
                continue
            grad = t.graduated_at is not None
            res = final_result(book, t)
            rows.append({"mint": t.mint, "day": hb.day_of(t.ts), "bought": t.decision == "bought",
                         "decision": t.decision, "eligible": id(t) in elig,
                         "ret": real.renet(c0, res, grad), "ret_fixed": real.renet(c0, t.ret_pct, grad),
                         "reason": t.policy_reason or t.tick_reason or t.reason, "entry_ts": t.entry_ts or t.ts,
                         "entry_px": t.entry_price or t.price_sol, "exit_ts": t.exit_ts, "grad": grad})
        costs = {k: getattr(real, k) for k in ("buy_pct", "sell_amm_pct", "sell_curve_pct", "fixed_pct",
                                               "extra_sell_pct")}
        store.conn.close()
    df = pd.DataFrame(rows).drop_duplicates("mint", keep="first")
    held = df["day"].map(split_of) == "holdout"     # the fresh days too (FRESH_FROM)
    disc, hold = df[~held], df[held]
    (out_dir / "costs.json").write_text(json.dumps(costs, indent=1))
    # written whole (the agents start when the discovery file appears)
    for frame, name in ((hold, "outcomes_holdout.parquet"), (disc, "outcomes_discovery.parquet")):
        if name == "outcomes_holdout.parquet" and which != "all":
            continue
        frame.to_parquet(out_dir / (name + ".tmp"), index=False)
        os.replace(out_dir / (name + ".tmp"), out_dir / name)
    return {"discovery": len(disc), "holdout": len(hold), "costs": costs}


# ------------------------------------------------------------------ costs and fills


def costs() -> dict:
    """The audited costs at the bot's size, in % (from the paper system's SideCosts.realistic): buy_pct (a curve
    buy), sell_amm_pct (a pool sale), sell_curve_pct (a curve sale), fixed_pct (network fees and the account's close,
    both trades), extra_sell_pct (one more sale's network fee: a split exit)."""
    p = DATA / "costs.json"
    if p.exists():
        return json.loads(p.read_text())
    from memebot.config import Config
    from memebot.strategy.boost import CostModel, SideCosts

    cfg = Config()
    return SideCosts.realistic(CostModel(cfg.execution), SIZE_SOL).__dict__


def net(entry_px: float, exit_px: float, venue: str = "amm", extra_sells: int = 0, cost: dict | None = None) -> float:
    """A trade's net return in % at the audited costs. venue: 'amm' (sold in the pool after graduation) or 'curve'
    (sold on the curve before it). A split exit: average the legs' exit prices by size and add extra_sells."""
    c = cost or costs()
    sell = c["sell_amm_pct"] if venue == "amm" else c["sell_curve_pct"]
    gross = exit_px / entry_px
    return (gross * (1 - c["buy_pct"] / 100) * (1 - sell / 100) - c["fixed_pct"] / 100
            - extra_sells * c["extra_sell_pct"] / 100 - 1) * 100


def price_at(ts_sorted, px, t: float):
    """The last price at or before t (numpy arrays of one coin's trades in order), or None before the first."""
    import numpy as np

    i = int(np.searchsorted(ts_sorted, t, side="right")) - 1
    return None if i < 0 else float(px[i])


def check_entry(coin, entry_ts: float) -> None:
    """Refuses an entry the bot couldn't have made: before the scanner first sees the coin at 60%+ (the data holds
    only coins that crossed 60%: anything earlier picks winners with hindsight), or at/after its graduation (on the
    curve). `coin`: a coins() row."""
    seen = coin["seen_ts"]
    if seen is None or (isinstance(seen, float) and math.isnan(seen)) or entry_ts < seen:
        raise ValueError(f"{coin['mint']}: an entry at {entry_ts} is before the scanner first sees it ({seen})")


def fill_curve(ts_sorted, px, decision_ts: float, g: float | None):
    """The curve price a decision at decision_ts gets (LATENCY_S later), or None if the curve completed first."""
    t = decision_ts + LATENCY_S
    if g is not None and not (isinstance(g, float) and math.isnan(g)) and t >= g:
        return None
    return price_at(ts_sorted, px, t)


def pool_px_at(pool_ts, pool_px, g: float, t: float):
    """The pool price at t (LATENCY_S already added by the caller's decision time), from graduation to 15 min after
    it. Raises past the data: a sale later than g + 900 s can't be priced here."""
    if t > g + POOL_AFTER_S:
        raise ValueError(f"a pool sale at g+{t - g:.0f} s: the data holds the pool to g+{POOL_AFTER_S:.0f} s only")
    return price_at(pool_ts, pool_px, t)


# ------------------------------------------------------------------ the one score


def evaluate(rows: list[dict], boot: int = 2000, seed: int = 7) -> dict:
    """rows: one a trade, with 'day' and 'ret' (net %, one stake each). Mean and median a trade, the mean without
    the top 1%, weeks up, and a 90% interval for the mean by resampling whole days (a day's trades move together)."""
    if not rows:
        return {"n": 0}
    rets = [r["ret"] for r in rows]
    s = sorted(rets)
    trim = s[:max(1, len(s) - len(s) // 100)]
    by_day: dict[str, list[float]] = {}
    for r in rows:
        by_day.setdefault(r["day"], []).append(r["ret"])
    weeks: dict[str, list[float]] = {}
    for r in rows:
        weeks.setdefault(week_of(r["day"]), []).append(r["ret"])
    rng = random.Random(seed)
    keys = sorted(by_day)
    means = []
    for _ in range(boot):
        pick = [by_day[keys[rng.randrange(len(keys))]] for _ in keys]
        flat = [x for d in pick for x in d]
        means.append(sum(flat) / len(flat))
    means.sort()
    return {"n": len(rets), "days": len(keys), "mean": statistics.mean(rets), "median": statistics.median(rets),
            "mean_wo_top1pct": statistics.mean(trim), "sum_stakes": sum(rets) / 100,
            "weeks_up": sum(statistics.mean(v) > 0 for v in weeks.values()), "weeks": len(weeks),
            "lo90": means[int(0.05 * boot)], "hi90": means[int(0.95 * boot)],
            "p_mean_le_0": sum(m <= 0 for m in means) / boot,
            "week_means": {w: round(statistics.mean(v), 2) for w, v in sorted(weeks.items())}}


def report(name: str, rows: list[dict], tried: int = 1) -> str:
    """One line for RESULTS.md. `tried`: how many variants this agent tried to get here (all of them, honestly): the
    interval is only worth something against that many tries (a 1-in-20 fluke shows up once in 20 tries)."""
    e = evaluate(rows)
    if not e["n"]:
        return f"{name}: no trades"
    pass_p = 0.05 / max(1, tried)
    verdict = "CANDIDATE" if e["p_mean_le_0"] < pass_p and e["mean_wo_top1pct"] > 0 else "not yet"
    return (f"{name}: {e['n']} trades on {e['days']} days, mean {e['mean']:+.2f}% (90% {e['lo90']:+.2f} to "
            f"{e['hi90']:+.2f}), median {e['median']:+.2f}%, without the top 1% {e['mean_wo_top1pct']:+.2f}%, "
            f"weeks up {e['weeks_up']}/{e['weeks']}, {e['sum_stakes']:+.1f} stakes; P(mean<=0) "
            f"{e['p_mean_le_0']:.3f} vs {pass_p:.4f} for {tried} tries -> {verdict}")


def baseline(split: str = "discovery") -> list[dict]:
    """The rule as it runs today, as rows for evaluate(): the certification's buys (eligible) and their results."""
    df = coins(split)
    if "eligible" not in df:
        return []
    b = df[df["eligible"]]
    return [{"day": d, "ret": r, "mint": m} for d, r, m in zip(b["day"], b["ret"], b["mint"])]
