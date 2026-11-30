"""Download the history (PLAN.md section 2) into <raw>/<source>/, one new folder per source. Re-running skips files
already there.

  python -I research/quant/round8/lst/fetch.py --raw <scratch>/r8lst/hist

  kamino   each LST reserve's and the SOL reserve's daily metrics (Kamino's main market): the oracle prices give V
  jito     Jito's daily pool TVL and supply (a cross-check of V for JitoSOL)
  llama    DefiLlama hourly USD prices of each LST and SOL, in 1,500-hour pieces
  binance  daily closes of BTCUSDT and SOLUSDT (the comparison table)
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))      # -I drops the script's folder; add it back
from common import KAMINO_MAIN, KAMINO_SOL_RESERVE, LSTS, Client  # noqa: E402

START = dt.date(2023, 10, 1)
END = dt.date(2026, 11, 30)
# DefiLlama's first price (coins.llama.fi/prices/first, read Nov 30 2026), so no empty pieces are requested
FIRST = {n: int(dt.datetime(*d, tzinfo=dt.timezone.utc).timestamp()) for n, d in {
    "jupSOL": (2024, 4, 30), "dSOL": (2024, 4, 30), "hSOL": (2024, 4, 30), "vSOL": (2024, 5, 1),
    "bnSOL": (2024, 9, 12), "bbSOL": (2024, 9, 6), "pSOL": (2025, 5, 16), "dfdvSOL": (2025, 6, 25)}.items()}


def save(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)


def kamino(c: Client, raw: Path) -> None:
    reserves = {"SOL": KAMINO_SOL_RESERVE, **{n: v[2] for n, v in LSTS.items() if v[2]}}
    cuts = [START, dt.date(2024, 10, 1), dt.date(2025, 10, 1), END + dt.timedelta(days=1)]
    for name, res in reserves.items():
        for a, b in zip(cuts, cuts[1:]):
            f = raw / "kamino" / f"{name}_{a}.json"
            if f.exists():
                continue
            r = c.get(f"https://api.kamino.finance/kamino-market/{KAMINO_MAIN}/reserves/{res}/metrics/history",
                      params={"env": "mainnet-beta", "start": a.isoformat(), "end": b.isoformat(), "frequency": "day"},
                      timeout=120)
            if r.status_code != 200:
                print(f"kamino {name} {a}: HTTP {r.status_code}")
                continue
            save(f, r.content)
    print("kamino: done")


def jito(c: Client, raw: Path) -> None:
    f = raw / "jito" / "stake_pool_stats.json"
    if f.exists():
        return
    r = c.post("https://kobe.mainnet.jito.network/api/v1/stake_pool_stats", {
        "bucket_type": "Daily", "range_filter": {"start": f"{START}T00:00:00Z", "end": f"{END}T23:59:59Z"},
        "sort_by": {"field": "BlockTime", "order": "Asc"}}, timeout=120)
    r.raise_for_status()
    save(f, r.content)
    print("jito: done")


def llama(c: Client, raw: Path) -> None:
    coins = {"SOL": "coingecko:solana", **{n: f"solana:{v[0]}" for n, v in LSTS.items() if n != "INF"}}  # INF: no V
    t0 = int(dt.datetime(START.year, START.month, START.day, tzinfo=dt.timezone.utc).timestamp())
    t_end = int(dt.datetime(END.year, END.month, END.day, 23, tzinfo=dt.timezone.utc).timestamp())
    span = 500                       # the API's maximum a request
    for name, coin in coins.items():
        st = max(t0, FIRST.get(name, t0))
        while st < t_end:
            f = raw / "llama" / f"{name}_{st}.json"
            if not f.exists():
                r = c.get(f"https://coins.llama.fi/chart/{coin}",
                          params={"start": st, "span": span, "period": "1h", "searchWidth": "600"}, timeout=120)
                if r.status_code != 200:
                    print(f"llama {name} {st}: HTTP {r.status_code}")
                else:
                    save(f, r.content)
            st += span * 3600
        print(f"llama {name}: done", flush=True)


def binance(c: Client, raw: Path) -> None:
    for sym in ("BTCUSDT", "SOLUSDT"):
        f = raw / "binance" / f"{sym}_1d.json"
        if f.exists():
            continue
        t = int(dt.datetime(2025, 11, 25, tzinfo=dt.timezone.utc).timestamp() * 1000)
        r = c.get("https://data-api.binance.vision/api/v3/klines",
                  params={"symbol": sym, "interval": "1d", "startTime": t, "limit": 1000})
        r.raise_for_status()
        save(f, r.content)
    print("binance: done")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--only", nargs="*", default=["kamino", "jito", "llama", "binance"])
    a = ap.parse_args()
    raw = Path(a.raw)
    c = Client(gap=1.1, timeout=120)
    for src in a.only:
        {"kamino": kamino, "jito": jito, "llama": llama, "binance": binance}[src](c, raw)
    sizes = {p.name: sum(f.stat().st_size for f in p.glob("*")) // 1024 for p in raw.iterdir() if p.is_dir()}
    print("KB by source:", json.dumps(sizes))


if __name__ == "__main__":
    main()
