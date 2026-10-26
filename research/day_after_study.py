"""The day after graduation: what pump.fun graduates do in the 24 h after they graduate (Oct 26; Ideas #346).

EXPLORATORY. Written to find what is worth pre-registering on the journal's new `graduates` table (the result:
research/GRADUATES_PREREG.md, tested by research/graduates_test.py). Nothing here changes how the bot trades. Read
first: Ideas #308, #313 (holding winners, buying strong graduates: no), #243 (Oct 4-5: no entry after graduation pays),
#155, #346.

DATA (only coins that graduated 2026-10-02 00:00 to 10-17 00:00 UTC; later days belong to the registered tests)
- F, research/shadow_oct16.csv: the rule's triggers; a graduated one's graduation time = trigger + minutes_to_graduation
  (matches GeckoTerminal's pool creation to the second on the coin checked).
- Every migration: pump.fun's main migration wallet (MIGRATOR; it signed 8 of 11 migrations checked, the rest four
  other wallets) signed 10,873 migrations Oct 2-16 (~725 a day), listed backwards from an Oct 16 22:19 migration; 700
  drawn at random (seed 2), read as transactions (697 migrations, 626 quoted in SOL) and their curves' Mayhem flag.
- Prices: GeckoTerminal's 1-minute candles (SOL per token) of each coin's canonical PumpSwap pool, a minute before to
  24 h after graduation, summarised with memebot.strategy.followup.summarize, so every number is a `graduates` field.
  782 coins: R 255 of the rule's 987 bought graduates, T 261 of the 1,187 other graduated triggers, A 272 SOL coins of
  the migration sample (A1 140 not Mayhem, A2 132 Mayhem), and the never-graduates that graduated later.
- Never-graduates (1,306 triggers that hadn't graduated while the book watched): their curve's complete flag now, and
  for complete curves the MigrateV2 among the curve's transactions from BEFORE the cut (none after it is read; 4 bought
  and 9 other coins have complete curves with no migration found before the cut and are treated as not graduated by
  it, their prices never read). The give-ups' curve price 2 h and 24 h after the buy, from the last curve transaction
  before each (cmd_curve; 184 of 190).
- Cache: /tmp/day_after_cache (--cache). Downloads: --migrations 700, --late, --curve, --download N; then no flag.

METHOD. Medians and shares by group; differences with 95% intervals resampling UTC graduation days (both groups'
coins of a drawn day together, 2,000 draws); shares with Wilson intervals; trades after COST (3.5% a round trip, as
#243) with coin and day bootstraps; "dead" = no trade at or after the minute (last_min under it); a second entry buys
at the table's 15-minute close (c15) and "active" means that close moved in the 15 minutes before. Questions: 5 (the
path, dead shares, the rule's coins against all, a second entry, the give-ups); variants: 8 groups, 20 comparisons,
216 entry cells, 2 late-graduation rates, 4 price bands, 8 keep-vs-sell lines, 27 power settings.

RESULTS (Oct 26)
1. Half of all graduations are Mayhem coins that dump at once (A2: median 0.000x at 5 min, 91% with no trade after
   23 h); 78% of all graduations were never one of the rule's triggers. All graduations (A): median 0.053x at 5 min,
   0.046x at 1 h and 24 h; no trade after 6 h 16.5%, after 23 h 72%.
2. Graduates with the buyback (R / A1, medians): 0.91 / 0.78 at 5 min, 0.090 / 0.107 at 30 min, 0.068 / 0.080 at 1 h,
   0.063 / 0.066 at 6 h, 0.057 / 0.061 at 24 h; dead by 6 h 8.6% / 8.6%, by 23 h 59% / 54%.
3. The rule's graduates against the other buyback graduates (R - A1): the same typical path (median x6h -0.003
   [-0.014, +0.002]); more stay at 1x+: 1 h 11.4% vs 6.4% (+4.9 points [+0.1, +10.1]), 6 h 7.1% vs 2.1% (+4.9 [+1.1,
   +8.4]), 24 h 4.3% vs 0.7% (+3.6 [+1.8, +5.4]). Against all graduations (R - A) every line favours R (Mayhem).
4. A second entry after the buyback: 180 cells on A, B (A that held the buyback, x5m >= 0.3) and R: 3 positive means,
   0 positive medians; the best, R bought at 1 h when still at 1x+ and sold an hour later, n 28, +9.4% [-5.5%, +24.2%]
   (days), median -7.5%, between neighbours at -28% to -60%. Pooled over all 527 downloaded graduates that held the
   buyback (36 cells): 0 positive; that cell -11.6% [-24.0%, -0.2%], median -27.2%. No second entry (as #243).
5. The give-ups (the rule's buys the book sold on the curve, ungraduated: 192): 15 graduated later before the cut; 13 of
   the 190 whose 24 h ended before it within 24 h of the buy, 6.8% [4.0%, 11.4%] (2.0 to 16.9 h after the buy). They
   got the buyback: x5m 0.46-4.11, median 1.14; sold then, 1.42 stakes on average against 0.53 at the book's sale.
   By the curve at the 2 h time stop: at the floor (under 0.08x; the curve's start is 0.068x) 126, none graduated, the
   price at 24 h equal (median ratio 1.00); 0.08-0.2x 1 of 27; 0.2-0.5x 6 of 19; 0.5x+ 6 of 12.
   Keeping every give-up 24 h (sold 5 min after a late graduation, else on the curve at 24 h) instead of the 2 h sale:
   +0.045 stakes a give-up [+0.003, +0.093] days ([-0.004, +0.107] coins), +0.72 points a rule buy; with every kept
   non-graduate at the floor +0.016 [-0.037, +0.080]. The registered test (PARK if the day interval is above 0) at
   N = 400 give-ups: PARK 82-84% if the effect is as measured, ~48% at 3/4 of the late graduations, ~10% at half.
   Not bought: 37 of 1,114 never-entered triggers graduated later (3.3% [2.4%, 4.5%]).
Registered: H1 only (research/GRADUATES_PREREG.md). Not registered: the second entry (no pattern), the comparisons
and dead shares (descriptions; the test reports them on the new data).

  python research/day_after_study.py                       # the report, from the cache
  python research/day_after_study.py --cells               # with every second-entry cell
"""

from __future__ import annotations

import argparse
import base64
import csv
import json
import random
import statistics as st
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from memebot.constants import PUMP_INITIAL_VIRTUAL_SOL, PUMP_INITIAL_VIRTUAL_TOKENS  # noqa: E402
from memebot.data.pool_price import bonding_curve_address, canonical_pool  # noqa: E402
from memebot.strategy.boost import GRAD_PRICE_SOL  # noqa: E402
from memebot.strategy.followup import summarize  # noqa: E402

START = datetime(2026, 10, 2, tzinfo=timezone.utc).timestamp()
CUT = datetime(2026, 10, 17, tzinfo=timezone.utc).timestamp()   # graduations from here on are the tests' (blind)
DAY = 86400.0
SHADOW = ROOT / "research" / "shadow_oct16.csv"
WSOL = "So11111111111111111111111111111111111111112"
MIGRATOR = "9C4nRvhhVquCKATjDCx5FKvNS9PNgNqgyWy9AcoDjYv5"     # signs most migrations (8 of 11 checked)
# a migration of Oct 16 22:19 UTC (a shadow graduate): the migration list pages backwards from it, never forwards
FROM_SIG = "5Pp9GWySB9aRPzFVXbisYMfXhwSRGr3SomwfppxpTXbY1XusjKYJ2F2X7p1YzMmxUZsA9oFCD1h7jixzc6fZMb3j"
GT = "https://api.geckoterminal.com/api/v2/networks/solana/pools/{pool}/ohlcv/minute"
RPC = "https://api.mainnet-beta.solana.com"
COST = 0.035          # a round trip on PumpSwap after the buyback (1.25% a side, fees, a little impact), as #243
DRAWS = 2000


def ts(s: str) -> float:
    return datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp()


def day_of(t: float) -> str:
    return datetime.fromtimestamp(t, tz=timezone.utc).strftime("%Y-%m-%d")


# ------------------------------------------------------------------------------------------------ downloads

class Http:
    """A paced client with backoff (GeckoTerminal's free tier: 30 a minute; the public RPC: a few a second)."""

    def __init__(self, gap_s: float):
        import httpx
        self.httpx, self.gap, self.last = httpx, gap_s, 0.0
        self.client = httpx.Client(timeout=40, headers={"Accept": "application/json"})

    def call(self, method: str, url: str, **kw):
        for k in range(20):
            wait = self.last + self.gap - time.time()
            if wait > 0:
                time.sleep(wait)
            self.last = time.time()
            try:
                r = self.client.request(method, url, **kw)
            except self.httpx.TransportError:
                time.sleep(5)
                continue
            if r.status_code == 429 or r.status_code >= 500:
                time.sleep(min(60, 6 + 3 * k))
                continue
            if r.status_code == 404:
                return None
            r.raise_for_status()
            return r.json()
        raise RuntimeError(f"gave up on {url}")


def rpc(http: Http, method: str, params: list):
    j = http.call("POST", RPC, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
    if j is None or "error" in j:
        raise RuntimeError(f"{method}: {j and j.get('error')}")
    return j["result"]


def migrate_of(t: dict | None) -> tuple[str, str] | None:
    """(mint, quote mint) of a successful MigrateV2 transaction, else None."""
    if not t or not t.get("meta") or t["meta"].get("err") is not None:
        return None
    if not any("Instruction: MigrateV2" in x for x in t["meta"].get("logMessages") or []):
        return None
    mints = sorted({b["mint"] for b in t["meta"].get("postTokenBalances") or []} - {WSOL})
    pump = [m for m in mints if m.endswith("pump")]
    mint = pump[0] if len(pump) == 1 else (mints[0] if len(mints) == 1 else None)
    if mint is None:
        return None
    quote = WSOL if WSOL in {b["mint"] for b in t["meta"].get("postTokenBalances") or []} else "other"
    return mint, quote


def get_tx(http: Http, sig: str):
    return rpc(http, "getTransaction", [sig, {"maxSupportedTransactionVersion": 1, "encoding": "json"}])


def shadow_rows() -> list[dict]:
    return list(csv.DictReader(open(SHADOW, encoding="utf-8")))


def shadow_graduates() -> dict[str, dict]:
    """The shadow book's graduated triggers that graduated in [START, CUT): mint -> {g, bought}."""
    out: dict[str, dict] = {}
    for r in shadow_rows():
        if r["graduated"] != "True" or not r["minutes_to_graduation"] or r["mint"] in out:
            continue
        g = ts(r["time_utc"]) + float(r["minutes_to_graduation"]) * 60
        if START <= g < CUT:
            out[r["mint"]] = {"g": round(g, 1), "bought": r["bought_by_rule"] == "True"}
    return out


def cmd_migrations(cache: Path, n: int) -> None:
    """The main migration wallet's signatures from FROM_SIG back to START (only backwards: nothing after the cut is
    listed), then a random sample of n read as transactions (seed 2): the migrated mint, its quote, and the curve's
    Mayhem flag."""
    http = Http(1.2)
    f = cache / "migrator_sigs.json"
    if not f.exists():
        sigs, before = [], FROM_SIG
        while True:
            page = rpc(http, "getSignaturesForAddress", [MIGRATOR, {"limit": 1000, "before": before}])
            if not page:
                break
            sigs += [{"sig": s["signature"], "bt": s["blockTime"], "ok": s["err"] is None} for s in page
                     if s["blockTime"] is not None and START <= s["blockTime"] < CUT]
            before = page[-1]["signature"]
            if page[-1]["blockTime"] < START:
                break
        f.write_text(json.dumps(sigs))
    sigs = [s for s in json.loads(f.read_text()) if s["ok"]]
    out = cache / "migrator_sample.json"
    res = json.loads(out.read_text()) if out.exists() else {}
    for i, s in enumerate(random.Random(2).sample(sigs, min(n, len(sigs)))):
        if s["sig"] not in res:
            info = migrate_of(get_tx(http, s["sig"]))
            res[s["sig"]] = {"bt": s["bt"], "migrate": bool(info), "mint": info[0] if info else None,
                             "quote": info[1] if info else None}
            if i % 25 == 0:
                out.write_text(json.dumps(res))
    out.write_text(json.dumps(res))
    flags = cache / "mayhem.json"
    may = json.loads(flags.read_text()) if flags.exists() else {}
    todo = [v["mint"] for v in res.values() if v["mint"] and v["mint"] not in may]
    for i in range(0, len(todo), 100):
        chunk = todo[i:i + 100]
        accs = rpc(http, "getMultipleAccounts", [[bonding_curve_address(m) for m in chunk],
                                                 {"encoding": "base64", "dataSlice": {"offset": 81, "length": 1}}])
        for m, a in zip(chunk, accs["value"]):
            may[m] = None if a is None else base64.b64decode(a["data"][0])[:1] == b"\x01"
    flags.write_text(json.dumps(may))


def cmd_late(cache: Path) -> None:
    """Did the shadow book's never-graduates (triggers Oct 2-16) graduate later, before the cut? The curve's complete
    flag now (only the flag is read), then for completed curves the MigrateV2 among the curve's signatures from before
    the cut (no transaction at or after the cut is read): a migration at or after the cut counts as none."""
    http = Http(1.2)
    out = cache / "late_grad.json"
    res = json.loads(out.read_text()) if out.exists() else {}
    coins: dict[str, dict] = {}
    for r in shadow_rows():
        t = ts(r["time_utc"])
        if r["graduated"] == "False" and START <= t < CUT and r["mint"] not in coins:
            coins[r["mint"]] = {"trigger": t, "bought": r["bought_by_rule"] == "True", "reason": r["reason"]}
    todo = [m for m in coins if m not in res]
    for i in range(0, len(todo), 100):
        chunk = todo[i:i + 100]
        accs = rpc(http, "getMultipleAccounts", [[bonding_curve_address(m) for m in chunk],
                                                 {"encoding": "base64", "dataSlice": {"offset": 48, "length": 1}}])
        for m, a in zip(chunk, accs["value"]):
            res[m] = {**coins[m], "complete": None if a is None else base64.b64decode(a["data"][0])[:1] == b"\x01"}
    for m, v in res.items():
        if not v.get("complete") or "mig_bt" in v:
            continue
        curve, found, tries, before = bonding_curve_address(m), None, 0, None
        for _ in range(4):
            page = rpc(http, "getSignaturesForAddress", [curve, {"limit": 1000, **({"before": before} if before
                                                                                    else {})}])
            if not page:
                break
            before = page[-1]["signature"]
            cands = [s for s in page if s["err"] is None and s["blockTime"] and v["trigger"] <= s["blockTime"] < CUT]
            for s in cands[:10]:
                tries += 1
                info = migrate_of(get_tx(http, s["signature"]))
                if info and info[0] == m:
                    found = s["blockTime"]
                    break
            if found or cands or page[-1]["blockTime"] < v["trigger"]:
                break
        v["mig_bt"], v["tries"] = found, tries
        out.write_text(json.dumps(res))
    out.write_text(json.dumps(res))


def curve_x(t: dict, curve: str, mint: str) -> float | None:
    """The curve's price after a transaction, as a multiple of the graduation price: from the curve's token account,
    which holds the 793.1M sellable tokens and the 206.9M kept for the pool, so virtual tokens = its balance + 73M
    (1,073M at the start: the floor, 0.068x); price = k / virtual tokens^2."""
    from memebot.constants import PUMP_CURVE_K

    for b in (t.get("meta") or {}).get("postTokenBalances") or []:
        if b.get("owner") == curve and b.get("mint") == mint:
            real = float(b["uiTokenAmount"]["uiAmount"] or 0.0)
            v_tok = real + 73_000_000
            return PUMP_CURVE_K / v_tok ** 2 / GRAD_PRICE_SOL
    return None


def cmd_curve(cache: Path) -> None:
    """The give-ups' curve price at the 2 h time stop and 24 h after the buy (the last curve transaction before each),
    for the give-ups that hadn't graduated by the cut (a curve complete now without a migration before the cut is
    left out: it may have graduated after the cut, and nothing of such a coin is read)."""
    http = Http(1.2)
    late = json.loads((cache / "late_grad.json").read_text())
    out = cache / "curve_x.json"
    res = json.loads(out.read_text()) if out.exists() else {}
    first: dict[str, dict] = {}
    for r in shadow_rows():
        if r["mint"] not in first:
            first[r["mint"]] = r
    for m, v in late.items():
        if not v["bought"] or m in res or (v.get("complete") and not v.get("mig_bt")):
            continue
        r = first[m]
        buy = ts(r["buy_time_utc"]) if r["buy_time_utc"] else v["trigger"]
        ends = {"x2h": buy + 2 * 3600, "x24h": min(buy + DAY, v.get("mig_bt") or CUT, CUT)}
        curve = bonding_curve_address(m)
        sigs, before = [], None
        for _ in range(5):
            page = rpc(http, "getSignaturesForAddress", [curve, {"limit": 1000, **({"before": before} if before
                                                                                    else {})}])
            if not page:
                break
            sigs += page
            before = page[-1]["signature"]
            if page[-1]["blockTime"] is not None and page[-1]["blockTime"] < buy:
                break
        got = {}
        for k, end in ends.items():
            ok = [s for s in sigs if s["err"] is None and s["blockTime"] and buy <= s["blockTime"] < end]
            for s in ok[:3]:                       # newest first
                x = curve_x(get_tx(http, s["signature"]), curve, m)
                if x is not None:
                    got[k] = x
                    break
        res[m] = got
        out.write_text(json.dumps(res))


def download_list(cache: Path) -> list[dict]:
    """What to download, in turn from three shuffled groups so a stopped download stays balanced: the rule's bought
    graduates, the other graduated triggers, and the migration sample (every SOL-quoted coin in it)."""
    sg = shadow_graduates()
    rnd = random.Random(1)
    bought = [{"mint": m, **v, "src": "shadow"} for m, v in sg.items() if v["bought"]]
    other = [{"mint": m, **v, "src": "shadow"} for m, v in sg.items() if not v["bought"]]
    rnd.shuffle(bought)
    rnd.shuffle(other)
    samp = json.loads((cache / "migrator_sample.json").read_text()) if (cache / "migrator_sample.json").exists() \
        else {}
    mig = [{"mint": v["mint"], "g": v["bt"], "bought": False, "src": "migrator"} for _, v in sorted(samp.items())
           if v["migrate"] and v["quote"] == WSOL and START <= v["bt"] < CUT]
    late = json.loads((cache / "late_grad.json").read_text()) if (cache / "late_grad.json").exists() else {}
    lg = [{"mint": m, "g": v["mig_bt"], "bought": v["bought"], "src": "late"} for m, v in late.items()
          if v.get("mig_bt") and v["mig_bt"] < CUT]
    out, seen = [], set()
    for i in range(max(len(bought), len(other), len(mig), len(lg))):
        for grp in (lg, mig, bought, other):
            if i < len(grp) and grp[i]["mint"] not in seen:
                seen.add(grp[i]["mint"])
                out.append(grp[i])
    return out


def cmd_download(cache: Path, cap: int) -> None:
    """GeckoTerminal 1-minute candles (SOL per token) of each coin's canonical PumpSwap pool, from a minute before
    graduation to 24 h after. A coin that graduated at or after the cut is never requested."""
    http = Http(2.05)
    gt = cache / "gt"
    gt.mkdir(parents=True, exist_ok=True)
    n = 0
    for it in download_list(cache):
        g = float(it["g"])
        f = gt / f"{it['mint']}.json"
        if g >= CUT or f.exists():
            continue
        if n >= cap:
            break
        seen, before, status = {}, int(g + DAY + 60), "ok"
        for _ in range(4):
            d = http.call("GET", GT.format(pool=canonical_pool(it["mint"])),
                          params={"aggregate": 1, "before_timestamp": before, "limit": 1000, "currency": "token"})
            if d is None:
                status = "404"
                break
            lst = d["data"]["attributes"]["ohlcv_list"]
            for c in lst:
                seen[int(c[0])] = [int(c[0])] + [float(x) for x in c[1:5]]
            if len(lst) < 1000 or min(int(c[0]) for c in lst) <= g - 60:
                break
            before = min(int(c[0]) for c in lst)
        f.write_text(json.dumps({**it, "pool": canonical_pool(it["mint"]), "status": status, "fetched": time.time(),
                                 "candles": sorted(v for t, v in seen.items() if g - 120 <= t <= g + DAY + 60)}))
        n += 1


# ------------------------------------------------------------------------------------------------ the analysis

def load(cache: Path) -> dict[str, dict]:
    """mint -> {g, day, s (the graduates table's summary: memebot.strategy.followup.summarize), status}."""
    out = {}
    for f in sorted((cache / "gt").glob("*.json")):
        d = json.loads(f.read_text())
        g = float(d["g"])
        if g >= CUT:
            raise SystemExit(f"{d['mint']} graduated after the cut: the cache holds blind data, stop")
        candles = [(c[0], c[1], c[2], c[3], c[4]) for c in d.get("candles") or []]
        out[d["mint"]] = {"g": g, "day": day_of(g), "status": d.get("status"),
                          "s": summarize(candles, g) if candles else None}
    return out


def xm(s: dict, minute: int) -> float | None:
    """The price at `minute` after graduation (a multiple of 15) from the 15-minute series, as the table keeps it."""
    return s["c15"][minute // 15 - 1]


def active(s: dict, minute: int) -> bool:
    """Traded in the 15 minutes before `minute`: the kept close moved (what a test can read from the table)."""
    a, b = (s["c15"][minute // 15 - 2] if minute > 15 else s["x5m"]), xm(s, minute)
    return a is not None and b is not None and a != b


def ci_coin(vals: list[float], stat, seed: int = 1) -> tuple[float, float]:
    rnd = random.Random(seed)
    d = sorted(stat([rnd.choice(vals) for _ in vals]) for _ in range(DRAWS))
    return d[int(0.025 * DRAWS)], d[int(0.975 * DRAWS) - 1]


def ci_day(by_day: dict[str, list[float]], stat, seed: int = 1) -> tuple[float, float]:
    rnd = random.Random(seed)
    days = list(by_day)
    d = []
    for _ in range(DRAWS):
        pick = [x for k in (rnd.choice(days) for _ in days) for x in by_day[k]]
        d.append(stat(pick) if pick else 0.0)
    d.sort()
    return d[int(0.025 * DRAWS)], d[int(0.975 * DRAWS) - 1]


def ci_diff_day(a: dict[str, list[float]], b: dict[str, list[float]], stat, seed: int = 1) -> tuple[float, float]:
    """stat(a) - stat(b), the days resampled together (both groups' coins of each drawn day)."""
    rnd = random.Random(seed)
    days = sorted(set(a) | set(b))
    d = []
    for _ in range(DRAWS):
        pick = [rnd.choice(days) for _ in days]
        xa = [x for k in pick for x in a.get(k, [])]
        xb = [x for k in pick for x in b.get(k, [])]
        if xa and xb:
            d.append(stat(xa) - stat(xb))
    d.sort()
    return d[int(0.025 * len(d))], d[int(0.975 * len(d)) - 1]


def trimmed(v: list[float], top: float = 0.02) -> float:
    v = sorted(v)
    k = int(len(v) * top)
    return st.mean(v[:len(v) - k]) if len(v) - k > 0 else 0.0


def groups(data: dict[str, dict], cache: Path) -> dict[str, list[str]]:
    sg = shadow_graduates()
    trig = {r["mint"] for r in shadow_rows()}
    samp = json.loads((cache / "migrator_sample.json").read_text())
    may = json.loads((cache / "mayhem.json").read_text()) if (cache / "mayhem.json").exists() else {}
    have = {m for m, d in data.items() if d["s"]}
    a = sorted({v["mint"] for v in samp.values() if v["migrate"] and v["quote"] == WSOL
                and START <= v["bt"] < CUT} & have)
    return {"R  the rule's bought graduates": sorted(m for m, v in sg.items() if v["bought"] and m in have),
            "T  other graduated triggers": sorted(m for m, v in sg.items() if not v["bought"] and m in have),
            "A  all graduates (migration sample)": a,
            "A1 ... not Mayhem": [m for m in a if may.get(m) is False],
            "A2 ... Mayhem (no buyback)": [m for m in a if may.get(m) is True],
            "U  ... never a trigger (unseen)": [m for m in a if m not in trig],
            "S  ... a graduated trigger": [m for m in a if m in sg],
            "B  ... held the buyback (x5m >= 0.3)": [m for m in a if (data[m]["s"]["x5m"] or 0) >= 0.3]}


def by_day(data, mints, f) -> dict[str, list[float]]:
    out: dict[str, list[float]] = defaultdict(list)
    for m in mints:
        v = f(data[m]["s"])
        if v is not None:
            out[data[m]["day"]].append(v)
    return out


def flat(bd: dict[str, list[float]]) -> list[float]:
    return [x for v in bd.values() for x in v]


def describe(data, grp) -> list[str]:
    lines = ["", "1. THE DAY AFTER, by group (price as a multiple of the graduation price; medians)",
             f"  {'group':38} {'n':>5} {'x5m':>6} {'x30m':>6} {'x1h':>6} {'x6h':>6} {'x24h':>6}  {'>=1x 1h':>7} "
             f"{'6h':>6} {'24h':>6}  {'max>=2x':>7} {'>=10x':>6}"]
    for name, ms in grp.items():
        if not ms:
            continue
        S = [data[m]["s"] for m in ms]
        med = [st.median(s[k] for s in S if s[k] is not None) for k in ("x5m", "x30m", "x1h", "x6h", "x24h")]
        up = [sum((s[k] or 0) >= 1 for s in S) / len(S) for k in ("x1h", "x6h", "x24h")]
        lines.append(f"  {name:38} {len(ms):5d} " + " ".join(f"{x:6.3f}" for x in med) + "  "
                     + " ".join(f"{x:6.1%}" for x in up) + f"  {sum(s['max_x'] >= 2 for s in S) / len(S):7.1%} "
                     f"{sum(s['max_x'] >= 10 for s in S) / len(S):6.1%}")
    lines += ["", "2. DEAD: no trade at or after the minute (last_min under it); share of the group",
              f"  {'group':38} {'n':>5} {'by 1h':>6} {'by 6h':>6} {'by 23h':>6}  {'minutes traded (median)':>24}"]
    for name, ms in grp.items():
        if not ms:
            continue
        S = [data[m]["s"] for m in ms]
        lines.append(f"  {name:38} {len(ms):5d} " + " ".join(f"{sum(s['last_min'] < t for s in S) / len(S):6.1%}"
                                                          for t in (60, 360, 1380))
                     + f"  {st.median(s['minutes'] for s in S):24.0f}")
    return lines


def compare(data, grp) -> list[str]:
    """The rule's graduates against all graduates (the migration sample), 95% intervals with the days resampled."""
    R, A = grp["R  the rule's bought graduates"], grp["A  all graduates (migration sample)"]
    A1 = grp["A1 ... not Mayhem"]
    lines = ["", "3. THE RULE'S GRADUATES (R) AGAINST ALL GRADUATES (A) AND THE NON-MAYHEM ONES (A1); difference "
             "R - A [95%, days resampled together]"]
    tests = [("median x1h", lambda s: s["x1h"], st.median), ("median x6h", lambda s: s["x6h"], st.median),
             ("median x24h", lambda s: s["x24h"], st.median),
             ("share >= 1x at 1h", lambda s: float((s["x1h"] or 0) >= 1), st.mean),
             ("share >= 1x at 6h", lambda s: float((s["x6h"] or 0) >= 1), st.mean),
             ("share >= 1x at 24h", lambda s: float((s["x24h"] or 0) >= 1), st.mean),
             ("share dead by 6h", lambda s: float(s["last_min"] < 360), st.mean),
             ("share dead by 23h", lambda s: float(s["last_min"] < 1380), st.mean),
             ("share 24h high >= 2x", lambda s: float(s["max_x"] >= 2), st.mean),
             ("median x6h / x5m", lambda s: s["x6h"] / s["x5m"] if s["x5m"] else None, st.median)]
    for label, f, stat in tests:
        r, a, a1 = by_day(data, R, f), by_day(data, A, f), by_day(data, A1, f)
        if not (flat(r) and flat(a) and flat(a1)):
            continue
        lo, hi = ci_diff_day(r, a, stat)
        lo1, hi1 = ci_diff_day(r, a1, stat)
        lines.append(f"  {label:22} R {stat(flat(r)):7.3f}  A {stat(flat(a)):7.3f}  A1 {stat(flat(a1)):7.3f}  "
                     f"R-A {stat(flat(r)) - stat(flat(a)):+7.3f} [{lo:+.3f}, {hi:+.3f}]  "
                     f"R-A1 {stat(flat(r)) - stat(flat(a1)):+7.3f} [{lo1:+.3f}, {hi1:+.3f}]")
    return lines


ENTRIES = (30, 60, 120, 360)
HOLDS = (60, 360, None)          # None: to 24 h after graduation
FILTERS = {"all": lambda s, e: True,
           "active": lambda s, e: active(s, e),
           "x>=1": lambda s, e: xm(s, e) >= 1,
           "active & x>=1": lambda s, e: active(s, e) and xm(s, e) >= 1,
           "x<0.3": lambda s, e: xm(s, e) < 0.3,
           "active & x<0.3": lambda s, e: active(s, e) and xm(s, e) < 0.3}


def entry_returns(data, mints, e: int, hold, filt) -> dict[str, list[float]]:
    out: dict[str, list[float]] = defaultdict(list)
    for m in mints:
        s = data[m]["s"]
        a = xm(s, e)
        if a is None or a <= 0 or not filt(s, e):
            continue
        b = s["x24h"] if hold is None else xm(s, min(1440, e + hold))
        if b is None:
            continue
        out[data[m]["day"]].append(b / a * (1 - COST) - 1)
    return out


def second_entry(data, grp) -> tuple[list[str], list[tuple]]:
    """Buy at a 15-minute close after the buyback, sell at a later one: every cell of ENTRIES x FILTERS x HOLDS, on
    all graduates (A) and on the rule's graduates (R), after COST."""
    lines = ["", f"4. A SECOND ENTRY AFTER THE BUYBACK: buy at the close at e, sell at the close h later (or at 24 h), "
             f"{COST:.1%} a round trip; mean / median / mean without the best 2% / share above 0, per trade"]
    cells = []
    for gname in ("A  all graduates (migration sample)", "B  ... held the buyback (x5m >= 0.3)",
                  "R  the rule's bought graduates"):
        for e in ENTRIES:
            for hold in HOLDS:
                if hold is not None and e + hold > 1440:
                    continue
                for fname, f in FILTERS.items():
                    bd = entry_returns(data, grp[gname], e, hold, f)
                    v = flat(bd)
                    if len(v) < 10:
                        continue
                    cells.append((gname[:1], e, hold, fname, len(v), st.mean(v), st.median(v), trimmed(v),
                                  sum(x > 0 for x in v) / len(v), bd))
    for g, e, hold, fname, n, mean, med, tr, pos, _ in cells:
        lines.append(f"  {g} buy {e:4d} min  hold {('to 24 h' if hold is None else f'{hold} min'):8} "
                     f"{fname:15} n {n:4d}  {mean:+7.1%} {med:+7.1%} {tr:+7.1%} {pos:5.1%}")
    best = sorted(cells, key=lambda c: -c[7])[:5]
    lines.append(f"  {len(cells)} cells; {sum(c[5] > 0 for c in cells)} with a positive mean, "
                 f"{sum(c[7] > 0 for c in cells)} without the best 2%, {sum(c[6] > 0 for c in cells)} with a "
                 f"positive median. The best five without the best 2% (95% intervals of the mean, coins / days):")
    for g, e, hold, fname, n, mean, med, tr, pos, bd in best:
        v = flat(bd)
        lo, hi = ci_coin(v, st.mean)
        dlo, dhi = ci_day(bd, st.mean)
        lines.append(f"    {g} buy {e} min, hold {hold or 'to 24 h'}, {fname}: n {n}, mean {mean:+.1%} "
                     f"[{lo:+.1%}, {hi:+.1%}] / [{dlo:+.1%}, {dhi:+.1%}], without the best 2% {tr:+.1%}, "
                     f"median {med:+.1%}")
    return lines, cells


def wilson(k: int, n: int) -> tuple[float, float]:
    if n == 0:
        return 0.0, 1.0
    z, p = 1.96, k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * (p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5 / (1 + z * z / n)
    return c - h, c + h


SELL_POOL = 0.0125 + 0.002      # PumpSwap's fee at these market caps plus a transaction on a ~0.05 SOL sale


def late_section(data, cache: Path) -> list[str]:
    """The coins the bot gave up on: its buys that hadn't graduated when the shadow book stopped watching (the 2 h time
    stop, or 6 h), and whether they graduated later, before the cut."""
    late = json.loads((cache / "late_grad.json").read_text())
    first: dict[str, dict] = {}
    for r in shadow_rows():
        if START <= ts(r["time_utc"]) < CUT and r["mint"] not in first:
            first[r["mint"]] = r
    lines = ["", "5. THE COINS THE BOT GAVE UP ON (bought, never graduated while the shadow book watched: the 2 h "
             "time stop or 6 h), and the other never-graduated triggers: did they graduate later, before the cut?"]
    n_bought = sum(1 for r in first.values() if r["bought_by_rule"] == "True")
    for label, want in (("bought (the give-ups)", True), ("not bought (never reached the entry)", False)):
        ms = [m for m, v in late.items() if v["bought"] == want]
        comp = [m for m in ms if late[m].get("complete")]
        pre = [m for m in ms if late[m].get("mig_bt")]
        lo, hi = wilson(len(pre), len(ms))
        lines.append(f"  {label}: {len(ms)}; curve complete now {len(comp)}; graduated before the cut {len(pre)} "
                     f"({len(pre) / max(1, len(ms)):.1%} [{lo:.1%}, {hi:.1%}])")
        if want:
            base = {m: (ts(first[m]["buy_time_utc"]) if first[m]["buy_time_utc"] else late[m]["trigger"]) for m in ms}
            hrs = sorted((late[m]["mig_bt"] - base[m]) / 3600 for m in pre)
            lines.append("    hours from the buy to the late graduation: " + ", ".join(f"{h:.1f}" for h in hrs))
            w24 = [m for m in pre if late[m]["mig_bt"] - base[m] <= DAY]
            k24 = [m for m in ms if base[m] + DAY < CUT]        # the buys whose next 24 h end before the cut
            k = sum(1 for m in w24 if m in k24)
            lo, hi = wilson(k, len(k24))
            lines.append(f"    graduated within 24 h of the buy: {k} of the {len(k24)} give-ups whose 24 h end before "
                         f"the cut ({k / max(1, len(k24)):.1%} [{lo:.1%}, {hi:.1%}])")
            # keep the remainder (free the slot, don't sell at the time stop) against the time-stop sale, in stakes
            gains_lo, gains_hi, detail = [], [], []
            for m in k24:
                r = first[m]
                ret = r["policy_ret_pct"] or r["ret_pct"]
                v_ts = 1 + float(ret) / 100 if ret else 0.0
                f = float(r["buy_fill_frac"] or r["buy_decided_frac"] or 0.9)   # the rule fills at 0.85-0.97
                s = data.get(m, {}).get("s")
                if m in w24 and s and s["x5m"]:
                    v_keep = s["x5m"] / f * (1 - SELL_POOL)
                    detail.append(f"{m[:6]} x5m {s['x5m']:.2f} keep {v_keep:.2f} vs {v_ts:.2f}")
                    gains_lo.append(v_keep - v_ts)
                    gains_hi.append(v_keep - v_ts)
                elif m in w24:
                    detail.append(f"{m[:6]} (no candles)")
                    gains_lo.append(-v_ts)
                    gains_hi.append(0.0)
                else:
                    gains_lo.append(-v_ts)      # worst case: the kept remainder goes to nothing
                    gains_hi.append(0.0)        # or is worth at 24 h what it was at the time stop
            if gains_lo:
                vts = [1 + float(first[m]["policy_ret_pct"] or first[m]["ret_pct"]) / 100 for m in k24]
                lines.append(f"    the shadow book's give-up sale returned {st.mean(vts):.3f} of the stake on average "
                             f"(median {st.median(vts):.3f}; its '6 h' rows are 6 h sales, the rest 2 h)")
                lines.append("    late graduates at g+5 min: " + "; ".join(detail))
            lines += keep_section(data, cache, late, first, k24, w24, n_bought)
    return lines


FLOOR_X = PUMP_INITIAL_VIRTUAL_SOL / PUMP_INITIAL_VIRTUAL_TOKENS / GRAD_PRICE_SOL   # the curve's start: 0.068x
FEE, FIXED = 0.0125, 0.004      # a side on the curve and on PumpSwap at these sizes; two transactions on ~0.05 SOL


def net(gross: float) -> float:
    """A buy on the curve and a sale (curve or pool), as a multiple of the stake."""
    return gross * (1 - FEE) * (1 - FEE) - FIXED


def keep_section(data, cache: Path, late: dict, first: dict, k24: list[str], w24: list[str],
                 n_bought: int) -> list[str]:
    """KEEP a give-up's tokens for 24 h after the buy instead of selling them at the 2 h time stop (the slot freed
    either way): sold at g+5 min if it graduates in the 24 h, else on the curve at 24 h. On the curve's own prices
    (cmd_curve: the last curve transaction before 2 h and before 24 h after the buy). The floor bound counts every kept
    non-graduate at the curve's start price (0.068x the graduation price), the lowest a bonding curve can go."""
    cx = json.loads((cache / "curve_x.json").read_text()) if (cache / "curve_x.json").exists() else {}
    rows = []
    for m in k24:
        r, c = first[m], cx.get(m, {})
        f = float(r["buy_fill_frac"] or r["buy_decided_frac"] or 0.9)
        s = data.get(m, {}).get("s")
        if "x2h" not in c or (m in w24 and not (s and s["x5m"])) or (m not in w24 and "x24h" not in c):
            continue
        v_ts = net(c["x2h"] / f)
        keep = net(s["x5m"] / f) if m in w24 else net(c["x24h"] / f)
        bound = keep if m in w24 else net(FLOOR_X / f)
        rows.append({"m": m, "day": day_of(late[m]["trigger"]), "x2h": c["x2h"], "late": m in w24, "v_ts": v_ts,
                     "keep": keep, "bound": bound, "drift": None if m in w24 else c["x24h"] / c["x2h"]})
    lines = [f"    KEEP instead of the time-stop sale, on the curve's own prices: {len(rows)} of the {len(k24)} "
             f"give-ups priced ({sum(r['late'] for r in rows)} late graduates); the curve at 2 h, median "
             f"{st.median(r['x2h'] for r in rows) if rows else 0:.3f}x the graduation price (the floor {FLOOR_X:.3f}x)"]
    buckets = ((0, 0.08, "at the floor (<0.08x)"), (0.08, 0.2, "0.08-0.2x"), (0.2, 0.5, "0.2-0.5x"),
               (0.5, 9, "0.5x+"))
    for a, b, label in buckets:
        sub = [r for r in rows if a <= r["x2h"] < b]
        if not sub:
            continue
        dr = [r["drift"] for r in sub if r["drift"] is not None]
        k = sum(r["late"] for r in sub)
        lo, hi = wilson(k, len(sub))
        gain = st.mean(r["keep"] - r["v_ts"] for r in sub)
        lines.append(f"      curve at 2 h {label:22} {len(sub):4d} give-ups, {k:2d} graduated within 24 h "
                     f"({k / len(sub):.0%} [{lo:.0%}, {hi:.0%}]); the others' 24 h / 2 h price, median "
                     f"{st.median(dr) if dr else 0:.2f}; keep - sell {gain:+.3f} stakes")
    for label, pick in (("every give-up", lambda r: True), ("curve at 2 h >= 0.1x", lambda r: r["x2h"] >= 0.1),
                        ("curve at 2 h >= 0.2x", lambda r: r["x2h"] >= 0.2),
                        ("curve at 2 h < 0.1x", lambda r: r["x2h"] < 0.1)):
        g = [(r["keep"] - r["v_ts"]) if pick(r) else 0.0 for r in rows]
        gb = [(r["bound"] - r["v_ts"]) if pick(r) else 0.0 for r in rows]
        if not rows:
            break
        bd = defaultdict(list)
        for r, x in zip(rows, g):
            bd[r["day"]].append(x)
        lo, hi = ci_coin(g, st.mean)
        dlo, dhi = ci_day(bd, st.mean)
        blo, bhi = ci_coin(gb, st.mean)
        lines.append(f"      keep {label:22}: {st.mean(g):+.3f} stakes a give-up [{lo:+.3f}, {hi:+.3f}] coins / "
                     f"[{dlo:+.3f}, {dhi:+.3f}] days; floor bound {st.mean(gb):+.3f} [{blo:+.3f}, {bhi:+.3f}]; a rule "
                     f"buy {st.mean(g) * len(k24) / n_bought * 100:+.2f} points (bound "
                     f"{st.mean(gb) * len(k24) / n_bought * 100:+.2f})")
    if rows:
        per_day = len(k24) / 15.0
        lines.append(f"    H1's power (the registered test on these give-ups resampled, {per_day:.1f} a day; PARK: the "
                     f"mean's 95% day interval above 0; SELL: the mean at or below 0; else INCONCLUSIVE):")
        for key, share, label in (("keep", 1.0, "as measured"), ("keep", 0.5, "half the late graduations"),
                                  ("bound", 1.0, "non-graduates at the floor")):
            for n in (300, 400, 500):
                p = h1_power(rows, n, per_day, key, share)
                lines.append(f"      {label:27} N {n}: PARK {p['PARK']:.0%}, INCONCLUSIVE {p['INCONCLUSIVE']:.0%}, "
                             f"SELL {p['SELL']:.0%}")
    return lines


def h1_power(rows: list[dict], n: int, per_day: float, key: str = "keep", late_share: float = 1.0,
             sims: int = 300, inner: int = 400, seed: int = 7) -> dict[str, float]:
    """The registered H1 verdict on N give-ups drawn from the exploratory ones (with replacement), split into days of
    `per_day`: how often each verdict comes out. key "keep": a kept non-graduate is sold at its 24 h curve price (what
    the test reads on-chain); "bound": at the floor. late_share < 1: each late graduate drawn is swapped for a
    non-graduate with probability 1 - late_share (a smaller true effect)."""
    import numpy as np

    rng = np.random.default_rng(seed)
    d = np.array([r[key] - r["v_ts"] for r in rows])
    late = np.array([r["late"] for r in rows])
    others = np.flatnonzero(~late)
    day_of_i = (np.arange(n) / per_day).astype(int)
    n_days = day_of_i.max() + 1
    out = Counter()
    for _ in range(sims):
        idx = rng.integers(0, len(rows), n)
        swap = late[idx] & (rng.random(n) > late_share)
        idx[swap] = rng.choice(others, swap.sum())
        x = d[idx]
        sums = np.bincount(day_of_i, weights=x, minlength=n_days)
        cnts = np.bincount(day_of_i, minlength=n_days)
        pick = rng.integers(0, n_days, (inner, n_days))
        ms = np.sort(sums[pick].sum(axis=1) / cnts[pick].sum(axis=1))
        out["PARK" if ms[int(0.025 * inner)] > 0 else "SELL" if x.mean() <= 0 else "INCONCLUSIVE"] += 1
    return {k: out[k] / sims for k in ("PARK", "INCONCLUSIVE", "SELL")}


def report(cache: Path, cells_out: bool) -> None:
    data = load(cache)
    grp = groups(data, cache)
    bad = [m for m, d in data.items() if not d["s"]]
    samp = json.loads((cache / "migrator_sample.json").read_text())
    mig = [v for v in samp.values() if v["migrate"]]
    sigs = json.loads((cache / "migrator_sigs.json").read_text())
    print(f"DATA: {len(data)} coins with a download, {len(bad)} without candles after graduation "
          f"({Counter(data[m]['status'] for m in bad)}); migration wallet: {len(sigs)} signatures Oct 2-16 "
          f"({len(sigs) / 15:.0f} a day), {len(samp)} sampled, {len(mig)} migrations, "
          f"{sum(v['quote'] == WSOL for v in mig)} SOL-quoted")
    print("graduation days of A:", dict(sorted(Counter(data[m]["day"] for m in
                                                      grp["A  all graduates (migration sample)"]).items())))
    print("\n".join(describe(data, grp)))
    print("\n".join(compare(data, grp)))
    lines, _ = second_entry(data, grp)
    print("\n".join(lines if cells_out else [ln for ln in lines if " buy " not in ln[:9]]))
    print("\n".join(pooled_entry(data)))
    print("\n".join(late_section(data, cache)))


def pooled_entry(data) -> list[str]:
    """Section 4 again on every downloaded graduate that held the buyback (R, T and the migration sample together,
    x5m >= 0.3): entries at 1 h, 2 h and 6 h, the 4 filters a survivor would pass, 3 holds; the best and the
    'survivors at 1 h' cell (still at 1x+ and trading), the one R cell that looked positive."""
    held = [m for m, d in data.items() if d["s"] and (d["s"]["x5m"] or 0) >= 0.3]
    cells = []
    for e in (60, 120, 360):
        for hold in (60, 360, None):
            for fname in ("all", "active", "x>=1", "active & x>=1"):
                bd = entry_returns(data, held, e, hold, FILTERS[fname])
                v = flat(bd)
                if len(v) >= 10:
                    cells.append((e, hold, fname, v, bd))
    out = ["", f"4b. THE SAME ON EVERY DOWNLOADED GRADUATE THAT HELD THE BUYBACK (x5m >= 0.3): {len(held)} coins, "
                f"{len(cells)} cells; {sum(st.mean(c[3]) > 0 for c in cells)} with a positive mean, "
                f"{sum(st.median(c[3]) > 0 for c in cells)} with a positive median"]
    for e, hold, fname, v, bd in sorted(cells, key=lambda c: -st.mean(c[3]))[:3] + \
            [c for c in cells if c[:3] == (60, 60, "active & x>=1")]:
        lo, hi = ci_day(bd, st.mean)
        out.append(f"    buy {e} min, hold {hold or 'to 24 h'}, {fname}: n {len(v)}, mean {st.mean(v):+.1%} "
                   f"[{lo:+.1%}, {hi:+.1%}] (days), without the best 2% {trimmed(v):+.1%}, median {st.median(v):+.1%}")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cache", default="/tmp/day_after_cache", help="where downloads are kept")
    ap.add_argument("--migrations", type=int, metavar="N", help="list the migrations and read a sample of N")
    ap.add_argument("--late", action="store_true", help="look up the never-graduates' later graduations")
    ap.add_argument("--download", type=int, metavar="CAP", help="download up to CAP coins' candles")
    ap.add_argument("--curve", action="store_true", help="read the give-ups' curve price at 2 h and 24 h")
    ap.add_argument("--cells", action="store_true", help="print every second-entry cell")
    a = ap.parse_args(argv)
    cache = Path(a.cache)
    cache.mkdir(parents=True, exist_ok=True)
    if a.migrations:
        cmd_migrations(cache, a.migrations)
    if a.late:
        cmd_late(cache)
    if a.download:
        cmd_download(cache, a.download)
    if a.curve:
        cmd_curve(cache)
    if not (a.migrations or a.late or a.download or a.curve):
        report(cache, a.cells)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
