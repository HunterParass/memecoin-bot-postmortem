"""The coverage table (PLAN.md sections 4 and 6): for each dead fund, which price and NAV series were found, whether
they pass the matching rules, and how many test months the frozen code could score.

Usage: python -I -B coverage.py <scratch-root>
Reads <root>/lists/dead_tickers.json, <root>/yahoo_dead/, <root>/nasdaq_dead/. Writes coverage.csv and
coverage.json here, and <root>/lists/accepted.json (the accepted series, for the panel). Identity, spans and counts
only: no return is computed.

Matching (PLAN.md section 4, with Amendment 1): a price series is the fund's when its ticker is the one the SEC's
own search shows for the fund's CIK, or the source's name shares >= 60% of its words with an EDGAR name of the fund;
and its last day is near the delisting date (45 days before to 15 after; when missing, within 365 days before the
death date). A series that runs on past the delisting under the same SEC-confirmed ticker (a conversion into an ETF
keeping the ticker) is cut at the delisting date (Amendment 4). A NAV series X<ticker>X is the fund's when the
ticker is accepted and, where the source names the symbol, the name shares >= 30% of its words (round8/cef's bar
for the X + ticker + X convention); it is cut at the fund's last trading day.
"""
import bisect
import csv
import datetime as dt
import json
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common  # noqa: E402

FIRST_DEC, LAST_DEC = "2016-12-30", "2026-10-30"


def iso(mdy):
    m, d, y = mdy.split("/")
    return f"{y}-{m}-{d}"


def num(x):
    try:
        return float(str(x).replace("$", "").replace(",", ""))
    except ValueError:
        return float("nan")


def yahoo(root, sym):
    p = os.path.join(root, "yahoo_dead", sym + ".json")
    if not os.path.exists(p):
        return None
    try:
        res = json.load(open(p))["chart"]["result"]
    except (ValueError, KeyError):
        return None
    if not res:
        return None
    r = res[0]
    m = r["meta"]
    off = m.get("gmtoffset", -18000)
    q = r["indicators"]["quote"][0]
    px = {}
    for i, ts in enumerate(r.get("timestamp") or []):
        c = q["close"][i]
        if c is not None and c > 0:
            px[dt.datetime.utcfromtimestamp(ts + off).strftime("%Y-%m-%d")] = (c, q["volume"][i] or 0)
    ev = r.get("events") or {}
    return {"name": m.get("longName") or m.get("shortName") or "", "type": m.get("instrumentType"),
            "px": px, "n_div": len(ev.get("dividends") or {}), "n_split": len(ev.get("splits") or {})}


def nasdaq(root, sym):
    p = os.path.join(root, "nasdaq_dead", sym + ".json")
    if not os.path.exists(p):
        return None
    try:
        d = json.load(open(p)).get("data") or {}
    except ValueError:
        return None
    rows = (d.get("tradesTable") or {}).get("rows") or []
    out = {}
    for r in rows:
        c = num(r["close"])
        if c > 0:
            out[iso(r["date"])] = (c, num(r.get("volume", 0)))
    return out or None


def span(s):
    return f"{min(s)}..{max(s)}" if s else ""


def months_alive(decs, last):
    return [d for d in decs if d < last]


def covered(decs_alive, cal, px, nav):
    """Decision dates the frozen code could score: 50+ traded days of the 63 before d-1, a NAV no more than 3
    trading days before d-1, prices up to the next decision date (or the end)."""
    out = []
    pxd = set(d for d, (c, v) in px.items() if v and v > 0)
    nvd = sorted(nav)
    for d in decs_alive:
        j = bisect.bisect_left(cal, d)
        if j < 64 or j >= len(cal) or cal[j] != d:
            continue
        dm1 = cal[j - 1]
        win = cal[j - 64:j]
        if sum(1 for x in win if x in pxd) < 50 or dm1 not in px:
            continue
        k = bisect.bisect_right(nvd, dm1) - 1
        if k < 0 or bisect.bisect_left(cal, dm1) - bisect.bisect_left(cal, nvd[k]) > 3:
            continue
        out.append(d)
    return out


def main(root):
    funds = json.load(open(os.path.join(root, "lists", "dead_tickers.json")))
    census = {r["cik"]: r for r in common.dead_funds()}
    # trading calendar: days on which most found series traded (2016-2026)
    allpx = {}
    found = {}
    for f in funds:
        for t, _ in f["tickers"]:
            found[t] = yahoo(root, t)
            for d in (found[t] or {}).get("px", {}):
                allpx[d] = allpx.get(d, 0) + 1
        for s in f["nav_symbols"]:
            found[s] = yahoo(root, s)
    top = max(allpx.values()) if allpx else 0
    cal = sorted(d for d, n in allpx.items() if n >= 0.3 * top and "2016-01-01" <= d <= "2026-11-25")
    decs = []
    for i, d in enumerate(cal):
        if (i + 1 == len(cal) or cal[i + 1][:7] != d[:7]) and FIRST_DEC <= d <= LAST_DEC:
            decs.append(d)
    rows, accepted = [], {}
    for f in funds:
        c = census[f["cik"]]
        names = common.names_of(c)
        lim = f["nse_last"] or f["death"]
        row = {"cik": f["cik"], "name": f["name"], "energy": f["energy"], "pipeline": c["pipeline"], "muni": c["muni"],
               "death": f["death"], "way_out": c["mode"], "nse_last": f["nse_last"],
               "tickers_tried": " ".join(t for t, _ in f["tickers"]),
               "ticker": "", "ticker_source": "", "price_source": "", "price_name": "", "price_span": "",
               "price_check": "", "nav_symbol": "", "nav_source": "", "nav_span": "", "nav_check": "",
               "last_day": "", "months_alive": 0, "months_with_price": 0, "months_with_nav": 0, "months_covered": 0,
               "distributions": ""}
        checks = []
        best = None
        for t, src in f["tickers"]:
            for kind, s in (("yahoo", found.get(t)), ("nasdaq", {"px": nasdaq(root, t) or {}, "name": ""})):
                if not s or not s["px"]:
                    checks.append(f"{t}/{kind}: none")
                    continue
                jac = max(common.jaccard(s["name"], n) for n in names) if s["name"] else 0.0
                ident = src == "sec" or jac >= 0.6
                last = max(s["px"])
                lo = (dt.date.fromisoformat(lim) - dt.timedelta(days=45 if f["nse_last"] else 365)).isoformat()
                hi = (dt.date.fromisoformat(lim) + dt.timedelta(days=15 if f["nse_last"] else 0)).isoformat()
                near = lo <= last <= hi
                # a series running on past the delisting is the same fund only if the source's name still
                # shares >= 30% of its words (Amendment 5: "BNY" is now another company's symbol on Yahoo)
                runs_on = last > hi and src == "sec" and min(s["px"]) < lo and jac >= 0.3
                ok = ident and (near or runs_on)
                why = (f"{t}/{kind}: '{s['name'][:40]}' {span(s['px'])} jac {jac:.2f} src {src}; "
                       + ("accepted" + (" (cut at delisting: runs on)" if runs_on else "") if ok else
                          "rejected: " + ("name" if not ident else "dates (another security)")))
                checks.append(why)
                if ok and best is None:
                    px = {d: v for d, v in s["px"].items() if d <= (hi if runs_on else last)}
                    best = (t, src, kind, s, px)
        row["price_check"] = " | ".join(checks)
        if best:
            t, src, kind, s, px = best
            row.update({"ticker": t, "ticker_source": src, "price_source": kind, "price_name": s["name"][:60],
                        "price_span": span(px), "last_day": max(px),
                        "distributions": (f"yahoo ({s.get('n_div', 0)} events)" if kind == "yahoo" else "none")})
        last = row["last_day"] or lim
        alive = months_alive(decs, last)
        row["months_alive"] = len(alive)
        # NAV: X<ticker>X from Nasdaq, else Yahoo
        nav, nchecks = {}, []
        for t, src in f["tickers"]:
            s = "X" + t + "X"
            if len(t) != 3:
                continue
            for kind, data, nm in (("nasdaq", nasdaq(root, s), ""),
                                   ("yahoo", (found.get(s) or {}).get("px"), (found.get(s) or {}).get("name", ""))):
                if not data:
                    nchecks.append(f"{s}/{kind}: none")
                    continue
                # the ticker is the fund's: the SEC's own for its CIK, or an accepted price series (Amendment 5)
                okt = src == "sec" or (best is not None and best[0] == t)
                jac = max(common.jaccard(nm, n) for n in names) if nm else None
                ok = okt and (jac is None or jac >= 0.3)
                nchecks.append(f"{s}/{kind}: {span(data)}" + (f" '{nm[:40]}' jac {jac:.2f}" if nm else "")
                               + ("; accepted" if ok else "; rejected: " + ("ticker not accepted" if not okt
                                                                           else "name")))
                if ok and not nav:
                    nav = {d: v[0] for d, v in data.items() if d <= last}
                    row.update({"nav_symbol": s, "nav_source": kind, "nav_span": span(nav)})
        row["nav_check"] = " | ".join(nchecks)
        # a month "has a NAV" when one is dated within the 4 trading days up to d-1
        row["months_with_nav"] = sum(1 for d in alive if any(x in nav for x in cal[max(0, bisect.bisect_left(
            cal, d) - 4):bisect.bisect_left(cal, d)]))
        if best:
            px = best[4]
            row["months_with_price"] = sum(1 for d in alive if d in px)
            cov = covered(alive, cal, px, nav) if nav else []
            row["months_covered"] = len(cov)
            if nav:
                accepted[f["cik"]] = {"ticker": best[0], "price_source": best[2], "nav_symbol": row["nav_symbol"],
                                      "nav_source": row["nav_source"], "last_day": row["last_day"],
                                      "name": f["name"], "energy": f["energy"], "months_covered": cov}
        rows.append(row)
    with open(os.path.join(HERE, "coverage.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    tot = {}
    for grp, sel in (("all", lambda r: True), ("energy", lambda r: r["energy"]), ("pipeline", lambda r: r["pipeline"]),
                     ("non-energy", lambda r: not r["energy"])):
        rr = [r for r in rows if sel(r)]
        ma = sum(r["months_alive"] for r in rr)
        tot[grp] = {"funds": len(rr), "with_price": sum(1 for r in rr if r["months_with_price"]),
                    "with_nav": sum(1 for r in rr if r["months_with_nav"]),
                    "with_scorable_months": sum(1 for r in rr if r["months_covered"]),
                    "months_alive": ma, "months_with_price": sum(r["months_with_price"] for r in rr),
                    "months_with_nav": sum(r["months_with_nav"] for r in rr),
                    "months_covered": sum(r["months_covered"] for r in rr),
                    "share_covered": round(sum(r["months_covered"] for r in rr) / ma, 4) if ma else None}
    by_year = {}
    for r in rows:
        y = r["death"][:4]
        b = by_year.setdefault(y, {"funds": 0, "with_price": 0, "with_nav": 0, "with_scorable_months": 0,
                                   "months_alive": 0, "months_with_price": 0, "months_with_nav": 0,
                                   "months_covered": 0})
        b["funds"] += 1
        b["with_price"] += bool(r["months_with_price"])
        b["with_nav"] += bool(r["months_with_nav"])
        b["with_scorable_months"] += bool(r["months_covered"])
        for k in ("months_alive", "months_with_price", "months_with_nav", "months_covered"):
            b[k] += r[k]
    out = {"decision_dates": [decs[0], decs[-1], len(decs)], "calendar_days": len(cal), "totals": tot,
           "by_death_year": dict(sorted(by_year.items())),
           "tier": ("full re-run" if tot["all"]["share_covered"] >= 0.6 and tot["energy"]["share_covered"] >= 0.6
                    else "energy-only re-run" if tot["energy"]["share_covered"] >= 0.6 else "too thin")}
    json.dump(out, open(os.path.join(HERE, "coverage.json"), "w"), indent=1)
    json.dump(accepted, open(os.path.join(root, "lists", "accepted.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
