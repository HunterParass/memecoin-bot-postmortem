"""Build pairs.csv from the hand-checked matches, and the download jobs from pairs.csv (PLAN.md sections 4-5).

    python -I freeze.py pairs --kalshi <kalshi_list> --poly <poly_list> --match <scratch>/match
        reads <match>/sports_pairs.csv and this folder's decisions_text.csv (the hand check of the text
        candidates); adds the dates, fee fields and windows from the metadata (no price, no outcome); applies the
        sample caps; writes pairs.csv here.
    python -I freeze.py jobs --out <scratch>/jobs.jsonl
"""
import argparse
import csv
import json
import os
import random
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import DAY, FIT_END, HOUR, SEED, TEST_END, ts  # noqa: E402
from match import load_kalshi, load_poly  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
FIELDS = ["pair", "family", "category", "flags", "note", "k_ticker", "k_series", "k_event", "k_source", "k_open",
          "k_sched_end", "k_paid", "p_id", "p_token", "p_other_token", "p_side", "p_start", "p_sched_end", "p_paid",
          "game_start", "w0", "w1", "p_volume", "p_fees_enabled", "p_fee_schedule", "p_fee_type", "p_tags",
          "k_label", "p_label"]


# Read for every league (Nov 30): the same winner, regulation-time rule for soccer (90 minutes plus stoppage) and
# overtime counted elsewhere on both, but a cancelled or long-postponed game settles at a "fair price" on Kalshi and
# at 50-50 (soccer: "No") on Polymarket, so every sports pair carries the `rule` flag.
SPORT_NOTE = "cancelled/long-postponed game: Kalshi fair price vs Polymarket 50-50 (soccer: No)"


def build(km, pm, p_side, family, category, flags, note, sports):
    k_open = ts(km.get("open_time"))
    k_close = ts(km.get("close_time"))
    k_sched = ts(km.get("expected_expiration_time")) or k_close
    k_paid = ts(km.get("settlement_ts")) or k_close
    p_start = ts(pm.get("startDate")) or ts(pm.get("createdAt"))
    p_closed = ts(pm.get("closedTime"))
    game = ts(pm.get("gameStartTime")) if sports else None
    if sports and game is None:
        game = k_sched - 5 * HOUR
    p_sched = (game + 4 * HOUR) if sports else ts(pm.get("endDate"))
    if None in (k_open, k_close, k_sched, k_paid, p_start, p_closed, p_sched):
        return None
    if sports:
        w1 = game - HOUR
    else:
        w1 = min(k_sched, p_sched, k_close, p_closed) - HOUR
    w0 = max(k_open, p_start, w1 - 30 * DAY)
    if w1 - w0 < 2 * HOUR:
        return None
    return {"family": family, "category": category, "flags": flags, "note": note, "k_ticker": km["ticker"],
            "k_series": km["series"], "k_event": km["event_ticker"], "k_source": km["source"], "k_open": k_open,
            "k_sched_end": k_sched, "k_paid": k_paid, "p_id": pm["id"], "p_token": pm["_tokens"][p_side],
            "p_other_token": pm["_tokens"][1 - p_side], "p_side": p_side, "p_start": p_start,
            "p_sched_end": p_sched, "p_paid": p_closed, "game_start": game or "", "w0": int(w0), "w1": int(w1),
            "p_volume": pm.get("volumeNum") or 0, "p_fees_enabled": bool(pm.get("feesEnabled")),
            "p_fee_schedule": json.dumps(pm.get("feeSchedule")), "p_fee_type": pm.get("feeType") or "",
            "p_tags": json.dumps(pm.get("tags") or []),
            "k_label": f"{km.get('title')} | {km.get('yes_sub_title')}"[:160],
            "p_label": f"{pm['question']} -> {pm['_outcomes'][p_side]}"[:160]}


def period(r):
    t = max(float(r["k_paid"]), float(r["p_paid"]))
    return "fit" if t < FIT_END else ("test" if t < TEST_END else None)


def pairs(a):
    K = {m["ticker"]: m for m in load_kalshi(a.kalshi)}
    need = {r["p_id"] for r in csv.DictReader(open(os.path.join(a.match, "sports_pairs.csv")))}
    dpath = os.path.join(HERE, "decisions_text.csv")
    decisions = list(csv.DictReader(open(dpath))) if os.path.exists(dpath) else []
    need |= {r["p_id"] for r in decisions}
    P = {p["id"]: p for p in load_poly(a.poly, desc=False, ids=need)}
    out, dropped = [], defaultdict(int)
    for r in csv.DictReader(open(os.path.join(a.match, "sports_pairs.csv"))):
        km, pm = K.get(r["k_ticker"]), P.get(r["p_id"])
        b = build(km, pm, int(r["p_side"]), r["family"], "sports", "rule", SPORT_NOTE, True)
        if b is None:
            dropped["sports: missing dates or no window"] += 1
            continue
        out.append(b)
    for r in decisions:
        if r["accept"] != "y":
            continue
        km, pm = K.get(r["k_ticker"]), P.get(r["p_id"])
        b = build(km, pm, int(r["p_side"]), r["family"], r["category"], r["flags"], r["note"], False)
        if b is None:
            dropped["text: missing dates or no window"] += 1
            continue
        out.append(b)
    for b in out:
        b["_period"] = period(b)
    out = [b for b in out if b["_period"]]
    rng = random.Random(SEED)
    sports_rows = [b for b in out if b["category"] == "sports" and b["family"].startswith("game:")]
    other = [b for b in out if not (b["category"] == "sports" and b["family"].startswith("game:"))]
    groups = defaultdict(list)
    for b in sorted(sports_rows, key=lambda x: x["k_ticker"]):
        groups[(b["family"], b["_period"])].append(b)
    keep = []
    for k in sorted(groups):
        g = groups[k]
        rng.shuffle(g)
        keep += g[:a.per_league]
    # the hand check of the sampled sports pairs (sports_check.csv): rejected pairs are dropped, not replaced
    cpath = os.path.join(HERE, "sports_check.csv")
    checks = {(r["k_ticker"], r["p_id"]): r for r in csv.DictReader(open(cpath))} if os.path.exists(cpath) else {}
    with open(os.path.join(a.match, "sports_sample.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["k_ticker", "p_id", "family", "period"])
        for b in keep:
            w.writerow([b["k_ticker"], b["p_id"], b["family"], b["_period"]])
    n0 = len(keep)
    keep = [b for b in keep if checks.get((b["k_ticker"], b["p_id"]), {}).get("check") != "reject"]
    dropped["sports rejected by hand"] = n0 - len(keep)
    for b in keep:
        c = checks.get((b["k_ticker"], b["p_id"]))
        if c and c.get("flags"):
            b["flags"], b["note"] = c["flags"], c.get("note", "")
    other.sort(key=lambda x: x["k_ticker"])
    final = sorted(keep + other, key=lambda x: (x["category"], x["family"], x["k_ticker"]))
    for i, b in enumerate(final):
        b["pair"] = f"x{i:04d}"
    with open(os.path.join(HERE, "pairs.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(final)
    print("pairs", len(final), "sports", len(keep), "of", len(sports_rows), "other", len(other), dict(dropped))


CATEGORY = {"Sports": "sports", "Elections": "politics", "Politics": "politics", "World": "politics",
            "Economics": "economics", "Financials": "economics", "Commodities": "economics", "Companies": "economics",
            "Entertainment": "culture", "Social": "culture", "Mentions": "mentions", "Climate and Weather": "weather",
            "Science and Technology": "tech", "Crypto": "crypto", "Health": "other", "Transportation": "other"}
CAPS = {"weather": 150, "mention": 150, "other": 600}
DEFAULT_FLAGS = {"weather": ("src", "Kalshi: the NWS daily climate report for its station; Polymarket: Weather "
                             "Underground at an airport station")}


def sample_text(a):
    """Draw the non-sports price sample from the shortlist (PLAN.md amendment of Nov 30 ~19:40) and write
    decisions_text.csv with defaults, for the hand check to edit (accept, p_side, flags, note)."""
    rows = list(csv.DictReader(open(os.path.join(a.match, "shortlist.csv"))))
    rng = random.Random(SEED)
    out = []
    for g in ("weather", "mention", "other"):
        grp = sorted([r for r in rows if r["family_group"] == g], key=lambda r: (r["k_ticker"], r["p_id"]))
        rng.shuffle(grp)
        out += grp[:CAPS[g]]
    with open(os.path.join(HERE, "decisions_text.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["k_ticker", "p_id", "accept", "p_side", "category", "family", "flags", "note", "k_label",
                    "p_label"])
        hand = json.load(open(os.path.join(HERE, "hand_decisions.json")))
        unread = 0
        for r in sorted(out, key=lambda r: (r["family_group"], r["k_ticker"])):
            cat = "weather" if r["family_group"] == "weather" else (
                "mentions" if r["family_group"] == "mention" else CATEGORY.get(r["k_cat"], "other"))
            fl, note = DEFAULT_FLAGS.get(r["family_group"], ("", ""))
            h = hand.get(r["k_ticker"] + "|" + r["p_id"])
            acc, side = "?", 0                     # "?" = not yet read by hand
            if h:
                acc, side = h.get("accept", "?"), h.get("p_side", 0)
                fl, note = h.get("flags", fl), h.get("note", note)
            unread += acc == "?"
            w.writerow([r["k_ticker"], r["p_id"], acc, side, cat, r["family_group"] + ":" + r["k_series"], fl, note,
                        f"{r['k_title']} | {r['k_yes']} | {r['k_end']}"[:200],
                        f"{r['p_question']} | {r['p_outcomes']} | {r['p_end']}"[:200]])
    print("sampled", len(out), "not yet read by hand", unread)


def live(a):
    """pairs_live.csv for the snapshot: every open sports pair (all hand-checked) and the accepted open text pairs
    (hand_decisions_live.json); metadata only."""
    K = {m["ticker"]: m for m in load_kalshi(a.kalshi)}
    dec = json.load(open(os.path.join(HERE, "hand_decisions_live.json")))
    rows = []
    for r in csv.DictReader(open(os.path.join(a.match, "sports_pairs.csv"))):
        rows.append((r["k_ticker"], r["p_id"], 0, "sports", "rule", SPORT_NOTE, r["family"]))
    for r in csv.DictReader(open(os.path.join(a.match, "shortlist.csv"))):
        d = dec.get(r["k_ticker"] + "|" + r["p_id"], {})
        if d.get("accept") != "y":
            continue
        cat = CATEGORY.get(r["k_cat"], "other")
        rows.append((r["k_ticker"], r["p_id"], int(d.get("p_side", 0)), cat, d.get("flags", ""), d.get("note", ""),
                     r["family_group"] + ":" + r["k_series"]))
    P = {p["id"]: p for p in load_poly(a.poly, desc=False, ids={x[1] for x in rows})}
    out = []
    for i, (kt, pid, side, cat, fl, note, fam) in enumerate(sorted(rows)):
        km, pm = K[kt], P[pid]
        out.append({"pair": f"L{i:03d}", "family": fam, "category": cat, "flags": fl, "note": note, "k_ticker": kt,
                    "k_series": km["series"], "k_fee_mult": km.get("fee_multiplier") or 1, "p_id": pid,
                    "p_token": pm["_tokens"][side], "p_other_token": pm["_tokens"][1 - side], "p_side": side,
                    "p_volume": pm.get("volumeNum") or 0, "p_fees_enabled": bool(pm.get("feesEnabled")),
                    "p_fee_schedule": json.dumps(pm.get("feeSchedule")), "p_fee_type": pm.get("feeType") or "",
                    "p_tags": json.dumps(pm.get("tags") or []), "k_end": km.get("expected_expiration_time"),
                    "p_end": pm.get("endDate"), "k_label": f"{km.get('title')} | {km.get('yes_sub_title')}"[:160],
                    "p_label": f"{pm['question']} -> {pm['_outcomes'][side]}"[:160]})
    with open(os.path.join(HERE, "pairs_live.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
        w.writeheader()
        w.writerows(out)
    print("live pairs", len(out))


def jobs(a):
    rows = list(csv.DictReader(open(os.path.join(HERE, "pairs.csv"))))
    with open(a.out, "w") as f:
        for r in rows:
            f.write(json.dumps({"pair": r["pair"], "k_ticker": r["k_ticker"], "k_series": r["k_series"],
                                "k_source": r["k_source"], "p_token": r["p_token"], "w0": int(float(r["w0"])),
                                "w1": int(float(r["w1"]))}) + "\n")
    print("jobs", len(rows))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["pairs", "jobs", "sample", "live"])
    ap.add_argument("--kalshi")
    ap.add_argument("--poly")
    ap.add_argument("--match")
    ap.add_argument("--out")
    ap.add_argument("--per-league", type=int, default=20)
    a = ap.parse_args()
    {"pairs": pairs, "jobs": jobs, "sample": sample_text, "live": live}[a.mode](a)


if __name__ == "__main__":
    main()
