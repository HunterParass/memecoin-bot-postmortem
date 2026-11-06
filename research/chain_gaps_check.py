"""The on-chain coin finder's blind spots, measured (Nov 6; the owner: "write the age check script, and any other
issues"). MECHANISM ONLY: no return, exit, sale reason or graduation is read or printed.

Since Oct 30 the home PC finds BOOST's coins on-chain (pump.fun answers 403). research/source_population_check.py
found its triggers like the board's but for 23% of unknown age. Three checks, each against F (the board's triggers,
research/shadow_oct16.csv, Oct 2-16, where the edge was measured):

1. ENTRIES: where the rule's buys were decided and filled, as a share of the graduation price (buy_decided_frac,
   buy_fill_frac, kept with each buy), and which price source the decision used (buy_price_src). A later or dearer
   entry costs every buy; the same entry says the finder isn't slowing the buys.
2. HIGHS IT COULDN'T SEE: the feed knows a coin's high only from when it first saw it (curve_feed's first_frac). A
   trigger the feed first saw at 40%+ of the graduation price may have had a higher price before, unseen: the 15%
   below-peak check then passes it. The share of chain triggers like that, and how many of them read 0% below.
3. AGES (--ages N, needs the RPC: one request a page, Helius credits): for N chain triggers of unknown age, the curve's
   creation from its oldest signature (up to --pages pages of 1,000 each), against the trigger: under 2 h, 2-12 h,
   over 12 h (the board would have skipped those: strategies.boost.max_age_hours), still unknown.

  python research/chain_gaps_check.py                    # 1 and 2, from the journal in config.yaml (seconds)
  python research/chain_gaps_check.py --ages 150         # and 3 on 150 coins (~10-30 min, at most ~3,000 credits)

It shares the Helius key with the running bot (Helius free: 10 requests a second, and the bot peaks near it), so it
asks gently (--rate, 1.5 a second) and waits and asks again when refused (Nov 6: at 5 a second, most lookups were
refused while the bot ran).
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import json
import random
import sqlite3
import statistics as st
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
F_CSV = ROOT / "research" / "shadow_oct16.csv"
F_START, F_END = "2026-10-02", "2026-10-17"
BLIND_FIRST = 0.40       # the feed first saw the coin at or above this share: an earlier high may be unknown to it
OLD_S = 12 * 3600.0      # strategies.boost.max_age_hours
YOUNG_S = 2 * 3600.0
RETRY_WAITS = (3.0, 8.0, 20.0)   # seconds before asking again after a refusal (429) or no answer


def _num(x) -> float | None:
    try:
        return None if x in (None, "", "None") else float(x)
    except (TypeError, ValueError):
        return None


def _q(xs: list[float], q: float) -> float | None:
    xs = sorted(x for x in xs if x is not None)
    return xs[min(len(xs) - 1, int(q * len(xs)))] if xs else None


def entries(rows: list[dict]) -> dict:
    """rows: the rule's buys {decided, fill, src}. Medians, the 90th percentile and the price sources."""
    dec = [r["decided"] for r in rows if r["decided"] is not None]
    fill = [r["fill"] for r in rows if r["fill"] is not None]
    srcs = Counter(r["src"] or "?" for r in rows)
    return {"buys": len(rows), "decided_median": st.median(dec) if dec else None, "fill_median": st.median(fill)
            if fill else None, "fill_p90": _q(fill, 0.9), "srcs": {k: v / len(rows) for k, v in srcs.most_common(4)}
            if rows else {}}


def f_buys(path: Path = F_CSV) -> list[dict]:
    out = []
    with open(path, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if F_START <= r["time_utc"] < F_END and _num(r.get("buy_fill_frac")) is not None:
                out.append({"decided": _num(r.get("buy_decided_frac")), "fill": _num(r.get("buy_fill_frac")),
                            "src": r.get("buy_price_src") or None})
    return out


def journal(db: str, since: float) -> list[dict]:
    """The chain era's triggers, read-only: only the fields these checks need."""
    con = sqlite3.connect(Path(db).resolve().as_uri() + "?mode=ro", uri=True)
    try:
        rows = con.execute("SELECT mint, ts, data FROM shadow_trades WHERE ts >= ? ORDER BY ts", (since,)).fetchall()
    finally:
        con.close()
    out = []
    for mint, ts, data in rows:
        f = (json.loads(data).get("features") or {})
        if f.get("scan_source") != "chain":
            continue
        chain = f.get("chain") if isinstance(f.get("chain"), dict) else {}
        out.append({"mint": mint, "ts": float(ts), "age_min": _num(f.get("age_min")),
                    "below": _num(f.get("below_peak_pct")), "first_frac": _num(chain.get("first_frac")),
                    "decided": _num(f.get("buy_decided_frac")), "fill": _num(f.get("buy_fill_frac")),
                    "src": f.get("buy_price_src")})
    return out


def blind_highs(rows: list[dict]) -> dict:
    known = [r for r in rows if r["first_frac"] is not None]
    blind = [r for r in known if r["first_frac"] >= BLIND_FIRST]
    return {"triggers": len(rows), "with_first": len(known), "blind": len(blind) / len(known) if known else None,
            "blind_at_zero": sum((r["below"] or 0.0) <= 0.0 for r in blind) / len(blind) if blind else None}


async def _patient(rpc, method: str, params: list):
    """One request, asked again after RETRY_WAITS when refused: the bot shares the key and comes first."""
    for wait in RETRY_WAITS:
        try:
            return await rpc.call(method, params)
        except Exception:
            await asyncio.sleep(wait)
    return await rpc.call(method, params)


async def created(rpc, curve: str, trigger_ts: float, pages: int) -> tuple[str, float | None]:
    """("young" | "2-12h" | "old" | "unknown", the age at the trigger in hours): the curve's oldest signature within
    `pages` pages, or the first page that already reaches past 12 h before the trigger."""
    before = None
    for _ in range(pages):
        opts = {"limit": 1000, **({"before": before} if before else {})}
        sigs = await _patient(rpc, "getSignaturesForAddress", [curve, opts]) or []
        if not sigs:
            return "unknown", None
        oldest = sigs[-1].get("blockTime")
        if oldest and trigger_ts - oldest > OLD_S:
            return "old", (trigger_ts - oldest) / 3600
        if len(sigs) < 1000:
            if not oldest:
                return "unknown", None
            age = trigger_ts - oldest
            return ("young" if age < YOUNG_S else "2-12h"), age / 3600
        before = sigs[-1].get("signature")
    return "unknown", None


async def ages(rows: list[dict], n: int, pages: int, rpc) -> Counter:
    from memebot.data.pool_price import bonding_curve_address

    pool = [r for r in rows if r["age_min"] is None]
    sample = random.Random(6).sample(pool, min(n, len(pool)))
    out: Counter = Counter()
    for i, r in enumerate(sample, 1):
        try:
            kind, _ = await created(rpc, bonding_curve_address(r["mint"]), r["ts"], pages)
        except Exception as exc:   # a node that didn't answer: counted apart, never as young
            kind = "error"
            from memebot.utils.scrub import scrub  # the reason (an HTTP status, a node's message), any key removed
            print(f"   {r['mint'][:8]}: {type(exc).__name__}: {scrub(str(exc))[:120]}", file=sys.stderr)
        out[kind] += 1
        if i % 25 == 0:
            print(f"   ... {i} of {len(sample)} looked up", file=sys.stderr)
    out["of_unknown"] = len(pool)
    return out


def _fmt(x, pct=False):
    return "-" if x is None else (f"{x:.0%}" if pct else f"{x:.3f}")


def report(f: dict, c: dict, highs: dict) -> list[str]:
    lines = ["1. ENTRIES of the rule's buys (share of the graduation price; the rule buys from 85%)",
             f"{'':32}{'F (board)':>14}{'chain':>14}"]
    for label, key in [("buys with a fill", "buys"), ("decided at (median)", "decided_median"),
                       ("filled at (median)", "fill_median"), ("filled at (90th percentile)", "fill_p90")]:
        fv, cv = f.get(key), c.get(key)
        lines.append(f"{label:32}{(str(fv) if key == 'buys' else _fmt(fv)):>14}"
                     f"{(str(cv) if key == 'buys' else _fmt(cv)):>14}")
    for name, d in (("F", f), ("chain", c)):
        srcs = ", ".join(f"{k} {v:.0%}" for k, v in d["srcs"].items())
        lines.append(f"   price source at the decision, {name}: {srcs}")
    lines += ["", "2. HIGHS THE FEED COULDN'T SEE (it knows a coin's high only from when it first saw it)",
              f"   chain triggers: {highs['triggers']}, with the feed's first sight recorded: {highs['with_first']}",
              f"   first seen at {BLIND_FIRST:.0%}+ of graduation (an earlier high may be unknown): "
              f"{_fmt(highs['blind'], True)}; of those, read 0% below their high: {_fmt(highs['blind_at_zero'], True)}"]
    return lines


def main(argv: list[str] | None = None, rpc=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", help="the journal (default: config.yaml's storage.db_path)")
    ap.add_argument("--config", default=str(ROOT / "config.yaml"))
    ap.add_argument("--since", default="2026-10-31")
    ap.add_argument("--ages", type=int, default=0, help="look up this many unknown ages on-chain (0: skip)")
    ap.add_argument("--pages", type=int, default=20, help="signature pages (1,000 each) read per coin at most")
    ap.add_argument("--rate", type=float, default=1.5, help="requests a second at most (the bot shares the key)")
    a = ap.parse_args(argv)
    cfg = None
    if not a.db or (a.ages and rpc is None):
        from memebot.config import load_config
        cfg = load_config(a.config)
    db = a.db or cfg.storage.db_path
    since = datetime.strptime(a.since, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()
    rows = journal(db, since)
    buys = [r for r in rows if r["fill"] is not None]
    print(f"On-chain coin finder's blind spots: chain triggers since {a.since} against F (the board, Oct 2-16). "
          "Mechanism only: no result is read.\n")
    print("\n".join(report(entries(f_buys()), entries(buys), blind_highs(rows))))
    if a.ages:
        if rpc is None:
            from memebot.data.solana_rpc import SolanaRpc
            rpc = SolanaRpc(cfg.api.rpc_url, rate_per_s=a.rate)   # the URL holds the key: never printed
        print(f"\n3. AGES of {a.ages} chain triggers of unknown age, from each curve's oldest signature "
              f"(up to {a.pages} pages)")
        got = asyncio.run(ages(rows, a.ages, a.pages, rpc))
        n = sum(v for k, v in got.items() if k != "of_unknown")
        print(f"   unknown-age triggers since {a.since}: {got['of_unknown']}; looked up: {n}")
        for kind, label in [("young", "under 2 h old (fine)"), ("2-12h", "2-12 h old (the board allowed these)"),
                            ("old", "OVER 12 h old (the board would have skipped these)"),
                            ("unknown", f"still unknown after {a.pages} pages"), ("error", "the node didn't answer")]:
            print(f"   {label:52} {got.get(kind, 0):4}  ({got.get(kind, 0) / n:.0%})" if n else f"   {label}: 0")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
