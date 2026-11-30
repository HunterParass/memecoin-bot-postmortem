#!/usr/bin/env bash
# Download the token-unlock study's public, keyless inputs into a scratch folder (never the repo).
# Each source gets its own new, empty folder under $1. Gentle pace: about one request a second.
# Usage: bash fetch.sh <scratch-root> <source> [arg]
# Sources:
#   llama       DefiLlama's public emissions dataset bucket: the protocol list and one JSON per protocol (~7 min)
#   meta        CoinGecko's coin list (ids -> tickers), Binance spot exchangeInfo, data.binance.vision symbol listings
#   platforms   CoinGecko's coin list with contract addresses (blinding check)
#   spot  FILE  Binance spot daily klines (data-api.binance.vision) for the symbols listed in FILE, one per line
#   um    FILE  Binance USD-M perpetual daily klines and funding (data.binance.vision monthly zips), FILE = "SYM YYYY-MM"
set -euo pipefail
ROOT=${1:?usage: fetch.sh <scratch-root> <source> [arg]}
SRC=${2:?source}
UA="research-script/1.0"
PY=/home/user/ClaudeBot/.venv/bin/python
newdir() { if [ -e "$ROOT/$1" ] && [ -n "$(ls -A "$ROOT/$1")" ]; then echo "refusing: $ROOT/$1 is not empty" >&2; exit 1; fi
  mkdir -p "$ROOT/$1"; echo "$ROOT/$1"; }
get() { # url out; retries on errors with a growing pause; a 404 is final (returns 2)
  local i code
  for i in 1 2 3 4; do
    code=$(curl -sS -m 120 -A "$UA" -o "$2" -w "%{http_code}" "$1" || echo 000)
    if [ "$code" = 200 ]; then return 0; fi
    rm -f "$2"
    if [ "$code" = 404 ]; then return 2; fi
    echo "retry $i ($code): $1" >&2; sleep $((10 * i))
  done
  return 1
}

case "$SRC" in
llama)
  d=$ROOT/llama; [ -d "$d" ] || d=$(newdir llama)
  [ -s "$d/_list.json" ] || get "https://defillama-datasets.llama.fi/emissionsProtocolsList" "$d/_list.json"
  # The list is a JSON array of slugs; only slugs matching [a-z0-9.-] are used in a URL or a file name.
  $PY -I -c 'import json,re,sys; [print(s) for s in json.load(open(sys.argv[1])) if re.fullmatch(r"[a-z0-9][a-z0-9.\-]{0,80}", s)]' \
    "$d/_list.json" > "$d/_slugs.txt"
  while read -r s; do
    [ -s "$d/$s.json" ] && continue
    get "https://defillama-datasets.llama.fi/emissions/$s" "$d/$s.json" || echo "failed: $s" >&2
    sleep 1
  done < "$d/_slugs.txt"
  ;;
meta)
  d=$(newdir meta)
  get "https://api.coingecko.com/api/v3/coins/list" "$d/coingecko_coins_list.json"; sleep 2
  get "https://data-api.binance.vision/api/v3/exchangeInfo" "$d/binance_spot_exchangeInfo.json"; sleep 2
  for p in data/spot/monthly/klines/ data/futures/um/monthly/klines/ data/futures/um/monthly/fundingRate/; do
    n=$(echo "$p" | tr '/' '_'); i=0; marker=""
    while :; do
      get "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision?prefix=$p&delimiter=/&marker=$marker" "$d/s3_${n}_$i.xml"
      sleep 1
      grep -q '<IsTruncated>true</IsTruncated>' "$d/s3_${n}_$i.xml" || break
      marker=$(grep -o '<Prefix>[^<]*</Prefix>' "$d/s3_${n}_$i.xml" | tail -1 | sed 's/<[^>]*>//g')
      i=$((i + 1))
    done
  done
  ;;
platforms)
  # CoinGecko's coin list with contract addresses, for the blinding check (Solana mints ending in "pump")
  d=$(newdir platforms)
  get "https://api.coingecko.com/api/v3/coins/list?include_platform=true" "$d/coingecko_coins_platforms.json"
  ;;
spot)
  LIST=${3:?symbol file}; d=$ROOT/binance_spot; [ -d "$d" ] || d=$(newdir binance_spot)
  while read -r s; do
    [[ "$s" =~ ^[A-Z0-9]{2,20}USDT$ ]] || { echo "skip $s" >&2; continue; }
    [ -e "$d/${s}.done" ] && continue
    # 1000 daily candles a request, from 2020-01-01; walk forward until a short page
    start=1577836800000; part=0
    while :; do
      get "https://data-api.binance.vision/api/v3/klines?symbol=$s&interval=1d&limit=1000&startTime=$start" \
        "$d/${s}_$part.json" || break
      sleep 1
      n=$($PY -I -c 'import json,sys; k=json.load(open(sys.argv[1])); print(len(k), k[-1][0] + 86400000 if k else 0)' \
        "$d/${s}_$part.json")
      cnt=${n% *}; nxt=${n#* }
      [ "$cnt" -lt 1000 ] && break
      start=$nxt; part=$((part + 1))
    done
    touch "$d/${s}.done"
  done < "$LIST"
  ;;
um)
  LIST=${3:?"SYM YYYY-MM" file}; d=$ROOT/binance_um; [ -d "$d" ] || d=$(newdir binance_um)
  while read -r s m; do
    [[ "$s" =~ ^[A-Z0-9]{2,24}USDT$ && "$m" =~ ^20[0-9]{2}-[01][0-9]$ ]] || { echo "skip $s $m" >&2; continue; }
    for kind in klines fundingRate; do
      if [ $kind = klines ]; then
        url="https://data.binance.vision/data/futures/um/monthly/klines/$s/1d/$s-1d-$m.zip"; out="$d/$s-1d-$m.zip"
      else
        url="https://data.binance.vision/data/futures/um/monthly/fundingRate/$s/$s-fundingRate-$m.zip"
        out="$d/$s-fundingRate-$m.zip"
      fi
      [ -s "$out" ] || [ -e "$out.404" ] && continue
      rc=0; get "$url" "$out" || rc=$?
      [ $rc = 2 ] && touch "$out.404"
      sleep 1
    done
  done < "$LIST"
  ;;
*) echo "unknown source $SRC" >&2; exit 1;;
esac
echo "done: $SRC"
