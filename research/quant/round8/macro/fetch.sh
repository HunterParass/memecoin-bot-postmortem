#!/usr/bin/env bash
# Download every public, keyless input of the recession-signal study into a scratch folder (never the repo).
# Each source gets its own new, empty folder under $1. Gentle pace: about one request a second.
# Usage: bash fetch.sh <scratch-root> [source ...]    (all sources: about 2 minutes, ~10 MB)
# Sources: h15 treasury philly bls french yahoo nber (default: all, in that order).
set -euo pipefail
ROOT=${1:?usage: fetch.sh <scratch-root> [source ...]}
shift
SOURCES=${*:-h15 treasury philly bls french yahoo nber}
want() { [[ " $SOURCES " == *" $1 "* ]]; }
NOW=$(date -u +%s)
UA="research-script/1.0"
newdir() { if [ -e "$ROOT/$1" ] && [ -n "$(ls -A "$ROOT/$1")" ]; then echo "refusing: $ROOT/$1 is not empty" >&2; exit 1; fi
  mkdir -p "$ROOT/$1"; echo "$ROOT/$1"; }
get() { # url out; retries on errors with a growing pause
  local i
  for i in 1 2 3 4; do
    if curl -sS -f -m 180 -A "$UA" -o "$2" "$1"; then return 0; fi
    echo "retry $i: $1" >&2; sleep $((10 * i))
  done
  return 1
}

if want h15; then d=$(newdir h15)
  # The whole H.15 release (every series and frequency) as one zip of SDMX XML.
  get "https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&filetype=zip" "$d/FRB_H15.zip"
fi

if want treasury; then d=$(newdir treasury)
  T="https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv"
  for y in $(seq 1990 2026); do
    get "$T/$y/all?type=daily_treasury_yield_curve&field_tdr_date_value=$y&page&_format=csv" "$d/curve_$y.csv"
    sleep 1
  done
  for y in 2025 2026; do
    get "$T/$y/all?type=daily_treasury_bill_rates&field_tdr_date_value=$y&page&_format=csv" "$d/bills_$y.csv"
    sleep 1
  done
fi

if want philly; then d=$(newdir philly)
  P="https://www.philadelphiafed.org/-/media/FRBP/Assets/Surveys-And-Data/real-time-data/data-files"
  get "$P/xlsx/rucQvMd.xlsx?sc_lang=en&hash=A96BC0C2253B04EAEB8C4DC42D4F5CBA" "$d/rucQvMd.xlsx"
  sleep 1
  get "$P/RUC/specific_documentation_RUC.pdf?sc_lang=en&hash=6BE5193C1647B3EDF9DBF9D719144461" "$d/specific_documentation_RUC.pdf"
fi

if want bls; then d=$(newdir bls)
  # API v1 (no key): a POST of at most 10 years per request (a GET returns only the last 3 years). A refusal is
  # reported, not worked around (cross-check only).
  for y0 in 1948 1958 1968 1978 1988 1998 2008 2018; do
    y1=$((y0 + 9))
    curl -sS -f -m 120 -A "$UA" -H 'Content-Type: application/json' -o "$d/LNS14000000_$y0.json" \
      -d "{\"seriesid\":[\"LNS14000000\"],\"startyear\":\"$y0\",\"endyear\":\"$y1\"}" \
      "https://api.bls.gov/publicAPI/v1/timeseries/data/" || echo "bls refused: $y0" >&2
    sleep 2
  done
fi

if want french; then d=$(newdir french)
  get "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_Factors_daily_CSV.zip" \
    "$d/F-F_Research_Data_Factors_daily_CSV.zip"
fi

if want yahoo; then d=$(newdir yahoo)
  for i in 1 2 3 4 5 6; do
    if curl -sS -f -m 120 -A "$UA" -o "$d/SPY.json" \
      "https://query2.finance.yahoo.com/v8/finance/chart/SPY?period1=0&period2=$NOW&interval=1d&events=div,split"; then break; fi
    rm -f "$d/SPY.json"; echo "yahoo retry $i" >&2; sleep 60
  done
  [ -s "$d/SPY.json" ] || { echo "yahoo failed: SPY" >&2; exit 1; }
fi

if want nber; then d=$(newdir nber)
  get "https://www.nber.org/research/data/us-business-cycle-expansions-and-contractions" "$d/cycles.html"
fi
ls -la "$ROOT"/*/ | head -80
