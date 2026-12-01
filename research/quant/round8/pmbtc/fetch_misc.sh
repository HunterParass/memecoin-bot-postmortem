#!/usr/bin/env bash
# Binance 1-minute BTC/USDT candles (Jan 2025 - Nov 2026), BTC and SOL daily candles, and the US Treasury's daily
# bill rates, into new empty folders under the scratch root. Public, keyless, about one request a second.
# Usage: bash fetch_misc.sh <scratch-root>
set -euo pipefail
ROOT=${1:?usage: fetch_misc.sh <scratch-root>}
UA="research-script"
newdir() { if [ -e "$ROOT/$1" ] && [ -n "$(ls -A "$ROOT/$1")" ]; then echo "refusing: $ROOT/$1 is not empty" >&2; exit 1; fi
  mkdir -p "$ROOT/$1"; echo "$ROOT/$1"; }
get() { # url out; quiet failure (a missing monthly file falls back to daily files)
  local i
  for i in 1 2 3; do
    if curl -sS -f -L -m 300 -A "$UA" -o "$2" "$1" 2>/dev/null; then sleep 1; return 0; fi
    sleep $((5 * i))
  done
  rm -f "$2"; return 1
}
B=https://data.binance.vision/data/spot
d=$(newdir binance)
for ym in 2025-01 2025-02 2025-03 2025-04 2025-05 2025-06 2025-07 2025-08 2025-09 2025-10 2025-11 2025-12 \
          2026-01 2026-02 2026-03 2026-04 2026-05 2026-06 2026-07 2026-08 2026-09 2026-10 2026-11; do
  if ! get "$B/monthly/klines/BTCUSDT/1m/BTCUSDT-1m-$ym.zip" "$d/BTCUSDT-1m-$ym.zip"; then
    echo "no monthly file for $ym: daily files" >&2
    for dd in $(seq -w 1 31); do
      get "$B/daily/klines/BTCUSDT/1m/BTCUSDT-1m-$ym-$dd.zip" "$d/BTCUSDT-1m-$ym-$dd.zip" || true
    done
  fi
done
for s in BTCUSDT SOLUSDT; do
  for ym in 2026-06 2026-07 2026-08 2026-09 2026-10 2026-11; do
    if ! get "$B/monthly/klines/$s/1d/$s-1d-$ym.zip" "$d/$s-1d-$ym.zip"; then
      for dd in $(seq -w 1 30); do get "$B/daily/klines/$s/1d/$s-1d-$ym-$dd.zip" "$d/$s-1d-$ym-$dd.zip" || true; done
    fi
  done
done
t=$(newdir treasury)
for y in 2025 2026; do
  get "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/$y/all?type=daily_treasury_bill_rates&field_tdr_date_value=$y&page&_format=csv" "$t/bills_$y.csv"
done
ls "$d" | wc -l; ls -la "$t"
echo done
