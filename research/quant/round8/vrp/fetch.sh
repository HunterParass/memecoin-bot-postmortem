#!/usr/bin/env bash
# Download the public, keyless inputs of the volatility risk premium study into a scratch folder (never the repo).
# Each source gets its own new, empty folder under $1. Gentle pace: about one request a second or slower.
# Usage: bash fetch.sh <scratch-root> [source ...]    Sources: cboe yahoo french treasury (default: all).
# The Deribit inputs are fetched by fetch_deribit.py (they need the instrument list to pick strikes).
set -euo pipefail
ROOT=${1:?usage: fetch.sh <scratch-root> [source ...]}
shift
SOURCES=${*:-cboe yahoo french treasury}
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

if want cboe; then d=$(newdir cboe)
  for s in PUT PWT PUTY WPUT BXM BXY BXMD BXMW CLL PPUT CNDR BXN BXR VIX SPX; do
    get "https://cdn.cboe.com/api/global/us_indices/daily_prices/${s}_History.csv" "$d/$s.csv"; sleep 1.5
  done
fi

# Yahoo rate-limits (429 or an empty body) when the shared network is busy: slow retries, alternating its two hosts,
# and a resume that skips tickers already in the folder.
if want yahoo; then
  d=$ROOT/yahoo; [ -d "$d" ] || d=$(newdir yahoo)
  for t in SPY QQQ IWM JEPI XYLD QYLD RYLD JEPQ SPYI ^GSPC ^VIX ^IRX; do
    f="$d/${t#^}.json"
    [ -s "$f" ] && continue
    for i in $(seq 1 12); do
      h=query$((1 + i % 2)).finance.yahoo.com
      if curl -sS -f -m 120 -A "$UA" -o "$f" "https://$h/v8/finance/chart/$t?period1=0&period2=$NOW&interval=1d&events=div,split" \
         && head -c 20 "$f" | grep -q chart; then break; fi
      rm -f "$f"; echo "yahoo retry $i: $t" >&2; sleep 60
    done
    [ -s "$f" ] || { echo "yahoo failed: $t" >&2; exit 1; }
    sleep 6
  done
fi

if want french; then d=$(newdir french)
  get "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_Factors_CSV.zip" "$d/ff3_monthly.zip"
fi

# FRED refuses this proxy (as in round 6): the US Treasury's daily bill rates are the second T-bill source.
if want treasury; then d=$(newdir treasury)
  for y in 2025 2026; do
    get "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/$y/all?type=daily_treasury_bill_rates&field_tdr_date_value=$y&page&_format=csv" "$d/bills_$y.csv"; sleep 3
  done
fi
echo done
