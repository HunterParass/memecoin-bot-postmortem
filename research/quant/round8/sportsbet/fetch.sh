#!/usr/bin/env bash
# Download the public, keyless inputs of the sports value-betting study into a scratch folder (never the repo).
# Each source gets its own new, empty folder under $1. Gentle pace: about one request a second.
# Usage: bash fetch.sh <scratch-root> [source ...]   (sources: fd bench; default both; fd is ~308 files, ~6 min)
#   fd    football-data.co.uk main-league files, seasons 2012/13 - 2025/26 (mmz4281/<season>/<league>.csv)
#   bench daily prices for the comparison: SPY (stockanalysis.com, one request), BTC and SOL (Binance public data)
set -euo pipefail
ROOT=${1:?usage: fetch.sh <scratch-root> [source ...]}
shift
SOURCES=${*:-fd bench}
want() { [[ " $SOURCES " == *" $1 "* ]]; }
UA="research-script/1.0"
newdir() { if [ -e "$ROOT/$1" ] && [ -n "$(ls -A "$ROOT/$1")" ]; then echo "refusing: $ROOT/$1 is not empty" >&2; exit 1; fi
  mkdir -p "$ROOT/$1"; echo "$ROOT/$1"; }
get() { # url out; retries with a growing pause
  local i
  for i in 1 2 3 4 5; do
    if curl -sS -f -L -m 120 -A "$UA" -o "$2" "$1"; then return 0; fi
    echo "retry $i: $1" >&2; sleep $((10 * i))
  done
  return 1
}

LEAGUES="E0 E1 E2 E3 EC SC0 SC1 SC2 SC3 D1 D2 I1 I2 SP1 SP2 F1 F2 N1 B1 P1 T1 G1"
SEASONS="1213 1314 1415 1516 1617 1718 1819 1920 2021 2122 2223 2324 2425 2526"

if want fd; then d=$(newdir fd)
  for s in $SEASONS; do
    mkdir -p "$d/$s"
    for l in $LEAGUES; do
      get "https://www.football-data.co.uk/mmz4281/$s/$l.csv" "$d/$s/$l.csv" || echo "missing $s/$l" >&2
      sleep 1
    done
  done
fi

if want bench; then d=$(newdir bench)
  # SPY with the dividend-adjusted close ("a"); Yahoo answered 429 on Nov 30, so it is not used. The daily
  # history only goes back 5 years, so the monthly one (10 years) covers the window's start.
  get "https://stockanalysis.com/api/symbol/e/spy/history?range=10Y&period=Daily" "$d/spy.json"
  sleep 1
  get "https://stockanalysis.com/api/symbol/e/spy/history?range=10Y&period=Monthly" "$d/spy_m.json"
  sleep 1
  for sym in BTCUSDT SOLUSDT; do
    m=2020-07; [ $sym = SOLUSDT ] && m=2020-08
    while [[ "$m" < "2026-07" ]]; do
      get "https://data.binance.vision/data/spot/monthly/klines/$sym/1d/$sym-1d-$m.zip" "$d/$sym-1d-$m.zip" \
        || echo "missing $sym $m" >&2
      sleep 0.9
      m=$(date -u -d "$m-01 +1 month" +%Y-%m)
    done
  done
fi
