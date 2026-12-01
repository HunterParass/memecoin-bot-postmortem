# Closed-end funds at the turn of the year: tables

Rules buy at the close of the entry day (Dec ~20, or the last trading day of December for V5) and sell at the close of the last trading day of January, after costs. Basket = equal weight of the eligible funds (V3: equity, V4: muni), no costs. Bar: every P below 0.01 (5 rules).

## 1. The verdict (test year-ends: Dec 2016 - Jan 2017 to Dec 2025 - Jan 2026, scored once)

| Rule | net per year-end | basket | own NAV | vs basket | P (bootstrap) | P (sign-flip) | vs own NAV | P (bootstrap) | P (sign-flip) | random share | years ahead of basket | pass? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| V1 widening, all CEFs | +3.42% | +3.64% | +1.92% | -0.22% | 0.6483 | 0.6074 | +1.51% | 0.0694 | 0.0781 | 0.2014 | 4 of 10 | no |
| V2 widest, all CEFs | +4.48% | +3.64% | +3.46% | +0.85% | 0.2126 | 0.2949 | +1.02% | 0.0380 | 0.0449 | 0.0015 | 5 of 10 | no |
| V3 widening, equity CEFs | +5.13% | +4.85% | +3.26% | +0.28% | 0.2842 | 0.2930 | +1.87% | 0.0109 | 0.0088 | 0.0280 | 6 of 10 | no |
| V4 widening, muni CEFs | +2.02% | +1.85% | +0.96% | +0.17% | 0.2160 | 0.2354 | +1.06% | 0.0828 | 0.1113 | 0.0005 | 5 of 10 | no |
| V5 widening, entry last day of Dec | +2.82% | +2.52% | +1.24% | +0.30% | 0.3333 | 0.3447 | +1.58% | 0.0293 | 0.0352 | 0.0065 | 7 of 10 | no |

Scored at 2026-12-01 02:59:02 UTC.

## 2. Year by year (test)

| Year-end (entry - exit) | V1 widening | V2 widest | V3 widening | V4 widening | V5 widening | all-CEF basket | SPY | T-bills |
|---|---|---|---|---|---|---|---|---|
| 2016-12-20 - 2017-01-31 | +1.1% (+5.6%) | -0.9% (+3.6%) | +1.5% (+6.6%) | -0.6% (+2.9%) | +1.1% (+4.8%) | +4.5% | +0.5% | +0.1% |
| 2017-12-20 - 2018-01-31 | -3.7% (-3.1%) | +3.3% (+3.9%) | +1.6% (+5.8%) | -0.6% (-3.9%) | -2.5% (-3.0%) | +0.6% | +5.6% | +0.2% |
| 2018-12-20 - 2019-01-31 | +3.2% (+15.2%) | -0.5% (+11.6%) | +2.7% (+18.5%) | +0.6% (+6.6%) | +4.6% (+13.8%) | +12.0% | +9.8% | +0.3% |
| 2019-12-20 - 2020-01-31 | -0.1% (+1.6%) | -3.2% (-1.5%) | -0.7% (-0.7%) | -0.2% (+2.9%) | -0.4% (+0.8%) | +1.8% | +0.3% | +0.2% |
| 2020-12-21 - 2021-01-29 | +1.3% (+3.4%) | +0.5% (+2.6%) | -0.1% (+2.2%) | +0.8% (+3.7%) | +1.4% (+2.3%) | +2.1% | +0.6% | +0.0% |
| 2021-12-20 - 2022-01-31 | -0.4% (-2.8%) | +10.0% (+7.6%) | +0.7% (+1.3%) | +1.2% (-6.0%) | +1.4% (-3.8%) | -2.4% | -1.1% | +0.0% |
| 2022-12-20 - 2023-01-31 | -4.0% (+4.2%) | +0.5% (+8.7%) | -2.8% (+5.7%) | +0.2% (+6.7%) | -3.5% (+4.8%) | +8.2% | +6.8% | +0.5% |
| 2023-12-20 - 2024-01-31 | -0.5% (+2.0%) | +0.9% (+3.4%) | +0.1% (+2.3%) | -0.1% (+1.6%) | +0.3% (+1.8%) | +2.5% | +3.1% | +0.6% |
| 2024-12-20 - 2025-01-31 | +1.3% (+4.8%) | -0.0% (+3.5%) | +0.8% (+5.6%) | -0.7% (+2.2%) | +0.6% (+3.8%) | +3.5% | +1.8% | +0.5% |
| 2025-12-19 - 2026-01-30 | -0.2% (+3.3%) | -2.1% (+1.4%) | -1.1% (+4.0%) | +1.0% (+3.5%) | +0.1% (+2.9%) | +3.5% | +1.7% | +0.4% |

Each rule's cell: net return minus its basket (V3: equity basket; V4: muni basket), then the net return in brackets. The basket, SPY and T-bill columns use V1's dates (V5 enters on the last day of December).

| Year-end | V1 widening vs own NAV | V2 widest vs own NAV | V3 widening vs own NAV | V4 widening vs own NAV | V5 widening vs own NAV |
|---|---|---|---|---|---|
| 2016/17 | +2.0% | +1.8% | +2.2% | +1.4% | +1.6% |
| 2017/18 | -3.0% | -0.6% | +0.2% | -3.6% | -2.4% |
| 2018/19 | +9.3% | +5.0% | +7.5% | +5.7% | +7.4% |
| 2019/20 | +0.2% | -0.1% | +1.1% | -0.0% | +0.4% |
| 2020/21 | +0.9% | -1.2% | -0.2% | +1.4% | +0.7% |
| 2021/22 | -0.8% | +0.9% | +2.6% | -2.1% | +0.8% |
| 2022/23 | +0.4% | +2.4% | -0.9% | +3.2% | -0.5% |
| 2023/24 | +1.4% | +1.1% | +1.9% | +1.1% | +2.4% |
| 2024/25 | +3.3% | +1.1% | +3.4% | +1.2% | +3.5% |
| 2025/26 | +1.3% | -0.1% | +1.0% | +2.3% | +1.8% |

## 3. Dollars on $2,000 (test)

| Rule | per $2,000 trade (average) | basket, same weeks | SPY, same weeks | 10 trades summed | account: trade weeks + T-bills otherwise | account: basket weeks + T-bills | account: SPY weeks + T-bills | SPY held all along |
|---|---|---|---|---|---|---|---|---|
| V1 widening, all CEFs | $+68 | $+73 | $+58 | $+685 | $3,368 | $3,452 | $3,224 | $7,061 |
| V2 widest, all CEFs | $+90 | $+73 | $+58 | $+897 | $3,747 | $3,452 | $3,224 | $7,061 |
| V3 widening, equity CEFs | $+103 | $+97 | $+58 | $+1,025 | $3,966 | $3,871 | $3,224 | $7,061 |
| V4 widening, muni CEFs | $+40 | $+37 | $+58 | $+403 | $2,947 | $2,898 | $3,224 | $7,061 |
| V5 widening, entry last day of Dec | $+56 | $+50 | $+42 | $+564 | $3,200 | $3,115 | $2,997 | $7,151 |

Accounts run from the first entry to the last exit (dates in results.json, `span`); outside the trade weeks the money earns T-bills.

## 4. In-sample year-ends (Jan 2003 - Jan 2016; nothing was chosen here)

| Rule | net per year-end | basket | own NAV | vs basket | P (bootstrap) | P (sign-flip) | vs own NAV | P (bootstrap) | P (sign-flip) | random share | years ahead of basket | pass? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| V1 widening, all CEFs | +4.69% | +3.85% | +0.89% | +0.84% | 0.0773 | 0.0952 | +3.80% | 0.0010 | 0.0001 | 0.0010 | 8 of 14 | no |
| V2 widest, all CEFs | +3.10% | +3.85% | +0.35% | -0.75% | 0.9053 | 0.8878 | +2.75% | 0.0247 | 0.0022 | 0.5157 | 6 of 14 | no |
| V3 widening, equity CEFs | +2.73% | +2.36% | +0.09% | +0.37% | 0.2351 | 0.2452 | +2.64% | 0.0077 | 0.0043 | 0.0055 | 6 of 14 | no |
| V4 widening, muni CEFs | +5.20% | +4.96% | +2.42% | +0.25% | 0.2523 | 0.4273 | +2.78% | 0.0063 | 0.0003 | 0.0005 | 7 of 14 | no |
| V5 widening, entry last day of Dec | +2.64% | +2.24% | -0.20% | +0.41% | 0.3113 | 0.3251 | +2.85% | 0.0042 | 0.0020 | 0.0030 | 8 of 14 | no |

Run at 2026-12-01 02:58:33 UTC.

| Year-end (entry - exit) | V1 widening | V2 widest | V3 widening | V4 widening | V5 widening | all-CEF basket | SPY | T-bills |
|---|---|---|---|---|---|---|---|---|
| 2002-12-20 - 2003-01-31 | -0.5% (+3.4%) | -1.8% (+2.1%) | -1.7% (+0.9%) | -0.5% (+2.2%) | -0.7% (+1.4%) | +3.9% | -4.4% | +0.1% |
| 2003-12-19 - 2004-01-30 | +1.4% (+5.0%) | +1.7% (+5.3%) | -0.2% (+5.0%) | +0.1% (+3.5%) | +0.7% (+2.8%) | +3.6% | +4.2% | +0.1% |
| 2004-12-20 - 2005-01-31 | +1.7% (+4.1%) | -1.8% (+0.6%) | +1.8% (+3.1%) | +0.1% (+3.3%) | +2.1% (+3.0%) | +2.4% | -1.1% | +0.3% |
| 2005-12-20 - 2006-01-31 | +2.9% (+8.6%) | +0.2% (+6.0%) | -0.0% (+7.2%) | +0.4% (+4.2%) | +3.1% (+7.6%) | +5.8% | +1.3% | +0.5% |
| 2006-12-20 - 2007-01-31 | +0.2% (+1.9%) | -0.2% (+1.4%) | -1.3% (+0.0%) | +0.0% (+1.5%) | -1.3% (-0.4%) | +1.7% | +1.1% | +0.6% |
| 2007-12-20 - 2008-01-31 | +5.6% (+11.0%) | -2.3% (+3.1%) | +3.6% (+5.0%) | +0.9% (+9.0%) | +4.6% (+7.1%) | +5.4% | -5.9% | +0.3% |
| 2008-12-19 - 2009-01-30 | +1.3% (+14.6%) | +2.7% (+16.1%) | +3.7% (+7.4%) | +5.5% (+26.4%) | +1.6% (+9.2%) | +13.4% | -6.1% | +0.0% |
| 2009-12-21 - 2010-01-29 | -0.3% (-0.0%) | -1.3% (-1.0%) | +1.3% (-2.3%) | +0.1% (+3.0%) | -2.0% (-2.6%) | +0.3% | -3.5% | +0.0% |
| 2010-12-20 - 2011-01-31 | -0.4% (+2.4%) | +0.5% (+3.3%) | -1.7% (+1.6%) | -0.7% (-0.4%) | +0.0% (+0.5%) | +2.8% | +3.3% | +0.0% |
| 2011-12-20 - 2012-01-31 | +4.3% (+12.1%) | +0.9% (+8.7%) | +1.9% (+11.9%) | -0.1% (+6.0%) | +6.5% (+13.0%) | +7.8% | +6.0% | +0.0% |
| 2012-12-20 - 2013-01-31 | +0.6% (+5.4%) | +1.8% (+6.5%) | -0.1% (+7.1%) | -0.3% (+2.3%) | +0.1% (+5.0%) | +4.7% | +3.9% | +0.0% |
| 2013-12-20 - 2014-01-31 | -2.1% (+0.2%) | -4.3% (-2.0%) | -2.8% (-3.0%) | -1.0% (+4.3%) | -1.9% (-0.7%) | +2.2% | -1.9% | +0.0% |
| 2014-12-19 - 2015-01-30 | -0.7% (+0.7%) | -2.2% (-0.7%) | +1.2% (-0.4%) | -0.1% (+5.1%) | -0.1% (+1.3%) | +1.4% | -3.4% | +0.0% |
| 2015-12-21 - 2016-01-29 | -2.3% (-3.7%) | -4.5% (-5.9%) | -0.4% (-5.1%) | -0.8% (+2.6%) | -7.1% (-10.2%) | -1.4% | -3.9% | +0.0% |

Each rule's cell: net return minus its basket (V3: equity basket; V4: muni basket), then the net return in brackets. The basket, SPY and T-bill columns use V1's dates (V5 enters on the last day of December).

| Year-end | V1 widening vs own NAV | V2 widest vs own NAV | V3 widening vs own NAV | V4 widening vs own NAV | V5 widening vs own NAV |
|---|---|---|---|---|---|
| 2002/03 | +3.2% | +3.5% | +3.4% | +2.1% | +2.0% |
| 2003/04 | +1.7% | +1.7% | -0.7% | +2.6% | +1.2% |
| 2004/05 | +2.9% | +0.4% | +2.4% | +1.4% | +1.9% |
| 2005/06 | +6.6% | +3.4% | +5.1% | +3.4% | +4.9% |
| 2006/07 | +2.3% | -0.0% | -0.1% | +2.1% | -0.2% |
| 2007/08 | +12.8% | +4.8% | +7.7% | +8.0% | +9.1% |
| 2008/09 | +12.8% | +18.4% | +12.2% | +13.5% | +11.2% |
| 2009/10 | +0.5% | +1.5% | -0.6% | +2.2% | +0.0% |
| 2010/11 | +0.6% | +1.3% | -0.2% | +0.7% | -0.6% |
| 2011/12 | +5.8% | +3.1% | +3.8% | -0.0% | +6.2% |
| 2012/13 | +2.3% | +2.1% | +2.8% | +1.2% | +2.8% |
| 2013/14 | +0.4% | -0.0% | +0.2% | -0.7% | -0.4% |
| 2014/15 | -0.4% | -0.3% | -0.7% | +1.7% | +1.6% |
| 2015/16 | +1.8% | -1.3% | +1.9% | +0.8% | -0.2% |

## 5. Placebo: the same rules in every month

**V1 widening, all CEFs, test (entries Dec 2016 - Oct 2026)** (entry nearest the 20th of the month, exit the last day of the next month; the December row is the rule itself)

| Entry month | windows | vs basket | vs own NAV | share ahead of basket | basket's median widening (15th of prior month to entry) | basket's median discount change (entry to exit) | basket price minus NAV return |
|---|---|---|---|---|---|---|---|
| Jan | 10 | -0.65% | +0.21% | 20% | +0.46% | -0.09% | +0.06% |
| Feb | 10 | -0.79% | -0.22% | 40% | +0.21% | -0.62% | -0.38% |
| Mar | 10 | +1.81% | +2.86% | 40% | -1.70% | +1.05% | +0.96% |
| Apr | 10 | +0.31% | +0.27% | 50% | +0.30% | +0.45% | +0.76% |
| May | 10 | -0.34% | +0.50% | 40% | +0.08% | +0.80% | +0.85% |
| Jun | 10 | +0.04% | +1.27% | 30% | +0.24% | +0.88% | +1.10% |
| Jul | 10 | -0.01% | +0.33% | 50% | +0.32% | +0.39% | +0.45% |
| Aug | 10 | -0.43% | -0.59% | 40% | +0.31% | -0.81% | -0.73% |
| Sep | 10 | -0.82% | -0.74% | 20% | -0.58% | -0.80% | -0.87% |
| Oct | 9 | +0.12% | +1.36% | 44% | -0.78% | +0.53% | +0.65% |
| Nov | 9 | +0.29% | +0.48% | 56% | +0.04% | -0.10% | +0.07% |
| Dec | 10 | -0.22% | +1.51% | 40% | -0.13% | +0.99% | +1.44% |

December ranks 7 of 12 by gain over the basket (other months' average -0.04%).

**V2 widest, all CEFs, test (entries Dec 2016 - Oct 2026)** (entry nearest the 20th of the month, exit the last day of the next month; the December row is the rule itself)

| Entry month | windows | vs basket | vs own NAV | share ahead of basket | basket's median widening (15th of prior month to entry) | basket's median discount change (entry to exit) | basket price minus NAV return |
|---|---|---|---|---|---|---|---|
| Jan | 10 | +0.11% | +0.28% | 60% | +0.46% | -0.09% | +0.06% |
| Feb | 10 | +0.27% | -1.18% | 30% | +0.21% | -0.62% | -0.38% |
| Mar | 10 | +1.05% | +1.71% | 50% | -1.70% | +1.05% | +0.96% |
| Apr | 10 | +0.84% | +0.31% | 50% | +0.30% | +0.45% | +0.76% |
| May | 10 | -1.28% | -0.24% | 30% | +0.08% | +0.80% | +0.85% |
| Jun | 10 | -1.41% | +0.12% | 50% | +0.24% | +0.88% | +1.10% |
| Jul | 10 | +0.36% | +0.58% | 60% | +0.32% | +0.39% | +0.45% |
| Aug | 10 | +0.99% | -0.30% | 90% | +0.31% | -0.81% | -0.73% |
| Sep | 10 | +0.10% | -1.70% | 50% | -0.58% | -0.80% | -0.87% |
| Oct | 9 | -0.52% | +0.60% | 22% | -0.78% | +0.53% | +0.65% |
| Nov | 9 | +0.04% | +0.25% | 44% | +0.04% | -0.10% | +0.07% |
| Dec | 10 | +0.85% | +1.02% | 50% | -0.13% | +0.99% | +1.44% |

December ranks 3 of 12 by gain over the basket (other months' average +0.05%).

**V1 widening, all CEFs, in-sample (entries Dec 2002 - Nov 2016)** (entry nearest the 20th of the month, exit the last day of the next month; the December row is the rule itself)

| Entry month | windows | vs basket | vs own NAV | share ahead of basket | basket's median widening (15th of prior month to entry) | basket's median discount change (entry to exit) | basket price minus NAV return |
|---|---|---|---|---|---|---|---|
| Jan | 14 | -0.05% | +1.02% | 43% | +1.84% | +0.37% | +0.51% |
| Feb | 14 | +0.52% | +0.56% | 50% | +0.16% | +0.31% | +0.56% |
| Mar | 14 | +1.60% | +1.31% | 57% | -0.50% | +0.38% | +0.43% |
| Apr | 14 | +0.43% | +0.41% | 57% | +0.20% | +0.18% | +0.31% |
| May | 14 | +0.94% | +0.52% | 64% | -0.34% | +0.29% | +0.37% |
| Jun | 14 | -0.03% | +0.21% | 43% | -0.10% | -0.37% | +0.09% |
| Jul | 14 | -0.52% | +0.45% | 43% | -0.37% | +0.19% | +0.25% |
| Aug | 14 | +0.16% | -0.05% | 57% | -0.02% | -0.34% | -0.37% |
| Sep | 14 | -0.20% | +0.28% | 43% | -0.29% | +0.26% | -0.05% |
| Oct | 14 | -1.00% | -0.66% | 21% | -0.01% | -0.48% | -0.61% |
| Nov | 14 | +0.59% | +3.61% | 64% | -0.75% | +0.92% | +1.75% |
| Dec | 14 | +0.84% | +3.80% | 57% | +0.05% | +2.06% | +2.56% |

December ranks 3 of 12 by gain over the basket (other months' average +0.22%).

**V2 widest, all CEFs, in-sample (entries Dec 2002 - Nov 2016)** (entry nearest the 20th of the month, exit the last day of the next month; the December row is the rule itself)

| Entry month | windows | vs basket | vs own NAV | share ahead of basket | basket's median widening (15th of prior month to entry) | basket's median discount change (entry to exit) | basket price minus NAV return |
|---|---|---|---|---|---|---|---|
| Jan | 14 | -0.53% | +0.24% | 57% | +1.84% | +0.37% | +0.51% |
| Feb | 14 | +0.36% | +0.13% | 57% | +0.16% | +0.31% | +0.56% |
| Mar | 14 | +1.26% | +0.66% | 50% | -0.50% | +0.38% | +0.43% |
| Apr | 14 | -0.29% | +0.03% | 36% | +0.20% | +0.18% | +0.31% |
| May | 14 | +0.14% | +0.24% | 50% | -0.34% | +0.29% | +0.37% |
| Jun | 14 | +0.08% | -0.05% | 50% | -0.10% | -0.37% | +0.09% |
| Jul | 14 | -0.74% | +0.24% | 36% | -0.37% | +0.19% | +0.25% |
| Aug | 14 | +0.12% | +0.06% | 50% | -0.02% | -0.34% | -0.37% |
| Sep | 14 | +0.24% | +0.75% | 57% | -0.29% | +0.26% | -0.05% |
| Oct | 14 | +0.37% | -0.63% | 57% | -0.01% | -0.48% | -0.61% |
| Nov | 14 | +3.26% | +4.29% | 71% | -0.75% | +0.92% | +1.75% |
| Dec | 14 | -0.75% | +2.75% | 43% | +0.05% | +2.06% | +2.56% |

December ranks 12 of 12 by gain over the basket (other months' average +0.39%).

## 6. The discount from November to February, by year

Median discount of the funds eligible at the Dec ~20 entry, all CEFs (points; widening = Nov 15 to the day before entry; narrowing = the day before entry to the last day of January):

| Year-end | funds | Nov 1 | Nov 15 | Dec 1 | day before entry | last Dec | Jan 15 | last Jan | last Feb | widening (median fund) | narrowing (median fund) | share narrower |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2002/03 | 65 | -7.4% | -8.9% | -7.2% | -8.3% | -6.9% | -7.3% | -5.6% | -6.3% | -0.58% | +2.71% | 94% |
| 2003/04 | 97 | -3.2% | -4.0% | -3.7% | -4.1% | -3.7% | -3.6% | -3.2% | -3.1% | -0.06% | +1.50% | 72% |
| 2004/05 | 129 | -4.0% | -4.8% | -5.3% | -6.8% | -6.0% | -5.4% | -5.1% | -5.2% | -1.11% | +1.38% | 77% |
| 2005/06 | 153 | -7.0% | -8.0% | -9.0% | -9.8% | -8.6% | -6.6% | -5.9% | -5.1% | -0.96% | +2.56% | 84% |
| 2006/07 | 159 | -4.1% | -4.0% | -3.2% | -3.1% | -2.5% | -1.9% | -1.7% | -2.5% | +0.87% | +1.34% | 77% |
| 2007/08 | 190 | -9.7% | -11.9% | -10.5% | -11.8% | -10.0% | -6.4% | -5.4% | -5.8% | +0.25% | +5.38% | 96% |
| 2008/09 | 191 | -9.9% | -13.9% | -16.2% | -15.6% | -12.7% | -9.3% | -6.4% | -9.7% | -1.72% | +9.47% | 96% |
| 2009/10 | 198 | -6.2% | -6.3% | -4.7% | -4.7% | -4.3% | -3.8% | -4.2% | -2.6% | +1.32% | +0.40% | 58% |
| 2010/11 | 209 | -1.3% | -5.2% | -2.1% | -3.3% | -3.6% | -4.8% | -3.8% | -4.4% | +0.18% | -0.23% | 46% |
| 2011/12 | 219 | -4.1% | -3.9% | -2.9% | -3.0% | -2.8% | -2.8% | -1.8% | -0.9% | -0.18% | +1.99% | 80% |
| 2012/13 | 229 | +0.4% | -4.6% | -0.8% | -2.2% | -2.3% | -0.6% | -0.4% | -1.6% | +2.07% | +1.91% | 87% |
| 2013/14 | 246 | -0.0% | -0.0% | -0.0% | -0.0% | +0.0% | -0.0% | -0.0% | -0.0% | -0.00% | +0.00% | 54% |
| 2014/15 | 252 | -8.7% | -8.8% | -8.7% | -8.8% | -8.7% | -8.7% | -8.4% | -8.2% | -0.07% | +0.69% | 63% |
| 2015/16 | 255 | -9.8% | -10.5% | -10.0% | -9.5% | -9.2% | -11.0% | -9.8% | -8.5% | +0.64% | -0.20% | 47% |
| 2016/17 | 259 | -8.1% | -8.8% | -7.9% | -7.5% | -7.6% | -6.7% | -5.8% | -6.1% | +1.22% | +1.60% | 86% |
| 2017/18 | 269 | -5.0% | -6.7% | -6.4% | -6.3% | -5.9% | -6.0% | -7.5% | -7.3% | +0.47% | -1.11% | 26% |
| 2018/19 | 273 | -9.8% | -9.8% | -9.7% | -12.2% | -11.3% | -9.0% | -8.2% | -7.6% | -2.06% | +3.83% | 96% |
| 2019/20 | 274 | -5.4% | -5.2% | -4.9% | -4.9% | -4.5% | -4.2% | -4.1% | -8.1% | -0.05% | +0.69% | 69% |
| 2020/21 | 282 | -9.7% | -8.1% | -7.1% | -7.4% | -6.4% | -7.2% | -6.9% | -5.4% | +1.56% | +0.23% | 55% |
| 2021/22 | 294 | -1.6% | -0.7% | -1.7% | -1.7% | -1.2% | -2.4% | -3.9% | -5.6% | -0.93% | -1.40% | 32% |
| 2022/23 | 305 | -8.1% | -8.0% | -7.4% | -9.4% | -9.1% | -8.6% | -7.2% | -7.6% | -0.85% | +2.38% | 85% |
| 2023/24 | 309 | -11.7% | -11.2% | -10.5% | -10.7% | -11.4% | -10.3% | -9.4% | -9.6% | +0.41% | +0.78% | 67% |
| 2024/25 | 310 | -5.8% | -6.4% | -5.6% | -7.7% | -7.3% | -5.8% | -5.7% | -5.4% | -0.70% | +1.84% | 82% |
| 2025/26 | 312 | -5.6% | -6.0% | -6.3% | -6.6% | -6.2% | -5.9% | -5.5% | -5.5% | -0.42% | +1.05% | 79% |

**In-sample (Jan 2003 - Jan 2016) averages by type**

| Type | Nov 1 | Nov 15 | Dec 1 | day before entry | last Dec | Jan 15 | last Jan | last Feb | widening | narrowing | years widened | years narrowed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all | -5.3% | -6.8% | -6.0% | -6.5% | -5.8% | -5.2% | -4.4% | -4.6% | +0.05% | +2.06% | 8 of 14 | 12 of 14 |
| equity | -8.3% | -9.1% | -8.5% | -8.8% | -8.2% | -7.4% | -7.3% | -7.8% | -0.07% | +1.55% | 7 of 14 | 9 of 14 |
| muni | -3.8% | -4.9% | -4.5% | -5.3% | -4.6% | -4.1% | -3.0% | -3.1% | +0.04% | +2.16% | 8 of 14 | 12 of 14 |
| bond | -5.1% | -6.3% | -5.1% | -5.2% | -4.6% | -3.8% | -3.1% | -3.1% | +0.71% | +2.34% | 5 of 14 | 13 of 14 |

**Test (Jan 2017 - Jan 2026) averages by type**

| Type | Nov 1 | Nov 15 | Dec 1 | day before entry | last Dec | Jan 15 | last Jan | last Feb | widening | narrowing | years widened | years narrowed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all | -7.1% | -7.1% | -6.8% | -7.5% | -7.1% | -6.6% | -6.4% | -6.8% | -0.13% | +0.99% | 6 of 10 | 8 of 10 |
| equity | -8.2% | -8.5% | -7.9% | -8.6% | -8.5% | -7.9% | -7.9% | -7.8% | +0.10% | +0.89% | 4 of 10 | 7 of 10 |
| muni | -7.6% | -7.3% | -7.2% | -7.7% | -7.4% | -6.9% | -6.7% | -7.2% | -0.24% | +0.63% | 6 of 10 | 8 of 10 |
| bond | -6.4% | -6.6% | -6.3% | -6.8% | -6.3% | -6.1% | -5.6% | -6.1% | -0.34% | +1.19% | 6 of 10 | 8 of 10 |

## 7. Round8/cef's rule 3 by calendar month

Rebuilt on this panel: test +16.3% a year, +9.99% a year over the basket (P 0.0019); published: +16.3%, +9.99% (P 0.0019).

| Holding month | test: months | test: gain over basket (sum) | test: average month | test: gain over own NAV (sum) | fit: months | fit: gain over basket (sum) | fit: average month | fit: gain over own NAV (sum) |
|---|---|---|---|---|---|---|---|---|
| Jan | 10 | +21.5% | +2.15% | +14.3% | 13 | -12.2% | -0.94% | +19.8% |
| Feb | 10 | +7.8% | +0.78% | +4.2% | 14 | +6.6% | +0.47% | -4.3% |
| Mar | 10 | +6.6% | +0.66% | -6.3% | 14 | +15.3% | +1.09% | +4.6% |
| Apr | 10 | +30.4% | +3.04% | +6.8% | 14 | +19.8% | +1.42% | +6.9% |
| May | 10 | +11.7% | +1.17% | +6.6% | 14 | +5.8% | +0.41% | +7.6% |
| Jun | 10 | -3.0% | -0.30% | -0.7% | 14 | -3.4% | -0.24% | +3.6% |
| Jul | 10 | -3.5% | -0.35% | +1.9% | 14 | +9.1% | +0.65% | +2.8% |
| Aug | 10 | +9.6% | +0.96% | +10.3% | 14 | -6.4% | -0.46% | +1.0% |
| Sep | 10 | +9.5% | +0.95% | -0.5% | 14 | +5.8% | +0.42% | +3.4% |
| Oct | 10 | +2.9% | +0.29% | -3.7% | 14 | +22.9% | +1.63% | +22.8% |
| Nov | 10 | +1.9% | +0.19% | +9.8% | 14 | +9.4% | +0.67% | -7.2% |
| Dec | 9 | +3.7% | +0.41% | +4.5% | 14 | +32.8% | +2.35% | +27.6% |

- test: December + January gave 25% of rule 3's gain over the basket (+25.2% of +99.1%, summed monthly gaps) against 16% if spread evenly; average Dec/Jan month +1.32% against +0.74% in other months. Over own NAV: 40% of the gain.
- fit: December + January gave 20% of rule 3's gain over the basket (+20.6% of +105.5%, summed monthly gaps) against 16% if spread evenly; average Dec/Jan month +0.76% against +0.61% in other months. Over own NAV: 54% of the gain.

Overlap of each rule's test picks with rule 3's end-of-December picks (funds in common, of 10): V1 widening, all CEFs: 0.0 on average; V2 widest, all CEFs: 8.1 on average; V3 widening, equity CEFs: 0.7 on average; V4 widening, muni CEFs: 0.0 on average; V5 widening, entry last day of Dec: 0.3 on average

## 8. The picks (test)

**V1 widening, all CEFs**

- 2016-12-20: KYN -1% (-6%), GGN -7% (-6%), THW -8% (-5%), SBI -6% (-5%), GNT -5% (-4%), UTF -12% (-3%), HQH -5% (-3%), IGI -1% (-3%), BST -10% (-3%), RQI -12% (-3%)
- 2017-12-20: NCA -2% (-4%), MUC -7% (-3%), MQY -3% (-3%), NIM -5% (-3%), NMS -2% (-3%), NNY -4% (-3%), PMM -7% (-2%), NAC -8% (-2%), GNT -5% (-2%), NAN -8% (-2%)
- 2018-12-20: HFRO -11% (-12%), BTO -6% (-10%), BSL -8% (-10%), ACV -4% (-9%), ACP -13% (-8%), CHY -9% (-8%), DBL -7% (-8%), PFO -2% (-8%), KIO -15% (-7%), BME -3% (-7%)
- 2019-12-20: DSM -4% (-6%), DSL -0% (-5%), UTF -6% (-5%), BGH -6% (-4%), MMU -3% (-3%), VLT -10% (-3%), DHY -3% (-3%), NUW -2% (-3%), EOI -1% (-3%), RA -6% (-2%)
- 2020-12-21: DSL -7% (-6%), CCD -8% (-5%), NMI -2% (-4%), LEO -3% (-3%), BGR -14% (-3%), RMM -10% (-2%), PMM -4% (-2%), NMCO -8% (-2%), NBH -2% (-2%), EOT -5% (-2%)
- 2021-12-20: VCV -2% (-8%), DHF -6% (-7%), BGX -6% (-6%), HIX -2% (-6%), VLT -5% (-5%), VGI -5% (-5%), HYT -2% (-5%), EVF -4% (-5%), NXP -4% (-5%), PAI -1% (-5%)
- 2022-12-20: BBN -3% (-11%), GLO -8% (-7%), NAZ -10% (-7%), GLV -7% (-6%), GUG -13% (-5%), BIT -2% (-5%), ETX -6% (-5%), JHI -9% (-5%), NMCO -8% (-5%), JPC -9% (-5%)
- 2023-12-20: SRV -8% (-6%), UTF -5% (-5%), BTO -1% (-5%), FINS -13% (-5%), BMN -8% (-4%), VBF -6% (-4%), GAB -2% (-4%), NKX -14% (-4%), PSF -4% (-4%), NDMO -9% (-4%)
- 2024-12-20: ACP -9% (-8%), OIA -6% (-8%), MUA -4% (-7%), IDE -11% (-7%), MMD -10% (-7%), SPE -15% (-7%), NXG -8% (-7%), BDJ -9% (-5%), IFN -13% (-5%), PCF -10% (-5%)
- 2025-12-19: IGR -4% (-5%), DMO -4% (-5%), NDMO -4% (-5%), SRV -4% (-5%), PIM -7% (-5%), HYT -7% (-5%), ERH -9% (-4%), FRA -4% (-4%), NPCT -9% (-4%), ARDC -7% (-3%)

**V2 widest, all CEFs**

- 2016-12-20: GAM -18%, GLO -18%, GDL -18%, AWP -17%, RGT -17%, CAF -17%, ADX -16%, USA -16%, AOD -16%, TY -16%
- 2017-12-20: CAF -16%, GAM -16%, GDL -15%, PEO -15%, ADX -14%, GGZ -14%, RGT -14%, PGZ -14%, VPV -13%, BWG -13%
- 2018-12-20: GGZ -21%, GDL -19%, BWG -18%, IGR -18%, JRI -18%, NHS -18%, PEO -17%, CEV -17%, ISD -17%, EMD -17%
- 2019-12-20: HGLB -21%, GDL -17%, GGZ -15%, SWZ -14%, GAM -14%, PEO -14%, CEE -14%, IIF -14%, BWG -13%, SOR -13%
- 2020-12-21: HGLB -33%, SRV -23%, EMO -23%, NML -22%, TYG -22%, HFRO -21%, GDL -20%, PGZ -18%, PEO -17%, GGZ -16%
- 2021-12-20: TYG -22%, NML -21%, EMO -20%, MXE -20%, HGLB -19%, HFRO -18%, SRV -17%, IIF -16%, GAM -16%, CEE -16%
- 2022-12-20: HFRO -26%, NXG -21%, HGLB -21%, NBXG -21%, GDL -21%, BSTZ -19%, ECAT -19%, TYG -18%, MEGI -18%, CAF -18%
- 2023-12-20: DMA -43%, HFRO -36%, HGLB -29%, BSTZ -20%, STEW -20%, GRX -19%, IIF -19%, TYG -19%, NBXG -19%, GAM -18%
- 2024-12-20: HFRO -58%, HGLB -39%, STEW -23%, CAF -19%, IIF -17%, TDF -17%, GF -15%, SPE -15%, KF -15%, EMF -15%
- 2025-12-19: HFRO -47%, HGLB -26%, STEW -20%, FSCO -15%, BTX -15%, RGT -15%, XFLT -14%, PCF -14%, TDF -13%, NBXG -13%

## 9. Survivorship: funds here against the census

| Year-end | eligible CEFs here | census: listed CEFs alive then (existed in 2016) | of those in this study's list |
|---|---|---|---|
| 2016/17 | 259 | 521 | 284 |
| 2017/18 | 269 | 510 | 284 |
| 2018/19 | 273 | 477 | 284 |
| 2019/20 | 274 | 459 | 284 |
| 2020/21 | 282 | 444 | 284 |
| 2021/22 | 294 | 403 | 284 |
| 2022/23 | 305 | 394 | 284 |
| 2023/24 | 309 | 380 | 284 |
| 2024/25 | 310 | 357 | 284 |
| 2025/26 | 312 | 339 | 284 |

The census (round8/cefevents) starts from funds that filed reports in 2016, so funds launched later are not in its count, and funds that died before 2017 are in neither list.

## 10. Checks run after the score (not part of the bar)

**NAV data fault.** On a normal day 0.3% of funds show a NAV equal to their market price. On these days far more did (Nasdaq's NAV symbols carried the price, so the discount reads 0):

- 2013-10-08 to 2014-05-16: 153 trading day(s), up to 71% of funds
- 2014-05-23 to 2014-06-19: 19 trading day(s), up to 69% of funds
- 2021-12-06 to 2021-12-06: 1 trading day(s), up to 12% of funds

Rule dates inside the fault: 2013 near20: 2013-11-15, 2013-12-19, 2013-12-20, 2014-01-31; 2013 last: 2013-11-15, 2013-12-30, 2013-12-31, 2014-01-31. No test date is touched. round8/cef used the same Nasdaq data, so its 2013-14 months (fit period) had the same fault.

In-sample results without year-end 2013/14 (13 year-ends):

| Rule | vs basket | P | vs own NAV | P | random share |
|---|---|---|---|---|---|
| V1 widening, all CEFs | +1.07% | 0.0361 | +4.07% | 0.0007 | 0.0005 |
| V2 widest, all CEFs | -0.48% | 0.8084 | +2.96% | 0.0244 | 0.3003 |
| V3 widening, equity CEFs | +0.61% | 0.1056 | +2.82% | 0.0061 | 0.0020 |
| V4 widening, muni CEFs | +0.34% | 0.2224 | +3.05% | 0.0040 | 0.0005 |
| V5 widening, entry last day of Dec | +0.59% | 0.2589 | +3.09% | 0.0030 | 0.0010 |

In-sample discount path without 2013/14, all CEFs: widening Nov 15 to Dec ~19 +0.05% (wider in 7 of 13 years), narrowing to the end of January +2.22% (narrower in 11 of 13).

**The all-CEF basket against SPY over the same test weeks** (Dec ~20 to Jan 31, no costs): +0.73% per year-end, ahead in 7 of 10 (P 0.1656); the basket's price beat its own NAV by +1.44% on average. Not one of the five rules; information only.

**Rule 3 in the test Januaries:** +2.15% a month over the basket on average, positive in 8 of 10 (P 0.0326); without its best January (Jan 2022, +10.5%) +1.22%.

## 11. Data checks (round8/cef's prepare.py on this study's downloads)

Funds 322; days ['2000-01-03', '2026-11-25', 6766]; price splice {'same scale': 298, 'rescaled': 16, 'no yahoo': 0, 'no overlap': 0, 'no nasdaq': 0, 'bad ratio': 8}; distribution source {'yahoo': 322, 'nav-derived (no Yahoo dividends)': 0}; funds with a price before 2014 262; NAV dating (median correlation of NAV changes with SPY at lags -1, 0, +1) {'-1': -0.08, '0': 0.747, '1': -0.037}.

