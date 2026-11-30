#!/usr/bin/env bash
# Download every public, keyless input of the calendar study into a scratch folder (never the repo).
# Each source gets its own new, empty folder under $1. Gentle pace (a pause between requests).
# Usage: bash fetch.sh <scratch-root>    (about 5 minutes, ~40 MB)
set -euo pipefail
ROOT=${1:?usage: fetch.sh <scratch-root>}
NOW=$(date -u +%s)
newdir() { if [ -e "$ROOT/$1" ] && [ -n "$(ls -A "$ROOT/$1")" ]; then echo "refusing: $ROOT/$1 is not empty" >&2; exit 1; fi; mkdir -p "$ROOT/$1"; echo "$ROOT/$1"; }
get() { # url out [user-agent]
  local ua=${3:-}
  if [ -n "$ua" ]; then curl -sS -f -m 120 -A "$ua" -o "$2" "$1"; else curl -sS -f -m 120 -o "$2" "$1"; fi
}
UA="research-script/1.0"

d=$(newdir yahoo)
for t in SPY QQQ IWM; do
  get "https://query2.finance.yahoo.com/v8/finance/chart/$t?period1=0&period2=$NOW&interval=1d&events=div,split" "$d/$t.json" "$UA"; sleep 4
done

d=$(newdir stockanalysis)
for t in spy qqq iwm; do
  get "https://stockanalysis.com/api/symbol/e/$t/history?range=10Y&period=Daily" "$d/$t.json" "$UA"; sleep 4
done

d=$(newdir cboe)
for f in SPX VIX; do
  curl -sS -f -L -m 120 -o "$d/${f}_History.csv" "https://cdn.cboe.com/api/global/us_indices/daily_prices/${f}_History.csv"; sleep 3
done

d=$(newdir fred)
get "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DTB3" "$d/DTB3.csv"; sleep 3

d=$(newdir alfred)
for r in 10 50; do get "https://alfred.stlouisfed.org/release/downloaddates?rid=$r&ff=txt" "$d/release_dates_$r.txt"; sleep 3; done

d=$(newdir fed)
for y in $(seq 1994 2020); do
  get "https://www.federalreserve.gov/monetarypolicy/fomchistorical$y.htm" "$d/fomchistorical$y.htm"; sleep 2
done
get "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm" "$d/fomccalendars.htm"; sleep 2

d=$(newdir fng)
get "https://api.alternative.me/fng/?limit=0&format=json" "$d/fng.json"; sleep 2

d=$(newdir binance)
LASTM=$(date -u -d "$(date -u +%Y-%m-01) -1 month" +%Y-%m)   # last complete month
THISM=$(date -u +%Y-%m)
for sym in BTCUSDT SOLUSDT; do
  start=2017-08; [ $sym = SOLUSDT ] && start=2020-08
  m=$start
  while [[ "$m" < "$THISM" ]]; do
    f="$sym-1d-$m.zip"
    get "https://data.binance.vision/data/spot/monthly/klines/$sym/1d/$f" "$d/$f" || echo "missing $f" >&2
    sleep 0.7
    m=$(date -u -d "$m-01 +1 month" +%Y-%m)
  done
  day=$(date -u +%Y-%m-01)
  today=$(date -u +%Y-%m-%d)
  while [[ "$day" < "$today" ]]; do
    f="$sym-1d-$day.zip"
    get "https://data.binance.vision/data/spot/daily/klines/$sym/1d/$f" "$d/$f" || echo "missing $f" >&2
    sleep 0.7
    day=$(date -u -d "$day +1 day" +%Y-%m-%d)
  done
done
echo "done: $ROOT"
