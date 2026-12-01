"""Download the histories PLAN.md section 2 lists (public, keyless, about one request a second). Prints counts only.

  python -I research/quant/round8/multiply/fetch.py --raw <scratch>/r8multiply --only hist hourly bs llama

  hist    Kamino daily reserve metrics (borrow index, APYs, utilisation, oracle prices, risk settings): main market
          SOL, JitoSOL, mSOL, jupSOL; Jito market SOL, JitoSOL; Marinade market SOL, mSOL      -> <raw>/kamino_hist/
  hourly  the same, hourly, Dec 10-17 2023 (the mSOL depeg), main market SOL, JitoSOL, mSOL  -> <raw>/kamino_hourly/
  bs      Kamino's borrow-and-staking APY history of the main market's JitoSOL, mSOL, jupSOL -> <raw>/kamino_bs/
  llama   DefiLlama's supply chart of Kamino's main-market SOL pool (lenders' rate)    -> <raw>/llama/
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))      # -I drops the script's folder; add it back
from common import (  # noqa: E402
    JITO_JITOSOL_RES,
    JITO_MKT,
    JITO_SOL_RES,
    KAMINO,
    LLAMA_KAMINO_SOL,
    LSTS,
    MAIN,
    MAIN_SOL,
    MNDE_MKT,
    MNDE_MSOL_RES,
    MNDE_SOL_RES,
    Client,
)

RESERVES = {  # name -> (market, reserve)
    "main_SOL": (MAIN, MAIN_SOL), "main_JitoSOL": (MAIN, LSTS["JitoSOL"][2]), "main_mSOL": (MAIN, LSTS["mSOL"][2]),
    "main_jupSOL": (MAIN, LSTS["jupSOL"][2]), "jito_SOL": (JITO_MKT, JITO_SOL_RES),
    "jito_JitoSOL": (JITO_MKT, JITO_JITOSOL_RES), "mnde_SOL": (MNDE_MKT, MNDE_SOL_RES),
    "mnde_mSOL": (MNDE_MKT, MNDE_MSOL_RES),
}
CUTS = [dt.date(2023, 10, 1), dt.date(2024, 7, 1), dt.date(2025, 4, 1), dt.date(2026, 1, 1), dt.date(2026, 12, 1)]


def save(f: Path, content: bytes) -> None:
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(content)


def hist(c: Client, raw: Path) -> None:
    for name, (mkt, res) in RESERVES.items():
        n = 0
        for a, b in zip(CUTS, CUTS[1:]):
            f = raw / "kamino_hist" / f"{name}_{a}.json"
            if not f.exists():
                r = c.get(f"{KAMINO}/kamino-market/{mkt}/reserves/{res}/metrics/history",
                          params={"env": "mainnet-beta", "start": a.isoformat(), "end": b.isoformat(),
                                  "frequency": "day"})
                if r.status_code != 200:
                    print(f"hist {name} {a}: HTTP {r.status_code}")
                    continue
                save(f, r.content)
            n += len(json.loads(f.read_text()).get("history", []))
        print(f"hist {name}: {n} daily rows")


def hourly(c: Client, raw: Path) -> None:
    for name in ("main_SOL", "main_JitoSOL", "main_mSOL"):
        mkt, res = RESERVES[name]
        f = raw / "kamino_hourly" / f"{name}.json"
        if not f.exists():
            r = c.get(f"{KAMINO}/kamino-market/{mkt}/reserves/{res}/metrics/history",
                      params={"env": "mainnet-beta", "start": "2023-12-10", "end": "2023-12-17", "frequency": "hour"})
            if r.status_code != 200:
                print(f"hourly {name}: HTTP {r.status_code}")
                continue
            save(f, r.content)
        print(f"hourly {name}: {len(json.loads(f.read_text()).get('history', []))} rows")


def bs(c: Client, raw: Path) -> None:
    for name in ("main_JitoSOL", "main_mSOL", "main_jupSOL"):
        mkt, res = RESERVES[name]
        n = 0
        for a, b in zip(CUTS, CUTS[1:]):
            f = raw / "kamino_bs" / f"{name}_{a}.json"
            if not f.exists():
                r = c.get(f"{KAMINO}/kamino-market/{mkt}/reserves/{res}/borrow-and-staking-apys/history",
                          params={"env": "mainnet-beta", "start": a.isoformat(), "end": b.isoformat()})
                if r.status_code != 200:
                    print(f"bs {name} {a}: HTTP {r.status_code}")
                    continue
                save(f, r.content)
            n += len(json.loads(f.read_text()))
        print(f"bs {name}: {n} rows")


def llama(c: Client, raw: Path) -> None:
    """DefiLlama's lend/borrow chart now answers 402 (paid); its keyless supply chart (lenders' apyBase) is used
    instead, against Kamino's borrow APY x utilisation x (1 - take rate) (amendment 1)."""
    f = raw / "llama" / "kamino_sol_supply.json"
    if not f.exists():
        r = c.get(f"https://yields.llama.fi/chart/{LLAMA_KAMINO_SOL}")
        if r.status_code != 200:
            print(f"llama: HTTP {r.status_code}")
            return
        save(f, r.content)
    print(f"llama: {len(json.loads(f.read_text()).get('data', []))} rows")


STEPS = {"hist": hist, "hourly": hourly, "bs": bs, "llama": llama}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--only", nargs="+", default=list(STEPS))
    a = ap.parse_args()
    c = Client()
    for s in a.only:
        STEPS[s](c, Path(a.raw))


if __name__ == "__main__":
    main()
