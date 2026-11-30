#!/usr/bin/env bash
# Download every public, keyless input of the folklore study into a scratch folder (never the repo).
# Each source gets its own new, empty folder under $1. Gentle pace: about one request a second.
# Usage: bash fetch.sh <scratch-root> [source ...]    (all sources: about 6 minutes, ~12 MB)
# Sources: yahoo coinbase stockanalysis binance (default: all, in that order).
set -euo pipefail
ROOT=${1:?usage: fetch.sh <scratch-root> [source ...]}
shift
SOURCES=${*:-yahoo coinbase stockanalysis binance}
want() { [[ " $SOURCES " == *" $1 "* ]]; }
NOW=$(date -u +%s)
UA="research-script/1.0"
newdir() { if [ -e "$ROOT/$1" ] && [ -n "$(ls -A "$ROOT/$1")" ]; then echo "refusing: $ROOT/$1 is not empty" >&2; exit 1; fi
  mkdir -p "$ROOT/$1"; echo "$ROOT/$1"; }
get() { # url out; retries on 429/5xx with a growing pause
  local i
  for i in 1 2 3 4 5; do
    if curl -sS -f -m 120 -A "$UA" -o "$2" "$1"; then return 0; fi
    echo "retry $i: $1" >&2; sleep $((10 * i))
  done
  return 1
}

if want yahoo; then d=$(newdir yahoo)
  for t in SPY %5EIRX BTC%3DF; do
    out=$(echo "$t" | sed 's/%5E/^/; s/%3D/=/')
    for i in $(seq 1 10); do
      h=query$((1 + i % 2)).finance.yahoo.com
      if curl -sS -f -m 120 -A "$UA" -o "$d/$out.json" \
        "https://$h/v8/finance/chart/$t?period1=0&period2=$NOW&interval=1d&events=div,split"; then break; fi
      rm -f "$d/$out.json"; echo "yahoo retry $i: $t" >&2; sleep 60
    done
    [ -s "$d/$out.json" ] || { echo "yahoo failed: $t" >&2; exit 1; }
    sleep 5
  done
fi

if want coinbase; then d=$(newdir coinbase)
  # Two windows of 300 daily candles per coin (the API's maximum per request): one in 2022, one ending now.
  for p in BTC-USD SOL-USD; do
    get "https://api.exchange.coinbase.com/products/$p/candles?granularity=86400&start=2022-01-01T00:00:00Z&end=2022-10-27T00:00:00Z" "$d/$p-2022.json"; sleep 1.5
    get "https://api.exchange.coinbase.com/products/$p/candles?granularity=86400&start=2026-02-02T00:00:00Z&end=2026-11-29T00:00:00Z" "$d/$p-2026.json"; sleep 1.5
  done
fi

if want stockanalysis; then d=$(newdir stockanalysis)
  get "https://stockanalysis.com/api/symbol/e/spy/history?range=10Y&period=Daily" "$d/spy.json"
fi

if want binance; then d=$(newdir binance)
  THISM=$(date -u +%Y-%m)
  for sym in BTCUSDT SOLUSDT; do
    m=2017-08; [ $sym = SOLUSDT ] && m=2020-08
    while [[ "$m" < "$THISM" ]]; do
      f="$sym-1h-$m.zip"
      get "https://data.binance.vision/data/spot/monthly/klines/$sym/1h/$f" "$d/$f" || echo "missing $f" >&2
      sleep 0.9
      m=$(date -u -d "$m-01 +1 month" +%Y-%m)
    done
    day=$(date -u +%Y-%m-01); today=$(date -u +%Y-%m-%d)
    while [[ "$day" < "$today" ]]; do
      f="$sym-1h-$day.zip"
      get "https://data.binance.vision/data/spot/daily/klines/$sym/1h/$f" "$d/$f" || echo "missing $f" >&2
      sleep 0.9
      day=$(date -u -d "$day +1 day" +%Y-%m-%d)
    done
  done
fi
# Binance's own daily candles for the months that hold days with missing hours (exchange downtime): a check that
# the daily candles built from the hourly ones match Binance's (checks.py).
if want binance1d; then d=$(newdir binance1d)
  for m in 2018-01 2018-02 2018-06 2018-07 2018-10 2018-11 2019-03 2019-05 2019-08 2019-11 2020-02 2020-03 \
           2020-04 2020-06 2020-11 2020-12 2021-02 2021-03 2021-04 2021-08 2021-09 2023-03; do
    get "https://data.binance.vision/data/spot/monthly/klines/BTCUSDT/1d/BTCUSDT-1d-$m.zip" "$d/BTCUSDT-1d-$m.zip"; sleep 0.9
  done
  for m in 2020-11 2020-12 2021-02 2021-03 2021-04 2021-08 2021-09 2023-03; do
    get "https://data.binance.vision/data/spot/monthly/klines/SOLUSDT/1d/SOLUSDT-1d-$m.zip" "$d/SOLUSDT-1d-$m.zip"; sleep 0.9
  done
fi
echo done
