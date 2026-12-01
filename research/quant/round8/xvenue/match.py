"""Find candidate pairs from titles, rules text and dates only (PLAN.md section 4). Reads no price and no outcome.

    python -I match.py sports --kalshi <kalshi_list> --poly <poly_list> --out <scratch>/match
        Sports winners by the entity rule: same league, game date within 1 day, the same two teams or players (team
        codes from the Kalshi ticker and the Polymarket slug, names from titles and rules); one pair per game.
        Writes sports_pairs.csv.
    python -I match.py text --kalshi <kalshi_list> --poly <poly_list> --out <scratch>/match
        Everything else: TF-IDF cosine of the normalised titles among markets whose scheduled ends are within 7 days,
        top 3 a Kalshi market at cosine >= 0.30. Writes text_candidates.csv for the hand check.

Both read only <kalshi_list>/markets.jsonl and <poly_list>/markets_*.jsonl (metadata; the sealed outcome files are
never opened here).
"""
import argparse
import csv
import glob
import json
import os
import re
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import DAY, ts  # noqa: E402

GAMES = {"KXNFLGAME": ["NFL"], "KXNBAGAME": ["NBA"], "KXMLBGAME": ["MLB"], "KXNHLGAME": ["NHL"],
         "KXNCAAFGAME": ["NCAAF", "College Football", "CFB"], "KXNCAAMBGAME": ["NCAAB", "College Basketball", "CBB"],
         "KXWNBAGAME": ["WNBA"], "KXEPLGAME": ["EPL", "Premier League"], "KXUCLGAME": ["UCL", "Champions League"],
         "KXLALIGAGAME": ["La Liga", "LaLiga"], "KXSERIEAGAME": ["Serie A"], "KXBUNDESLIGAGAME": ["Bundesliga"],
         "KXLIGUE1GAME": ["Ligue 1"], "KXMLSGAME": ["MLS"], "KXWCGAME": ["FIFA World Cup", "World Cup"],
         "KXATPMATCH": ["ATP"], "KXWTAMATCH": ["WTA"], "KXUFCFIGHT": ["UFC"]}
SLUG_LEAGUE = {"nfl": "KXNFLGAME", "nba": "KXNBAGAME", "mlb": "KXMLBGAME", "nhl": "KXNHLGAME", "cfb": "KXNCAAFGAME",
               "cbb": "KXNCAAMBGAME", "wnba": "KXWNBAGAME", "epl": "KXEPLGAME", "ucl": "KXUCLGAME",
               "lal": "KXLALIGAGAME", "sea": "KXSERIEAGAME", "bun": "KXBUNDESLIGAGAME", "fl1": "KXLIGUE1GAME",
               "mls": "KXMLSGAME", "atp": "KXATPMATCH", "wta": "KXWTAMATCH", "ufc": "KXUFCFIGHT"}
SOCCER = {"KXEPLGAME", "KXUCLGAME", "KXLALIGAGAME", "KXSERIEAGAME", "KXBUNDESLIGAGAME", "KXLIGUE1GAME", "KXMLSGAME",
          "KXWCGAME"}
INDIVIDUAL = {"KXATPMATCH", "KXWTAMATCH", "KXUFCFIGHT"}
MONTHS = {m: i + 1 for i, m in enumerate(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV",
                                          "DEC"])}


def frame800(folder):
    """The 800 most-traded series of the frame (PLAN.md amendment of Nov 30 ~19:35), from the series list saved as
    <scratch>/explore/series_vol.json next to the Kalshi listing folder."""
    from list_kalshi import frame
    path = os.path.join(os.path.dirname(os.path.abspath(folder)), "explore", "series_vol.json")
    series = json.load(open(path))["series"]
    return {s["ticker"] for s in sorted(frame(series), key=lambda s: -float(s["volume_fp"]))[:800]}


def load_kalshi(folder):
    """One row a ticker (a market listed by both endpoints keeps its historical row); the 800 most-traded series."""
    rows = {}
    keep = frame800(folder)
    for x in open(os.path.join(folder, "markets.jsonl")):
        m = json.loads(x)
        if m["series"] not in keep:
            continue
        if m["ticker"] not in rows or m["source"] == "hist":
            rows[m["ticker"]] = m
    return list(rows.values())


SHORT_CRYPTO = re.compile(r"up or down|\d{1,2}(?::\d\d)?\s*(?:am|pm)\s*(?:-|to)\s*\d{1,2}", re.I)


def load_poly(folder, want=None, desc=True, ids=None):
    """Binary Polymarket markets, one row an id. `want(row)` filters, `desc=False` drops the rules text (memory),
    `ids` keeps only those ids."""
    seen, out = set(), []
    for p in sorted(glob.glob(os.path.join(folder, "markets_*.jsonl"))):
        for x in open(p):
            r = json.loads(x)
            if r["id"] in seen or (ids is not None and r["id"] not in ids):
                continue
            seen.add(r["id"])
            if want is not None and not want(r):
                continue
            try:
                r["_outcomes"] = json.loads(r.get("outcomes") or "[]")
                r["_tokens"] = json.loads(r.get("clobTokenIds") or "[]")
            except ValueError:
                continue
            if len(r["_outcomes"]) != 2 or len(r["_tokens"]) != 2:
                continue
            if not desc:
                r["description"] = ""
            out.append(r)
    return out


def norm(s):
    s = (s or "").lower().replace("&", " and ")
    s = re.sub(r"(\d),(\d{3})", r"\1\2", s)
    s = re.sub(r"(\d),(\d{3})", r"\1\2", s)
    s = re.sub(r"\$(\d)", r"\1", s)
    s = re.sub(r"(\d+(?:\.\d+)?)\s*k\b", lambda m: str(int(float(m.group(1)) * 1000)), s)
    s = re.sub(r"[^a-z0-9.%]+", " ", s)
    s = re.sub(r"(?<!\d)\.|\.(?!\d)", " ", s)
    s = re.sub(r"(\d+)\s*(?:bps|basis points?|bp)\b", r"\1bps", s)
    for pat, rep in SYN:
        s = re.sub(pat, rep, s)
    return re.sub(r"\s+", " ", s).strip()


SYN = [(r"\bfederal reserve\b|\bfomc\b", "fed"), (r"\b(?:decrease[sd]?|lowers?|cuts?|reduces?|reduction)\b", "cut"),
       (r"\b(?:increase[sd]?|raises?|hikes?)\b", "hike"),
       (r"\b(?:no change|maintains?|holds?|pause[sd]?|unchanged)\b", "hold"),
       (r"\bgop\b", "republican"), (r"\bdems?\b", "democrat"), (r"\bdemocratic\b", "democrat"),
       (r"\bpresidential\b", "president"), (r"\belection\b", "elect"), (r"\bwins?\b|\bwinner\b", "win")]


def nums(s):
    return sorted(set(re.findall(r"\d+(?:\.\d+)?", norm(s))))


def kalshi_game_date(event_ticker):
    """'KXNBAGAME-26MAR19MILUTA' -> date(2026, 3, 19) (the local game date in the ticker)."""
    m = re.match(r"^[A-Z0-9]+-(\d\d)([A-Z]{3})(\d\d)", event_ticker or "")
    if not m or m.group(2) not in MONTHS:
        return None
    try:
        return datetime(2000 + int(m.group(1)), MONTHS[m.group(2)], int(m.group(3)), tzinfo=timezone.utc).date()
    except ValueError:
        return None


def words(s):
    return set(re.findall(r"[a-z]{3,}", (s or "").lower()))


# ---- sports ----------------------------------------------------------------------------------------------------
DROP = {"the", "fc", "cf", "afc", "sc", "club", "de", "and"}


def names(s):
    return {w for w in words(s) if w not in DROP}


def full_name_of(outcome, desc):
    """From 'If the Minnesota Wild win, ... resolve to "Wild"', the words of the full name behind an outcome."""
    for m in re.finditer(r"[Ii]f (?:the )?([A-Z][\w.'&-]*(?: [A-Z0-9][\w.'&-]*){0,4}) win", desc or ""):
        if names(outcome) and names(outcome) <= names(m.group(1)):
            return names(m.group(1))
    return set()


def sports(a):
    K = [m for m in load_kalshi(a.kalshi) if m["series"] in GAMES and m["kind"] == a.kind]
    league_tags = {t for v in GAMES.values() for t in v}
    P = load_poly(a.poly, want=lambda r: bool(set(r.get("tags") or []) & league_tags) or (
        r.get("slug") or "").split("-")[0] in SLUG_LEAGUE)
    events = defaultdict(list)
    for m in K:
        events[(m["series"], m["event_ticker"])].append(m)
    # Polymarket game markets by league tag and local game date (UTC - 5 h)
    pidx = defaultdict(list)
    for p in P:
        tags = set(p.get("tags") or [])
        smt = p.get("sportsMarketType")
        if smt and smt != "moneyline":
            continue
        start = ts(p.get("gameStartTime")) or ts(p.get("event_start")) or ts(p.get("endDate"))
        if start is None:
            continue
        local = (datetime.fromtimestamp(start, timezone.utc) - timedelta(hours=5)).date()
        pre = (p.get("slug") or "").split("-")[0]
        for ser, nm in GAMES.items():
            if (tags & set(nm)) or SLUG_LEAGUE.get(pre) == ser:
                pidx[(ser, local)].append(p)
    out, seen_p = [], set()
    for (ser, ev), ms in sorted(events.items()):
        d = kalshi_game_date(ev)
        if d is None:
            continue
        teams = [m for m in ms if m["ticker"].split("-")[-1] not in ("TIE", "DRAW")]
        if len(teams) != 2:
            continue
        cands = []
        for dd in (d, d - timedelta(days=1), d + timedelta(days=1)):
            cands += [p for p in pidx.get((ser, dd), []) if p["id"] not in seen_p]
        if ser in SOCCER:
            # one pair a game: the team listed first in Kalshi's title, against Polymarket's "Will <team> win on <date>"
            first = sorted(teams, key=lambda m: (m.get("title") or "").find(m.get("yes_sub_title") or "~") % 999)[0]
            other = teams[1] if first is teams[0] else teams[0]
            fw, ow = names(first.get("yes_sub_title")), names(other.get("yes_sub_title"))
            sel = []
            for p in cands:
                if p["_outcomes"][0].lower() != "yes" or "draw" in p["question"].lower():
                    continue
                gw = names(p.get("groupItemTitle") or "")
                ctx = names(p.get("event_title")) | names(p.get("description")) | names(p.get("slug"))
                if gw and fw and (fw <= gw or gw <= fw) and ow and (ow <= ctx) and d.isoformat() in (
                        p["question"] + (p.get("slug") or "")):
                    sel.append(p)
            if len(sel) == 1:
                seen_p.add(sel[0]["id"])
                out.append(row_sport(ser, first, sel[0], 0, len(sel), "soccer"))
            continue
        sel = []
        for p in cands:
            if p["_outcomes"][0].lower() == "yes":
                continue
            ctx = names(p["question"]) | names(p.get("description")) | names(p.get("slug")) | names(
                p.get("event_title"))
            slug = (p.get("slug") or "").lower().split("-")
            hits = 0
            for m in teams:
                code = m["ticker"].split("-")[-1].lower()
                nm = names(m.get("yes_sub_title"))
                if (ser not in INDIVIDUAL and code in slug) or (nm and nm <= ctx) or (
                        ser in INDIVIDUAL and nm and (nm & names(" ".join(p["_outcomes"])))):
                    hits += 1
            if hits == 2:
                sel.append(p)
        if len(sel) > 1:
            # a series of games between the same two teams on consecutive days: keep the one on Kalshi's date
            same = [p for p in sel if d.isoformat() in (p.get("slug") or "") or (datetime.fromtimestamp(
                ts(p.get("gameStartTime")) or 0, timezone.utc) - timedelta(hours=5)).date() == d]
            sel = same
        if len(sel) != 1:
            continue
        p = sel[0]
        side_m, how = None, ""
        for m in teams:
            nm = names(m.get("yes_sub_title"))
            o0 = names(p["_outcomes"][0])
            full = full_name_of(p["_outcomes"][0], p.get("description"))
            if nm and ((nm & o0) or (full and nm <= full)):
                side_m, how = m, "name"
        if side_m is None and ser not in INDIVIDUAL:
            slug = (p.get("slug") or "").lower().split("-")
            codes = [m["ticker"].split("-")[-1].lower() for m in teams]
            pos = [slug.index(c) if c in slug else 99 for c in codes]
            if max(pos) < 99:
                side_m, how = (teams[0] if pos[0] < pos[1] else teams[1]), "slug order"
        if side_m is None:
            continue
        seen_p.add(p["id"])
        out.append(row_sport(ser, side_m, p, 0, len(sel), how))
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "sports_pairs.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys()) if out else ["family"])
        w.writeheader()
        w.writerows(out)
    print("kalshi game events", len(events), "pairs", len(out))


def row_sport(ser, m, p, p_side, n_cands, how="name"):
    return {"family": "game:" + ser, "category": "sports", "k_ticker": m["ticker"], "k_event": m["event_ticker"],
            "k_yes": m.get("yes_sub_title"), "k_title": m.get("title"), "p_id": p["id"], "p_question": p["question"],
            "p_outcome": p["_outcomes"][p_side], "p_other": p["_outcomes"][1 - p_side], "p_side": p_side,
            "p_slug": p.get("slug"), "n_cands": n_cands, "how": how,
            "k_rules": (m.get("rules_primary") or "")[:220], "p_desc": (p.get("description") or "")[:220]}


# ---- everything else -------------------------------------------------------------------------------------------
def text(a):
    from sklearn.feature_extraction.text import TfidfVectorizer
    K = [m for m in load_kalshi(a.kalshi) if m["series"] not in GAMES and m["kind"] == a.kind]
    P = load_poly(a.poly, desc=False, want=lambda r: not r.get("sportsMarketType") and not SHORT_CRYPTO.search(
        r.get("question") or ""))
    kt = [norm(" ".join(x for x in [m.get("title"), m.get("yes_sub_title"), m.get("subtitle")] if x)) for m in K]
    pt = [norm(" ".join(x for x in [p["question"], p.get("groupItemTitle"), p.get("event_title")] if x)) for p in P]
    vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=2, stop_words="english")
    vec.fit(kt + pt)
    KX, PX = vec.transform(kt), vec.transform(pt)
    kend = [ts(m.get("expected_expiration_time")) or ts(m.get("close_time")) for m in K]
    pend = [ts(p.get("endDate")) for p in P]
    byday = defaultdict(list)
    for j, e in enumerate(pend):
        if e is not None:
            byday[int(e // DAY)].append(j)
    kday = defaultdict(list)
    for i, e in enumerate(kend):
        if e is not None:
            kday[int(e // DAY)].append(i)
    rows = []
    for d, ki in sorted(kday.items()):
        pj = [j for dd in range(d - 7, d + 8) for j in byday.get(dd, [])]
        if not pj:
            continue
        sim = (KX[ki] @ PX[pj].T).toarray()
        for r, i in enumerate(ki):
            order = sim[r].argsort()[::-1][:3]
            for c in order:
                s = sim[r, c]
                if s < 0.30:
                    break
                p, m = P[pj[c]], K[i]
                rows.append({"cand": f"c{len(rows)}", "score": round(float(s), 3), "k_ticker": m["ticker"],
                             "k_event": m["event_ticker"], "k_series": m["series"], "k_cat": m["category"],
                             "k_title": m.get("title"), "k_yes": m.get("yes_sub_title"),
                             "k_end": (m.get("expected_expiration_time") or m.get("close_time") or "")[:16],
                             "p_id": p["id"], "p_event": p.get("event_id"), "p_question": p["question"],
                             "p_group": p.get("groupItemTitle"), "p_event_title": p.get("event_title"),
                             "p_end": (p.get("endDate") or "")[:16], "p_outcomes": "|".join(p["_outcomes"]),
                             "k_nums": " ".join(nums(kt[i])), "p_nums": " ".join(nums(pt[pj[c]]))})
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "text_candidates.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print("kalshi markets", len(K), "poly markets", len(P), "candidates", len(rows),
          "kalshi events", len({r["k_event"] for r in rows}))


def family_of(series):
    if re.match(r"KX(HIGH|LOW|RAIN|SNOW)", series):
        return "weather"
    if "MENTION" in series or series in ("KXTRUMPSAY", "KXTRUTHSOCIAL"):
        return "mention"
    return "other"


CITY = {"NY": r"new york|nyc", "CHI": r"chicago", "MIA": r"miami", "SFO": r"san francisco", "ATL": r"atlanta",
        "AUS": r"austin", "DEN": r"denver", "SEA": r"seattle", "LAX": r"los angeles|\bla\b", "BOS": r"boston",
        "DAL": r"dallas", "HOU": r"houston", "PHIL": r"philadelphia", "MIN": r"minneapolis", "DC": r"washington|\bdc\b",
        "LV": r"las vegas", "SATX": r"san antonio", "NOLA": r"new orleans", "PHX": r"phoenix", "OKC": r"oklahoma"}


def same_city(series, question):
    """Weather: the Kalshi series' city must be the one in the Polymarket question, and both the high (or low)."""
    m = re.match(r"KX(HIGH|LOW)T?(.+)$", series)
    if not m or m.group(2) not in CITY:
        return False
    q = question.lower()
    kind_ok = ("highest" in q) if m.group(1) == "HIGH" else ("lowest" in q)
    return kind_ok and re.search(CITY[m.group(2)], q) is not None


def shortlist(a):
    """The automatic filter before the hand check (PLAN.md amendment): each Kalshi market's best candidate, kept when
    it is also that Polymarket market's best Kalshi market, scores >= 0.5, the scheduled ends are within 2 days, and
    the numbers in the two titles agree (years aside). Then a random sample by family for the hand check."""
    rows = list(csv.DictReader(open(os.path.join(a.out, "text_candidates.csv"))))
    bestk, bestp = {}, {}
    for r in rows:
        s = float(r["score"])
        if r["k_ticker"] not in bestk or s > float(bestk[r["k_ticker"]]["score"]):
            bestk[r["k_ticker"]] = r
        if r["p_id"] not in bestp or s > float(bestp[r["p_id"]]["score"]):
            bestp[r["p_id"]] = r
    out = []
    for k, r in bestk.items():
        if bestp[r["p_id"]]["k_ticker"] != k or float(r["score"]) < 0.5:
            continue
        ke, pe = ts(r["k_end"] + ":00Z"), ts(r["p_end"] + ":00Z")
        if ke is None or pe is None or abs(ke - pe) > 2 * DAY:
            continue
        kn = {x for x in r["k_nums"].split() if not re.fullmatch(r"202[3-7]", x)}
        pn = {x for x in r["p_nums"].split() if not re.fullmatch(r"202[3-7]", x)}
        if kn != pn:
            continue
        r["family_group"] = family_of(r["k_series"])
        if r["family_group"] == "weather" and not same_city(r["k_series"], r["p_question"]):
            continue
        out.append(r)
    out.sort(key=lambda r: r["k_ticker"])
    with open(os.path.join(a.out, "shortlist.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
        w.writeheader()
        w.writerows(out)
    from collections import Counter
    print("shortlist", len(out), Counter(r["family_group"] for r in out))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["sports", "text", "shortlist"])
    ap.add_argument("--kalshi", required=True)
    ap.add_argument("--poly", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--kind", default="hist", choices=["hist", "open"])
    a = ap.parse_args()
    {"sports": sports, "text": text, "shortlist": shortlist}[a.mode](a)


if __name__ == "__main__":
    main()
