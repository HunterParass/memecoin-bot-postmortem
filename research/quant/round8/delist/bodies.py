"""Read a downloaded Binance CMS article body (JSON node tree or HTML) as plain text."""
import html
import json
import re


def _walk(node):
    if not isinstance(node, dict):
        return ""
    s = node.get("text", "") if node.get("node") == "text" else ""
    for c in node.get("child") or []:
        s += _walk(c)
    if node.get("tag") in ("p", "li", "h1", "h2", "h3", "h4", "tr", "br", "td", "div"):
        s += "\n"
    return s


def body_text(body):
    if not body:
        return ""
    b = body.strip()
    if b.startswith("{"):
        try:
            t = _walk(json.loads(b))
        except ValueError:
            t = b
    else:
        t = re.sub(r"(?i)<br\s*/?>|</p>|</li>|</tr>|</h\d>", "\n", b)
        t = re.sub(r"<[^>]+>", " ", t)
    t = html.unescape(t).replace("\xa0", " ")
    t = re.sub(r"[ \t]+", " ", t)
    return re.sub(r"\n\s*\n+", "\n", t)


def load(path):
    d = json.load(open(path, encoding="utf-8"))
    return d, body_text(d.get("body"))
