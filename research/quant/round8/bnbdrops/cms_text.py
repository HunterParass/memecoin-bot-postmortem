"""Turn the downloaded announcement bodies (Binance CMS JSON trees) into plain text, one JSON line per article.

Usage: python -I cms_text.py <scratch>/cms   -> writes <scratch>/cms/articles.jsonl
"""
import glob
import html
import json
import os
import sys

BLOCK = {"p", "div", "li", "tr", "h1", "h2", "h3", "h4", "h5", "br", "table", "ul", "ol"}


def walk(node, out):
    if isinstance(node, list):
        for x in node:
            walk(x, out)
        return
    if not isinstance(node, dict):
        return
    if node.get("node") == "text":
        out.append(html.unescape(node.get("text", "")).replace("\xa0", " "))
        return
    tag = node.get("tag")
    if tag in ("td", "th"):
        out.append(" | ")
    walk(node.get("child", []), out)
    if tag in BLOCK:
        out.append("\n")


def to_text(body):
    try:
        tree = json.loads(body)
    except (TypeError, ValueError):
        return str(body or "")
    out = []
    walk(tree, out)
    lines = [" ".join(x.split()) for x in "".join(out).split("\n")]
    return "\n".join(x for x in lines if x)


def main(d):
    titles = {}
    for fn in glob.glob(os.path.join(d, "list_*.json")):
        for a in json.load(open(fn, encoding="utf-8")):
            titles[a["code"]] = a
    rows = []
    for fn in sorted(glob.glob(os.path.join(d, "detail", "*.json"))):
        dd = json.load(open(fn, encoding="utf-8")).get("data") or {}
        code = os.path.basename(fn)[:-5]
        a = titles.get(code, {})
        rows.append({"code": code, "title": dd.get("title") or a.get("title"), "releaseDate": a.get("releaseDate"),
                     "publishDate": dd.get("publishDate"), "text": to_text(dd.get("body"))})
    rows.sort(key=lambda r: r["releaseDate"] or 0)
    with open(os.path.join(d, "articles.jsonl"), "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("wrote", len(rows))


if __name__ == "__main__":
    main(sys.argv[1])
