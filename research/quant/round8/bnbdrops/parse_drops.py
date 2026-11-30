"""Build drops.csv: every Launchpool, HODLer Airdrop and Megadrop paid to BNB holders, from Binance's own
announcements and Launchpool page (no prices are read here).

Inputs (from fetch_cms.py, in the scratch folder): articles.jsonl (announcement text), lpool.json (Launchpool page).
Usage: python -I parse_drops.py <scratch>/cms drops.csv
"""
import csv
import datetime as dt
import json
import re
import statistics
import sys

DAY = 86400
TS_RE = r"(\d{4}[-/]\d{2}[-/]\d{2}) (\d{1,2}):(\d{2})"
PUMPFUN_RE = re.compile(r"pump\.?fun|pumpswap|[1-9A-HJ-NP-Za-km-z]{28,44}pump\b", re.I)

# Hand checks (each read in the announcement text; see PLAN.md "The drops table"):
# - BEL and WING ran in Flexible Savings before the Launchpool page existed: Binance's page has no pool total for them.
#   The same BNB earned both ("Users will now be able to receive BOTH WING and BEL"), so they are not split.
#   Eligible BNB: assumed equal to FLM's BNB pool (the first one Binance reports, 3 weeks later).
# - 1000CAT: the reward is stated in CAT; Binance trades 1000CAT, so the amount is divided by 1,000.
# - MOVE's second HODLer round (5% of supply) was postponed on 2025-05-07 and never paid by the data's end: left out.
# - The 2024 "subscribe BNB/SOL/ETH Locked Products to share N tokens" promotions are left out (shared with other
#   assets, not a BNB-holder program); so are Launchpad token sales (bought, not free) and Simple Earn interest.
# - BEL: Binance brought trading forward to 2020/09/15 8:00 AM (UTC) ("Bella Protocol (BEL) Trading Start Time Brought
#   Forward to 2020/09/15", 2020-09-14; article 10b4e3d6245f4318b765979c5325c9f9). Amendment of Nov 30, 22:58 UTC.
UNIT = {"1000CAT": ("CAT", 1000.0)}
NOT_SPLIT = {"BEL", "WING"}
LIST_OVERRIDE = {"BEL": "2020-09-15 08:00"}


def ts(s):
    """'2020/09/16 6:00' or '2024-07-20 09:00' -> unix seconds (UTC)."""
    m = re.match(TS_RE, s)
    d = dt.datetime.strptime(m.group(1).replace("/", "-"), "%Y-%m-%d")
    return int(d.replace(tzinfo=dt.timezone.utc).timestamp()) + int(m.group(2)) * 3600 + int(m.group(3)) * 60


def iso(t):
    return "" if t is None else dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m-%d %H:%M")


def num(s):
    return float(s.replace(",", ""))


def list_times(text):
    """{SYMBOL: listing time} from 'Binance will (then) list X (into the Innovation Zone) at <time> (UTC)'."""
    out = {}
    pat = r"list (?:[A-Za-z][\w\.\- ]*? \(([A-Za-z0-9]+)\)|([A-Za-z0-9]+))(?: into the [A-Za-z ]+?)? at " + TS_RE
    for m in re.finditer(pat, text):
        out.setdefault((m.group(1) or m.group(2)).upper(), ts(text[m.start(3):m.end(5)]))
    return out


def load(d):
    arts = [json.loads(x) for x in open(d + "/articles.jsonl", encoding="utf-8")]
    lpool = json.load(open(d + "/lpool.json", encoding="utf-8"))
    return arts, lpool


def find_article(arts, pattern):
    hits = [a for a in arts if re.search(pattern, a["title"])]
    return hits[0] if hits else None


def launchpool_rows(arts, lpool):
    rows = []
    for x in lpool:
        sym = x["rebateCoin"].upper()
        bnb = [p for p in x["projects"] if p["asset"] == "BNB"][0]
        art = find_article(arts, r"(?i)launchpool.*\b%s\b|\b%s\b.*launchpool|\(%s\).*Launch" % (sym, sym, sym))
        if art is None and sym in ("JUV", "PSG"):
            art = find_article(arts, r"Juventus and Paris")
        if art is None and sym in ("OG", "ATM", "ASR"):
            art = find_article(arts, r"Introducing OG, Atl")
        lt_text = list_times(art["text"]).get(sym) if art else None
        lt_api = int(x["coinTradeTime"]) if x.get("coinTradeTime") else None
        rows.append({
            "program": "launchpool", "token": sym, "code": art["code"] if art else "",
            "announce_utc": iso(art["releaseDate"] // 1000) if art else "",
            "reward_to_bnb": float(bnb["rebateTotalAmount"]),
            "accrual_start_utc": iso(int(x["investStartTime"]) // 1000),
            "accrual_end_utc": iso(int(x["mineEndTime"]) // 1000),
            "list_utc": iso(lt_api or lt_text),
            "list_source": "launchpool page" if lt_api else ("announcement" if lt_text else ""),
            "list_text_utc": iso(lt_text),
            "eligible_bnb": float(bnb["totalInvestAmount"]),
            "eligible_source": "Binance Launchpool page: BNB pool total staked",
            "text": art["text"] if art else "",
        })
    for sym, pat in (("BEL", r"Bella Protocol \(BEL\) By Staking"), ("WING", r"Introducing Wing \(WING\)")):
        a = find_article(arts, pat)
        t = a["text"]
        reward = num(re.search(r"Stake BNB: ([\d,]+) %s" % sym, t).group(1))
        period = re.search(r"(?:Staking|Farming) Period: (\d{4}/\d{2}/\d{2} \d{1,2}:\d{2}) AM \(UTC\) to "
                           r"(\d{4}/\d{2}/\d{2} \d{1,2}:\d{2}) AM", t)
        rows.append({
            "program": "launchpool", "token": sym, "code": a["code"], "announce_utc": iso(a["releaseDate"] // 1000),
            "reward_to_bnb": reward, "accrual_start_utc": iso(ts(period.group(1))),
            "accrual_end_utc": iso(ts(period.group(2))),
            "list_utc": LIST_OVERRIDE.get(sym) or iso(list_times(t)[sym]),
            "list_source": "later notice (brought forward)" if sym in LIST_OVERRIDE else "announcement",
            "list_text_utc": iso(list_times(t)[sym]),
            "eligible_bnb": None, "eligible_source": "assumed: FLM's BNB pool total (first one Binance reports)",
            "text": t,
        })
    return rows


def hodler_rows(arts):
    rows = []
    for a in arts:
        if not re.search(r"HODLer Airdrops", a["title"]) or not re.search(r"Introducing|Airdrop Continues", a["title"]):
            continue
        t = a["text"]
        rewards = re.findall(r"HODLer Airdrops Token Rewards:\s*([\d,\.]+)\s*([A-Za-z0-9]+)", t)
        snap = re.search(r"(?:from|between) (\d{4}-\d{2}-\d{2} \d{2}:\d{2}) \(UTC\) (?:to|and) "
                         r"(\d{4}-\d{2}-\d{2} \d{2}:\d{2})", t)
        lts = list_times(t)
        cont = "Airdrop Continues" in a["title"]
        for amt, unit in rewards:
            sym = unit.upper()
            factor = 1.0
            for trade_sym, (u, f) in UNIT.items():
                if sym == u:
                    sym, factor = trade_sym, f
            lt = lts.get(sym)
            rows.append({
                "program": "hodler", "token": sym, "code": a["code"], "announce_utc": iso(a["releaseDate"] // 1000),
                "reward_to_bnb": num(amt) / factor, "accrual_start_utc": iso(ts(snap.group(1))),
                "accrual_end_utc": iso(ts(snap.group(2))), "list_utc": iso(lt),
                "list_source": "announcement" if lt else ("already trading (later round)" if cont else
                                                          "not in this announcement (listed separately)"),
                "list_text_utc": iso(lt), "eligible_bnb": None, "eligible_source": "", "round": "later" if cont else
                "first", "text": t,
            })
    return rows


def megadrop_rows(arts):
    rows = []
    for a in arts:
        if not re.search(r"Megadrop Is Now Open", a["title"]):
            continue
        t = a["text"]
        amt, unit = re.search(r"Megadrop Token Rewards:\s*([\d,\.]+)\s*([A-Za-z0-9]+)", t).groups()
        sym = unit.upper()
        per = re.search(r"Megadrop Period:\s*(\d{4}-\d{2}-\d{2} \d{2}:\d{2}):\d{2} \(UTC\) to "
                        r"(\d{4}-\d{2}-\d{2} \d{2}:\d{2})", t)
        lt = list_times(t).get(sym)
        rows.append({
            "program": "megadrop", "token": sym, "code": a["code"], "announce_utc": iso(a["releaseDate"] // 1000),
            "reward_to_bnb": num(amt), "accrual_start_utc": iso(ts(per.group(1))),
            "accrual_end_utc": iso(ts(per.group(2))), "list_utc": iso(lt),
            "list_source": "announcement", "list_text_utc": iso(lt), "eligible_bnb": None,
            "eligible_source": "", "text": t,
        })
    return rows


def to_ts(s):
    return ts(s) if s else None


def fill_estimates(rows):
    """HODLer / Megadrop eligible BNB = median BNB pool total of the 3 Launchpools nearest in time (farm midpoint vs
    snapshot midpoint); BEL / WING = FLM's figure. Launchpool equal-split weight = mean over the farm's days of
    1 / (BNB pools running that day), Binance's rule for BNB Vault / Locked / Simple Earn positions."""
    lp = [r for r in rows if r["program"] == "launchpool" and r["eligible_bnb"]]
    mid = {id(r): (to_ts(r["accrual_start_utc"]) + to_ts(r["accrual_end_utc"])) / 2 for r in rows}
    flm = [r for r in lp if r["token"] == "FLM"][0]["eligible_bnb"]
    for r in rows:
        if r["program"] == "launchpool" and not r["eligible_bnb"]:
            r["eligible_bnb"] = flm
        elif r["program"] in ("hodler", "megadrop"):
            near = sorted(lp, key=lambda q: abs(mid[id(q)] - mid[id(r)]))[:3]
            r["eligible_bnb"] = statistics.median(q["eligible_bnb"] for q in near)
            r["eligible_source"] = "estimate: median BNB pool of the 3 nearest Launchpools (" + \
                "/".join(q["token"] for q in near) + ")"
    pools = [(to_ts(r["accrual_start_utc"]), to_ts(r["accrual_end_utc"]), r) for r in rows
             if r["program"] == "launchpool"]
    for s, e, r in pools:
        if r["token"] in NOT_SPLIT:
            r["split_weight"] = 1.0
            continue
        ws = []
        for d in range(s, e, DAY):
            n = sum(1 for s2, e2, r2 in pools if s2 <= d < e2 and r2["token"] not in NOT_SPLIT)
            ws.append(1.0 / max(n, 1))
        r["split_weight"] = sum(ws) / len(ws)
    for r in rows:
        r.setdefault("split_weight", 1.0)
        r["per_bnb_tokens"] = r["reward_to_bnb"] * r["split_weight"] / r["eligible_bnb"]


def main(d, out):
    arts, lpool = load(d)
    rows = launchpool_rows(arts, lpool) + hodler_rows(arts) + megadrop_rows(arts)
    fill_estimates(rows)
    for r in rows:
        r["pumpfun"] = bool(PUMPFUN_RE.search(r.pop("text")))
        r["included"] = not r["pumpfun"]
        r.setdefault("round", "first")
    rows.sort(key=lambda r: (r["accrual_start_utc"], r["token"]))
    cols = ["program", "token", "round", "announce_utc", "accrual_start_utc", "accrual_end_utc", "list_utc",
            "list_source", "list_text_utc", "reward_to_bnb", "eligible_bnb", "eligible_source", "split_weight",
            "per_bnb_tokens", "pumpfun", "included", "code"]
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for i, r in enumerate(rows):
            w.writerow({k: (round(r[k], 8) if isinstance(r[k], float) else r[k]) for k in cols})
    print("wrote", out, len(rows), {p: sum(r["program"] == p for r in rows) for p in ("launchpool", "hodler",
                                                                                         "megadrop")})


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
