# Short-VIX study: all tables

Scored years: base close 2016-12-30 to 2026-11-27 (2490 trading days, 119 months). Costs: 0.15% a side for the VIX funds, 0.06% for SPY. Bar: P < 0.0125 (k = 4). Frozen: c = 0.90; sleeve rule H3.

## 1. The four tests (2017 - Nov 2026)

| Strategy | $2,000 became | Yearly | Volatility | Sharpe | Worst fall | Worst day | Worst month | Time in fund | Switches a year |
|---|---|---|---|---|---|---|---|---|---|
| SPY (hold) | $7,586 | +14.4% | 15% | 0.79 | -34% | -11% (2020-03-16) | -12% (2020-03) | - | - |
| H1 SVXY always | $1,147 | -5.5% | 44% | 0.26 | -95% | -83% (2018-02-06) | -90% (2018-02) | - | - |
| H2 SVXY when VIX < VIX3M | $3,930 | +7.1% | 34% | 0.31 | -62% | -32% (2018-02-05) | -40% (2018-02) | 92% | 11.6 |
| H3 SVXY when VIX/VIX3M < 0.90 | $2,273 | +1.3% | 25% | 0.08 | -54% | -18% (2017-05-17) | -31% (2017-08) | 60% | 25.8 |
| H4 10% H3 rule + 90% SPY | $6,922 | +13.4% | 15% | 0.75 | -31% | -10% (2020-03-16) | -11% (2020-03) | 60% | 25.8 |

| Test | Beat on return? (vs) | P return | Sharpe vs SPY | P Sharpe | P random timing (random median / 95th Sharpe) | Verdict |
|---|---|---|---|---|---|---|
| H1 SVXY always | -19.8% a year (SPY) | 0.838 | -0.53 | 0.957 | - | **worse** |
| H2 SVXY when VIX < VIX3M | -7.3% a year (SPY) | 0.766 | -0.48 | 0.936 | 0.124 (0.19 / 0.45) | **worse** |
| H3 SVXY when VIX/VIX3M < 0.90 | -13.1% a year (SPY) | 0.959 | -0.71 | 0.963 | 0.518 (0.09 / 0.62) | **worse** |
| H4 10% H3 rule + 90% SPY | -0.6% a year (96% SPY mix (+14.0%)) | 0.764 | -0.04 | 0.738 | 0.270 (0.72 / 0.82) | **safer for less** |

## 2. The blowup days and months

| Strategy | Feb 5, 2018 | Feb 6, 2018 | Feb 1-9, 2018 | Feb 2018 | Feb 20 - Mar 31, 2020 | Mar 2020 | Aug 5, 2024 | Aug 1-9, 2024 | Apr 1-10, 2025 |
|---|---|---|---|---|---|---|---|---|---|
| SPY (hold) | -4% | +2% | -7% | -4% | -23% | -12% | -3% | -3% | -6% |
| H1 SVXY always | -32% | -83% | -91% | -90% | -54% | -39% | -21% | -18% | -25% |
| H2 SVXY when VIX < VIX3M | -32% | -0% | -39% | -40% | -18% | +0% | -21% | -34% | -13% |
| H3 SVXY when VIX/VIX3M < 0.90 | +0% | +0% | +0% | +0% | -0% | +0% | +0% | +0% | +0% |
| H4 10% H3 rule + 90% SPY | -4% | +2% | -7% | -3% | -21% | -11% | -3% | -3% | -6% |

VIX / VIX3M at the close (the signal; the trade follows at the next close): 2018-02-01 0.915; 2018-02-02 1.016; 2018-02-05 1.327; 2020-02-21 0.970; 2020-02-24 1.142; 2024-08-01 0.971; 2024-08-02 1.002; 2024-08-05 1.144; 2025-04-02 1.003; 2025-04-03 1.096; 2025-04-04 1.234.

## 3. Every blowup episode (SVXY closes 10% or more down; days < 10 trading days apart grouped)

| Episode | Blowup days | SVXY worst day | SVXY over the episode | H2 | H3 | H4 (10% sleeve) | F1 < F2 |
|---|---|---|---|---|---|---|---|
| 2017-05-17 | 1 | -18% | -18% | caught (-18%) | caught (-18%) | caught (-4%) | caught (-18%) |
| 2017-08-10 to 2017-08-17 | 2 | -17% | -21% | caught (-21%) | caught (-31%) | caught (-4%) | caught (-31%) |
| 2018-02-02 to 2018-02-08 | 4 | -83% | -92% | partly caught (-41%) | dodged (+0%) | dodged (-8%) | partly caught (-41%) |
| 2020-03-09 to 2020-03-16 | 3 | -20% | -36% | dodged (+0%) | dodged (+0%) | dodged (-17%) | dodged (+0%) |
| 2020-06-11 | 1 | -17% | -17% | caught (-17%) | dodged (+0%) | dodged (-5%) | caught (-17%) |
| 2021-01-27 | 1 | -11% | -11% | caught (-11%) | caught (-11%) | caught (-3%) | caught (-11%) |
| 2021-11-26 | 1 | -13% | -13% | caught (-13%) | caught (-13%) | caught (-3%) | caught (-13%) |
| 2024-08-02 to 2024-08-05 | 2 | -21% | -31% | caught (-31%) | dodged (+0%) | dodged (-4%) | caught (-31%) |
| 2024-09-03 | 1 | -10% | -10% | caught (-10%) | caught (-10%) | caught (-3%) | caught (-10%) |
| 2025-04-03 | 1 | -12% | -12% | caught (-13%) | dodged (+0%) | dodged (-4%) | dodged (+0%) |
| 2026-11-05 | 1 | -15% | -15% | caught (-15%) | dodged (+0%) | dodged (-4%) | dodged (+0%) |

Counts (dodged / partly caught / caught): H1 0 / 0 / 11; H2 1 / 1 / 9; H3 6 / 0 / 5; H4 6 / 0 / 5; F1<F2 3 / 1 / 7.

## 4. Gap risk (SVXY's open against the previous close)

| Date | Gap at the open | Close to close | H2 in? | H3 in? |
|---|---|---|---|---|
| 2018-02-06 | -84% | -83% | no | no |
| 2024-08-05 | -21% | -21% | yes | no |
| 2020-03-09 | -18% | -12% | no | no |
| 2020-03-16 | -13% | -20% | no | no |
| 2020-03-06 | -9% | -5% | no | no |
| 2020-03-12 | -9% | -12% | no | no |
| 2025-04-03 | -8% | -12% | yes | no |
| 2020-02-24 | -8% | -9% | yes | no |

Days with a gap worse than -5%: 0.9% of days.
- **H2:** in on 13 of 18 blowup days; on 3 of them the signal had already turned at the close before (the one-day lag), on 10 there was no warning at all. Worst gap while in: -21%. Worst days while in: 2018-02-05 -32%, 2024-08-05 -21%, 2017-05-17 -18%, 2020-06-11 -17%, 2017-08-17 -17%.
- **H3:** in on 6 of 18 blowup days; on 0 of them the signal had already turned at the close before (the one-day lag), on 6 there was no warning at all. Worst gap while in: -7%. Worst days while in: 2017-05-17 -18%, 2017-08-17 -17%, 2017-08-10 -14%, 2021-11-26 -13%, 2021-01-27 -11%.

## 5. Calendar years

| Strategy | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|---|---|---|
| SPY (hold) | +22% | -5% | +31% | +18% | +29% | -18% | +26% | +25% | +18% | +8% |
| H1 SVXY always | +181% | -92% | +54% | -36% | +49% | -5% | +76% | -3% | +11% | -6% |
| H2 SVXY when VIX < VIX3M | +165% | -59% | +40% | -2% | +58% | -24% | +76% | -36% | +12% | -15% |
| H3 SVXY when VIX/VIX3M < 0.90 | +94% | -3% | -14% | +2% | -12% | -22% | +40% | -30% | +10% | -7% |
| H4 10% H3 rule + 90% SPY | +29% | -4% | +26% | +17% | +24% | -18% | +28% | +18% | +17% | +6% |
| SVXY when front future < second future | +138% | -54% | +19% | -11% | +43% | -30% | +63% | -31% | +14% | -14% |
| Simulated constant -1x (XIV-like, never closed), always | +189% | -67% | +117% | -70% | +91% | -17% | +186% | -25% | +2% | -22% |
| Simulated constant -1x, H2 filter | +173% | -69% | +81% | -7% | +126% | -43% | +186% | -64% | +17% | -31% |

## 6. Reported only (no verdict)

| Strategy | $2,000 became | Yearly | Volatility | Sharpe | Worst fall | Worst day | Worst month | Time in fund | Switches a year |
|---|---|---|---|---|---|---|---|---|---|
| SPY, costs x0 | $7,591 | +14.4% | 15% | 0.79 | -34% | -11% (2020-03-16) | -12% (2020-03) | - | - |
| H1, costs x0 | $1,149 | -5.4% | 44% | 0.26 | -95% | -83% (2018-02-06) | -90% (2018-02) | - | - |
| H2, costs x0 | $4,677 | +9.0% | 34% | 0.36 | -60% | -32% (2018-02-05) | -40% (2018-02) | 92% | 11.6 |
| H3, costs x0 | $3,338 | +5.3% | 25% | 0.23 | -39% | -18% (2017-05-17) | -30% (2017-08) | 60% | 25.8 |
| H4, costs x0 | $7,195 | +13.8% | 15% | 0.78 | -31% | -10% (2020-03-16) | -11% (2020-03) | - | - |
| SPY, costs x3 | $7,577 | +14.4% | 15% | 0.79 | -34% | -11% (2020-03-16) | -12% (2020-03) | - | - |
| H1, costs x3 | $1,143 | -5.5% | 44% | 0.26 | -95% | -83% (2018-02-06) | -90% (2018-02) | - | - |
| H2, costs x3 | $2,772 | +3.3% | 35% | 0.21 | -66% | -32% (2018-02-05) | -41% (2018-02) | 92% | 11.6 |
| H3, costs x3 | $1,052 | -6.3% | 26% | -0.21 | -75% | -18% (2017-05-17) | -32% (2017-08) | 60% | 25.8 |
| H4, costs x3 | $6,409 | +12.5% | 15% | 0.70 | -31% | -10% (2020-03-16) | -11% (2020-03) | - | - |
| SVXY when VIX/VIX3M < 0.80 | $2,807 | +3.5% | 7% | 0.17 | -18% | -6% (2017-09-05) | -6% (2017-08) | 8% | 11.7 |
| SVXY when VIX/VIX3M < 0.85 | $2,189 | +0.9% | 19% | 0.01 | -50% | -18% (2017-05-17) | -22% (2017-08) | 32% | 30.6 |
| SVXY when VIX/VIX3M < 0.90 | $2,273 | +1.3% | 25% | 0.08 | -54% | -18% (2017-05-17) | -31% (2017-08) | 60% | 25.8 |
| SVXY when VIX/VIX3M < 0.95 | $1,636 | -2.0% | 32% | 0.04 | -70% | -32% (2018-02-05) | -46% (2018-02) | 79% | 21.1 |
| H2, traded at the signal's own close (upper bound) | $10,471 | +18.2% | 30% | 0.63 | -44% | -18% (2017-05-17) | -19% (2019-08) | 92% | 11.6 |
| H3, traded at the signal's own close (upper bound) | $2,393 | +1.8% | 25% | 0.10 | -48% | -18% (2017-05-17) | -25% (2017-08) | 59% | 25.8 |
| SVXY when front future < second future | $2,544 | +2.5% | 34% | 0.18 | -67% | -32% (2018-02-05) | -45% (2018-02) | 84% | 14.0 |
| Simulated constant -1x (XIV-like, never closed), always | $3,339 | +5.3% | 64% | 0.41 | -92% | -42% (2024-08-05) | -68% (2020-03) | - | - |
| Simulated constant -1x, H2 filter | $3,083 | +4.5% | 59% | 0.35 | -85% | -42% (2024-08-05) | -51% (2024-08) | 92% | 11.6 |
| Simulated constant -1x, H3 filter | $1,655 | -1.9% | 40% | 0.10 | -72% | -26% (2021-11-26) | -32% (2024-12) | 60% | 25.8 |
| SPY, Mar 2018 on | $6,124 | +13.7% | 16% | 0.71 | -34% | -11% (2020-03-16) | -12% (2020-03) | - | - |
| H1 SVXY always, Mar 2018 on (-0.5x era) | $4,266 | +9.0% | 32% | 0.36 | -62% | -21% (2024-08-05) | -39% (2020-03) | - | - |
| H2, Mar 2018 on | $2,696 | +3.5% | 30% | 0.18 | -59% | -21% (2024-08-05) | -27% (2024-08) | 92% | 12.5 |
| H3, Mar 2018 on | $1,299 | -4.8% | 19% | -0.29 | -51% | -13% (2021-11-26) | -17% (2024-12) | 56% | 27.9 |
| SPY, Apr 2022 on | $3,424 | +12.2% | 16% | 0.56 | -21% | -6% (2025-04-04) | -9% (2022-09) | - | - |
| SVXY always, Apr 2022 on | $3,825 | +14.9% | 27% | 0.50 | -46% | -21% (2024-08-05) | -18% (2025-04) | - | - |
| SVIX (-1x) always, Apr 2022 on | $2,535 | +5.2% | 56% | 0.30 | -79% | -39% (2024-08-05) | -39% (2025-04) | - | - |
| SVIX with the H2 filter, Apr 2022 on | $1,050 | -12.9% | 57% | -0.00 | -85% | -39% (2024-08-05) | -48% (2024-08) | 95% | 10.1 |
| SVIX with the H3 filter, Apr 2022 on | $1,288 | -9.0% | 38% | -0.16 | -67% | -19% (2024-09-03) | -33% (2024-12) | 56% | 26.4 |
| Simulated -1x (SHORTVOL-based), Apr 2022 on | $3,716 | +14.2% | 57% | 0.45 | -79% | -42% (2024-08-05) | -40% (2025-04) | - | - |
| VIXY (long VIX, 1x) always | $6 | -44.1% | 63% | -0.67 | -100% | -21% (2025-04-09) | -35% (2020-11) | - | - |
| UVXY (long VIX, 2x then 1.5x) always | $0 | -68.6% | 92% | -0.85 | -100% | -33% (2018-02-06) | -48% (2020-11) | - | - |
| VIXY only when VIX >= VIX3M, else T-bills | $477 | -13.5% | 38% | -0.30 | -88% | -21% (2025-04-09) | -39% (2024-08) | 8% | 11.6 |
| 10% VIXY + 90% SPY (monthly rebalanced) | $4,743 | +9.1% | 10% | 0.68 | -20% | -6% (2020-03-23) | -7% (2022-06) | - | - |
| VXX (Series B) always, Feb 2018 on | $23 | -39.8% | 64% | -0.53 | -100% | -21% (2025-04-09) | -35% (2020-11) | - | - |

**The simulated -1x rows are far too kind.** SHORTVOL is valued on a 3:45-4:00 pm average, so it misses the VIX futures spike after 4:00 pm on Feb 5, 2018 (simulated Feb 5 and 6: -30% and -1%; the real -1x SVXY: -32% and -83%; XIV lost about 96% and was closed). It also ran about 12 points a year above the real SVXY in 2011-2016 and above the real -1x SVIX in Apr 2022 - Nov 2026 (+14.2% against +5.2% a year). The same-close rows need the signal minutes before the 4:00 pm close (the VIX closes at 4:15 pm): an upper bound, seen after the single run.

## 7. The premium, described

- VIX below VIX3M (contango): 95% of days in Oct 2011 - 2016, 92% in 2017 - Nov 2026; VIX/VIX3M below 0.90: 59%.
- Front future below the second: 83% of scored days. The second future above the front by 5.6% on average (median 6.3%; 2013-2016: 6.1%): about the roll a short earns in a month when nothing happens.

## 8. Comparison (Yahoo closes)

| Holding | From | $2,000 became | Yearly | Worst fall |
|---|---|---|---|---|
| BTC | 2016-12-30 | $124,561 | +51.7% | -83% |
| SPY | 2016-12-30 | $7,586 | +14.4% | -34% |
| SOL | 2020-04-30 | $207,165 | +102.5% | -96% |
| SOL staked (~5% a year added) | 2020-04-30 | $285,538 | +112.6% | - |
| SPY (hold) | 2020-04-30 | $5,485 | +16.6% | -24% |
| H1 SVXY always | 2020-04-30 | $6,310 | +19.1% | -46% |
| H2 SVXY when VIX < VIX3M | 2020-04-30 | $3,112 | +7.0% | -59% |
| H3 SVXY when VIX/VIX3M < 0.90 | 2020-04-30 | $1,428 | -5.0% | -44% |
| H4 10% H3 rule + 90% SPY | 2020-04-30 | $4,851 | +14.4% | -24% |

## 9. The fit years (choices made here, then frozen)

Simulation check, Oct 5, 2011 - Dec 30, 2016: weekly correlation 0.995, yearly growth +62.9% simulated vs +50.9% real: **failed** the 3-point rule, so the fit used the real SVXY only (base close 2011-10-04). By year (sim / real): 2011 +26% / +24%; 2012 +178% / +150%; 2013 +117% / +106%; 2014 -3% / -9%; 2015 -11% / -18%; 2016 +96% / +80%.

| Strategy | $2,000 became | Yearly | Volatility | Sharpe | Worst fall | Worst day | Worst month | Time in fund | Switches a year |
|---|---|---|---|---|---|---|---|---|---|
| SPY | $4,437 | +16.4% | 11% | 1.42 | -13% | -4% (2015-08-24) | -6% (2015-08) | - | - |
| SVXY always (H1) | $17,262 | +50.9% | 61% | 0.99 | -68% | -26% (2016-06-24) | -47% (2015-08) | - | - |
| c=1.00 | $9,302 | +34.1% | 56% | 0.79 | -67% | -19% (2011-11-09) | -25% (2012-05) | 95% | 13.2 |
| c=0.80 | $2,193 | +1.8% | 13% | 0.19 | -28% | -16% (2016-09-09) | -13% (2016-09) | 7% | 10.3 |
| c=0.85 | $1,437 | -6.1% | 31% | -0.05 | -72% | -16% (2016-09-09) | -24% (2016-06) | 28% | 32.3 |
| c=0.90 | $16,668 | +49.9% | 43% | 1.15 | -37% | -16% (2016-09-09) | -26% (2014-12) | 61% | 31.9 |
| c=0.95 | $19,452 | +54.4% | 54% | 1.07 | -52% | -16% (2015-06-29) | -25% (2015-08) | 85% | 20.8 |

Fit blowup counts (dodged / partly / caught): c=1.00 0 / 3 / 13; c=0.80 15 / 1 / 0; c=0.85 12 / 2 / 2; c=0.90 11 / 3 / 2; c=0.95 3 / 5 / 8; SVXY always 0 / 0 / 16.

Data sanity on the scored days: SVXY days beyond +-30%: {'2018-02-05': -0.3198863566989083, '2018-02-06': -0.8295739372998041}; SVXY on its split days: {'2017-07-17': 0.026117661420036686, '2018-09-18': -0.002261674828645588, '2024-04-11': 0.009068475861215841}; SHORTVOL days missing: 0.
