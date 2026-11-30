### LSTs: yield in SOL per SOL, after the pool's fee (% a year; extra SOL on 10 SOL in brackets)

| LST | Jan-Nov 2024 | Dec 2024 - Nov 2025 | Dec 2025 - Nov 2026 | 2 years, a year | 10 SOL became |
|---|---|---|---|---|---|
| pSOL | - | - | 6.05% (+0.60) | - | - |
| INF | - | - | 6.05% (+0.60) | - | - |
| jupSOL | - | 8.94% (+0.89) | 5.86% (+0.58) | 7.39% | 11.53 SOL |
| dSOL | - | - | 5.84% (+0.58) | - | - |
| mSOL | 7.73% (+0.71) | 8.37% (+0.84) | 5.77% (+0.58) | 7.07% | 11.46 SOL |
| hSOL | - | 8.14% (+0.81) | 5.69% (+0.57) | 6.91% | 11.43 SOL |
| dfdvSOL | - | - | 5.69% (+0.57) | - | - |
| bbSOL | - | 7.65% (+0.76) | 5.43% (+0.54) | 6.54% | 11.35 SOL |
| JitoSOL | 7.91% (+0.72) | 7.67% (+0.77) | 5.42% (+0.54) | 6.54% | 11.35 SOL |
| JSOL | - | - | 5.32% (+0.53) | - | - |
| bSOL | 7.21% (+0.66) | 7.54% (+0.75) | 5.29% (+0.53) | 6.41% | 11.32 SOL |
| vSOL | - | 7.23% (+0.72) | 5.26% (+0.52) | 6.24% | 11.29 SOL |
| bnSOL | - | 6.74% (+0.67) | 5.18% (+0.52) | 5.96% | 11.23 SOL |

### Native staking with one of the 50 largest validators (staker's yield, % for the year)

| Year | best | median (public) | worst (public) | median (all 50) | stake-weighted 50 | JitoSOL |
|---|---|---|---|---|---|---|
| Dec 2024-Nov 2025 | 10.17 | 7.68 | 0.69 | 6.64 | 5.19 | 7.67 |
| Dec 2025-Nov 2026 | 5.79 | 5.40 | 0.00 | 5.18 | 3.62 | 5.41 |

Public = commission below 100% on Dec 1 2024 (29 of 50; the other 21 are private and pay outsiders nothing). Held for the 2 years from Dec 1 2024 (one activation epoch lost), 10 SOL became: best 11.472, median 11.338, worst 10.070 SOL; holding JitoSOL 11.349. Public validators that beat JitoSOL: 12 of 29.

Public validators, best 5 and worst 5 (2 years, 10 SOL became):

- Haus – Best APY & No Fees: 11.472 SOL
- Helius: 11.437 SOL
- Jupiter: 11.435 SOL
- Jito2: 11.404 SOL
- binance staking: 11.398 SOL
- ...
- 8Pep3GmY: 11.096 SOL
- 86dGbSrK: 11.017 SOL
- 3Ty8DYNB: 10.659 SOL
- 6jzDwKeR: 10.073 SOL
- BkSS8kGU: 10.070 SOL

### The five frozen tests (score period Dec 1 2024 - Nov 30 2026, 10 SOL)

| Variant | switches | 10 SOL became | vs holding JitoSOL | P (bootstrap) | random paths as good | passes? |
|---|---|---|---|---|---|---|
| 1 rotate by 30-day yield | 1 | 11.519 | +0.170 SOL | 0.0001 | 0.003 | yes |
| 2 rotate by 90-day yield | 1 | 11.519 | +0.170 SOL | 0.0001 | 0.003 | yes |
| 3 rotate when the gap beats the cost by X | 1 | 11.519 | +0.170 SOL | 0.0001 | 0.006 | yes |
| 5 equal split across the top 3, no switching | 0 | 11.439 | +0.090 SOL | 0.0001 | - | no |
| 4 native, top-yield validator of the 50 | 7 | 11.369 | +0.019 SOL | 0.2525 | 0.098 | no |

Holding JitoSOL: 10 SOL became 11.349 SOL. Costs used: {"JitoSOL": {"mSOL": 10, "bnSOL": 10, "jupSOL": 10}, "mSOL": {"JitoSOL": 10, "bnSOL": 10, "jupSOL": 10}, "bnSOL": {"JitoSOL": 13, "mSOL": 13, "jupSOL": 13}, "jupSOL": {"JitoSOL": 10, "mSOL": 10, "bnSOL": 10}} (bps).
