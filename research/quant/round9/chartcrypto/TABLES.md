# Tables: chart patterns on crypto (made by report.py from fit_results.json and results.json)

Fit period 2018-01-01 to 2023-11-30; scored period 2023-12-01 to 2026-10-31.
Code unchanged since frozen.json: True.

## How often each pattern appears (daily candles)

| Pattern | Fit: count | per coin-year | Scored: count | per coin-year |
|---|---|---|---|---|
| Head-and-shoulders (top) (HS) | 99 | 0.40 | 106 | 0.73 |
| Inverse head-and-shoulders (IHS) | 112 | 0.46 | 91 | 0.62 |
| Broadening top (BTOP) | 142 | 0.58 | 90 | 0.62 |
| Broadening bottom (BBOT) | 195 | 0.80 | 150 | 1.03 |
| Triangle top (TTOP) | 428 | 1.75 | 220 | 1.51 |
| Triangle bottom (TBOT) | 323 | 1.32 | 174 | 1.19 |
| Rectangle top (RTOP) | 20 | 0.08 | 9 | 0.06 |
| Rectangle bottom (RBOT) | 21 | 0.09 | 9 | 0.06 |
| Double top (DTOP) | 97 | 0.40 | 61 | 0.42 |
| Double bottom (DBOT) | 121 | 0.49 | 110 | 0.75 |

### The paper's test, fit period (daily candles): one-bar return after the pattern vs all member bars

Unconditional sample: 88,766 member bars; 245 coin-years; 5.69 extrema per 38-bar window.

| Pattern | n | KS D | P (paper's asymptotic) | P (random member bars) | Q (deciles) | P (Q) | mean z | sd z |
|---|---|---|---|---|---|---|---|---|
| HS | 99 | 0.104 | 0.236 | 0.220 | 9.0 | 0.439 | +0.080 | 0.82 |
| IHS | 110 | 0.091 | 0.322 | 0.281 | 19.6 | 0.020 | -0.054 | 0.68 |
| BTOP | 142 | 0.103 | 0.102 | 0.084 | 18.3 | 0.032 | -0.173 | 0.97 |
| BBOT | 194 | 0.083 | 0.143 | 0.129 | 21.3 | 0.012 | +0.006 | 0.74 |
| TTOP | 425 | 0.090 | 0.002 | 0.004 | 22.4 | 0.008 | -0.149 | 0.96 |
| TBOT | 316 | 0.104 | 0.002 | 0.0010 | 28.6 | 0.0008 | +0.116 | 0.86 |
| RTOP | 20 | 0.236 | 0.216 | 0.175 | 15.0 | 0.091 | -0.090 | 0.50 |
| RBOT | 21 | 0.146 | 0.763 | 0.697 | 9.0 | 0.437 | -0.147 | 0.88 |
| DTOP | 97 | 0.063 | 0.832 | 0.830 | 6.8 | 0.656 | -0.066 | 0.90 |
| DBOT | 121 | 0.090 | 0.280 | 0.264 | 23.0 | 0.006 | +0.140 | 0.71 |

### Average path after the pattern, fit period (daily candles; from the close it is seen)

| Pattern | textbook says | after 1 day | 3 days | 5 days | 10 days | minus basket (10 d) | share of random sets lower (1/3/5/10 d) |
|---|---|---|---|---|---|---|---|
| HS | down | -1.27% | -1.63% | -0.66% | +3.43% | +2.38% | 0.01/0.04/0.21/0.84 |
| IHS | up | +0.63% | +1.38% | +2.61% | +0.69% | +1.77% | 0.79/0.84/0.93/0.42 |
| BTOP | breakout | +0.13% | -0.31% | -0.56% | -0.01% | +0.99% | 0.47/0.24/0.15/0.20 |
| BBOT | breakout | -1.04% | -1.13% | -1.27% | -1.36% | -1.58% | 0.01/0.04/0.08/0.10 |
| TTOP | breakout | -0.21% | -1.28% | -1.23% | -1.09% | +0.64% | 0.17/0.00/0.01/0.04 |
| TBOT | breakout | +0.33% | +1.14% | +0.67% | -0.23% | -0.22% | 0.72/0.90/0.59/0.14 |
| RTOP | breakout | -0.76% | -0.41% | -1.72% | -4.65% | -1.26% | 0.23/0.39/0.21/0.08 |
| RBOT | breakout | -0.82% | -2.67% | -3.85% | -4.09% | +3.86% | 0.20/0.07/0.04/0.10 |
| DTOP | down | -0.06% | -0.82% | +0.36% | +1.41% | -1.19% | 0.40/0.15/0.49/0.65 |
| DBOT | up | +0.82% | +2.30% | +2.09% | +0.67% | -1.94% | 0.86/0.97/0.87/0.39 |
| *Random member days* | | +0.12% | +0.32% | +0.55% | +1.19% | | |

### The paper's test, scored period (daily candles): one-bar return after the pattern vs all member bars

Unconditional sample: 52,795 member bars; 146 coin-years; 5.74 extrema per 38-bar window.

| Pattern | n | KS D | P (paper's asymptotic) | P (random member bars) | Q (deciles) | P (Q) | mean z | sd z |
|---|---|---|---|---|---|---|---|---|
| HS | 106 | 0.137 | 0.037 | 0.036 | 23.2 | 0.006 | +0.033 | 0.81 |
| IHS | 91 | 0.097 | 0.363 | 0.381 | 9.3 | 0.407 | +0.182 | 0.92 |
| BTOP | 90 | 0.060 | 0.906 | 0.885 | 7.8 | 0.557 | -0.053 | 1.34 |
| BBOT | 148 | 0.076 | 0.354 | 0.327 | 15.0 | 0.092 | -0.022 | 0.88 |
| TTOP | 217 | 0.084 | 0.095 | 0.091 | 27.7 | 0.001 | -0.056 | 1.11 |
| TBOT | 173 | 0.065 | 0.454 | 0.412 | 13.1 | 0.159 | +0.040 | 1.01 |
| RTOP | 9 | 0.188 | 0.908 | 0.872 | 7.7 | 0.568 | -0.119 | 0.58 |
| RBOT | 9 | 0.390 | 0.129 | 0.083 | 25.4 | 0.003 | +0.449 | 0.87 |
| DTOP | 61 | 0.097 | 0.616 | 0.587 | 11.0 | 0.278 | +0.031 | 0.68 |
| DBOT | 109 | 0.063 | 0.784 | 0.771 | 10.4 | 0.322 | -0.039 | 0.90 |

### Average path after the pattern, scored period (daily candles; from the close it is seen)

| Pattern | textbook says | after 1 day | 3 days | 5 days | 10 days | minus basket (10 d) | share of random sets lower (1/3/5/10 d) |
|---|---|---|---|---|---|---|---|
| HS | down | -0.45% | -0.02% | +2.33% | +2.81% | +0.60% | 0.14/0.44/0.97/0.92 |
| IHS | up | +0.75% | +1.78% | +2.06% | +4.29% | +2.45% | 0.93/0.97/0.96/0.99 |
| BTOP | breakout | -0.06% | -0.26% | +1.67% | +3.36% | +3.25% | 0.42/0.34/0.85/0.94 |
| BBOT | breakout | -1.07% | -1.74% | -0.78% | -2.38% | -0.49% | 0.02/0.03/0.35/0.14 |
| TTOP | breakout | -0.24% | -0.09% | -0.01% | +1.24% | +1.35% | 0.31/0.64/0.67/0.94 |
| TBOT | breakout | -0.80% | -1.25% | -1.10% | -0.12% | -0.41% | 0.04/0.06/0.18/0.54 |
| RTOP | breakout | -0.50% | +0.03% | +0.18% | +0.32% | -2.68% | 0.33/0.52/0.50/0.53 |
| RBOT | breakout | +1.75% | +3.98% | +4.17% | +11.32% | +6.22% | 0.88/0.93/0.89/0.96 |
| DTOP | down | +0.01% | -0.31% | -0.24% | +1.12% | +1.16% | 0.46/0.31/0.32/0.57 |
| DBOT | up | -0.24% | -0.80% | -0.35% | -0.85% | -0.77% | 0.33/0.21/0.48/0.36 |
| *Random member days* | | -0.06% | -0.17% | -0.28% | -0.53% | | |

## How often each pattern appears (4-hour candles)

| Pattern | Fit: count | per coin-year | Scored: count | per coin-year |
|---|---|---|---|---|
| Head-and-shoulders (top) (HS) | 2,787 | 11.39 | 1,653 | 11.32 |
| Inverse head-and-shoulders (IHS) | 2,894 | 11.82 | 1,848 | 12.66 |
| Broadening top (BTOP) | 1,158 | 4.73 | 761 | 5.21 |
| Broadening bottom (BBOT) | 1,154 | 4.71 | 835 | 5.72 |
| Triangle top (TTOP) | 2,367 | 9.67 | 1,392 | 9.53 |
| Triangle bottom (TBOT) | 2,288 | 9.35 | 1,122 | 7.68 |
| Rectangle top (RTOP) | 1,171 | 4.78 | 817 | 5.59 |
| Rectangle bottom (RBOT) | 1,376 | 5.62 | 925 | 6.33 |
| Double top (DTOP) | 1,593 | 6.51 | 1,067 | 7.31 |
| Double bottom (DBOT) | 1,804 | 7.37 | 1,275 | 8.73 |

### The paper's test, fit period (4-hour candles): one-bar return after the pattern vs all member bars

Unconditional sample: 532,548 member bars; 245 coin-years; 5.75 extrema per 38-bar window.

| Pattern | n | KS D | P (paper's asymptotic) | P (random member bars) | Q (deciles) | P (Q) | mean z | sd z |
|---|---|---|---|---|---|---|---|---|
| HS | 2,784 | 0.076 | 0.0000 | 0.0010 | 240.6 | 0.0000 | -0.028 | 0.73 |
| IHS | 2,888 | 0.082 | 0.0000 | 0.0010 | 317.8 | 0.0000 | +0.024 | 0.71 |
| BTOP | 1,157 | 0.046 | 0.015 | 0.020 | 23.9 | 0.004 | -0.110 | 0.94 |
| BBOT | 1,154 | 0.045 | 0.020 | 0.017 | 38.4 | 0.0000 | +0.013 | 0.77 |
| TTOP | 2,362 | 0.052 | 0.0000 | 0.0010 | 51.7 | 0.0000 | -0.121 | 1.02 |
| TBOT | 2,285 | 0.035 | 0.007 | 0.012 | 49.6 | 0.0000 | +0.006 | 0.83 |
| RTOP | 1,171 | 0.118 | 0.0000 | 0.0010 | 226.1 | 0.0000 | -0.030 | 0.64 |
| RBOT | 1,376 | 0.127 | 0.0000 | 0.0010 | 395.4 | 0.0000 | +0.008 | 0.53 |
| DTOP | 1,589 | 0.055 | 0.0001 | 0.0010 | 37.9 | 0.0000 | -0.033 | 0.88 |
| DBOT | 1,803 | 0.074 | 0.0000 | 0.0010 | 176.1 | 0.0000 | -0.005 | 0.68 |

### Average path after the pattern, fit period (4-hour candles; from the close it is seen)

| Pattern | textbook says | after 1 day | 3 days | 5 days | 10 days | minus basket (10 d) | share of random sets lower (1/3/5/10 d) |
|---|---|---|---|---|---|---|---|
| HS | down | -0.33% | -0.23% | -0.26% | +0.38% | -0.19% | 0.00/0.01/0.00/0.02 |
| IHS | up | +0.20% | +0.42% | +0.51% | +0.82% | +0.17% | 0.80/0.78/0.58/0.26 |
| BTOP | breakout | +0.09% | +0.28% | +0.41% | +1.45% | +1.15% | 0.41/0.37/0.30/0.51 |
| BBOT | breakout | -0.53% | -0.53% | -0.28% | +0.05% | +0.11% | 0.00/0.01/0.06/0.12 |
| TTOP | breakout | -0.24% | -1.01% | -1.01% | -0.27% | -0.66% | 0.00/0.00/0.00/0.00 |
| TBOT | breakout | +0.26% | -0.24% | -0.19% | +0.55% | -0.25% | 0.83/0.00/0.01/0.04 |
| RTOP | breakout | -0.27% | -0.49% | -0.36% | +0.27% | +0.09% | 0.01/0.00/0.01/0.07 |
| RBOT | breakout | -0.09% | -0.33% | -0.34% | +0.32% | +0.12% | 0.09/0.01/0.01/0.06 |
| DTOP | down | +0.25% | +0.53% | +0.59% | +1.03% | +0.51% | 0.81/0.76/0.56/0.42 |
| DBOT | up | -0.19% | -0.12% | -0.45% | -0.29% | -0.27% | 0.03/0.07/0.00/0.01 |
| *Random member bars* | | +0.11% | +0.32% | +0.55% | +1.21% | | |

### The paper's test, scored period (4-hour candles): one-bar return after the pattern vs all member bars

Unconditional sample: 316,750 member bars; 146 coin-years; 5.75 extrema per 38-bar window.

| Pattern | n | KS D | P (paper's asymptotic) | P (random member bars) | Q (deciles) | P (Q) | mean z | sd z |
|---|---|---|---|---|---|---|---|---|
| HS | 1,651 | 0.065 | 0.0000 | 0.0010 | 90.2 | 0.0000 | -0.033 | 0.78 |
| IHS | 1,842 | 0.047 | 0.0006 | 0.002 | 49.5 | 0.0000 | +0.016 | 0.90 |
| BTOP | 760 | 0.036 | 0.281 | 0.268 | 11.8 | 0.224 | -0.013 | 1.17 |
| BBOT | 834 | 0.032 | 0.381 | 0.393 | 18.1 | 0.034 | -0.022 | 0.99 |
| TTOP | 1,387 | 0.043 | 0.012 | 0.013 | 20.1 | 0.017 | -0.064 | 1.03 |
| TBOT | 1,119 | 0.050 | 0.008 | 0.003 | 22.0 | 0.009 | -0.040 | 0.90 |
| RTOP | 816 | 0.080 | 0.0001 | 0.0010 | 58.0 | 0.0000 | -0.046 | 0.75 |
| RBOT | 922 | 0.059 | 0.003 | 0.007 | 50.9 | 0.0000 | -0.008 | 0.81 |
| DTOP | 1,066 | 0.035 | 0.141 | 0.145 | 25.2 | 0.003 | -0.029 | 0.92 |
| DBOT | 1,268 | 0.055 | 0.001 | 0.0010 | 31.9 | 0.0002 | +0.028 | 0.89 |

### Average path after the pattern, scored period (4-hour candles; from the close it is seen)

| Pattern | textbook says | after 1 day | 3 days | 5 days | 10 days | minus basket (10 d) | share of random sets lower (1/3/5/10 d) |
|---|---|---|---|---|---|---|---|
| HS | down | -0.34% | -0.73% | -1.09% | -0.45% | -0.12% | 0.01/0.00/0.00/0.33 |
| IHS | up | +0.25% | -0.09% | -0.22% | -0.54% | +0.32% | 0.98/0.53/0.42/0.22 |
| BTOP | breakout | +0.10% | -0.98% | -1.93% | -2.98% | -1.51% | 0.76/0.01/0.00/0.00 |
| BBOT | breakout | -0.78% | -0.92% | -0.95% | -0.64% | -0.34% | 0.00/0.02/0.11/0.57 |
| TTOP | breakout | -0.47% | -1.15% | -1.01% | -0.90% | +0.33% | 0.01/0.00/0.01/0.20 |
| TBOT | breakout | -0.25% | -0.77% | -0.47% | -1.17% | -0.81% | 0.10/0.01/0.20/0.05 |
| RTOP | breakout | -0.02% | +0.27% | +0.69% | +1.46% | +0.93% | 0.38/0.72/0.91/0.98 |
| RBOT | breakout | -0.13% | +0.19% | +0.55% | +0.67% | +0.24% | 0.19/0.71/0.91/0.84 |
| DTOP | down | -0.19% | -1.02% | -1.57% | -2.79% | -0.37% | 0.18/0.00/0.00/0.00 |
| DBOT | up | -0.19% | -0.02% | -0.23% | +0.30% | +0.57% | 0.20/0.74/0.57/0.94 |
| *Random member bars* | | -0.06% | -0.17% | -0.27% | -0.52% | | |

## The five frozen tests on the scored period (run once)

| Test | H (days) | Trades | Hit rate | Avg net trade | $2,000 became | Random entries: median (5-95%) | Worst fall | P vs basket (centred / uncentred) | P vs BTC | P vs random | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| T1 Head-and-shoulders family | 5 | 184 | 47% | -0.45% | $835 | $634 ($89-$3,228) | -68% | 0.507 / 0.503 | 0.940 / 0.942 | 0.380 | **no evidence** |
| T2 Double tops and bottoms | 3 | 171 | 44% | -0.80% | $1,420 | $632 ($122-$2,821) | -64% | 0.366 / 0.385 | 0.902 / 0.902 | 0.198 | **no evidence** |
| T3 Triangle and rectangle breakouts | 5 | 191 | 53% | +1.83% | $2,571 | $711 ($92-$5,104) | -59% | 0.198 / 0.203 | 0.618 / 0.624 | 0.145 | **no evidence** |
| T4 All ten patterns pooled | 5 | 574 | 49% | +0.14% | $337 | $497 ($76-$3,200) | -90% | 0.633 / 0.649 | 0.955 / 0.959 | 0.614 | **no evidence** |
| T5 All ten patterns pooled, 4-hour | 1 | 6,599 | 46% | -0.15% | $44 | $34 ($10-$130) | -98% | 0.960 / 0.959 | 1.000 / 1.000 | 0.378 | **no evidence** |

## The same tests on the fit period (H chosen here; no verdict)

| Test | Avg net trade at H = 1 / 3 / 5 / 10 days | Chosen H | Trades | $2,000 became | P vs basket | P vs BTC | P vs random |
|---|---|---|---|---|---|---|---|
| T1 Head-and-shoulders family | +0.50% / +1.22% / +1.36% / -1.58% | 5 | 199 | $4,746 | 0.561 | 0.728 | 0.032 |
| T2 Double tops and bottoms | +0.05% / +1.20% / +0.67% / -0.33% | 3 | 215 | $2,334 | 0.661 | 0.809 | 0.111 |
| T3 Triangle and rectangle breakouts | -0.17% / +0.73% / +1.27% / +1.06% | 5 | 322 | $1,178 | 0.628 | 0.764 | 0.083 |
| T4 All ten patterns pooled | +0.06% / +1.05% / +1.32% / +0.62% | 5 | 819 | $11,847 | 0.286 | 0.363 | 0.003 |
| T5 All ten patterns pooled, 4-hour | -0.30% / -0.35% / -0.53% / -0.61% | 1 | 10,574 | $0 | 0.998 | 1.000 | 0.214 |

## Sensitivities on the scored period (no verdict)

| Test | Frozen | Zero costs | Borrow 0% | Borrow 25% | Long side only | Other H (not chosen): end value |
|---|---|---|---|---|---|---|
| T1 | $835 | $1,234 | $892 | $755 | $1,711 (88 trades) | H=1: $2,676, H=3: $1,550, H=10: $915 |
| T2 | $1,420 | $1,997 | $1,460 | $1,362 | $961 (110 trades) | H=1: $1,244, H=5: $827, H=10: $663 |
| T3 | $2,571 | $3,892 | $2,763 | $2,308 | $2,583 (75 trades) | H=1: $1,754, H=3: $1,733, H=10: $7,365 |
| T4 | $337 | $698 | $382 | $281 | $222 (287 trades) | H=1: $539, H=3: $945, H=10: $588 |
| T5 | $44 | $1,676 | $50 | $36 | $22 (3984 trades) | H=3: $364, H=5: $836, H=10: $1,057 |

## Holding over the scored period

| Holding | $2,000 became | Growth a year | Worst fall |
|---|---|---|---|
| BTC | $4,113 | +28.0% | -53% |
| ETH | $2,199 | +3.3% | -68% |
| SOL | $3,222 | +17.7% | -76% |
| SOL staked (+5% a year) | $3,716 | +23.6% | -75% |
| Equal-weight basket of the ~50 members | $483 | -38.5% | -91% |
| T-bills (13-week, Treasury) | $2,275 | 4.41% average rate | 0% |

## The paper's printed bandwidth rule on the real fit-period windows (diagnostic)

```
{
 "windows": 4808,
 "h_star_median": 9.283178,
 "share_at_grid_top": 0.175541,
 "extrema_per_window_at_0.3h": 2.656822,
 "share_windows_with_5plus_extrema": 0.155158
}
```

## Bandwidth sensitivity (fit period): counts and KS P at h = 1.0 and 2.0 bars

| Setting | HS | IHS | BTOP | BBOT | TTOP | TBOT | RTOP | RBOT | DTOP | DBOT |
|---|---|---|---|---|---|---|---|---|---|---|
| 1d_h1.0 | 235 (P 0.011) | 246 (P 0.622) | 299 (P 0.384) | 371 (P 0.233) | 682 (P 0.0002) | 549 (P 0.135) | 39 (P 0.118) | 53 (P 0.229) | 100 (P 0.072) | 126 (P 0.058) |
| 4h_h1.0 | 5732 (P 0.0000) | 5854 (P 0.0000) | 2219 (P 0.0000) | 2198 (P 0.021) | 4044 (P 0.041) | 3861 (P 0.006) | 3230 (P 0.0000) | 3420 (P 0.0000) | 1792 (P 0.0001) | 1970 (P 0.0000) |
| 1d_h2.0 | 35 (P 0.654) | 42 (P 0.663) | 41 (P 0.819) | 71 (P 0.025) | 158 (P 0.001) | 138 (P 0.367) | 5 (P 0.891) | 4 (P -) | 76 (P 0.761) | 127 (P 0.140) |
| 4h_h2.0 | 1095 (P 0.0000) | 1172 (P 0.0000) | 404 (P 0.621) | 415 (P 0.089) | 897 (P 0.129) | 899 (P 0.003) | 436 (P 0.0000) | 503 (P 0.0000) | 1314 (P 0.0002) | 1488 (P 0.0000) |
