# Tables (written by report.py from results.json and yields.csv)

## 1. The airdrop yield per year (% of the BNB held; sales net of costs)

| Year | Drops sold | Launchpool | HODLer | Megadrop | Total (sum) | Compounded | Eligible BNB (median, M) | BNB's own price change | BTC's |
|---|---|---|---|---|---|---|---|---|---|
| 2020 (from Sep) | 14 | +11.2% | +0.0% | +0.0% | **+11.2%** | +11.8% | 7.8 | +172% | +302% |
| 2021 | 20 | +7.2% | +0.0% | +0.0% | **+7.2%** | +7.5% | 7.5 | +1269% | +60% |
| 2022 | 5 | +1.6% | +0.0% | +0.0% | **+1.6%** | +1.6% | 6.9 | -52% | -64% |
| 2023 | 10 | +11.1% | +0.0% | +0.0% | **+11.1%** | +11.7% | 7.0 | +27% | +156% |
| 2024 | 28 | +21.0% | +3.4% | +1.3% | **+25.7%** | +29.1% | 18.2 | +125% | +121% |
| 2025 | 69 | +1.7% | +7.0% | +0.8% | **+9.4%** | +9.8% | 19.0 | +23% | -6% |
| 2026 (to Nov 29) | 8 | +0.1% | +0.2% | +0.0% | **+0.3%** | +0.3% | 17.8 | -36% | -32% |

## 2. The holds: $2,000 at the start

**full** (2020-09-01 to 2026-11-29, 75 months)

| Hold | Ends at | Yearly growth | Sharpe | Worst fall |
|---|---|---|---|---|
| BNB + airdrops (first hour) | $92,787 | +84.8% | 0.73 | -70% |
| BNB alone | $47,890 | +66.2% | 0.66 | -71% |
| BTC | $10,288 | +30.0% | 0.72 | -77% |
| SOL staked (5%/yr) | $40,769 | +62.0% | 0.84 | -96% |

BNB + airdrops minus BTC: growth +54.8% a year (P 0.1995; BTC as good in 12.2% of resampled histories), Sharpe +0.01 (P 0.5458; 42.4%). Minus BNB alone: +1.03% a month (P 0.0002).

**discovery** (2020-09-01 to 2023-11-30, 39 months)

| Hold | Ends at | Yearly growth | Sharpe | Worst fall |
|---|---|---|---|---|
| BNB + airdrops (first hour) | $25,377 | +118.5% | 0.80 | -70% |
| BNB alone | $19,636 | +101.9% | 0.76 | -71% |
| BTC | $6,467 | +43.5% | 0.85 | -77% |
| SOL staked (5%/yr) | $29,254 | +128.3% | 1.07 | -96% |

BNB + airdrops minus BTC: growth +75.0% a year (P 0.2778; BTC as good in 24.6% of resampled histories), Sharpe -0.05 (P 0.5162; 55.9%). Minus BNB alone: +0.81% a month (P 0.0060).

**holdout** (2023-12-01 to 2026-11-29, 36 months)

| Hold | Ends at | Yearly growth | Sharpe | Worst fall |
|---|---|---|---|---|
| BNB + airdrops (first hour) | $7,302 | +54.0% | 1.01 | -58% |
| BNB alone | $4,871 | +34.5% | 0.79 | -59% |
| BTC | $3,177 | +16.7% | 0.54 | -53% |
| SOL staked (5%/yr) | $2,783 | +11.6% | 0.52 | -75% |

BNB + airdrops minus BTC: growth +37.3% a year (P 0.1515; BTC as good in 8.5% of resampled histories), Sharpe +0.47 (P 0.1012; 8.3%). Minus BNB alone: +1.27% a month (P 0.0069).

**hodler_era** (2024-07-01 to 2026-11-29, 29 months)

| Hold | Ends at | Yearly growth | Sharpe | Worst fall |
|---|---|---|---|---|
| BNB + airdrops (first hour) | $2,249 | +5.0% | 0.33 | -58% |
| BNB alone | $1,904 | -2.0% | 0.16 | -59% |
| BTC | $1,909 | -1.9% | 0.18 | -53% |
| SOL staked (5%/yr) | $1,094 | -22.1% | -0.04 | -75% |

BNB + airdrops minus BTC: growth +6.9% a year (P 0.3357; BTC as good in 38.7% of resampled histories), Sharpe +0.15 (P 0.3919; 35.8%). Minus BNB alone: +0.60% a month (P 0.0041).

## 3. The verdicts (holdout; bar P < 0.010)

| Variant | Gap in yearly growth | P | Gap in Sharpe | P | Uncentred (benchmark as good) | Passes? |
|---|---|---|---|---|---|---|
| V1 BNB + airdrops vs BTC | +37.3% | 0.1515 | +0.47 | 0.1012 | 8.5% / 8.3% | no |
| V3 sold at the day-1 close, vs BTC | +36.7% | 0.1540 | +0.46 | 0.1075 | 9.0% / 8.8% | no |
| V4 trailing-yield switch vs BTC | +40.3% | 0.1338 | +0.51 | 0.0729 | 5.5% / 5.4% | no |
| V5 HODLer era (Jul 2024 -) vs BTC | +6.9% | 0.3357 | +0.15 | 0.3919 | 38.7% / 35.8% | no |
| V2 BNB + airdrops vs BNB alone | +1.27% a month | 0.0069 | | | 0.0% | yes |

V4: X = 2.5% (fit on Jan 2021 - Nov 2023); 25 of 36 holdout months in BNB; $2,000 -> $7,738; random timing P 0.1049 (median random growth +39.4%).

V4 fit (discovery, Jan 2021 - Nov 2023):

| X (% a year) | Sharpe | Yearly growth | Months in BNB |
|---|---|---|---|
| 0 | 0.75 | +95.3% | 35 |
| 2.5 | 0.77 | +102.8% | 24 |
| 5 | 0.70 | +74.8% | 16 |
| 7.5 | 0.73 | +87.2% | 10 |
| 10 | 0.75 | +97.6% | 8 |
| 15 | 0.48 | +11.2% | 1 |
| 20 | 0.48 | +11.2% | 1 |
| 30 | 0.46 | +9.5% | 0 |
| 40 | 0.46 | +9.5% | 0 |
| 60 | 0.46 | +9.5% | 0 |

## 4. When to sell: first hour vs day-1 close vs a random minute of day 1 (holdout, summed yield)

First hour: +40.8%; day-1 close: +39.7%; random minute: median +40.3% (10th-90th: +39.6% to +41.1%). Share of 1000 random draws at least as good as the first hour: 19.8%; as the day-1 close: 85.0%.

## 5. Sensitivities (holdout, BNB + airdrops; reported, not tested)

| Case | Yearly growth | $2,000 becomes |
|---|---|---|
| Main | +54.0% | $7,302 |
| stress_slippage_x2 | +53.9% | $7,287 |
| hodler_bnb_plus25 | +52.9% | $7,150 |
| hodler_bnb_minus25 | +55.8% | $7,562 |
| megadrop_x2 | +55.1% | $7,457 |
| no_launchpool_split | +54.1% | $7,317 |
| without_4_memecoins | +53.2% | $7,189 |
| practical_2000_dust (43 of 126 sales under $5) | +54.0% | $7,301 |

## 6. The biggest and smallest drops (% of BNB's price, net, first-hour rule)

| Drop | Program | First sale | $ per BNB held | % of BNB | % if sold at day-1 close |
|---|---|---|---|---|---|
| BEL (first) | launchpool | 2020-09-15 | $1.39 | 5.195% | 4.799% |
| ACE (first) | launchpool | 2023-12-18 | $7.63 | 3.157% | 3.324% |
| ALT (first) | launchpool | 2024-01-25 | $8.09 | 2.769% | 2.861% |
| PIXEL (first) | launchpool | 2024-02-19 | $8.75 | 2.488% | 2.772% |
| XVS (first) | launchpool | 2020-10-06 | $0.66 | 2.270% | 1.732% |
| NFP (first) | launchpool | 2023-12-27 | $7.15 | 2.206% | 1.867% |
| SAGA (first) | launchpool | 2024-04-09 | $11.26 | 1.940% | 2.069% |
| PORTAL (first) | launchpool | 2024-02-29 | $6.19 | 1.549% | 1.398% |
| ENA (first) | launchpool | 2024-04-02 | $8.36 | 1.516% | 2.178% |
| MEME (first) | launchpool | 2023-11-03 | $3.30 | 1.370% | 1.402% |
| MITO (first) | hodler | 2025-08-29 | $0.19 | 0.022% | 0.019% |
| DOLO (first) | hodler | 2025-08-27 | $0.19 | 0.022% | 0.022% |
| LAYER (later) | hodler | 2025-08-19 | $0.17 | 0.021% | 0.021% |
| SHELL (later) | hodler | 2025-08-28 | $0.18 | 0.021% | 0.021% |
| MMT (first) | hodler | 2025-11-04 | $0.18 | 0.019% | 0.050% |
| ENSO (first) | hodler | 2025-10-14 | $0.23 | 0.019% | 0.021% |
| LAYER (later) | hodler | 2025-09-20 | $0.17 | 0.016% | 0.016% |
| CHIP (first) | hodler | 2026-04-29 | $0.09 | 0.014% | 0.014% |
| TURTLE (first) | hodler | 2025-10-22 | $0.12 | 0.011% | 0.008% |
| OPG (first) | hodler | 2026-07-01 | $0.04 | 0.008% | 0.008% |

## 7. By program (all years)

| Program | Drops | Median % of BNB per drop | Sum |
|---|---|---|---|
| launchpool | 72 | 0.467% | 53.9% |
| hodler | 70 | 0.066% | 10.6% |
| megadrop | 4 | 0.636% | 2.1% |
