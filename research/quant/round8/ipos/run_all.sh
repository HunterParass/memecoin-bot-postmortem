#!/usr/bin/env bash
# Rerun the IPO study end to end (downloads take about 4 hours at one request a second; files already saved in the
# scratch folder are skipped). Run from this folder. Python is the project's venv, isolated mode.
set -euo pipefail
PY="nice -n 10 /home/user/ClaudeBot/.venv/bin/python -I"
S=/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8ipos
$PY fetch_calendar.py                      # Nasdaq IPO calendar 2009-2026 + stock screener
$PY deals.py stage1                        # deals_all.csv: name/price/exchange rules
$PY pool.py                                # pool.csv: the seasoned-stock pool
$PY fetch_overview.py --workers 4          # Nasdaq deal overviews (shares, lock-up, CIK)
$PY fetch_edgar.py                         # EDGAR submissions (SIC, former names, filings)
$PY deals.py stage2                        # deals.csv: SIC and SPAC rules, fates
$PY match.py lists
$PY fetch_charts.py $S/lists/chart_symbols.txt --workers 3 --etf SPY,IPO,QQQ,IWM
$PY match.py match                         # matched.csv
$PY flag_splits.py                         # IPOs whose day-1 close looks split-shifted -> Yahoo split events
$PY fetch_misc.py splits $S/lists/split_check.txt
$PY fetch_misc.py tbills
$PY fetch_misc.py coinbase
$PY prepare.py                             # the price panel
$PY nulls.py                               # which stocks need dividends
$PY fetch_dividends.py $S/lists/div_symbols.txt --etf SPY,IPO,QQQ,IWM
$PY checks.py                              # completeness against Ritter's lists
$PY selftest.py
$PY fit.py                                 # fitting IPOs, X frozen in frozen.json
$PY score.py                               # scored IPOs once -> results.json
$PY report.py                              # TABLES.md
