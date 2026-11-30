"""Build the listing-announcement events (times and coins only; no prices) from the downloaded lists.

Inputs (scratch, from fetch_announcements.py):
  <toa>/toa_Upbit.jsonl, toa_Coinbase.jsonl, toa_Binance_EN.jsonl   Tree of Alpha feed (time = when it got the post)
  <bcms>/bcms_48.json                                               Binance CMS "New Cryptocurrency Listing"
Output: events.csv, one row per (announcement, coin), sorted by time; and a count table on stdout.

T (the announcement time):
  Upbit, Coinbase: the feed's receive time (ms). Upbit's own posted time is not reachable from here (its notice API
                   answers 403); where a copy of it exists (2024-25) the feed was a median 1.4 s later.
  Binance:         the article's releaseDate (ms) from Binance's own CMS; the feed's time is kept to check it.
"""
import argparse
import csv
import datetime as dt
import json
import os
import re
from collections import Counter

STABLE = {"USDT", "USDC", "USD1", "USDE", "FDUSD", "TUSD", "BUSD", "DAI", "PYUSD", "RLUSD", "USDS", "EURC", "KRW",
          "BTC", "UST"}  # stablecoins and quote currencies are not the event (UST: an algorithmic stablecoin)
MKT_WORDS = {"KRW", "BTC", "USDT", "ETH", "USDC"}


def ts(ms):
    return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc)


# ---------------------------------------------------------------- Upbit
UP_SKIP = re.compile(r"종료|유의|입출금|입금|출금|이벤트|NFT|에어드랍|계정주|점검|스테이킹|수수료|"
                     r"사기|피싱|장애|보도|의혹|"
                     r"멈춤|업데이트|뉴스|기공개|공부|선물|오픈 안내|연동")


def upbit_coins(title):
    """Return a list of (coin, markets) for an Upbit listing title, or None if it isn't a new-market listing."""
    t = re.sub(r"^\[[^\]]*\]\s*", "", title.strip())  # drop the [거래]/[Trade] tag
    if UP_SKIP.search(t):
        return None
    # per-coin markets: "셀레스티아(TIA)(KRW, BTC, USDT 마켓), 아이오넷(IO)(BTC, USDT 마켓)" or the English feed's copy
    per = re.findall(r"\(([A-Z0-9]{2,15})\)\s?\(((?:KRW|BTC|USDT)(?:, (?:KRW|BTC|USDT))*) (?:마켓|Market)\)", t)
    if len(per) >= 2 or (per and re.search(r"Market Support", t) and len(re.findall(r"\(([A-Z0-9]{2,15})\)", t)) == 1):
        out = [(c, set(m.replace(" ", "").split(","))) for c, m in per if c not in STABLE]
        return out or None
    # the feed's English copy: "Market Support for Jito(JTO), Scroll(SCR) (BTC, USDT Market)"
    if re.match(r"Market Support for ", t):
        g = re.search(r"\(((?:KRW|BTC|USDT)(?:, (?:KRW|BTC|USDT))*) Market\)\s*$", t)
        head = t[:g.start()] if g else t
        coins = [c for c in dict.fromkeys(re.findall(r"\(([A-Z0-9]{2,15})\)", head)) if c not in STABLE]
        if not g or not coins:
            return None
        mk = set(g.group(1).replace(" ", "").split(","))
        return [(c, mk) for c in coins]
    if not re.search(r"신규 상장|신규 거래지원|디지털 자산 추가|코인 추가|마켓 추가", t):
        return None
    markets = set()
    if re.search(r"원화|KRW", t):
        markets.add("KRW")
    for m in ("BTC", "USDT"):
        if re.search(m + r"[ ,)]", t + " ") and not re.search(r"\(" + m + r"\)", t):
            markets.add(m)
    coins = []
    if re.search(r"(?:추가|상장) \(", t):
        # old style: "... 마켓 디지털 자산 추가 (휴먼스케이프 HUM, 던프로토콜 DAWN)" or "(SOL, MATIC, NU)"
        g = re.search(r"(?:추가|상장) \(([^()]*)\)", t)
        if g:
            for part in g.group(1).split(","):
                w = part.strip().split(" ")[-1]
                if re.fullmatch(r"[A-Z0-9]{2,15}", w):
                    coins.append(w)
    else:
        # new style: "펜들(PENDLE) 신규 거래지원 안내 (KRW, BTC 마켓)", "오일러(EUL), 플룸(PLUME) ...",
        # "빅타임(BIGTIME) KRW 마켓 ..."
        head = re.split(r"신규 거래지원|KRW|BTC 마켓|USDT 마켓|마켓 디지털|마켓 추가", t)[0]
        coins = re.findall(r"\(([A-Z0-9]{2,15})\)", head)
        tail = t[len(head):]
        g = re.search(r"\(((?:KRW|BTC|USDT)(?:, (?:KRW|BTC|USDT))*) 마켓\)", tail)
        if g:
            markets |= set(g.group(1).replace(" ", "").split(","))
    coins = [c for c in dict.fromkeys(coins) if c not in STABLE and c not in MKT_WORDS]
    if not coins or not markets:
        return None
    return [(c, markets) for c in coins]


def upbit_events(path):
    rows = [json.loads(line) for line in open(path, encoding="utf-8")]
    rows.sort(key=lambda r: r["time"])
    out, seen_notice = [], set()
    for r in rows:
        nid = None
        m = re.search(r"notice\?id=(\d+)", r.get("url") or "")
        if m:
            nid = int(m.group(1))
        parsed = upbit_coins(r.get("title") or "")
        if not parsed:
            continue
        if nid is not None and nid in seen_notice:  # an edit of a notice already seen: keep the first sighting
            continue
        if nid is not None:
            seen_notice.add(nid)
        for c, markets in parsed:
            out.append(dict(exchange="upbit", t_ms=r["time"], coin=c, krw=int("KRW" in markets),
                            markets="+".join(sorted(markets)), kind="listing", src=f"upbit notice {nid}",
                            feed_ms=r["time"], release_ms="", title=r["title"]))
    return out


def upbit_extra(path, have, lag_ms=1400):
    """Upbit listings the feed missed, from a public third-party table (github.com/pianist161/crypto-exchange-listings,
    Nov 2024 - Nov 2026). Only its time and title columns are read (it also holds price moves: never read here).
    Its time is Upbit's own posted time; the feed is a median 1.4 s later, so T = its time + 1.4 s."""
    out = []
    with open(path, encoding="utf-8") as f:
        for x in csv.DictReader(f):
            if x.get("exchange") != "upbit" or x.get("kind") != "spot" or x.get("counted_from") != "announcement":
                continue
            t = int(dt.datetime.fromisoformat(x["announced_at"].replace("Z", "+00:00")).timestamp() * 1000) + lag_ms
            parsed = upbit_coins(x.get("title") or "") or []
            for c, markets in parsed:
                if c != x.get("ticker") or any(abs(t - h) < 3 * 86400e3 for h in have.get(c, [])):
                    continue
                out.append(dict(exchange="upbit", t_ms=t, coin=c, krw=int("KRW" in markets),
                                markets="+".join(sorted(markets)), kind="listing", src="third-party table",
                                feed_ms="", release_ms="", title=x["title"]))
    return out


# ---------------------------------------------------------------- Coinbase
def coinbase_events(path):
    rows = [json.loads(line) for line in open(path, encoding="utf-8")]
    out = []
    for r in sorted(rows, key=lambda r: r["time"]):
        t = (r.get("title") or "").replace("&amp;", "&")
        if re.search(r"Roadmap: .* Added", t):
            kind = "roadmap"
        elif re.search(r"(is|are) launching on Coinbase", t):
            kind = "launching"
        else:
            continue  # "now available" (trading already live), custody sightings, blog posts
        coins = [c for c in re.findall(r"\(([A-Z0-9]{2,15})\)", t) if c not in STABLE]
        for c in dict.fromkeys(coins):
            out.append(dict(exchange="coinbase", t_ms=r["time"], coin=c, krw=0, markets="", kind=kind,
                            src="tree " + str(r.get("_id"))[:24], feed_ms=r["time"], release_ms="", title=t))
    return out


# ---------------------------------------------------------------- Binance
BN_SKIP = re.compile(r"Futures|Margin|bStocks|Options|Earn,|Convert|Trading Pair|Pre-Market(?! and List)|Postpone|"
                     r"Delist|Monitoring|Alpha(?! and)|Loan|Simple Earn(?!.*HODLer)", re.I)


def binance_events(cms_path, feed_path):
    arts = json.load(open(cms_path, encoding="utf-8"))
    feed = [json.loads(line) for line in open(feed_path, encoding="utf-8")]
    by_code = {}
    for r in feed:
        m = re.search(r"/([0-9a-f]{32})", r.get("url") or "")
        if m:
            by_code.setdefault(m.group(1), r["time"])
    norm = {}
    for r in feed:
        norm.setdefault(re.sub(r"\W+", "", (r.get("title") or "").lower()), []).append(r["time"])
    out = []
    for a in sorted(arts, key=lambda a: a["releaseDate"]):
        t = a["title"]
        listing = re.match(r"Binance (Will List|Lists) ", t) or re.search(r"and Will List ", t) or \
            re.search(r"Pre-Market and List ", t) or \
            re.match(r"Introducing .* on Binance (Launchpool|HODLer|Megadrop)", t)
        if not listing:
            continue
        if re.search(r"Futures|Options|bStocks|Margin", t):
            continue
        part = t.split(" with Seed Tag")[0]
        if re.match(r"Introducing", t):
            part = t.split(" on Binance")[0]
        coins = [c for c in re.findall(r"\(([A-Z0-9]{2,15})\)", part) if c not in STABLE]
        fm = by_code.get(a["code"])
        if fm is None:
            near = [x for x in norm.get(re.sub(r"\W+", "", t.lower()), []) if abs(x - a["releaseDate"]) < 86400e3]
            fm = min(near) if near else ""
        kind = "launchpool" if re.match(r"Introducing", t) else "list"
        for c in dict.fromkeys(coins):
            out.append(dict(exchange="binance", t_ms=a["releaseDate"], coin=c, krw=0, markets="", kind=kind,
                            src="binance " + a["code"], feed_ms=fm, release_ms=a["releaseDate"], title=t))
    return out


def dedupe(ev, days=7):
    """One event per (exchange, coin) within `days` (keep the first: a correction or a second market follows)."""
    ev.sort(key=lambda e: e["t_ms"])
    last, out, dropped = {}, [], 0
    for e in ev:
        k = (e["exchange"], e["coin"])
        if k in last and e["t_ms"] - last[k] < days * 86400e3:
            dropped += 1
            continue
        last[k] = e["t_ms"]
        out.append(e)
    return out, dropped


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--toa", required=True)
    ap.add_argument("--bcms", required=True)
    ap.add_argument("--extra", help="the third-party listings.csv (Upbit events the feed missed)")
    ap.add_argument("--out", default="events.csv")
    a = ap.parse_args()
    ev = upbit_events(os.path.join(a.toa, "toa_Upbit.jsonl"))
    if a.extra:
        have = {}
        for e in ev:
            have.setdefault(e["coin"], []).append(e["t_ms"])
        extra = upbit_extra(a.extra, have)
        print("Upbit events added from the third-party table:", len(extra))
        ev += extra
    ev += coinbase_events(os.path.join(a.toa, "toa_Coinbase.jsonl"))
    ev += binance_events(os.path.join(a.bcms, "bcms_48.json"), os.path.join(a.toa, "toa_Binance_EN.jsonl"))
    ev = [e for e in ev if ts(e["t_ms"]) >= dt.datetime(2020, 1, 1, tzinfo=dt.timezone.utc)]
    ev, dropped = dedupe(ev)
    # a second exchange announcing the same coin within 60 minutes of the first: its move is the first one's
    ev.sort(key=lambda e: e["t_ms"])
    first_by_coin, keep, overlap = {}, [], 0
    for e in ev:
        p = first_by_coin.get(e["coin"])
        if p is not None and p["exchange"] != e["exchange"] and e["t_ms"] - p["t_ms"] < 3600e3:
            overlap += 1
            continue
        first_by_coin[e["coin"]] = e
        keep.append(e)
    ev = keep
    for i, e in enumerate(ev):
        e["event_id"] = f"{e['exchange'][:2]}-{e['coin']}-{ts(e['t_ms']).strftime('%Y%m%d')}"
        e["t_utc"] = ts(e["t_ms"]).strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
    cols = ["event_id", "exchange", "t_ms", "t_utc", "coin", "kind", "krw", "markets", "src", "feed_ms", "release_ms",
            "title"]
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for e in ev:
            w.writerow({k: e[k] for k in cols})
    c = Counter((e["exchange"], ts(e["t_ms"]).year) for e in ev)
    years = sorted({y for _, y in c})
    print("events by exchange and year (after dedupe):")
    print("exchange  " + " ".join(f"{y:>5}" for y in years))
    for x in ("upbit", "binance", "coinbase"):
        print(f"{x:9} " + " ".join(f"{c[(x, y)]:5d}" for y in years))
    print("dropped as repeats within 7 days:", dropped, "; dropped as a second exchange within 60 min:", overlap)


if __name__ == "__main__":
    main()
