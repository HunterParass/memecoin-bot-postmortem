# Tables: the earnings announcement premium test

All returns after costs unless marked. "Per month vs SPY" = mean monthly return minus SPY's; P from a block bootstrap of months (share of resamples at or below 0). "Placebo P" = the uncentred share of 1,000 placebo portfolios (random stocks on the same days) with a mean monthly return at least as high.

## Fitting years (2005-01-03 to 2016-12-30)

### T1 with both windows

| Test | A year | $2,000 became | Worst fall | Per month vs SPY (P) | Sharpe (SPY) (P) | Placebo P | Stocks held: mean / most | Idle share | Costs a year |
|---|---|---|---|---|---|---|---|---|---|
| T1 [-5,+1] | +0.7% | $2,164 | -68% | -0.32% (0.92) | 0.06 (0.35) (0.99) | 0.0010 | 34 / 186 | +34% | +13.2% |
| T1 [-10,+2] | +1.4% | $2,349 | -68% | -0.26% (0.92) | 0.10 (0.35) (0.98) | 0.0010 | 65 / 274 | +13% | +11.1% |

Chosen window: **[-10,+2]**. Windows forecast / traded / skipped (already reported) / not eligible: [-5,+1]: 25,401 / 15,128 / 2,228 / 8,045; [-10,+2]: 25,427 / 15,543 / 1,579 / 8,305

### The four tests (chosen window)

| Test | A year | $2,000 became | Worst fall | Per month vs SPY (P) | Sharpe (SPY) (P) | Placebo P | Stocks held: mean / most | Idle share | Costs a year |
|---|---|---|---|---|---|---|---|---|---|
| T1 equal weight, idle in SPY | +1.4% | $2,349 | -68% | -0.26% (0.92) | 0.10 (0.35) (0.98) | 0.0010 | 65 / 274 | +13% | +11.1% |
| T2 value weight (trading-value stand-in), idle in SPY | +1.6% | $2,425 | -67% | -0.25% (0.92) | 0.11 (0.35) (0.98) | 0.0010 | 65 / 274 | +13% | +10.0% |
| T3 high expected volume only, idle in SPY | +5.7% | $3,872 | -64% | +0.11% (0.38) | 0.31 (0.35) (0.64) | 0.0010 | 22 / 108 | +37% | +7.6% |
| T4 equal weight, idle in T-bills | +0.3% | $2,082 | -64% | -0.35% (0.96) | 0.04 (0.35) (0.99) | 0.0010 | 65 / 274 | +13% | +11.0% |

| Test | SPY: a year / $2,000 | Before costs: a year | Turnover a year (entries+exits / rebalancing) | Placebo: mean per month (5-95%) | Placebo ending >= test / > SPY | Held days in stocks with ex-dates | Ex-dividend share of held days: test / placebo |
|---|---|---|---|---|---|---|---|
| T1 | +5.3% / $3,699 | +13.3% | 37x / 18x | -0.12% (-0.25% to +0.03%) | +0.0% / +0.0% | +19.7% | +0.21% / +0.84% |
| T2 | +5.3% / $3,699 | +12.3% | 37x / 18x | -0.09% (-0.24% to +0.05%) | +0.0% / +0.0% | +19.7% | +0.21% / +0.84% |
| T3 | +5.3% / $3,699 | +14.0% | 26x / 10x | +0.05% (-0.08% to +0.18%) | +0.0% / +0.0% | +21.8% | +0.15% / +0.79% |
| T4 | +5.3% / $3,699 | +12.0% | 37x / 18x | -0.20% (-0.33% to -0.06%) | +0.0% / +0.0% | +19.7% | +0.21% / +0.84% |

### Window returns by era, [-5,+1] (fitting years)

| Era | Windows | Stock minus SPY, before costs (median) | After a round trip | Round trip cost | Beat SPY after costs | Random stocks, same days, after costs | Minus random stocks |
|---|---|---|---|---|---|---|---|
| 2005-2008 | 4,089 | +0.30% (+0.17%) | -0.12% | +0.42% | +47% | -0.45% | +0.33% |
| 2009-2016 | 10,739 | +0.33% (+0.17%) | -0.07% | +0.39% | +48% | -0.29% | +0.22% |
| all | 14,828 | +0.32% (+0.17%) | -0.08% | +0.40% | +48% | -0.34% | +0.25% |

### Window returns by era, [-10,+2] (fitting years)

| Era | Windows | Stock minus SPY, before costs (median) | After a round trip | Round trip cost | Beat SPY after costs | Random stocks, same days, after costs | Minus random stocks |
|---|---|---|---|---|---|---|---|
| 2005-2008 | 4,227 | +0.26% (+0.27%) | -0.15% | +0.41% | +49% | -0.53% | +0.38% |
| 2009-2016 | 10,989 | +0.44% (+0.22%) | +0.04% | +0.39% | +49% | -0.34% | +0.38% |
| all | 15,216 | +0.39% (+0.23%) | -0.01% | +0.40% | +49% | -0.39% | +0.38% |

### Hindsight: the same window around the actual announcement (not tradable)

| Era | Windows | Stock minus SPY, before costs (median) | After a round trip | Round trip cost | Beat SPY after costs | Random stocks, same days, after costs | Minus random stocks |
|---|---|---|---|---|---|---|---|
| 2005-2008 | 4,694 | +0.28% (+0.35%) | -0.14% | +0.42% | +50% |  |  |
| 2009-2016 | 11,654 | +0.36% (+0.17%) | -0.03% | +0.39% | +48% |  |  |
| all | 16,348 | +0.34% (+0.21%) | -0.06% | +0.40% | +49% |  |  |

## Scored years (2017-01-03 to 2026-11-27), window [-10,+2], scored once

| Test | A year | $2,000 became | Worst fall | Per month vs SPY (P) | Sharpe (SPY) (P) | Placebo P | Stocks held: mean / most | Idle share | Costs a year | Passes? |
|---|---|---|---|---|---|---|---|---|---|---|
| T1 equal weight, idle in SPY | +2.7% | $2,606 | -49% | -0.73% (1.00) | 0.10 (0.69) (1.00) | 0.10 | 94 / 360 | +7% | +10.4% | no |
| T2 value weight (trading-value stand-in), idle in SPY | +3.3% | $2,762 | -44% | -0.67% (1.00) | 0.14 (0.69) (1.00) | 0.04 | 94 / 360 | +7% | +9.2% | no |
| T3 high expected volume only, idle in SPY | +2.0% | $2,437 | -46% | -0.79% (1.00) | 0.07 (0.69) (1.00) | 0.85 | 32 / 150 | +25% | +7.7% | no |
| T4 equal weight, idle in T-bills | +1.9% | $2,411 | -50% | -0.81% (1.00) | 0.05 (0.69) (1.00) | 0.08 | 94 / 360 | +7% | +10.3% | no |

| Test | SPY: a year / $2,000 | Before costs: a year | Turnover a year (entries+exits / rebalancing) | Placebo: mean per month (5-95%) | Placebo ending >= test / > SPY | Held days in stocks with ex-dates | Ex-dividend share of held days: test / placebo |
|---|---|---|---|---|---|---|---|
| T1 | +12.7% / $6,517 | +14.0% | 41x / 22x | +0.24% (+0.08% to +0.40%) | +14.9% / +0.0% | +21.5% | +0.29% / +1.51% |
| T2 | +12.7% / $6,517 | +13.3% | 39x / 21x | +0.24% (+0.08% to +0.41%) | +6.2% / +0.0% | +21.5% | +0.29% / +1.51% |
| T3 | +12.7% / $6,517 | +10.2% | 32x / 13x | +0.42% (+0.25% to +0.59%) | +89.7% / +0.0% | +23.5% | +0.28% / +1.47% |
| T4 | +12.7% / $6,517 | +13.0% | 41x / 22x | +0.16% (+0.00% to +0.31%) | +11.9% / +0.0% | +21.5% | +0.29% / +1.50% |

### Costs doubled (stress, no verdict)

| Test | A year | $2,000 became | Per month vs SPY (P) | Sharpe (P) |
|---|---|---|---|---|
| T1 | -7.4% | $937 | -1.59% (1.00) | -0.46 (1.00) |
| T2 | -5.6% | $1,126 | -1.43% (1.00) | -0.34 (1.00) |
| T3 | -5.4% | $1,157 | -1.42% (1.00) | -0.34 (1.00) |
| T4 | -8.1% | $867 | -1.67% (1.00) | -0.53 (1.00) |

### Window returns by era (all years, chosen window)

| Era | Windows | Stock minus SPY, before costs (median) | After a round trip | Round trip cost | Beat SPY after costs | Random stocks, same days, after costs | Minus random stocks |
|---|---|---|---|---|---|---|---|
| 2005-2008 | 4,227 | +0.26% (+0.27%) | -0.15% | +0.41% | +49% | -0.55% | +0.40% |
| 2009-2016 | 10,989 | +0.44% (+0.22%) | +0.04% | +0.39% | +49% | -0.30% | +0.34% |
| 2017-2021 | 8,544 | -0.06% (-0.05%) | -0.41% | +0.35% | +47% | -0.27% | -0.14% |
| 2022-2026 | 9,495 | +0.17% (+0.04%) | -0.15% | +0.32% | +48% | -0.30% | +0.14% |
| all | 33,255 | +0.21% (+0.12%) | -0.16% | +0.36% | +48% | -0.32% | +0.17% |

### Hindsight windows (actual dates), all years

| Era | Windows | Stock minus SPY, before costs (median) | After a round trip | Round trip cost | Beat SPY after costs | Random stocks, same days, after costs | Minus random stocks |
|---|---|---|---|---|---|---|---|
| 2005-2008 | 4,694 | +0.28% (+0.35%) | -0.14% | +0.42% | +50% |  |  |
| 2009-2016 | 11,654 | +0.36% (+0.17%) | -0.03% | +0.39% | +48% |  |  |
| 2017-2021 | 8,942 | -0.01% (+0.02%) | -0.37% | +0.35% | +48% |  |  |
| 2022-2026 | 9,887 | +0.11% (+0.06%) | -0.20% | +0.32% | +48% |  |  |
| all | 35,177 | +0.19% (+0.12%) | -0.18% | +0.36% | +48% |  |  |

### How good is last year's date? (traded windows)

| Era | Windows | Announcement inside the window | Same day | Within 1 day | Within 2 | Within 5 | Earlier than the window | Later | None within 20 days |
|---|---|---|---|---|---|---|---|---|---|
| 2005-2008 | 4,227 | +75% | +43% | +61% | +69% | +89% | +0% | +23% | +2% |
| 2009-2016 | 10,989 | +77% | +45% | +62% | +71% | +92% | +0% | +23% | +1% |
| 2017-2021 | 8,544 | +75% | +45% | +60% | +69% | +91% | +0% | +25% | +1% |
| 2022-2026 | 9,285 | +79% | +53% | +67% | +75% | +95% | +0% | +20% | +1% |
| all | 33,045 | +77% | +47% | +63% | +71% | +92% | +0% | +23% | +1% |

All forecasts (before the skip rule and eligibility):

| Era | Windows | Announcement inside the window | Same day | Within 1 day | Within 2 | Within 5 | Earlier than the window | Later | None within 20 days |
|---|---|---|---|---|---|---|---|---|---|
| 2005-2008 | 7,697 | +72% | +38% | +56% | +64% | +85% | +1% | +25% | +3% |
| 2009-2016 | 17,105 | +76% | +44% | +61% | +69% | +91% | +1% | +22% | +2% |
| 2017-2021 | 11,732 | +74% | +44% | +58% | +67% | +90% | +0% | +25% | +2% |
| 2022-2026 | 12,088 | +78% | +51% | +65% | +73% | +94% | +0% | +21% | +1% |
| all | 48,622 | +75% | +45% | +60% | +69% | +90% | +1% | +23% | +2% |

### The premium as a long-short (context, before costs)

| Era | Days | In-window stocks a day | Other members a day | Difference a day | x 252 (a year) | t |
|---|---|---|---|---|---|---|
| 2005-2008 | 1,007 | +0.010% | -0.010% | +0.020% | +5.4% | 1.07 |
| 2009-2016 | 2,014 | +0.090% | +0.060% | +0.030% | +7.0% | 2.57 |
| 2017-2021 | 1,259 | +0.070% | +0.060% | +0.000% | +0.7% | 0.19 |
| 2022-2026 | 1,231 | +0.050% | +0.030% | +0.020% | +5.7% | 1.37 |
| all | 5,511 | +0.060% | +0.040% | +0.020% | +5.0% | 2.72 |

### Year by year (after costs)

| Year | T1 | T2 | T3 | T4 | SPY |
|---|---|---|---|---|---|
| 2017 | +9.0% | +12.7% | +7.7% | +6.8% | +19.4% |
| 2018 | -24.9% | -22.0% | -19.3% | -25.7% | -6.3% |
| 2019 | +19.8% | +25.0% | +16.2% | +14.0% | +28.8% |
| 2020 | +0.6% | +5.4% | +12.8% | -0.1% | +16.2% |
| 2021 | +22.2% | +21.3% | +22.2% | +21.2% | +27.0% |
| 2022 | -20.0% | -24.9% | -24.8% | -17.2% | -19.5% |
| 2023 | +12.5% | +22.8% | +2.4% | +12.2% | +24.3% |
| 2024 | +13.6% | +4.5% | +13.3% | +12.9% | +23.3% |
| 2025 | -6.9% | -2.1% | -6.6% | -8.4% | +16.4% |
| 2026 | +13.7% | +4.0% | +7.4% | +14.5% | +6.8% |

T-bills over the scored years: $2,000 became $2,562 (+2.5% a year).

## Self-test (fitting years, synthetic changes)

```
{
 "planted": {
  "placebo_P": 0.005,
  "diff_month_change": 0.0141,
  "expected_change_about": 0.0139,
  "found": true
 },
 "no_premium": [
  {
   "placebo_P": 0.3532,
   "found": false
  },
  {
   "placebo_P": 0.8209,
   "found": false
  },
  {
   "placebo_P": 0.2189,
   "found": false
  }
 ],
 "passed": true
}
```
