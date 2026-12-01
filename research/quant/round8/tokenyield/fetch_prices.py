"""Step 4 (after PLAN.md is committed): prices. Public, keyless, about one request a second.

  python -I fetch_prices.py klines   # binance_klines/: daily klines of every kept pair, plus BTCUSDT and SOLUSDT
  python -I fetch_prices.py check    # llama_coins/: DefiLlama's price of each kept CoinGecko id at 3 dates
"""
import io
import json
import re
import sys
import urllib.parse
import zipfile
from datetime import datetime, timezone

sys.path.insert(0, __import__("os").path.dirname(__file__))
from common import BAPI, COINS, HERE, VISION, get, newdir, save  # noqa: E402

START_MS = int(datetime(2019, 1, 1, tzinfo=timezone.utc).timestamp() * 1000)
END_MS = int(datetime(2026, 12, 1, tzinfo=timezone.utc).timestamp() * 1000)  # candles opening before Dec 1
DAY_MS = 86_400_000


def kept():
    toks = json.loads((HERE / "tokens.json").read_text())
    # only tokens with a supply file can ever be eligible (PLAN.md section 3.6), so only they are downloaded
    return [t for t in toks if not t["excluded"] and t["emissions"]]


def api_daily(sym, out):
    p = out / f"{sym}.json"
    if p.exists():
        return
    rows, start = [], START_MS
    while True:
        b = get(f"{BAPI}/klines?symbol={sym}&interval=1d&startTime={start}&limit=1000", ok404=True)
        r = json.loads(b) if b else []
        r = [x for x in r if x[0] < END_MS]
        rows += r
        if len(r) < 1000:
            break
        start = r[-1][0] + DAY_MS
    save(p, json.dumps(rows).encode())


def zip_daily(sym, months, out):
    """Pairs the API no longer knows: data.binance.vision monthly 1d zips, parsed into the API's row format."""
    p = out / f"{sym}.json"
    if p.exists():
        return
    rows = []
    for ym in months:
        b = get(f"{VISION}/data/spot/monthly/klines/{sym}/1d/{sym}-1d-{ym}.zip", ok404=True)
        if not b:
            continue
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            for name in z.namelist():
                for line in z.read(name).decode().splitlines():
                    f = line.split(",")
                    if not f or not f[0].isdigit():
                        continue
                    t = int(f[0])
                    t = t // 1000 if t > 10**14 else t  # some newer files are in microseconds
                    rows.append([t] + f[1:])
    rows = sorted(r for r in rows if r[0] < END_MS)
    save(p, json.dumps(rows).encode())


def cmd_klines():
    months = json.loads((newdir("binance_months") / "months.json").read_text())
    out = newdir("binance_klines")
    syms = sorted({t["pair"] for t in kept()} | {"BTCUSDT", "SOLUSDT"})
    for i, t in enumerate(syms):
        if not re.fullmatch(r"[A-Z0-9]{1,20}USDT", t):
            continue
        tok = next((k for k in kept() if k["pair"] == t), None)
        if tok is None or tok["pair_status"] != "S3 only":
            api_daily(t, out)
        else:
            zip_daily(t, months.get(t, []), out)
        if i % 20 == 0:
            print(i, len(syms), t, flush=True)
    print("done", len(syms))


def cmd_check():
    """For the price-level check of PLAN.md: DefiLlama's (CoinGecko-based) price at 3 dates per token, chosen from
    the pair's Binance history (25%, 50% and 75% through it, from 2020-01-01)."""
    out = newdir("llama_coins")
    kl = newdir("binance_klines")
    for i, t in enumerate(kept()):
        p = out / f"{t['gecko_id']}.json"
        if p.exists():
            continue
        try:
            rows = json.loads((kl / f"{t['pair']}.json").read_text())
        except (OSError, ValueError):
            continue
        rows = [r for r in rows if r[0] >= int(datetime(2020, 1, 1, tzinfo=timezone.utc).timestamp() * 1000)]
        if len(rows) < 10:
            save(p, b"{}")
            continue
        stamps = [int(rows[int(len(rows) * q)][0] / 1000) + 86400 for q in (0.25, 0.5, 0.75)]  # each day's close
        q = urllib.parse.quote(json.dumps({f"coingecko:{t['gecko_id']}": stamps}, separators=(",", ":")))
        b = get(f"{COINS}/batchHistorical?coins={q}&searchWidth=6h", ok404=True)
        save(p, json.dumps({"stamps": stamps, "resp": json.loads(b) if b else None}).encode())
        if i % 20 == 0:
            print(i, t["gecko_id"], flush=True)
    print("done")


if __name__ == "__main__":
    {"klines": cmd_klines, "check": cmd_check}[sys.argv[1]]()
