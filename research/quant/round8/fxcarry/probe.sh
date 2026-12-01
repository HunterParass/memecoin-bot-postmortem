#!/usr/bin/env bash
# Which public sources answer? Prints only HTTP status codes and byte counts (no rates or prices are read).
# Usage: bash probe.sh <new empty scratch folder>
set -u
D=${1:?scratch folder}
UA='research-script/1.0'
probe() {
  local name=$1 url=$2
  local res
  res=$(curl -sS -L -A "$UA" --max-time 60 -o "$D/$name" -w '%{http_code} %{size_download}' "$url" 2>&1 | tail -1)
  echo "$name -> $res"
  sleep 2
}
probe ecb_keys.xml 'https://data-api.ecb.europa.eu/service/data/EXR/D..EUR.SP00.A?detail=serieskeysonly'
probe oecd_flow.xml 'https://sdmx.oecd.org/public/rest/dataflow/OECD.SDD.STES/DSD_STES@DF_FINMARK/latest?references=none'
probe tsy_2002.csv 'https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/2002/all?type=daily_treasury_bill_rates&field_tdr_date_value=2002&page&_format=csv'
probe tsy_1999.csv 'https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/1999/all?type=daily_treasury_bill_rates&field_tdr_date_value=1999&page&_format=csv'
probe vix_head.txt 'https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv'
probe bis_flow.xml 'https://stats.bis.org/api/v1/dataflow/BIS/WS_CBPOL/latest?references=none'
probe fed_h10.html 'https://www.federalreserve.gov/datadownload/Choose.aspx?rel=H10'
probe fed_h15.html 'https://www.federalreserve.gov/datadownload/Choose.aspx?rel=H15'
