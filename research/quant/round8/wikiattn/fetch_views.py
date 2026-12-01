"""Download daily page views (English Wikipedia, all access, agent "user") for every title in article_map.json:
each kept coin's current title and its former main-namespace titles. One request per title, one at a time, at
most about 8 a minute (Wikimedia's limit for a client with a generic User-Agent is 10 a minute).

  python -I fetch_views.py            -> <scratch>/views/<COIN>__<n>.csv  (date,views), resumable
"""
import json
import os
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I leaves the script's folder off the path
from common import HERE, SCRATCH, WIKI_GAP, blocked, get, load  # noqa: E402

START, END = "20170601", "20261128"
BASE = "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user"


def titles_for(v):
    out = [v["article"]]
    for m in v["moves"]:
        if m["main_namespace"] and m["from"] not in out:
            out.append(m["from"])
    return out


def main():
    amap = load(HERE / "article_map.json")["coins"]
    d = SCRATCH / "views"
    d.mkdir(parents=True, exist_ok=True)
    jobs = [(coin, i, t) for coin, v in amap.items() for i, t in enumerate(titles_for(v))]
    print(f"{len(jobs)} titles for {len(amap)} coins", flush=True)
    for k, (coin, i, t) in enumerate(jobs):
        f = d / f"{coin}__{i}.csv"
        if f.exists():
            continue
        assert not blocked(t)
        url = f"{BASE}/{urllib.parse.quote(t.replace(' ', '_'), safe='')}/daily/{START}/{END}"
        b = get(url, gap=WIKI_GAP, ok404=True)
        rows = [] if b is None else json.loads(b).get("items", [])
        tmp = f.with_suffix(".part")
        tmp.write_text("date,views\n" + "".join(f"{r['timestamp'][:8]},{r['views']}\n" for r in rows))
        tmp.rename(f)
        print(f"{k + 1}/{len(jobs)} {coin} #{i}: {len(rows)} days", flush=True)
    print("done", flush=True)


if __name__ == "__main__":
    main()
