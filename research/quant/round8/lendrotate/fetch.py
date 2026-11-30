"""Download the public, keyless data for the lending-rotation study (raw files go to the scratch folder only).

Usage (from the repository root):
    .venv/bin/python -I research/quant/round8/lendrotate/fetch.py <source> [<source> ...]

Sources (each into its own folder under RAW):
    pools     DefiLlama pool list (names, chains, TVL, ids)        https://yields.llama.fi/pools
    llama     DefiLlama daily APY/TVL per pool                     https://yields.llama.fi/chart/<pool>
    kamino    Kamino main market USDC and SOL reserves (cross-check) https://api.kamino.finance/...
    treasury  US Treasury daily bill rates, 2022-2026               https://home.treasury.gov/...
    prices    daily ETH, SOL, BTC prices in US$                     https://coins.llama.fi/chart/<coin>
    gasblocks Ethereum block numbers on the 1st of each month      https://coins.llama.fi/block/ethereum/<ts>
    gas       Ethereum base fee and median tip, one 1,024-block window a day  rpc.flashbots.net eth_feeHistory
    hacks     DefiLlama's public hacks list                        https://api.llama.fi/hacks
    jito      JitoSOL pool's daily SOL per token (the SOL benchmark) kobe.mainnet.jito.network stake_pool_stats

About one request a second; a generic User-Agent with no name or contact.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import ssl
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

RAW = Path("/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8lendrotate")
UA = "research-script"
CTX = ssl.create_default_context(cafile=os.environ.get("SSL_CERT_FILE"))
_last = [0.0]

# Pool ids from https://yields.llama.fi/pools (read Nov 30 2026, names and TVL only). Labels say what each is.
POOLS = {
    # Solana, USDC
    "sol_usdc_kamino": "d2141a59-c199-4be7-8d4b-c8223954836b",      # kamino-lend USDC, history since late 2023
    "sol_usdc_save": "dde4c16c-504d-470b-9404-006287ce0906",        # save (Solend) Main Pool USDC
    "sol_usdc_jupiter": "d783c8df-e2ed-44b4-8317-161ccc1b5f06",     # jupiter-lend USDC Earn
    "sol_usdc_marginfi": "696684da-0982-4270-b7b7-bd9cd9c65687",    # project-0 (MarginFi) USDC, longest-listed
    # Solana, SOL
    "sol_sol_kamino": "525b2dab-ea6a-4cbc-a07f-84ce561d1f83",       # kamino-lend SOL, history since late 2023
    "sol_sol_save": "1170b465-309b-4026-b10d-abdf7b1ac369",         # save Main Pool SOL
    "sol_sol_jupiter": "19721758-74e1-4a0c-acf8-6903257b80e5",      # jupiter-lend WSOL Earn
    "sol_sol_marginfi": "e50fcaac-4200-476b-873c-aa3bcba0b35b",     # project-0 (MarginFi) SOL, longest-listed
    "jitosol": "0e7d0722-9054-4907-8593-567b353c0900",              # JitoSOL staking (the SOL benchmark)
    # Ethereum, USDC
    "eth_usdc_aave": "aa70268e-4b52-42bf-a116-608b370f9501",        # aave-v3 Core market USDC
    "eth_usdc_compound": "7da72d09-56ca-4ec5-a45f-59114353e487",    # compound-v3 cUSDCv3
    "eth_usdc_sparklend": "65ce8276-b4d9-41ba-9f6f-21fc374cf9bc",   # sparklend USDC
    "eth_usdc_sparksavings": "c5c74dd1-995c-4445-9d84-3e710bad7d52",  # spark-savings sUSDC
    "eth_usdc_morpho_steak1": "931ea9be-5f4d-428e-beaf-205fc5b4e2b5",  # morpho-blue vault STEAKUSDC
    "eth_usdc_morpho_steak2": "b55f43a8-f444-4cd8-a3a4-0a4e786ba566",  # morpho-blue vault STEAKUSDC (second)
    "eth_usdc_morpho_gtprime": "71b34441-5a46-431b-a9b3-8c081cd0d74c",  # morpho-blue vault GTUSDCP
    "eth_usdc_morpho_arm": "d2a99602-b0c7-4f6a-a329-82bdaad3df0c",     # morpho-blue vault ARMUSDCS
    "eth_usdc_morpho_bbq": "f8d7740c-4cef-420e-a944-1b7caffde643",     # morpho-blue vault BBQUSDC
    "eth_usdc_morpho_rox": "caa9ffc0-2983-4c18-9556-4e3ad4dfe6ac",     # morpho-blue vault ROXUSDCY
    "eth_usdc_morpho_pendle": "d73fcfed-a2ca-5314-a94b-a841982df77f",  # morpho-blue vault PENDLEUSDC
    "eth_usdc_morpho_gtfrontier": "ff113246-f6e0-4e10-b92c-abd3cd1d7dd6",  # morpho-blue vault GTUSDCF
    "eth_usdc_morpho_kpkyield": "4c1b8c3d-3b3d-4dac-b334-49c405d9bf8f",  # morpho-blue vault KPK-USDC-YIELD
    "eth_usdc_morpho_kpkprime": "052e3f85-e489-4bee-9e34-c7898ef1d449",  # morpho-blue vault KPK-USDC-PRIME
}

KAMINO_MAIN = "7u3HeHxYDLhnCoErrtycNokbQYbWGzLs6JSDqGAv5PfF"
KAMINO_RESERVES = {"USDC": "D6q6wuQSrifJKZYpR1M8R4YawnLDtDsMmWM1NbBmgJ59",
                   "SOL": "d4A2prbA2whesmvHaL88BH6Ewn5N4bTSU2Ze8P6Bc4Q"}
TREASURY = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/"
            "{y}/all?type=daily_treasury_bill_rates&field_tdr_date_value={y}&page&_format=csv")
RPC = "https://rpc.flashbots.net"
GAS_START = dt.date(2023, 1, 1)
END = dt.date(2026, 11, 29)


def get(url: str, data: bytes | None = None, timeout: int = 120) -> bytes:
    wait = 1.1 - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    headers = {"User-Agent": UA}
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers)
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
                _last[0] = time.time()
                return r.read()
        except (urllib.error.URLError, TimeoutError) as e:
            _last[0] = time.time()
            if isinstance(e, urllib.error.HTTPError) and e.code in (400, 402, 403, 404):
                raise
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"failed: {url}")


def folder(name: str) -> Path:
    d = RAW / name
    d.mkdir(parents=True, exist_ok=True)
    return d


def fetch_pools() -> None:
    (folder("llama_pools") / "pools.json").write_bytes(get("https://yields.llama.fi/pools"))


def fetch_llama() -> None:
    d = folder("llama_charts")
    for name, pool in POOLS.items():
        f = d / f"{name}.json"
        if f.exists():
            continue
        try:
            f.write_bytes(get(f"https://yields.llama.fi/chart/{pool}"))
        except urllib.error.HTTPError as e:
            print(f"llama {name}: HTTP {e.code}")
    print("llama: done")


def fetch_kamino() -> None:
    d = folder("kamino")
    cuts = [dt.date(2023, 9, 1), dt.date(2024, 6, 1), dt.date(2025, 3, 1), dt.date(2025, 12, 1), dt.date(2026, 12, 1)]
    for sym, res in KAMINO_RESERVES.items():
        for a, b in zip(cuts, cuts[1:]):
            f = d / f"{sym}_{a.isoformat()}.json"
            if f.exists():
                continue
            url = (f"https://api.kamino.finance/kamino-market/{KAMINO_MAIN}/reserves/{res}/metrics/history"
                   f"?env=mainnet-beta&start={a.isoformat()}&end={b.isoformat()}&frequency=day")
            try:
                f.write_bytes(get(url, timeout=180))
            except urllib.error.HTTPError as e:
                print(f"kamino {sym} {a}: HTTP {e.code}")
    print("kamino: done")


def fetch_treasury() -> None:
    d = folder("treasury")
    for y in range(2022, 2027):
        (d / f"bills_{y}.csv").write_bytes(get(TREASURY.format(y=y)))
    print("treasury: done")


def fetch_prices() -> None:
    d = folder("prices")
    for name, coin in (("ETH", "coingecko:ethereum"), ("SOL", "coingecko:solana"), ("BTC", "coingecko:bitcoin")):
        a = dt.date(2022, 6, 1)
        while a <= END:
            f = d / f"{name}_{a.isoformat()}.json"
            st = int(dt.datetime(a.year, a.month, a.day, tzinfo=dt.timezone.utc).timestamp())
            if not f.exists():
                f.write_bytes(get(f"https://coins.llama.fi/chart/{coin}?start={st}&span=370&period=1d"))
            a += dt.timedelta(days=365)
    print("prices: done")


def fetch_gasblocks() -> None:
    d = folder("gasblocks")
    out = {}
    m = dt.date(GAS_START.year, GAS_START.month, 1)
    while m <= END + dt.timedelta(days=31):
        ts = int(dt.datetime(m.year, m.month, m.day, tzinfo=dt.timezone.utc).timestamp())
        ts = min(ts, int(time.time()) - 3600)
        out[m.isoformat()] = json.loads(get(f"https://coins.llama.fi/block/ethereum/{ts}"))
        m = dt.date(m.year + (m.month == 12), m.month % 12 + 1, 1)
    (d / "anchors.json").write_text(json.dumps(out, indent=0))
    print("gasblocks: done")


def fetch_gas() -> None:
    """One eth_feeHistory call a day: the 1,024 blocks (~3.4 h) ending near 16:00 UTC, base fee + median tip."""
    anchors = json.loads((RAW / "gasblocks" / "anchors.json").read_text())
    pts = sorted((v["timestamp"], v["height"]) for v in anchors.values())
    d = folder("gas")
    day = GAS_START
    while day <= END:
        f = d / f"{day.isoformat()}.json"
        if not f.exists():
            ts = int(dt.datetime(day.year, day.month, day.day, 16, tzinfo=dt.timezone.utc).timestamp())
            for (t0, h0), (t1, h1) in zip(pts, pts[1:]):
                if t0 <= ts <= t1:
                    blk = int(h0 + (h1 - h0) * (ts - t0) / (t1 - t0))
                    break
            else:
                raise RuntimeError(f"no anchor for {day}")
            # some of the RPC's nodes answer "invalid block range" when asked for tips (reward percentiles):
            # retry once, then take the base fees alone (that day's tip is then estimated in common.py)
            for pct in ([50], [50], []):
                body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "eth_feeHistory",
                                   "params": ["0x400", hex(blk), pct]}).encode()
                r = get(RPC, data=body, timeout=60)
                if b'"result"' in r:
                    f.write_bytes(r)
                    break
            else:
                print(f"gas {day}: {r[:200]!r}", flush=True)
        day += dt.timedelta(days=1)
    print("gas: done")


def fetch_jito() -> None:
    """JitoSOL's own pool: SOL per JitoSOL each day (pool lamports / token supply), as round 4 used."""
    body = json.dumps({"bucket_type": "Daily",
                       "range_filter": {"start": "2023-06-01T00:00:00Z", "end": "2026-11-30T23:59:59Z"},
                       "sort_by": {"field": "BlockTime", "order": "Asc"}}).encode()
    (folder("jito") / "stake_pool_stats.json").write_bytes(
        get("https://kobe.mainnet.jito.network/api/v1/stake_pool_stats", data=body))
    print("jito: done")


def fetch_hacks() -> None:
    (folder("hacks") / "hacks.json").write_bytes(get("https://api.llama.fi/hacks"))
    print("hacks: done")


if __name__ == "__main__":
    funcs = {"pools": fetch_pools, "llama": fetch_llama, "kamino": fetch_kamino, "treasury": fetch_treasury,
             "prices": fetch_prices, "gasblocks": fetch_gasblocks, "gas": fetch_gas, "hacks": fetch_hacks,
             "jito": fetch_jito}
    for s in sys.argv[1:]:
        funcs[s]()
