# Scored run (once): 2019-01-02 to 2026-11-30

Written by `score.py`. Main cost 2 bp a switch unless noted. P values: one-sided; "random" = the share of 10,000 random-timing paths (every within-month rotation) that did at least as well (the uncentred position); "non-auction" = the first-written random null (context only, Amendment 7).

## 1. The 5 frozen tests

| Test | Setting | Yearly return | Hold the fund | T-bills | $2,000 became | Hold fund: $2,000 | P vs fund | P vs T-bills | P random | P non-auction | P vs fund (monthly) | Passes? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A1 IEF after 10-year auctions | {'e': 0, 'N': 5} | +0.78% | +0.84% | +2.82% | $2,126 | $2,137 | 0.5418 | 0.9354 | 0.8601 | 0.9422 | 0.5468 | no |
| A2 TLT after 20/30-year auctions | {'e': 0, 'N': 5} | -0.49% | -2.08% | +2.82% | $1,923 | $1,693 | 0.4209 | 0.8168 | 0.4586 | 0.3764 | 0.4302 | no |
| A3 IEF after any coupon auction | {'e': 0, 'N': 5} | +2.62% | +0.84% | +2.82% | $2,454 | $2,137 | 0.0536 | 0.5048 | 0.0055 | 0.0002 | 0.0718 | no |
| A4 IEF, out before 10-year auctions | {'M': 1} | +0.62% | +0.84% | +2.82% | $2,100 | $2,137 | 0.6891 | 0.7811 | 0.3674 | 0.2340 | 0.6524 | no |
| A5 IEF by net auction supply | {'h': 5} | +2.61% | +0.84% | +2.82% | $2,453 | $2,137 | 0.1631 | 0.5191 | 0.0711 | 0.0330 | 0.1746 | no |

## 2. More numbers for each test

| Test | Time in fund | Switches a year | Worst drop | Fund's worst drop | Sharpe | Fund's Sharpe | Gap vs fund a year | Gap vs T-bills a year | Random paths' median yearly return |
|---|---|---|---|---|---|---|---|---|---|
| A1 | 24% | 24 | -11.5% | -23.9% | -0.51 | -0.24 | -0.24% | -1.94% | +1.87% |
| A2 | 41% | 31 | -34.3% | -48.3% | -0.28 | -0.23 | +0.85% | -2.79% | -0.73% |
| A3 | 77% | 34 | -14.8% | -23.9% | 0.00 | -0.24 | +1.70% | +0.00% | +0.17% |
| A4 | 95% | 24 | -28.4% | -23.9% | -0.27 | -0.24 | -0.23% | -1.93% | +0.43% |
| A5 | 49% | 48 | -14.1% | -23.9% | -0.01 | -0.24 | +1.63% | -0.07% | +0.87% |

## 3. Stress cost (12 bp a switch: $1 commissions on $2,000)

| Test | Yearly return | $2,000 became | P vs fund | P vs T-bills | P random |
|---|---|---|---|---|---|
| A1 | -1.62% | $1,758 | 0.9117 | 0.9996 | 0.8601 |
| A2 | -3.52% | $1,506 | 0.7165 | 0.9706 | 0.4586 |
| A3 | -0.82% | $1,873 | 0.9390 | 0.9506 | 0.0055 |
| A4 | -1.77% | $1,736 | 1.0000 | 0.9601 | 0.3674 |
| A5 | -2.17% | $1,681 | 0.9680 | 0.9981 | 0.0711 |

## 4. Paper-default settings where the fit chose another (context, not a test)

| Test | Setting | Yearly return | $2,000 became | P vs fund | P vs T-bills | P random |
|---|---|---|---|---|---|---|
| A4 | {'M': 5} | +3.17% | $2,560 | 0.0156 | 0.4040 | 0.0092 |

## 5. Benchmarks over the same days

| Hold | Yearly return | $2,000 became | Worst drop | Sharpe |
|---|---|---|---|---|
| IEF | +0.84% | $2,137 | -23.9% | -0.24 |
| TLT | -2.08% | $1,693 | -48.3% | -0.23 |
| SPY | +16.23% | $6,576 | -33.7% | 0.73 |
| BILL | +2.82% | $2,492 | -0.1% | - |

## 6. Each year (total return)

| Year | A1 | A2 | A3 | A4 | A5 | IEF | TLT | T-bills | SPY |
|---|---|---|---|---|---|---|---|---|---|
| 2019 | +0.1% | +9.4% | +5.1% | +6.9% | +1.7% | +8.0% | +14.1% | +2.0% | +31.2% |
| 2020 | +2.4% | +1.8% | +8.0% | +12.2% | +6.4% | +10.0% | +18.2% | +0.3% | +18.4% |
| 2021 | -1.3% | -3.3% | -1.1% | -4.9% | -2.0% | -3.3% | -4.6% | -0.1% | +28.7% |
| 2022 | -5.6% | -17.9% | -10.0% | -16.2% | -2.7% | -15.2% | -31.2% | +2.0% | -18.2% |
| 2023 | +2.7% | -2.8% | +4.2% | -1.0% | +4.4% | +3.6% | +2.8% | +5.3% | +26.2% |
| 2024 | +2.9% | -7.5% | +2.8% | +1.9% | +6.5% | -0.6% | -8.1% | +5.3% | +24.9% |
| 2025 | +4.3% | +10.0% | +12.5% | +8.2% | +9.4% | +8.0% | +4.2% | +4.2% | +17.7% |
| 2026 | +0.8% | +10.0% | +0.6% | +0.6% | -2.2% | -1.5% | -2.8% | +3.5% | +8.3% |

## 7. Scored-period event paths (descriptive)

| Series | Auctions | Before (-4..0): mean (s.e.) | After (+1..+5): mean (s.e.) | After minus before (t) |
|---|---|---|---|---|
| IEF around 10-year auctions | 95 | -22.5 (8.4) | -12.1 (11.0) | +10.4 (t = 0.82) |
| TLT around 20/30-year auctions | 174 | -36.7 (15.4) | -15.6 (14.2) | +21.1 (t = 1.05) |
| IEF around every counted auction | 646 | -7.2 (3.7) | +1.1 (3.9) | +8.3 (t = 1.60) |
| IEF around 2-year auctions | 94 | +6.6 (9.3) | +14.9 (9.4) | +8.3 (t = 0.61) |
| IEF around 3-year auctions | 95 | -17.4 (9.6) | -17.1 (10.6) | +0.3 (t = 0.02) |
| IEF around 5-year auctions | 94 | +6.1 (9.6) | +20.1 (9.5) | +14.0 (t = 1.02) |
| IEF around 7-year auctions | 94 | +9.6 (9.5) | +18.2 (11.1) | +8.6 (t = 0.57) |
| IEF around 30-year auctions | 95 | -23.3 (10.2) | -13.4 (9.3) | +9.9 (t = 0.74) |

| Day | IEF around 10-year auctions | TLT around 20/30-year auctions | IEF around every counted auction |
|---|---|---|---|
| -5 | +2.3 (4.9) | +7.7 (7.3) | -2.0 (1.8) |
| -4 | +4.2 (4.7) | +4.5 (9.0) | +2.7 (1.9) |
| -3 | -0.8 (5.7) | -17.9 (7.1) | -0.2 (1.8) |
| -2 | -15.4 (4.5) | -20.5 (7.2) | -3.7 (1.8) |
| -1 | -8.4 (4.0) | -8.0 (6.4) | -4.6 (1.6) |
| +0 | -2.1 (3.8) | +5.2 (8.0) | -0.6 (1.7) |
| +1 | +3.1 (5.2) | -8.6 (6.8) | -0.3 (1.7) |
| +2 | -8.0 (5.1) | -4.8 (7.9) | +0.9 (1.8) |
| +3 | -0.8 (5.3) | -8.4 (7.2) | -0.8 (1.8) |
| +4 | -8.4 (4.8) | +6.2 (8.0) | +0.5 (1.8) |
| +5 | +1.9 (4.9) | -0.0 (6.7) | +0.7 (1.7) |

| Day | 10-year yield around 10-year auctions | 30-year yield around 30-year auctions |
|---|---|---|
| -5 | -2.83 (1.19) | -3.06 (1.19) |
| -4 | -3.19 (1.08) | -3.11 (1.16) |
| -3 | -3.12 (0.89) | -1.68 (1.16) |
| -2 | -1.16 (0.82) | -0.85 (0.84) |
| -1 | -0.05 (0.51) | -0.53 (0.71) |
| +0 | +0.00 (0.00) | +0.00 (0.00) |
| +1 | -0.43 (0.70) | +0.61 (0.55) |
| +2 | +0.74 (0.91) | +0.77 (0.80) |
| +3 | +0.81 (1.18) | +1.36 (0.89) |
| +4 | +1.82 (1.33) | +1.31 (1.02) |
| +5 | +1.82 (1.44) | +1.28 (1.13) |
