"""STAKEROUTE forward read (research/forward/REGISTER.md, section STAKEROUTE). Frozen on Dec 1, 2026.

The rule (round8/stakeroute test 2, unchanged): 10 SOL start in JitoSOL at 00:00 UTC on the window's first day. Every
Monday 00:00 UTC, among the big 4 LSTs (JitoSOL, mSOL, bnSOL, jupSOL), move from the holding H to the LST B with the
best trailing 90-day yield if (y_B - y_H) x 90 / 365 > c(H, B) (frozen.json: 10 bps, 13 bps out of bnSOL). Marked at
value (SOL per token) at 00:00 UTC of the window's last day. Values: JitoSOL from Jito's pool stats (TVL / supply);
the others from Kamino's oracle ratio to JitoSOL times Jito's value (the source study's build_lst.py, copied).

  python -I read.py --read interim|final          the registered reads (refuse to run before their dates)
  python -I read.py --historical START END        validation on a past window (END before 2026-12-01)
Options: --raw DIR (downloads; default <scratch>/stakeroute_<mode>), --out FILE (the JSON result).

Copied byte for byte from research/quant/round8/stakeroute/: common.py, sim.py, build_lst.py, frozen.json.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
from build_lst import CLEAN, clean, jito_series, kamino_series  # noqa: E402
from common import BIG4, KAMINO_MAIN, LSTS, Client  # noqa: E402
from sim import block_bootstrap_p, mondays, random_paths, rotate, trailing, weekly_excess  # noqa: E402

import fwcommon as fw  # noqa: E402

WINDOW = (dt.date(2026, 12, 1), dt.date(2027, 6, 1))
READS = {"interim": {"end": dt.date(2027, 3, 2), "not_before": dt.date(2027, 3, 9)},
         "final": {"end": dt.date(2027, 6, 1), "not_before": dt.date(2027, 6, 8)}}
W, X = 90, 0.0                 # test 2: 90-day trailing yield, no extra margin
LOOKBACK = W + 2               # days of values needed before the window's first decision
MIN_LEAD = 0.003               # SOL on 10 SOL (3 bps): twice the 1.4-bps gap between these values and the pools' own
RANDOM_SHARE_MAX = 0.05        # the source study's uncentred bar (share of random-pick paths at least as good)
RANDOM_SHARE_EARLY = 0.001     # an interim read may claim a pass only below this (and P_boot below 0.001)
PERSIST_MIN = 0.80             # the source's proposed bar: the 90-day leader out-earns JitoSOL in >= 80% of weeks
NEXT = 28                      # "next 4 weeks"
SEED_BOOT, SEED_RANDOM, N_RANDOM, DRAWS = 12345, 12346, 2000, 10_000   # the source study's seeds for test 2
GM_SANCTUM = "eNLm5e5KVDX2vEcCkt75PpZ2GMfXcZES3QrFshgpVzp"           # Kamino's GM-Sanctum market (INF, descriptive)
GM_INF = "HRqCpwgsHBqHWqyuaf683cvPaWJgJf6fGuTWQVv1YZaC"
KAMINO = "https://api.kamino.finance/kamino-market/{m}/reserves/{r}/metrics/history"
CUTOFF = dt.datetime(2026, 12, 1, tzinfo=dt.timezone.utc).timestamp()   # historical runs never keep data past this


def _ts(s: str) -> float:
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def fetch(raw: Path, a: dt.date, b: dt.date, historical: bool) -> None:
    """Jito's daily pool stats and Kamino's daily oracle history for [a, b] (b included), into raw/jito, raw/kamino."""
    c = Client(gap=1.1, timeout=180)
    jd = fw.newdir(raw, "jito")
    f = jd / "stake_pool_stats.json"
    if not f.exists():
        r = c.post("https://kobe.mainnet.jito.network/api/v1/stake_pool_stats", {
            "bucket_type": "Daily", "range_filter": {"start": f"{a}T00:00:00Z", "end": f"{b}T23:59:59Z"},
            "sort_by": {"field": "BlockTime", "order": "Asc"}}, timeout=180)
        r.raise_for_status()
        j = r.json()
        if historical:   # belt and braces: nothing on or after the registration day is kept
            for k in ("tvl", "supply"):
                j[k] = [x for x in j[k] if _ts(x["date"]) < CUTOFF]
        f.write_text(json.dumps(j))
    kd = fw.newdir(raw, "kamino")
    jobs = [(KAMINO_MAIN, n, v[2]) for n, v in LSTS.items() if v[2]]
    sol_gm = gm_sol_reserve(c, raw)
    if sol_gm:
        jobs += [(GM_SANCTUM, "gm_INF", GM_INF), (GM_SANCTUM, "gm_SOL", sol_gm)]
    cuts = [a]
    while cuts[-1] < b:
        cuts.append(min(b, cuts[-1] + dt.timedelta(days=300)))
    for m, name, res in jobs:
        for x, y in zip(cuts, cuts[1:]):
            g = kd / f"{name}_{x}.json"
            if g.exists():
                continue
            end = y + dt.timedelta(days=1)       # Kamino's end date is exclusive
            if historical:
                end = min(end, fw.REGISTERED)
            r = c.get(KAMINO.format(m=m, r=res), params={"env": "mainnet-beta", "start": x.isoformat(),
                                                           "end": end.isoformat(), "frequency": "day"}, timeout=180)
            if r.status_code != 200:
                print(f"kamino {name} {x}: HTTP {r.status_code}", flush=True)
                continue
            j = r.json()
            if historical:
                j["history"] = [h for h in j.get("history", []) if _ts(h["timestamp"]) < CUTOFF]
            g.write_text(json.dumps(j))


def gm_sol_reserve(c: Client, raw: Path) -> str | None:
    """The SOL reserve of Kamino's GM-Sanctum market (for INF's value, descriptive only); names only."""
    d = fw.newdir(raw, "kmarkets")
    f = d / f"{GM_SANCTUM}.json"
    if not f.exists():
        r = c.get(f"https://api.kamino.finance/kamino-market/{GM_SANCTUM}/reserves/metrics",
                  params={"env": "mainnet-beta"}, timeout=120)
        if r.status_code != 200:
            return None
        f.write_bytes(r.content)
    try:
        return next(x["reserve"] for x in json.loads(f.read_text()) if x.get("liquidityToken") == "SOL")
    except (StopIteration, ValueError, TypeError, KeyError):
        return None


def build(raw: Path, a: dt.date, b: dt.date) -> tuple[list[dt.date], dict[str, np.ndarray]]:
    """Daily SOL-per-token values at 00:00 UTC, the source study's way (build_lst.py's main, for these days)."""
    days = [a + dt.timedelta(days=k) for k in range((b - a).days + 1)]
    tday = np.array([dt.datetime(d.year, d.month, d.day, tzinfo=dt.timezone.utc).timestamp() for d in days])
    jt, jv = jito_series(raw)
    kj = kamino_series(raw, "JitoSOL")
    vals = {}
    for name, (_, _, res) in LSTS.items():
        if name == "JitoSOL":
            v = np.interp(tday, jt, jv, left=np.nan, right=np.nan)
        elif name == "INF":
            k, s = kamino_series(raw, "gm_INF"), kamino_series(raw, "gm_SOL")
            t = np.array(sorted(x for x in k if x in s and x >= CLEAN))
            if len(t) < 30:
                continue
            v = np.interp(tday, t, [k[x] / s[x] for x in t], left=np.nan, right=np.nan)
        else:
            k = kamino_series(raw, name)
            t = np.array(sorted(x for x in k if x in kj and x >= CLEAN))
            if len(t) < 30:
                continue
            rel = np.array([k[x] / kj[x] for x in t])
            v = np.interp(tday, t, rel * np.interp(t, jt, jv), left=np.nan, right=np.nan)
        vals[name], _ = clean(v)
    return days, vals


def persistence(days, vals, universe, i0, i1):
    """Each decision Monday whose next 4 weeks end by the window's end: does the 90-day leader of the big 4 earn at
    least as much as JitoSOL over the next 28 days? Returns (share, rows)."""
    rows = []
    for i in mondays(days, i0, i1):
        if i + NEXT > i1:
            continue
        ys = {n: trailing(vals[n], i, W) for n in universe}
        ok = {n: y for n, y in ys.items() if np.isfinite(y) and np.isfinite(vals[n][i + NEXT])}
        if "JitoSOL" not in ok:
            continue
        lead = max(ok, key=lambda n: (ok[n], -universe.index(n)))
        g = {n: vals[n][i + NEXT] / vals[n][i] for n in ok}
        rows.append({"monday": str(days[i]), "leader": lead, "leader_next28_pct": round((g[lead] - 1) * 100, 4),
                     "JitoSOL_next28_pct": round((g["JitoSOL"] - 1) * 100, 4), "ok": bool(g[lead] >= g["JitoSOL"])})
    share = float(np.mean([r["ok"] for r in rows])) if rows else float("nan")
    return share, rows


def evaluate(days, vals, i0, i1, cost, early=False, n_random=N_RANDOM, draws=DRAWS):
    """The rule, its bar and the descriptive table for the window days[i0] .. days[i1]."""
    universe = list(BIG4)
    bench = rotate(days, vals, universe, i0, i1, W, X, cost, sched=[])[0]
    wealth, sw = rotate(days, vals, universe, i0, i1, W, X, cost)
    r = weekly_excess(wealth, bench)
    p = block_bootstrap_p(r, draws=draws, seed=SEED_BOOT)
    finals = random_paths(days, vals, universe, i0, i1, W, cost, len(sw), n_random, SEED_RANDOM) if sw else None
    share = float((finals >= wealth[-1] - 1e-12).mean()) if sw else None
    pers, prow = persistence(days, vals, universe, i0, i1)
    extra = float(wealth[-1] - bench[-1])
    if not sw:
        verdict = "NO SWITCH: the rule stayed in JitoSOL (nothing to confirm; not a pass)"
        passes = False
    else:
        lim = RANDOM_SHARE_EARLY if early else RANDOM_SHARE_MAX
        passes = bool(extra >= MIN_LEAD and share <= lim and pers >= PERSIST_MIN and (p < 0.001 or not early))
        verdict = "PASS" if passes else "FAIL"
    yrs = (i1 - i0) / 365
    each = {}
    for n, v in vals.items():
        if np.isfinite(v[i0]) and np.isfinite(v[i1]):
            g = v[i1] / v[i0]
            each[n] = {"sol_on_10": round(10 * g, 5), "pct_a_year": round((g ** (1 / yrs) - 1) * 100, 3)}
    each = dict(sorted(each.items(), key=lambda kv: -kv[1]["sol_on_10"]))
    return {"window": [str(days[i0]), str(days[i1])], "weeks": len(r), "rule_end_sol": round(float(wealth[-1]), 5),
            "hold_JitoSOL_end_sol": round(float(bench[-1]), 5), "extra_sol_vs_JitoSOL": round(extra, 5),
            "switches": len(sw), "path": sw, "bootstrap_p": round(p, 4),
            "random_share_at_least_as_good": None if share is None else round(share, 4),
            "persistence_share": None if not np.isfinite(pers) else round(pers, 3), "persistence_weeks": len(prow),
            "persistence_rows": prow, "early_read": early, "passes": passes, "verdict": verdict,
            "which_route_earned_most": each}


def main() -> None:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--read", choices=list(READS))
    g.add_argument("--historical", nargs=2, metavar=("START", "END"))
    ap.add_argument("--raw")
    ap.add_argument("--out")
    a = ap.parse_args()
    if a.read:
        start, end = WINDOW[0], READS[a.read]["end"]
        fw.guard("forward", end, READS[a.read]["not_before"])
        mode, early = "forward", a.read == "interim"
    else:
        start, end = (dt.date.fromisoformat(x) for x in a.historical)
        fw.guard("historical", end)
        mode, early = "historical", False
    raw = Path(a.raw) if a.raw else fw.newdir(fw.SCRATCH, f"stakeroute_{mode}")
    a0, b0 = start - dt.timedelta(days=LOOKBACK), end + dt.timedelta(days=1)
    if mode == "historical":
        b0 = min(b0, fw.REGISTERED - dt.timedelta(days=1))
    fetch(raw, a0, b0, mode == "historical")
    days, vals = build(raw, a0, end)
    i0, i1 = days.index(start), days.index(end)
    missing = [n for n in BIG4 if n not in vals or not np.isfinite(vals[n][i1]) or not np.isfinite(vals[n][i0])]
    if missing:
        sys.exit(f"values missing at the window's ends for {missing}: run later (sources lag a day or two)")
    cost = json.loads((HERE / "frozen.json").read_text())["cost"]
    res = evaluate(days, vals, i0, i1, cost, early=early)
    res["mode"] = mode if mode == "historical" else a.read
    out = Path(a.out) if a.out else raw / "result.json"
    out.write_text(json.dumps(res, indent=1))
    show = {k: v for k, v in res.items() if k not in ("persistence_rows",)}
    print(json.dumps(show, indent=1))


if __name__ == "__main__":
    main()
