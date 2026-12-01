"""Check which Kalshi candlestick endpoints answer for old and new weather events. Prints structure only (keys,
list lengths, value types), never a price: used before the plan was committed.

    python -I probe_endpoints.py
"""
import time
from datetime import datetime, timezone

import httpx

B = "https://api.elections.kalshi.com/trade-api/v2"


def ts(*a):
    return int(datetime(*a, tzinfo=timezone.utc).timestamp())


def struct(x, d=0):
    if isinstance(x, dict):
        return {k: struct(v, d + 1) for k, v in x.items()}
    if isinstance(x, list):
        return ["list", len(x), struct(x[0], d + 1) if x and d < 3 else None]
    return type(x).__name__


def main():
    c = httpx.Client(timeout=60, headers={"User-Agent": "research-script"})
    two = "HIGHNY-22DEC30-B54.5,HIGHNY-22DEC30-B56.5"
    tests = [("/series/KXHIGHNY/events/KXHIGHNY-26NOV20/candlesticks", ts(2026, 11, 19, 14), ts(2026, 11, 21, 6), {}),
             ("/series/KXHIGHNY/events/KXHIGHNY-26MAR10/candlesticks", ts(2026, 3, 9, 14), ts(2026, 3, 11, 6), {}),
             ("/historical/events/KXHIGHNY-26MAR10/candlesticks", ts(2026, 3, 9, 14), ts(2026, 3, 11, 6), {}),
             ("/historical/markets/HIGHNY-22DEC30-B54.5/candlesticks", ts(2022, 12, 29, 14), ts(2022, 12, 31, 6), {}),
             ("/markets/candlesticks", ts(2022, 12, 29, 14), ts(2022, 12, 31, 6), {"market_tickers": two}),
             ("/historical/markets/candlesticks", ts(2022, 12, 29, 14), ts(2022, 12, 31, 6),
              {"market_tickers": two}),
             ("/historical/markets/candlesticks", ts(2022, 12, 29, 14), ts(2022, 12, 31, 6), {"tickers": two})]
    for p, a, b, extra in tests:
        r = c.get(B + p, params={"start_ts": a, "end_ts": b, "period_interval": 60, **extra})
        print(p, r.status_code)
        if r.status_code == 200:
            print("  ", struct(r.json()))
        else:
            print("  ", r.text[:150])
        time.sleep(2)


if __name__ == "__main__":
    main()
