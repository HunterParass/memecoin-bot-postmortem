"""Build the event table (times, coins, delisting dates; no prices) from the candidate announcements and their bodies.

Event types (decided from the announcement titles; see PLAN.md):
  D    Binance will delist a token (spot, all pairs): "Binance Will Delist X, Y ...", "... Vote to Delist Results and
       Will Delist ..."; T = the CMS releaseDate (else the public feed's time); the delisting time (when spot trading
       stops) is read from the article body.
  M+   a warning tag added to a token already trading: "Will Extend the Monitoring Tag to Include ..." and, before the
       Monitoring Tag existed (Jul 2023), moves of trading tokens "into the Innovation Zone".
  M-   a Monitoring Tag removed: "... Remove the Monitoring Tag for ..."
  S-   a Seed Tag removed (reported only; not tested).
Excluded by rule (counted): stablecoins and fiat pairs, wrapped or pegged tokens, token migrations or dissolutions
(the old token is swapped or redeemed), pair-only removals, and announcements of "updates" (they repeat an event).
The manual decisions are in OVERRIDES / EXCLUDE below, each with its reason.

Usage: python -I events.py --candidates candidates.csv --bodies <scratch>/cms_bodies --out events.csv
"""
import argparse
import csv
import datetime as dt
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder; ours is trusted
from bodies import load  # noqa: E402

FIT_END = dt.datetime(2023, 12, 1, tzinfo=dt.timezone.utc)
HOLD_END = dt.datetime(2026, 11, 1, tzinfo=dt.timezone.utc)
BLIND_FROM = dt.datetime(2026, 10, 17, tzinfo=dt.timezone.utc)

# Tokens created on pump.fun (a Solana mint ending in "pump" or a first pool on pump.fun). Excluded from every event
# type at any date (blinding rule; the owner's bot trades pump.fun tokens). Checked by hand against each event coin:
# ACT (Act I: The AI Prophecy, mint GJAFwWjJ3vnTsrQVabjBVK2TYB1YtRCQXRDfDgUnpump) is the only one among them.
PUMPFUN = {"ACT", "PNUT", "GOAT", "MOODENG", "CHILLGUY", "FARTCOIN", "PIPPIN", "GRIFFAIN", "ZEREBRO", "SWARMS",
           "PUMP", "USELESS", "ALCH", "LUCE", "BAN", "FWOG", "MEW_PUMP"}
STABLE_OR_PEGGED = {"USDP", "VAI", "IDRT", "SUSD", "RENBTC", "AEUR", "TUSD", "BUSD", "USDC", "PAX", "UST", "EUR",
                    "BIDR", "BKRW", "ZAR", "UAH", "XAUT"}
# Article codes excluded as events, with the reason (decided from titles and bodies, before any price).
EXCLUDE = {
    "c04fdd0f33bb462bb53843285a55371f": "fiat pairs (ZAR), not a token",
    "bcaa1f68d6a6450099056ff694ad6c46": "stablecoin pairs for EEA users only",
    "8e6fd91b79a34bddbd7643ef002db47e": "stablecoin (USDP)",
    "0a17fc70baad496aa2bbc47661aa6727": "token migration (COVER-old swapped for COVER-new)",
    "5404f867ff9d4e3488b5184a8a30e2e8": "update of earlier delistings (no new event)",
    "4aee48a0aced4fe3a49c71d876cc1725": "update of an earlier delisting (no new event)",
    "7ce833294cdf4eff97dd4d1cc01845f3": "update of an earlier delisting (GFT date moved earlier)",
    "eedac7aff5b849d58efda6c4b3cec01b": "futures notice (OMG perpetual postponed)",
    "1e43c128806544018d3cc537a8add3f6": "futures notice (OMG perpetual postponed)",
    "b0f241491d0e4d75aa2f8752b7bf8af5": "introduces the tags (no token named in the title)",
    "5a8ae66176794fe79cd0f250b3ec05e5": "policy page, no token",
    "765ca1b5b58848fd88c9ee3684b91201": "a listing with Seed Tag (not a change for a trading token)",
    "6ee682ab593846d9be3e5cffcf7cfc8b": "a listing with Seed Tag (not a change for a trading token)",
    "8665b792cf804a57bb01b6ea11772746": "a listing with Seed Tag (not a change for a trading token)",
    "31be47db66864c4caeb5bbf6dbba7f8c": "tokens moved out of the Innovation Zone where they were placed at listing "
                                        "(a seed-tag-style removal, not a warning removal)",
    "d037df42aac64b388750c006aeedb8be": "token migration (MCO lost its function in the MCO-to-CRO swap program)",
}
# Hand-checked fields where the title or the body parse is not enough (all from the article text).
OVERRIDES = {
    # "Binance has moved BEL, BZRX, CREAM, SUSHI, WING and WNXM into the Innovation Zone." (body; title names none)
    "7ab5677c3fe544b282259fcc8b884b0c": dict(coins_by_type={"M+": ["BEL", "BZRX", "CREAM", "SUSHI", "WING", "WNXM"]}),
    # GFT: a later notice (2024-11-29, "Update on the Delisting Date") moved GFT's spot delisting to 2024-12-03 08:00.
    "131b75b63a71490393034f36de70c92c": dict(coin_delist={"GFT": "2024-12-03 08:00"}),
}


def ts(ms):
    return dt.datetime.fromtimestamp(int(ms) / 1000, dt.timezone.utc)


def title_coins(t):
    """Upper-case tickers in a title segment, e.g. 'Include ANT, FIRO, ... & ZEN' -> [...]."""
    t = re.sub(r"\bon \d{4}[-/]\d\d[-/]\d\d\b", "", t)
    return [c for c in re.findall(r"\b([A-Z0-9][A-Z0-9]{0,14})\b", t) if not re.fullmatch(r"\d+", c)]


def parse_title(title):
    """Return a list of (type, coins) from a title."""
    out = []
    t = re.sub(r"\s+", " ", title)
    m = re.search(r"Will Delist (.+?)(?: on \d{4}[-/]\d\d[-/]\d\d)?$", t)
    if m:
        seg = re.sub(r"\(([A-Z0-9]+)\)", r" \1 ", m.group(1))
        seg = re.sub(r"\b(Insolar|and|Support|Rebranding|Airdrop|Plan|All|Trading|Pairs)\b", " ", seg)
        out.append(("D", [c for c in title_coins(seg)]))
    m = re.search(r"Extend the Monitoring Tag to(?: Include)? (.+?)(?:,? and Remove|, Remove|,? Remove| on \d{4}|$)", t)
    if m:
        out.append(("M+", title_coins(m.group(1))))
    m = re.search(r"Remove the Monitoring Tag (?:for|on) (.+?)"
                  r"(?:,? and (?:the |Remove )?Seed|, and Remove|,? Remove| on "
                  r"\d{4}|$)", t)
    if m:
        out.append(("M-", title_coins(m.group(1))))
    m = re.search(r"(?:Remove|and) the Seed Tag for (.+?)(?: on \d{4}|$)", t)
    if m:
        out.append(("S-", title_coins(m.group(1))))
    if re.search(r"(?i)into the Innovation Zone", t):
        m = re.search(r"Will Move (.+?) into the Innovation Zone", t)
        out.append(("M+", title_coins(m.group(1)) if m else []))
    return out


def body_delist_time(text):
    """The spot 'cease trading' time from the body: (datetime or None, the sentence)."""
    for s in text.split("\n"):
        if not re.search(r"(?i)cease trading|ceasing trading|delist and cease|will delist", s):
            continue
        if re.search(r"(?i)margin|futures|convert|pay\b|gift|bots|buy & sell|earn|loan|simple|copy", s):
            continue
        m = re.search(r"(\d{4})[-/](\d\d)[-/](\d\d)(?: at)? (\d{1,2}):(\d\d)\s*(AM|PM)?", s)
        if m:
            y, mo, d, h, mi, ap = m.groups()
            h = int(h) % 12 + (12 if ap == "PM" else 0) if ap else int(h)
            return dt.datetime(int(y), int(mo), int(d), h, int(mi), tzinfo=dt.timezone.utc), s.strip()
    return None, ""


def body_coins(text):
    """Tickers in parentheses in the body's token list, e.g. 'Aeron (ARN)'."""
    return list(dict.fromkeys(re.findall(r"\(([A-Z0-9]{2,12})\)", text)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidates", default="candidates.csv")
    ap.add_argument("--bodies", required=True)
    ap.add_argument("--out", default="events.csv")
    ap.add_argument("--excluded", default="events_excluded.csv")
    a = ap.parse_args()
    ev, exc = [], []
    for r in csv.DictReader(open(a.candidates, encoding="utf-8")):
        T = ts(r["cms_ms"] or r["toa_ms"])
        if r["code"] in EXCLUDE:
            exc.append(dict(t_utc=r["t_utc"], code=r["code"], coin="", type="", reason=EXCLUDE[r["code"]],
                            title=r["title"]))
            continue
        _, text = load(os.path.join(a.bodies, r["code"] + ".json"))
        parts = parse_title(r["title"])
        ov = OVERRIDES.get(r["code"], {})
        dtime, sentence = body_delist_time(text)
        if "delist" in ov:
            dtime = dt.datetime.strptime(ov["delist"], "%Y-%m-%d %H:%M").replace(tzinfo=dt.timezone.utc)
        for typ, coins in parts:
            if typ in ov.get("coins_by_type", {}):
                coins = ov["coins_by_type"][typ]
            if not coins and typ == "M+":
                coins = body_coins(text)
            for c in dict.fromkeys(coins):
                dl = dtime.strftime("%Y-%m-%d %H:%M") if (typ == "D" and dtime) else ""
                if typ == "D" and c in ov.get("coin_delist", {}):
                    dl = ov["coin_delist"][c]
                row = dict(event_id=f"{T:%Y%m%d}_{typ.replace('+', 'p').replace('-', 'm')}_{c}", type=typ, coin=c,
                           t_ms=int(r["cms_ms"] or r["toa_ms"]), t_utc=T.strftime("%Y-%m-%d %H:%M:%S"),
                           t_source="cms" if r["cms_ms"] else "feed", feed_lag_s=r["lag_s"],
                           delist_utc=dl,
                           period="fit" if T < FIT_END else ("holdout" if T < HOLD_END else "after"),
                           code=r["code"], title=r["title"][:160])
                why = ""
                if c in PUMPFUN:
                    why = "pump.fun token (blinding rule)"
                elif c in STABLE_OR_PEGGED:
                    why = "stablecoin, fiat or pegged token"
                elif T.year < 2019:
                    why = "before 2019 (outside the study period)"
                if why:
                    exc.append(dict(t_utc=row["t_utc"], code=r["code"], coin=c, type=typ, reason=why,
                                    title=r["title"][:160]))
                else:
                    ev.append(row)
    ev.sort(key=lambda e: (e["t_ms"], e["type"], e["coin"]))
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(ev[0].keys()))
        w.writeheader()
        w.writerows(ev)
    with open(a.excluded, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["t_utc", "code", "coin", "type", "reason", "title"])
        w.writeheader()
        w.writerows(exc)
    from collections import Counter
    print("events", len(ev), Counter((e["type"], e["period"]) for e in ev))
    print("excluded", len(exc), Counter(x["reason"] for x in exc))


if __name__ == "__main__":
    main()
