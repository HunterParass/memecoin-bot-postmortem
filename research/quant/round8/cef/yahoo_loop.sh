#!/bin/bash
# Retry Yahoo gently (it is shared and rate-limited): one small probe every 15 minutes; when it answers, run the
# resumable fetch; give up after 16 tries (~4 hours; PLAN.md section 10 asks for at least 3 hours).
# Usage: yahoo_loop.sh <scratch-root>    (reads <root>/lists/yahoo_list.txt, writes <root>/yahoo/)
S=$1
CODE=$(cd "$(dirname "$0")" && pwd)
for i in $(seq 1 16); do
  n=$(ls "$S/yahoo" 2>/dev/null | wc -l)
  if [ "$n" -ge "$(wc -l < "$S/lists/yahoo_list.txt")" ]; then echo "done: $n files"; exit 0; fi
  c=$(curl -s -m 30 -A "research-script/1.0" -o /dev/null -w '%{http_code}' \
      "https://query2.finance.yahoo.com/v8/finance/chart/SPY?period1=1700000000&period2=1700100000&interval=1d")
  echo "$(date -u +%H:%M) probe $c files $n"
  if [ "$c" = "200" ]; then
    nice -n 10 /home/user/ClaudeBot/.venv/bin/python -I "$CODE/fetch_yahoo.py" "$S/yahoo" "@$S/lists/yahoo_list.txt" 2>&1 | tail -3
  fi
  sleep 900
done
echo "gave up after 16 tries: $(ls "$S/yahoo" | wc -l) files"
