"""Metadata only (no prices): list every USD-M perpetual symbol folder on data.binance.vision and the months of its
daily-candle files, its metrics days and its funding months. Writes symbols.json in the scratch folder.

Usage: R9ML_SCRATCH=... python -I list_symbols.py
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from common import raw_dir, s3_list


def main():
    out = raw_dir("listing")
    syms = [p.rstrip("/").rsplit("/", 1)[1] for p in s3_list("data/futures/um/monthly/klines/")]
    print(len(syms), "symbol folders (monthly klines)", flush=True)
    usdt = [s for s in syms if s.endswith("USDT")]
    print(len(usdt), "end in USDT", flush=True)
    info = {}
    for i, s in enumerate(usdt, 1):
        months = sorted(k.rsplit("-", 2)[-2] + "-" + k.rsplit("-", 1)[-1][:2]
                        for k in s3_list(f"data/futures/um/monthly/klines/{s}/1d/") if k.endswith(".zip"))
        info[s] = {"kl_months": months}
        if i % 50 == 0:
            print(i, flush=True)
    (out / "symbols.json").write_text(json.dumps(info))
    print("wrote", out / "symbols.json")


if __name__ == "__main__":
    main()
