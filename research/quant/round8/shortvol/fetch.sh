#!/usr/bin/env bash
# Download the public, keyless inputs of the short-VIX study into a scratch folder (never the repo).
# Each source gets its own new, empty folder under $1. Gentle pace: about one request a second or slower.
# Usage: bash fetch.sh <scratch-root> [source ...]    Sources: cboe vx yahoo (default: all).
set -euo pipefail
ROOT=${1:?usage: fetch.sh <scratch-root> [source ...]}
shift
SOURCES=${*:-cboe vx yahoo}
want() { [[ " $SOURCES " == *" $1 "* ]]; }
HERE=$(cd "$(dirname "$0")" && pwd)
PY=/home/user/ClaudeBot/.venv/bin/python
NOW=$(date -u +%s)
UA="research-script/1.0"
newdir() { if [ -e "$ROOT/$1" ] && [ -n "$(ls -A "$ROOT/$1")" ]; then echo "refusing: $ROOT/$1 is not empty" >&2; exit 1; fi
  mkdir -p "$ROOT/$1"; echo "$ROOT/$1"; }
get() { # url out; retries on errors with a growing pause
  local i
  for i in 1 2 3 4 5; do
    if curl -sS -f -L -m 120 -A "$UA" -o "$2" "$1"; then return 0; fi
    echo "retry $i: $1" >&2; sleep $((15 * i))
  done
  return 1
}

if want cboe; then d=$(newdir cboe)
  for s in VIX VIX3M SPVXSP SHORTVOL; do
    get "https://cdn.cboe.com/api/global/us_indices/daily_prices/${s}_History.csv" "$d/$s.csv"; sleep 1.5
  done
fi

# VIX futures: the product list (JSON), then one CSV per monthly contract it lists.
if want vx; then
  d=$ROOT/vx; [ -d "$d" ] || d=$(newdir vx)
  [ -s "$d/list.json" ] || get "https://www.cboe.com/us/futures/market_statistics/historical_data/product/list/VX/" "$d/list.json"
  "$PY" -I "$HERE/vx_paths.py" "$d/list.json" > "$d/paths.txt"
  while read -r p; do
    f="$d/$(basename "$p")"
    [ -s "$f" ] && continue
    get "https://cdn.cboe.com/$p" "$f" || echo "missing: $p" >&2
    sleep 1.2
  done < "$d/paths.txt"
fi

# Yahoo rate-limits (429 or an empty body) when the shared network is busy: slow retries, alternating its two hosts,
# and a resume that skips tickers already in the folder.
if want yahoo; then
  d=$ROOT/yahoo; [ -d "$d" ] || d=$(newdir yahoo)
  for t in SVXY VIXY UVXY VXX SVIX SPY ^IRX ^VIX ^VIX3M BTC-USD SOL-USD; do
    f="$d/${t#^}.json"
    [ -s "$f" ] && continue
    for i in $(seq 1 12); do
      h=query$((1 + i % 2)).finance.yahoo.com
      if curl -sS -f -m 120 -A "$UA" -o "$f" "https://$h/v8/finance/chart/${t/^/%5E}?period1=0&period2=$NOW&interval=1d&events=div,split" \
         && head -c 20 "$f" | grep -q chart; then break; fi
      rm -f "$f"; echo "yahoo retry $i: $t" >&2; sleep 60
    done
    [ -s "$f" ] || { echo "yahoo failed: $t" >&2; exit 1; }
    sleep 4
  done
fi
echo done
