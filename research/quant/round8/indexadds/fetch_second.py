"""Second price source, a check only (PLAN.md section 2): stockanalysis.com's public history API (Stooq resets the
connection from this network) for SPY and 20 event stocks spread over 2016-2026 (every n-th addition in date order
whose company is in today's S&P 500). Saved to <raw>/second/<t>.json. Usage: python -I fetch_second.py"""
import os
import ssl
import sys
import time
import urllib.request

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.environ.get("R8IDX_RAW", "/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/"
                     "scratchpad/r8indexadds")
OUT = os.path.join(RAW, "second")
CTX = ssl.create_default_context(cafile=os.environ.get("SSL_CERT_FILE") or "/root/.ccr/ca-bundle.crt")


def main():
    if os.path.exists(OUT) and os.listdir(OUT):
        sys.exit(f"refusing: {OUT} is not empty")
    os.makedirs(OUT, exist_ok=True)
    ev = pd.read_csv(os.path.join(HERE, "events.csv"))
    a = ev[(ev["type"] == "add") & (ev["now_in"] == "SP500") & (ev["year"] >= 2016)].drop_duplicates("yahoo")
    a = a.sort_values("E")
    pick = list(a["yahoo"].iloc[:: max(1, len(a) // 20)][:20])
    for t, kind in [("SPY", "e")] + [(x, "s") for x in pick]:
        url = f"https://stockanalysis.com/api/symbol/{kind}/{t.lower()}/history?range=10Y&period=Daily"
        for k in range(4):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "research-script/1.0"})
                with urllib.request.urlopen(req, timeout=60, context=CTX) as r:
                    body = r.read()
                with open(os.path.join(OUT, f"{t}.json"), "wb") as f:
                    f.write(body)
                break
            except Exception as e:  # noqa: BLE001
                print("retry", t, type(e).__name__, flush=True)
                time.sleep(10 * (k + 1))
        print(t, flush=True)
        time.sleep(3)


if __name__ == "__main__":
    main()
