"""Article metadata only (no page views): which candidate titles exist, where they redirect, whether they are
disambiguation pages, their first sentence, and (for the kept articles) the titles each article has had.

  python -I articles.py resolve   -> resolve.json      (all candidates; read by hand to apply PLAN.md's rule)
  python -I articles.py moves     -> article_map.json  (kept coins: article, its page moves, former titles)

Titles containing a blocked word (common.blocked) are dropped entirely: never written, never fetched.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I leaves the script's folder off the path
from coins import CANDIDATES  # noqa: E402
from common import HERE, blocked, dump, load, safe_title, wiki_api  # noqa: E402

# The keep/drop decision per coin is in decisions.json (made by hand from resolve.json and PLAN.md's rule).


def resolve():
    titles = sorted({t for c in CANDIDATES for t in c[3]})
    out = {}
    for i in range(0, len(titles), 20):
        chunk = titles[i:i + 20]
        r = wiki_api({"action": "query", "titles": "|".join(chunk), "redirects": "1",
                      "prop": "pageprops|extracts|info", "exintro": "1", "explaintext": "1",
                      "exsentences": "1", "exlimit": "max", "ppprop": "disambiguation"})
        q = r["query"]
        norm = {n["from"]: n["to"] for n in q.get("normalized", [])}
        redir = {n["from"]: n["to"] for n in q.get("redirects", [])}
        pages = {p["title"]: p for p in q["pages"]}
        for t in chunk:
            cur = norm.get(t, t)
            chain = [cur]
            while cur in redir and len(chain) < 5:
                cur = redir[cur]
                chain.append(cur)
            p = pages.get(cur, {})
            out[t] = {
                "exists": bool(p) and not p.get("missing", False),
                "final": safe_title(cur),
                "via_redirect": len(chain) > 1,
                "disambiguation": "disambiguation" in p.get("pageprops", {}),
                "first_sentence": safe_title(" ".join((p.get("extract") or "").split())[:300]),
                "length": p.get("length"),
            }
    res = []
    for coin, spot, perp, tt in CANDIDATES:
        res.append({"coin": coin, "tried": {t: out[t] for t in tt}})
    dump({"note": "Wikipedia page metadata only (no views). first_sentence is the article's opening sentence.",
          "candidates": res}, HERE / "resolve.json")
    print(f"resolved {len(titles)} titles for {len(CANDIDATES)} candidates")


MOVE = re.compile(r"moved (?:page )?\[\[([^\]]+)\]\] to \[\[([^\]]+)\]\]")
OTHER_NS = re.compile(r"^(Draft|User|Wikipedia|Talk|Template|Category|Portal|Help|File|Module):", re.I)


def history(title, since="2017-06-01T00:00:00Z"):
    """Every revision's timestamp and edit summary of a page since the views window opens (metadata only),
    oldest first. Moves before then do not matter: views are read from Jun 1, 2017."""
    revs, cont = [], {}
    while True:
        r = wiki_api(dict({"action": "query", "titles": title, "prop": "revisions", "rvprop": "timestamp|comment",
                           "rvlimit": "max", "rvdir": "newer", "rvstart": since}, **cont))
        for p in r["query"]["pages"]:
            assert p["title"] == title, (p["title"], title)
            revs += [(x["timestamp"], x.get("comment", "")) for x in p.get("revisions", [])]
        if "continue" not in r:
            return revs
        cont = r["continue"]


def moves():
    """For each kept article: the titles it has had (page moves found in its own history) and when it moved.
    Views are later summed over the current title (from the day it became the title) and each former main-namespace
    title (while it was the title; afterwards only if it still redirects to the article)."""
    dec = load(HERE / "decisions.json")["decisions"]
    out = {}
    for coin, d in dec.items():
        art = d.get("article")
        if not art:
            continue
        revs = history(art)
        mv = [(ts, a, b) for ts, c in revs for a, b in MOVE.findall(c)]
        chain, todo = {art}, [art]
        events = []
        while todo:  # follow moves into the article's titles, newest names back to the oldest
            t = todo.pop()
            for ts, a, b in mv:
                if b == t and (ts, a, b) not in events:
                    events.append((ts, a, b))
                    if a not in chain:
                        chain.add(a)
                        todo.append(a)
        events.sort()
        out[coin] = {"article": art, "first_revision_since_2017_06": revs[0][0] if revs else None,
                     "n_revisions_since_2017_06": len(revs),
                     "moves": [{"time": ts, "from": a, "to": b} for ts, a, b in events]}
        print(coin, len(revs), "revisions,", len(events), "moves", flush=True)
    # does each former main-namespace title still redirect to the article today?
    former = sorted({m["from"] for v in out.values() for m in v["moves"] if not OTHER_NS.match(m["from"])})
    now = {}
    for i in range(0, len(former), 40):
        chunk = former[i:i + 40]
        r = wiki_api({"action": "query", "titles": "|".join(chunk), "redirects": "1"})
        q = r["query"]
        norm = {n["from"]: n["to"] for n in q.get("normalized", [])}
        redir = {n["from"]: n["to"] for n in q.get("redirects", [])}
        for t in chunk:
            cur = norm.get(t, t)
            n = 0
            while cur in redir and n < 5:
                cur, n = redir[cur], n + 1
            now[t] = cur
    dropped = 0
    for v in out.values():
        for m in v["moves"]:
            m["still_redirects_here"] = now.get(m["from"]) == v["article"]
            m["main_namespace"] = not OTHER_NS.match(m["from"])
        keep = [m for m in v["moves"] if not (blocked(m["from"]) or blocked(m["to"]))]
        dropped += len(v["moves"]) - len(keep)
        v["moves"] = keep
        assert not blocked(v["article"])
    dump({"note": "Kept coins: article title, its page moves (from its own revision history) and whether each "
                  "former title still redirects to it. English Wikipedia API, metadata only, read before any view.",
          "n_moves_dropped_blocked_word": dropped, "coins": out}, HERE / "article_map.json")
    print(f"{len(out)} coins; {sum(len(v['moves']) for v in out.values())} moves; {dropped} dropped")


if __name__ == "__main__":
    {"resolve": resolve, "moves": moves}[sys.argv[1]]()
