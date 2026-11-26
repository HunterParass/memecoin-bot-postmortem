"""Parse saved web-preview pages (fetch_preview.py) into calls: channel, post id, post time (UTC, to the second),
mint. No post text leaves this script: the output holds mints, times, channel names and counts only.

A call = a post that names a Solana mint (a base58 string that decodes to 32 bytes) in its text or in a link (a
trading site's address= / coin/ / token/ path). The first post naming a mint in a channel is the call; later posts
naming it again (brags, re-posts) are repeats, counted apart. Forwarded posts are kept and flagged (the forward's
time is when this channel posted it).

  python research/quant/round3/calls/parse_calls.py --raw SCRATCH/raw --out SCRATCH/calls.csv
"""

from __future__ import annotations

import argparse
import csv
import gzip
import html as htmlmod
import json
import re
import sys
from datetime import datetime
from pathlib import Path

B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
B58_RE = re.compile(r"(?<![1-9A-HJ-NP-Za-km-z])[1-9A-HJ-NP-Za-km-z]{32,44}(?![1-9A-HJ-NP-Za-km-z])")
WRAP = '<div class="tgme_widget_message_wrap'
KNOWN_NOT_MINTS = {
    "So11111111111111111111111111111111111111112",      # wrapped SOL
    "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",     # USDC
    "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB",     # USDT
}


def b58_32(s: str) -> bool:
    n = 0
    for ch in s:
        i = B58.find(ch)
        if i < 0:
            return False
        n = n * 58 + i
    lead = len(s) - len(s.lstrip("1"))
    return lead + (n.bit_length() + 7) // 8 == 32


def mints_in(text: str) -> list[str]:
    out = []
    for m in B58_RE.findall(text):
        if m not in KNOWN_NOT_MINTS and b58_32(m) and not m.isalpha() and m not in out:
            out.append(m)
    return out


def posts_of(page: str, channel: str) -> list[dict]:
    rows = []
    for b in page.split(WRAP)[1:]:
        pid = re.search(r'data-post="([^"/]+)/(\d+)"', b)
        if not pid:
            continue
        t = re.search(r'<time datetime="([^"]+)"', b)
        ts = datetime.fromisoformat(t.group(1)).timestamp() if t else None
        body = re.search(r'tgme_widget_message_text[^>]*>(.*?)</div>', b, re.S)
        text = htmlmod.unescape(re.sub(r"<[^>]+>", " ", body.group(1))) if body else ""
        fwd = re.search(r'tgme_widget_message_forwarded_from_name"[^>]*href="https://t.me/([^"/?]+)', b)
        found, src = [], {}
        for m in mints_in(text):
            found.append(m)
            src[m] = "text"
        for link in re.findall(r'href="([^"]+)"', b):
            link = htmlmod.unescape(link)
            if "t.me/" in link:
                continue
            host = re.sub(r"^https?://(www\.)?", "", link).split("/")[0].split("?")[0]
            for m in mints_in(link):
                if m not in src:
                    found.append(m)
                    src[m] = host
        rows.append({"channel": channel, "post_id": int(pid.group(2)), "ts": ts, "mints": found, "src": src,
                     "forward_from": fwd.group(1) if fwd else "", "has_text": bool(text.strip()),
                     "edited": "tgme_widget_message_edited" in b or ">edited<" in b,
                     "views": (re.findall(r'tgme_widget_message_views">([^<]*)', b) or [""])[0]})
    return rows


def channel_info(page: str) -> dict:
    info = {}
    for v, k in re.findall(r'counter_value">([^<]*)</span> <span class="counter_type">([^<]*)', page):
        info[k] = v
    return info


def parse_channel(d: Path) -> tuple[list[dict], dict]:
    posts, info = {}, {}
    for p in sorted(d.glob("page_*.html.gz")):
        page = gzip.decompress(p.read_bytes()).decode("utf-8", "replace")
        if not info:
            info = channel_info(page)
        for r in posts_of(page, d.name):
            posts[r["post_id"]] = r
    return [posts[k] for k in sorted(posts)], info


def calls_of(posts: list[dict]) -> list[dict]:
    seen, out = set(), []
    for r in posts:
        for k, m in enumerate(r["mints"]):
            out.append({"channel": r["channel"], "post_id": r["post_id"], "ts": r["ts"], "mint": m,
                        "repeat": m in seen, "forward_from": r["forward_from"], "n_mints_in_post": len(r["mints"]),
                        "pos_in_post": k, "pump_suffix": m.endswith("pump"), "src": r["src"].get(m, "")})
            seen.add(m)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--out", required=True, help="calls CSV (mints, times, channel names only)")
    ap.add_argument("--summary", help="counts JSON")
    a = ap.parse_args(argv)
    allc, summ = [], {}
    for d in sorted(Path(a.raw).iterdir()):
        if not d.is_dir():
            continue
        posts, info = parse_channel(d)
        cs = calls_of(posts)
        allc += cs
        ids = [r["post_id"] for r in posts]
        ts = [r["ts"] for r in posts if r["ts"]]
        span_days = (max(ts) - min(ts)) / 86400 if len(ts) > 1 else 0
        summ[d.name] = {"info": info, "posts_visible": len(posts),
                        "id_span": [min(ids), max(ids)] if ids else None,
                        "ids_missing_in_span": (max(ids) - min(ids) + 1 - len(ids)) if ids else 0,
                        "first": datetime.utcfromtimestamp(min(ts)).isoformat() if ts else None,
                        "last": datetime.utcfromtimestamp(max(ts)).isoformat() if ts else None,
                        "posts_per_day": round(len(posts) / span_days, 2) if span_days else None,
                        "posts_with_mint": sum(bool(r["mints"]) for r in posts),
                        "calls_first": sum(not c["repeat"] for c in cs), "calls_repeat": sum(c["repeat"] for c in cs),
                        "calls_pump_suffix": sum((not c["repeat"]) and c["pump_suffix"] for c in cs),
                        "forwards": sum(bool(r["forward_from"]) for r in posts),
                        "forward_sources": sorted({r["forward_from"] for r in posts if r["forward_from"]})}
    with open(a.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["channel", "post_id", "ts", "mint", "repeat", "forward_from",
                                          "n_mints_in_post", "pos_in_post", "pump_suffix", "src"])
        w.writeheader()
        w.writerows(allc)
    if a.summary:
        Path(a.summary).write_text(json.dumps(summ, indent=1))
    print(json.dumps(summ, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
