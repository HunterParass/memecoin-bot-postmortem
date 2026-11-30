#!/usr/bin/env bash
# Download the public, keyless inputs of the leverage study into a scratch folder (never the repo).
# Each source gets its own new, empty folder under $1. Gentle pace: about one request a second or slower.
# Usage: bash fetch.sh <scratch-root> [source ...]    Sources: yahoo shiller french stockanalysis (default: all).
set -euo pipefail
ROOT=${1:?usage: fetch.sh <scratch-root> [source ...]}
shift
SOURCES=${*:-yahoo shiller french stockanalysis}
want() { [[ " $SOURCES " == *" $1 "* ]]; }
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

# Yahoo rate-limits (429 or an empty body) when the shared network is busy: slow retries, alternating its two hosts,
# and a resume that skips tickers already in the folder.
if want yahoo; then
  d=$ROOT/yahoo; [ -d "$d" ] || d=$(newdir yahoo)
  for t in ^GSPC ^SP500TR ^NDX ^XNDX ^IRX SPY QQQ SSO UPRO QLD TQQQ BIL BTC-USD SOL-USD; do
    f="$d/${t#^}.json"
    [ -s "$f" ] && continue
    for i in $(seq 1 12); do
      h=query$((1 + i % 2)).finance.yahoo.com
      if curl -sS -f -m 120 -A "$UA" -o "$f" "https://$h/v8/finance/chart/$t?period1=-1500000000&period2=$NOW&interval=1d&events=div,split" \
         && head -c 20 "$f" | grep -q chart; then break; fi
      rm -f "$f"; echo "yahoo retry $i: $t" >&2; sleep 60
    done
    [ -s "$f" ] || { echo "yahoo failed: $t" >&2; [ "$t" = "^XNDX" ] && continue; exit 1; }
    sleep 3
  done
fi

if want shiller; then d=$(newdir shiller)
  get "https://raw.githubusercontent.com/datasets/s-and-p-500/main/data/data.csv" "$d/shiller_monthly.csv"
fi

if want french; then d=$(newdir french)
  get "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_Factors_daily_CSV.zip" "$d/ff3_daily.zip"
fi

# The second source (closes only, about the last 10 years).
if want stockanalysis; then d=$(newdir stockanalysis)
  for t in spy qqq sso upro qld tqqq bil; do
    get "https://stockanalysis.com/api/symbol/e/$t/history?range=10Y&period=Daily" "$d/$t.json" || echo "stockanalysis failed: $t" >&2
    sleep 5
  done
fi
echo done
