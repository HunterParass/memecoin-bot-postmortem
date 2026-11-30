#!/usr/bin/env bash
# The SEC and Yahoo downloads in order, one SEC request at a time (~1 a second), into the scratch folder.
# Usage: bash fetch_all.sh [step ...]   steps: spac_subs spac_xbrl spac_yahoo deal_subs broken_yahoo (default: all)
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
PY="/home/user/ClaudeBot/.venv/bin/python -I"
S=/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8mergerarb
STEPS=${*:-spac_subs spac_xbrl spac_yahoo deal_subs broken_yahoo}
want() { [[ " $STEPS " == *" $1 "* ]]; }
if want spac_subs; then $PY "$HERE/fetch_sec.py" subs "$S" subs_spac "$S/lists/spac_ciks.csv"; fi
if want spac_xbrl; then
  $PY "$HERE/universe.py" spac_next
  $PY "$HERE/fetch_sec.py" xbrl "$S" "$S/lists/spac_xbrl_ciks.csv"
fi
if want spac_yahoo; then $PY "$HERE/fetch_yahoo.py" "$S" yahoo_spac "@$S/lists/spac_tickers.txt"; fi
if want deal_subs; then $PY "$HERE/fetch_sec.py" subs "$S" subs_deals "$S/lists/deal_ciks.csv"; fi
if want broken_yahoo; then
  $PY "$HERE/universe.py" deal_next
  $PY "$HERE/fetch_yahoo.py" "$S" yahoo_broken "@$S/lists/broken_tickers.txt"
fi
echo "fetch_all done: $STEPS"
