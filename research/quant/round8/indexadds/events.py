"""Build the S&P 500 event table from public metadata only (no prices): PLAN.md section 1.

Inputs (raw downloads in the scratch folder): Wikipedia's "Historical components of the S&P 500" change table, the
current S&P 500/400/600 member lists, the S&P 400 change table, and the fja05680/sp500 daily membership file.
Outputs (repo folder): events.csv (one row per addition or deletion), pool.csv (current index members with sector),
tickers.txt (every Yahoo ticker to download).

Usage: python -I events.py
"""
import json
import os
import re
from datetime import date, datetime, timedelta

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.environ.get("R8IDX_RAW", "/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/"
                     "scratchpad/r8indexadds")
MONTHS = {m: i + 1 for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                          "september", "october", "november", "december"])}
CORP = re.compile(r"acqui|merg|spin|spun|split|purchas|buyout|bought|taken private|go private|went private|"
                  r"reorgani[sz]|combin", re.I)


def month_of(word):
    """A month's number from its full name or a 3-4 letter abbreviation ('Sep', 'Sept'), else None."""
    w = word.lower().rstrip(".")
    if w in MONTHS:
        return MONTHS[w]
    hits = [n for k, n in MONTHS.items() if len(w) >= 3 and k.startswith(w)]
    return hits[0] if len(hits) == 1 else None


def parse_date(s):
    """'October 30, 2026', 'Oct 30, 2026', '2026-10-30', '30 October 2026' -> date, else None."""
    s = re.sub(r"<[^>]*>|\{\{[^}]*\}\}|\[\[|\]\]", "", s or "").strip().strip("|").strip()
    m = re.search(r"(\d{4})-(\d{1,2})-(\d{1,2})", s)
    if m:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    m = re.search(r"([A-Za-z]+)\.?\s+(\d{1,2}),?\s+(\d{4})", s)
    if m and month_of(m.group(1)):
        return date(int(m.group(3)), month_of(m.group(1)), int(m.group(2)))
    m = re.search(r"(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})", s)
    if m and month_of(m.group(2)):
        return date(int(m.group(3)), month_of(m.group(2)), int(m.group(1)))
    return None


def cells_of(row):
    """Split one wikitable row into its cells (cells start a line with | or ||, or sit inline after ||)."""
    out = []
    for line in row.split("\n"):
        if not line.startswith("|") or line.startswith("|-") or line.startswith("|}"):
            if out and line and not line.startswith("!"):
                out[-1] += "\n" + line  # a cell continued on the next line
            continue
        body = line[2:] if line.startswith("||") else line[1:]
        for c in re.split(r"\s\|\|\s?|\|\|", body):
            out.append(c)
    cl = []
    for c in out:
        c = re.sub(r"^\s*style=\"[^\"]*\"\s*\|", "", c)
        cl.append(c.strip().rstrip("|").strip())
    return cl


def link_and_text(cell):
    """[[Target|Text]] -> (target, text); plain text -> (text, text)."""
    m = re.search(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]", cell)
    if m:
        return m.group(1).strip(), (m.group(2) or m.group(1)).strip()
    t = re.sub(r"<[^>]*>.*", "", cell).strip()
    return t, t


def norm(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower().replace("_", " "))


def ticker_of(cell):
    m = re.search(r"\{\{\s*(?:Nyse|Nasdaq|NYSE|NASDAQ|Amex|BATS|Cboe)\w*\s*\|\s*([A-Za-z0-9.\-]+)", cell, re.I)
    if m:
        return m.group(1).upper()
    t = re.sub(r"<[^>]*>|\{\{[^}]*\}\}|\[\[|\]\]", "", cell).strip()
    t = t.split("|")[-1].strip()
    return t.upper() if re.fullmatch(r"[A-Za-z0-9.\-]{1,7}", t) else ""


def table(text, start_marker):
    i = text.find(start_marker)
    j = text.find("\n|}", i)
    return text[i:j]


def member_list(text, name):
    """Current members: ticker, security link/text, GICS sector."""
    tab = table(text, 'id="constituents"')
    rows = tab.split("\n|-")[1:]
    out = []
    for r in rows:
        c = cells_of(r)
        if len(c) < 3 or c[0].startswith("!"):
            continue
        tk = ticker_of(c[0])
        if not tk:
            continue
        tgt, txt = link_and_text(c[1])
        out.append({"ticker": tk, "link": tgt, "name": txt, "sector": c[2].strip(), "index": name})
    return out


def refs_of(text):
    named = {}
    for m in re.finditer(r"<ref\s+name\s*=\s*\"?([^\"/>]+?)\"?\s*>(.*?)</ref>", text, re.S):
        named[m.group(1).strip()] = m.group(2)
    return named


def announcement(full, eff):
    """(A, source) from a row's references, PLAN.md section 1; (None, reason) when no valid date."""
    cands = []
    for m in re.finditer(r"announcements/(\d{8})", full):
        cands.append((datetime.strptime(m.group(1), "%Y%m%d").date(), "press_url"))
    for m in re.finditer(r"press\.spglobal\.com/(\d{4}-\d{2}-\d{2})", full):
        cands.append((datetime.strptime(m.group(1), "%Y-%m-%d").date(), "press_url"))
    if not cands:
        spr = re.search(r"spice-indices|spindices|standardandpoors|spglobal|prnewswire|S&P Dow Jones|Standard (&|and) "
                        r"Poor'?s (Announces|Index Services)", full, re.I)
        for m in re.finditer(r"\|\s*date\s*=\s*([^|}]+)", full):
            d = parse_date(m.group(1))
            if d:
                cands.append((d, "press_date" if spr else "news_date"))
    if not cands:
        return None, "no_dated_ref"
    ok = [(d, s) for d, s in cands if 0 <= (eff - d).days <= 45]
    if not ok:
        return None, "date_out_of_range"
    d0, s0 = min(ok)  # the earliest valid one: a later correction notice re-dates, the first release came first
    return d0, ("press" if s0.startswith("press") else "news")


def wiki_events():
    text = open(os.path.join(RAW, "wikipedia", "hist_raw.txt")).read()
    named = refs_of(text)
    tab = table(text, 'id="changes"')
    rows = tab.split("\n|-")[3:]
    ev = []
    for n, r in enumerate(rows):
        c = cells_of(r)
        if len(c) < 6:
            raise ValueError(f"short row {n}: {r[:200]!r}")
        eff = parse_date(c[0])
        refs = " ".join(c[6:])
        full = refs
        for m in re.finditer(r"<ref\s+name\s*=\s*\"?([^\"/>]+?)\"?\s*/>", refs):
            full += " " + named.get(m.group(1).strip(), "")
        a, asrc = announcement(full, eff)
        reason = re.sub(r"\[\[([^\]|]+\|)?([^\]]+)\]\]", r"\2", c[5])
        reason = re.sub(r"<ref.*", "", reason, flags=re.S).strip()
        for kind, tc, nc in (("add", 1, 2), ("del", 3, 4)):
            tk = ticker_of(c[tc])
            if not tk:
                continue
            tgt, txt = link_and_text(c[nc])
            ev.append({"type": kind, "ticker_hist": tk, "name": txt, "link": tgt, "E": eff, "A": a,
                       "A_src": asrc if a else "none", "A_note": "" if a else asrc, "reason": reason,
                       "source": "wiki", "row": n})
    return ev


def fja_events():
    d = pd.read_csv(os.path.join(RAW, "github", "hist_components.csv"))
    dates = [datetime.strptime(x, "%Y-%m-%d").date() for x in d["date"]]
    sets = [set(t.split(",")) for t in d["tickers"]]
    ev = []
    for i in range(1, len(sets)):
        for tk in sorted(sets[i] - sets[i - 1]):
            ev.append({"type": "add", "ticker_hist": tk, "E": dates[i]})
        for tk in sorted(sets[i - 1] - sets[i]):
            ev.append({"type": "del", "ticker_hist": tk, "E": dates[i]})
    return ev, dates[-1]


def sp400_removals():
    text = open(os.path.join(RAW, "wikipedia", "sp400_raw.txt")).read()
    i = text.find("==Selected past and announced changes")
    tab = table(text[i:], 'id="changes"')
    out = []
    for r in tab.split("\n|-")[3:]:
        c = cells_of(r)
        if len(c) < 5:
            continue
        eff = parse_date(c[0])
        tk = ticker_of(c[3])
        tgt, _ = link_and_text(c[4])
        if eff and (tk or tgt):
            out.append({"E": eff, "ticker": tk, "link": tgt})
    return out


def yahoo_symbol(tk):
    return tk.replace(".", "-").upper()


GENERIC = {"inc", "corp", "corporation", "company", "co", "the", "group", "holdings", "holding", "plc", "ltd",
           "limited", "class", "international", "and", "of", "trust", "new", "american", "america", "first", "energy",
           "financial",
           "bank", "bancorp", "health", "healthcare", "systems", "technologies", "technology", "industries", "services",
           "resources", "global", "united", "national", "general", "communications", "brands", "realty", "properties",
           "capital", "partners", "entertainment", "pharmaceuticals", "solutions", "data", "networks", "devices", "us",
           "set", "join", "sp", "500", "400", "600", "midcap", "smallcap", "others", "index", "indices", "to", "in"}


def prn_timing(ev):
    """When could a trader first act on an addition? (PLAN.md amendment, Nov 30 ~20:05.)

    A PR Newswire copy of S&P DJI's release that matches the addition (released within 3 days of A, or within 45
    days before E when Wikipedia gives no A; the company's distinctive name word or its ticker in the title or
    summary) gives the date and New York time. Released before 9:30 am -> T1 is that day's open; otherwise the next
    trading day. Unmatched additions keep the plan's rule (announced after the close: T1 = the next trading day)."""
    p = os.path.join(HERE, "prn_releases.csv")
    ev["A_wiki"] = ev["A"]
    ev["A_time"] = ""
    ev["T1_rule"] = ""
    ev["prn_title"] = ""
    if not os.path.exists(p):
        return ev
    prn = pd.read_csv(p)
    prn["d"] = [datetime.strptime(x, "%Y-%m-%d").date() for x in prn["date"]]
    prn["text"] = (prn["title"].fillna("") + " " + prn["summary"].fillna("")).str.lower()
    for i, e in ev.iterrows():
        if e["type"] != "add" or e["source"] == "fja":
            continue
        words = [w for w in re.findall(r"[a-z0-9&]+", str(e["name"]).lower()) if w not in GENERIC and len(w) >= 3]
        if not words:
            continue
        has_a = isinstance(e["A"], date)
        lo, hi = ((e["A"] - timedelta(days=3), e["A"] + timedelta(days=3)) if has_a else
                  (e["E"] - timedelta(days=45), e["E"]))
        tk = str(e["ticker_hist"]).lower()

        def named(t):
            return (any(re.search(rf"\b{re.escape(w)}\b", t) for w in words[:1]) or
                    bool(re.search(rf"(nyse|nasdaq|nasd)[^)]{{0,12}}:\s*{re.escape(tk)}\)", t)))

        c = prn[(prn["d"] >= lo) & (prn["d"] <= hi) & (prn["d"] <= e["E"])]
        hit = c[[named(t) for t in c["text"]]]
        # an earlier first announcement (Wikipedia sometimes cites the follow-up release): within 45 days before E,
        # the company named in the title and the title about joining the S&P 500 (amendment, Nov 30 ~20:50)
        early = prn[(prn["d"] >= e["E"] - timedelta(days=45)) & (prn["d"] < lo)]
        early = early[[named(t.lower()) and bool(re.search(r"(?:Join|Added to) (?:the )?S&P 500", t))
                       for t in early["title"].fillna("")]]
        hit = pd.concat([early, hit])
        if hit.empty:
            continue
        h = hit.sort_values(["d", "time_et"]).iloc[0]
        ev.at[i, "A"] = h["d"]
        ev.at[i, "A_time"] = h["time_et"]
        hh, mm = (int(x) for x in h["time_et"].split(":"))
        ev.at[i, "T1_rule"] = "prn_before_open" if (hh, mm) < (9, 30) else "prn_after_open"
        ev.at[i, "prn_title"] = h["title"][:90]
        if not has_a:
            ev.at[i, "A_src"] = "prn"
            ev.at[i, "A_note"] = ""
    ev.loc[(ev["T1_rule"] == "") & ev["A"].notna() & (ev["type"] == "add"), "T1_rule"] = "assumed_after_close"
    return ev


def main():
    sp500 = json.load(open(os.path.join(RAW, "wikipedia", "sp500_wikitext.json")))["parse"]["wikitext"]
    sp400 = open(os.path.join(RAW, "wikipedia", "sp400_raw.txt")).read()
    sp600 = open(os.path.join(RAW, "wikipedia", "sp600_raw.txt")).read()
    pool = member_list(sp500, "SP500") + member_list(sp400, "SP400") + member_list(sp600, "SP600")
    pool_df = pd.DataFrame(pool).drop_duplicates("ticker")
    by_link = {norm(p["link"]): p for p in pool}
    by_ticker = {p["ticker"]: p for p in pool}

    wev = wiki_events()
    fev, fja_end = fja_events()
    rem400 = sp400_removals()

    # merge fja into Wikipedia: same type and ticker, E within 10 calendar days
    used = set()
    rows = []
    for e in wev:
        for k, f in enumerate(fev):
            if k in used or f["type"] != e["type"] or f["ticker_hist"] != e["ticker_hist"]:
                continue
            if abs((f["E"] - e["E"]).days) <= 10:
                used.add(k)
                e["source"] = "both"
                e["E_fja"] = f["E"]
                break
        rows.append(e)
    for k, f in enumerate(fev):
        if k not in used:
            rows.append({**f, "name": "", "link": "", "A": None, "A_src": "none", "A_note": "fja_only",
                         "reason": "", "source": "fja", "row": -1})
    ev = pd.DataFrame(rows)

    # today's ticker and sector: the company's Wikipedia link matched to a current list, else the historical ticker
    yt, sec, idx, how = [], [], [], []
    for _, e in ev.iterrows():
        p = by_link.get(norm(e["link"])) if e["link"] else None
        if p is not None:
            yt.append(yahoo_symbol(p["ticker"]))
            sec.append(p["sector"])
            idx.append(p["index"])
            how.append("link")
            continue
        p = by_ticker.get(e["ticker_hist"])
        if p is not None and (not e["link"] or e["source"] == "fja"):
            yt.append(yahoo_symbol(p["ticker"]))
            sec.append(p["sector"])
            idx.append(p["index"])
            how.append("ticker")
        else:
            yt.append(yahoo_symbol(e["ticker_hist"]))
            sec.append("")
            idx.append("")
            how.append("hist")
    ev["yahoo"] = yt
    ev["sector"] = sec
    ev["now_in"] = idx
    ev["map"] = how

    # moved up from the S&P 400 (Wikipedia's S&P 400 change table, 2012 on): descriptive split only
    f400 = []
    for _, e in ev.iterrows():
        hit = False
        if e["type"] == "add":
            for r in rem400:
                same = (r["ticker"] and r["ticker"] == e["ticker_hist"]) or (
                    r["link"] and e["link"] and norm(r["link"]) == norm(e["link"]))
                if same and abs((r["E"] - e["E"]).days) <= 30:
                    hit = True
                    break
        f400.append(hit)
    ev["from400"] = ev["type"].eq("add") & pd.Series(f400)
    ev["corp_action"] = ev["reason"].fillna("").map(lambda s: bool(CORP.search(s)))
    ev.loc[ev["source"] == "fja", "corp_action"] = False
    ev = prn_timing(ev)
    ev = ev.sort_values(["E", "type", "ticker_hist"]).reset_index(drop=True)
    ev.insert(0, "event_id", [f"{r.type}-{r.E:%Y%m%d}-{r.ticker_hist}" for r in ev.itertuples()])
    dup = ev["event_id"].duplicated(keep=False)
    if dup.any():
        ev.loc[dup, "event_id"] = ev.loc[dup, "event_id"] + "-" + ev.loc[dup].groupby("event_id").cumcount().astype(str)
    ev["year"] = pd.to_datetime(ev["E"]).dt.year
    cols = ["event_id", "type", "E", "A", "A_src", "A_note", "A_wiki", "A_time", "T1_rule", "prn_title", "ticker_hist",
            "yahoo", "name", "link", "sector", "now_in", "map", "from400", "corp_action", "source", "E_fja", "reason",
            "year"]
    ev[cols].to_csv(os.path.join(HERE, "events.csv"), index=False)
    pool_df["yahoo"] = pool_df["ticker"].map(yahoo_symbol)
    pool_df[["yahoo", "ticker", "name", "link", "sector", "index"]].to_csv(os.path.join(HERE, "pool.csv"), index=False)
    tick = sorted(set(ev.loc[ev["E"] >= date(1996, 1, 1), "yahoo"]) | set(pool_df["yahoo"]) |
                  {"SPY", "BTC-USD", "SOL-USD"})
    with open(os.path.join(HERE, "tickers.txt"), "w") as f:
        f.write("\n".join(tick) + "\n")

    # summary (metadata only)
    print("fja ends", fja_end, "| pool", len(pool_df), "| events", len(ev), "| tickers", len(tick))
    w = ev[ev["source"] != "fja"]
    print("wiki events by type/A_src:\n", w.groupby(["type", "A_src"]).size())
    print("A notes:", w.loc[w["A_src"] == "none", "A_note"].value_counts().to_dict())
    print("sources:", ev.groupby(["type", "source"]).size().to_dict())
    print("from400 adds:", int(ev["from400"].sum()))
    print("map:", ev["map"].value_counts().to_dict())


if __name__ == "__main__":
    main()
