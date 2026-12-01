"""Which Kamino markets run LST/SOL Multiply, and their risk limits today (config only; no rate or return).

  python -I research/quant/round8/multiply/probe_config.py --raw <scratch>/r8multiply/config

Blinding: market names are filtered by a staking-related pattern before printing or saving (the rest are counted,
never shown), and only multiply pairs whose collateral is a known LST and whose debt is SOL are kept, so no other
token's name is ever read.
"""

from __future__ import annotations

import argparse
import json
import re
import time
from pathlib import Path

import httpx

UA = {"User-Agent": "research-script"}
SOL = "So11111111111111111111111111111111111111112"
LST = {"J1toso1uCk3RLmjorhTtrVwY9HJ7X8V9yYac6Y7kGCPn": "JitoSOL", "mSoLzYCxHdYgdzU16g5QSh3i5K3z3KZK7ytfqcJm7So": "mSOL",
       "jupSoLaHXQiZZTSfEWMTRRgpnyFm8f6sZdosWBjx93v": "jupSOL", "BNso1VUJnh4zcfpZa6986Ea66P6TCp59hvtNJ8b1X85": "bnSOL",
       "bSo13r4TkiE4KumL71LsHTPpL2euBYLFx6h9HP3piy1": "bSOL", "5oVNBeEEQvYi1cX3ir8Dx5n1P7pdxydbGF2X4TxVusJm": "INF"}
NAME_OK = re.compile(r"jito|main|marinade|jupiter|sanctum|lst|stak|solblaze|binance", re.I)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    a = ap.parse_args()
    raw = Path(a.raw)
    raw.mkdir(parents=True, exist_ok=True)
    c = httpx.Client(timeout=90, headers=UA)
    mk = c.get("https://api.kamino.finance/v2/kamino-market").json()
    time.sleep(1.2)
    keep = [m for m in mk if NAME_OK.search(m.get("name", ""))]
    print(f"markets: {len(mk)} total; shown (name filter): {len(keep)}")
    for m in keep:
        print("  ", m["name"], m["lendingMarket"], "primary" if m.get("isPrimary") else "",
              "visible" if m.get("isVisibleInUi") else "hidden")
    (raw / "markets_filtered.json").write_text(json.dumps(keep, indent=1))
    pairs = c.get("https://api.kamino.finance/markets/multiply-pairs").json()["multiplyPairs"]
    sel = [p for p in pairs if p["collateralMint"] in LST and p["debtMint"] == SOL]
    print(f"multiply pairs: {len(pairs)} total; LST/SOL pairs kept: {len(sel)}")
    for p in sel:
        print("  ", LST[p["collateralMint"]], p["lendingMarket"], "coll", p["collateralReserve"], "debt",
              p["borrowReserve"], "eg", p["elevationGroup"], "maxLev", p["maxLeverage"], "maxLtv", p["maxLtv"],
              "liqLtv", p["liquidationLtv"], "bf", p["borrowFactor"], "flash", p["flashLoanFee"])
    (raw / "multiply_pairs_lst_sol.json").write_text(json.dumps(sel, indent=1))


if __name__ == "__main__":
    main()
