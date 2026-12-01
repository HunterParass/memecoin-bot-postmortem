# Tables: new specialized (sector and thematic) ETFs against SPY

All numbers from fit_results.json (launches 2008-2019), results.json (scored launches Jan 2020 - Nov 2025) and checks.json. Written by report.py.

## Launches a year (in the price data; survivors mostly)

| year | thematic | sector | broad |
|---|---|---|---|
| 2008 | 3 | 3 | 3 |
| 2009 | 2 | 2 | 10 |
| 2010 | 2 | 15 | 18 |
| 2011 | 3 | 11 | 16 |
| 2012 | 3 | 3 | 9 |
| 2013 | 3 | 9 | 19 |
| 2014 | 8 | 4 | 8 |
| 2015 | 4 | 10 | 29 |
| 2016 | 14 | 8 | 34 |
| 2017 | 7 | 4 | 41 |
| 2018 | 18 | 7 | 37 |
| 2019 | 20 | 4 | 43 |
| 2020 | 12 | 4 | 57 |
| 2021 | 28 | 11 | 68 |
| 2022 | 20 | 13 | 80 |
| 2023 | 25 | 18 | 101 |
| 2024 | 18 | 13 | 120 |
| 2025 | 29 | 21 | 154 |

Closed tickers found in older listings (US-equity by the rule): 179 ({'broad': 115, 'specialized': 64}); with usable prices: 0.

## Fit launches (2008-2019): seen before scoring

Theme run-up threshold X (67th percentile, frozen): +6.0% over SPY in the 12 months before launch (151 known, 16 unknown).

### The four tests, fit launches (context, no verdict)

| test | launches | fund (mean) | SPY same days | gap vs SPY (mean) | median gap | P per launch | broad launches' gap | null position | calendar-time gap a month | P calendar | passes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| T1 all specialized, 12 months | 167 | +8.2% | +8.6% | **+0.4%** | +0.9% | 0.291 | +2.2% | 1.000 | -0.09% | 0.598 | no |
| T2 all specialized, 36 months | 167 | +37.9% | +42.9% | **+4.9%** | +4.7% | 0.109 | +4.8% | 0.451 | +0.21% | 0.176 | no |
| T3 hottest themes (run-up >= X), 12 months | 50 | +7.5% | +5.9% | **-1.6%** | +1.9% | 0.646 | +1.0% | 1.000 | -0.01% | 0.533 | no |
| T4 short new specialized / long SPY, 3% borrow | 34 open a month, 176 months | | | | | | broad null -0.35% a month | 0.0000 | **-0.04%** | 0.560 | no |

Gap = SPY's return minus the fund's (positive = the new fund lost). P = chance of a gap of zero or less (small P = clearly lost). Null position = share of random same-month broad launches that lost at least as much. Calendar-time = each month, the average gap of all funds in their first 12 (T1, T3) or 36 (T2, T4) months. The bar: every P and the null position below 0.0125.

### Holding a new fund, fit launches (per launch, after 0.25% a side trading costs; fees are inside prices)

| group | hold | launches | fund mean | fund median | SPY same days | mean gap | beat SPY | lost money | lost half | $2,000 became (median) | (mean) | in SPY |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| specialized | 1 yr | 167 | +8.2% | +9.1% | +8.6% | +0.4% | 46% | 33% | 4% | $2,182 | $2,165 | $2,173 |
| specialized | 3 yr | 167 | +37.9% | +33.3% | +42.9% | +4.9% | 43% | 18% | 4% | $2,665 | $2,759 | $2,858 |
| specialized | 5 yr | 167 | +56.7% | +48.8% | +79.2% | +22.5% | 31% | 19% | 6% | $2,976 | $3,133 | $3,583 |
| thematic | 1 yr | 87 | +6.5% | +7.2% | +7.7% | +1.1% | 45% | 37% | 3% | $2,144 | $2,131 | $2,153 |
| thematic | 3 yr | 87 | +44.0% | +37.5% | +45.0% | +0.9% | 43% | 17% | 5% | $2,750 | $2,881 | $2,900 |
| thematic | 5 yr | 87 | +62.8% | +50.8% | +80.8% | +18.0% | 32% | 15% | 5% | $3,016 | $3,256 | $3,615 |
| sector | 1 yr | 80 | +10.1% | +10.4% | +9.7% | -0.4% | 48% | 29% | 4% | $2,209 | $2,202 | $2,194 |
| sector | 3 yr | 80 | +31.3% | +28.9% | +40.6% | +9.3% | 44% | 19% | 4% | $2,577 | $2,626 | $2,812 |
| sector | 5 yr | 80 | +50.0% | +46.0% | +77.4% | +27.5% | 30% | 24% | 8% | $2,919 | $3,000 | $3,549 |
| broad | 1 yr | 267 | +7.2% | +8.3% | +10.2% | +2.9% | 35% | 22% | 0% | $2,166 | $2,145 | $2,204 |
| broad | 3 yr | 267 | +35.9% | +33.4% | +43.5% | +7.7% | 33% | 4% | 0% | $2,667 | $2,717 | $2,871 |
| broad | 5 yr | 267 | +64.1% | +64.0% | +82.4% | +18.2% | 23% | 2% | 0% | $3,279 | $3,282 | $3,647 |

Doubled trading costs (0.50% a side): specialized gap 12 months +0.9%, 36 months +5.6%.
T4 with 0.5% borrow: +0.17% a month, P 0.225, $2,000 -> $2,528.
T4 with 10% borrow: -0.62% a month, P 0.999, $2,000 -> $625.

### Average path after launch, fit launches: fund value / SPY value - 1 at month-ends after the launch month

| months after | specialized mean | median | n | thematic mean | median | n | broad mean | median | n |
|---|---|---|---|---|---|---|---|---|---|
| 1 | -0.2% | -0.5% | 167 | -0.7% | -0.5% | 87 | -0.1% | +0.0% | 267 |
| 3 | -1.0% | -1.0% | 167 | -1.8% | -1.6% | 87 | -0.2% | -0.0% | 267 |
| 6 | -0.8% | -0.5% | 167 | -2.5% | -1.9% | 87 | -0.7% | -0.1% | 267 |
| 12 | -0.1% | -1.3% | 167 | -0.4% | -1.6% | 87 | -2.2% | -1.3% | 267 |
| 24 | +0.8% | -0.2% | 167 | +3.8% | +1.6% | 87 | -3.7% | -2.1% | 267 |
| 36 | -3.7% | -3.5% | 167 | -0.6% | -3.3% | 87 | -4.7% | -3.0% | 267 |
| 48 | -8.2% | -8.0% | 167 | -7.7% | -7.2% | 87 | -7.1% | -6.3% | 267 |
| 60 | -13.4% | -14.0% | 167 | -10.9% | -12.5% | 87 | -9.3% | -8.6% | 267 |

## Scored launches (Jan 2020 - Nov 2025): scored once

### The four tests, scored launches (the verdicts)

| test | launches | fund (mean) | SPY same days | gap vs SPY (mean) | median gap | P per launch | broad launches' gap | null position | calendar-time gap a month | P calendar | passes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| T1 all specialized, 12 months | 212 | +11.0% | +14.8% | **+3.7%** | +2.2% | 0.128 | +3.6% | 0.408 | +0.14% | 0.381 | no |
| T2 all specialized, 36 months | 125 | +36.5% | +51.9% | **+15.5%** | +25.1% | 0.151 | +16.0% | 0.608 | -0.05% | 0.544 | no |
| T3 hottest themes (run-up >= X), 12 months | 62 | +1.3% | +13.1% | **+11.8%** | +10.7% | 0.029 | +3.8% | 0.0000 | +0.62% | 0.152 | no |
| T4 short new specialized / long SPY, 3% borrow | 78 open a month, 82 months | | | | | | broad null -0.13% a month | 0.982 | **-0.30%** | 0.741 | no |

Gap = SPY's return minus the fund's (positive = the new fund lost). P = chance of a gap of zero or less (small P = clearly lost). Null position = share of random same-month broad launches that lost at least as much. Calendar-time = each month, the average gap of all funds in their first 12 (T1, T3) or 36 (T2, T4) months. The bar: every P and the null position below 0.0125.

### Holding a new fund, scored launches (per launch, after 0.25% a side trading costs; fees are inside prices)

| group | hold | launches | fund mean | fund median | SPY same days | mean gap | beat SPY | lost money | lost half | $2,000 became (median) | (mean) | in SPY |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| specialized | 1 yr | 212 | +11.0% | +12.6% | +14.8% | +3.7% | 43% | 35% | 5% | $2,251 | $2,220 | $2,295 |
| specialized | 3 yr | 125 | +36.5% | +20.1% | +51.9% | +15.5% | 26% | 30% | 6% | $2,402 | $2,729 | $3,039 |
| specialized | 5 yr | 50 | +34.2% | +31.2% | +92.8% | +58.6% | 16% | 34% | 8% | $2,624 | $2,684 | $3,855 |
| thematic | 1 yr | 132 | +7.9% | +11.1% | +13.8% | +5.8% | 39% | 39% | 8% | $2,221 | $2,159 | $2,275 |
| thematic | 3 yr | 80 | +16.2% | +11.0% | +48.0% | +31.8% | 22% | 41% | 9% | $2,219 | $2,324 | $2,959 |
| thematic | 5 yr | 37 | +19.9% | +19.1% | +92.6% | +72.7% | 11% | 41% | 11% | $2,383 | $2,399 | $3,852 |
| sector | 1 yr | 80 | +16.1% | +14.2% | +16.4% | +0.3% | 50% | 29% | 0% | $2,283 | $2,322 | $2,328 |
| sector | 3 yr | 45 | +72.5% | +31.5% | +59.0% | -13.5% | 33% | 11% | 0% | $2,630 | $3,450 | $3,180 |
| sector | 5 yr | 13 | +74.8% | +57.0% | +93.2% | +18.4% | 31% | 15% | 0% | $3,139 | $3,496 | $3,864 |
| broad | 1 yr | 580 | +14.4% | +13.2% | +18.4% | +4.0% | 31% | 18% | 0% | $2,265 | $2,288 | $2,368 |
| broad | 3 yr | 290 | +40.9% | +38.4% | +57.9% | +17.0% | 21% | 7% | 0% | $2,768 | $2,818 | $3,158 |
| broad | 5 yr | 116 | +66.8% | +73.0% | +97.2% | +30.3% | 15% | 6% | 0% | $3,461 | $3,337 | $3,943 |

Doubled trading costs (0.50% a side): specialized gap 12 months +4.3%, 36 months +16.2%.
T4 with 0.5% borrow: -0.09% a month, P 0.589, $2,000 -> $1,781.
T4 with 10% borrow: -0.88% a month, P 0.975, $2,000 -> $927.

### Average path after launch, scored launches: fund value / SPY value - 1 at month-ends after the launch month

| months after | specialized mean | median | n | thematic mean | median | n | broad mean | median | n |
|---|---|---|---|---|---|---|---|---|---|
| 1 | -0.2% | +0.1% | 212 | -1.0% | +0.0% | 132 | -0.2% | -0.2% | 580 |
| 3 | -1.6% | -0.9% | 212 | -2.9% | -1.7% | 132 | -0.5% | -0.6% | 580 |
| 6 | -2.7% | -2.4% | 212 | -4.4% | -3.8% | 132 | -1.4% | -1.2% | 580 |
| 12 | -3.7% | -1.1% | 212 | -6.5% | -2.2% | 132 | -3.1% | -2.8% | 580 |
| 24 | -10.7% | -13.3% | 157 | -17.8% | -16.2% | 99 | -6.8% | -6.0% | 403 |
| 36 | -12.7% | -17.1% | 127 | -22.4% | -25.2% | 82 | -10.2% | -8.0% | 295 |
| 48 | -17.8% | -21.8% | 88 | -24.8% | -25.4% | 60 | -12.3% | -9.3% | 194 |
| 60 | -30.3% | -31.0% | 50 | -38.2% | -39.9% | 37 | -14.9% | -12.7% | 116 |

## Famous examples (from each fund's first close in the data; no trading costs)

| fund | first day | in sample | group | 1 yr | SPY | 3 yr | SPY | 5 yr | SPY | to Nov 30, 2026 | SPY | $2,000 became | in SPY | worst fall |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| AIQ | 20180516 | yes | ai_robotics | +7% | +7% | +89% | +60% | +71% | +68% | +285% | +206% | $7,705 | $6,128 | -45% |
| ARKF | 20190204 | yes | crypto_blockchain | +30% | +23% | +55% | +77% | +28% | +97% | +92% | +202% | $3,838 | $6,044 | -79% |
| ARKG | 20141031 | yes | genomics_medtech_theme | +1% | +4% | +25% | +30% | +56% | +61% | +134% | +323% | $4,675 | $8,468 | -84% |
| ARKK | 20141031 | yes | innovation | +0% | +4% | +72% | +30% | +133% | +61% | +280% | +323% | $7,602 | $8,468 | -81% |
| ARKQ | 20140930 | yes | ev_battery | -12% | -3% | +61% | +29% | +63% | +54% | +454% | +333% | $11,078 | $8,667 | -60% |
| ARKW | 20140930 | yes | internet_ecommerce | +6% | -3% | +103% | +29% | +142% | +54% | +637% | +333% | $14,740 | $8,667 | -80% |
| ARKX | 20210330 | yes | space_drones | -9% | +19% | -28% | +38% | +50% | +79% | +36% | +101% | $2,721 | $4,010 | -44% |
| BETZ | 20200604 | yes | gaming_metaverse | +98% | +38% | +8% | +44% | +37% | +108% | +4% | +157% | $2,071 | $5,149 | -61% |
| BITQ | 20210512 | yes | crypto_blockchain | -66% | -2% | -52% | +35% | +14% | +94% | -31% | +95% | $1,387 | $3,892 | -90% |
| BLOK | 20180117 | yes | crypto_blockchain | -19% | -4% | +108% | +43% | -7% | +51% | +157% | +200% | $5,139 | $5,991 | -77% |
| BOTZ | 20160913 | yes | ai_robotics | +44% | +18% | +41% | +48% | +173% | +128% | +120% | +300% | $4,403 | $8,008 | -56% |
| BUG | 20191031 | yes | cyber | +34% | +10% | +59% | +33% | +102% | +103% | +237% | +167% | $6,749 | $5,344 | -42% |
| BUZZ | 20210304 | no (broad) |  | -24% | +17% | -11% | +42% | +36% | +92% | +29% | +110% | $2,576 | $4,202 | -57% |
| CHAT | 20230518 | yes | ai_robotics | +38% | +28% | +274% | +86% |  |  | +173% | +83% | $5,455 | $3,652 | -42% |
| CIBR | 20150707 | yes | cyber | -14% | +1% | +35% | +36% | +76% | +63% | +430% | +310% | $10,598 | $8,209 | -34% |
| CLOU | 20190416 | yes | cloud_data | +8% | -2% | +44% | +59% | +37% | +87% | +76% | +182% | $3,521 | $5,640 | -54% |
| DRIV | 20180417 | yes | ev_battery | -3% | +9% | +88% | +62% | +60% | +67% | +100% | +209% | $3,992 | $6,175 | -42% |
| ESPO | 20181017 | yes | gaming_metaverse | +10% | +8% | +127% | +69% | +71% | +63% | +261% | +195% | $7,218 | $5,896 | -51% |
| FINX | 20160913 | yes | fintech | +36% | +18% | +95% | +48% | +241% | +128% | +63% | +300% | $3,259 | $8,008 | -64% |
| HACK | 20141112 | yes | cyber | +5% | +0% | +18% | +28% | +64% | +60% | +429% | +319% | $10,582 | $8,372 | -43% |
| HERO | 20191031 | yes | gaming_metaverse | +77% | +10% | +20% | +33% | +61% | +103% | +103% | +167% | $4,066 | $5,344 | -54% |
| IBUY | 20160420 | yes | internet_ecommerce | +20% | +13% | +99% | +45% | +395% | +112% | +172% | +306% | $5,442 | $8,128 | -73% |
| ICLN | 20080625 | no (excluded) |  | -56% | -30% | -71% | -4% | -83% | +22% | -67% | +548% | $653 | $12,955 | -88% |
| IPO | 20131016 | yes | new_issues | +6% | +8% | +1% | +23% | +38% | +68% | +131% | +396% | $4,628 | $9,924 | -69% |
| JETS | 20150430 | yes | industrials_transport | -2% | -1% | +29% | +30% | -40% | +44% | +24% | +310% | $2,483 | $8,191 | -65% |
| LIT | 20100723 | yes | ev_battery | +30% | +22% | -24% | +53% | -37% | +87% | +98% | +673% | $3,955 | $15,466 | -66% |
| METV | 20210630 | yes | gaming_metaverse | -47% | -11% | -12% | +35% | +27% | +88% | +35% | +84% | $2,702 | $3,674 | -60% |
| MJ | 20151203 | no (excluded) |  | +5% | +7% | +14% | +36% | -29% | +93% | -91% | +315% | $176 | $8,305 | -96% |
| MSOS | 20200902 | yes | cannabis | +32% | +29% | -68% | +31% | -81% | +96% | -86% | +123% | $279 | $4,462 | -96% |
| ONLN | 20180716 | yes | internet_ecommerce | -5% | +9% | +95% | +63% | -9% | +77% | +42% | +197% | $2,849 | $5,946 | -72% |
| PBW | 20070103 | no (pre-2008) | clean_energy | +60% | +2% | -34% | -20% | -70% | -10% | -68% | +504% | $630 | $12,079 | -89% |
| QCLN | 20070214 | no (pre-2008) | clean_energy | +22% | -7% | -25% | -25% | -44% | -7% | +121% | +486% | $4,411 | $11,727 | -76% |
| ROBO | 20131022 | no (excluded) |  | -2% | +10% | +10% | +22% | +45% | +61% | +178% | +387% | $5,557 | $9,735 | -44% |
| SKYY | 20110706 | yes | cloud_data | -6% | +2% | +32% | +47% | +52% | +59% | +652% | +537% | $15,036 | $12,746 | -53% |
| SOCL | 20111115 | yes | internet_ecommerce | -20% | +8% | +28% | +63% | +53% | +74% | +172% | +577% | $5,450 | $13,543 | -69% |
| TAN | 20080415 | yes | clean_energy | -69% | -36% | -67% | -1% | -94% | +16% | -85% | +541% | $297 | $12,816 | -96% |
| UFO | 20190411 | yes | space_drones | -29% | -2% | +2% | +60% | -34% | +90% | +74% | +184% | $3,488 | $5,678 | -50% |
| URA | 20101105 | yes | resources_theme | -43% | +2% | -73% | +43% | -86% | +70% | -62% | +596% | $752 | $13,914 | -94% |
| WCLD | 20190906 | yes | cloud_data | +63% | +17% | +14% | +40% | +19% | +99% | +65% | +173% | $3,296 | $5,464 | -65% |
| YOLO | 20190418 | yes | cannabis | -66% | -1% | -58% | +61% | -83% | +87% | -89% | +182% | $221 | $5,643 | -95% |

## $2,000 over Jan 2020 - Nov 2026

| holding | $2,000 became | worst fall |
|---|---|---|
| BTC-USD | $16,618 | -77% |
| SOL staked (+5% a year, approximate) | $4,819 |  |
| SOL-USD | $3,693 | -96% |
| SPY | $5,012 | -34% |
| SPY over SOL's span | $3,739 |  |
| T-bills | $2,452 | +0% |
| T4 short rule (3% borrow) | $1,501 | -33% |
| memecoin rule, 20 trades at -5% | $717 |  |

## Expense ratios today (sample, see PLAN amendment 2)

| group | funds | mean | median |
|---|---|---|---|
| broad | 248 | 0.53% | 0.49% |
| specialized | 378 | 0.58% | 0.55% |
