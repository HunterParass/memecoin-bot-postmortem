#!/usr/bin/env bash
# Download every public, keyless input of the trend study into a scratch folder (never the repo).
# Each source gets its own new, empty folder under $1. Gentle pace: a pause between requests.
# Usage: bash fetch.sh <scratch-root> [source ...]    (all sources: about 8 minutes, ~10 MB)
# Sources: yahoo french treasury stockanalysis coinbase binance (default: all, in that order).
set -euo pipefail
ROOT=${1:?usage: fetch.sh <scratch-root> [source ...]}
shift
SOURCES=${*:-yahoo french treasury stockanalysis coinbase binance}
want() { [[ " $SOURCES " == *" $1 "* ]]; }
NOW=$(date -u +%s)
UA="research-script/1.0"
newdir() { if [ -e "$ROOT/$1" ] && [ -n "$(ls -A "$ROOT/$1")" ]; then echo "refusing: $ROOT/$1 is not empty" >&2; exit 1; fi
  mkdir -p "$ROOT/$1"; echo "$ROOT/$1"; }
get() { # url out; retries on 429/5xx with a growing pause
  local i
  for i in 1 2 3 4 5; do
    if curl -sS -f -m 120 -A "$UA" -o "$2" "$1"; then return 0; fi
    echo "retry $i: $1" >&2; sleep $((15 * i))
  done
  return 1
}

# Yahoo rate-limits hard (429) when the shared network is busy: a slow retry, alternating its two hosts, and a
# resume that skips tickers already downloaded into the same folder.
if want yahoo; then
  d=$ROOT/yahoo; [ -d "$d" ] || d=$(newdir yahoo)
  for t in SPY QQQ VEU AGG VBMFX; do
    [ -s "$d/$t.json" ] && continue
    for i in $(seq 1 15); do
      h=query$((1 + i % 2)).finance.yahoo.com
      if curl -sS -f -m 120 -A "$UA" -o "$d/$t.json" "https://$h/v8/finance/chart/$t?period1=0&period2=$NOW&interval=1d&events=div,split"; then break; fi
      rm -f "$d/$t.json"; echo "yahoo retry $i: $t" >&2; sleep 120
    done
    [ -s "$d/$t.json" ] || { echo "yahoo failed: $t" >&2; exit 1; }
    sleep 20
  done
fi

if want french; then d=$(newdir french)
B=https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp
for f in F-F_Research_Data_Factors_daily_CSV.zip Developed_ex_US_3_Factors_Daily_CSV.zip; do get "$B/$f" "$d/$f"; sleep 3; done; fi

# FRED (the plan's first choice) refuses this proxy (HTTP/2 errors): the US Treasury's daily bill rates instead.
if want treasury; then d=$(newdir treasury)
for y in 2025 2026; do
  get "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/$y/all?type=daily_treasury_bill_rates&field_tdr_date_value=$y&page&_format=csv" "$d/bills_$y.csv"; sleep 3
done; fi

if want stockanalysis; then d=$(newdir stockanalysis)
for t in spy qqq; do get "https://stockanalysis.com/api/symbol/e/$t/history?range=10Y&period=Daily" "$d/$t.json"; sleep 5; done; fi

if want coinbase; then d=$(newdir coinbase)
# Two windows of 300 daily candles per coin (the API's maximum per request): one in 2022, one ending now.
for p in BTC-USD ETH-USD SOL-USD; do
  get "https://api.exchange.coinbase.com/products/$p/candles?granularity=86400&start=2022-01-01T00:00:00Z&end=2022-10-27T00:00:00Z" "$d/$p-2022.json"; sleep 2
  get "https://api.exchange.coinbase.com/products/$p/candles?granularity=86400&start=2026-02-02T00:00:00Z&end=2026-11-29T00:00:00Z" "$d/$p-2026.json"; sleep 2
done; fi

if want binance; then d=$(newdir binance)
THISM=$(date -u +%Y-%m)
for sym in BTCUSDT ETHUSDT SOLUSDT; do
  start=2017-08; [ $sym = SOLUSDT ] && start=2020-08
  m=$start
  while [[ "$m" < "$THISM" ]]; do
    f="$sym-1d-$m.zip"
    get "https://data.binance.vision/data/spot/monthly/klines/$sym/1d/$f" "$d/$f" || echo "missing $f" >&2
    sleep 0.8
    m=$(date -u -d "$m-01 +1 month" +%Y-%m)
  done
  day=$(date -u +%Y-%m-01); today=$(date -u +%Y-%m-%d)
  while [[ "$day" < "$today" ]]; do
    f="$sym-1d-$day.zip"
    get "https://data.binance.vision/data/spot/daily/klines/$sym/1d/$f" "$d/$f" || echo "missing $f" >&2
    sleep 0.8
    day=$(date -u -d "$day +1 day" +%Y-%m-%d)
  done
done; fi
echo done
