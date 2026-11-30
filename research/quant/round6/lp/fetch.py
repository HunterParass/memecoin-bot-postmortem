"""Download the raw public history for the LP-vs-staking study (round 6).

Public, read-only, keyless endpoints only, one request every 1.1 s or slower, a generic User-Agent. Nothing is signed
or sent on-chain. Each source goes to its own folder under --raw. Re-running skips files already downloaded, except
the snapshots (each run of `snap` adds a new timestamped read).

  python -I fetch.py --raw /path/to/scratch/r6lp llama binance jito kamino meteora
  python -I fetch.py --raw /path/to/scratch/r6lp snap        # today's pool state; run 3+ times, 1 h apart

Sources:
  llama    DefiLlama pool charts (TVL, apyBase, apyReward, daily)   https://yields.llama.fi/chart/<id>
  binance  SOLUSDT 1-minute candles                                https://data.binance.vision
  jito     JitoSOL pool value in SOL, daily                        https://kobe.mainnet.jito.network
  kamino   Kamino liquidity vault list and daily history           https://api.kamino.finance
  meteora  Meteora DLMM daily volume and fees                      https://dlmm.datapi.meteora.ag
  snap     today's active liquidity, price, TVL (Orca API, Raydium API, chain via public RPC)
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import time
from pathlib import Path

import httpx

GAP_S = 1.1
UA = {"User-Agent": "research-script/1.0"}
T0 = dt.date(2025, 2, 1)
END = dt.date(2026, 11, 30)        # exclusive
_last = [0.0]

SOL = "So11111111111111111111111111111111111111112"
USDC = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
JITOSOL = "J1toso1uCk3RLmjorhTtrVwY9HJ7X8V9yYac6Y7kGCPn"
MSOL = "mSoLzYCxHdYgdzU16g5QSh3i5K3z3KZK7ytfqcJm7So"

LLAMA = {
    "orca_sol_usdc": "a5c85bc8-eb41-45c0-a520-d18d7529c0d8",
    "ray_clmm_sol_usdc": "709f121d-d3b4-44da-b3d0-47bc16f5400b",
    "ray_amm_sol_usdc": "12edc6f3-4926-4b4f-b97c-38ef6a458574",
    "orca_sol_jitosol": "923d43c8-455e-4196-9b5d-afcc966c934f",
    "ray_clmm_jitosol_sol": "ce89c76d-e6d5-4de0-9706-df3f33d309c7",
}
METEORA = {"met_sol_usdc_bs4": "5rCf1DM8LjKTw4YqhnoLcngyZYeNnQqztScTogYHAS6"}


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


def fetch_llama(c: httpx.Client, raw: Path) -> None:
    for name, pid in LLAMA.items():
        f = raw / "llama" / f"chart_{name}.json"
        if f.exists():
            continue
        r = get(c, f"https://yields.llama.fi/chart/{pid}", timeout=120)
        r.raise_for_status()
        save(f, r.content)
    print("llama: ok")


def fetch_binance(c: httpx.Client, raw: Path) -> None:
    out = raw / "binance"
    base = "https://data.binance.vision/data/spot"
    for y, m in months(T0, dt.date(2026, 10, 1)):
        url = f"{base}/monthly/klines/SOLUSDT/1m/SOLUSDT-1m-{y}-{m:02d}.zip"
        f = out / url.rsplit("/", 1)[1]
        if f.exists():
            continue
        r = get(c, url, timeout=120)
        if r.status_code == 200:
            save(f, r.content)
        else:
            print(f"binance: {r.status_code} {url}")
    d = dt.date(2026, 11, 1)
    while d < END:
        url = f"{base}/daily/klines/SOLUSDT/1m/SOLUSDT-1m-{d.isoformat()}.zip"
        f = out / url.rsplit("/", 1)[1]
        if not f.exists():
            r = get(c, url, timeout=120)
            if r.status_code == 200:
                save(f, r.content)
            else:
                print(f"binance: {r.status_code} {url}")
        d += dt.timedelta(days=1)
    print("binance: ok")


def fetch_jito(c: httpx.Client, raw: Path) -> None:
    f = raw / "jito" / "stake_pool_stats.json"
    if f.exists():
        return
    r = post(c, "https://kobe.mainnet.jito.network/api/v1/stake_pool_stats", {
        "bucket_type": "Daily",
        "range_filter": {"start": "2025-01-01T00:00:00Z", "end": f"{END.isoformat()}T23:59:59Z"},
        "sort_by": {"field": "BlockTime", "order": "Asc"}})
    r.raise_for_status()
    save(f, r.content)
    print("jito: ok")


def kamino_candidates(raw: Path) -> list[dict]:
    """Kamino strategies of the three pairs with status LIVE, SHADOW or DEPRECATED (the plan's rule)."""
    names = {SOL: "SOL", USDC: "USDC", JITOSOL: "JITOSOL", MSOL: "MSOL"}
    pairs = {("SOL", "USDC"): "sol_usdc", ("JITOSOL", "SOL"): "jitosol_sol", ("MSOL", "SOL"): "msol_sol"}
    out = []
    for s in json.loads((raw / "kamino" / "strategies.json").read_text()):
        a, b = names.get(s["tokenAMint"]), names.get(s["tokenBMint"])
        if not a or not b or s["status"] not in ("LIVE", "SHADOW", "DEPRECATED"):
            continue
        key = tuple(sorted((a, b)))
        if key in pairs:
            out.append({**s, "pair": pairs[key]})
    return out


def fetch_kamino(c: httpx.Client, raw: Path) -> None:
    out = raw / "kamino"
    f = out / "strategies.json"
    if not f.exists():
        r = get(c, "https://api.kamino.finance/strategies?env=mainnet-beta", timeout=120)
        r.raise_for_status()
        save(f, r.content)
    cands = kamino_candidates(raw)
    save(out / "candidates.json", json.dumps(cands, indent=1).encode())
    # daily history, in pieces of ~4 months so no single answer is huge
    cuts = [dt.date(2025, 1, 1), dt.date(2025, 5, 1), dt.date(2025, 9, 1), dt.date(2026, 1, 1),
            dt.date(2026, 5, 1), dt.date(2026, 9, 1), END + dt.timedelta(days=1)]
    for s in cands:
        for a, b in zip(cuts[:-1], cuts[1:]):
            g = out / "history" / f"{s['address']}_{a.isoformat()}.json"
            if g.exists():
                continue
            url = (f"https://api.kamino.finance/v2/strategies/{s['address']}/history?env=mainnet-beta"
                   f"&start={a.isoformat()}T00:00:00Z&end={b.isoformat()}T00:00:00Z")
            r = get(c, url, timeout=120)
            if r.status_code == 200:
                save(g, r.content)
            else:
                print(f"kamino history {s['address']} {a}: {r.status_code}")
    print(f"kamino: {len(cands)} candidates")


def fetch_kamino_metrics(c: httpx.Client, raw: Path, addresses: list[str]) -> None:
    """Daily fees and pool volume for the chosen vaults (metrics/history)."""
    out = raw / "kamino" / "metrics"
    cuts = [dt.date(2025, 1, 1), dt.date(2025, 7, 1), dt.date(2026, 1, 1), dt.date(2026, 7, 1),
            END + dt.timedelta(days=1)]
    for addr in addresses:
        for a, b in zip(cuts[:-1], cuts[1:]):
            g = out / f"{addr}_{a.isoformat()}.json"
            if g.exists():
                continue
            url = (f"https://api.kamino.finance/strategies/{addr}/metrics/history?env=mainnet-beta"
                   f"&start={a.isoformat()}T00:00:00Z&end={b.isoformat()}T00:00:00Z")
            r = get(c, url, timeout=120)
            if r.status_code == 200:
                save(g, r.content)
            else:
                print(f"kamino metrics {addr} {a}: {r.status_code}")


def fetch_meteora(c: httpx.Client, raw: Path) -> None:
    out = raw / "meteora"
    r = get(c, "https://dlmm.datapi.meteora.ag/pools?query=JitoSOL-SOL&sort_by=tvl:desc&page_size=5", timeout=60)
    save(out / "pools_jitosol.json", r.content)
    pools = dict(METEORA)
    try:
        top = json.loads(r.content)["data"][0]
        pools["met_jitosol_sol"] = top["address"]
    except (KeyError, IndexError, ValueError):
        print("meteora: no JitoSOL-SOL pool found")
    for name, addr in pools.items():
        r = get(c, f"https://dlmm.datapi.meteora.ag/pools/{addr}", timeout=60)
        save(out / f"pool_{name}.json", r.content)
        # the API refuses long ranges: 30-day windows
        a = dt.datetime(2025, 1, 1, tzinfo=dt.timezone.utc)
        stop = dt.datetime(2026, 11, 30, tzinfo=dt.timezone.utc)
        while a < stop:
            b = min(a + dt.timedelta(days=30), stop)
            f = out / f"volume_{name}_{a.date().isoformat()}.json"
            if not f.exists():
                r = get(c, f"https://dlmm.datapi.meteora.ag/pools/{addr}/volume/history?timeframe=24h"
                           f"&start_time={int(a.timestamp())}&end_time={int(b.timestamp()) - 1}", timeout=120)
                if r.status_code == 200 and b"time range" not in r.content:
                    save(f, r.content)
                else:
                    print(f"meteora {name} {a.date()}: {r.status_code} {r.content[:80]!r}")
            a = b
    print("meteora: ok")


def fetch_snap(c: httpx.Client, raw: Path) -> None:
    """Today's pool state: active liquidity, price, TVL. Each run saves a new timestamped read."""
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S")
    out = raw / "snap" / stamp
    for name, pair in (("orca_sol_usdc", (SOL, USDC)), ("orca_sol_jitosol", (SOL, JITOSOL))):
        r = get(c, f"https://api.orca.so/v2/solana/pools?tokensBothOf={pair[0]},{pair[1]}"
                   f"&sortBy=tvl&sortDirection=desc&size=5", timeout=60)
        save(out / f"{name}.json", r.content)
    ray = {}
    for name, pair in (("ray_sol_usdc", (SOL, USDC)), ("ray_jitosol_sol", (SOL, JITOSOL))):
        r = get(c, f"https://api-v3.raydium.io/pools/info/mint?mint1={pair[0]}&mint2={pair[1]}"
                   f"&poolType=all&poolSortField=liquidity&sortType=desc&pageSize=10&page=1", timeout=60)
        save(out / f"{name}.json", r.content)
        try:
            for p in json.loads(r.content)["data"]["data"]:
                if p.get("type") == "Concentrated":
                    ray.setdefault(name, []).append(p["id"])
        except (KeyError, ValueError):
            print(f"snap: raydium {name} unreadable")
    ids = [i for v in ray.values() for i in v[:3]]
    if ids:
        r = post(c, "https://api.mainnet-beta.solana.com", {
            "jsonrpc": "2.0", "id": 1, "method": "getMultipleAccounts",
            "params": [ids, {"encoding": "base64"}]})
        save(out / "ray_accounts.json", json.dumps({"ids": ids, "resp": r.json()}).encode())
    r = get(c, "https://yields.llama.fi/pools", timeout=120)
    keep = set(LLAMA.values())
    rows = [p for p in r.json()["data"] if p["pool"] in keep]
    save(out / "llama_today.json", json.dumps(rows).encode())
    print(f"snap: {stamp}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("what", nargs="+")
    ap.add_argument("--kamino-metrics", default="")
    a = ap.parse_args()
    raw = Path(a.raw)
    with httpx.Client(headers=UA, timeout=60, follow_redirects=True) as c:
        for w in a.what:
            {"llama": fetch_llama, "binance": fetch_binance, "jito": fetch_jito, "kamino": fetch_kamino,
             "meteora": fetch_meteora, "snap": fetch_snap}[w](c, raw)
        if a.kamino_metrics:
            fetch_kamino_metrics(c, raw, a.kamino_metrics.split(","))


if __name__ == "__main__":
    sys.exit(main())
