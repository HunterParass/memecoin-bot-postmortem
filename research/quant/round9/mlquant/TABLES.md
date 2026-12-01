# Tables: walk-forward machine-learning study (round 9, mlquant)

All returns are after the stated costs and funding unless marked gross. Development = out-of-sample walk-forward months 2021-01 to 2024-07 (reported, nothing chosen from them); scored = 2024-08-01 to 2026-11-30, run once. The bar uses doubled costs.

## 1. Out-of-sample forecast quality by year

### Development (2021-01 to 2024-07)

Time-series models (up/down of the next period, pooled over the members; BTC alone):

| Model | Year | Rows | AUC | Accuracy | Share up | Share forecast up | BTC AUC | BTC accuracy |
|---|---|---|---|---|---|---|---|---|
| T1 | 2021 | 7300 | 0.551 | 0.533 | 0.518 | 0.553 | 0.555 | 0.537 |
| T1 | 2022 | 7009 | 0.513 | 0.522 | 0.470 | 0.446 | 0.514 | 0.529 |
| T1 | 2023 | 7300 | 0.518 | 0.504 | 0.506 | 0.405 | 0.502 | 0.496 |
| T1 | 2024 | 4260 | 0.532 | 0.506 | 0.476 | 0.438 | 0.516 | 0.493 |
| T1 | all | 25869 | 0.530 | 0.517 | 0.495 | 0.463 | 0.526 | 0.516 |
| T5 | 2021 | 7300 | 0.538 | 0.531 | 0.518 | 0.581 | 0.520 | 0.523 |
| T5 | 2022 | 7009 | 0.549 | 0.522 | 0.470 | 0.581 | 0.524 | 0.482 |
| T5 | 2023 | 7300 | 0.543 | 0.524 | 0.506 | 0.340 | 0.521 | 0.518 |
| T5 | 2024 | 4260 | 0.560 | 0.537 | 0.476 | 0.324 | 0.568 | 0.559 |
| T5 | all | 25869 | 0.544 | 0.528 | 0.495 | 0.471 | 0.526 | 0.516 |
| TS4 | 2021 | 43800 | 0.560 | 0.544 | 0.508 | 0.481 | 0.566 | 0.551 |
| TS4 | 2022 | 42096 | 0.551 | 0.536 | 0.491 | 0.463 | 0.549 | 0.528 |
| TS4 | 2023 | 43800 | 0.558 | 0.545 | 0.501 | 0.435 | 0.557 | 0.533 |
| TS4 | 2024 | 25560 | 0.545 | 0.526 | 0.493 | 0.469 | 0.546 | 0.529 |
| TS4 | all | 155256 | 0.555 | 0.539 | 0.499 | 0.461 | 0.556 | 0.536 |

Cross-sectional models (Spearman correlation of forecast and next return across the members, per decision time):

| Model | Year | Decisions | Mean IC | t-stat | Share of IC > 0 |
|---|---|---|---|---|---|
| T2 | 2021 | 365 | 0.1390 | 9.12 | 0.699 |
| T2 | 2022 | 365 | 0.1461 | 9.07 | 0.707 |
| T2 | 2023 | 365 | 0.1036 | 6.10 | 0.600 |
| T2 | 2024 | 213 | 0.1289 | 6.47 | 0.681 |
| T2 | all | 1308 | 0.1294 | 15.32 | 0.670 |
| T3 | 2021 | 2190 | 0.1061 | 16.72 | 0.633 |
| T3 | 2022 | 2190 | 0.0921 | 14.05 | 0.626 |
| T3 | 2023 | 2190 | 0.0585 | 8.64 | 0.573 |
| T3 | 2024 | 1278 | 0.0786 | 8.84 | 0.588 |
| T3 | all | 7848 | 0.0844 | 24.18 | 0.607 |
| T4 | 2021 | 365 | 0.1430 | 9.09 | 0.677 |
| T4 | 2022 | 365 | 0.1522 | 9.09 | 0.674 |
| T4 | 2023 | 365 | 0.0831 | 4.96 | 0.584 |
| T4 | 2024 | 213 | 0.1096 | 5.27 | 0.671 |
| T4 | all | 1308 | 0.1234 | 14.26 | 0.649 |

### Scored (2024-08 to 2026-11)

Time-series models (up/down of the next period, pooled over the members; BTC alone):

| Model | Year | Rows | AUC | Accuracy | Share up | Share forecast up | BTC AUC | BTC accuracy |
|---|---|---|---|---|---|---|---|---|
| T1 | 2024 | 3060 | 0.508 | 0.505 | 0.491 | 0.380 | 0.476 | 0.477 |
| T1 | 2025 | 7289 | 0.505 | 0.516 | 0.479 | 0.326 | 0.506 | 0.501 |
| T1 | 2026 | 6680 | 0.498 | 0.503 | 0.468 | 0.406 | 0.470 | 0.464 |
| T1 | all | 17029 | 0.503 | 0.509 | 0.477 | 0.367 | 0.486 | 0.482 |
| T5 | 2024 | 3060 | 0.534 | 0.521 | 0.491 | 0.367 | 0.502 | 0.484 |
| T5 | 2025 | 7289 | 0.530 | 0.532 | 0.479 | 0.286 | 0.534 | 0.507 |
| T5 | 2026 | 6680 | 0.529 | 0.524 | 0.468 | 0.471 | 0.497 | 0.503 |
| T5 | all | 17029 | 0.527 | 0.527 | 0.477 | 0.373 | 0.513 | 0.501 |
| TS4 | 2024 | 18360 | 0.561 | 0.543 | 0.502 | 0.414 | 0.575 | 0.549 |
| TS4 | 2025 | 43737 | 0.529 | 0.524 | 0.489 | 0.400 | 0.536 | 0.525 |
| TS4 | 2026 | 40080 | 0.511 | 0.517 | 0.481 | 0.396 | 0.501 | 0.503 |
| TS4 | all | 102177 | 0.529 | 0.525 | 0.488 | 0.401 | 0.531 | 0.521 |

Cross-sectional models (Spearman correlation of forecast and next return across the members, per decision time):

| Model | Year | Decisions | Mean IC | t-stat | Share of IC > 0 |
|---|---|---|---|---|---|
| T2 | 2024 | 153 | 0.1165 | 4.39 | 0.634 |
| T2 | 2025 | 365 | 0.1116 | 5.97 | 0.625 |
| T2 | 2026 | 334 | 0.0892 | 5.11 | 0.650 |
| T2 | all | 852 | 0.1037 | 8.98 | 0.636 |
| T3 | 2024 | 918 | 0.0783 | 7.08 | 0.595 |
| T3 | 2025 | 2190 | 0.0724 | 10.01 | 0.577 |
| T3 | 2026 | 2004 | 0.0613 | 9.43 | 0.585 |
| T3 | all | 5112 | 0.0691 | 15.44 | 0.583 |
| T4 | 2024 | 153 | 0.0832 | 2.91 | 0.595 |
| T4 | 2025 | 365 | 0.1021 | 5.11 | 0.600 |
| T4 | 2026 | 334 | 0.0598 | 3.46 | 0.575 |
| T4 | all | 852 | 0.0821 | 6.80 | 0.589 |

## 2. Feature importances (LightGBM gain, normalised; averaged over the monthly refits)

### Development (2021-01 to 2024-07)

**T1 BTC long/flat, daily, LightGBM**: 43 refits; median Spearman correlation of consecutive refits' importances 0.97; first vs last refit 0.65.

| Feature | Average share of gain | Share of refits in the top 10 |
|---|---|---|
| btc_oi_chg_1d | 12.8% | 100% |
| mkt_r_1d | 9.6% | 100% |
| btc_r_1d | 8.0% | 100% |
| btc_vol_7d | 7.4% | 100% |
| btc_top_pos | 6.8% | 93% |
| btc_r_7d | 6.5% | 100% |
| btc_taker_1d | 6.2% | 95% |
| mkt_r_7d | 5.9% | 93% |
| btc_r_30d | 5.7% | 91% |
| dow | 5.2% | 77% |
| btc_fund_1d | 3.9% | 37% |
| mkt_breadth_7d | 3.8% | 5% |
| r_4h | 2.2% | 5% |
| r_12h | 2.1% | 5% |
| r_1d | 1.4% | 0% |

| Family | Share of gain |
|---|---|
| BTC context | 57.3% |
| market and cross-section ranks | 20.1% |
| past returns | 7.6% |
| calendar | 5.2% |
| volatility and range | 4.6% |
| volume | 1.2% |
| funding | 1.1% |
| open interest | 1.0% |
| long/short ratios | 0.7% |
| taker flow (candles) | 0.7% |
| taker ratio (metrics) | 0.5% |

**T2 cross-section long/short, daily, LightGBM**: 43 refits; median Spearman correlation of consecutive refits' importances 0.97; first vs last refit 0.69.

| Feature | Average share of gain | Share of refits in the top 10 |
|---|---|---|
| xr_vol_30d | 7.6% | 100% |
| log_vlm_30d | 4.2% | 100% |
| r_12h | 4.0% | 100% |
| xr_r_1d | 3.8% | 91% |
| r_4h | 3.7% | 81% |
| xr_fund_1d | 3.4% | 81% |
| mkt_r_1d | 3.1% | 77% |
| vol_30d | 3.1% | 79% |
| vol_7d | 3.0% | 72% |
| btc_r_1d | 2.8% | 42% |
| xr_r_7d | 2.6% | 26% |
| btc_oi_chg_1d | 2.6% | 19% |
| taker_1d | 2.6% | 19% |
| r_1d | 2.5% | 26% |
| r_14d | 2.5% | 28% |

| Family | Share of gain |
|---|---|
| market and cross-section ranks | 27.1% |
| past returns | 19.3% |
| volatility and range | 16.3% |
| BTC context | 12.2% |
| volume | 8.4% |
| taker flow (candles) | 6.1% |
| funding | 3.7% |
| open interest | 2.9% |
| long/short ratios | 2.3% |
| taker ratio (metrics) | 1.0% |
| calendar | 0.7% |

**T3 cross-section long/short, 4-hourly, LightGBM**: 43 refits; median Spearman correlation of consecutive refits' importances 0.98; first vs last refit 0.53.

| Feature | Average share of gain | Share of refits in the top 10 |
|---|---|---|
| xr_r_1d | 10.3% | 100% |
| xr_vol_30d | 9.3% | 100% |
| r_4h | 6.9% | 100% |
| log_vlm_30d | 4.1% | 100% |
| r_12h | 4.0% | 93% |
| btc_r_1d | 3.8% | 100% |
| mkt_r_1d | 3.5% | 100% |
| r_1d | 3.1% | 74% |
| xr_fund_1d | 3.0% | 77% |
| dist_hi_30d | 2.7% | 47% |
| vol_7d | 2.6% | 28% |
| hour | 2.4% | 53% |
| r_7d | 2.4% | 16% |
| dist_lo_30d | 1.9% | 0% |
| r_14d | 1.9% | 7% |

| Family | Share of gain |
|---|---|
| market and cross-section ranks | 32.8% |
| past returns | 21.3% |
| volatility and range | 12.8% |
| BTC context | 10.8% |
| volume | 6.8% |
| taker flow (candles) | 4.2% |
| funding | 3.3% |
| calendar | 3.0% |
| open interest | 2.5% |
| long/short ratios | 1.9% |
| taker ratio (metrics) | 0.6% |

### Scored (2024-08 to 2026-11)

**T1 BTC long/flat, daily, LightGBM**: 28 refits; median Spearman correlation of consecutive refits' importances 0.97; first vs last refit 0.92.

| Feature | Average share of gain | Share of refits in the top 10 |
|---|---|---|
| btc_oi_chg_1d | 12.1% | 100% |
| mkt_r_1d | 8.5% | 100% |
| btc_top_pos | 8.1% | 100% |
| btc_vol_7d | 7.3% | 100% |
| mkt_r_7d | 7.2% | 100% |
| btc_r_1d | 7.2% | 100% |
| btc_r_30d | 6.5% | 100% |
| btc_r_7d | 6.5% | 100% |
| btc_taker_1d | 5.3% | 96% |
| btc_fund_1d | 5.1% | 96% |
| dow | 4.4% | 4% |
| mkt_breadth_7d | 4.2% | 4% |
| r_12h | 2.9% | 0% |
| dist_lo_30d | 1.6% | 0% |
| r_4h | 1.6% | 0% |

| Family | Share of gain |
|---|---|
| BTC context | 58.2% |
| market and cross-section ranks | 20.5% |
| past returns | 6.8% |
| calendar | 4.4% |
| volatility and range | 4.1% |
| long/short ratios | 1.9% |
| open interest | 1.5% |
| volume | 1.0% |
| taker ratio (metrics) | 0.7% |
| funding | 0.6% |
| taker flow (candles) | 0.4% |

**T2 cross-section long/short, daily, LightGBM**: 28 refits; median Spearman correlation of consecutive refits' importances 0.95; first vs last refit 0.75.

| Feature | Average share of gain | Share of refits in the top 10 |
|---|---|---|
| xr_vol_30d | 9.6% | 100% |
| log_vlm_30d | 4.3% | 100% |
| xr_r_1d | 3.9% | 100% |
| r_12h | 3.6% | 100% |
| r_4h | 3.3% | 100% |
| vol_30d | 3.3% | 100% |
| vol_7d | 2.9% | 96% |
| xr_fund_1d | 2.8% | 96% |
| r_3d | 2.6% | 68% |
| mkt_r_1d | 2.6% | 50% |
| r_14d | 2.5% | 64% |
| btc_r_1d | 2.3% | 25% |
| glob_ratio_chg_1d | 2.0% | 0% |
| r_30d | 1.9% | 0% |
| xr_vlm_ratio_1d | 1.8% | 0% |

| Family | Share of gain |
|---|---|
| market and cross-section ranks | 27.5% |
| past returns | 17.3% |
| volatility and range | 14.1% |
| BTC context | 10.2% |
| volume | 7.3% |
| long/short ratios | 7.2% |
| open interest | 5.7% |
| taker flow (candles) | 4.0% |
| funding | 3.8% |
| taker ratio (metrics) | 2.4% |
| calendar | 0.6% |

**T3 cross-section long/short, 4-hourly, LightGBM**: 28 refits; median Spearman correlation of consecutive refits' importances 0.98; first vs last refit 0.91.

| Feature | Average share of gain | Share of refits in the top 10 |
|---|---|---|
| xr_vol_30d | 12.1% | 100% |
| xr_r_1d | 8.7% | 100% |
| r_4h | 7.8% | 100% |
| log_vlm_30d | 4.2% | 100% |
| r_12h | 3.6% | 100% |
| btc_r_1d | 3.6% | 100% |
| mkt_r_1d | 3.5% | 100% |
| hour | 3.2% | 96% |
| dist_hi_30d | 2.8% | 96% |
| vol_30d | 2.5% | 54% |
| r_1d | 2.4% | 54% |
| xr_fund_1d | 2.1% | 0% |
| xr_vlm_ratio_1d | 2.0% | 0% |
| vol_7d | 1.9% | 0% |
| r_3d | 1.9% | 0% |

| Family | Share of gain |
|---|---|
| market and cross-section ranks | 32.8% |
| past returns | 20.2% |
| volatility and range | 11.1% |
| BTC context | 8.9% |
| volume | 6.3% |
| long/short ratios | 5.4% |
| open interest | 4.8% |
| calendar | 3.6% |
| funding | 2.9% |
| taker flow (candles) | 2.6% |
| taker ratio (metrics) | 1.3% |

## 3. Trading rules

CAGR = yearly growth; Sharpe on daily returns (365 days); turnover = traded notional as a multiple of the account per year; costs and funding per year as a share of the account.

### Development (2021-01 to 2024-07)

| Test | Rule | Costs | CAGR | $2,000 becomes | Sharpe | Worst drop | Time in market | Turnover/yr | Costs/yr | Funding/yr | vs holding BTC: P | uncentred |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| T1 | model | gross | -2.9% | $1,797 | -0.06 | -64% | +50% | 154 | +0.0% | +6.4% | 0.8643 | 0.867 |
| T1 | model | base | -16.8% | $1,036 | -0.39 | -73% | +50% | 154 | +15.4% | +6.4% | 0.9584 | 0.961 |
| T1 | model | double | -28.7% | $596 | -0.72 | -82% | +50% | 154 | +30.7% | +6.4% | 0.9918 | 0.994 |
| T1 | momentum | gross | +33.7% | $5,670 | 0.69 | -47% | +53% | 29 | +0.0% | +11.2% | 0.3788 | 0.395 |
| T1 | momentum | base | +29.9% | $5,103 | 0.62 | -49% | +53% | 29 | +2.9% | +11.2% | 0.4287 | 0.444 |
| T1 | momentum | double | +26.1% | $4,592 | 0.55 | -51% | +53% | 29 | +5.9% | +11.2% | 0.4780 | 0.496 |
| T2 | model | gross | +127.3% | $37,931 | 2.36 | -35% | +100% | 357 | +0.0% | +2.7% | 0.0705 | 0.074 |
| T2 | model | base | +32.6% | $5,503 | 0.81 | -43% | +100% | 357 | +54.0% | +2.7% | 0.4402 | 0.443 |
| T2 | model | double | -22.8% | $793 | -0.74 | -81% | +100% | 357 | +108.0% | +2.7% | 0.8822 | 0.886 |
| T2 | momentum | gross | +14.0% | $3,196 | 0.34 | -32% | +100% | 142 | +0.0% | -2.7% | 0.5871 | 0.600 |
| T2 | momentum | base | -8.3% | $1,463 | -0.22 | -52% | +100% | 142 | +21.8% | -2.7% | 0.7726 | 0.787 |
| T2 | momentum | double | -26.3% | $669 | -0.78 | -74% | +100% | 142 | +43.6% | -2.7% | 0.9022 | 0.903 |
| T3 | model | gross | +140.4% | $46,380 | 2.21 | -52% | +100% | 1710 | +0.0% | +0.7% | 0.0674 | 0.068 |
| T3 | model | base | -82.4% | $4 | -4.47 | -100% | +100% | 1711 | +261.4% | +0.7% | 1.0000 | 1.000 |
| T3 | model | double | -98.7% | $0 | -11.27 | -100% | +100% | 1712 | +523.1% | +0.7% | 1.0000 | 1.000 |
| T3 | momentum | gross | +13.5% | $3,148 | 0.30 | -49% | +100% | 348 | +0.0% | -2.4% | 0.5719 | 0.600 |
| T3 | momentum | base | -33.3% | $468 | -0.95 | -81% | +100% | 348 | +53.2% | -2.4% | 0.9237 | 0.916 |
| T3 | momentum | double | -60.8% | $70 | -2.19 | -97% | +100% | 348 | +106.3% | -2.4% | 0.9972 | 0.992 |
| T4 | model | gross | +88.5% | $19,401 | 1.76 | -36% | +100% | 312 | +0.0% | +0.3% | 0.1730 | 0.171 |
| T4 | model | base | +16.8% | $3,487 | 0.43 | -50% | +100% | 312 | +47.9% | +0.3% | 0.5589 | 0.568 |
| T4 | model | double | -27.8% | $623 | -0.90 | -82% | +100% | 312 | +95.9% | +0.3% | 0.8997 | 0.897 |
| T4 | momentum | gross | +14.0% | $3,196 | 0.34 | -32% | +100% | 142 | +0.0% | -2.7% | 0.5871 | 0.600 |
| T4 | momentum | base | -8.3% | $1,463 | -0.22 | -52% | +100% | 142 | +21.8% | -2.7% | 0.7726 | 0.787 |
| T4 | momentum | double | -26.3% | $669 | -0.78 | -74% | +100% | 142 | +43.6% | -2.7% | 0.9022 | 0.903 |
| T5 | model | gross | +7.3% | $2,573 | 0.14 | -78% | +58% | 129 | +0.0% | +7.4% | 0.7920 | 0.790 |
| T5 | model | base | -5.7% | $1,620 | -0.11 | -81% | +58% | 129 | +12.9% | +7.4% | 0.9294 | 0.934 |
| T5 | model | double | -17.1% | $1,020 | -0.36 | -83% | +58% | 129 | +25.8% | +7.4% | 0.9826 | 0.987 |
| T5 | momentum | gross | +33.7% | $5,670 | 0.69 | -47% | +53% | 29 | +0.0% | +11.2% | 0.3788 | 0.395 |
| T5 | momentum | base | +29.9% | $5,103 | 0.62 | -49% | +53% | 29 | +2.9% | +11.2% | 0.4287 | 0.444 |
| T5 | momentum | double | +26.1% | $4,592 | 0.55 | -51% | +53% | 29 | +5.9% | +11.2% | 0.4780 | 0.496 |
| TS4 | model | gross | +69.0% | $13,102 | 1.11 | -48% | +50% | 738 | +0.0% | +6.7% | 0.0718 | 0.076 |
| TS4 | model | base | -19.2% | $930 | -0.46 | -80% | +50% | 738 | +73.8% | +6.7% | 0.9838 | 0.984 |
| TS4 | model | double | -61.5% | $66 | -2.05 | -98% | +50% | 738 | +147.7% | +6.7% | 1.0000 | 1.000 |
| TS4 | momentum | gross | +46.6% | $7,869 | 0.90 | -30% | +53% | 61 | +0.0% | +11.2% | 0.2365 | 0.249 |
| TS4 | momentum | base | +37.8% | $6,318 | 0.75 | -35% | +53% | 61 | +6.1% | +11.2% | 0.3231 | 0.349 |
| TS4 | momentum | double | +29.6% | $5,070 | 0.61 | -39% | +53% | 61 | +12.3% | +11.2% | 0.4275 | 0.454 |

Holding (spot, no costs) over the same days: BTC +25.2% a year, $2,000 becomes $4,469, worst drop -77%; ETH +51.1% a year, $2,000 becomes $8,780, worst drop -79%; SOL +274.9% a year, $2,000 becomes $227,838, worst drop -96%

By calendar year (doubled costs; the model's rule, then momentum):

| Test | Rule | 2021 | 2022 | 2023 | 2024 |
|---|---|---|---|---|---|
| T1 | model | +22.1% | -66.3% | +1.6% | -28.6% |
| T1 | momentum | +43.9% | -44.0% | +143.8% | +16.8% |
| T2 | model | +62.4% | -33.6% | -55.0% | -18.3% |
| T2 | momentum | -24.1% | -36.9% | +14.3% | -38.8% |
| T3 | model | -97.1% | -99.1% | -99.4% | -89.8% |
| T3 | momentum | -67.9% | -62.8% | -20.3% | -63.4% |
| T4 | model | +10.6% | +2.5% | -64.1% | -23.4% |
| T4 | momentum | -24.1% | -36.9% | +14.3% | -38.8% |
| T5 | model | +12.2% | -76.8% | +41.3% | +38.3% |
| T5 | momentum | +43.9% | -44.0% | +143.8% | +16.8% |

Model minus momentum at doubled costs (block bootstrap, descriptive):

| Test | Mean daily log difference | P | uncentred |
|---|---|---|---|
| T1 | -0.00156 | 0.9916 | 0.992 |
| T2 | +0.00013 | 0.4577 | 0.428 |
| T3 | -0.00938 | 1.0000 | 1.000 |
| T4 | -0.00005 | 0.5436 | 0.512 |
| T5 | -0.00115 | 0.9683 | 0.966 |

Descriptive extras (no verdict):

| From | Extra | Costs | CAGR | $2,000 becomes | Sharpe | Worst drop | Turnover/yr |
|---|---|---|---|---|---|---|---|
| T1 | ETHUSDT long/flat | gross | +21.5% | $4,015 | 0.31 | -77% | 151 |
| T1 | ETHUSDT long/flat | base | +4.4% | $2,335 | 0.07 | -85% | 151 |
| T1 | ETHUSDT long/flat | double | -10.3% | $1,357 | -0.17 | -90% | 151 |
| T1 | SOLUSDT long/flat | gross | +10.8% | $2,885 | 0.12 | -94% | 136 |
| T1 | SOLUSDT long/flat | base | -6.3% | $1,587 | -0.08 | -95% | 136 |
| T1 | SOLUSDT long/flat | double | -20.7% | $872 | -0.28 | -96% | 136 |
| T1 | BTC long/short | gross | -27.5% | $633 | -0.51 | -87% | 310 |
| T1 | BTC long/short | base | -46.8% | $208 | -0.99 | -94% | 310 |
| T1 | BTC long/short | double | -61.0% | $68 | -1.48 | -98% | 310 |
| T2 | long-only top quintile | gross | +109.4% | $28,276 | 0.85 | -82% | 329 |
| T2 | long-only top quintile | base | +29.6% | $5,065 | 0.30 | -88% | 329 |
| T2 | long-only top quintile | double | -19.9% | $902 | -0.25 | -95% | 330 |
| T2 | equal-weight members (long) | gross | -9.5% | $1,400 | -0.11 | -90% | 15 |
| T2 | equal-weight members (long) | base | -11.6% | $1,284 | -0.14 | -91% | 15 |
| T2 | equal-weight members (long) | double | -13.8% | $1,177 | -0.17 | -91% | 15 |
| T3 | long-only top quintile | gross | +112.9% | $29,986 | 0.79 | -90% | 1625 |
| T3 | long-only top quintile | base | -81.2% | $5 | -1.74 | -100% | 1626 |
| T3 | long-only top quintile | double | -98.4% | $0 | -4.23 | -100% | 1627 |
| T3 | equal-weight members (long) | gross | -13.2% | $1,203 | -0.16 | -91% | 27 |
| T3 | equal-weight members (long) | base | -16.8% | $1,034 | -0.20 | -92% | 27 |
| T3 | equal-weight members (long) | double | -20.3% | $888 | -0.25 | -93% | 27 |
| T4 | long-only top quintile | gross | +69.7% | $13,301 | 0.70 | -70% | 288 |
| T4 | long-only top quintile | base | +11.1% | $2,914 | 0.14 | -85% | 288 |
| T4 | long-only top quintile | double | -27.4% | $636 | -0.42 | -95% | 288 |
| T4 | equal-weight members (long) | gross | -9.5% | $1,400 | -0.11 | -90% | 15 |
| T4 | equal-weight members (long) | base | -11.6% | $1,284 | -0.14 | -91% | 15 |
| T4 | equal-weight members (long) | double | -13.8% | $1,177 | -0.17 | -91% | 15 |
| T5 | ETHUSDT long/flat | gross | +18.5% | $3,675 | 0.26 | -77% | 132 |
| T5 | ETHUSDT long/flat | base | +3.9% | $2,291 | 0.06 | -79% | 132 |
| T5 | ETHUSDT long/flat | double | -9.0% | $1,426 | -0.14 | -83% | 132 |
| T5 | SOLUSDT long/flat | gross | +14.0% | $3,194 | 0.16 | -81% | 132 |
| T5 | SOLUSDT long/flat | base | -3.3% | $1,772 | -0.04 | -86% | 132 |
| T5 | SOLUSDT long/flat | double | -18.0% | $982 | -0.24 | -90% | 132 |
| T5 | BTC long/short | gross | -7.3% | $1,522 | -0.12 | -83% | 259 |
| T5 | BTC long/short | base | -28.6% | $599 | -0.53 | -90% | 260 |
| T5 | BTC long/short | double | -45.0% | $235 | -0.94 | -94% | 260 |

Penalties chosen inside the training windows (linear models):

- T4: 2021-01 1000.0, 2021-02 1000.0, 2021-03 1000.0, 2021-04 1000.0, 2021-05 1000.0, 2021-06 1000.0, 2021-07 1000.0, 2021-08 1000.0, 2021-09 1000.0, 2021-10 1000.0, 2021-11 1000.0, 2021-12 1000.0, 2022-01 1000.0, 2022-02 1000.0, 2022-03 1000.0, 2022-04 1000.0, 2022-05 1000.0, 2022-06 1000.0, 2022-07 1000.0, 2022-08 1000.0, 2022-09 1000.0, 2022-10 1.0, 2022-11 1000.0, 2022-12 1000.0, 2023-01 1000.0, 2023-02 1.0, 2023-03 1000.0, 2023-04 100.0, 2023-05 1000.0, 2023-06 1.0, 2023-07 1000.0, 2023-08 10.0, 2023-09 1000.0, 2023-10 1000.0, 2023-11 1000.0, 2023-12 1000.0, 2024-01 1000.0, 2024-02 1000.0, 2024-03 100.0, 2024-04 100.0, 2024-05 1000.0, 2024-06 1000.0, 2024-07 1000.0
- T5: 2021-01 0.001, 2021-02 0.001, 2021-03 0.01, 2021-04 0.001, 2021-05 0.001, 2021-06 0.001, 2021-07 0.001, 2021-08 0.001, 2021-09 0.001, 2021-10 0.001, 2021-11 0.001, 2021-12 0.001, 2022-01 0.001, 2022-02 0.001, 2022-03 0.001, 2022-04 0.001, 2022-05 0.001, 2022-06 0.001, 2022-07 0.001, 2022-08 0.001, 2022-09 0.001, 2022-10 0.001, 2022-11 0.001, 2022-12 0.001, 2023-01 0.001, 2023-02 0.001, 2023-03 0.01, 2023-04 0.001, 2023-05 0.001, 2023-06 0.001, 2023-07 0.001, 2023-08 0.001, 2023-09 0.001, 2023-10 0.001, 2023-11 0.001, 2023-12 0.001, 2024-01 0.001, 2024-02 0.001, 2024-03 0.001, 2024-04 0.001, 2024-05 0.001, 2024-06 0.001, 2024-07 0.001

### Scored (2024-08 to 2026-11)

| Test | Rule | Costs | CAGR | $2,000 becomes | Sharpe | Worst drop | Time in market | Turnover/yr | Costs/yr | Funding/yr | vs holding BTC: P | uncentred |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| T1 | model | gross | -6.4% | $1,715 | -0.21 | -54% | +44% | 141 | +0.0% | +1.7% | 0.5564 | 0.551 |
| T1 | model | base | -18.7% | $1,232 | -0.65 | -60% | +44% | 141 | +14.1% | +1.7% | 0.7747 | 0.772 |
| T1 | model | double | -29.5% | $885 | -1.10 | -65% | +44% | 142 | +28.3% | +1.7% | 0.9128 | 0.913 |
| T1 | momentum | gross | +0.6% | $2,029 | 0.02 | -32% | +54% | 37 | +0.0% | +3.3% | 0.4237 | 0.435 |
| T1 | momentum | base | -3.0% | $1,861 | -0.11 | -36% | +54% | 37 | +3.7% | +3.3% | 0.4906 | 0.497 |
| T1 | momentum | double | -6.6% | $1,707 | -0.23 | -40% | +54% | 37 | +7.4% | +3.3% | 0.5532 | 0.561 |
| T2 | model | gross | +24.4% | $3,327 | 0.35 | -72% | +100% | 308 | +0.0% | +25.2% | 0.3547 | 0.315 |
| T2 | model | base | -23.2% | $1,081 | -0.42 | -83% | +100% | 308 | +48.1% | +25.2% | 0.6737 | 0.631 |
| T2 | model | double | -52.6% | $350 | -1.18 | -91% | +100% | 308 | +96.2% | +25.2% | 0.8958 | 0.896 |
| T2 | momentum | gross | +78.6% | $7,748 | 0.89 | -45% | +100% | 139 | +0.0% | -15.5% | 0.0685 | 0.066 |
| T2 | momentum | base | +42.3% | $4,558 | 0.54 | -50% | +100% | 139 | +22.8% | -15.5% | 0.1723 | 0.174 |
| T2 | momentum | double | +13.3% | $2,679 | 0.19 | -55% | +100% | 139 | +45.5% | -15.5% | 0.3484 | 0.352 |
| T3 | model | gross | +36.2% | $4,112 | 0.58 | -78% | +100% | 1614 | +0.0% | +20.8% | 0.2648 | 0.253 |
| T3 | model | base | -89.5% | $10 | -4.26 | -99% | +100% | 1615 | +255.7% | +20.8% | 1.0000 | 1.000 |
| T3 | model | double | -99.2% | $0 | -9.15 | -100% | +100% | 1616 | +511.9% | +20.8% | 1.0000 | 1.000 |
| T3 | momentum | gross | +89.6% | $8,903 | 1.15 | -34% | +100% | 341 | +0.0% | -13.4% | 0.0497 | 0.044 |
| T3 | momentum | base | +8.6% | $2,424 | 0.15 | -47% | +100% | 341 | +55.7% | -13.4% | 0.3847 | 0.394 |
| T3 | momentum | double | -37.8% | $659 | -0.84 | -76% | +100% | 341 | +111.4% | -13.4% | 0.8467 | 0.856 |
| T4 | model | gross | -5.3% | $1,763 | -0.08 | -83% | +100% | 292 | +0.0% | +18.8% | 0.5388 | 0.486 |
| T4 | model | base | -41.0% | $584 | -0.81 | -90% | +100% | 292 | +47.2% | +18.8% | 0.8111 | 0.789 |
| T4 | model | double | -63.3% | $193 | -1.53 | -95% | +100% | 292 | +94.5% | +18.8% | 0.9458 | 0.957 |
| T4 | momentum | gross | +78.6% | $7,748 | 0.89 | -45% | +100% | 139 | +0.0% | -15.5% | 0.0685 | 0.066 |
| T4 | momentum | base | +42.3% | $4,558 | 0.54 | -50% | +100% | 139 | +22.8% | -15.5% | 0.1723 | 0.174 |
| T4 | momentum | double | +13.3% | $2,679 | 0.19 | -55% | +100% | 139 | +45.5% | -15.5% | 0.3484 | 0.352 |
| T5 | model | gross | -6.1% | $1,726 | -0.19 | -38% | +44% | 136 | +0.0% | +1.7% | 0.5559 | 0.555 |
| T5 | model | base | -18.1% | $1,255 | -0.61 | -47% | +44% | 136 | +13.6% | +1.7% | 0.7855 | 0.782 |
| T5 | model | double | -28.6% | $912 | -1.03 | -59% | +44% | 136 | +27.3% | +1.7% | 0.9230 | 0.922 |
| T5 | momentum | gross | +0.6% | $2,029 | 0.02 | -32% | +54% | 37 | +0.0% | +3.3% | 0.4237 | 0.435 |
| T5 | momentum | base | -3.0% | $1,861 | -0.11 | -36% | +54% | 37 | +3.7% | +3.3% | 0.4906 | 0.497 |
| T5 | momentum | double | -6.6% | $1,707 | -0.23 | -40% | +54% | 37 | +7.4% | +3.3% | 0.5532 | 0.561 |
| TS4 | model | gross | +12.9% | $2,652 | 0.39 | -45% | +47% | 752 | +0.0% | +2.5% | 0.2287 | 0.230 |
| TS4 | model | base | -46.8% | $458 | -2.06 | -80% | +47% | 752 | +75.2% | +2.5% | 0.9976 | 0.998 |
| TS4 | model | double | -75.0% | $79 | -4.57 | -96% | +47% | 753 | +150.5% | +2.5% | 1.0000 | 1.000 |
| TS4 | momentum | gross | +7.0% | $2,344 | 0.23 | -34% | +54% | 78 | +0.0% | +3.3% | 0.3214 | 0.329 |
| TS4 | momentum | base | -1.0% | $1,953 | -0.03 | -41% | +54% | 78 | +7.8% | +3.3% | 0.4518 | 0.465 |
| TS4 | momentum | double | -8.5% | $1,627 | -0.30 | -48% | +54% | 78 | +15.6% | +3.3% | 0.5855 | 0.595 |

Holding (spot, no costs) over the same days: BTC -3.4% a year, $2,000 becomes $1,845, worst drop -53%; ETH -24.7% a year, $2,000 becomes $1,030, worst drop -68%; SOL -30.9% a year, $2,000 becomes $845, worst drop -76%

By calendar year (doubled costs; the model's rule, then momentum):

| Test | Rule | 2024 | 2025 | 2026 |
|---|---|---|---|---|
| T1 | model | -8.0% | +2.6% | -53.1% |
| T1 | momentum | +3.4% | -7.0% | -11.2% |
| T2 | model | +5.4% | -45.3% | -69.7% |
| T2 | momentum | +21.8% | -7.5% | +18.9% |
| T3 | model | -79.5% | -98.4% | -99.6% |
| T3 | momentum | -27.3% | -32.5% | -32.9% |
| T4 | model | -18.6% | -61.5% | -69.2% |
| T4 | momentum | +21.8% | -7.5% | +18.9% |
| T5 | model | -2.3% | -24.8% | -37.9% |
| T5 | momentum | +3.4% | -7.0% | -11.2% |

Model minus momentum at doubled costs (block bootstrap, descriptive):

| Test | Mean daily log difference | P | uncentred |
|---|---|---|---|
| T1 | -0.00077 | 0.8622 | 0.873 |
| T2 | -0.00239 | 0.9217 | 0.932 |
| T3 | -0.01189 | 1.0000 | 1.000 |
| T4 | -0.00309 | 0.9582 | 0.973 |
| T5 | -0.00074 | 0.8908 | 0.890 |

Descriptive extras (no verdict):

| From | Extra | Costs | CAGR | $2,000 becomes | Sharpe | Worst drop | Turnover/yr |
|---|---|---|---|---|---|---|---|
| T1 | ETHUSDT long/flat | gross | -27.3% | $949 | -0.71 | -64% | 138 |
| T1 | ETHUSDT long/flat | base | -36.7% | $687 | -1.02 | -68% | 138 |
| T1 | ETHUSDT long/flat | double | -44.9% | $497 | -1.32 | -75% | 138 |
| T1 | SOLUSDT long/flat | gross | -1.5% | $1,932 | -0.03 | -52% | 140 |
| T1 | SOLUSDT long/flat | base | -14.4% | $1,392 | -0.31 | -57% | 140 |
| T1 | SOLUSDT long/flat | double | -25.6% | $1,002 | -0.60 | -63% | 140 |
| T1 | BTC long/short | gross | -13.8% | $1,412 | -0.33 | -66% | 285 |
| T1 | BTC long/short | base | -35.3% | $724 | -0.96 | -74% | 286 |
| T1 | BTC long/short | double | -51.5% | $370 | -1.59 | -85% | 286 |
| T2 | long-only top quintile | gross | +24.1% | $3,312 | 0.32 | -55% | 253 |
| T2 | long-only top quintile | base | -13.5% | $1,427 | -0.21 | -67% | 253 |
| T2 | long-only top quintile | double | -39.7% | $613 | -0.75 | -79% | 253 |
| T2 | equal-weight members (long) | gross | -20.8% | $1,159 | -0.30 | -77% | 14 |
| T2 | equal-weight members (long) | base | -22.8% | $1,092 | -0.33 | -77% | 14 |
| T2 | equal-weight members (long) | double | -24.8% | $1,030 | -0.36 | -78% | 14 |
| T3 | long-only top quintile | gross | +10.8% | $2,540 | 0.14 | -68% | 1450 |
| T3 | long-only top quintile | base | -86.7% | $18 | -2.70 | -99% | 1451 |
| T3 | long-only top quintile | double | -98.4% | $0 | -5.40 | -100% | 1452 |
| T3 | equal-weight members (long) | gross | -27.4% | $948 | -0.42 | -78% | 27 |
| T3 | equal-weight members (long) | base | -30.6% | $853 | -0.47 | -79% | 27 |
| T3 | equal-weight members (long) | double | -33.7% | $766 | -0.53 | -79% | 27 |
| T4 | long-only top quintile | gross | -7.6% | $1,663 | -0.14 | -73% | 248 |
| T4 | long-only top quintile | base | -36.1% | $703 | -0.77 | -79% | 248 |
| T4 | long-only top quintile | double | -55.9% | $296 | -1.41 | -88% | 248 |
| T4 | equal-weight members (long) | gross | -20.8% | $1,159 | -0.30 | -77% | 14 |
| T4 | equal-weight members (long) | base | -22.8% | $1,092 | -0.33 | -77% | 14 |
| T4 | equal-weight members (long) | double | -24.8% | $1,030 | -0.36 | -78% | 14 |
| T5 | ETHUSDT long/flat | gross | +4.9% | $2,236 | 0.13 | -44% | 109 |
| T5 | ETHUSDT long/flat | base | -5.9% | $1,734 | -0.17 | -46% | 109 |
| T5 | ETHUSDT long/flat | double | -15.7% | $1,344 | -0.47 | -47% | 109 |
| T5 | SOLUSDT long/flat | gross | +8.3% | $2,410 | 0.22 | -34% | 115 |
| T5 | SOLUSDT long/flat | base | -3.5% | $1,842 | -0.09 | -39% | 115 |
| T5 | SOLUSDT long/flat | double | -14.0% | $1,407 | -0.41 | -47% | 115 |
| T5 | BTC long/short | gross | -12.9% | $1,450 | -0.31 | -48% | 276 |
| T5 | BTC long/short | base | -33.9% | $760 | -0.92 | -69% | 276 |
| T5 | BTC long/short | double | -50.0% | $397 | -1.52 | -83% | 276 |

Penalties chosen inside the training windows (linear models):

- T4: 2024-08 1000.0, 2024-09 1000.0, 2024-10 1000.0, 2024-11 10.0, 2024-12 100.0, 2025-01 100.0, 2025-02 100.0, 2025-03 1000.0, 2025-04 1000.0, 2025-05 100.0, 2025-06 1.0, 2025-07 1000.0, 2025-08 1000.0, 2025-09 1000.0, 2025-10 1000.0, 2025-11 1.0, 2025-12 1000.0, 2026-01 1.0, 2026-02 10.0, 2026-03 10.0, 2026-04 100.0, 2026-05 10.0, 2026-06 1.0, 2026-07 100.0, 2026-08 1.0, 2026-09 1000.0, 2026-10 1000.0, 2026-11 1000.0
- T5: 2024-08 0.01, 2024-09 0.1, 2024-10 1.0, 2024-11 0.001, 2024-12 0.001, 2025-01 0.001, 2025-02 0.001, 2025-03 0.01, 2025-04 1.0, 2025-05 1.0, 2025-06 0.001, 2025-07 0.001, 2025-08 0.001, 2025-09 0.001, 2025-10 0.001, 2025-11 0.001, 2025-12 0.001, 2026-01 0.001, 2026-02 0.001, 2026-03 0.001, 2026-04 0.001, 2026-05 0.001, 2026-06 0.001, 2026-07 0.001, 2026-08 0.001, 2026-09 0.001, 2026-10 0.001, 2026-11 0.001

## 4. The bar (scored period, doubled costs, k = 5, level 0.01)

| Test | Mean daily net log return | vs holding BTC: P | uncentred | Random same-turnover: P | share of random paths at least as good | Shuffled-target: P (runs) | Momentum's mean | Beats momentum | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| T1 BTC long/flat, daily, LightGBM | -0.00096 | 0.9128 | 0.913 | 0.5943 | 0.594 | 0.575 (39) | -0.00019 | no | **no evidence** |
| T2 cross-section long/short, daily, LightGBM | -0.00205 | 0.8958 | 0.896 | 0.1569 | 0.157 | 0.025 (39) | +0.00034 | no | **no evidence** |
| T3 cross-section long/short, 4-hourly, LightGBM | -0.01320 | 1.0000 | 1.000 | 0.0560 | 0.056 | 0.050 (19) | -0.00130 | no | **no evidence** |
| T4 cross-section long/short, daily, ridge | -0.00275 | 0.9458 | 0.957 | 0.4818 | 0.481 | 0.075 (39) | +0.00034 | no | **no evidence** |
| T5 BTC long/flat, daily, logistic | -0.00092 | 0.9230 | 0.922 | 0.5815 | 0.582 | 0.850 (39) | -0.00019 | no | **no evidence** |

## 5. Comparison over the scored period

- US 13-week T-bills: average +4.13% a year; total +9.9%.
- SPY (dividends reinvested, adjusted closes): +14.3% a year, total +36.5%, worst drop -19%.

## 6. Data checks (before any return)

```
{
 "members_ever": 150,
 "member_months": 1591,
 "member_month_missing_bar_share": {
  "median": 0.0,
  "max": 0.5967741935483871,
  "over_5pct": 18
 },
 "dropped_member_months": {
  "2022-04": [
   "LUNAUSDT",
   "SOLUSDT",
   "FTMUSDT",
   "WAVESUSDT",
   "XRPUSDT",
   "NEARUSDT",
   "SANDUSDT",
   "MANAUSDT"
  ]
 },
 "listed_2026_members": [
  "BSBUSDT",
  "BTWUSDT"
 ],
 "funding_settlements_per_day_median_by_symbol": {
  "0.0": 1,
  "0.9": 1,
  "3.0": 95,
  "3.8": 1,
  "4.3": 1,
  "4.9": 2,
  "6.0": 40,
  "6.7": 1,
  "7.7": 1,
  "8.1": 1,
  "8.5": 1,
  "9.7": 1,
  "11.2": 1,
  "11.3": 1,
  "15.0": 1,
  "20.8": 1
 },
 "metrics_coverage_by_year": {
  "2020": {
   "open_interest": 0.0233,
   "top_trader_ratio": 0.0233
  },
  "2021": {
   "open_interest": 0.1302,
   "top_trader_ratio": 0.1266
  },
  "2022": {
   "open_interest": 0.996,
   "top_trader_ratio": 0.1277
  },
  "2023": {
   "open_interest": 0.9993,
   "top_trader_ratio": 0.9993
  },
  "2024": {
   "open_interest": 0.9983,
   "top_trader_ratio": 0.9986
  },
  "2025": {
   "open_interest": 0.9961,
   "top_trader_ratio": 0.9962
  },
  "2026": {
   "open_interest": 0.9989,
   "top_trader_ratio": 0.9989
  }
 },
 "prefilter_recall": {
  "member_rows": 1591,
  "with_prefilter_rank": 1591,
  "rank_1_50": 1466,
  "rank_51_100": 108,
  "rank_101_120": 15,
  "rank_121_150": 2,
  "months_with_a_member_ranked_121_150": 2
 },
 "members_per_month": {
  "min": 0,
  "max": 20
 }
}
```

## 7. Universe

80 member months, 150 different symbols (delisted ones included). How often each symbol was a member (months):

ETH 80, BTC 80, XRP 80, BNB 79, ADA 72, SOL 67, LINK 66, DOGE 65, LTC 52, AVAX 51, 1000PEPE 37, MATIC 33, SUI 31, BCH 30, DOT 27, ETC 27, EOS 26, NEAR 25, FIL 24, 1000SHIB 23, WLD 23, ENA 22, ZEC 20, AAVE 20, FTM 20, WIF 19, XLM 16, TRX 16, ATOM 15, X8B8498 15, HYPE 15, APE 13, ARB 13, UNI 12, SAND 12, ORDI 11, GALA 11, AXS 10, VET 10, TAO 9, LUNA 9, XTZ 9, APT 8, CHZ 8, GMT 8, SXP 8, WAVES 7, TIA 7, SUSHI 7, DYDX 7, INJ 7, TRB 7, PEOPLE 6, ONDO 6, NEO 6, MANA 6, CRV 6, THETA 6, ONT 5, TRUMP 5, NEIRO 5, MASK 5, 1000BONK 5, BOME 4, ASTER 4, ICP 4, RUNE 4, RIVER 4, XMR 4, PENGU 4, MKR 4, YFI 4, BAND 3, SEI 3, TOMO 3, TON 3, ZIL 3, UNFI 3, LAB 3, 1000SATS 3, RNDR 3, SIREN 3, COMP 3, CFX 3, ETHFI 3, DASH 3, LDO 3, KNC 2, BEAT 2, BLZ 2, FET 2, ALICE 2, ALGO 2, AKE 2, 1000FLOKI 2, HBAR 2, WLFI 2, VIRTUAL 2, NOT 2, MYX 2, REEF 2, STX 2, BTW 2, IOST 2, AUCTION 1, 1INCH 1, 1000RATS 1, ARPA 1, ARK 1, BANK 1, CHR 1, BSB 1, BNX 1, BLUR 1, BIO 1, BAT 1, ENJ 1, EGLD 1, MTL 1, LRC 1, LEND 1, LAYER 1, LIGHT 1, LINA 1, LPT 1, LQTY 1, H 1, JASMY 1, KAITO 1, KSM 1, DEXE 1, CYS 1, OMG 1, OCEAN 1, STMX 1, STORJ 1, SKYAI 1, SAGA 1, RVN 1, RAVE 1, POPCAT 1, Q 1, ONE 1, PERP 1, TURBO 1, TUT 1, VELVET 1, XPL 1, YFII 1, 币安人生 1
