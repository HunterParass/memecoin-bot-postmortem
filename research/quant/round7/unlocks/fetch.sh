#!/usr/bin/env bash
# Download the token-unlock study's public, keyless inputs into a scratch folder (never the repo).
# Each source gets its own new, empty folder under $1. Gentle pace: about one request a second.
# Usage: bash fetch.sh <scratch-root> <source> [arg]
# Sources:
#   llama       DefiLlama's public emissions dataset bucket: the protocol list and one JSON per protocol (~7 min)
#   meta        CoinGecko's coin list (ids -> tickers), Binance spot exchangeInfo, data.binance.vision symbol listings
#   platforms   CoinGecko's coin list with contract addresses (blinding check)
#   spot  FILE  Binance spot daily klines (data-api.binance.vision) for the symbols listed in FILE, one per line
#   um    FILE [FROM TO]  Binance USD-M perpetual daily klines and funding (data.binance.vision monthly zips),
#               one symbol a line; months FROM..TO (YYYY-MM)
set -euo pipefail
ROOT=${1:?usage: fetch.sh <scratch-root> <source> [arg]}
SRC=${2:?source}
UA="research-script/1.0"
PY=/home/user/ClaudeBot/.venv/bin/python
newdir() { if [ -e "$ROOT/$1" ] && [ -n "$(ls -A "$ROOT/$1")" ]; then echo "refusing: $ROOT/$1 is not empty" >&2; exit 1; fi
  mkdir -p "$ROOT/$1"; echo "$ROOT/$1"; }
get() { # url out; retries on errors with a growing pause; a 404 is final (returns 2). Writes via a .part file,
  # so a stopped download never leaves a partial file under the final name.
  local i code
  for i in 1 2 3 4; do
    code=$(curl -sS -m 120 -A "$UA" -o "$2.part" -w "%{http_code}" "$1" || echo 000)
    if [ "$code" = 200 ]; then mv "$2.part" "$2"; return 0; fi
    rm -f "$2.part"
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
    [[ "$s" =~ ^[A-Z0-9]{1,20}USDT$ ]] || { echo "skip $s" >&2; continue; }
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
  # For each perpetual symbol: list its monthly files in the bucket (lists kept in _lists/), then fetch every month
  # from FROM to TO (YYYY-MM, default 2020-01 to 2099-12). Files are small and served from a CDN: ~1 request a second.
  # (November 2026 has no monthly file yet, and funding has no daily files: R2 trades end by Oct 31, 2026.)
  LIST=${3:?symbol file}; FROM=${4:-2020-01}; TO=${5:-2099-12}
  d=$ROOT/binance_um; [ -d "$d" ] || d=$(newdir binance_um); mkdir -p "$d/_lists"
  while read -r s; do
    [[ "$s" =~ ^[A-Z0-9]{1,24}USDT$ ]] || { echo "skip $s" >&2; continue; }
    [ -e "$d/$s.done.$FROM.$TO" ] && continue
    for k in klines fundingRate; do
      p="$k/$s"; [ $k = klines ] && p="klines/$s/1d"
      lst="$d/_lists/$s-$k.xml"
      if [ ! -s "$lst" ]; then
        get "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision?prefix=data/futures/um/monthly/$p/&delimiter=/" \
          "$lst"
        sleep 1
      fi
      for key in $(grep -o '<Key>[^<]*\.zip</Key>' "$lst" | sed 's/<[^>]*>//g'); do
        f=$(basename "$key")
        [[ "$f" =~ ^$s-(1d|fundingRate)-(20[2-9][0-9]-[01][0-9])\.zip$ ]] || continue
        m=${BASH_REMATCH[2]}
        [[ "$m" < "$FROM" || "$m" > "$TO" ]] && continue
        [ -s "$d/$f" ] && continue
        get "https://data.binance.vision/$key" "$d/$f" || echo "failed: $key" >&2
        sleep 0.7
      done
    done
    touch "$d/$s.done.$FROM.$TO"
  done < "$LIST"
  ;;
*) echo "unknown source $SRC" >&2; exit 1;;
esac
echo "done: $SRC"
