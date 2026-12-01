"""Parse the listed Polymarket markets into the study frame (PLAN.md section 3), from titles, rules text and dates only.

    python -I frame.py --poly <poly_list folder> --out frame.csv [--hand 25]

For each market: the threshold K (from the question), the resolution time T (noon New York time on the date in the
question, as the rules text says), the venue's price source (Binance BTC/USDT or Chainlink BTC/USD), the two token
ids (YES/Up first), the fee schedule, and the decision times (daily: T - 23 h; weekly: T - 6 days, "above" only).
Writes frame.csv and prints the split date by the plan's rule. --hand prints a random sample for the hand check.
"""
import argparse
import csv
import json
import os
import random
import re
import sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import SEED, iso, ts  # noqa: E402

NY = ZoneInfo("America/New_York")
UTC = ZoneInfo("UTC")
MONTHS = {m: i + 1 for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                          "september", "october", "november", "december"])}
K_RE = re.compile(r"above \$([\d,]+(?:\.\d+)?)\s*([kK])?\b")
D_RE = re.compile(r"\bon (" + "|".join(MONTHS) + r") (\d{1,2})\b", re.I)


def noon_et(question, ref_t):
    """Noon New York time on the date named in the question; the year is the one that puts it nearest ref_t."""
    m = D_RE.search(question or "")
    if not m:
        return None
    mon, day = MONTHS[m.group(1).lower()], int(m.group(2))
    ref = datetime.fromtimestamp(ref_t, UTC)
    best = None
    for y in (ref.year - 1, ref.year, ref.year + 1):
        try:
            t = datetime(y, mon, day, 12, tzinfo=NY).astimezone(UTC).timestamp()
        except ValueError:
            continue
        if best is None or abs(t - ref_t) < abs(best - ref_t):
            best = t
    return best


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--poly", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--hand", type=int, default=0)
    a = ap.parse_args()
    rows = [json.loads(x) for x in open(os.path.join(a.poly, "markets.jsonl"))]
    out, skipped = [], {}
    for r in rows:
        ref = ts(r.get("endDate")) or ts(r.get("startDate"))
        T = noon_et(r["question"], ref)
        desc = r.get("description") or ""
        noon_rule = bool(re.search(r"12:00|noon", desc, re.I)) and bool(re.search(r"\bET\b", desc))
        if T is None or not noon_rule:
            skipped["no noon-ET date"] = skipped.get("no noon-ET date", 0) + 1
            continue
        toks = json.loads(r["clobTokenIds"]) if isinstance(r.get("clobTokenIds"), str) else r.get("clobTokenIds")
        outs = json.loads(r["outcomes"]) if isinstance(r.get("outcomes"), str) else r.get("outcomes")
        if not toks or len(toks) != 2 or not outs or len(outs) != 2:
            skipped["no tokens"] = skipped.get("no tokens", 0) + 1
            continue
        yes_i = 0 if str(outs[0]).lower() in ("yes", "up") else 1
        if str(outs[yes_i]).lower() not in ("yes", "up"):
            skipped["outcome names"] = skipped.get("outcome names", 0) + 1
            continue
        if r["kind"] == "above":
            m = K_RE.search(r["question"])
            if not m:
                skipped["no threshold"] = skipped.get("no threshold", 0) + 1
                continue
            K = float(m.group(1).replace(",", "")) * (1000 if m.group(2) else 1)
            if not 1000 <= K <= 1_000_000:
                skipped["threshold out of range"] = skipped.get("threshold out of range", 0) + 1
                continue
        else:
            K = ""
        src = "chainlink" if "chainlink" in desc.lower() else ("binance" if "binance" in desc.lower() else "other")
        if src == "other":
            skipped["unknown source"] = skipped.get("unknown source", 0) + 1
            continue
        fs = r.get("feeSchedule") or {}
        out.append({"id": r["id"], "kind": r["kind"], "K": K, "T": int(T), "T_utc": iso(T),
                    "start": int(T - 24 * 3600) if r["kind"] == "updown" else "",
                    "t_daily": int(T - 23 * 3600), "t_weekly": int(T - 6 * 86400) if r["kind"] == "above" else "",
                    "src": src, "condition": r["conditionId"], "tok_yes": toks[yes_i], "tok_no": toks[1 - yes_i],
                    "yes_name": outs[yes_i], "no_name": outs[1 - yes_i],
                    "fees": int(bool(r.get("feesEnabled"))), "fee_rate": fs.get("rate", ""),
                    "fee_exp": fs.get("exponent", ""), "closed_time": int(ts(r.get("closedTime")) or 0),
                    "market_start": int(ts(r.get("startDate")) or ts(r.get("createdAt")) or 0),
                    "volume": round(float(r.get("volumeNum") or 0)), "event_slug": r["event_slug"],
                    "question": r["question"]})
    out.sort(key=lambda x: (x["T"], x["kind"], x["K"] or 0))
    with open(a.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
        w.writeheader()
        w.writerows(out)
    print("frame", len(out), "skipped", skipped)
    # the split (PLAN.md section 7): the first of a month by which >= 2/3 of the frame's markets have resolved
    Ts = sorted(x["T"] for x in out)
    cut = Ts[int(len(Ts) * 2 / 3)]
    d = datetime.fromtimestamp(cut, UTC)
    first = datetime(d.year + (d.month == 12), d.month % 12 + 1, 1, tzinfo=UTC)
    print("2/3 of markets resolved by", iso(cut), "-> split date", first.date(),
          "fit", sum(1 for t in Ts if t < first.timestamp()), "test", sum(1 for t in Ts if t >= first.timestamp()))
    if a.hand:
        random.seed(SEED)
        for x in random.sample(out, a.hand):
            print(x["kind"], x["K"], x["T_utc"], x["src"], x["yes_name"], "|", x["question"], "|",
                  (datetime.fromtimestamp(x["T"], UTC) - timedelta(hours=23)).strftime("%m-%d %H:%M"))


if __name__ == "__main__":
    main()
