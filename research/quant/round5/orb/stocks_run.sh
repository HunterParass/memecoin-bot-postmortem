#!/bin/bash
# Stage 2 driver: for each month, download the full monthly file into its own empty folder, run pass 1, delete it.
#   bash stocks_run.sh SCRATCH 2022-12 2026-03
set -euo pipefail
S="$1"; FROM="$2"; TO="$3"
HERE="$(cd "$(dirname "$0")" && pwd)"
PY=/home/user/ClaudeBot/.venv/bin/python
mkdir -p "$S/stocks_state" "$S/stocks_trades"
y=${FROM%-*}; m=${FROM#*-}; y2=${TO%-*}; m2=${TO#*-}
while [ "$((10#$y * 12 + 10#$m))" -le "$((10#$y2 * 12 + 10#$m2))" ]; do
  ym=$(printf "%04d-%02d" "$((10#$y))" "$((10#$m))")
  if [ ! -f "$S/stocks_trades/trades_$ym.parquet" ]; then
    D="$S/dl_stocks_$ym"
    rm -rf "$D"; mkdir -p "$D"
    curl -s -L --fail --retry 5 --retry-delay 20 --max-time 1200 -A "research-script/1.0" \
      -o "$D/ohlcv_$ym.parquet" "https://huggingface.co/datasets/mito0o852/OHLCV-1m/resolve/main/data/ohlcv_$ym.parquet"
    nice -n 5 "$PY" -I "$HERE/stocks.py" month --file "$D/ohlcv_$ym.parquet" --state "$S/stocks_state/state.parquet" \
      --out "$S/stocks_trades"
    rm -rf "$D"
    sleep 5
  fi
  m=$((10#$m + 1)); if [ "$m" -gt 12 ]; then m=1; y=$((10#$y + 1)); fi
done
echo "stage 2 pass 1 done"
