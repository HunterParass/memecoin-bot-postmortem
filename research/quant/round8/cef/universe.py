"""Build the CEF list (PLAN.md section 3): listed tickers matched to Nasdaq NAV symbols by name, typed by name.

Usage: python -I universe.py <scratch-root>
Reads <root>/nasdaqtrader/{nasdaqlisted,otherlisted}.txt and <root>/screener/*.json (Nasdaq's fund screener pages);
looks up unmatched fund-like listings with Nasdaq's symbol lookup (saved in <root>/lookup/); writes universe.csv here.
"""
import csv
import glob
import json
import os
import re
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import net  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
GENERIC = {"the", "inc", "fund", "funds", "trust", "fd", "co", "corp", "corporation", "common", "shares", "share",
           "stock", "of", "beneficial", "interest", "interests", "sbi", "ltd", "llc", "and", "income", "portfolio",
           "company", "closed", "end", "a", "class", "new", "s"}
TYPE_RULES = [
    ("muni", r"municipal|\bmuni|tax-free|tax free|tax-exempt|tax exempt|amt-free"),
    ("bond", r"\bbond|credit|\bdebt|high yield|high income|floating|\bloan|mortgage|government|treasury|"
             r"fixed income|senior|duration|investment grade|multi-sector|multisector|strategic income|"
             r"global income|\bclo\b"),
    ("other", r"convertible|preferred|balanced|allocation|multi-asset"),
    ("equity", r"equity|\bstock|dividend|growth|\bvalue|covered call|option|buy-write|buywrite|overwrite|premium|"
               r"infrastructure|utilit|real estate|realty|\breit|propert|energy|\bmlp|midstream|health|technology|"
               r"\btech|science|all-star|all star|\bgold|precious metals|resources|commodit|real asset|small cap|"
               r"small-cap|mid cap|large cap|s&p|dow 30|nasdaq|financial|\bbank|private equity|venture"),
    ("bond", r"income"),
]


FUNDWORD = re.compile(r"\bfunds?\b", re.I)
FUNDISH = re.compile(r"\btrust\b|municipal|\bincome\b|portfolio|investors|capital|beneficial|shs of bi", re.I)


def words(name):
    n = name.lower().replace("&", " and ")
    n = re.sub(r"common shares.*|common stock.*|shares of beneficial.*|share of beneficial.*", "", n)
    return {w for w in re.findall(r"[a-z0-9]+", n) if w not in GENERIC}


def jac(a, b):
    return len(a & b) / len(a | b) if a and b else 0.0


def fund_type(name):
    n = name.lower()
    for t, rx in TYPE_RULES:
        if re.search(rx, n):
            return t
    return "equity"


def listed(root):
    out = {}
    for f, ix in (("otherlisted.txt", (0, 1, 4, 6)), ("nasdaqlisted.txt", (0, 1, 6, 3))):
        for line in open(os.path.join(root, "nasdaqtrader", f)).read().splitlines()[1:]:
            p = line.split("|")
            if len(p) < 7:
                continue
            t, n, etf, test = (p[i] for i in ix)
            if etf == "N" and test == "N" and re.fullmatch(r"[A-Z]{1,5}", t):
                out[t] = n
    return out


def nav_symbols(root):
    out = {}
    for f in glob.glob(os.path.join(root, "screener", "*.json")):
        for r in json.load(open(f))["data"]["records"]["data"]["rows"]:
            s = r["symbol"]
            if re.fullmatch(r"X[A-Z]{3}X", s) and r.get("fundType") == "Managed Fund":
                out[s] = r["companyName"]
    return out


def lookup(root, t):
    """Nasdaq symbol lookup for "X" + ticker, cached; returns {symbol: name} of 5-letter X...X fund symbols."""
    d = os.path.join(root, "lookup")
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, t + ".json")
    if not os.path.exists(p):
        q = urllib.parse.quote("X" + t[:3])
        body = net.curl(f"https://api.nasdaq.com/api/autocomplete/slookup/10?search={q}")
        open(p, "wb").write(body)
    rows = json.load(open(p)).get("data") or []
    return {r["symbol"]: r["name"] for r in rows
            if re.fullmatch(r"X[A-Z]{3}X", r["symbol"]) and r.get("asset") == "MUTUALFUNDS"}


def best_match(navs, lst, lw):
    """{nav symbol: (ticker, score)}: each NAV symbol to its listed match (PLAN.md section 3 and Amendment 1).

    The symbol convention "X" + ticker + "X" wins when that ticker is a listed fund (renamed funds share few words):
    its listed name says "fund", or it shares a word with the NAV name and reads like a fund (trust, income, ...).
    Otherwise the best name match with Jaccard >= 0.6.
    """
    out = {}
    for s, n in navs.items():
        nw = words(n)
        t = s[1:4]
        if t in lst:
            j = jac(nw, lw[t])
            if FUNDWORD.search(lst[t]) or (j > 0 and FUNDISH.search(lst[t])):
                out[s] = (t, j, True)
                continue
        best = None
        for t, w in lw.items():
            j = jac(nw, w)
            if j >= 0.6 and (best is None or j > best[1]):
                best = (t, j, False)
        if best:
            out[s] = best
    return out


def main(root):
    lst = listed(root)
    lw = {t: words(n) for t, n in lst.items()}
    navs = nav_symbols(root)
    m = best_match(navs, lst, lw)
    # one ticker -> one NAV symbol (the higher score)
    by_t = {}
    for s, (t, j, x) in m.items():
        if t not in by_t or (x, j) > (by_t[t][3], by_t[t][1]):
            by_t[t] = (s, j, "screener", x)
    fundlike = re.compile(r"\bfund\b|municipal|\bmuni", re.I)
    skip = re.compile(r"preferred|depositary|notes due|warrant|rights|units|\betf\b|\betn\b", re.I)
    todo = [t for t, n in lst.items() if t not in by_t and fundlike.search(n) and not skip.search(n)]
    print("matched from screener:", len(by_t), "lookups:", len(todo), flush=True)
    for t in todo:
        extra = {s: n for s, n in lookup(root, t).items() if s not in navs}
        navs.update(extra)
        for s, (tt, j, x) in best_match(extra, {t: lst[t]}, {t: lw[t]}).items():
            if tt not in by_t or (x, j) > (by_t[tt][3], by_t[tt][1]):
                by_t[tt] = (s, j, "lookup", x)
    fz = json.load(open(os.path.join(HERE, "frozen.json")))
    for t, (s, _why) in fz["manual_matches"].items():
        by_t[t] = (s, jac(words(navs[s]), lw[t]), "manual", True)
    taken = {}
    for t, (s, j, how, x) in sorted(by_t.items()):  # a NAV symbol claimed twice keeps its better claim
        if s in taken:
            print("NAV symbol claimed twice:", s, taken[s], t)
        taken[s] = t
    rows = []
    for t, (s, j, how, _) in sorted(by_t.items()):
        rule = fund_type(navs[s])
        ty = fz["type_overrides"].get(t, [rule])[0]
        rows.append({"ticker": t, "nav_symbol": s, "listed_name": lst[t], "nav_name": navs[s], "score": f"{j:.2f}",
                     "how": how, "type_rule": rule, "type": ty})
    with open(os.path.join(HERE, "universe.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    unl = sorted(s for s in navs if s not in {r["nav_symbol"] for r in rows})
    with open(os.path.join(root, "lists", "nav_unmatched.txt"), "w") as f:
        f.write("\n".join(f"{s}|{navs[s]}" for s in unl) + "\n")
    print("funds:", len(rows), "unmatched NAV symbols:", len(unl))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
