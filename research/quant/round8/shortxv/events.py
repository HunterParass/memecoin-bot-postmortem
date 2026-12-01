"""The event table (PLAN.md section 2, steps 5-8): first perp day P, entry E, identity across venues and against
Binance, one event per token, sets. Reads only dates, and closes on identity days (no return is computed here).

  python -I events.py okxplan      candle download plan for OKX candidates (live: API windows; others: files)
  python -I events.py okxmore      after a first pass of files: earlier/later months still needed
  python -I events.py identity     the Binance closes needed for identity checks -> work/bn_close_plan.json
  python -I events.py build        events.csv
"""
import csv
import json
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

import numpy as np
import pandas as pd

sys.path.insert(0, __import__("os").path.dirname(__file__))
from blinding import decide, gecko_by_symbol, load_decisions  # noqa: E402
from common import BLIND_FIRST_DAY, HERE, HOLD, LAST_EXIT, SCORE_FROM, SCORE_TO, SCRATCH, WORK, clean  # noqa: E402

AFTER = 65  # days of candles kept after the listing (trades, paths, identity days up to P + 60)
_runs = WORK / "okx_runs.json"
OKX_FIRST_FILE = (date.fromisoformat(json.loads(_runs.read_text())["first_file"]) if _runs.exists()
                  else date(2022, 1, 17))


def d(s):
    return date.fromisoformat(s) if s else None


def month_add(m, k):
    y, mo = int(m[:4]), int(m[5:]) + k
    while mo > 12:
        y, mo = y + 1, mo - 12
    while mo < 1:
        y, mo = y - 1, mo + 12
    return f"{y:04d}-{mo:02d}"


def universe(venue=None):
    rows = [r for r in csv.DictReader(open(HERE / "universe.csv", encoding="utf-8"))
            if r["status"] == "candidate" and (venue is None or r["venue"] == venue)]
    by, dec = gecko_by_symbol(), load_decisions()
    out = []
    for r in rows:
        ok, why = decide(r["key"], by, dec)
        r["blind_ok"], r["blind_why"] = ok, why
        out.append(r)
    return out


# ---------------------------------------------------------------- loaders
def okx_candles(inst):
    """Daily candles of an OKX swap from every downloaded window (API) and month file, indexed by UTC date."""
    parts = []
    for f in sorted((SCRATCH / "okx_api").glob(f"{inst}_*.json")):
        rows = json.loads(f.read_text()).get("data") or []
        rows = [r for r in rows if str(r[8]) == "1"]  # confirmed candles only
        if rows:
            df = pd.DataFrame({"day": [datetime.fromtimestamp(int(r[0]) / 1000, tz=timezone.utc).date() for r in rows],
                               "open": [float(r[1]) for r in rows], "high": [float(r[2]) for r in rows],
                               "low": [float(r[3]) for r in rows], "close": [float(r[4]) for r in rows],
                               "quote_volume": [float(r[7]) for r in rows]})
            parts.append(df)
    for f in sorted((SCRATCH / "okx_files").glob(f"{inst}_*.csv")):
        df = pd.read_csv(f)
        if len(df):
            df["day"] = pd.to_datetime(df["day"]).dt.date
            parts.append(df[["day", "open", "high", "low", "close", "quote_volume"]])
    if not parts:
        return None
    k = pd.concat(parts).drop_duplicates("day", keep="first").set_index("day").sort_index()
    return k[k["close"] > 0]


def hl_candles(coin):
    f = SCRATCH / "hl_candles" / f"{coin}.json"
    if not f.exists():
        return None
    rows = json.loads(f.read_text())
    if not rows:
        return None
    df = pd.DataFrame(rows)
    out = pd.DataFrame({"day": [datetime.fromtimestamp(int(t) / 1000, tz=timezone.utc).date() for t in df["t"]],
                        "open": df["o"].astype(float), "high": df["h"].astype(float), "low": df["l"].astype(float),
                        "close": df["c"].astype(float)})
    out["quote_volume"] = df["v"].astype(float) * (out["high"] + out["low"] + out["close"]) / 3
    out = out.drop_duplicates("day").set_index("day").sort_index()
    today = datetime.now(timezone.utc).date()
    return out[(out.index < today) & (out["close"] > 0)]  # drop the unfinished current day


def candles(venue, inst):
    return okx_candles(inst) if venue == "okx" else hl_candles(inst)


# ---------------------------------------------------------------- OKX download plans
def cmd_okxplan():
    api, files = [], []
    for r in universe("okx"):
        if not r["blind_ok"]:
            continue
        lt, f0 = d(r["list_time"]), d(r["first_funding"])
        start = min(x for x in (lt, f0) if x)
        if start >= BLIND_FIRST_DAY:
            continue
        if r["live"] == "True":
            a = start - timedelta(days=2)
            b = max(x for x in (lt, f0) if x) + timedelta(days=AFTER)
            api.append([r["inst"], a.isoformat(), min(b, LAST_EXIT).isoformat()])
        else:
            m = f0.strftime("%Y-%m")
            for k in (-1, 0, 1, 2):
                files.append([r["inst"], month_add(m, k)])
    (WORK / "okx_api_plan.json").write_text(json.dumps(api))
    (WORK / "okx_files_plan.json").write_text(json.dumps(files))
    print(len(api), "live swaps (API windows);", len({x[0] for x in files}), "delisted swaps,", len(files), "files")


def cmd_okxmore():
    """Months still needed for delisted swaps: earlier ones while the earliest file has data from its 1st day (up to
    6 months before the first funding day), and later ones up to P + AFTER."""
    more = []
    for r in universe("okx"):
        if not r["blind_ok"] or r["live"] == "True":
            continue
        f0 = d(r["first_funding"])
        if f0 is None or f0 >= BLIND_FIRST_DAY:
            continue
        have = sorted(p.stem.split("_")[-1] for p in (SCRATCH / "okx_files").glob(f"{r['inst']}_*.csv"))
        none = sorted(p.stem.split("_")[-1] for p in (SCRATCH / "okx_files").glob(f"{r['inst']}_*.none"))
        if not have:
            continue
        first = have[0]
        k = okx_candles(r["inst"])
        if k is None or k.empty:
            continue
        p = k.index.min()
        earliest_allowed = month_add(f0.strftime("%Y-%m"), -6)
        if p.day == 1 and p.strftime("%Y-%m") == first and month_add(first, -1) >= earliest_allowed \
                and month_add(first, -1) not in none:
            more.append([r["inst"], month_add(first, -1)])
        last_needed = min(p + timedelta(days=AFTER), LAST_EXIT).strftime("%Y-%m")
        m = month_add(have[-1], 1)
        while m <= last_needed:
            if m not in none:
                more.append([r["inst"], m])
            m = month_add(m, 1)
    (WORK / "okx_files_plan2.json").write_text(json.dumps(more))
    print(len(more), "more files")


# ---------------------------------------------------------------- P, identity, events
def first_day_info(venue, r, hl_d0):
    """(P, candles) for one venue candidate, or (None, reason)."""
    k = candles(venue, r["inst"])
    if k is None or k.empty:
        return None, "no candles"
    if venue == "okx":
        f0 = d(r["first_funding"])
        lt = d(r["list_time"])
        lo = (f0 or lt) - timedelta(days=183)
        k = k[k.index >= lo]
        if k.empty:
            return None, "no candles"
        if k.index.min() <= OKX_FIRST_FILE + timedelta(days=7):
            return None, "old (trading when the files start)"
        return k.index.min(), k
    p = k.index.min()
    if p <= hl_d0 + timedelta(days=7):
        return None, "launch set (already trading)"
    return p, k


def per_token_close(k, day, mult):
    if k is None or day not in k.index:
        return None
    return float(k.loc[day, "close"]) / float(mult)


def same_token(ka, ma, kb, mb, pa, pb):
    """Identity by closes on the first day both trade (within 10%); no common day: same if first days <= 60 apart."""
    common = sorted(set(ka.index) & set(kb.index))
    common = [x for x in common if x >= max(pa, pb)]
    if not common:
        return abs((pa - pb).days) <= 60, "no common day"
    c = common[0]
    ra = per_token_close(ka, c, ma) / per_token_close(kb, c, mb)
    return abs(ra - 1) <= 0.10, f"ratio {ra:.3f} on {c}"


def bn_info():
    f = SCRATCH / "bn_first" / "first.json"
    first = json.loads(f.read_text()) if f.exists() else {}
    from common import norm_key
    by_key = defaultdict(list)
    quotes = ("USDT", "FDUSD", "BUSD", "USDC", "TUSD", "BTC", "ETH", "BNB", "TRY", "EUR")
    for line, rec in first.items():
        kind, sym = line.split()
        if not rec.get("first_day"):
            continue
        if kind == "um":
            key, mult = norm_key("binance", sym[:-4])
            q = sym[-4:]
        else:
            q = next(x for x in quotes if sym.endswith(x))
            key, mult = norm_key("binance", sym[:-len(q)])
        by_key[key].append({"kind": kind, "sym": sym, "quote": q, "mult": mult, "first": d(rec["first_day"]),
                            "last_month": rec.get("last_month"), "via": rec.get("via")})
    return by_key


def venue_tokens():
    """Every venue candidate with P, grouped into tokens (identity across venues). Returns (tokens, dropped)."""
    hl_firsts = [hl_candles(r["inst"]) for r in universe("hl") if r["blind_ok"]]
    hl_d0 = min(k.index.min() for k in hl_firsts if k is not None and not k.empty)
    cands, dropped = [], []
    for r in universe():
        if not r["blind_ok"]:
            dropped.append((r, "blinding: " + r["blind_why"]))
            continue
        p, k = first_day_info(r["venue"], r, hl_d0)
        if p is None:
            dropped.append((r, k))
            continue
        r = dict(r)
        r["P"], r["k"] = p, k
        cands.append(r)
    by_key = defaultdict(list)
    for r in cands:
        by_key[r["key"]].append(r)
    tokens = []
    for key, rs in by_key.items():
        groups = []
        for r in sorted(rs, key=lambda x: (x["P"], x["venue"] != "okx")):
            for g in groups:
                ok, note = same_token(g[0]["k"], g[0]["mult"], r["k"], r["mult"], g[0]["P"], r["P"])
                if ok:
                    g.append(r)
                    r["id_note"] = note
                    break
            else:
                groups.append([r])
        tokens += groups
    return tokens, dropped


def cmd_identity():
    """Which Binance closes the identity check needs (Binance markets with the same key, listed by P + 60)."""
    tokens, _ = venue_tokens()
    bk = bn_info()
    plan = set()
    for g in tokens:
        ev = g[0]
        e = ev["P"] + timedelta(days=1)
        for m in bk.get(ev["key"], []):
            if m["quote"] not in PRICED or m["first"] > ev["P"] + timedelta(days=60):
                continue
            for c in candidate_days(ev, m, e):
                plan.add((m["kind"], m["sym"], c.isoformat()))
                break
    (WORK / "bn_close_plan.json").write_text(json.dumps(sorted(plan)))
    print(len(plan), "Binance closes to fetch")
    # cross-venue identity: OKX closes on Hyperliquid's first days when the OKX window does not reach them
    hl0 = min(k.index.min() for k in (hl_candles(r["inst"]) for r in universe("hl") if r["blind_ok"])
              if k is not None and not k.empty)
    okx_rows = [r for r in universe("okx") if r["blind_ok"] and r["live"] == "True"]
    hl_rows = [r for r in universe("hl") if r["blind_ok"]]
    win = []
    for o in okx_rows:
        for h in [x for x in hl_rows if x["key"] == o["key"]]:
            ph, kh = first_day_info("hl", h, hl0)
            ko = okx_candles(o["inst"])
            if ph is None or ko is None or ko.empty:
                continue
            if not any(x >= ph for x in ko.index):  # Hyperliquid listed after the OKX window ends
                win.append([o["inst"], ph.isoformat(), (ph + timedelta(days=5)).isoformat()])
    (WORK / "okx_api_plan_id.json").write_text(json.dumps(win))
    print(len(win), "OKX identity windows")


def candidate_days(ev, m, e):
    """Days at or after E on which the venue has a close and the Binance market may trade, earliest first."""
    start = max(e, m["first"] + timedelta(days=1))
    if m["last_month"] and m["via"] == "files" and m["last_month"] < start.strftime("%Y-%m"):
        return []  # the Binance market was gone before E
    return [x for x in ev["k"].index if x >= start][:1]


PRICED = ("USDT", "USDC", "BUSD")


def binance_same(ev, m, E, closes):
    """(same token?, note) for one USD-priced Binance market listed by P + 60."""
    P = ev["P"]
    days = candidate_days(ev, m, E)
    if not days:
        if m["first"] < P - timedelta(days=60):
            return False, f"{m['sym']} gone before E: other coin"
        return True, f"{m['sym']} no common day: same"
    c = days[0]
    bc = closes.get(f"{m['kind']} {m['sym']} {c.isoformat()}")
    vc = per_token_close(ev["k"], c, ev["mult"])
    if bc is None or vc is None:
        if m["first"] < P - timedelta(days=60):  # an old Binance market not trading then: another, older coin
            return False, f"{m['sym']} no close on {c}: other coin"
        return True, f"{m['sym']} no close: same"
    ratio = vc / (bc / m["mult"])
    return abs(ratio - 1) <= 0.10, f"{m['sym']} ratio {ratio:.3f}: {'same' if abs(ratio - 1) <= 0.10 else 'other coin'}"


def cmd_build():
    tokens, dropped = venue_tokens()
    bk = bn_info()
    closes = {}
    f = SCRATCH / "bn_close" / "closes.json"
    if f.exists():
        closes = json.loads(f.read_text())
    out = []
    for g in tokens:
        ev = g[0]  # the earliest venue (ties: OKX first)
        P = ev["P"]
        E = P + timedelta(days=1)
        rec = {"venue": ev["venue"], "inst": ev["inst"], "key": ev["key"], "mult": ev["mult"], "P": P.isoformat(),
               "E": E.isoformat(), "other_venues": ";".join(f"{x['venue']}:{x['inst']}:{x['P']}" for x in g[1:]),
               "first_funding": ev.get("first_funding", ""), "live": ev["live"],
               "pre_market": "", "binance_first": "", "binance_days_from_P": "", "binance_id": "", "set": "",
               "period": "", "status": ""}
        if ev["venue"] == "okx" and ev.get("first_funding"):
            rec["pre_market"] = str((d(ev["first_funding"]) - P).days >= 3)
        rec["period"] = ("blind" if P >= BLIND_FIRST_DAY else "score" if SCORE_FROM <= P <= SCORE_TO
                         else "context" if P < SCORE_FROM else "out")
        # Binance: the earliest same-token market. USD-priced markets (USDT, USDC, BUSD) are checked by price; BTC/BNB
        # pairs only date a listing, and only when no USD-priced market proved to be another coin.
        markets = [m for m in bk.get(ev["key"], []) if m["first"] <= P + timedelta(days=60)]
        notes = [f"{m['sym']} {m['first']} (after P+60)" for m in bk.get(ev["key"], [])
                 if m["first"] > P + timedelta(days=60)]
        priced = [m for m in markets if m["quote"] in PRICED]
        dated = [m for m in markets if m["quote"] not in PRICED]
        same_p = []
        for m in sorted(priced, key=lambda x: x["first"]):
            v, note = binance_same(ev, m, E, closes)
            notes.append(note)
            if v:
                same_p.append(m)
        if priced:
            same = same_p + (dated if same_p else [])
        else:
            same = dated
            notes += [f"{m['sym']} {m['first']} (dates only)" for m in dated]
        rec["binance_id"] = clean("; ".join(notes))
        if same:
            b = min(m["first"] for m in same)
            rec["binance_first"] = b.isoformat()
            rec["binance_days_from_P"] = (b - P).days
            rec["set"] = "old_binance" if b < P - timedelta(days=60) else "overlap"
        else:
            rec["set"] = "independent"
        k = ev["k"]
        if E not in k.index:
            rec["status"] = "no close at E"
        elif E + timedelta(days=HOLD) > LAST_EXIT:
            rec["status"] = "exit after the data"
        else:
            rec["status"] = "ok"
        out.append(rec)
    out.sort(key=lambda x: (x["P"], x["key"]))
    with open(HERE / "events.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0]))
        w.writeheader()
        for r in out:
            w.writerow({kk: clean(str(v)) for kk, v in r.items()})
    with open(HERE / "events_dropped.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["venue", "inst", "key", "reason"])
        for r, why in dropped:
            w.writerow([r["venue"], clean(r["inst"]), clean(r["key"]), clean(why)])
    df = pd.DataFrame(out)
    print(df.groupby(["period", "set", "status"]).size().to_string())
    print(df[df.status == "ok"].groupby(["period", "set", "venue"]).size().to_string())
    _ = np


if __name__ == "__main__":
    {"okxplan": cmd_okxplan, "okxmore": cmd_okxmore, "identity": cmd_identity, "build": cmd_build}[sys.argv[1]]()
