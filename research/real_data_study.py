"""Hold the bot's rules up to real historical outcomes.

Datasets (download them yourself; they are not included in this repo):
  - MELT (git-disl/MELT, CC BY-NC 4.0): 41,470 pump.fun tokens that graduated between
    2024-12-09 and 2025-02-28, with the lowest price in the first 20 minutes after graduation
    (vs the graduation price), a later return, a manipulation flag, and token metadata.
      git clone --depth 1 https://github.com/git-disl/MELT
  - Solana memecoin calls (Smurfetc/solana-memecoin-calls-dataset, CC0): 8,023 public
    bonding-curve calls from 2026-06-30 to 2026-09-23 with the entry market cap and the
    highest multiple reached afterwards.
      git clone --depth 1 https://github.com/Smurfetc/solana-memecoin-calls-dataset

Usage:
  python research/real_data_study.py --melt path/to/MELT --calls path/to/calls.jsonl

Neither dataset has minute-by-minute prices, so this is not a full replay: it tests the
bot's filters, timing assumptions and take-profit ideas against what really happened.
The full replay runs on your own machine with `memebot fetch-history` + `memebot backtest --compare`.
"""

from __future__ import annotations

import argparse
import csv
import json
import statistics
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from memebot.analysis.narrative import keywords
from memebot.analysis.scoring import twitter_link_kind

CAP = 10.0  # cap returns at +1000% for averages: a few rows in MELT are data glitches (38,000,000x)


def pct(x: float) -> str:
    return f"{x * 100:+.1f}%"


def share(xs, cond) -> float:
    xs = list(xs)
    return sum(1 for x in xs if cond(x)) / len(xs) if xs else float("nan")


def summarize(rets: list[float]) -> dict:
    if not rets:
        return {"n": 0}
    capped = [min(r, CAP) for r in rets]
    return {
        "n": len(rets),
        "median": statistics.median(rets),
        "mean_capped": statistics.mean(capped),
        "win": share(rets, lambda r: r > 0),
        "double": share(rets, lambda r: r >= 1.0),
    }


def row(name: str, s: dict) -> str:
    if not s.get("n"):
        return f"| {name} | 0 | | | | |"
    return (f"| {name} | {s['n']:,} | {pct(s['median'])} | {pct(s['mean_capped'])} | "
            f"{s['win']:.1%} | {s['double']:.1%} |")


HEADER = "| group | tokens | median return | average (capped) | ended up | doubled |\n|---|---|---|---|---|---|"


# ----------------------------------------------------------------------------- MELT
def load_melt(root: Path) -> list[dict]:
    labels = {r["mint_address"]: r for r in csv.DictReader(open(root / "data/label/label.csv"))}
    ts = {}
    for line in open(root / "data/memecoin/memecoin_list.jsonl"):
        d = json.loads(line)
        ts[d["token_address"]] = int(d["timestamp"])
    meta = {}
    for line in open(root / "data/memecoin/metadata.jsonl"):
        d = json.loads(line)
        meta[d["address"]] = d
    out = []
    for mint, r in labels.items():
        m = meta.get(mint)
        out.append({
            "mint": mint, "ts": ts.get(mint), "min": float(r["min_ratio"]), "ret": float(r["return_ratio"]),
            "manipulated": r["manipulated"], "label": r["label"], "meta": m,
        })
    return out


def melt_report(tokens: list[dict]) -> list[str]:
    L: list[str] = []
    rets = [t["ret"] for t in tokens]
    mins = [t["min"] for t in tokens]
    L.append(f"### A. Buying the moment a token graduates ({len(tokens):,} real graduations, Dec 2024 – Feb 2025)\n")
    s = summarize(rets)
    L.append(f"- Median return from the graduation price: **{pct(s['median'])}**; {s['win']:.0%} ended above it; "
             f"{s['double']:.1%} doubled or better.")
    L.append(f"- Median lowest price in the first 20 minutes: **{pct(statistics.median(mins) - 1)}** vs the graduation price.")
    for stop in (0.15, 0.22, 0.30, 0.50):
        L.append(f"  - fell {stop:.0%}+ within 20 minutes (a {stop:.0%} stop-loss would have fired): "
                 f"**{share(mins, lambda m: m <= 1 - stop):.0%}**")
    L.append("")
    L.append("**Tokens that held up early vs those that didn't** (return from the graduation price):\n")
    L.append(HEADER)
    L.append(row("never fell 22% in the first 20 min", summarize([t["ret"] for t in tokens if t["min"] > 0.78])))
    L.append(row("fell 22-60%", summarize([t["ret"] for t in tokens if 0.4 < t["min"] <= 0.78])))
    L.append(row("fell more than 60%", summarize([t["ret"] for t in tokens if t["min"] <= 0.4])))
    L.append("")

    with_meta = [t for t in tokens if t["meta"]]
    L.append(f"### B. The bot's social-link rules ({len(with_meta):,} graduations with metadata)\n")
    L.append(HEADER)
    groups = defaultdict(list)
    for t in with_meta:
        m = t["meta"]
        kind = twitter_link_kind(m.get("twitter")) or "no X link"
        groups[f"X link: {kind}"].append(t["ret"])
        groups["has Telegram" if m.get("telegram") else "no Telegram"].append(t["ret"])
        groups["has website" if m.get("website") else "no website"].append(t["ret"])
        n = sum(1 for k in ("twitter", "telegram", "website") if m.get(k))
        groups[f"{n} social links"].append(t["ret"])
        groups["has description" if (m.get("description") or "").strip() else "no description"].append(t["ret"])
    for k in sorted(groups):
        L.append(row(k, summarize(groups[k])))
    L.append("")

    L.append("### C. Narratives: graduations that shared a name keyword within the same hour\n")
    by_kw: dict[str, list[tuple[int, str]]] = defaultdict(list)
    info = {t["mint"]: t for t in tokens}
    for t in with_meta:
        if t["ts"] is None:
            continue
        for k in keywords(t["meta"].get("name"), t["meta"].get("symbol")):
            by_kw[k].append((t["ts"], t["mint"]))
    wave: dict[str, int] = {}
    for k, items in by_kw.items():
        items.sort()
        for i, (ts, mint) in enumerate(items):
            same = [x for x in items if abs(x[0] - ts) <= 3600]
            if len(same) >= 3:
                rank = sum(1 for x in same if x[0] < ts) + 1
                wave[mint] = min(wave.get(mint, 99), rank)
    L.append(HEADER)
    L.append(row("first in a narrative wave", summarize([info[m]["ret"] for m, r in wave.items() if r == 1])))
    L.append(row("later in a wave", summarize([info[m]["ret"] for m, r in wave.items() if r > 1])))
    L.append(row("not part of a wave", summarize([t["ret"] for t in with_meta if t["mint"] not in wave])))
    L.append("")

    L.append("### D. Time of day (graduation time, UTC)\n")
    L.append(HEADER)
    buckets = [(0, 6), (6, 10), (10, 14), (14, 18), (18, 24)]
    for lo, hi in buckets:
        grp = [t["ret"] for t in tokens if t["ts"] is not None
               and lo <= datetime.fromtimestamp(t["ts"], tz=timezone.utc).hour < hi]
        L.append(row(f"{lo:02d}:00–{hi:02d}:00", summarize(grp)))
    L.append("")

    L.append("### E. MELT's manipulation flag (their detector + manual review)\n")
    L.append(HEADER)
    for flag in ("yes", "no", "unknown"):
        L.append(row(f"manipulated: {flag}", summarize([t["ret"] for t in tokens if t["manipulated"] == flag])))
    L.append("")
    return L


# ---------------------------------------------------------------------------- calls
ROUND_WALLS = sorted(step * 10**k for k in range(4, 9) for step in (1.0, 2.0, 2.5, 5.0))


def calls_report(calls: list[dict]) -> list[str]:
    L: list[str] = []
    n = len(calls)
    L.append(f"### F. Take-profit levels on {n:,} real bonding-curve calls (Jun – Sep 2026)\n")
    L.append("Share of calls whose price reached each multiple at some point afterwards "
             "(an upper bound: a stop-loss may have fired first):\n")
    for m in (1.5, 2, 3, 4, 5, 10):
        L.append(f"- reached {m:g}x: **{share(calls, lambda c: c['peak'] >= m):.1%}**")
    L.append(f"- median peak: {statistics.median(c['peak'] for c in calls):.2f}x")
    L.append("")

    L.append("### G. Do tops cluster just under round market caps? (the \"sell before the crowd's wall\" idea)\n")
    below = above = 0
    for c in calls:
        peak_mc = c["mc"] * c["peak"]
        for w in ROUND_WALLS:
            if w * 0.92 <= peak_mc < w:
                below += 1
            elif w <= peak_mc < w * 1.08:
                above += 1
    ratio = below / above if above else float("inf")
    L.append(f"- tops in the 8% just **below** a round market cap: {below:,}; in the 8% just **above**: {above:,} "
             f"(ratio {ratio:.2f}). With no wall effect the ratio would be about 1.0-1.1.")
    L.append("")

    L.append("### H. Calls by time of day (UTC)\n")
    L.append("| hours | calls | reached 2x | reached 5x |\n|---|---|---|---|")
    for lo, hi in [(0, 6), (6, 10), (10, 14), (14, 18), (18, 24)]:
        grp = [c for c in calls if lo <= datetime.fromtimestamp(c["t"], tz=timezone.utc).hour < hi]
        L.append(f"| {lo:02d}:00–{hi:02d}:00 | {len(grp):,} | {share(grp, lambda c: c['peak'] >= 2):.1%} | "
                 f"{share(grp, lambda c: c['peak'] >= 5):.1%} |")
    L.append("")
    return L


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--melt", type=Path, required=True)
    p.add_argument("--calls", type=Path, required=True)
    p.add_argument("--out", type=Path, default=None)
    a = p.parse_args()
    lines = ["## Results\n"]
    lines += melt_report(load_melt(a.melt))
    lines += calls_report([json.loads(x) for x in open(a.calls)])
    text = "\n".join(lines)
    if a.out:
        a.out.write_text(text)
    print(text)


if __name__ == "__main__":
    main()
