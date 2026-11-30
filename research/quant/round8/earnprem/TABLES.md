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

### How good is last year's date? (fitting years, traded windows)


[-5,+1]

| Era | Windows | Announcement inside the window | Same day | Within 1 day | Within 2 | Within 5 | Earlier than the window | Later | None within 20 days |
|---|---|---|---|---|---|---|---|---|---|
| 2005-2008 | 4,089 | +68% | +43% | +62% | +70% | +90% | +0% | +30% | +2% |
| 2009-2016 | 10,718 | +69% | +46% | +62% | +71% | +93% | +0% | +30% | +1% |
| all | 14,807 | +69% | +45% | +62% | +71% | +92% | +0% | +30% | +1% |

[-10,+2]

| Era | Windows | Announcement inside the window | Same day | Within 1 day | Within 2 | Within 5 | Earlier than the window | Later | None within 20 days |
|---|---|---|---|---|---|---|---|---|---|
| 2005-2008 | 4,227 | +75% | +43% | +61% | +69% | +89% | +0% | +23% | +2% |
| 2009-2016 | 10,968 | +77% | +45% | +62% | +71% | +92% | +0% | +23% | +1% |
| all | 15,195 | +76% | +45% | +62% | +70% | +91% | +0% | +23% | +1% |

### Long-short (fitting years, context)

| Era | Days | In-window stocks a day | Other members a day | Difference a day | x 252 (a year) | t |
|---|---|---|---|---|---|---|
| 2005-2008 | 1,007 | +0.010% | -0.010% | +0.020% | +5.4% | 1.07 |
| 2009-2016 | 2,014 | +0.090% | +0.060% | +0.030% | +7.1% | 2.61 |
| all | 3,021 | +0.060% | +0.040% | +0.030% | +6.6% | 2.65 |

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
