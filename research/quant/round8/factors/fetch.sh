#!/usr/bin/env bash
# Download the public, keyless inputs of the factor-fund study into a scratch folder (never the repo).
# Each source gets its own new, empty folder under $1. Gentle pace: about one request a second or slower.
# Usage: bash fetch.sh <scratch-root> [source ...]    Sources: yahoo french stooq stockanalysis (default: all).
set -euo pipefail
ROOT=${1:?usage: fetch.sh <scratch-root> [source ...]}
shift
SOURCES=${*:-yahoo french stooq stockanalysis}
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
  for t in SPY VTI VT VTV IWD RPV VBR IJS AVUV DFSV MTUM QUAL USMV SPLV RSP LRGF ^IRX BTC-USD SOL-USD; do
    f="$d/${t#^}.json"
    [ -s "$f" ] && continue
    for i in $(seq 1 12); do
      h=query$((1 + i % 2)).finance.yahoo.com
      if curl -sS -f -m 120 -A "$UA" -o "$f" "https://$h/v8/finance/chart/$t?period1=0&period2=$NOW&interval=1d&events=div,split" \
         && head -c 20 "$f" | grep -q chart; then break; fi
      rm -f "$f"; echo "yahoo retry $i: $t" >&2; sleep 60
    done
    [ -s "$f" ] || { echo "yahoo failed: $t" >&2; exit 1; }
    sleep 3
  done
fi

if want french; then d=$(newdir french)
  B=https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp
  for z in F-F_Research_Data_Factors F-F_Research_Data_5_Factors_2x3 F-F_Momentum_Factor Portfolios_Formed_on_VAR \
           6_Portfolios_2x3 6_Portfolios_ME_Prior_12_2 6_Portfolios_ME_OP_2x3 6_Portfolios_ME_INV_2x3; do
    get "$B/${z}_CSV.zip" "$d/$z.zip"; sleep 1.5
  done
fi

# Stooq is a check only: if it answers with anything but a CSV (it may want a key), the folder is left empty.
if want stooq; then d=$(newdir stooq)
  for t in spy vtv vbr mtum qual usmv; do
    curl -sS -m 60 -A "$UA" -o "$d/$t.csv" "https://stooq.com/q/d/l/?s=$t.us&i=d" || true
    if ! head -1 "$d/$t.csv" 2>/dev/null | grep -qi '^date,'; then echo "stooq refused or no CSV: $t" >&2; rm -f "$d/$t.csv"; break; fi
    sleep 2
  done
fi

# Stooq refused on Nov 30 (PLAN.md amendment): stockanalysis.com's public history API is the second source instead
# (10 years of daily closes, as in round 6's trend test).
if want stockanalysis; then d=$(newdir stockanalysis)
  for t in spy vtv vbr mtum qual usmv; do
    get "https://stockanalysis.com/api/symbol/e/$t/history?range=10Y&period=Daily" "$d/$t.json"; sleep 5
  done
fi
echo done
