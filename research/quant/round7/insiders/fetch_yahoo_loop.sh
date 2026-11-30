#!/bin/bash
# Run fetch_yahoo.py until every symbol in the list is done. When Yahoo keeps refusing (HTTP 429) the fetcher
# stops; this waits 10 minutes and tries again, so Yahoo sees at most a few requests while it is busy.
# Usage: [PYTHON=.venv/bin/python] fetch_yahoo_loop.sh <repo folder> <yahoo dir> <symbols.txt>
Q=$1; OUT=$2; LIST=$3
PY=${PYTHON:-python3}  # the project venv's python in practice
while true; do
    $PY -I "$Q/fetch_yahoo.py" --out "$OUT" --symbols "$LIST" --sleep 1.0 --keep-json SPY
    rc=$?
    if [ $rc -eq 0 ]; then echo "list done $(date -u +%H:%M)"; exit 0; fi
    echo "refused, waiting 10 minutes ($(date -u +%H:%M))"
    sleep 600
done
