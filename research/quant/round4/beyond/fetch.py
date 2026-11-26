"""Download the raw public history for the beyond-memecoins yield study (round 4).

Public, read-only, keyless endpoints only, one request every 1.2 s or slower. Nothing is signed or sent on-chain.
Raw files go to a scratch folder (argument --raw, default $BEYOND_RAW); analyze.py turns them into the small CSVs in
this folder. Re-running skips files already downloaded (except the "latest" snapshots).

  python fetch.py --raw /path/to/scratch/dl [--only hl,binance,...]

Sources (see RESULTS.md for what each one is):
  hl        Hyperliquid SOL perp funding, hourly           POST https://api.hyperliquid.xyz/info
  binance   Binance SOLUSDT perp funding (8 h) + spot 1 h  https://data.binance.vision
  okx       OKX SOL-USDT-SWAP funding (API keeps ~3 months) https://www.okx.com/api/v5/public/funding-rate-history
  velocity  Velocity (relaunched Drift) SOL-PERP funding   https://data.velocity.exchange/market/SOL-PERP/fundingRates/Y/M/D
  pacifica  Pacifica SOL perp funding, hourly              https://api.pacifica.fi/api/v1/funding_rate/history
  jito      JitoSOL pool lamports and supply, daily        POST https://kobe.mainnet.jito.network/api/v1/stake_pool_stats
  kamino    Kamino main market SOL/USDC/USDT reserves      https://api.kamino.finance/kamino-market/.../metrics/history
  llama     DefiLlama yield charts and LST/SOL prices      https://yields.llama.fi/chart/<pool>, https://coins.llama.fi
  chain     today's on-chain values (Jito pool, mSOL)      https://api.mainnet-beta.solana.com, api.marinade.finance
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import json
import os
import struct
import sys
import time
from pathlib import Path

import httpx

GAP_S = 1.2
START = dt.date(2024, 11, 1)
END = dt.date(2026, 11, 26)          # the study's last day (exclusive for daily files)
UA = {"User-Agent": "research-script/1.0"}
_last = [0.0]


def _wait() -> None:
    d = time.time() - _last[0]
    if d < GAP_S:
        time.sleep(GAP_S - d)
    _last[0] = time.time()


def get(c: httpx.Client, url: str, **kw) -> httpx.Response:
    _wait()
    return c.get(url, **kw)


def post(c: httpx.Client, url: str, body: dict) -> httpx.Response:
    _wait()
    return c.post(url, json=body)


def save(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".part")
    tmp.write_bytes(data)
    tmp.replace(path)


def months(a: dt.date, b: dt.date):
    y, m = a.year, a.month
    while (y, m) <= (b.year, b.month):
        yield y, m
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def days(a: dt.date, b: dt.date):
    d = a
    while d < b:
        yield d
        d += dt.timedelta(days=1)


# ---------------------------------------------------------------------------------------------------------------
def fetch_hl(c: httpx.Client, raw: Path) -> None:
    out = raw / "hl"
    t = int(dt.datetime(START.year, START.month, START.day, tzinfo=dt.timezone.utc).timestamp() * 1000)
    end = int(dt.datetime(END.year, END.month, END.day, tzinfo=dt.timezone.utc).timestamp() * 1000)
    i = 0
    while t < end:
        f = out / f"funding_{t}.json"
        if f.exists():
            rows = json.loads(f.read_text())
        else:
            r = post(c, "https://api.hyperliquid.xyz/info", {"type": "fundingHistory", "coin": "SOL", "startTime": t})
            r.raise_for_status()
            rows = r.json()
            save(f, r.content)
        if not rows:
            break
        t = rows[-1]["time"] + 1
        i += 1
    print(f"hl: {i} chunks")


def fetch_binance(c: httpx.Client, raw: Path) -> None:
    out = raw / "binance"
    n = 0
    last_full = dt.date(2026, 10, 1)
    for y, m in months(START, last_full):
        for kind, url in (
            ("funding", f"https://data.binance.vision/data/futures/um/monthly/fundingRate/SOLUSDT/"
                        f"SOLUSDT-fundingRate-{y}-{m:02d}.zip"),
            ("spot1h", f"https://data.binance.vision/data/spot/monthly/klines/SOLUSDT/1h/SOLUSDT-1h-{y}-{m:02d}.zip"),
        ):
            f = out / kind / url.rsplit("/", 1)[1]
            if f.exists():
                continue
            r = get(c, url)
            if r.status_code == 200:
                save(f, r.content)
                n += 1
            else:
                print(f"binance: {r.status_code} {url}")
    for d in days(dt.date(2026, 11, 1), END):
        url = f"https://data.binance.vision/data/spot/daily/klines/SOLUSDT/1h/SOLUSDT-1h-{d.isoformat()}.zip"
        f = out / "spot1h" / url.rsplit("/", 1)[1]
        if f.exists():
            continue
        r = get(c, url)
        if r.status_code == 200:
            save(f, r.content)
            n += 1
    # November's funding: the monthly file appears only after the month ends; try the public futures API
    f = out / "funding_nov2026_api.json"
    if not f.exists():
        try:
            st = int(dt.datetime(2026, 11, 1, tzinfo=dt.timezone.utc).timestamp() * 1000)
            r = get(c, "https://fapi.binance.com/fapi/v1/fundingRate",
                    params={"symbol": "SOLUSDT", "startTime": st, "limit": 1000})
            if r.status_code == 200:
                save(f, r.content)
            else:
                print(f"binance fapi: HTTP {r.status_code} (November funding from Hyperliquid/OKX only)")
        except httpx.HTTPError as e:
            print(f"binance fapi: {type(e).__name__} (November funding from Hyperliquid/OKX only)")
    print(f"binance: {n} new files")


def fetch_okx(c: httpx.Client, raw: Path) -> None:
    out = raw / "okx"
    after = None
    rows_all = []
    for _ in range(40):
        params = {"instId": "SOL-USDT-SWAP", "limit": 100}
        if after:
            params["after"] = after
        r = get(c, "https://www.okx.com/api/v5/public/funding-rate-history", params=params)
        if r.status_code != 200:
            print(f"okx: HTTP {r.status_code}")
            break
        data = r.json().get("data", [])
        if not data:
            break
        rows_all += data
        after = data[-1]["fundingTime"]
    save(out / "funding_api.json", json.dumps(rows_all).encode())
    print(f"okx: {len(rows_all)} rows")


def fetch_velocity(c: httpx.Client, raw: Path) -> None:
    out = raw / "velocity"
    n = 0
    for d in days(dt.date(2026, 5, 1), END + dt.timedelta(days=1)):
        f = out / f"SOL-PERP_{d.isoformat()}.json"
        if f.exists() and d < END:
            continue
        r = get(c, f"https://data.velocity.exchange/market/SOL-PERP/fundingRates/{d.year}/{d.month:02d}/{d.day:02d}")
        if r.status_code != 200:
            print(f"velocity: HTTP {r.status_code} {d}")
            continue
        save(f, r.content)
        n += 1
    # snapshots: the market's fees, open interest and volume today; spot deposit/borrow totals; what its fees pay
    # into the recovery pool for the April 2026 hack's victims (US$ with 6 decimals)
    r = get(c, "https://data.velocity.exchange/stats/markets")
    save(out / "stats_markets_latest.json", r.content)
    for rng in ("24h", "7d", "30d"):
        r = get(c, "https://data.velocity.exchange/recovery-pool/fees", params={"range": rng})
        save(out / f"recovery_pool_fees_{rng}.json", r.content)
    print(f"velocity: {n} days")


def fetch_capacity(c: httpx.Client, raw: Path) -> None:
    """Today's SOL perp volume and open interest at each venue: how much a 10-20 SOL hedge is next to the market."""
    out = raw / "capacity"
    r = post(c, "https://api.hyperliquid.xyz/info", {"type": "metaAndAssetCtxs"})
    save(out / "hl_meta_ctxs.json", r.content)
    r = get(c, "https://api.pacifica.fi/api/v1/info/prices")
    save(out / "pacifica_prices.json", r.content)
    print("capacity: ok")


def fetch_pacifica(c: httpx.Client, raw: Path) -> None:
    """Pacifica (an order-book perp venue settling on Solana): hourly SOL funding, newest first, cursor pages."""
    out = raw / "pacifica"
    cursor, rows_all = None, []
    for _ in range(20):
        params = {"symbol": "SOL", "limit": 4000}
        if cursor:
            params["cursor"] = cursor
        r = get(c, "https://api.pacifica.fi/api/v1/funding_rate/history", params=params)
        if r.status_code != 200:
            print(f"pacifica: HTTP {r.status_code}")
            break
        j = r.json()
        rows_all += j.get("data", [])
        cursor = j.get("next_cursor")
        if not j.get("has_more") or not cursor:
            break
    save(out / "funding_SOL.json", json.dumps(rows_all).encode())
    r = get(c, "https://api.pacifica.fi/api/v1/info")
    save(out / "info_latest.json", r.content)
    print(f"pacifica: {len(rows_all)} rows")


def fetch_jito(c: httpx.Client, raw: Path) -> None:
    r = post(c, "https://kobe.mainnet.jito.network/api/v1/stake_pool_stats", {
        "bucket_type": "Daily",
        "range_filter": {"start": f"{START.isoformat()}T00:00:00Z", "end": f"{END.isoformat()}T23:59:59Z"},
        "sort_by": {"field": "BlockTime", "order": "Asc"}})
    r.raise_for_status()
    save(raw / "jito" / "stake_pool_stats.json", r.content)
    print("jito: ok")


KAMINO_MAIN = "7u3HeHxYDLhnCoErrtycNokbQYbWGzLs6JSDqGAv5PfF"
KAMINO_RESERVES = {
    "SOL": "d4A2prbA2whesmvHaL88BH6Ewn5N4bTSU2Ze8P6Bc4Q",
    "USDC": "D6q6wuQSrifJKZYpR1M8R4YawnLDtDsMmWM1NbBmgJ59",
    "USDT": "H3t6qZ1JkguCNTi9uzVKqQ7dvt2cum4XiXWom6Gn5e5S",
}


def fetch_kamino(c: httpx.Client, raw: Path) -> None:
    out = raw / "kamino"
    for sym, res in KAMINO_RESERVES.items():
        # in yearly pieces, so no single answer is huge
        for a, b in ((START, dt.date(2025, 11, 1)), (dt.date(2025, 11, 1), END + dt.timedelta(days=1))):
            f = out / f"{sym}_{a.isoformat()}_{b.isoformat()}.json"
            if f.exists() and b <= END:
                continue
            r = get(c, f"https://api.kamino.finance/kamino-market/{KAMINO_MAIN}/reserves/{res}/metrics/history",
                    params={"env": "mainnet-beta", "start": a.isoformat(), "end": b.isoformat(), "frequency": "day"},
                    timeout=120)
            if r.status_code != 200:
                print(f"kamino: HTTP {r.status_code} {sym} {a}")
                continue
            save(f, r.content)
    print("kamino: ok")


# DefiLlama yield pools (ids from https://yields.llama.fi/pools, read Nov 26 2026); the label says what each is
LLAMA_POOLS = {
    "jitosol": "0e7d0722-9054-4907-8593-567b353c0900",
    "msol": "b3f93865-5ec8-4662-90a0-11808e0aa2bd",
    "inf": "3075a746-bdd1-4aac-bcd5-b035abee2622",
    "jupsol": "52bd72a7-9e81-4112-abb4-71673e8de9bf",
    "dsol": "296651fc-25f6-4434-b8ec-17c2af9808da",
    "jupiterlend_usdc": "d783c8df-e2ed-44b4-8317-161ccc1b5f06",
    "jupiterlend_wsol": "19721758-74e1-4a0c-acf8-6903257b80e5",
    "save_sol": "1170b465-309b-4026-b10d-abdf7b1ac369",
    "save_usdc": "dde4c16c-504d-470b-9404-006287ce0906",
    "loopscale_usdc": "432cb0b0-7087-4a4e-94e9-6c8092c05539",
}
LST_MINTS = {
    "JitoSOL": "J1toso1uCk3RLmjorhTtrVwY9HJ7X8V9yYac6Y7kGCPn",
    "mSOL": "mSoLzYCxHdYgdzU16g5QSh3i5K3z3KZK7ytfqcJm7So",
    "INF": "5oVNBeEEQvYi1cX3ir8Dx5n1P7pdxydbGF2X4TxVusJm",
    "jupSOL": "jupSoLaHXQiZZTSfEWMTRRgpnyFm8f6sZdosWBjx93v",
}


def fetch_llama(c: httpx.Client, raw: Path) -> None:
    out = raw / "llama"
    # the pool list, to find MarginFi's (Project 0) SOL and USDC pools and Kamino's main-market ones if listed
    f = out / "pools.json"
    if not f.exists():
        r = get(c, "https://yields.llama.fi/pools", timeout=120)
        save(f, r.content)
    pools = json.loads(f.read_text())["data"]
    extra = {}
    for p in pools:
        if p["chain"] != "Solana":
            continue
        if p["project"] in ("project-0", "marginfi-lending", "marginfi") and p["symbol"] in ("SOL", "USDC"):
            extra[f"marginfi_{p['symbol'].lower()}_{p['pool'][:4]}"] = p["pool"]
    for name, pool in {**LLAMA_POOLS, **extra}.items():
        f = out / f"chart_{name}.json"
        if f.exists():
            continue
        r = get(c, f"https://yields.llama.fi/chart/{pool}", timeout=120)
        if r.status_code == 200:
            save(f, r.content)
        else:
            print(f"llama chart {name}: HTTP {r.status_code}")
    # daily prices of each LST and SOL: one coin and ~380 days a request (the API refuses ~2,000 points at once)
    coins = {"SOL": "coingecko:solana", **{k: f"solana:{m}" for k, m in LST_MINTS.items()}}
    for name, coin in coins.items():
        for a in (START, dt.date(2025, 11, 1)):
            f = out / f"prices_{name}_{a.isoformat()}.json"
            if f.exists():
                continue
            st = int(dt.datetime(a.year, a.month, a.day, tzinfo=dt.timezone.utc).timestamp())
            r = get(c, f"https://coins.llama.fi/chart/{coin}", params={"start": st, "span": 380, "period": "1d"},
                    timeout=120)
            if r.status_code == 200:
                save(f, r.content)
            else:
                print(f"llama prices {name}: HTTP {r.status_code}")
    print("llama: ok")


JITO_POOL = "Jito4APyf642JPZPx3hGc6WWJ8zPKtRbRs4P815Awbb"


def fetch_chain(c: httpx.Client, raw: Path) -> None:
    out = raw / "chain"
    snap = {"read_at": dt.datetime.now(dt.timezone.utc).isoformat()}
    r = post(c, "https://api.mainnet-beta.solana.com", {"jsonrpc": "2.0", "id": 1, "method": "getAccountInfo",
                                                          "params": [JITO_POOL, {"encoding": "base64"}]})
    v = r.json()["result"]["value"]
    data = base64.b64decode(v["data"][0])
    total, supply = struct.unpack_from("<QQ", data, 258)      # SPL stake pool: total_lamports, pool_token_supply
    snap["jito_total_lamports"] = total
    snap["jito_pool_token_supply"] = supply
    snap["jito_sol_per_token"] = total / supply
    try:
        snap["msol_price_sol"] = float(get(c, "https://api.marinade.finance/msol/price_sol").text)
    except (httpx.HTTPError, ValueError) as e:
        snap["msol_err"] = type(e).__name__
    save(out / "snapshot.json", json.dumps(snap, indent=1).encode())
    print("chain:", snap)


SOURCES = {"hl": fetch_hl, "binance": fetch_binance, "okx": fetch_okx, "velocity": fetch_velocity,
           "pacifica": fetch_pacifica, "capacity": fetch_capacity,
           "jito": fetch_jito, "kamino": fetch_kamino, "llama": fetch_llama, "chain": fetch_chain}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default=os.environ.get("BEYOND_RAW"), help="folder for the raw downloads")
    ap.add_argument("--only", default=",".join(SOURCES))
    a = ap.parse_args()
    if not a.raw:
        sys.exit("give --raw (or set BEYOND_RAW)")
    raw = Path(a.raw)
    with httpx.Client(timeout=60, headers=UA, follow_redirects=True) as c:
        for name in a.only.split(","):
            try:
                SOURCES[name](c, raw)
            except Exception as e:     # one source failing shouldn't stop the others
                print(f"{name}: FAILED {type(e).__name__}: {e}")


if __name__ == "__main__":
    main()
