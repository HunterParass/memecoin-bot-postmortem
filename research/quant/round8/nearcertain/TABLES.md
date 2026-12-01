# Near-certain contracts: all tables

Made by report.py from results_fit.json and results_test.json. Prices are trade-confirmed (a real taker buy of $10 or more). Percentages a year are simple, on the money locked. 'All markets a year' = each entry's capacity x its net return x the inverse of its stratum's sampling share, per year: what taking every chance in the frame at its confirmed size would have made.

## Fit (resolved Jan 2024 - Nov 2025)

Markets: {'scored': 3227}; payout source: {'gamma': 3225, 'res_price': 2}; Gamma vs on-chain price agreement: 3212 of 3212.

### Fit (resolved Jan 2024 - Nov 2025): the rules

| Rule | Entries | Won | Upsets | Mean price | Mean net a $1 | Days locked (median) | R a locked $-year | T-bill | E = R - T (90%) | P trade | P portfolio | Fair-price null | E weighted to frame |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| V1 95-97c, 1 day | 911 | 93.63% | 58 (57 lost, 1 50-50) | 95.59c | -1.98% | 0.58 | -353.0% | 4.61% | -357.6% (-688.6% to -112.1%) | 0.9920 | 0.9933 | 0.9957 | +158.9% |
| V2 97-99c, 1 day | 1475 | 96.68% | 49 (49 lost, 0 50-50) | 97.98c | -1.33% | 0.47 | -278.3% | 4.63% | -282.9% (-492.7% to -109.1%) | 0.9970 | 0.9989 | 0.9992 | +25.4% |
| V3 95-97c, 7 days | 1555 | 94.41% | 87 (86 lost, 1 50-50) | 95.55c | -1.16% | 1.22 | -138.6% | 4.68% | -143.3% (-264.2% to -29.3%) | 0.9820 | 0.9876 | 0.9818 | +1.0% |
| V4 97-99c, 7 days | 2231 | 96.68% | 74 (73 lost, 1 50-50) | 97.84c | -1.16% | 0.81 | -158.5% | 4.67% | -163.2% (-258.6% to -76.0%) | 0.9994 | 0.9998 | 0.9997 | -130.8% |
| 95-99c, 1 day (descriptive) | 1545 | 95.40% | 71 (70 lost, 1 50-50) | 96.94c | -1.56% | 0.58 | -301.6% | 4.64% | -306.2% (-540.8% to -117.0%) | 0.9970 | 0.9981 | 0.9996 | +22.4% |
| 95-99c, 7 days (descriptive) | 2332 | 95.54% | 104 (103 lost, 1 50-50) | 96.66c | -1.13% | 1.08 | -137.3% | 4.68% | -141.9% (-238.1% to -53.8%) | 0.9967 | 0.9986 | 0.9978 | -129.5% |

### Fit (resolved Jan 2024 - Nov 2025): by category

| Rule | Category | Entries | Won | Upsets | Mean price | Mean net a $1 | Days (median) | R | E |
|---|---|---|---|---|---|---|---|---|---|
| V1 95-97c, 1 day | sports | 212 | 95.28% | 10 | 95.44c | +0.09% | 0.16 | +119.5% | +114.9% |
| V1 95-97c, 1 day | politics | 332 | 93.67% | 21 | 95.65c | -2.06% | 1.18 | -177.4% | -182.0% |
| V1 95-97c, 1 day | other | 367 | 92.64% | 27 | 95.61c | -3.11% | 0.70 | -1041.9% | -1046.6% |
| V2 97-99c, 1 day | sports | 358 | 98.88% | 4 | 98.06c | +0.84% | 0.15 | +1320.2% | +1315.5% |
| V2 97-99c, 1 day | politics | 541 | 95.38% | 25 | 97.97c | -2.65% | 1.05 | -275.4% | -280.0% |
| V2 97-99c, 1 day | other | 576 | 96.53% | 20 | 97.95c | -1.45% | 0.65 | -511.9% | -516.6% |
| V3 95-97c, 7 days | sports | 407 | 95.09% | 20 | 95.46c | -0.26% | 0.15 | -178.8% | -183.5% |
| V3 95-97c, 7 days | politics | 528 | 94.13% | 31 | 95.58c | -1.52% | 3.00 | -104.9% | -109.5% |
| V3 95-97c, 7 days | other | 620 | 94.19% | 36 | 95.57c | -1.44% | 1.90 | -188.1% | -192.9% |
| V4 97-99c, 7 days | sports | 615 | 97.89% | 13 | 97.90c | +0.07% | 0.14 | +60.5% | +55.8% |
| V4 97-99c, 7 days | politics | 761 | 96.32% | 28 | 97.86c | -1.57% | 2.53 | -120.3% | -124.9% |
| V4 97-99c, 7 days | other | 855 | 96.14% | 33 | 97.79c | -1.68% | 1.45 | -252.2% | -257.0% |
| 95-99c, 1 day (descriptive) | sports | 388 | 97.16% | 11 | 96.92c | +0.38% | 0.15 | +505.1% | +500.4% |
| 95-99c, 1 day (descriptive) | politics | 557 | 94.79% | 29 | 97.00c | -2.27% | 1.23 | -217.6% | -222.2% |
| 95-99c, 1 day (descriptive) | other | 600 | 94.83% | 31 | 96.91c | -2.16% | 0.82 | -686.8% | -691.6% |
| 95-99c, 7 days (descriptive) | sports | 665 | 96.54% | 23 | 96.67c | -0.06% | 0.14 | -41.3% | -46.0% |
| 95-99c, 7 days (descriptive) | politics | 780 | 95.51% | 35 | 96.70c | -1.23% | 3.15 | -84.1% | -88.7% |
| 95-99c, 7 days (descriptive) | other | 887 | 94.81% | 46 | 96.61c | -1.85% | 1.89 | -239.7% | -244.5% |

### Fit (resolved Jan 2024 - Nov 2025): sensitivities, the other side, capacity and money

| Rule | Pay 0.5c more: mean net, E | Slow (15 min later): entries, missed, mean net, E | Days + 1: E | No fee: mean net | Other side: n, won, net | Capacity a chance (median, mean) | All markets a year | $2,000 becomes (trades, worst week) | $700 becomes |
|---|---|---|---|---|---|---|---|---|---|
| V1 95-97c, 1 day | -2.49%, -448.4% | 490, 421, -1.85%, -293.0% | -241.9% | -1.98% | 500, 32, -24.4% | $190, $1,685 | $-88,009 | $251 (901, $-244) | $81 |
| V2 97-99c, 1 day | -1.83%, -387.4% | 854, 621, -1.65%, -268.0% | -181.7% | -1.33% | 662, 25, -48.4% | $248, $1,875 | $-414,081 | $478 (1434, $-261) | $127 |
| V3 95-97c, 7 days | -1.67%, -205.0% | 946, 609, -0.86%, -90.2% | -109.0% | -1.16% | 745, 42, -35.9% | $190, $1,512 | $-80,106 | $238 (1481, $-283) | $101 |
| V4 97-99c, 7 days | -1.66%, -231.9% | 1422, 809, -1.19%, -135.6% | -120.0% | -1.16% | 927, 32, -56.0% | $220, $1,710 | $-808,675 | $253 (2002, $-305) | $63 |
| 95-99c, 1 day (descriptive) | -2.07%, -403.7% | 996, 549, -1.60%, -250.1% | -201.9% | -1.56% | 703, 36, -40.0% | $198, $1,510 | $-258,720 | $312 (1490, $-420) | $90 |
| 95-99c, 7 days (descriptive) | -1.64%, -203.6% | 1634, 698, -1.00%, -105.4% | -107.7% | -1.13% | 989, 47, -47.9% | $197, $1,384 | $-396,103 | $114 (2050, $-500) | $43 |

### Fit (resolved Jan 2024 - Nov 2025): calibration, first trade in each price bucket within 7 day(s) of the scheduled end

| Price bucket | Category | Markets | Mean price | Won | Lost | Won % (95% CI) | Won % minus price |
|---|---|---|---|---|---|---|---|
| 0.90-0.95 | all | 1533 | 92.16c | 1392 | 140 | 90.80% (89.3-92.1) | -1.36 |
| 0.90-0.95 | sports | 443 | 92.08c | 412 | 30 | 93.00% (90.2-95.0) | +0.92 |
| 0.90-0.95 | politics | 501 | 92.33c | 451 | 50 | 90.02% (87.1-92.3) | -2.31 |
| 0.90-0.95 | other | 589 | 92.08c | 529 | 60 | 89.81% (87.1-92.0) | -2.27 |
| 0.95-0.96 | all | 1212 | 95.15c | 1139 | 72 | 93.98% (92.5-95.2) | -1.18 |
| 0.95-0.96 | sports | 310 | 95.08c | 293 | 16 | 94.52% (91.4-96.5) | -0.56 |
| 0.95-0.96 | politics | 422 | 95.19c | 396 | 26 | 93.84% (91.1-95.8) | -1.36 |
| 0.95-0.96 | other | 480 | 95.17c | 450 | 30 | 93.75% (91.2-95.6) | -1.42 |
| 0.96-0.97 | all | 1246 | 96.20c | 1189 | 56 | 95.43% (94.1-96.5) | -0.78 |
| 0.96-0.97 | sports | 269 | 96.16c | 258 | 10 | 95.91% (92.8-97.7) | -0.25 |
| 0.96-0.97 | politics | 454 | 96.23c | 434 | 20 | 95.59% (93.3-97.1) | -0.63 |
| 0.96-0.97 | other | 523 | 96.20c | 497 | 26 | 95.03% (92.8-96.6) | -1.17 |
| 0.97-0.98 | all | 1428 | 97.23c | 1375 | 52 | 96.29% (95.2-97.2) | -0.94 |
| 0.97-0.98 | sports | 332 | 97.17c | 326 | 5 | 98.19% (96.1-99.2) | +1.02 |
| 0.97-0.98 | politics | 511 | 97.27c | 489 | 22 | 95.69% (93.6-97.1) | -1.58 |
| 0.97-0.98 | other | 585 | 97.23c | 560 | 25 | 95.73% (93.8-97.1) | -1.51 |
| 0.98-0.99 | all | 1738 | 98.26c | 1687 | 51 | 97.07% (96.2-97.8) | -1.20 |
| 0.98-0.99 | sports | 431 | 98.20c | 420 | 11 | 97.45% (95.5-98.6) | -0.75 |
| 0.98-0.99 | politics | 611 | 98.29c | 595 | 16 | 97.38% (95.8-98.4) | -0.91 |
| 0.98-0.99 | other | 696 | 98.28c | 672 | 24 | 96.55% (94.9-97.7) | -1.73 |
| 0.99-1.00 | all | 2637 | 99.34c | 2603 | 34 | 98.71% (98.2-99.1) | -0.63 |
| 0.99-1.00 | sports | 662 | 99.32c | 656 | 6 | 99.09% (98.0-99.6) | -0.22 |
| 0.99-1.00 | politics | 961 | 99.37c | 951 | 10 | 98.96% (98.1-99.4) | -0.41 |
| 0.99-1.00 | other | 1014 | 99.33c | 996 | 18 | 98.22% (97.2-98.9) | -1.10 |

### Fit (resolved Jan 2024 - Nov 2025): calibration, first trade in each price bucket within 1 day(s) of the scheduled end

| Price bucket | Category | Markets | Mean price | Won | Lost | Won % (95% CI) | Won % minus price |
|---|---|---|---|---|---|---|---|
| 0.90-0.95 | all | 890 | 92.30c | 804 | 85 | 90.34% (88.2-92.1) | -1.96 |
| 0.90-0.95 | sports | 235 | 92.05c | 217 | 17 | 92.34% (88.2-95.1) | +0.29 |
| 0.90-0.95 | politics | 318 | 92.47c | 286 | 32 | 89.94% (86.1-92.8) | -2.53 |
| 0.90-0.95 | other | 337 | 92.32c | 301 | 36 | 89.32% (85.6-92.2) | -3.00 |
| 0.95-0.96 | all | 688 | 95.17c | 644 | 43 | 93.60% (91.5-95.2) | -1.56 |
| 0.95-0.96 | sports | 158 | 95.07c | 151 | 6 | 95.57% (91.1-97.8) | +0.50 |
| 0.95-0.96 | politics | 254 | 95.21c | 238 | 16 | 93.70% (90.0-96.1) | -1.51 |
| 0.95-0.96 | other | 276 | 95.18c | 255 | 21 | 92.39% (88.6-95.0) | -2.79 |
| 0.96-0.97 | all | 701 | 96.23c | 661 | 39 | 94.29% (92.3-95.8) | -1.94 |
| 0.96-0.97 | sports | 127 | 96.14c | 120 | 6 | 94.49% (89.1-97.3) | -1.65 |
| 0.96-0.97 | politics | 279 | 96.27c | 265 | 14 | 94.98% (91.8-97.0) | -1.29 |
| 0.96-0.97 | other | 295 | 96.24c | 276 | 19 | 93.56% (90.2-95.8) | -2.68 |
| 0.97-0.98 | all | 828 | 97.26c | 791 | 37 | 95.53% (93.9-96.7) | -1.73 |
| 0.97-0.98 | sports | 153 | 97.17c | 152 | 1 | 99.35% (96.4-99.9) | +2.17 |
| 0.97-0.98 | politics | 322 | 97.28c | 304 | 18 | 94.41% (91.3-96.4) | -2.87 |
| 0.97-0.98 | other | 353 | 97.28c | 335 | 18 | 94.90% (92.1-96.8) | -2.38 |
| 0.98-0.99 | all | 1088 | 98.31c | 1055 | 33 | 96.97% (95.8-97.8) | -1.34 |
| 0.98-0.99 | sports | 220 | 98.18c | 216 | 4 | 98.18% (95.4-99.3) | -0.00 |
| 0.98-0.99 | politics | 413 | 98.34c | 399 | 14 | 96.61% (94.4-98.0) | -1.73 |
| 0.98-0.99 | other | 455 | 98.33c | 440 | 15 | 96.70% (94.6-98.0) | -1.63 |
| 0.99-1.00 | all | 2149 | 99.43c | 2124 | 25 | 98.84% (98.3-99.2) | -0.60 |
| 0.99-1.00 | sports | 392 | 99.35c | 389 | 3 | 99.23% (97.8-99.7) | -0.11 |
| 0.99-1.00 | politics | 851 | 99.46c | 842 | 9 | 98.94% (98.0-99.4) | -0.52 |
| 0.99-1.00 | other | 906 | 99.45c | 893 | 13 | 98.57% (97.6-99.2) | -0.88 |

### Fit (resolved Jan 2024 - Nov 2025): calibration, snapshot: the leader's price at the last trade in the hour before 7 day(s) before the scheduled end (descriptive, added after the fit period was read)

| Price bucket | Category | Markets | Mean price | Won | Lost | Won % (95% CI) | Won % minus price |
|---|---|---|---|---|---|---|---|
| 0.50-0.70 | all | 208 | 59.12c | 117 | 90 | 56.25% (49.5-62.8) | -2.87 |
| 0.50-0.70 | sports | 179 | 58.64c | 100 | 78 | 55.87% (48.5-62.9) | -2.78 |
| 0.50-0.70 | politics | 16 | 61.59c | 11 | 5 | 68.75% (44.4-85.8) | +7.16 |
| 0.50-0.70 | other | 13 | 62.67c | 6 | 7 | 46.15% (23.2-70.9) | -16.52 |
| 0.70-0.80 | all | 58 | 73.96c | 40 | 18 | 68.97% (56.2-79.4) | -4.99 |
| 0.70-0.80 | sports | 33 | 73.48c | 24 | 9 | 72.73% (55.8-84.9) | -0.75 |
| 0.70-0.80 | politics | 14 | 74.53c | 9 | 5 | 64.29% (38.8-83.7) | -10.25 |
| 0.70-0.80 | other | 11 | 74.69c | 7 | 4 | 63.64% (35.4-84.8) | -11.05 |
| 0.80-0.90 | all | 76 | 83.86c | 63 | 13 | 82.89% (72.9-89.7) | -0.96 |
| 0.80-0.90 | sports | 37 | 83.70c | 28 | 9 | 75.68% (59.9-86.6) | -8.02 |
| 0.80-0.90 | politics | 22 | 84.81c | 19 | 3 | 86.36% (66.7-95.3) | +1.55 |
| 0.80-0.90 | other | 17 | 82.96c | 16 | 1 | 94.12% (73.0-99.0) | +11.16 |
| 0.90-0.95 | all | 33 | 92.57c | 31 | 2 | 93.94% (80.4-98.3) | +1.36 |
| 0.90-0.95 | sports | 15 | 92.58c | 15 | 0 | 100.00% (79.6-100.0) | +7.42 |
| 0.90-0.95 | politics | 11 | 92.47c | 9 | 2 | 81.82% (52.3-94.9) | -10.65 |
| 0.90-0.95 | other | 7 | 92.73c | 7 | 0 | 100.00% (64.6-100.0) | +7.27 |
| 0.95-0.97 | all | 23 | 95.92c | 22 | 1 | 95.65% (79.0-99.2) | -0.27 |
| 0.95-0.97 | sports | 4 | 95.68c | 4 | 0 | 100.00% (51.0-100.0) | +4.32 |
| 0.95-0.97 | politics | 11 | 96.02c | 10 | 1 | 90.91% (62.3-98.4) | -5.11 |
| 0.95-0.97 | other | 8 | 95.91c | 8 | 0 | 100.00% (67.6-100.0) | +4.09 |
| 0.97-0.99 | all | 30 | 98.10c | 30 | 0 | 100.00% (88.6-100.0) | +1.90 |
| 0.97-0.99 | politics | 21 | 98.05c | 21 | 0 | 100.00% (84.5-100.0) | +1.95 |
| 0.97-0.99 | other | 9 | 98.21c | 9 | 0 | 100.00% (70.1-100.0) | +1.79 |
| 0.99-1.00 | all | 48 | 99.65c | 48 | 0 | 100.00% (92.6-100.0) | +0.35 |
| 0.99-1.00 | sports | 7 | 99.70c | 7 | 0 | 100.00% (64.6-100.0) | +0.30 |
| 0.99-1.00 | politics | 25 | 99.65c | 25 | 0 | 100.00% (86.7-100.0) | +0.35 |
| 0.99-1.00 | other | 16 | 99.62c | 16 | 0 | 100.00% (80.6-100.0) | +0.38 |

### Fit (resolved Jan 2024 - Nov 2025): calibration, snapshot: the leader's price at the last trade in the hour before 1 day(s) before the scheduled end (descriptive, added after the fit period was read)

| Price bucket | Category | Markets | Mean price | Won | Lost | Won % (95% CI) | Won % minus price |
|---|---|---|---|---|---|---|---|
| 0.50-0.70 | all | 156 | 59.12c | 95 | 61 | 60.90% (53.1-68.2) | +1.78 |
| 0.50-0.70 | sports | 57 | 59.63c | 37 | 20 | 64.91% (51.9-76.0) | +5.29 |
| 0.50-0.70 | politics | 46 | 59.99c | 27 | 19 | 58.70% (44.3-71.7) | -1.30 |
| 0.50-0.70 | other | 53 | 57.82c | 31 | 22 | 58.49% (45.1-70.7) | +0.67 |
| 0.70-0.80 | all | 89 | 74.56c | 67 | 22 | 75.28% (65.4-83.1) | +0.72 |
| 0.70-0.80 | sports | 29 | 74.60c | 22 | 7 | 75.86% (57.9-87.8) | +1.26 |
| 0.70-0.80 | politics | 27 | 74.35c | 20 | 7 | 74.07% (55.3-86.8) | -0.28 |
| 0.70-0.80 | other | 33 | 74.70c | 25 | 8 | 75.76% (59.0-87.2) | +1.06 |
| 0.80-0.90 | all | 89 | 84.60c | 75 | 14 | 84.27% (75.3-90.4) | -0.33 |
| 0.80-0.90 | sports | 12 | 84.08c | 8 | 4 | 66.67% (39.1-86.2) | -17.42 |
| 0.80-0.90 | politics | 35 | 84.86c | 33 | 2 | 94.29% (81.4-98.4) | +9.43 |
| 0.80-0.90 | other | 42 | 84.54c | 34 | 8 | 80.95% (66.7-90.0) | -3.59 |
| 0.90-0.95 | all | 68 | 92.27c | 63 | 5 | 92.65% (83.9-96.8) | +0.38 |
| 0.90-0.95 | sports | 3 | 91.00c | 2 | 1 | 66.67% (20.8-93.9) | -24.33 |
| 0.90-0.95 | politics | 30 | 92.42c | 29 | 1 | 96.67% (83.3-99.4) | +4.24 |
| 0.90-0.95 | other | 35 | 92.25c | 32 | 3 | 91.43% (77.6-97.0) | -0.82 |
| 0.95-0.97 | all | 36 | 95.79c | 34 | 2 | 94.44% (81.9-98.5) | -1.34 |
| 0.95-0.97 | sports | 2 | 95.45c | 1 | 1 | 50.00% (9.5-90.5) | -45.45 |
| 0.95-0.97 | politics | 18 | 96.01c | 17 | 1 | 94.44% (74.2-99.0) | -1.56 |
| 0.95-0.97 | other | 16 | 95.58c | 16 | 0 | 100.00% (80.6-100.0) | +4.42 |
| 0.97-0.99 | all | 82 | 98.05c | 80 | 2 | 97.56% (91.5-99.3) | -0.49 |
| 0.97-0.99 | sports | 2 | 97.49c | 2 | 0 | 100.00% (34.2-100.0) | +2.51 |
| 0.97-0.99 | politics | 32 | 98.17c | 32 | 0 | 100.00% (89.3-100.0) | +1.83 |
| 0.97-0.99 | other | 48 | 97.99c | 46 | 2 | 95.83% (86.0-98.8) | -2.15 |
| 0.99-1.00 | all | 181 | 99.64c | 181 | 0 | 100.00% (97.9-100.0) | +0.36 |
| 0.99-1.00 | sports | 7 | 99.73c | 7 | 0 | 100.00% (64.6-100.0) | +0.27 |
| 0.99-1.00 | politics | 69 | 99.68c | 69 | 0 | 100.00% (94.7-100.0) | +0.32 |
| 0.99-1.00 | other | 105 | 99.60c | 105 | 0 | 100.00% (96.5-100.0) | +0.40 |

### Fit (resolved Jan 2024 - Nov 2025): every upset of V1 95-97c, 1 day (58)

| Date (UTC) | Category | Market | Bought | Price | Paid | Disputed | After scheduled end | Days to pay |
|---|---|---|---|---|---|---|---|---|
| 2024-02-09 18:14 | other | Will Kanye release ‘Vultures’ Vol. 1 by Feb 9? | No | 96.9c | 0.0 |  | yes | 0.67 |
| 2024-03-06 00:24 | politics | Will Nikki Haley win any state on Super Tuesday? | No | 96.0c | 0.0 |  | yes | 0.35 |
| 2024-03-08 08:12 | politics | US government shutdown by Mar 9? | No | 95.9c | 0.0 | yes |  | 3.68 |
| 2024-03-25 12:42 | other | Will 'Ghostbusters: Frozen Empire' gross between $40m-45m opening weekend?  | Yes | 96.0c | 0.0 |  | yes | 0.71 |
| 2024-03-30 22:12 | politics | More border encounters in March vs. Feb? | Yes | 95.0c | 0.0 |  |  | 13.0 |
| 2024-04-18 13:58 | politics | Israel military action against Iran by Friday? | No | 96.9c | 0.0 |  |  | 0.71 |
| 2024-05-25 03:18 | politics | Will RFK Jr. announce Libertarian Party bid? | No | 96.0c | 0.0 |  |  | 1.87 |
| 2024-06-01 13:55 | politics | Indian Election: Will BJP win a majority of seats? | Yes | 95.0c | 0.0 |  | yes | 3.54 |
| 2024-06-14 16:42 | sports | India vs. Canada  - Cricket T20 World Cup | India | 96.0c | 0.5 |  |  | 1.06 |
| 2024-06-23 19:17 | sports | Will Germany win?  | Yes | 96.0c | 0.0 |  | yes | 0.21 |
| 2024-07-19 08:07 | other | CrowdStrike outage fixed by Friday night? | Yes | 95.0c | 0.0 |  |  | 0.95 |
| 2024-07-20 06:41 | other | Will Biden drop out on July 21? | No | 95.0c | 0.0 |  |  | 1.62 |
| 2024-07-24 17:00 | politics | Biden seen in public Wednesday?  | No | 95.0c | 0.0 |  | yes | 0.44 |
| 2024-07-29 04:13 | politics | Will Nicolas Maduro Win the 2024 Venezuela presidential election? | Yes | 95.0c | 0.0 | yes | yes | 8.6 |
| 2024-07-31 18:42 | sports | Will Kristof Milak (HUN) win Gold in Men's 200m Butterfly? | Yes | 95.0c | 0.0 |  | yes | 0.14 |
| 2024-08-04 19:54 | sports | Will Kishane Thompson (JAM) win Gold in 100m? | Yes | 96.8c | 0.0 |  | yes | 0.14 |
| 2024-08-10 14:03 | sports | Will Japan win the 3rd most gold medals? | No | 96.0c | 0.0 |  |  | 1.21 |
| 2024-08-23 00:13 | other | Will Beyoncé perform at the DNC? | Yes | 96.2c | 0.0 |  | yes | 0.24 |
| 2024-10-04 08:30 | other | Will Elon tweet 275-299 times? | Yes | 95.0c | 0.0 |  |  | 0.39 |
| 2024-10-04 13:34 | other | Will Elon tweet 300 or more times? | No | 95.0c | 0.0 |  | yes | 0.18 |
| 2024-10-20 14:51 | sports | Will Man City win on 2024-10-20? | No | 95.0c | 0.0 |  | yes | 0.15 |
| 2024-11-01 14:13 | other | Solana above $170 on November 1? | Yes | 95.0c | 0.0 |  | yes | 0.17 |
| 2024-11-02 21:22 | other | Will Kamala Harris go on SNL? | No | 95.8c | 0.0 |  | yes | 0.36 |
| 2024-11-04 13:44 | politics | Will the Republican candidate win Pennsylvania by 1.5%-2.0%?  | No | 96.5c | 0.0 |  |  | 30.6 |
| 2024-11-08 00:10 | politics | Will Fischer win Nebraska senate election by 7+ points? | Yes | 96.0c | 0.0 |  | yes | 24.94 |
| 2024-11-12 06:45 | politics | Will Trump appeal his hush money conviction? | No | 95.0c | 0.0 |  | yes | 79.09 |
| 2024-11-30 23:05 | other | Will MrBeast x Ronaldo video get less than 50m views on day 1? | No | 95.0c | 0.0 |  | yes | 0.88 |
| 2024-12-21 03:30 | politics | Will House and Senate pass funding bill by midnight? | Yes | 95.0c | 0.0 |  |  | 0.15 |
| 2025-01-04 15:11 | other | Will the December 2024 temperature increase be between 1.25-1.29°C? | No | 96.0c | 0.0 |  | yes | 6.18 |
| 2025-01-04 16:14 | other | Will 'Conclave' win the Golden Globe for Best Screenplay? | No | 95.4c | 0.0 |  |  | 1.55 |
| 2025-01-16 21:38 | sports | Will Manchester United win on 2025-01-16? | No | 95.0c | 0.0 |  | yes | 0.15 |
| 2025-01-19 14:13 | other | MicroStrategy purchases more Bitcoin before inauguration? | Yes | 95.0c | 0.0 |  |  | 1.29 |
| 2025-01-20 15:52 | politics | Will Biden pardon Jim Biden? | No | 95.0c | 0.0 |  | yes | 0.22 |
| 2025-01-30 20:14 | other | Will the Palisades fire be fully contained by January 31? | No | 95.0c | 0.0 |  | yes | 1.35 |
| 2025-02-03 10:26 | other | Will the highest temperature in NYC be between 47-48°F on February 3? | No | 95.0c | 0.0 |  | yes | 0.96 |
| 2025-02-19 23:41 | politics | Will Trump say "China" 3+ or more times during Miami investment conference? | No | 95.0c | 0.0 |  | yes | 0.33 |
| 2025-02-23 17:43 | politics | Will the CDU/CSU win by 6-8%? | No | 96.0c | 0.0 |  | yes | 18.94 |
| 2025-03-01 11:54 | politics | Will Trump issue an executive order on March 1? | No | 95.0c | 0.0 |  |  | 0.61 |
| 2025-03-03 23:12 | other | Will SpaceX Starship Flight Test 8 launch by March 3? | Yes | 95.5c | 0.0 |  | yes | 0.34 |
| 2025-03-05 21:02 | other | Will the highest temperature in NYC be between 55-56°F on March 5? | No | 95.0c | 0.0 |  | yes | 0.51 |
| 2025-04-09 10:10 | other | Will the highest temperature in London be between 54-55°F on April 9? | No | 95.9c | 0.0 |  |  | 0.71 |
| 2025-04-10 20:51 | sports | Will Manchester United win on 2025-04-10? | Yes | 95.0c | 0.0 |  | yes | 0.17 |
| 2025-04-29 11:10 | other | Will the highest temperature in London be between 69-70°F on April 29? | No | 96.8c | 0.0 |  |  | 0.7 |
| 2025-05-02 16:00 | other | Solana above $150 on May 2? | Yes | 95.0c | 0.0 |  | yes | 0.14 |
| 2025-05-31 15:12 | other | Will "Karate Kid: Legends" gross less than $20m opening weekend? | Yes | 95.0c | 0.0 |  |  | 2.38 |
| 2025-06-03 11:01 | politics | Will South Korea presidential election winner get over 50% of votes? | Yes | 96.9c | 0.0 |  |  | 0.63 |
| 2025-06-05 07:37 | other | Will the price of Ethereum be less than $2500 on June 5 at 5 PM ET? | No | 96.4c | 0.0 |  | yes | 0.7 |
| 2025-06-08 15:23 | other | Will the highest temperature in London be between 66-67°F on June 8? | No | 96.0c | 0.0 |  | yes | 0.47 |
| 2025-06-08 17:10 | sports | French Open: Alcaraz vs. Sinner  | Sinner  | 95.0c | 0.0 |  | yes | 0.16 |
| 2025-06-23 17:03 | other | Will the highest temperature in London be 80°F or higher on June 24? | No | 96.0c | 0.0 |  |  | 1.05 |
| 2025-07-07 16:57 | other | Will the highest temperature in London be between 68-69°F on July 7? | Yes | 95.0c | 0.0 |  | yes | 0.18 |
| 2025-07-18 10:47 | politics | Will Trump’s approval rating be 44.0–44.4% on July 18? | No | 96.0c | 0.0 |  | yes | 1.21 |
| 2025-07-26 01:55 | politics | Thailand strikes Cambodia by Friday? | No | 95.4c | 0.0 | yes | yes | 5.01 |
| 2025-07-28 18:05 | sports | IEM Cologne: Falcons vs. FURIA | Falcons | 96.1c | 0.0 |  |  | 0.14 |
| 2025-08-10 01:11 | other | Will the price of Bitcoin be between $118K and $119K on August 10 at 5PM ET? | No | 96.0c | 0.0 |  |  | 0.96 |
| 2025-10-29 21:21 | politics | Will turnout be between 75% and 78% in the Netherlands Parliamentary Election 2025? | Yes | 95.0c | 0.0 |  | yes | 8.89 |
| 2025-11-04 05:53 | other | Will Shopify (SHOP) beat quarterly earnings? | Yes | 95.0c | 0.0 |  |  | 0.55 |
| 2025-11-21 15:47 | politics | Will Trump and Mamdani shake hands for less than 2 seconds on November 21 2025? | No | 96.0c | 0.0 |  | yes | 0.69 |

### Fit (resolved Jan 2024 - Nov 2025): every upset of V2 97-99c, 1 day (49)

| Date (UTC) | Category | Market | Bought | Price | Paid | Disputed | After scheduled end | Days to pay |
|---|---|---|---|---|---|---|---|---|
| 2024-02-06 20:16 | politics | Will Nawaz Sharif be next prime minister of Pakistan? | Yes | 97.0c | 0.0 |  | yes | 25.74 |
| 2024-02-09 20:11 | other | Will Kanye release ‘Vultures’ Vol. 1 by Feb 9? | No | 98.0c | 0.0 |  | yes | 0.59 |
| 2024-03-08 02:17 | politics | US government shutdown by Mar 9? | No | 97.0c | 0.0 | yes |  | 3.93 |
| 2024-03-25 13:07 | other | Will 'Ghostbusters: Frozen Empire' gross between $40m-45m opening weekend?  | Yes | 97.0c | 0.0 |  | yes | 0.7 |
| 2024-03-28 13:57 | other | SBF sentence between 30 and 40 years? | Yes | 99.0c | 0.0 |  | yes | 0.21 |
| 2024-04-18 18:42 | politics | Israel military action against Iran by Friday? | No | 97.0c | 0.0 |  |  | 0.52 |
| 2024-05-25 18:12 | politics | Will RFK Jr. announce Libertarian Party bid? | No | 98.3c | 0.0 |  |  | 1.25 |
| 2024-06-01 16:41 | politics | Indian Election: Will BJP win a majority of seats? | Yes | 98.0c | 0.0 |  | yes | 3.43 |
| 2024-06-28 13:35 | politics | Will Trump say the debate was "rigged"? | No | 98.0c | 0.0 |  |  | 0.71 |
| 2024-07-14 03:50 | politics | Shooter identity released by tonight? | Yes | 99.0c | 0.0 |  | yes | 0.18 |
| 2024-07-16 01:59 | politics | Trump speaks on RNC Day 1? | Yes | 97.0c | 0.0 |  | yes | 0.41 |
| 2024-07-20 07:54 | other | Will Biden drop out on July 21? | No | 97.0c | 0.0 |  |  | 1.57 |
| 2024-07-29 04:30 | politics | Will Nicolas Maduro Win the 2024 Venezuela presidential election? | Yes | 97.0c | 0.0 | yes | yes | 8.59 |
| 2024-07-30 12:01 | other | Will JD Vance say "Couch" before August? | No | 97.1c | 0.0 |  |  | 0.65 |
| 2024-08-04 19:55 | sports | Will Kishane Thompson (JAM) win Gold in 100m? | Yes | 99.0c | 0.0 |  | yes | 0.14 |
| 2024-08-22 23:55 | other | Will Beyoncé perform at the DNC? | Yes | 97.8c | 0.0 |  | yes | 0.25 |
| 2024-09-15 16:59 | sports | Will Newcastle beat Wolverhampton? | No | 98.0c | 0.0 |  | yes | 0.15 |
| 2024-10-03 12:34 | other | Will Elon tweet 300 or more times? | No | 97.5c | 0.0 |  |  | 1.22 |
| 2024-10-04 12:47 | other | Will Elon tweet 275-299 times? | Yes | 99.0c | 0.0 |  | yes | 0.21 |
| 2024-11-01 14:01 | other | Will Kamala Harris go on SNL? | No | 97.6c | 0.0 |  |  | 1.66 |
| 2024-11-01 14:21 | other | Solana above $170 on November 1? | Yes | 97.6c | 0.0 |  | yes | 0.17 |
| 2024-11-04 20:20 | politics | Will the Republican candidate win Pennsylvania by 1.5%-2.0%?  | No | 97.5c | 0.0 |  |  | 30.32 |
| 2024-11-08 11:05 | politics | Will Fischer win Nebraska senate election by 7+ points? | Yes | 99.0c | 0.0 |  | yes | 24.49 |
| 2024-11-11 15:09 | politics | Will Trump appeal his hush money conviction? | No | 99.0c | 0.0 |  | yes | 79.74 |
| 2024-11-30 23:14 | other | Will MrBeast x Ronaldo video get less than 50m views on day 1? | No | 97.0c | 0.0 |  | yes | 0.87 |
| 2024-12-21 03:28 | politics | Will House and Senate pass funding bill by midnight? | Yes | 98.0c | 0.0 |  |  | 0.16 |
| 2025-01-20 15:59 | politics | Will Biden pardon Jim Biden? | No | 97.0c | 0.0 |  | yes | 0.22 |
| 2025-01-30 14:19 | other | Will the Palisades fire be fully contained by January 31? | No | 97.6c | 0.0 |  | yes | 1.6 |
| 2025-02-23 17:46 | politics | Will the CDU/CSU win by 6-8%? | No | 97.0c | 0.0 |  | yes | 18.94 |
| 2025-03-01 16:41 | politics | Will Trump issue an executive order on March 1? | No | 98.9c | 0.0 |  | yes | 0.41 |
| 2025-03-03 23:51 | other | Will SpaceX Starship Flight Test 8 launch by March 3? | Yes | 97.0c | 0.0 |  | yes | 0.31 |
| 2025-03-05 05:53 | politics | Will Nancy Pelosi applaud during Trump's address to Congress? | No | 98.0c | 0.0 |  | yes | 0.16 |
| 2025-03-05 21:07 | other | Will the highest temperature in NYC be between 55-56°F on March 5? | No | 97.0c | 0.0 |  | yes | 0.5 |
| 2025-03-18 14:33 | other | Will the highest temperature in NYC be between 61-62°F on March 18? | No | 99.0c | 0.0 |  | yes | 0.74 |
| 2025-04-08 13:42 | other | Will the highest temperature in London be between 54-55°F on April 9? | No | 98.6c | 0.0 |  |  | 1.57 |
| 2025-04-10 20:54 | sports | Will Manchester United win on 2025-04-10? | Yes | 98.0c | 0.0 |  | yes | 0.17 |
| 2025-05-02 22:22 | politics | Will the Liberal–National Coalition win less than 45 seats? | No | 98.2c | 0.0 |  |  | 23.53 |
| 2025-06-01 19:02 | politics | Will Karol Nawrocki win by 0-4%? | No | 97.0c | 0.0 |  | yes | 0.6 |
| 2025-06-03 11:00 | politics | Will South Korea presidential election winner get over 50% of votes? | Yes | 98.8c | 0.0 |  |  | 0.63 |
| 2025-06-05 13:14 | other | Will the price of Ethereum be less than $2500 on June 5 at 5 PM ET? | No | 97.3c | 0.0 |  | yes | 0.46 |
| 2025-06-08 15:35 | other | Will the highest temperature in London be between 66-67°F on June 8? | No | 98.7c | 0.0 |  | yes | 0.46 |
| 2025-06-08 17:11 | sports | French Open: Alcaraz vs. Sinner  | Sinner  | 97.0c | 0.0 |  | yes | 0.16 |
| 2025-06-24 05:51 | other | Will the highest temperature in London be 80°F or higher on June 24? | No | 98.0c | 0.0 |  |  | 0.51 |
| 2025-07-26 02:42 | politics | Thailand strikes Cambodia by Friday? | No | 97.0c | 0.0 | yes | yes | 4.98 |
| 2025-10-02 15:04 | other | Will the price of Ethereum be above $4,400 on October 2? | No | 97.0c | 0.0 |  |  | 0.13 |
| 2025-10-14 02:36 | politics | Trump strikes another drug boat by Oct 15? | No | 97.0c | 0.0 |  |  | 0.75 |
| 2025-10-29 20:17 | politics | Will turnout be between 75% and 78% in the Netherlands Parliamentary Election 2025? | Yes | 97.7c | 0.0 |  | yes | 8.93 |
| 2025-11-15 23:40 | politics | Will Russia capture Myrnohrad by November 15? | No | 98.8c | 0.0 |  |  | 0.24 |
| 2025-11-21 16:02 | politics | Will Trump and Mamdani shake hands for less than 2 seconds on November 21 2025? | No | 97.0c | 0.0 |  | yes | 0.68 |

### Fit (resolved Jan 2024 - Nov 2025): every upset of V3 95-97c, 7 days (87)

| Date (UTC) | Category | Market | Bought | Price | Paid | Disputed | After scheduled end | Days to pay |
|---|---|---|---|---|---|---|---|---|
| 2024-02-02 07:44 | politics | Will Nawaz Sharif be next prime minister of Pakistan? | Yes | 95.0c | 0.0 |  |  | 30.26 |
| 2024-02-09 18:14 | other | Will Kanye release ‘Vultures’ Vol. 1 by Feb 9? | No | 96.9c | 0.0 |  | yes | 0.67 |
| 2024-03-06 00:24 | politics | Will Nikki Haley win any state on Super Tuesday? | No | 96.0c | 0.0 |  | yes | 0.35 |
| 2024-03-06 16:39 | politics | US government shutdown by Mar 9? | No | 95.0c | 0.0 | yes |  | 5.33 |
| 2024-03-25 12:42 | other | Will 'Ghostbusters: Frozen Empire' gross between $40m-45m opening weekend?  | Yes | 96.0c | 0.0 |  | yes | 0.71 |
| 2024-03-30 22:12 | politics | More border encounters in March vs. Feb? | Yes | 95.0c | 0.0 |  |  | 13.0 |
| 2024-04-18 06:42 | politics | Israel military action against Iran by Friday? | No | 95.0c | 0.0 |  |  | 1.02 |
| 2024-05-25 03:18 | politics | Will RFK Jr. announce Libertarian Party bid? | No | 96.0c | 0.0 |  |  | 1.87 |
| 2024-06-01 13:55 | politics | Indian Election: Will BJP win a majority of seats? | Yes | 95.0c | 0.0 |  | yes | 3.54 |
| 2024-06-14 01:02 | sports | India vs. Canada  - Cricket T20 World Cup | India | 96.0c | 0.5 |  |  | 1.71 |
| 2024-06-23 19:17 | sports | Will Germany win?  | Yes | 96.0c | 0.0 |  | yes | 0.21 |
| 2024-07-19 08:07 | other | CrowdStrike outage fixed by Friday night? | Yes | 95.0c | 0.0 |  |  | 0.95 |
| 2024-07-20 06:41 | other | Will Biden drop out on July 21? | No | 95.0c | 0.0 |  |  | 1.62 |
| 2024-07-24 17:00 | politics | Biden seen in public Wednesday?  | No | 95.0c | 0.0 |  | yes | 0.44 |
| 2024-07-26 15:04 | other | Will JD Vance say "Couch" before August? | No | 95.0c | 0.0 |  |  | 4.52 |
| 2024-07-26 15:16 | politics | Will Nicolas Maduro Win the 2024 Venezuela presidential election? | Yes | 96.0c | 0.0 | yes |  | 11.14 |
| 2024-07-31 18:42 | sports | Will Kristof Milak (HUN) win Gold in Men's 200m Butterfly? | Yes | 95.0c | 0.0 |  | yes | 0.14 |
| 2024-08-04 19:54 | sports | Will Kishane Thompson (JAM) win Gold in 100m? | Yes | 96.8c | 0.0 |  | yes | 0.14 |
| 2024-08-06 07:27 | sports | Will Japan win the 3rd most gold medals? | No | 96.9c | 0.0 |  |  | 5.48 |
| 2024-08-23 00:13 | other | Will Beyoncé perform at the DNC? | Yes | 96.2c | 0.0 |  | yes | 0.24 |
| 2024-09-07 05:04 | other | Will Trump tweet 10-19 times this week? | No | 96.0c | 0.0 |  |  | 6.59 |
| 2024-09-14 09:54 | sports | Will Oscar Piastri win the Azerbaijan Grand Prix? | No | 95.0c | 0.0 |  |  | 1.41 |
| 2024-09-27 18:31 | other | Will Elon tweet 300 or more times? | No | 95.0c | 0.0 |  |  | 6.97 |
| 2024-10-20 14:51 | sports | Will Man City win on 2024-10-20? | No | 95.0c | 0.0 |  | yes | 0.15 |
| 2024-10-22 03:02 | other | Will 'Venom: The Last Dance' gross between $45-53m opening weekend? | No | 95.0c | 0.0 |  |  | 6.86 |
| 2024-10-29 04:38 | other | Will Kamala Harris go on SNL? | No | 96.0c | 0.0 |  |  | 5.05 |
| 2024-10-29 14:07 | politics | Will the Republican candidate win Pennsylvania by 1.5%-2.0%?  | No | 95.8c | 0.0 |  |  | 36.58 |
| 2024-11-01 14:13 | other | Solana above $170 on November 1? | Yes | 95.0c | 0.0 |  | yes | 0.17 |
| 2024-11-08 00:10 | politics | Will Fischer win Nebraska senate election by 7+ points? | Yes | 96.0c | 0.0 |  | yes | 24.94 |
| 2024-11-12 06:45 | politics | Will Trump appeal his hush money conviction? | No | 95.0c | 0.0 |  | yes | 79.09 |
| 2024-11-26 11:11 | other | Will "Moana 2" have a Tomatometer score of 60-69? | No | 95.4c | 0.0 |  |  | 6.29 |
| 2024-11-28 00:20 | other | Will Elon tweet 475-499 times Nov 22-29? | No | 96.7c | 0.0 |  |  | 1.84 |
| 2024-11-30 16:07 | other | Will Elon tweet less than 300 times Nov 29-Dec 6? | No | 95.0c | 0.0 |  |  | 6.18 |
| 2024-11-30 23:05 | other | Will MrBeast x Ronaldo video get less than 50m views on day 1? | No | 95.0c | 0.0 |  | yes | 0.88 |
| 2024-12-04 16:39 | other | Will Bitcoin hit $100k by Friday? | No | 95.0c | 0.0 |  |  | 0.51 |
| 2024-12-09 23:08 | other | Will @PepMangione release another video by Dec 11? | Yes | 95.0c | 0.0 |  |  | 2.33 |
| 2024-12-10 02:20 | sports | Red Wings vs. Sabres | Sabres | 96.0c | 0.0 |  |  | 0.11 |
| 2024-12-17 05:16 | sports | Nuggets vs. Kings | Kings | 95.9c | 0.0 |  |  | 0.1 |
| 2024-12-21 03:30 | politics | Will House and Senate pass funding bill by midnight? | Yes | 95.0c | 0.0 |  |  | 0.15 |
| 2024-12-22 23:33 | sports | Ducks vs. Utah | Utah | 96.0c | 0.0 |  |  | 0.15 |
| 2025-01-04 15:11 | other | Will the December 2024 temperature increase be between 1.25-1.29°C? | No | 96.0c | 0.0 |  | yes | 6.18 |
| 2025-01-04 16:14 | other | Will 'Conclave' win the Golden Globe for Best Screenplay? | No | 95.4c | 0.0 |  |  | 1.55 |
| 2025-01-13 00:23 | sports | Pacers vs. Cavaliers | Cavaliers | 95.0c | 0.0 |  |  | 0.14 |
| 2025-01-13 21:49 | other | MicroStrategy purchases more Bitcoin before inauguration? | Yes | 96.0c | 0.0 |  |  | 6.97 |
| 2025-01-16 21:38 | sports | Will Manchester United win on 2025-01-16? | No | 95.0c | 0.0 |  | yes | 0.15 |
| 2025-01-17 10:44 | politics | Will Biden issue more pardons than Trump? | Yes | 95.0c | 0.0 | yes |  | 3.41 |
| 2025-01-20 15:52 | politics | Will Biden pardon Jim Biden? | No | 95.0c | 0.0 |  | yes | 0.22 |
| 2025-02-03 10:26 | other | Will the highest temperature in NYC be between 47-48°F on February 3? | No | 95.0c | 0.0 |  | yes | 0.96 |
| 2025-02-19 23:41 | politics | Will Trump say "China" 3+ or more times during Miami investment conference? | No | 95.0c | 0.0 |  | yes | 0.33 |
| 2025-02-23 17:43 | politics | Will the CDU/CSU win by 6-8%? | No | 96.0c | 0.0 |  | yes | 18.94 |
| 2025-03-01 11:54 | politics | Will Trump issue an executive order on March 1? | No | 95.0c | 0.0 |  |  | 0.61 |
| 2025-03-03 23:12 | other | Will SpaceX Starship Flight Test 8 launch by March 3? | Yes | 95.5c | 0.0 |  | yes | 0.34 |
| 2025-03-05 21:02 | other | Will the highest temperature in NYC be between 55-56°F on March 5? | No | 95.0c | 0.0 |  | yes | 0.51 |
| 2025-03-29 00:11 | other | Will Sydney Sweeney break up with her fiancé before April? | No | 96.1c | 0.0 |  |  | 3.07 |
| 2025-04-09 10:10 | other | Will the highest temperature in London be between 54-55°F on April 9? | No | 95.9c | 0.0 |  |  | 0.71 |
| 2025-04-10 20:51 | sports | Will Manchester United win on 2025-04-10? | Yes | 95.0c | 0.0 |  | yes | 0.17 |
| 2025-04-29 11:10 | other | Will the highest temperature in London be between 69-70°F on April 29? | No | 96.8c | 0.0 |  |  | 0.7 |
| 2025-04-30 17:23 | politics | Will the Liberal–National Coalition win less than 45 seats? | No | 95.0c | 0.0 |  |  | 25.74 |
| 2025-05-02 16:00 | other | Solana above $150 on May 2? | Yes | 95.0c | 0.0 |  | yes | 0.14 |
| 2025-05-06 22:14 | sports | Guardians vs. Nationals | Nationals | 96.0c | 0.0 |  |  | 0.29 |
| 2025-05-15 21:46 | other | Will Italy finish in the 2025 Eurovision top 5? | No | 95.2c | 0.0 |  |  | 2.25 |
| 2025-05-24 23:16 | politics |  Elon Musk out as Senior Advisor to Trump in May? | No | 96.0c | 0.0 |  |  | 4.57 |
| 2025-05-31 15:12 | other | Will "Karate Kid: Legends" gross less than $20m opening weekend? | Yes | 95.0c | 0.0 |  |  | 2.38 |
| 2025-06-03 11:01 | politics | Will South Korea presidential election winner get over 50% of votes? | Yes | 96.9c | 0.0 |  |  | 0.63 |
| 2025-06-05 07:37 | other | Will the price of Ethereum be less than $2500 on June 5 at 5 PM ET? | No | 96.4c | 0.0 |  | yes | 0.7 |
| 2025-06-08 15:23 | other | Will the highest temperature in London be between 66-67°F on June 8? | No | 96.0c | 0.0 |  | yes | 0.47 |
| 2025-06-08 17:10 | sports | French Open: Alcaraz vs. Sinner  | Sinner  | 95.0c | 0.0 |  | yes | 0.16 |
| 2025-06-09 18:58 | politics | Trump deploys Marines to LA protests by Friday? | No | 95.0c | 0.0 |  |  | 0.63 |
| 2025-06-16 05:52 | politics | Will Donald Trump sign an executive order on June 16? | No | 95.9c | 0.0 |  |  | 0.75 |
| 2025-06-23 17:03 | other | Will the highest temperature in London be 80°F or higher on June 24? | No | 96.0c | 0.0 |  |  | 1.05 |
| 2025-07-07 16:57 | other | Will the highest temperature in London be between 68-69°F on July 7? | Yes | 95.0c | 0.0 |  | yes | 0.18 |
| 2025-07-18 10:47 | politics | Will Trump’s approval rating be 44.0–44.4% on July 18? | No | 96.0c | 0.0 |  | yes | 1.21 |
| 2025-07-23 22:54 | politics | Will AG Blanche meet with Ghislaine Maxwell by Friday? | No | 95.0c | 0.0 |  |  | 1.19 |
| 2025-07-26 01:55 | politics | Thailand strikes Cambodia by Friday? | No | 95.4c | 0.0 | yes | yes | 5.01 |
| 2025-07-28 18:05 | sports | IEM Cologne: Falcons vs. FURIA | Falcons | 96.1c | 0.0 |  |  | 0.14 |
| 2025-08-10 01:11 | other | Will the price of Bitcoin be between $118K and $119K on August 10 at 5PM ET? | No | 96.0c | 0.0 |  |  | 0.96 |
| 2025-08-23 01:35 | sports | Bears vs. Chiefs  | Chiefs  | 95.0c | 0.0 |  |  | 0.17 |
| 2025-08-27 01:13 | sports | Royals vs. White Sox | White Sox | 95.0c | 0.0 |  |  | 0.13 |
| 2025-09-06 23:45 | sports | Army vs. Kansas State | Kansas State | 95.0c | 0.0 |  |  | 0.19 |
| 2025-09-24 08:27 | politics | Will Elon Musk post 120-139 tweets from September 23 to September 30, 2025? | No | 95.9c | 0.0 |  |  | 6.45 |
| 2025-09-24 19:56 | other | Will XRP reach $3.00 September 22-28? | Yes | 95.0c | 0.0 |  |  | 4.43 |
| 2025-10-06 08:46 | sports | LoL: Dplus KIA vs Weibo Gaming (BO3) | Dplus KIA | 95.0c | 0.0 |  |  | 2.3 |
| 2025-10-13 17:46 | politics | Trump strikes another drug boat by Oct 15? | No | 95.0c | 0.0 |  |  | 1.11 |
| 2025-10-29 21:21 | politics | Will turnout be between 75% and 78% in the Netherlands Parliamentary Election 2025? | Yes | 95.0c | 0.0 |  | yes | 8.89 |
| 2025-11-01 15:32 | other | Will Shopify (SHOP) beat quarterly earnings? | Yes | 96.8c | 0.0 |  |  | 3.15 |
| 2025-11-10 02:37 | politics | Will Russia capture Myrnohrad by November 15? | No | 96.9c | 0.0 |  |  | 6.12 |
| 2025-11-21 15:47 | politics | Will Trump and Mamdani shake hands for less than 2 seconds on November 21 2025? | No | 96.0c | 0.0 |  | yes | 0.69 |

### Fit (resolved Jan 2024 - Nov 2025): every upset of V4 97-99c, 7 days (74)

| Date (UTC) | Category | Market | Bought | Price | Paid | Disputed | After scheduled end | Days to pay |
|---|---|---|---|---|---|---|---|---|
| 2024-02-02 22:53 | politics | Will Nawaz Sharif be next prime minister of Pakistan? | Yes | 97.9c | 0.0 |  |  | 29.63 |
| 2024-02-09 20:11 | other | Will Kanye release ‘Vultures’ Vol. 1 by Feb 9? | No | 98.0c | 0.0 |  | yes | 0.59 |
| 2024-03-07 08:21 | politics | US government shutdown by Mar 9? | No | 98.9c | 0.0 | yes |  | 4.68 |
| 2024-03-25 13:07 | other | Will 'Ghostbusters: Frozen Empire' gross between $40m-45m opening weekend?  | Yes | 97.0c | 0.0 |  | yes | 0.7 |
| 2024-03-28 13:57 | other | SBF sentence between 30 and 40 years? | Yes | 99.0c | 0.0 |  | yes | 0.21 |
| 2024-04-18 08:38 | politics | Israel military action against Iran by Friday? | No | 97.0c | 0.0 |  |  | 0.94 |
| 2024-04-25 14:57 | other | US bank failure in April? | No | 98.1c | 0.0 |  |  | 1.41 |
| 2024-05-25 18:12 | politics | Will RFK Jr. announce Libertarian Party bid? | No | 98.3c | 0.0 |  |  | 1.25 |
| 2024-06-01 16:41 | politics | Indian Election: Will BJP win a majority of seats? | Yes | 98.0c | 0.0 |  | yes | 3.43 |
| 2024-06-14 01:03 | sports | India vs. Canada  - Cricket T20 World Cup | India | 97.0c | 0.5 |  |  | 1.71 |
| 2024-06-28 07:51 | politics | Will Trump say the debate was "rigged"? | No | 98.0c | 0.0 |  |  | 0.95 |
| 2024-07-13 15:34 | other | Will Elon tweet 100+ times? | No | 97.0c | 0.0 |  |  | 4.13 |
| 2024-07-14 03:50 | politics | Shooter identity released by tonight? | Yes | 99.0c | 0.0 |  | yes | 0.18 |
| 2024-07-16 01:59 | politics | Trump speaks on RNC Day 1? | Yes | 97.0c | 0.0 |  | yes | 0.41 |
| 2024-07-20 07:54 | other | Will Biden drop out on July 21? | No | 97.0c | 0.0 |  |  | 1.57 |
| 2024-07-29 04:30 | politics | Will Nicolas Maduro Win the 2024 Venezuela presidential election? | Yes | 97.0c | 0.0 | yes | yes | 8.59 |
| 2024-07-30 12:01 | other | Will JD Vance say "Couch" before August? | No | 97.1c | 0.0 |  |  | 0.65 |
| 2024-08-04 14:03 | sports | Will Japan win the 3rd most gold medals? | No | 98.0c | 0.0 |  |  | 7.21 |
| 2024-08-04 19:55 | sports | Will Kishane Thompson (JAM) win Gold in 100m? | Yes | 99.0c | 0.0 |  | yes | 0.14 |
| 2024-08-22 23:55 | other | Will Beyoncé perform at the DNC? | Yes | 97.8c | 0.0 |  | yes | 0.25 |
| 2024-09-07 16:35 | other | Will Trump tweet 10-19 times this week? | No | 97.0c | 0.0 |  |  | 6.12 |
| 2024-09-15 16:59 | sports | Will Newcastle beat Wolverhampton? | No | 98.0c | 0.0 |  | yes | 0.15 |
| 2024-09-29 21:26 | other | Will Elon tweet 300 or more times? | No | 97.0c | 0.0 |  |  | 4.85 |
| 2024-10-04 12:47 | other | Will Elon tweet 275-299 times? | Yes | 99.0c | 0.0 |  | yes | 0.21 |
| 2024-10-22 00:56 | other | Will 'Venom: The Last Dance' gross between $45-53m opening weekend? | No | 97.0c | 0.0 |  |  | 6.95 |
| 2024-10-29 05:51 | other | Will Kamala Harris go on SNL? | No | 97.5c | 0.0 |  |  | 5.0 |
| 2024-10-31 20:00 | politics | Will the Republican candidate win Pennsylvania by 1.5%-2.0%?  | No | 97.0c | 0.0 |  |  | 34.34 |
| 2024-11-01 14:21 | other | Solana above $170 on November 1? | Yes | 97.6c | 0.0 |  | yes | 0.17 |
| 2024-11-08 11:05 | politics | Will Fischer win Nebraska senate election by 7+ points? | Yes | 99.0c | 0.0 |  | yes | 24.49 |
| 2024-11-11 15:09 | politics | Will Trump appeal his hush money conviction? | No | 99.0c | 0.0 |  | yes | 79.74 |
| 2024-11-12 11:35 | other | Will Elon tweet 375-399 times November 8-15? | No | 98.8c | 0.0 |  |  | 3.36 |
| 2024-11-27 18:12 | other | Will Elon tweet 475-499 times Nov 22-29? | No | 97.0c | 0.0 |  |  | 2.1 |
| 2024-11-30 17:33 | other | Will Elon tweet less than 300 times Nov 29-Dec 6? | No | 97.0c | 0.0 |  |  | 6.12 |
| 2024-11-30 23:14 | other | Will MrBeast x Ronaldo video get less than 50m views on day 1? | No | 97.0c | 0.0 |  | yes | 0.87 |
| 2024-12-09 23:08 | other | Will @PepMangione release another video by Dec 11? | Yes | 98.0c | 0.0 |  |  | 2.33 |
| 2024-12-10 02:22 | sports | Red Wings vs. Sabres | Sabres | 98.0c | 0.0 |  |  | 0.11 |
| 2024-12-21 03:28 | politics | Will House and Senate pass funding bill by midnight? | Yes | 98.0c | 0.0 |  |  | 0.16 |
| 2025-01-20 15:59 | politics | Will Biden pardon Jim Biden? | No | 97.0c | 0.0 |  | yes | 0.22 |
| 2025-01-30 14:19 | other | Will the Palisades fire be fully contained by January 31? | No | 97.6c | 0.0 |  | yes | 1.6 |
| 2025-02-05 02:59 | sports | Rockets vs. Nets | Rockets | 98.0c | 0.0 |  |  | 0.11 |
| 2025-02-23 17:46 | politics | Will the CDU/CSU win by 6-8%? | No | 97.0c | 0.0 |  | yes | 18.94 |
| 2025-03-01 16:41 | politics | Will Trump issue an executive order on March 1? | No | 98.9c | 0.0 |  | yes | 0.41 |
| 2025-03-03 23:51 | other | Will SpaceX Starship Flight Test 8 launch by March 3? | Yes | 97.0c | 0.0 |  | yes | 0.31 |
| 2025-03-05 05:53 | politics | Will Nancy Pelosi applaud during Trump's address to Congress? | No | 98.0c | 0.0 |  | yes | 0.16 |
| 2025-03-05 21:07 | other | Will the highest temperature in NYC be between 55-56°F on March 5? | No | 97.0c | 0.0 |  | yes | 0.5 |
| 2025-03-18 14:33 | other | Will the highest temperature in NYC be between 61-62°F on March 18? | No | 99.0c | 0.0 |  | yes | 0.74 |
| 2025-03-25 16:49 | other | Will Sydney Sweeney break up with her fiancé before April? | No | 98.7c | 0.0 |  |  | 6.37 |
| 2025-04-08 09:30 | other | Will the highest temperature in London be between 54-55°F on April 9? | No | 99.0c | 0.0 |  |  | 1.74 |
| 2025-04-10 20:54 | sports | Will Manchester United win on 2025-04-10? | Yes | 98.0c | 0.0 |  | yes | 0.17 |
| 2025-04-11 14:30 | other | Will 'King of Kings' make between $18-21m on its domestic opening weekend? | No | 99.0c | 0.0 |  |  | 3.18 |
| 2025-04-30 17:33 | politics | Will the Liberal–National Coalition win less than 45 seats? | No | 98.0c | 0.0 |  |  | 25.73 |
| 2025-05-06 22:21 | sports | Guardians vs. Nationals | Nationals | 97.0c | 0.0 |  |  | 0.29 |
| 2025-05-26 19:51 | politics |  Elon Musk out as Senior Advisor to Trump in May? | No | 97.0c | 0.0 |  |  | 2.71 |
| 2025-06-01 19:02 | politics | Will Karol Nawrocki win by 0-4%? | No | 97.0c | 0.0 |  | yes | 0.6 |
| 2025-06-03 11:00 | politics | Will South Korea presidential election winner get over 50% of votes? | Yes | 98.8c | 0.0 |  |  | 0.63 |
| 2025-06-05 13:14 | other | Will the price of Ethereum be less than $2500 on June 5 at 5 PM ET? | No | 97.3c | 0.0 |  | yes | 0.46 |
| 2025-06-08 15:35 | other | Will the highest temperature in London be between 66-67°F on June 8? | No | 98.7c | 0.0 |  | yes | 0.46 |
| 2025-06-08 17:11 | sports | French Open: Alcaraz vs. Sinner  | Sinner  | 97.0c | 0.0 |  | yes | 0.16 |
| 2025-06-15 21:51 | politics | Will Donald Trump sign an executive order on June 16? | No | 98.0c | 0.0 |  |  | 1.08 |
| 2025-06-24 05:51 | other | Will the highest temperature in London be 80°F or higher on June 24? | No | 98.0c | 0.0 |  |  | 0.51 |
| 2025-07-26 02:42 | politics | Thailand strikes Cambodia by Friday? | No | 97.0c | 0.0 | yes | yes | 4.98 |
| 2025-08-23 02:46 | sports | Bears vs. Chiefs  | Chiefs  | 97.9c | 0.0 |  |  | 0.12 |
| 2025-08-27 01:34 | sports | Royals vs. White Sox | White Sox | 98.0c | 0.0 |  |  | 0.12 |
| 2025-09-07 00:26 | sports | Army vs. Kansas State | Kansas State | 97.0c | 0.0 |  |  | 0.16 |
| 2025-09-20 10:27 | other | Will the price of Ethereum be above $4,200 on September 22? | Yes | 98.7c | 0.0 |  |  | 2.34 |
| 2025-09-23 21:29 | politics | Will Elon Musk post 120-139 tweets from September 23 to September 30, 2025? | No | 98.7c | 0.0 |  |  | 6.91 |
| 2025-10-02 15:04 | other | Will the price of Ethereum be above $4,400 on October 2? | No | 97.0c | 0.0 |  |  | 0.13 |
| 2025-10-03 02:05 | other | Will The Life of a Showgirl’s first-week album sales be 4000000 or more? | No | 98.6c | 0.0 |  |  | 8.09 |
| 2025-10-10 14:17 | other | Will Bitcoin dip to $116,000 October 6-12? | No | 97.0c | 0.0 |  |  | 0.32 |
| 2025-10-14 02:36 | politics | Trump strikes another drug boat by Oct 15? | No | 97.0c | 0.0 |  |  | 0.75 |
| 2025-10-18 04:41 | sports | Blue Jays vs. Mariners Series Winner | Mariners | 98.0c | 0.0 |  |  | 3.02 |
| 2025-10-29 20:17 | politics | Will turnout be between 75% and 78% in the Netherlands Parliamentary Election 2025? | Yes | 97.7c | 0.0 |  | yes | 8.93 |
| 2025-11-12 22:26 | politics | Will Russia capture Myrnohrad by November 15? | No | 97.1c | 0.0 |  |  | 3.3 |
| 2025-11-21 16:02 | politics | Will Trump and Mamdani shake hands for less than 2 seconds on November 21 2025? | No | 97.0c | 0.0 |  | yes | 0.68 |

## Test (resolved Dec 2025 - Nov 2026)

Markets: {'scored': 3600}; payout source: {'gamma': 3600}; Gamma vs on-chain price agreement: 3078 of 3078.

### Test (resolved Dec 2025 - Nov 2026): the rules

| Rule | Entries | Won | Upsets | Mean price | Mean net a $1 | Days locked (median) | R a locked $-year | T-bill | E = R - T (90%) | P trade | P portfolio | Fair-price null | E weighted to frame |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| V1 95-97c, 1 day | 1444 | 94.11% | 85 (85 lost, 0 50-50) | 95.63c | -1.63% | 0.42 | -321.6% | 3.77% | -325.4% (-565.7% to -119.1%) | 0.9974 | 0.9818 | 0.9959 | -285.9% |
| V2 97-99c, 1 day | 2106 | 96.63% | 71 (70 lost, 1 50-50) | 97.88c | -1.28% | 0.36 | -280.2% | 3.77% | -284.0% (-424.4% to -151.5%) | 0.9998 | 0.9949 | 0.9999 | -638.9% |
| V3 95-97c, 7 days | 1993 | 94.08% | 118 (118 lost, 0 50-50) | 95.60c | -1.64% | 0.69 | -229.3% | 3.75% | -233.0% (-378.3% to -107.0%) | 0.9992 | 0.9934 | 0.9996 | -277.7% |
| V4 97-99c, 7 days | 2773 | 96.65% | 93 (92 lost, 1 50-50) | 97.85c | -1.23% | 0.55 | -183.3% | 3.75% | -187.1% (-273.7% to -101.4%) | 0.9999 | 0.9993 | 1.0000 | -358.5% |
| V5 headline, best fit category | 630 | 93.49% | 41 (41 lost, 0 50-50) | 95.66c | -2.27% | 3.00 | -141.6% | 3.76% | -145.3% (-254.9% to -48.6%) | 0.9941 | 0.9928 | 0.9931 | -94.8% |
| 95-99c, 1 day (descriptive) | 2194 | 95.31% | 103 (102 lost, 1 50-50) | 96.73c | -1.48% | 0.41 | -295.7% | 3.77% | -299.5% (-459.3% to -155.6%) | 0.9999 | 0.9966 | 0.9997 | -703.0% |
| 95-99c, 7 days (descriptive) | 2867 | 95.26% | 136 (135 lost, 1 50-50) | 96.65c | -1.46% | 0.68 | -193.2% | 3.75% | -197.0% (-289.8% to -109.9%) | 1.0000 | 0.9986 | 1.0000 | -383.1% |

### Test (resolved Dec 2025 - Nov 2026): by category

| Rule | Category | Entries | Won | Upsets | Mean price | Mean net a $1 | Days (median) | R | E |
|---|---|---|---|---|---|---|---|---|---|
| V1 95-97c, 1 day | sports | 468 | 95.73% | 20 | 95.46c | +0.16% | 0.11 | +337.8% | +334.1% |
| V1 95-97c, 1 day | politics | 373 | 92.23% | 29 | 95.74c | -3.69% | 0.98 | -233.8% | -237.6% |
| V1 95-97c, 1 day | other | 603 | 94.03% | 36 | 95.69c | -1.75% | 0.58 | -864.6% | -868.4% |
| V2 97-99c, 1 day | sports | 729 | 97.26% | 20 | 97.93c | -0.67% | 0.11 | -1578.5% | -1582.2% |
| V2 97-99c, 1 day | politics | 577 | 95.84% | 24 | 97.91c | -2.12% | 1.02 | -159.5% | -163.3% |
| V2 97-99c, 1 day | other | 800 | 96.62% | 27 | 97.81c | -1.22% | 0.58 | -608.4% | -612.1% |
| V3 95-97c, 7 days | sports | 572 | 95.63% | 25 | 95.47c | +0.04% | 0.11 | +64.7% | +61.0% |
| V3 95-97c, 7 days | politics | 630 | 93.49% | 41 | 95.66c | -2.27% | 3.00 | -141.6% | -145.3% |
| V3 95-97c, 7 days | other | 791 | 93.43% | 52 | 95.66c | -2.36% | 1.05 | -492.6% | -496.3% |
| V4 97-99c, 7 days | sports | 859 | 97.32% | 23 | 97.89c | -0.58% | 0.11 | -964.6% | -968.3% |
| V4 97-99c, 7 days | politics | 878 | 96.24% | 33 | 97.84c | -1.65% | 2.86 | -112.5% | -116.3% |
| V4 97-99c, 7 days | other | 1036 | 96.43% | 37 | 97.81c | -1.42% | 1.03 | -279.5% | -283.2% |
| V5 headline, best fit category | politics | 630 | 93.49% | 41 | 95.66c | -2.27% | 3.00 | -141.6% | -145.3% |
| 95-99c, 1 day (descriptive) | sports | 770 | 95.84% | 32 | 96.65c | -0.83% | 0.11 | -1798.8% | -1802.5% |
| 95-99c, 1 day (descriptive) | politics | 598 | 94.82% | 31 | 96.92c | -2.20% | 1.08 | -148.5% | -152.3% |
| 95-99c, 1 day (descriptive) | other | 826 | 95.16% | 40 | 96.66c | -1.57% | 0.65 | -727.7% | -731.4% |
| 95-99c, 7 days (descriptive) | sports | 906 | 95.92% | 37 | 96.60c | -0.73% | 0.11 | -1084.5% | -1088.2% |
| 95-99c, 7 days (descriptive) | politics | 898 | 94.99% | 45 | 96.70c | -1.78% | 3.40 | -106.8% | -110.6% |
| 95-99c, 7 days (descriptive) | other | 1063 | 94.92% | 54 | 96.65c | -1.80% | 1.28 | -318.3% | -322.0% |

### Test (resolved Dec 2025 - Nov 2026): sensitivities, the other side, capacity and money

| Rule | Pay 0.5c more: mean net, E | Slow (15 min later): entries, missed, mean net, E | Days + 1: E | No fee: mean net | Other side: n, won, net | Capacity a chance (median, mean) | All markets a year | $2,000 becomes (trades, worst week) | $700 becomes |
|---|---|---|---|---|---|---|---|---|---|
| V1 95-97c, 1 day | -2.14%, -424.9% | 713, 731, -2.08%, -266.6% | -212.7% | -1.58% | 828, 45, -38.0% | $140, $1,240 | $-3,532,046 | $277 (1384, $-521) | $86 |
| V2 97-99c, 1 day | -1.77%, -392.7% | 1172, 934, -1.58%, -250.6% | -178.8% | -1.25% | 1080, 35, -48.5% | $145, $1,433 | $-2,263,772 | $213 (1905, $-440) | $105 |
| V3 95-97c, 7 days | -2.15%, -303.6% | 1154, 839, -1.86%, -197.8% | -169.6% | -1.59% | 976, 56, -31.5% | $127, $1,450 | $-15,187,229 | $183 (1645, $-274) | $44 |
| V4 97-99c, 7 days | -1.73%, -261.0% | 1705, 1068, -1.37%, -161.1% | -133.9% | -1.21% | 1209, 38, -52.5% | $128, $1,363 | $-1,466,825 | $251 (1875, $-361) | $98 |
| V5 headline, best fit category | -2.78%, -176.8% | 466, 164, -1.19%, -71.1% | -124.7% | -2.26% | 228, 18, +0.2% | $100, $1,798 | $-500,900 | $901 (567, $-333) | $325 |
| 95-99c, 1 day (descriptive) | -1.98%, -399.3% | 1365, 829, -1.23%, -185.2% | -195.0% | -1.44% | 1165, 53, -46.3% | $121, $1,085 | $-5,817,140 | $88 (1836, $-410) | $65 |
| 95-99c, 7 days (descriptive) | -1.96%, -263.5% | 1944, 923, -1.28%, -140.6% | -145.4% | -1.41% | 1280, 63, -47.1% | $115, $1,209 | $-16,001,728 | $211 (2009, $-357) | $42 |

### Test (resolved Dec 2025 - Nov 2026): calibration, first trade in each price bucket within 7 day(s) of the scheduled end

| Price bucket | Category | Markets | Mean price | Won | Lost | Won % (95% CI) | Won % minus price |
|---|---|---|---|---|---|---|---|
| 0.90-0.95 | all | 1961 | 92.25c | 1766 | 195 | 90.06% (88.7-91.3) | -2.19 |
| 0.90-0.95 | sports | 629 | 91.97c | 572 | 57 | 90.94% (88.4-92.9) | -1.03 |
| 0.90-0.95 | politics | 597 | 92.35c | 532 | 65 | 89.11% (86.4-91.4) | -3.24 |
| 0.90-0.95 | other | 735 | 92.41c | 662 | 73 | 90.07% (87.7-92.0) | -2.35 |
| 0.95-0.96 | all | 1585 | 95.19c | 1486 | 99 | 93.75% (92.5-94.8) | -1.43 |
| 0.95-0.96 | sports | 436 | 95.11c | 415 | 21 | 95.18% (92.7-96.8) | +0.07 |
| 0.95-0.96 | politics | 509 | 95.22c | 475 | 34 | 93.32% (90.8-95.2) | -1.90 |
| 0.95-0.96 | other | 640 | 95.21c | 596 | 44 | 93.12% (90.9-94.8) | -2.09 |
| 0.96-0.97 | all | 1686 | 96.26c | 1601 | 85 | 94.96% (93.8-95.9) | -1.30 |
| 0.96-0.97 | sports | 424 | 96.17c | 411 | 13 | 96.93% (94.8-98.2) | +0.77 |
| 0.96-0.97 | politics | 566 | 96.28c | 531 | 35 | 93.82% (91.5-95.5) | -2.47 |
| 0.96-0.97 | other | 696 | 96.29c | 659 | 37 | 94.68% (92.8-96.1) | -1.61 |
| 0.97-0.98 | all | 1903 | 97.28c | 1825 | 77 | 95.90% (94.9-96.7) | -1.38 |
| 0.97-0.98 | sports | 483 | 97.20c | 466 | 16 | 96.48% (94.4-97.8) | -0.72 |
| 0.97-0.98 | politics | 634 | 97.32c | 608 | 26 | 95.90% (94.1-97.2) | -1.42 |
| 0.97-0.98 | other | 786 | 97.29c | 751 | 35 | 95.55% (93.9-96.8) | -1.75 |
| 0.98-0.99 | all | 2297 | 98.32c | 2231 | 66 | 97.13% (96.4-97.7) | -1.20 |
| 0.98-0.99 | sports | 600 | 98.28c | 587 | 13 | 97.83% (96.3-98.7) | -0.45 |
| 0.98-0.99 | politics | 783 | 98.36c | 761 | 22 | 97.19% (95.8-98.1) | -1.17 |
| 0.98-0.99 | other | 914 | 98.32c | 883 | 31 | 96.61% (95.2-97.6) | -1.72 |
| 0.99-1.00 | all | 3048 | 99.28c | 3002 | 46 | 98.49% (98.0-98.9) | -0.79 |
| 0.99-1.00 | sports | 792 | 99.24c | 786 | 6 | 99.24% (98.4-99.7) | +0.00 |
| 0.99-1.00 | politics | 1097 | 99.36c | 1081 | 16 | 98.54% (97.6-99.1) | -0.82 |
| 0.99-1.00 | other | 1159 | 99.24c | 1135 | 24 | 97.93% (96.9-98.6) | -1.31 |

### Test (resolved Dec 2025 - Nov 2026): calibration, first trade in each price bucket within 1 day(s) of the scheduled end

| Price bucket | Category | Markets | Mean price | Won | Lost | Won % (95% CI) | Won % minus price |
|---|---|---|---|---|---|---|---|
| 0.90-0.95 | all | 1422 | 92.31c | 1293 | 129 | 90.93% (89.3-92.3) | -1.38 |
| 0.90-0.95 | sports | 508 | 92.02c | 465 | 43 | 91.54% (88.8-93.7) | -0.48 |
| 0.90-0.95 | politics | 357 | 92.44c | 318 | 39 | 89.08% (85.4-91.9) | -3.37 |
| 0.90-0.95 | other | 557 | 92.48c | 510 | 47 | 91.56% (89.0-93.6) | -0.92 |
| 0.95-0.96 | all | 1111 | 95.19c | 1042 | 69 | 93.79% (92.2-95.1) | -1.40 |
| 0.95-0.96 | sports | 359 | 95.11c | 342 | 17 | 95.26% (92.5-97.0) | +0.15 |
| 0.95-0.96 | politics | 272 | 95.24c | 250 | 22 | 91.91% (88.1-94.6) | -3.33 |
| 0.95-0.96 | other | 480 | 95.22c | 450 | 30 | 93.75% (91.2-95.6) | -1.47 |
| 0.96-0.97 | all | 1175 | 96.27c | 1114 | 61 | 94.81% (93.4-95.9) | -1.47 |
| 0.96-0.97 | sports | 334 | 96.16c | 324 | 10 | 97.01% (94.6-98.4) | +0.84 |
| 0.96-0.97 | politics | 316 | 96.33c | 291 | 25 | 92.09% (88.6-94.6) | -4.24 |
| 0.96-0.97 | other | 525 | 96.31c | 499 | 26 | 95.05% (92.8-96.6) | -1.26 |
| 0.97-0.98 | all | 1378 | 97.28c | 1320 | 57 | 95.79% (94.6-96.7) | -1.49 |
| 0.97-0.98 | sports | 391 | 97.20c | 376 | 14 | 96.16% (93.8-97.7) | -1.04 |
| 0.97-0.98 | politics | 377 | 97.34c | 359 | 18 | 95.23% (92.6-97.0) | -2.11 |
| 0.97-0.98 | other | 610 | 97.30c | 585 | 25 | 95.90% (94.0-97.2) | -1.40 |
| 0.98-0.99 | all | 1707 | 98.33c | 1659 | 48 | 97.19% (96.3-97.9) | -1.14 |
| 0.98-0.99 | sports | 499 | 98.29c | 489 | 10 | 98.00% (96.4-98.9) | -0.30 |
| 0.98-0.99 | politics | 498 | 98.37c | 481 | 17 | 96.59% (94.6-97.9) | -1.78 |
| 0.98-0.99 | other | 710 | 98.32c | 689 | 21 | 97.04% (95.5-98.1) | -1.28 |
| 0.99-1.00 | all | 2574 | 99.35c | 2540 | 34 | 98.68% (98.2-99.1) | -0.67 |
| 0.99-1.00 | sports | 665 | 99.25c | 659 | 6 | 99.10% (98.0-99.6) | -0.15 |
| 0.99-1.00 | politics | 834 | 99.44c | 822 | 12 | 98.56% (97.5-99.2) | -0.88 |
| 0.99-1.00 | other | 1075 | 99.34c | 1059 | 16 | 98.51% (97.6-99.1) | -0.83 |

### Test (resolved Dec 2025 - Nov 2026): calibration, snapshot: the leader's price at the last trade in the hour before 7 day(s) before the scheduled end (descriptive, added after the fit period was read)

| Price bucket | Category | Markets | Mean price | Won | Lost | Won % (95% CI) | Won % minus price |
|---|---|---|---|---|---|---|---|
| 0.50-0.70 | all | 97 | 58.92c | 55 | 40 | 56.70% (46.8-66.1) | -2.22 |
| 0.50-0.70 | sports | 79 | 58.42c | 42 | 35 | 53.16% (42.3-63.8) | -5.26 |
| 0.50-0.70 | politics | 17 | 61.28c | 13 | 4 | 76.47% (52.7-90.4) | +15.19 |
| 0.50-0.70 | other | 1 | 57.83c | 0 | 1 | 0.00% (0.0-79.3) | -57.83 |
| 0.70-0.80 | all | 33 | 74.39c | 24 | 9 | 72.73% (55.8-84.9) | -1.66 |
| 0.70-0.80 | sports | 17 | 73.68c | 12 | 5 | 70.59% (46.9-86.7) | -3.09 |
| 0.70-0.80 | politics | 14 | 75.52c | 10 | 4 | 71.43% (45.4-88.3) | -4.09 |
| 0.70-0.80 | other | 2 | 72.50c | 2 | 0 | 100.00% (34.2-100.0) | +27.50 |
| 0.80-0.90 | all | 44 | 85.70c | 37 | 7 | 84.09% (70.6-92.1) | -1.61 |
| 0.80-0.90 | sports | 11 | 84.59c | 10 | 1 | 90.91% (62.3-98.4) | +6.32 |
| 0.80-0.90 | politics | 32 | 85.96c | 26 | 6 | 81.25% (64.7-91.1) | -4.71 |
| 0.80-0.90 | other | 1 | 89.60c | 1 | 0 | 100.00% (20.7-100.0) | +10.40 |
| 0.90-0.95 | all | 34 | 92.05c | 32 | 2 | 94.12% (80.9-98.4) | +2.07 |
| 0.90-0.95 | sports | 7 | 91.46c | 6 | 1 | 85.71% (48.7-97.4) | -5.74 |
| 0.90-0.95 | politics | 26 | 92.25c | 25 | 1 | 96.15% (81.1-99.3) | +3.91 |
| 0.90-0.95 | other | 1 | 90.93c | 1 | 0 | 100.00% (20.7-100.0) | +9.07 |
| 0.95-0.97 | all | 20 | 95.98c | 20 | 0 | 100.00% (83.9-100.0) | +4.02 |
| 0.95-0.97 | sports | 1 | 95.60c | 1 | 0 | 100.00% (20.7-100.0) | +4.40 |
| 0.95-0.97 | politics | 17 | 95.95c | 17 | 0 | 100.00% (81.6-100.0) | +4.05 |
| 0.95-0.97 | other | 2 | 96.45c | 2 | 0 | 100.00% (34.2-100.0) | +3.55 |
| 0.97-0.99 | all | 30 | 98.09c | 30 | 0 | 100.00% (88.6-100.0) | +1.91 |
| 0.97-0.99 | sports | 3 | 98.16c | 3 | 0 | 100.00% (43.8-100.0) | +1.84 |
| 0.97-0.99 | politics | 24 | 98.16c | 24 | 0 | 100.00% (86.2-100.0) | +1.84 |
| 0.97-0.99 | other | 3 | 97.48c | 3 | 0 | 100.00% (43.8-100.0) | +2.52 |
| 0.99-1.00 | all | 44 | 99.65c | 44 | 0 | 100.00% (92.0-100.0) | +0.35 |
| 0.99-1.00 | sports | 2 | 99.90c | 2 | 0 | 100.00% (34.2-100.0) | +0.10 |
| 0.99-1.00 | politics | 36 | 99.62c | 36 | 0 | 100.00% (90.4-100.0) | +0.38 |
| 0.99-1.00 | other | 6 | 99.80c | 6 | 0 | 100.00% (61.0-100.0) | +0.20 |

### Test (resolved Dec 2025 - Nov 2026): calibration, snapshot: the leader's price at the last trade in the hour before 1 day(s) before the scheduled end (descriptive, added after the fit period was read)

| Price bucket | Category | Markets | Mean price | Won | Lost | Won % (95% CI) | Won % minus price |
|---|---|---|---|---|---|---|---|
| 0.50-0.70 | all | 213 | 59.82c | 124 | 86 | 58.22% (51.5-64.6) | -1.60 |
| 0.50-0.70 | sports | 54 | 58.60c | 30 | 21 | 55.56% (42.4-68.0) | -3.05 |
| 0.50-0.70 | politics | 52 | 59.53c | 30 | 22 | 57.69% (44.2-70.1) | -1.83 |
| 0.50-0.70 | other | 107 | 60.58c | 64 | 43 | 59.81% (50.3-68.6) | -0.76 |
| 0.70-0.80 | all | 106 | 74.72c | 69 | 37 | 65.09% (55.6-73.5) | -9.63 |
| 0.70-0.80 | sports | 28 | 74.39c | 17 | 11 | 60.71% (42.4-76.4) | -13.67 |
| 0.70-0.80 | politics | 29 | 74.82c | 21 | 8 | 72.41% (54.3-85.3) | -2.41 |
| 0.70-0.80 | other | 49 | 74.86c | 31 | 18 | 63.27% (49.3-75.3) | -11.60 |
| 0.80-0.90 | all | 114 | 84.93c | 92 | 22 | 80.70% (72.5-86.9) | -4.23 |
| 0.80-0.90 | sports | 14 | 85.01c | 13 | 1 | 92.86% (68.5-98.7) | +7.85 |
| 0.80-0.90 | politics | 32 | 84.78c | 27 | 5 | 84.38% (68.2-93.1) | -0.41 |
| 0.80-0.90 | other | 68 | 84.98c | 52 | 16 | 76.47% (65.1-85.0) | -8.51 |
| 0.90-0.95 | all | 86 | 92.57c | 81 | 5 | 94.19% (87.1-97.5) | +1.62 |
| 0.90-0.95 | sports | 9 | 92.71c | 7 | 2 | 77.78% (45.3-93.7) | -14.93 |
| 0.90-0.95 | politics | 27 | 92.55c | 24 | 3 | 88.89% (71.9-96.1) | -3.66 |
| 0.90-0.95 | other | 50 | 92.55c | 50 | 0 | 100.00% (92.9-100.0) | +7.45 |
| 0.95-0.97 | all | 50 | 95.94c | 45 | 5 | 90.00% (78.6-95.7) | -5.94 |
| 0.95-0.97 | politics | 22 | 95.90c | 21 | 1 | 95.45% (78.2-99.2) | -0.45 |
| 0.95-0.97 | other | 28 | 95.97c | 24 | 4 | 85.71% (68.5-94.3) | -10.25 |
| 0.97-0.99 | all | 107 | 98.11c | 101 | 6 | 94.39% (88.3-97.4) | -3.72 |
| 0.97-0.99 | sports | 2 | 97.60c | 1 | 1 | 50.00% (9.5-90.5) | -47.60 |
| 0.97-0.99 | politics | 43 | 98.19c | 42 | 1 | 97.67% (87.9-99.6) | -0.51 |
| 0.97-0.99 | other | 62 | 98.07c | 58 | 4 | 93.55% (84.6-97.5) | -4.53 |
| 0.99-1.00 | all | 209 | 99.65c | 209 | 0 | 100.00% (98.2-100.0) | +0.35 |
| 0.99-1.00 | sports | 4 | 99.29c | 4 | 0 | 100.00% (51.0-100.0) | +0.71 |
| 0.99-1.00 | politics | 94 | 99.66c | 94 | 0 | 100.00% (96.1-100.0) | +0.34 |
| 0.99-1.00 | other | 111 | 99.65c | 111 | 0 | 100.00% (96.7-100.0) | +0.35 |

### Test (resolved Dec 2025 - Nov 2026): every upset of V1 95-97c, 1 day (85)

| Date (UTC) | Category | Market | Bought | Price | Paid | Disputed | After scheduled end | Days to pay |
|---|---|---|---|---|---|---|---|---|
| 2025-10-25 12:12 | politics | Will LLA hold the most seats in the Chamber of Deputies following the 2025 Argentina election? | No | 95.1c | 0.0 |  |  | 45.94 |
| 2025-12-01 17:11 | other | Will the price of Bitcoin be above $90,000 on December 2? | No | 96.7c | 0.0 |  |  | 1.09 |
| 2025-12-04 09:26 | other | Will the highest temperature in New York City be between 43-44°F on December 4? | No | 96.4c | 0.0 |  |  | 0.99 |
| 2025-12-05 08:43 | politics | Will Elon Musk post 240-259 tweets from November 28 to December 5, 2025? | No | 96.0c | 0.0 |  |  | 0.53 |
| 2025-12-07 19:01 | politics | Will Daniel Baluta finish second in the 2025 Bucharest mayoral by-election? | Yes | 95.0c | 0.0 |  | yes | 0.47 |
| 2025-12-07 19:26 | politics | Will Ciprian Ciucu get between 35% and 40% of the vote in the Bucharest Mayoral election? | No | 95.0c | 0.0 |  | yes | 0.47 |
| 2025-12-08 17:07 | other | Will the price of Ethereum be above $3,300 on December 9? | No | 96.2c | 0.0 |  |  | 1.12 |
| 2025-12-20 03:08 | politics | Will Trump say "Tom" or "Homan" at Rocky Mount events on Friday? | Yes | 95.5c | 0.0 |  | yes | 0.2 |
| 2025-12-24 09:12 | sports | LoL: Oh My God vs LNG Esports (BO3) | Oh My God | 95.0c | 0.0 |  |  | 0.12 |
| 2025-12-29 04:42 | sports | Will the match end in a draw or not be completed? | No | 96.0c | 0.0 |  |  | 1.8 |
| 2025-12-30 23:23 | politics | Will Trump veto a bill in 2025? | No | 95.7c | 0.0 |  |  | 0.33 |
| 2026-01-08 14:39 | other | Will the highest temperature in Dallas be between 70-71°F on January 9? | No | 95.0c | 0.0 |  |  | 1.81 |
| 2026-01-26 22:55 | other | Will the highest temperature in Seattle be between 46-47°F on January 26? | No | 95.0c | 0.0 |  | yes | 0.55 |
| 2026-02-02 03:07 | politics | Will turnout in the first round of the 2026 Costa Rican Presidential Election be between 66% and 68%? | Yes | 96.3c | 0.0 |  | yes | 30.1 |
| 2026-02-07 10:45 | politics | Will the People’s Party (PPLE) win between 120 and 134 seats in the 2026 Thai legislative election? | No | 95.6c | 0.0 |  |  | 25.43 |
| 2026-02-27 02:34 | politics | Will Israel strike 2 countries in February 2026? | No | 96.9c | 0.0 |  |  | 2.39 |
| 2026-03-04 15:18 | politics | Will Elon Musk post 40-64 tweets from March 2 to March 4, 2026? | Yes | 96.0c | 0.0 |  |  | 0.19 |
| 2026-03-04 19:49 | sports | Counter-Strike: paiN vs G2 - Map 2 Winner | G2 | 95.0c | 0.0 |  |  | 0.15 |
| 2026-03-15 23:35 | other | Will The Girl Who Cried Pearls win Best Animated Short Film at the 98th Academy Awards? | No | 95.4c | 0.0 |  | yes | 0.21 |
| 2026-03-22 20:02 | politics | Will Catherine Trautmann be the next mayor of Strasbourg? | No | 96.0c | 0.0 |  | yes | 6.01 |
| 2026-03-26 14:02 | other | Will the highest temperature in New York City be between 66-67°F on March 27? | No | 96.8c | 0.0 |  |  | 1.75 |
| 2026-03-28 19:37 | sports | Counter-Strike: Rune Eaters vs Bebop - Map 2 Winner | Rune Eaters | 96.0c | 0.0 |  |  | 0.17 |
| 2026-03-30 02:51 | other | Will the highest temperature in Hong Kong be 28°C on March 30? | No | 95.0c | 0.0 |  |  | 1.1 |
| 2026-03-30 21:05 | politics | Will Iran successfully target shipping on March 30, 2026? | No | 95.8c | 0.0 |  |  | 0.89 |
| 2026-04-05 01:25 | sports | Will New York City FC win on 2026-04-04? | Yes | 95.0c | 0.0 |  | yes | 0.1 |
| 2026-04-11 13:53 | sports | Will Real Sociedad de Fútbol win on 2026-04-11? | Yes | 95.0c | 0.0 |  | yes | 0.1 |
| 2026-04-13 22:41 | politics | Will turnout in the first round of the 2026 Peruvian presidential election be between 70% and 75%? | No | 96.8c | 0.0 |  | yes | 33.73 |
| 2026-04-15 05:32 | politics | Will Elon Musk post 65-89 tweets from April 13 to April 15, 2026? | No | 95.0c | 0.0 |  |  | 1.01 |
| 2026-04-16 17:05 | politics | Will Donald Trump post 140-159 Truth Social posts from April 10 to April 17, 2026? | No | 95.0c | 0.0 |  |  | 1.1 |
| 2026-04-21 20:10 | politics | US x Iran ceasefire extended by April 22, 2026? | Yes | 95.0c | 0.0 | yes | yes | 9.18 |
| 2026-04-25 03:14 | other | Will the highest temperature in Chicago be between 54-55°F on April 25? | No | 96.6c | 0.0 |  |  | 1.24 |
| 2026-04-28 20:02 | other | Will the highest temperature in Dallas be 73°F or below on April 29? | Yes | 96.0c | 0.0 |  |  | 0.51 |
| 2026-05-02 17:35 | sports | Deportivo Alavés vs. Athletic Club: O/U 4.5 | Under | 96.0c | 0.0 |  | yes | 0.17 |
| 2026-05-07 02:12 | other | Will the highest temperature in Buenos Aires be 21°C on May 7? | No | 95.0c | 0.0 |  |  | 1.08 |
| 2026-05-08 05:20 | other | Will the highest temperature in Toronto be 12°C on May 8? | No | 95.0c | 0.0 |  |  | 1.0 |
| 2026-05-08 11:26 | politics | Will Rowenna Davis win the 2026 London Borough of Croydon mayoral election? | Yes | 96.0c | 0.0 |  | yes | 0.3 |
| 2026-05-10 11:41 | politics | US forces in Venezuela again by June 30, 2026? | No | 95.0c | 0.0 | yes | yes | 50.53 |
| 2026-05-11 19:21 | politics | Will Donald Trump post 200+ Truth Social posts from May 5 to May 12, 2026? | No | 95.0c | 0.0 |  |  | 0.47 |
| 2026-05-12 15:40 | other | Will the highest temperature in Lagos be 33°C on May 12? | Yes | 96.3c | 0.0 |  | yes | 0.26 |
| 2026-05-15 04:16 | politics | Will Trump say "Iran" during events with Xi Jinping? | Yes | 96.0c | 0.0 | yes | yes | 7.85 |
| 2026-05-23 08:12 | other | Will Ethereum reach $2,100 on May 23? | No | 96.0c | 0.0 |  |  | 0.63 |
| 2026-05-26 22:22 | sports | LoL: Estral Esports vs paiN Gaming Academy - Game 3 Winner | Estral Esports | 96.0c | 0.0 |  |  | 0.12 |
| 2026-05-30 21:06 | politics | Will Trump speak to Ahmed al-Sharaa in May? | No | 96.9c | 0.0 |  |  | 4.43 |
| 2026-06-03 09:01 | politics | Will Chong Won-oh win the 2026 Seoul Mayoral Election | Yes | 95.0c | 0.0 |  | yes | 0.92 |
| 2026-06-03 09:01 | politics | Will Oh Se-hoon win the 2026 Seoul Mayoral Election by less than 3%? | No | 96.8c | 0.0 |  | yes | 2.11 |
| 2026-06-04 18:52 | sports | Will Sweden win on 2026-06-04? | Yes | 95.1c | 0.0 |  | yes | 0.09 |
| 2026-06-05 13:10 | sports | Thailand vs. Kuwait: O/U 3.5 | Under | 96.4c | 0.0 |  | yes | 0.08 |
| 2026-06-07 03:49 | other | Will the highest temperature in Taipei be 34°C on June 7? | Yes | 96.0c | 0.0 |  |  | 0.54 |
| 2026-06-10 13:00 | other | Will the highest temperature in Taipei be 24°C on June 11? | No | 95.6c | 0.0 |  |  | 1.18 |
| 2026-06-10 20:25 | other | Will the highest temperature in San Francisco be between 90-91°F on June 11? | No | 97.0c | 0.0 |  |  | 1.5 |
| 2026-06-17 21:22 | sports | England vs. Croatia: O/U 10.5 Total Corners | Over | 95.9c | 0.0 |  | yes | 0.04 |
| 2026-06-28 03:33 | sports | Exact Score: Algeria 3 - 3 Austria? | No | 95.0c | 0.0 |  | yes | 0.04 |
| 2026-07-13 22:59 | politics | Will Tayte Willows win the 2026 Cornwall-Meadowbank PEI Legislative Assembly by-election? | No | 96.0c | 0.0 |  |  | 0.15 |
| 2026-07-20 09:53 | other | Will the highest temperature in Houston be between 94-95°F on July 20? | No | 96.8c | 0.0 |  |  | 0.85 |
| 2026-07-26 16:21 | sports | KFUM-Kameratene Oslo vs. Molde FK: O/U 5.5 | Under | 95.0c | 0.0 |  | yes | 0.12 |
| 2026-07-28 22:38 | other | Will the highest temperature in Chengdu be 34°C or higher on July 29? | No | 95.7c | 0.0 |  |  | 0.99 |
| 2026-08-03 13:17 | other | Will the highest temperature in Cape Town be 18°C or below on August 4? | No | 96.0c | 0.0 |  |  | 1.38 |
| 2026-08-05 00:14 | politics | Will Abdul El-Sayed win Macomb County in the Michigan Senate Democratic primary? | Yes | 95.0c | 0.0 |  | yes | 1.17 |
| 2026-08-14 20:50 | sports | Will Wolverhampton Wanderers FC vs. Blackburn Rovers FC end in a draw? | No | 95.0c | 0.0 |  | yes | 0.11 |
| 2026-08-18 14:29 | other | Will the highest temperature in Munich be 31°C on August 19? | No | 95.0c | 0.0 |  |  | 1.36 |
| 2026-08-19 15:19 | other | Will Ethereum reach $2,100 on August 19? | No | 95.0c | 0.0 |  |  | 0.04 |
| 2026-08-22 07:08 | other | Will the highest temperature in Shanghai be 30°C on August 22? | Yes | 95.0c | 0.0 |  |  | 0.39 |
| 2026-08-23 14:13 | other | Will the highest temperature in Hong Kong be 33°C on August 24? | No | 96.0c | 0.0 |  |  | 1.53 |
| 2026-08-30 00:30 | sports | Valorant: MIBR vs Evil Geniuses - Map 1 Winner | MIBR | 95.0c | 0.0 |  |  | 0.12 |
| 2026-09-01 14:17 | other | Will the highest temperature in Hong Kong be 31°C on September 2? | No | 95.9c | 0.0 |  |  | 1.68 |
| 2026-09-05 10:12 | other | Will the highest temperature in Madrid be 36°C on September 5? | No | 95.0c | 0.0 |  |  | 0.52 |
| 2026-09-06 10:53 | politics | Will Linke win less than 9% of all valid second votes? | No | 95.8c | 0.0 |  |  | 1.19 |
| 2026-09-06 16:00 | politics | Will SPD win at least 9% of all valid second votes? | No | 95.0c | 0.0 |  |  | 1.01 |
| 2026-09-10 09:13 | sports | Counter-Strike: TEIKO vs Gothboiclique (BO1) - Roman Imperium Cup Group A | TEIKO | 95.0c | 0.0 |  |  | 0.19 |
| 2026-09-10 18:13 | politics | Will Donald Trump post 160-179 Truth Social posts from September 4 to September 11, 2026? | No | 96.3c | 0.0 |  |  | 0.99 |
| 2026-09-20 16:19 | other | Will the price of Bitcoin be above $84,000 on September 21? | No | 96.8c | 0.0 |  |  | 1.0 |
| 2026-09-26 14:58 | other | Will "Forgotten Island" Opening Weekend Box Office be between 13m and 16m? | No | 96.0c | 0.0 |  |  | 2.28 |
| 2026-09-27 16:23 | sports | Denmark vs. Wales: 1st Half O/U 0.5 | Over | 95.0c | 0.0 |  | yes | 0.15 |
| 2026-10-01 13:33 | sports | Azerbaijan vs. Liechtenstein: O/U 0.5 | Over | 95.4c | 0.0 |  |  | 0.27 |
| 2026-10-02 14:14 | other | Will Bitcoin dip to $84,000 on October 2? | No | 95.7c | 0.0 |  |  | 0.19 |
| 2026-10-06 09:05 | other | Will Ethereum dip to $2,650 on October 6? | No | 95.0c | 0.0 |  |  | 0.71 |
| 2026-10-14 17:18 | sports | LASK Linz vs. Liverpool FC: LASK Linz O/U 2.5 | Under | 96.5c | 0.0 |  | yes | 0.07 |
| 2026-10-19 15:22 | other | Will the price of Ethereum be above $2,400 on October 19? | Yes | 95.0c | 0.0 |  |  | 0.04 |
| 2026-10-23 16:00 | other | Will the price of Bitcoin be between $78,000 and $80,000 on October 24? | No | 96.3c | 0.0 |  |  | 1.04 |
| 2026-11-03 14:37 | politics | Will the Republican Party hold exactly 44 Senate seats after the 2026 midterm elections? | No | 95.0c | 0.0 |  |  | 14.64 |
| 2026-11-08 18:17 | other | Will Bitcoin reach $76,000 November 2-8? | Yes | 96.0c | 0.0 |  |  | 0.45 |
| 2026-11-17 20:00 | other | Will the highest temperature in New York City be between 58-59°F on November 17? | No | 95.0c | 0.0 |  | yes | 0.42 |
| 2026-11-20 14:26 | other | Will the price of Ethereum be above $1,700 on November 20? | Yes | 96.2c | 0.0 |  |  | 0.11 |
| 2026-11-21 17:10 | sports | Kocaelispor vs. Fenerbahçe SK: O/U 3.5 | Under | 95.0c | 0.0 |  | yes | 0.12 |
| 2026-11-22 18:22 | other | Will the highest temperature in New York City be between 62-63°F on November 22? | No | 95.0c | 0.0 |  | yes | 0.49 |

### Test (resolved Dec 2025 - Nov 2026): every upset of V2 97-99c, 1 day (71)

| Date (UTC) | Category | Market | Bought | Price | Paid | Disputed | After scheduled end | Days to pay |
|---|---|---|---|---|---|---|---|---|
| 2025-10-25 22:33 | politics | Will LLA hold the most seats in the Chamber of Deputies following the 2025 Argentina election? | No | 97.4c | 0.0 |  |  | 45.51 |
| 2025-12-01 17:15 | other | Will the price of Bitcoin be above $90,000 on December 2? | No | 97.0c | 0.0 |  |  | 1.09 |
| 2025-12-03 12:58 | other | Will the highest temperature in New York City be between 43-44°F on December 4? | No | 99.0c | 0.0 |  |  | 1.84 |
| 2025-12-05 08:43 | politics | Will Elon Musk post 240-259 tweets from November 28 to December 5, 2025? | No | 97.0c | 0.0 |  |  | 0.53 |
| 2025-12-06 13:50 | politics | Will Ciprian Ciucu get between 35% and 40% of the vote in the Bucharest Mayoral election? | No | 98.2c | 0.0 |  |  | 1.7 |
| 2025-12-08 17:45 | other | Will the price of Ethereum be above $3,300 on December 9? | No | 97.2c | 0.0 |  |  | 1.09 |
| 2025-12-20 03:08 | politics | Will Trump say "Tom" or "Homan" at Rocky Mount events on Friday? | Yes | 97.0c | 0.0 |  | yes | 0.2 |
| 2025-12-29 01:07 | sports | Will the match end in a draw or not be completed? | No | 98.0c | 0.0 |  |  | 1.95 |
| 2026-01-26 23:02 | other | Will the highest temperature in Seattle be between 46-47°F on January 26? | No | 97.0c | 0.0 |  | yes | 0.54 |
| 2026-01-28 17:49 | sports | Valorant: GIANTX vs Pcific Esports - Map 2 Winner | GIANTX | 97.7c | 0.0 |  |  | 0.16 |
| 2026-02-07 13:59 | politics | Will the People’s Party (PPLE) win between 120 and 134 seats in the 2026 Thai legislative election? | No | 98.8c | 0.0 |  |  | 25.3 |
| 2026-02-27 08:59 | politics | Will Trump talk to Mohammed bin Salman in February? | No | 98.0c | 0.0 |  |  | 1.96 |
| 2026-02-28 07:06 | sports | Counter-Strike: Legion vs THUNDER dOWNUNDER (BO3) - PGL Bucharest: Asian Closed Qualifier Group Stage | THUNDER dOWNUNDER | 98.0c | 0.0 |  |  | 1.14 |
| 2026-03-04 19:48 | sports | Counter-Strike: paiN vs G2 - Map 2 Winner | G2 | 97.0c | 0.0 |  |  | 0.15 |
| 2026-03-26 13:12 | other | Will the highest temperature in New York City be between 66-67°F on March 27? | No | 97.0c | 0.0 |  |  | 1.78 |
| 2026-03-29 03:49 | politics | Will the number of US flights delayed on March 29 be less than 6,000? | No | 99.0c | 0.0 |  | yes | 1.62 |
| 2026-03-30 01:30 | politics | Will Iran successfully target shipping on March 30, 2026? | No | 97.0c | 0.0 |  |  | 1.7 |
| 2026-03-30 03:10 | other | Will the highest temperature in Hong Kong be 28°C on March 30? | No | 97.6c | 0.0 |  |  | 1.08 |
| 2026-03-31 12:32 | other | Will Palantir (PLTR) close above $146 end of March? | No | 99.0c | 0.0 |  |  | 0.4 |
| 2026-04-11 13:58 | sports | Will Real Sociedad de Fútbol win on 2026-04-11? | Yes | 97.0c | 0.0 |  | yes | 0.1 |
| 2026-04-11 18:21 | sports | FC Barcelona vs. RCD Espanyol de Barcelona: O/U 4.5 | Under | 97.4c | 0.0 |  | yes | 0.15 |
| 2026-04-14 10:53 | politics | Will turnout in the first round of the 2026 Peruvian presidential election be between 70% and 75%? | No | 98.8c | 0.0 |  | yes | 33.22 |
| 2026-04-15 06:00 | politics | Will Elon Musk post 65-89 tweets from April 13 to April 15, 2026? | No | 97.0c | 0.0 |  |  | 0.99 |
| 2026-04-16 17:28 | politics | Will Donald Trump post 140-159 Truth Social posts from April 10 to April 17, 2026? | No | 97.9c | 0.0 |  |  | 1.08 |
| 2026-04-21 20:10 | politics | US x Iran ceasefire extended by April 22, 2026? | Yes | 99.0c | 0.0 | yes | yes | 9.18 |
| 2026-04-24 13:55 | other | Will the highest temperature in Chicago be between 54-55°F on April 25? | No | 98.5c | 0.0 |  |  | 1.8 |
| 2026-04-28 18:59 | other | Will the highest temperature in Dallas be 73°F or below on April 29? | Yes | 98.5c | 0.0 |  |  | 0.56 |
| 2026-04-29 18:02 | politics | Will one person dissent the April Fed decision? | No | 99.0c | 0.0 |  | yes | 0.18 |
| 2026-05-07 02:50 | other | Will the highest temperature in Buenos Aires be 21°C on May 7? | No | 97.0c | 0.0 |  |  | 1.06 |
| 2026-05-08 10:52 | other | Will the highest temperature in Toronto be 12°C on May 8? | No | 97.0c | 0.0 |  |  | 0.77 |
| 2026-05-08 11:40 | politics | Will Rowenna Davis win the 2026 London Borough of Croydon mayoral election? | Yes | 98.0c | 0.0 |  | yes | 0.29 |
| 2026-05-10 10:25 | other | Will XRP reach $1.50 May 4-10? | No | 99.0c | 0.0 |  |  | 0.51 |
| 2026-05-11 19:38 | politics | Will Donald Trump post 200+ Truth Social posts from May 5 to May 12, 2026? | No | 97.5c | 0.0 |  |  | 0.45 |
| 2026-05-12 16:31 | other | Will the highest temperature in Lagos be 33°C on May 12? | Yes | 97.0c | 0.0 |  | yes | 0.22 |
| 2026-05-15 03:58 | politics | Will Trump say "Iran" during events with Xi Jinping? | Yes | 98.6c | 0.0 | yes | yes | 7.86 |
| 2026-05-18 13:20 | sports | Counter-Strike: Vitality Academy vs Prestige (BO3) - United21 Group B | Vitality Academy | 98.0c | 0.0 |  |  | 0.23 |
| 2026-05-20 01:52 | sports | Spread: Knicks (-8.5) | Cavaliers | 97.0c | 0.0 |  | yes | 0.13 |
| 2026-05-26 22:22 | sports | LoL: Estral Esports vs paiN Gaming Academy - Game 3 Winner | Estral Esports | 99.0c | 0.0 |  |  | 0.12 |
| 2026-05-30 13:41 | politics | Will Trump speak to Ahmed al-Sharaa in May? | No | 97.9c | 0.0 |  |  | 4.74 |
| 2026-06-03 09:02 | politics | Will Chong Won-oh win the 2026 Seoul Mayoral Election | Yes | 97.5c | 0.0 |  | yes | 0.92 |
| 2026-06-03 11:09 | politics | Will Oh Se-hoon win the 2026 Seoul Mayoral Election by less than 3%? | No | 98.0c | 0.0 |  | yes | 2.02 |
| 2026-06-04 18:55 | sports | Will Sweden win on 2026-06-04? | Yes | 97.0c | 0.0 |  | yes | 0.09 |
| 2026-06-07 03:45 | other | Will the highest temperature in Taipei be 34°C on June 7? | Yes | 97.6c | 0.0 |  |  | 0.55 |
| 2026-06-10 11:08 | sports | LoL: Saigon Warriors vs Saigon Dino - Game 2 Winner | Saigon Warriors | 97.0c | 0.5 |  |  | 0.24 |
| 2026-06-10 12:05 | other | Will the highest temperature in San Francisco be between 90-91°F on June 11? | No | 98.5c | 0.0 |  |  | 1.85 |
| 2026-06-10 14:15 | other | Will the highest temperature in Taipei be 24°C on June 11? | No | 97.5c | 0.0 |  |  | 1.12 |
| 2026-06-23 23:09 | politics | US forces in Venezuela again by June 30, 2026? | No | 97.4c | 0.0 | yes | yes | 6.06 |
| 2026-06-28 01:45 | sports | Exact Score: Algeria 3 - 3 Austria? | No | 98.9c | 0.0 |  |  | 0.11 |
| 2026-07-10 03:59 | sports | Spread: Las Vegas Aces (-8.5) | Las Vegas Aces | 97.0c | 0.0 |  | yes | 0.05 |
| 2026-07-14 02:36 | sports | Will Kyle Schwarber win the 2026 MLB Home Run Derby? | Yes | 97.0c | 0.0 |  | yes | 0.09 |
| 2026-07-19 03:18 | sports | Pittsburgh Pirates vs. Cleveland Guardians: O/U 7.5 | Under | 98.0c | 0.0 |  | yes | 0.15 |
| 2026-07-20 09:53 | other | Will the highest temperature in Houston be between 94-95°F on July 20? | No | 97.0c | 0.0 |  |  | 0.85 |
| 2026-07-25 01:55 | sports | Atlanta Braves vs. Baltimore Orioles: O/U 10.5 | Under | 99.0c | 0.0 |  | yes | 0.04 |
| 2026-07-28 20:49 | other | Will the highest temperature in Chengdu be 34°C or higher on July 29? | No | 97.0c | 0.0 |  |  | 1.06 |
| 2026-08-03 20:23 | other | Will the highest temperature in Cape Town be 18°C or below on August 4? | No | 97.3c | 0.0 |  |  | 1.08 |
| 2026-08-05 00:22 | politics | Will Abdul El-Sayed win Macomb County in the Michigan Senate Democratic primary? | Yes | 97.0c | 0.0 |  | yes | 1.16 |
| 2026-08-18 22:22 | other | Will the highest temperature in Munich be 31°C on August 19? | No | 98.0c | 0.0 |  |  | 1.03 |
| 2026-08-23 13:24 | other | Will the highest temperature in Hong Kong be 33°C on August 24? | No | 98.0c | 0.0 |  |  | 1.56 |
| 2026-09-10 18:36 | politics | Will Donald Trump post 160-179 Truth Social posts from September 4 to September 11, 2026? | No | 97.5c | 0.0 |  |  | 0.98 |
| 2026-09-13 20:11 | politics | Will voter turnout in the 2026 Sweden parliamentary election be 84-86%? | No | 97.0c | 0.0 |  | yes | 5.94 |
| 2026-09-20 17:27 | other | Will the price of Bitcoin be above $84,000 on September 21? | No | 97.2c | 0.0 |  |  | 0.95 |
| 2026-09-27 16:23 | sports | Denmark vs. Wales: 1st Half O/U 0.5 | Over | 97.0c | 0.0 |  | yes | 0.15 |
| 2026-10-01 16:28 | sports | Azerbaijan vs. Liechtenstein: O/U 0.5 | Over | 98.7c | 0.0 |  | yes | 0.14 |
| 2026-10-15 13:20 | sports | Counter-Strike: WBT vs ENCE (BO1) - Elisa BreakOut Series #2 Group A | ENCE | 97.0c | 0.0 |  |  | 0.09 |
| 2026-10-23 16:36 | other | Will the price of Bitcoin be between $78,000 and $80,000 on October 24? | No | 97.9c | 0.0 |  |  | 1.02 |
| 2026-10-29 17:05 | other | Will the price of Bitcoin be between $76,000 and $78,000 on October 30? | No | 98.5c | 0.0 |  |  | 0.96 |
| 2026-11-04 04:55 | politics | Will the Republican Party hold exactly 44 Senate seats after the 2026 midterm elections? | No | 97.0c | 0.0 |  | yes | 14.04 |
| 2026-11-15 21:04 | sports | Will Liverpool Montevideo win on 2026-11-15? | No | 97.8c | 0.0 |  | yes | 0.44 |
| 2026-11-17 19:53 | other | Will the highest temperature in New York City be between 58-59°F on November 17? | No | 97.0c | 0.0 |  | yes | 0.43 |
| 2026-11-18 01:48 | other | Will the highest temperature in Milan be 11°C on November 18? | No | 99.0c | 0.0 |  |  | 0.91 |
| 2026-11-22 18:23 | other | Will the highest temperature in New York City be between 62-63°F on November 22? | No | 97.6c | 0.0 |  | yes | 0.49 |

### Test (resolved Dec 2025 - Nov 2026): every upset of V3 95-97c, 7 days (118)

| Date (UTC) | Category | Market | Bought | Price | Paid | Disputed | After scheduled end | Days to pay |
|---|---|---|---|---|---|---|---|---|
| 2025-10-24 19:40 | politics | Will LLA hold the most seats in the Chamber of Deputies following the 2025 Argentina election? | No | 95.0c | 0.0 |  |  | 46.63 |
| 2025-12-01 15:15 | other | Will the price of Bitcoin be above $90,000 on December 2? | No | 95.0c | 0.0 |  |  | 1.17 |
| 2025-12-04 09:26 | other | Will the highest temperature in New York City be between 43-44°F on December 4? | No | 96.4c | 0.0 |  |  | 0.99 |
| 2025-12-05 08:43 | politics | Will Elon Musk post 240-259 tweets from November 28 to December 5, 2025? | No | 96.0c | 0.0 |  |  | 0.53 |
| 2025-12-07 19:01 | politics | Will Daniel Baluta finish second in the 2025 Bucharest mayoral by-election? | Yes | 95.0c | 0.0 |  | yes | 0.47 |
| 2025-12-07 19:26 | politics | Will Ciprian Ciucu get between 35% and 40% of the vote in the Bucharest Mayoral election? | No | 95.0c | 0.0 |  | yes | 0.47 |
| 2025-12-08 15:14 | other | Will the price of Ethereum be above $3,300 on December 9? | No | 95.0c | 0.0 |  |  | 1.2 |
| 2025-12-20 03:08 | politics | Will Trump say "Tom" or "Homan" at Rocky Mount events on Friday? | Yes | 95.5c | 0.0 |  | yes | 0.2 |
| 2025-12-24 09:12 | sports | LoL: Oh My God vs LNG Esports (BO3) | Oh My God | 95.0c | 0.0 |  |  | 0.12 |
| 2025-12-26 07:55 | sports | Will the match end in a draw or not be completed? | No | 96.4c | 0.0 |  |  | 4.67 |
| 2025-12-30 23:23 | politics | Will Trump veto a bill in 2025? | No | 95.7c | 0.0 |  |  | 0.33 |
| 2025-12-31 19:01 | other | Will the price of XRP be above $2.00 on January 3? | No | 96.3c | 0.0 |  |  | 3.03 |
| 2026-01-07 15:14 | other | Will the highest temperature in Dallas be between 70-71°F on January 9? | No | 95.0c | 0.0 |  |  | 2.78 |
| 2026-01-13 21:33 | politics | Will Elon Musk post 540-559 tweets from January 9 to January 16, 2026? | No | 95.0c | 0.0 |  |  | 2.95 |
| 2026-01-15 11:46 | politics | Will Trump's approval rating be between 41.5 and 41.9 on January 16, 2026? | No | 95.7c | 0.0 |  |  | 2.18 |
| 2026-01-26 22:55 | other | Will the highest temperature in Seattle be between 46-47°F on January 26? | No | 95.0c | 0.0 |  | yes | 0.55 |
| 2026-01-27 13:13 | sports | Nanjing Monkey King vs. Xinjiang Flying Tigers | Xinjiang Flying Tigers | 95.0c | 0.0 |  |  | 0.1 |
| 2026-01-29 15:39 | other | Will Ethereum dip to $2,500 January 26-1? | No | 96.7c | 0.0 |  |  | 2.22 |
| 2026-02-03 11:28 | politics | Will the People’s Party (PPLE) win between 120 and 134 seats in the 2026 Thai legislative election? | No | 96.0c | 0.0 |  |  | 29.4 |
| 2026-02-26 16:21 | politics | Will Israel strike 2 countries in February 2026? | No | 96.0c | 0.0 |  |  | 2.81 |
| 2026-02-28 21:41 | politics | Will Elon Musk post <40 tweets from March 2 to March 4, 2026? | No | 96.4c | 0.0 |  |  | 3.92 |
| 2026-03-04 15:18 | politics | Will Elon Musk post 40-64 tweets from March 2 to March 4, 2026? | Yes | 96.0c | 0.0 |  |  | 0.19 |
| 2026-03-04 19:49 | sports | Counter-Strike: paiN vs G2 - Map 2 Winner | G2 | 95.0c | 0.0 |  |  | 0.15 |
| 2026-03-15 23:35 | other | Will The Girl Who Cried Pearls win Best Animated Short Film at the 98th Academy Awards? | No | 95.4c | 0.0 |  | yes | 0.21 |
| 2026-03-22 20:02 | politics | Will Catherine Trautmann be the next mayor of Strasbourg? | No | 96.0c | 0.0 |  | yes | 6.01 |
| 2026-03-24 11:51 | other | Will the highest temperature in New York City be between 66-67°F on March 27? | No | 96.0c | 0.0 |  |  | 3.84 |
| 2026-03-26 07:24 | politics | Will Hezbollah conduct military action against Israel on March 22, 2026? | No | 95.0c | 0.0 | yes |  | 4.0 |
| 2026-03-27 02:31 | politics | Will 20-24 ships transit the Strait of Hormuz between March 23-29? | No | 95.2c | 0.0 |  |  | 4.53 |
| 2026-03-28 19:37 | sports | Counter-Strike: Rune Eaters vs Bebop - Map 2 Winner | Rune Eaters | 96.0c | 0.0 |  |  | 0.17 |
| 2026-03-29 06:48 | politics | Will Iran successfully target shipping on March 30, 2026? | No | 95.0c | 0.0 |  |  | 2.48 |
| 2026-03-30 02:51 | other | Will the highest temperature in Hong Kong be 28°C on March 30? | No | 95.0c | 0.0 |  |  | 1.1 |
| 2026-03-31 12:33 | politics | Will White House post 200+ posts from March 27 to April 3, 2026? | No | 96.0c | 0.0 |  |  | 3.09 |
| 2026-03-31 13:08 | other | Will the highest temperature in London be 16°C on April 3? | No | 95.8c | 0.0 |  |  | 3.54 |
| 2026-04-05 01:25 | sports | Will New York City FC win on 2026-04-04? | Yes | 95.0c | 0.0 |  | yes | 0.1 |
| 2026-04-06 23:26 | sports | Sarasota: Alex Rybakov vs Martin Damm | Martin Damm | 96.0c | 0.0 |  |  | 0.16 |
| 2026-04-11 13:53 | sports | Will Real Sociedad de Fútbol win on 2026-04-11? | Yes | 95.0c | 0.0 |  | yes | 0.1 |
| 2026-04-12 09:29 | politics | Will Donald Trump post 140-159 Truth Social posts from April 10 to April 17, 2026? | No | 96.6c | 0.0 |  |  | 5.42 |
| 2026-04-13 22:41 | politics | Will turnout in the first round of the 2026 Peruvian presidential election be between 70% and 75%? | No | 96.8c | 0.0 |  | yes | 33.73 |
| 2026-04-15 05:32 | politics | Will Elon Musk post 65-89 tweets from April 13 to April 15, 2026? | No | 95.0c | 0.0 |  |  | 1.01 |
| 2026-04-21 20:10 | politics | US x Iran ceasefire extended by April 22, 2026? | Yes | 95.0c | 0.0 | yes | yes | 9.18 |
| 2026-04-23 06:03 | other | Will the highest temperature in Chicago be between 54-55°F on April 25? | No | 95.0c | 0.0 |  |  | 3.13 |
| 2026-04-28 20:02 | other | Will the highest temperature in Dallas be 73°F or below on April 29? | Yes | 96.0c | 0.0 |  |  | 0.51 |
| 2026-05-02 17:35 | sports | Deportivo Alavés vs. Athletic Club: O/U 4.5 | Under | 96.0c | 0.0 |  | yes | 0.17 |
| 2026-05-07 02:12 | other | Will the highest temperature in Buenos Aires be 21°C on May 7? | No | 95.0c | 0.0 |  |  | 1.08 |
| 2026-05-08 05:20 | other | Will the highest temperature in Toronto be 12°C on May 8? | No | 95.0c | 0.0 |  |  | 1.0 |
| 2026-05-08 11:26 | politics | Will Rowenna Davis win the 2026 London Borough of Croydon mayoral election? | Yes | 96.0c | 0.0 |  | yes | 0.3 |
| 2026-05-08 12:56 | politics | Will Donald Trump post 200+ Truth Social posts from May 5 to May 12, 2026? | No | 96.1c | 0.0 |  |  | 3.73 |
| 2026-05-08 18:00 | other | Will XRP reach $1.50 May 4-10? | No | 95.5c | 0.0 |  |  | 2.19 |
| 2026-05-10 11:41 | politics | US forces in Venezuela again by June 30, 2026? | No | 95.0c | 0.0 | yes | yes | 50.53 |
| 2026-05-12 15:40 | other | Will the highest temperature in Lagos be 33°C on May 12? | Yes | 96.3c | 0.0 |  | yes | 0.26 |
| 2026-05-15 04:16 | politics | Will Trump say "Iran" during events with Xi Jinping? | Yes | 96.0c | 0.0 | yes | yes | 7.85 |
| 2026-05-23 08:12 | other | Will Ethereum reach $2,100 on May 23? | No | 96.0c | 0.0 |  |  | 0.63 |
| 2026-05-26 22:22 | sports | LoL: Estral Esports vs paiN Gaming Academy - Game 3 Winner | Estral Esports | 96.0c | 0.0 |  |  | 0.12 |
| 2026-05-30 21:06 | politics | Will Trump speak to Ahmed al-Sharaa in May? | No | 96.9c | 0.0 |  |  | 4.43 |
| 2026-06-01 13:25 | other | Will the price of Bitcoin be above $66,000 on June 6? | Yes | 97.0c | 0.0 |  |  | 5.2 |
| 2026-06-02 14:14 | other | Will the price of Bitcoin be above $64,000 on June 4? | Yes | 96.6c | 0.0 |  |  | 2.16 |
| 2026-06-02 19:17 | other | Will the price of Solana be above $70 on June 4? | Yes | 95.9c | 0.0 |  |  | 1.95 |
| 2026-06-03 09:01 | politics | Will Chong Won-oh win the 2026 Seoul Mayoral Election | Yes | 95.0c | 0.0 |  | yes | 0.92 |
| 2026-06-03 09:01 | politics | Will Oh Se-hoon win the 2026 Seoul Mayoral Election by less than 3%? | No | 96.8c | 0.0 |  | yes | 2.11 |
| 2026-06-04 18:52 | sports | Will Sweden win on 2026-06-04? | Yes | 95.1c | 0.0 |  | yes | 0.09 |
| 2026-06-05 13:10 | sports | Thailand vs. Kuwait: O/U 3.5 | Under | 96.4c | 0.0 |  | yes | 0.08 |
| 2026-06-07 03:49 | other | Will the highest temperature in Taipei be 34°C on June 7? | Yes | 96.0c | 0.0 |  |  | 0.54 |
| 2026-06-10 07:47 | other | Will the highest temperature in Taipei be 24°C on June 11? | No | 96.6c | 0.0 |  |  | 1.39 |
| 2026-06-10 20:25 | other | Will the highest temperature in San Francisco be between 90-91°F on June 11? | No | 97.0c | 0.0 |  |  | 1.5 |
| 2026-06-17 21:22 | sports | England vs. Croatia: O/U 10.5 Total Corners | Over | 95.9c | 0.0 |  | yes | 0.04 |
| 2026-06-22 12:02 | other | Will the price of Bitcoin be above $60,000 on June 28? | Yes | 95.0c | 0.0 |  |  | 6.18 |
| 2026-06-23 19:04 | politics | Congress passes Iran war powers resolution by June 30? | No | 95.8c | 0.0 |  |  | 0.2 |
| 2026-06-28 03:33 | sports | Exact Score: Algeria 3 - 3 Austria? | No | 95.0c | 0.0 |  | yes | 0.04 |
| 2026-07-06 13:10 | other | Will the highest temperature in Munich be 23°C on July 8? | No | 96.0c | 0.0 |  |  | 2.4 |
| 2026-07-13 22:59 | politics | Will Tayte Willows win the 2026 Cornwall-Meadowbank PEI Legislative Assembly by-election? | No | 96.0c | 0.0 |  |  | 0.15 |
| 2026-07-20 09:53 | other | Will the highest temperature in Houston be between 94-95°F on July 20? | No | 96.8c | 0.0 |  |  | 0.85 |
| 2026-07-26 16:21 | sports | KFUM-Kameratene Oslo vs. Molde FK: O/U 5.5 | Under | 95.0c | 0.0 |  | yes | 0.12 |
| 2026-07-28 22:38 | other | Will the highest temperature in Chengdu be 34°C or higher on July 29? | No | 95.7c | 0.0 |  |  | 0.99 |
| 2026-08-03 13:17 | other | Will the highest temperature in Cape Town be 18°C or below on August 4? | No | 96.0c | 0.0 |  |  | 1.38 |
| 2026-08-05 00:14 | politics | Will Abdul El-Sayed win Macomb County in the Michigan Senate Democratic primary? | Yes | 95.0c | 0.0 |  | yes | 1.17 |
| 2026-08-05 23:28 | sports | Lexington: Soon-Woo Kwon vs Andre Ilagan | Soon-Woo Kwon | 95.0c | 0.0 |  |  | 0.11 |
| 2026-08-14 20:50 | sports | Will Wolverhampton Wanderers FC vs. Blackburn Rovers FC end in a draw? | No | 95.0c | 0.0 |  | yes | 0.11 |
| 2026-08-15 07:27 | politics | Will Elon Musk post 240-259 tweets from August 14 to August 21, 2026? | No | 95.0c | 0.0 |  |  | 6.44 |
| 2026-08-18 14:29 | other | Will the highest temperature in Munich be 31°C on August 19? | No | 95.0c | 0.0 |  |  | 1.36 |
| 2026-08-19 15:19 | other | Will Ethereum reach $2,100 on August 19? | No | 95.0c | 0.0 |  |  | 0.04 |
| 2026-08-22 07:08 | other | Will the highest temperature in Shanghai be 30°C on August 22? | Yes | 95.0c | 0.0 |  |  | 0.39 |
| 2026-08-23 08:26 | other | Will the highest temperature in Hong Kong be 33°C on August 24? | No | 96.0c | 0.0 |  |  | 1.77 |
| 2026-08-28 18:38 | politics | Will Iran target a Arab country on August 31, 2026? | No | 95.9c | 0.0 |  |  | 2.91 |
| 2026-08-30 00:30 | sports | Valorant: MIBR vs Evil Geniuses - Map 1 Winner | MIBR | 95.0c | 0.0 |  |  | 0.12 |
| 2026-09-01 14:17 | other | Will the highest temperature in Hong Kong be 31°C on September 2? | No | 95.9c | 0.0 |  |  | 1.68 |
| 2026-09-02 14:19 | politics | Will Linke win less than 9% of all valid second votes? | No | 96.9c | 0.0 |  |  | 5.05 |
| 2026-09-02 21:45 | sports | Baltimore Orioles vs. Colorado Rockies | Baltimore Orioles | 95.0c | 0.0 |  |  | 0.05 |
| 2026-09-05 10:12 | other | Will the highest temperature in Madrid be 36°C on September 5? | No | 95.0c | 0.0 |  |  | 0.52 |
| 2026-09-06 16:00 | politics | Will SPD win at least 9% of all valid second votes? | No | 95.0c | 0.0 |  |  | 1.01 |
| 2026-09-09 20:35 | politics | Will 35-39 ships transit the Strait of Hormuz between September 7-September 13? | No | 95.0c | 0.0 |  |  | 5.79 |
| 2026-09-10 09:13 | sports | Counter-Strike: TEIKO vs Gothboiclique (BO1) - Roman Imperium Cup Group A | TEIKO | 95.0c | 0.0 |  |  | 0.19 |
| 2026-09-10 18:13 | politics | Will Donald Trump post 160-179 Truth Social posts from September 4 to September 11, 2026? | No | 96.3c | 0.0 |  |  | 0.99 |
| 2026-09-15 09:44 | other | Will the price of Bitcoin be above $84,000 on September 21? | No | 95.5c | 0.0 |  |  | 6.27 |
| 2026-09-20 07:26 | other | Will the highest temperature in Hong Kong be 33°C on September 21? | No | 95.0c | 0.0 |  |  | 1.81 |
| 2026-09-20 16:27 | politics | Will White House post 200+ posts from September 15 to September 22, 2026? | No | 96.3c | 0.0 |  |  | 2.05 |
| 2026-09-22 09:06 | other | Will the highest temperature in Helsinki be 11°C on September 23? | No | 95.0c | 0.0 |  |  | 1.52 |
| 2026-09-26 14:58 | other | Will "Forgotten Island" Opening Weekend Box Office be between 13m and 16m? | No | 96.0c | 0.0 |  |  | 2.28 |
| 2026-09-27 16:23 | sports | Denmark vs. Wales: 1st Half O/U 0.5 | Over | 95.0c | 0.0 |  | yes | 0.15 |
| 2026-09-30 23:49 | politics | Flávio Bolsonaro participates in debate before first round? | Yes | 95.1c | 0.0 |  |  | 3.22 |
| 2026-10-01 13:33 | sports | Azerbaijan vs. Liechtenstein: O/U 0.5 | Over | 95.4c | 0.0 |  |  | 0.27 |
| 2026-10-02 14:14 | other | Will Bitcoin dip to $84,000 on October 2? | No | 95.7c | 0.0 |  |  | 0.19 |
| 2026-10-06 09:05 | other | Will Ethereum dip to $2,650 on October 6? | No | 95.0c | 0.0 |  |  | 0.71 |
| 2026-10-14 17:18 | sports | LASK Linz vs. Liverpool FC: LASK Linz O/U 2.5 | Under | 96.5c | 0.0 |  | yes | 0.07 |
| 2026-10-19 15:22 | other | Will the price of Ethereum be above $2,400 on October 19? | Yes | 95.0c | 0.0 |  |  | 0.04 |
| 2026-10-19 20:26 | politics | Will Donald Trump post 200+ Truth Social posts from October 16 to October 23, 2026? | No | 95.6c | 0.0 |  |  | 2.79 |
| 2026-10-23 14:53 | other | Will the price of Bitcoin be between $78,000 and $80,000 on October 24? | No | 96.2c | 0.0 |  |  | 1.09 |
| 2026-10-28 07:44 | politics | Will the Republican Party hold exactly 44 Senate seats after the 2026 midterm elections? | No | 96.0c | 0.0 |  |  | 20.93 |
| 2026-10-29 10:54 | other | Will the price of Bitcoin be between $76,000 and $78,000 on October 30? | No | 95.0c | 0.0 |  |  | 1.22 |
| 2026-10-29 16:09 | other | Will Bitcoin reach $82,000 October 26-November 1? | Yes | 95.0c | 0.0 |  |  | 3.54 |
| 2026-11-04 15:17 | other | Will the price of Bitcoin be above $76,000 on November 7? | Yes | 96.0c | 0.0 |  |  | 3.1 |
| 2026-11-08 18:17 | other | Will Bitcoin reach $76,000 November 2-8? | Yes | 96.0c | 0.0 |  |  | 0.45 |
| 2026-11-11 16:44 | sports | Lima: Nikolas Sanchez Izquierdo vs Filip Misolic | Filip Misolic | 95.0c | 0.0 |  |  | 0.1 |
| 2026-11-11 21:12 | other | Will the price of Bitcoin be above $70,000 on November 15? | Yes | 96.5c | 0.0 |  |  | 3.83 |
| 2026-11-13 20:43 | other | Will the price of Ethereum be above $1,700 on November 20? | Yes | 96.0c | 0.0 |  |  | 6.85 |
| 2026-11-17 20:00 | other | Will the highest temperature in New York City be between 58-59°F on November 17? | No | 95.0c | 0.0 |  | yes | 0.42 |
| 2026-11-21 17:10 | sports | Kocaelispor vs. Fenerbahçe SK: O/U 3.5 | Under | 95.0c | 0.0 |  | yes | 0.12 |
| 2026-11-22 18:22 | other | Will the highest temperature in New York City be between 62-63°F on November 22? | No | 95.0c | 0.0 |  | yes | 0.49 |
| 2026-11-23 13:58 | other | Will the price of Bitcoin be above $60,000 on November 24? | Yes | 95.0c | 0.0 |  |  | 1.13 |

### Test (resolved Dec 2025 - Nov 2026): every upset of V4 97-99c, 7 days (93)

| Date (UTC) | Category | Market | Bought | Price | Paid | Disputed | After scheduled end | Days to pay |
|---|---|---|---|---|---|---|---|---|
| 2025-10-25 22:33 | politics | Will LLA hold the most seats in the Chamber of Deputies following the 2025 Argentina election? | No | 97.4c | 0.0 |  |  | 45.51 |
| 2025-12-01 13:43 | politics | Will Ciprian Ciucu get between 35% and 40% of the vote in the Bucharest Mayoral election? | No | 98.6c | 0.0 |  |  | 6.71 |
| 2025-12-01 15:33 | other | Will the price of Bitcoin be above $90,000 on December 2? | No | 98.0c | 0.0 |  |  | 1.16 |
| 2025-12-03 00:36 | other | Will the highest temperature in New York City be between 43-44°F on December 4? | No | 99.0c | 0.0 |  |  | 2.36 |
| 2025-12-05 08:43 | politics | Will Elon Musk post 240-259 tweets from November 28 to December 5, 2025? | No | 97.0c | 0.0 |  |  | 0.53 |
| 2025-12-08 17:45 | other | Will the price of Ethereum be above $3,300 on December 9? | No | 97.2c | 0.0 |  |  | 1.09 |
| 2025-12-20 03:08 | politics | Will Trump say "Tom" or "Homan" at Rocky Mount events on Friday? | Yes | 97.0c | 0.0 |  | yes | 0.2 |
| 2025-12-23 14:00 | sports | Will the match end in a draw or not be completed? | No | 97.0c | 0.0 |  |  | 7.41 |
| 2025-12-31 20:01 | other | Will the price of XRP be above $2.00 on January 3? | No | 97.9c | 0.0 |  |  | 2.99 |
| 2026-01-07 12:04 | other | Will the highest temperature in Dallas be between 70-71°F on January 9? | No | 98.0c | 0.0 |  |  | 2.92 |
| 2026-01-13 22:58 | politics | Will Elon Musk post 540-559 tweets from January 9 to January 16, 2026? | No | 97.0c | 0.0 |  |  | 2.89 |
| 2026-01-26 23:02 | other | Will the highest temperature in Seattle be between 46-47°F on January 26? | No | 97.0c | 0.0 |  | yes | 0.54 |
| 2026-01-27 13:14 | sports | Nanjing Monkey King vs. Xinjiang Flying Tigers | Xinjiang Flying Tigers | 98.1c | 0.0 |  |  | 0.1 |
| 2026-01-28 10:15 | other | Will Ethereum dip to $2,500 January 26-1? | No | 98.0c | 0.0 |  |  | 3.44 |
| 2026-01-28 17:49 | sports | Valorant: GIANTX vs Pcific Esports - Map 2 Winner | GIANTX | 97.7c | 0.0 |  |  | 0.16 |
| 2026-02-03 08:37 | politics | Will the People’s Party (PPLE) win between 120 and 134 seats in the 2026 Thai legislative election? | No | 97.0c | 0.0 |  |  | 29.52 |
| 2026-02-27 08:59 | politics | Will Trump talk to Mohammed bin Salman in February? | No | 98.0c | 0.0 |  |  | 1.96 |
| 2026-02-28 07:06 | sports | Counter-Strike: Legion vs THUNDER dOWNUNDER (BO3) - PGL Bucharest: Asian Closed Qualifier Group Stage | THUNDER dOWNUNDER | 98.0c | 0.0 |  |  | 1.14 |
| 2026-03-01 08:57 | politics | Will Elon Musk post <40 tweets from March 2 to March 4, 2026? | No | 97.1c | 0.0 |  |  | 3.45 |
| 2026-03-04 19:48 | sports | Counter-Strike: paiN vs G2 - Map 2 Winner | G2 | 97.0c | 0.0 |  |  | 0.15 |
| 2026-03-25 20:16 | other | Will the highest temperature in New York City be between 66-67°F on March 27? | No | 98.0c | 0.0 |  |  | 2.49 |
| 2026-03-26 07:30 | politics | Will Hezbollah conduct military action against Israel on March 22, 2026? | No | 99.0c | 0.0 | yes |  | 4.0 |
| 2026-03-29 03:49 | politics | Will the number of US flights delayed on March 29 be less than 6,000? | No | 99.0c | 0.0 |  | yes | 1.62 |
| 2026-03-30 01:30 | politics | Will Iran successfully target shipping on March 30, 2026? | No | 97.0c | 0.0 |  |  | 1.7 |
| 2026-03-30 03:10 | other | Will the highest temperature in Hong Kong be 28°C on March 30? | No | 97.6c | 0.0 |  |  | 1.08 |
| 2026-03-31 11:33 | other | Will the highest temperature in London be 16°C on April 3? | No | 97.9c | 0.0 |  |  | 3.6 |
| 2026-03-31 12:32 | other | Will Palantir (PLTR) close above $146 end of March? | No | 99.0c | 0.0 |  |  | 0.4 |
| 2026-03-31 12:33 | politics | Will White House post 200+ posts from March 27 to April 3, 2026? | No | 97.0c | 0.0 |  |  | 3.09 |
| 2026-04-06 23:15 | sports | Sarasota: Alex Rybakov vs Martin Damm | Martin Damm | 97.0c | 0.0 |  |  | 0.17 |
| 2026-04-11 13:58 | sports | Will Real Sociedad de Fútbol win on 2026-04-11? | Yes | 97.0c | 0.0 |  | yes | 0.1 |
| 2026-04-11 18:21 | sports | FC Barcelona vs. RCD Espanyol de Barcelona: O/U 4.5 | Under | 97.4c | 0.0 |  | yes | 0.15 |
| 2026-04-14 10:53 | politics | Will turnout in the first round of the 2026 Peruvian presidential election be between 70% and 75%? | No | 98.8c | 0.0 |  | yes | 33.22 |
| 2026-04-15 06:00 | politics | Will Elon Musk post 65-89 tweets from April 13 to April 15, 2026? | No | 97.0c | 0.0 |  |  | 0.99 |
| 2026-04-16 02:15 | politics | Will Donald Trump post 140-159 Truth Social posts from April 10 to April 17, 2026? | No | 97.1c | 0.0 |  |  | 1.72 |
| 2026-04-21 20:10 | politics | US x Iran ceasefire extended by April 22, 2026? | Yes | 99.0c | 0.0 | yes | yes | 9.18 |
| 2026-04-23 09:48 | other | Will the highest temperature in Chicago be between 54-55°F on April 25? | No | 97.5c | 0.0 |  |  | 2.97 |
| 2026-04-28 18:59 | other | Will the highest temperature in Dallas be 73°F or below on April 29? | Yes | 98.5c | 0.0 |  |  | 0.56 |
| 2026-04-29 18:02 | politics | Will one person dissent the April Fed decision? | No | 99.0c | 0.0 |  | yes | 0.18 |
| 2026-05-05 19:49 | politics | Will Donald Trump post 200+ Truth Social posts from May 5 to May 12, 2026? | No | 98.1c | 0.0 |  |  | 6.45 |
| 2026-05-07 02:50 | other | Will the highest temperature in Buenos Aires be 21°C on May 7? | No | 97.0c | 0.0 |  |  | 1.06 |
| 2026-05-08 10:52 | other | Will the highest temperature in Toronto be 12°C on May 8? | No | 97.0c | 0.0 |  |  | 0.77 |
| 2026-05-08 11:40 | politics | Will Rowenna Davis win the 2026 London Borough of Croydon mayoral election? | Yes | 98.0c | 0.0 |  | yes | 0.29 |
| 2026-05-08 17:31 | other | Will XRP reach $1.50 May 4-10? | No | 97.1c | 0.0 |  |  | 2.22 |
| 2026-05-12 16:31 | other | Will the highest temperature in Lagos be 33°C on May 12? | Yes | 97.0c | 0.0 |  | yes | 0.22 |
| 2026-05-15 03:58 | politics | Will Trump say "Iran" during events with Xi Jinping? | Yes | 98.6c | 0.0 | yes | yes | 7.86 |
| 2026-05-18 13:20 | sports | Counter-Strike: Vitality Academy vs Prestige (BO3) - United21 Group B | Vitality Academy | 98.0c | 0.0 |  |  | 0.23 |
| 2026-05-20 01:52 | sports | Spread: Knicks (-8.5) | Cavaliers | 97.0c | 0.0 |  | yes | 0.13 |
| 2026-05-26 22:22 | sports | LoL: Estral Esports vs paiN Gaming Academy - Game 3 Winner | Estral Esports | 99.0c | 0.0 |  |  | 0.12 |
| 2026-05-30 13:41 | politics | Will Trump speak to Ahmed al-Sharaa in May? | No | 97.9c | 0.0 |  |  | 4.74 |
| 2026-05-30 23:25 | other | Will the price of Bitcoin be above $66,000 on June 6? | Yes | 97.5c | 0.0 |  |  | 6.78 |
| 2026-06-01 17:12 | other | Will the price of Solana be above $70 on June 4? | Yes | 99.0c | 0.0 |  |  | 3.04 |
| 2026-06-02 08:32 | other | Will the price of Bitcoin be above $64,000 on June 4? | Yes | 98.9c | 0.0 |  |  | 2.4 |
| 2026-06-03 09:02 | politics | Will Chong Won-oh win the 2026 Seoul Mayoral Election | Yes | 97.5c | 0.0 |  | yes | 0.92 |
| 2026-06-03 11:09 | politics | Will Oh Se-hoon win the 2026 Seoul Mayoral Election by less than 3%? | No | 98.0c | 0.0 |  | yes | 2.02 |
| 2026-06-04 18:55 | sports | Will Sweden win on 2026-06-04? | Yes | 97.0c | 0.0 |  | yes | 0.09 |
| 2026-06-07 03:45 | other | Will the highest temperature in Taipei be 34°C on June 7? | Yes | 97.6c | 0.0 |  |  | 0.55 |
| 2026-06-09 04:21 | other | Will the highest temperature in Taipei be 24°C on June 11? | No | 99.0c | 0.0 |  |  | 2.54 |
| 2026-06-10 04:37 | other | Will the highest temperature in San Francisco be between 90-91°F on June 11? | No | 99.0c | 0.0 |  |  | 2.16 |
| 2026-06-10 11:08 | sports | LoL: Saigon Warriors vs Saigon Dino - Game 2 Winner | Saigon Warriors | 97.0c | 0.5 |  |  | 0.24 |
| 2026-06-23 23:09 | politics | US forces in Venezuela again by June 30, 2026? | No | 97.4c | 0.0 | yes | yes | 6.06 |
| 2026-06-24 23:17 | sports | Exact Score: Algeria 3 - 3 Austria? | No | 99.0c | 0.0 |  |  | 3.21 |
| 2026-07-06 20:12 | other | Will the highest temperature in Munich be 23°C on July 8? | No | 98.0c | 0.0 |  |  | 2.11 |
| 2026-07-10 03:59 | sports | Spread: Las Vegas Aces (-8.5) | Las Vegas Aces | 97.0c | 0.0 |  | yes | 0.05 |
| 2026-07-14 02:36 | sports | Will Kyle Schwarber win the 2026 MLB Home Run Derby? | Yes | 97.0c | 0.0 |  | yes | 0.09 |
| 2026-07-19 03:18 | sports | Pittsburgh Pirates vs. Cleveland Guardians: O/U 7.5 | Under | 98.0c | 0.0 |  | yes | 0.15 |
| 2026-07-20 09:53 | other | Will the highest temperature in Houston be between 94-95°F on July 20? | No | 97.0c | 0.0 |  |  | 0.85 |
| 2026-07-25 01:55 | sports | Atlanta Braves vs. Baltimore Orioles: O/U 10.5 | Under | 99.0c | 0.0 |  | yes | 0.04 |
| 2026-07-28 20:49 | other | Will the highest temperature in Chengdu be 34°C or higher on July 29? | No | 97.0c | 0.0 |  |  | 1.06 |
| 2026-08-03 11:56 | other | Will the highest temperature in Cape Town be 18°C or below on August 4? | No | 97.7c | 0.0 |  |  | 1.44 |
| 2026-08-05 00:22 | politics | Will Abdul El-Sayed win Macomb County in the Michigan Senate Democratic primary? | Yes | 97.0c | 0.0 |  | yes | 1.16 |
| 2026-08-05 23:31 | sports | Lexington: Soon-Woo Kwon vs Andre Ilagan | Soon-Woo Kwon | 97.0c | 0.0 |  |  | 0.11 |
| 2026-08-09 10:40 | politics | Will Houthis successfully target shipping on August 11, 2026? | No | 97.7c | 0.0 |  |  | 5.33 |
| 2026-08-16 10:43 | politics | Will Elon Musk post 240-259 tweets from August 14 to August 21, 2026? | No | 97.8c | 0.0 |  |  | 5.31 |
| 2026-08-17 16:11 | other | Will the highest temperature in Munich be 31°C on August 19? | No | 99.0c | 0.0 |  |  | 2.29 |
| 2026-08-22 06:42 | other | Will the highest temperature in Hong Kong be 33°C on August 24? | No | 98.0c | 0.0 |  |  | 2.84 |
| 2026-09-02 10:47 | politics | Will Linke win less than 9% of all valid second votes? | No | 97.3c | 0.0 |  |  | 5.2 |
| 2026-09-07 14:52 | politics | Will Donald Trump post 160-179 Truth Social posts from September 4 to September 11, 2026? | No | 98.0c | 0.0 |  |  | 4.13 |
| 2026-09-10 06:56 | politics | Will 35-39 ships transit the Strait of Hormuz between September 7-September 13? | No | 97.0c | 0.0 |  |  | 5.36 |
| 2026-09-13 20:11 | politics | Will voter turnout in the 2026 Sweden parliamentary election be 84-86%? | No | 97.0c | 0.0 |  | yes | 5.94 |
| 2026-09-16 19:33 | other | Will the price of Bitcoin be above $84,000 on September 21? | No | 98.8c | 0.0 |  |  | 4.86 |
| 2026-09-20 06:34 | other | Will the highest temperature in Hong Kong be 33°C on September 21? | No | 97.0c | 0.0 |  |  | 1.84 |
| 2026-09-27 16:23 | sports | Denmark vs. Wales: 1st Half O/U 0.5 | Over | 97.0c | 0.0 |  | yes | 0.15 |
| 2026-10-01 16:20 | politics | Flávio Bolsonaro participates in debate before first round? | Yes | 99.0c | 0.0 |  |  | 2.53 |
| 2026-10-01 16:28 | sports | Azerbaijan vs. Liechtenstein: O/U 0.5 | Over | 98.7c | 0.0 |  | yes | 0.14 |
| 2026-10-15 13:20 | sports | Counter-Strike: WBT vs ENCE (BO1) - Elisa BreakOut Series #2 Group A | ENCE | 97.0c | 0.0 |  |  | 0.09 |
| 2026-10-23 16:36 | other | Will the price of Bitcoin be between $78,000 and $80,000 on October 24? | No | 97.9c | 0.0 |  |  | 1.02 |
| 2026-10-28 23:22 | other | Will the price of Bitcoin be between $76,000 and $78,000 on October 30? | No | 97.2c | 0.0 |  |  | 1.7 |
| 2026-11-04 04:55 | politics | Will the Republican Party hold exactly 44 Senate seats after the 2026 midterm elections? | No | 97.0c | 0.0 |  | yes | 14.04 |
| 2026-11-15 21:04 | sports | Will Liverpool Montevideo win on 2026-11-15? | No | 97.8c | 0.0 |  | yes | 0.44 |
| 2026-11-17 19:53 | other | Will the highest temperature in New York City be between 58-59°F on November 17? | No | 97.0c | 0.0 |  | yes | 0.43 |
| 2026-11-18 01:48 | other | Will the highest temperature in Milan be 11°C on November 18? | No | 99.0c | 0.0 |  |  | 0.91 |
| 2026-11-22 18:23 | other | Will the highest temperature in New York City be between 62-63°F on November 22? | No | 97.6c | 0.0 |  | yes | 0.49 |
| 2026-11-23 14:28 | other | Will the price of Bitcoin be above $60,000 on November 24? | Yes | 97.1c | 0.0 |  |  | 1.11 |

### Test (resolved Dec 2025 - Nov 2026): every upset of V5 headline, best fit category (41)

| Date (UTC) | Category | Market | Bought | Price | Paid | Disputed | After scheduled end | Days to pay |
|---|---|---|---|---|---|---|---|---|
| 2025-10-24 19:40 | politics | Will LLA hold the most seats in the Chamber of Deputies following the 2025 Argentina election? | No | 95.0c | 0.0 |  |  | 46.63 |
| 2025-12-05 08:43 | politics | Will Elon Musk post 240-259 tweets from November 28 to December 5, 2025? | No | 96.0c | 0.0 |  |  | 0.53 |
| 2025-12-07 19:01 | politics | Will Daniel Baluta finish second in the 2025 Bucharest mayoral by-election? | Yes | 95.0c | 0.0 |  | yes | 0.47 |
| 2025-12-07 19:26 | politics | Will Ciprian Ciucu get between 35% and 40% of the vote in the Bucharest Mayoral election? | No | 95.0c | 0.0 |  | yes | 0.47 |
| 2025-12-20 03:08 | politics | Will Trump say "Tom" or "Homan" at Rocky Mount events on Friday? | Yes | 95.5c | 0.0 |  | yes | 0.2 |
| 2025-12-30 23:23 | politics | Will Trump veto a bill in 2025? | No | 95.7c | 0.0 |  |  | 0.33 |
| 2026-01-13 21:33 | politics | Will Elon Musk post 540-559 tweets from January 9 to January 16, 2026? | No | 95.0c | 0.0 |  |  | 2.95 |
| 2026-01-15 11:46 | politics | Will Trump's approval rating be between 41.5 and 41.9 on January 16, 2026? | No | 95.7c | 0.0 |  |  | 2.18 |
| 2026-02-03 11:28 | politics | Will the People’s Party (PPLE) win between 120 and 134 seats in the 2026 Thai legislative election? | No | 96.0c | 0.0 |  |  | 29.4 |
| 2026-02-26 16:21 | politics | Will Israel strike 2 countries in February 2026? | No | 96.0c | 0.0 |  |  | 2.81 |
| 2026-02-28 21:41 | politics | Will Elon Musk post <40 tweets from March 2 to March 4, 2026? | No | 96.4c | 0.0 |  |  | 3.92 |
| 2026-03-04 15:18 | politics | Will Elon Musk post 40-64 tweets from March 2 to March 4, 2026? | Yes | 96.0c | 0.0 |  |  | 0.19 |
| 2026-03-22 20:02 | politics | Will Catherine Trautmann be the next mayor of Strasbourg? | No | 96.0c | 0.0 |  | yes | 6.01 |
| 2026-03-26 07:24 | politics | Will Hezbollah conduct military action against Israel on March 22, 2026? | No | 95.0c | 0.0 | yes |  | 4.0 |
| 2026-03-27 02:31 | politics | Will 20-24 ships transit the Strait of Hormuz between March 23-29? | No | 95.2c | 0.0 |  |  | 4.53 |
| 2026-03-29 06:48 | politics | Will Iran successfully target shipping on March 30, 2026? | No | 95.0c | 0.0 |  |  | 2.48 |
| 2026-03-31 12:33 | politics | Will White House post 200+ posts from March 27 to April 3, 2026? | No | 96.0c | 0.0 |  |  | 3.09 |
| 2026-04-12 09:29 | politics | Will Donald Trump post 140-159 Truth Social posts from April 10 to April 17, 2026? | No | 96.6c | 0.0 |  |  | 5.42 |
| 2026-04-13 22:41 | politics | Will turnout in the first round of the 2026 Peruvian presidential election be between 70% and 75%? | No | 96.8c | 0.0 |  | yes | 33.73 |
| 2026-04-15 05:32 | politics | Will Elon Musk post 65-89 tweets from April 13 to April 15, 2026? | No | 95.0c | 0.0 |  |  | 1.01 |
| 2026-04-21 20:10 | politics | US x Iran ceasefire extended by April 22, 2026? | Yes | 95.0c | 0.0 | yes | yes | 9.18 |
| 2026-05-08 11:26 | politics | Will Rowenna Davis win the 2026 London Borough of Croydon mayoral election? | Yes | 96.0c | 0.0 |  | yes | 0.3 |
| 2026-05-08 12:56 | politics | Will Donald Trump post 200+ Truth Social posts from May 5 to May 12, 2026? | No | 96.1c | 0.0 |  |  | 3.73 |
| 2026-05-10 11:41 | politics | US forces in Venezuela again by June 30, 2026? | No | 95.0c | 0.0 | yes | yes | 50.53 |
| 2026-05-15 04:16 | politics | Will Trump say "Iran" during events with Xi Jinping? | Yes | 96.0c | 0.0 | yes | yes | 7.85 |
| 2026-05-30 21:06 | politics | Will Trump speak to Ahmed al-Sharaa in May? | No | 96.9c | 0.0 |  |  | 4.43 |
| 2026-06-03 09:01 | politics | Will Chong Won-oh win the 2026 Seoul Mayoral Election | Yes | 95.0c | 0.0 |  | yes | 0.92 |
| 2026-06-03 09:01 | politics | Will Oh Se-hoon win the 2026 Seoul Mayoral Election by less than 3%? | No | 96.8c | 0.0 |  | yes | 2.11 |
| 2026-06-23 19:04 | politics | Congress passes Iran war powers resolution by June 30? | No | 95.8c | 0.0 |  |  | 0.2 |
| 2026-07-13 22:59 | politics | Will Tayte Willows win the 2026 Cornwall-Meadowbank PEI Legislative Assembly by-election? | No | 96.0c | 0.0 |  |  | 0.15 |
| 2026-08-05 00:14 | politics | Will Abdul El-Sayed win Macomb County in the Michigan Senate Democratic primary? | Yes | 95.0c | 0.0 |  | yes | 1.17 |
| 2026-08-15 07:27 | politics | Will Elon Musk post 240-259 tweets from August 14 to August 21, 2026? | No | 95.0c | 0.0 |  |  | 6.44 |
| 2026-08-28 18:38 | politics | Will Iran target a Arab country on August 31, 2026? | No | 95.9c | 0.0 |  |  | 2.91 |
| 2026-09-02 14:19 | politics | Will Linke win less than 9% of all valid second votes? | No | 96.9c | 0.0 |  |  | 5.05 |
| 2026-09-06 16:00 | politics | Will SPD win at least 9% of all valid second votes? | No | 95.0c | 0.0 |  |  | 1.01 |
| 2026-09-09 20:35 | politics | Will 35-39 ships transit the Strait of Hormuz between September 7-September 13? | No | 95.0c | 0.0 |  |  | 5.79 |
| 2026-09-10 18:13 | politics | Will Donald Trump post 160-179 Truth Social posts from September 4 to September 11, 2026? | No | 96.3c | 0.0 |  |  | 0.99 |
| 2026-09-20 16:27 | politics | Will White House post 200+ posts from September 15 to September 22, 2026? | No | 96.3c | 0.0 |  |  | 2.05 |
| 2026-09-30 23:49 | politics | Flávio Bolsonaro participates in debate before first round? | Yes | 95.1c | 0.0 |  |  | 3.22 |
| 2026-10-19 20:26 | politics | Will Donald Trump post 200+ Truth Social posts from October 16 to October 23, 2026? | No | 95.6c | 0.0 |  |  | 2.79 |
| 2026-10-28 07:44 | politics | Will the Republican Party hold exactly 44 Senate seats after the 2026 midterm elections? | No | 96.0c | 0.0 |  |  | 20.93 |

## Kalshi cross-check (descriptive, no bar)

Markets: {'test': 414, 'fit': 108, 'no yes/no result': 5}

### Kalshi fit: the rules

| Rule | Entries | Won | Upsets | Mean price | Mean net a $1 | Days locked (median) | R a locked $-year | T-bill | E = R - T (90%) | P trade | P portfolio | Fair-price null | E weighted to frame |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| V1 95-97c, 1 day | 19 | 94.74% | 1 (1 lost, 0 50-50) | 95.32c | -0.90% | 0.29 | -100.1% | 4.13% | -104.3% (-8455.5% to +4056.9%) | 0.6014 | 0.6599 | 0.4938 | -104.3% |
| V2 97-99c, 1 day | 29 | 96.55% | 1 (1 lost, 0 50-50) | 97.59c | -1.24% | 0.64 | -105.5% | 4.14% | -109.7% (-4577.3% to +1830.3%) | 0.6452 | 0.6458 | 0.8398 | -109.7% |
| V3 95-97c, 7 days | 32 | 93.75% | 2 (2 lost, 0 50-50) | 95.28c | -1.89% | 3.33 | -148.6% | 4.25% | -152.9% (-1015.2% to +375.9%) | 0.6183 | 0.6787 | 0.5588 | -152.9% |
| V4 97-99c, 7 days | 47 | 97.87% | 1 (1 lost, 0 50-50) | 97.57c | +0.12% | 3.70 | +8.8% | 4.24% | +4.6% (-345.0% to +286.9%) | 0.4292 | 0.4492 | 0.6817 | +4.6% |
| V5 headline, best fit category | 7 | 100.00% | 0 (0 lost, 0 50-50) | 95.29c | +4.60% | 1.01 | +179.5% | 4.14% | +175.4% (+65.1% to +1194.8%) | 0.0000 | 0.1218 | 0.7043 | +175.4% |
| 95-99c, 1 day (descriptive) | 29 | 96.55% | 1 (1 lost, 0 50-50) | 96.72c | -0.41% | 0.64 | -34.6% | 4.15% | -38.7% (-3676.0% to +2327.8%) | 0.5746 | 0.5445 | 0.5551 | -38.7% |
| 95-99c, 7 days (descriptive) | 47 | 95.74% | 2 (2 lost, 0 50-50) | 96.62c | -1.14% | 3.86 | -78.0% | 4.24% | -82.2% (-633.4% to +231.0%) | 0.6287 | 0.6543 | 0.6172 | -82.2% |

### Kalshi fit: by category

| Rule | Category | Entries | Won | Upsets | Mean price | Mean net a $1 | Days (median) | R | E |
|---|---|---|---|---|---|---|---|---|---|
| V1 95-97c, 1 day | sports | 10 | 90.00% | 1 | 95.40c | -5.90% | 0.12 | -15207.6% | -15211.8% |
| V1 95-97c, 1 day | politics | 6 | 100.00% | 0 | 95.33c | +4.55% | 0.87 | +169.8% | +165.7% |
| V1 95-97c, 1 day | other | 3 | 100.00% | 0 | 95.00c | +4.89% | 0.99 | +2450.7% | +2446.4% |
| V2 97-99c, 1 day | sports | 11 | 90.91% | 1 | 97.09c | -6.57% | 0.11 | -12078.2% | -12082.5% |
| V2 97-99c, 1 day | politics | 8 | 100.00% | 0 | 97.75c | +2.15% | 14.50 | +54.0% | +49.9% |
| V2 97-99c, 1 day | other | 10 | 100.00% | 0 | 98.00c | +1.90% | 0.81 | +1035.2% | +1030.6% |
| V3 95-97c, 7 days | sports | 11 | 81.82% | 2 | 95.36c | -14.37% | 0.37 | -4424.4% | -4428.7% |
| V3 95-97c, 7 days | politics | 7 | 100.00% | 0 | 95.29c | +4.60% | 1.01 | +179.5% | +175.4% |
| V3 95-97c, 7 days | other | 14 | 100.00% | 0 | 95.21c | +4.67% | 5.56 | +340.9% | +336.5% |
| V4 97-99c, 7 days | sports | 13 | 92.31% | 1 | 97.15c | -5.19% | 0.29 | -1590.7% | -1595.0% |
| V4 97-99c, 7 days | politics | 11 | 100.00% | 0 | 97.91c | +1.99% | 4.12 | +61.6% | +57.5% |
| V4 97-99c, 7 days | other | 23 | 100.00% | 0 | 97.65c | +2.24% | 4.95 | +193.4% | +189.0% |
| V5 headline, best fit category | politics | 7 | 100.00% | 0 | 95.29c | +4.60% | 1.01 | +179.5% | +175.4% |
| 95-99c, 1 day (descriptive) | sports | 11 | 90.91% | 1 | 95.82c | -5.38% | 0.12 | -9544.5% | -9548.8% |
| 95-99c, 1 day (descriptive) | politics | 8 | 100.00% | 0 | 97.12c | +2.78% | 14.50 | +69.7% | +65.6% |
| 95-99c, 1 day (descriptive) | other | 10 | 100.00% | 0 | 97.40c | +2.51% | 0.96 | +1257.4% | +1252.9% |
| 95-99c, 7 days (descriptive) | sports | 13 | 84.62% | 2 | 96.08c | -12.18% | 0.37 | -3107.7% | -3112.0% |
| 95-99c, 7 days (descriptive) | politics | 11 | 100.00% | 0 | 97.18c | +2.72% | 4.12 | +83.4% | +79.2% |
| 95-99c, 7 days (descriptive) | other | 23 | 100.00% | 0 | 96.65c | +3.24% | 5.00 | +266.7% | +262.4% |

### Kalshi fit: sensitivities, the other side, capacity and money

| Rule | Pay 0.5c more: mean net, E | Slow (15 min later): entries, missed, mean net, E | Days + 1: E | No fee: mean net | Other side: n, won, net | Capacity a chance (median, mean) | All markets a year | $2,000 becomes (trades, worst week) | $700 becomes |
|---|---|---|---|---|---|---|---|---|---|
| V1 95-97c, 1 day | -1.38%, -158.2% | 14, 5, -2.97%, -255.4% | -80.9% | -0.57% | 18, 1, -13.2% | $1,060, $5,017 | - | - | - |
| V2 97-99c, 1 day | -1.72%, -149.7% | 21, 8, -3.32%, -213.8% | -89.8% | -1.07% | 20, 1, -21.9% | $795, $2,625 | - | - | - |
| V3 95-97c, 7 days | -2.37%, -190.6% | 23, 9, -0.03%, -6.1% | -126.5% | -1.56% | 19, 1, +23.3% | $242, $2,552 | - | - | - |
| V4 97-99c, 7 days | -0.35%, -29.3% | 39, 8, -0.79%, -54.1% | +3.1% | +0.30% | 24, 0, -100.0% | $381, $1,704 | - | - | - |
| V5 headline, best fit category | +4.09%, +155.4% | 5, 2, +4.89%, +150.4% | +158.0% | +4.95% | 5, 0, -100.0% | $910, $3,525 | - | - | - |
| 95-99c, 1 day (descriptive) | -0.89%, -79.1% | 24, 5, -1.75%, -128.4% | -32.2% | -0.18% | 20, 1, -21.9% | $1,060, $3,676 | - | - | - |
| 95-99c, 7 days (descriptive) | -1.62%, -114.8% | 42, 5, +0.35%, +18.6% | -69.9% | -0.91% | 20, 1, +17.1% | $275, $1,894 | - | - | - |

### Kalshi fit: calibration, first trade in each price bucket within 7 day(s) of the scheduled end

| Price bucket | Category | Markets | Mean price | Won | Lost | Won % (95% CI) | Won % minus price |
|---|---|---|---|---|---|---|---|
| 0.90-0.95 | all | 30 | 91.73c | 28 | 2 | 93.33% (78.7-98.2) | +1.60 |
| 0.90-0.95 | sports | 12 | 91.75c | 11 | 1 | 91.67% (64.6-98.5) | -0.08 |
| 0.90-0.95 | politics | 8 | 91.62c | 7 | 1 | 87.50% (52.9-97.8) | -4.13 |
| 0.90-0.95 | other | 10 | 91.80c | 10 | 0 | 100.00% (72.2-100.0) | +8.20 |
| 0.95-0.96 | all | 26 | 95.00c | 25 | 1 | 96.15% (81.1-99.3) | +1.15 |
| 0.95-0.96 | sports | 9 | 95.00c | 8 | 1 | 88.89% (56.5-98.0) | -6.11 |
| 0.95-0.96 | politics | 6 | 95.00c | 6 | 0 | 100.00% (61.0-100.0) | +5.00 |
| 0.95-0.96 | other | 11 | 95.00c | 11 | 0 | 100.00% (74.1-100.0) | +5.00 |
| 0.96-0.97 | all | 27 | 96.00c | 25 | 2 | 92.59% (76.6-97.9) | -3.41 |
| 0.96-0.97 | sports | 11 | 96.00c | 9 | 2 | 81.82% (52.3-94.9) | -14.18 |
| 0.96-0.97 | politics | 4 | 96.00c | 4 | 0 | 100.00% (51.0-100.0) | +4.00 |
| 0.96-0.97 | other | 12 | 96.00c | 12 | 0 | 100.00% (75.7-100.0) | +4.00 |
| 0.97-0.98 | all | 32 | 97.00c | 31 | 1 | 96.88% (84.3-99.4) | -0.12 |
| 0.97-0.98 | sports | 11 | 97.00c | 10 | 1 | 90.91% (62.3-98.4) | -6.09 |
| 0.97-0.98 | politics | 7 | 97.00c | 7 | 0 | 100.00% (64.6-100.0) | +3.00 |
| 0.97-0.98 | other | 14 | 97.00c | 14 | 0 | 100.00% (78.5-100.0) | +3.00 |
| 0.98-0.99 | all | 40 | 98.00c | 39 | 1 | 97.50% (87.1-99.6) | -0.50 |
| 0.98-0.99 | sports | 11 | 98.00c | 10 | 1 | 90.91% (62.3-98.4) | -7.09 |
| 0.98-0.99 | politics | 10 | 98.00c | 10 | 0 | 100.00% (72.2-100.0) | +2.00 |
| 0.98-0.99 | other | 19 | 98.00c | 19 | 0 | 100.00% (83.2-100.0) | +2.00 |
| 0.99-1.00 | all | 42 | 99.00c | 41 | 1 | 97.62% (87.7-99.6) | -1.38 |
| 0.99-1.00 | sports | 11 | 99.00c | 10 | 1 | 90.91% (62.3-98.4) | -8.09 |
| 0.99-1.00 | politics | 10 | 99.00c | 10 | 0 | 100.00% (72.2-100.0) | +1.00 |
| 0.99-1.00 | other | 21 | 99.00c | 21 | 0 | 100.00% (84.5-100.0) | +1.00 |

### Kalshi test: the rules

| Rule | Entries | Won | Upsets | Mean price | Mean net a $1 | Days locked (median) | R a locked $-year | T-bill | E = R - T (90%) | P trade | P portfolio | Fair-price null | E weighted to frame |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| V1 95-97c, 1 day | 145 | 95.86% | 6 (6 lost, 0 50-50) | 95.25c | +0.30% | 0.04 | +266.7% | 3.70% | +263.0% (-2286.8% to +2793.6%) | 0.4058 | 0.3755 | 0.4153 | +263.0% |
| V2 97-99c, 1 day | 205 | 97.07% | 6 (6 lost, 0 50-50) | 97.52c | -0.63% | 0.05 | -588.6% | 3.72% | -592.4% (-2284.4% to +955.8%) | 0.7264 | 0.7227 | 0.6199 | -592.4% |
| V3 95-97c, 7 days | 170 | 95.29% | 8 (8 lost, 0 50-50) | 95.23c | -0.27% | 0.05 | -93.2% | 3.71% | -96.9% (-1179.9% to +978.8%) | 0.5303 | 0.5201 | 0.5055 | -96.9% |
| V4 97-99c, 7 days | 245 | 96.73% | 8 (8 lost, 0 50-50) | 97.58c | -1.02% | 0.07 | -327.8% | 3.70% | -331.5% (-978.2% to +215.0%) | 0.8321 | 0.8644 | 0.7521 | -331.5% |
| V5 headline, best fit category | 9 | 88.89% | 1 (1 lost, 0 50-50) | 95.07c | -6.83% | 6.58 | -388.8% | 3.69% | -392.5% (-1739.6% to +297.0%) | 0.6544 | 0.7043 | 0.9310 | -392.5% |
| 95-99c, 1 day (descriptive) | 210 | 95.71% | 9 (9 lost, 0 50-50) | 96.32c | -0.86% | 0.05 | -742.1% | 3.72% | -745.8% (-2660.1% to +909.6%) | 0.7610 | 0.8202 | 0.6359 | -745.8% |
| 95-99c, 7 days (descriptive) | 249 | 95.18% | 12 (12 lost, 0 50-50) | 96.47c | -1.55% | 0.08 | -444.3% | 3.70% | -448.0% (-1091.4% to +175.2%) | 0.8784 | 0.9316 | 0.8282 | -448.0% |

### Kalshi test: by category

| Rule | Category | Entries | Won | Upsets | Mean price | Mean net a $1 | Days (median) | R | E |
|---|---|---|---|---|---|---|---|---|---|
| V1 95-97c, 1 day | sports | 107 | 96.26% | 4 | 95.22c | +0.75% | 0.04 | +3345.2% | +3341.4% |
| V1 95-97c, 1 day | politics | 7 | 85.71% | 1 | 95.41c | -10.52% | 5.32 | -838.5% | -842.1% |
| V1 95-97c, 1 day | other | 31 | 96.77% | 1 | 95.32c | +1.18% | 0.59 | +708.7% | +705.0% |
| V2 97-99c, 1 day | sports | 135 | 97.78% | 3 | 97.44c | +0.17% | 0.04 | +828.7% | +824.9% |
| V2 97-99c, 1 day | politics | 7 | 85.71% | 1 | 97.63c | -12.44% | 3.93 | -1118.8% | -1122.5% |
| V2 97-99c, 1 day | other | 63 | 96.83% | 2 | 97.67c | -1.03% | 0.60 | -571.8% | -575.6% |
| V3 95-97c, 7 days | sports | 110 | 96.36% | 4 | 95.21c | +0.88% | 0.04 | +2021.6% | +2017.9% |
| V3 95-97c, 7 days | politics | 9 | 88.89% | 1 | 95.07c | -6.83% | 6.58 | -388.8% | -392.5% |
| V3 95-97c, 7 days | other | 51 | 94.12% | 3 | 95.31c | -1.58% | 1.03 | -282.9% | -286.6% |
| V4 97-99c, 7 days | sports | 140 | 97.86% | 3 | 97.44c | +0.25% | 0.04 | +450.6% | +446.9% |
| V4 97-99c, 7 days | politics | 15 | 93.33% | 1 | 97.82c | -4.78% | 5.90 | -300.6% | -304.2% |
| V4 97-99c, 7 days | other | 90 | 95.56% | 4 | 97.74c | -2.38% | 0.72 | -479.3% | -483.0% |
| V5 headline, best fit category | politics | 9 | 88.89% | 1 | 95.07c | -6.83% | 6.58 | -388.8% | -392.5% |
| 95-99c, 1 day (descriptive) | sports | 136 | 96.32% | 5 | 95.99c | +0.08% | 0.04 | +353.1% | +349.4% |
| 95-99c, 1 day (descriptive) | politics | 8 | 87.50% | 1 | 96.54c | -9.51% | 3.16 | -853.8% | -857.5% |
| 95-99c, 1 day (descriptive) | other | 66 | 95.45% | 3 | 96.95c | -1.75% | 0.62 | -946.4% | -950.2% |
| 95-99c, 7 days (descriptive) | sports | 141 | 96.45% | 5 | 96.04c | +0.18% | 0.04 | +275.1% | +271.4% |
| 95-99c, 7 days (descriptive) | politics | 16 | 93.75% | 1 | 96.87c | -3.40% | 6.58 | -197.5% | -201.2% |
| 95-99c, 7 days (descriptive) | other | 92 | 93.48% | 6 | 97.08c | -3.88% | 0.84 | -707.0% | -710.7% |

### Kalshi test: sensitivities, the other side, capacity and money

| Rule | Pay 0.5c more: mean net, E | Slow (15 min later): entries, missed, mean net, E | Days + 1: E | No fee: mean net | Other side: n, won, net | Capacity a chance (median, mean) | All markets a year | $2,000 becomes (trades, worst week) | $700 becomes |
|---|---|---|---|---|---|---|---|---|---|
| V1 95-97c, 1 day | -0.19%, -172.8% | 57, 88, +2.60%, +1195.2% | +74.0% | +0.64% | 124, 4, -72.2% | $302, $3,807 | - | - | - |
| V2 97-99c, 1 day | -1.10%, -1038.8% | 89, 116, -0.41%, -242.0% | -168.7% | -0.45% | 166, 4, -80.6% | $340, $3,769 | - | - | - |
| V3 95-97c, 7 days | -0.76%, -266.1% | 73, 97, +3.10%, +615.2% | -51.5% | +0.07% | 130, 4, -73.5% | $273, $3,204 | - | - | - |
| V4 97-99c, 7 days | -1.50%, -483.4% | 120, 125, -1.54%, -318.3% | -178.2% | -0.85% | 174, 5, -56.7% | $324, $3,378 | - | - | - |
| V5 headline, best fit category | -7.29%, -418.5% | 9, 0, -6.98%, -430.3% | -340.1% | -6.51% | 2, 0, -100.0% | $319, $955 | - | - | - |
| 95-99c, 1 day (descriptive) | -1.34%, -1161.0% | 105, 105, +0.07%, +35.2% | -224.2% | -0.60% | 165, 6, -67.2% | $242, $2,896 | - | - | - |
| 95-99c, 7 days (descriptive) | -2.03%, -584.4% | 136, 113, -0.86%, -172.9% | -252.7% | -1.30% | 174, 7, -44.1% | $239, $2,456 | - | - | - |

### Kalshi test: calibration, first trade in each price bucket within 7 day(s) of the scheduled end

| Price bucket | Category | Markets | Mean price | Won | Lost | Won % (95% CI) | Won % minus price |
|---|---|---|---|---|---|---|---|
| 0.90-0.95 | all | 178 | 92.02c | 165 | 13 | 92.70% (87.9-95.7) | +0.68 |
| 0.90-0.95 | sports | 116 | 91.77c | 110 | 6 | 94.83% (89.2-97.6) | +3.06 |
| 0.90-0.95 | politics | 9 | 92.70c | 8 | 1 | 88.89% (56.5-98.0) | -3.81 |
| 0.90-0.95 | other | 53 | 92.45c | 47 | 6 | 88.68% (77.4-94.7) | -3.77 |
| 0.95-0.96 | all | 147 | 95.00c | 141 | 6 | 95.92% (91.4-98.1) | +0.91 |
| 0.95-0.96 | sports | 92 | 95.00c | 89 | 3 | 96.74% (90.8-98.9) | +1.74 |
| 0.95-0.96 | politics | 9 | 95.07c | 8 | 1 | 88.89% (56.5-98.0) | -6.18 |
| 0.95-0.96 | other | 46 | 95.00c | 44 | 2 | 95.65% (85.5-98.8) | +0.65 |
| 0.96-0.97 | all | 144 | 96.00c | 139 | 5 | 96.53% (92.1-98.5) | +0.53 |
| 0.96-0.97 | sports | 93 | 96.00c | 90 | 3 | 96.77% (90.9-98.9) | +0.77 |
| 0.96-0.97 | politics | 9 | 96.02c | 8 | 1 | 88.89% (56.5-98.0) | -7.13 |
| 0.96-0.97 | other | 42 | 96.00c | 41 | 1 | 97.62% (87.7-99.6) | +1.62 |
| 0.97-0.98 | all | 173 | 97.00c | 168 | 5 | 97.11% (93.4-98.8) | +0.11 |
| 0.97-0.98 | sports | 105 | 97.00c | 104 | 1 | 99.05% (94.8-99.8) | +2.05 |
| 0.97-0.98 | politics | 10 | 97.00c | 9 | 1 | 90.00% (59.6-98.2) | -7.00 |
| 0.97-0.98 | other | 58 | 97.00c | 55 | 3 | 94.83% (85.9-98.2) | -2.17 |
| 0.98-0.99 | all | 196 | 98.00c | 188 | 8 | 95.92% (92.2-97.9) | -2.08 |
| 0.98-0.99 | sports | 118 | 98.00c | 115 | 3 | 97.46% (92.8-99.1) | -0.54 |
| 0.98-0.99 | politics | 14 | 98.02c | 13 | 1 | 92.86% (68.5-98.7) | -5.16 |
| 0.98-0.99 | other | 64 | 98.00c | 60 | 4 | 93.75% (85.0-97.5) | -4.25 |
| 0.99-1.00 | all | 240 | 99.01c | 234 | 6 | 97.50% (94.7-98.8) | -1.51 |
| 0.99-1.00 | sports | 135 | 99.00c | 133 | 2 | 98.52% (94.8-99.6) | -0.48 |
| 0.99-1.00 | politics | 17 | 99.11c | 16 | 1 | 94.12% (73.0-99.0) | -4.99 |
| 0.99-1.00 | other | 88 | 99.01c | 85 | 3 | 96.59% (90.5-98.8) | -2.41 |

