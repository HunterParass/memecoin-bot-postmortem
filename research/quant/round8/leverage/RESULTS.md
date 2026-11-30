# Leverage with a 200-day filter (Gayed & Bilello): results (Nov 30, 2026)

## The answer

1. **No. None of the 5 tests beat simply holding SPY or QQQ on both return and risk.** 0 of 5 passed (the bar was
   P < 0.01; the smallest single P was 0.07). None of the four filter rules even had a better return-for-risk (Sharpe)
   than plain holding since Sep 2016.
2. **On the S&P 500 it gave the same money for more pain.** The 2x rule (SSO when the S&P is above its 200-day
   average, else T-bills) turned $2,000 into **$7,771**; plain SPY made **$7,892**. Its worst fall was **-44%
   against -34%**. The 3x rule (UPRO) made **$11,375** but fell **-59%**. A fixed 60% SPY / 40% SSO mix, never
   timed, made **$10,447** (worst fall -45%).
3. **On the Nasdaq-100 it made more money, but only because leverage paid in a booming decade.** The 2x rule (QLD)
   made **$21,010** and the 3x rule (TQQQ) **$39,451**, against **$11,994** in QQQ. But they fell **-45% and -61%**
   (QQQ -35%), and a fixed mix with the same swings, never timed, did about as well ($19,669 and $32,460).
   Plain TQQQ with no filter ended at **$40,688**, after an **-82%** fall in 2022.
4. **The filter mostly failed when it mattered.** It switched about 5 times a year, and 20 of 26 S&P exits were
   bought back within a month, 16 of them at a higher price. In 2022 the 2x S&P rule fell up to **36%** while SPY fell
   up to 24%. In 2026 so far the rules lost **9-20%** while SPY gained 8%. It can't dodge a one-day crash: on 1987's
   Black Monday it was still fully in, and a 3x fund would have lost **62% in one day**.
5. **Before 2016 it looked good on the S&P, and that is why it got famous.** In simulated data back to 1928 the 2x
   rule grew 12.9% a year against 9.4%, mostly by stepping aside for much of the 1929-32 crash. Even then its worst
   fall was **-76%** (3x: -91%), and on the Nasdaq since 1986 it did not help at all. The leveraged funds leak: since
   2016 UPRO lost about **10% a year to daily-reset decay plus 7% to fees and borrowing**; TQQQ 16% plus 8%.

**What it means for the owner.** "Hold 2x or 3x only above the 200-day line" is not a free lunch. Since it was
published it did not beat holding SPY or QQQ on risk, and on the S&P not even on money. Where it made more money
(Nasdaq), plain fixed leverage did about the same without any timing, and both fell 45-70% at their worst
($900-$1,400 on $2,000). Leveraged funds are built for days, not years: they can lose a third in one day. Holding a
plain index fund (or staked SOL) is still the simple answer. This has nothing to do with the bot.

**Next action for you: none.**

## 1. How it was done

- **Plan first.** PLAN.md (commit eb2cca3, 19:43 UTC) fixed the question, data, the rule, costs, the 5 tests, the
  nulls and the bar before anything was downloaded. Then the downloads, data checks and all the code (81bb889,
  20:01), the fit years and the frozen numbers (e9eb26d, 20:01), and **one** scoring run (404107f, 20:02). Nothing
  was changed after any scored number was seen. Amendments: 3 entries (two data-source notes, one exposure note).
- **The rule** (Gayed and Bilello, "Leverage for the Long Run", SSRN, March 2016; 2016 Charles H. Dow Award): at
  each close, if the index's total-return level is above its 200-day simple average, hold the 2x or 3x fund; else
  T-bills. The 200 days were never tuned. **We trade at the next day's close** (a beginner reads the signal after the
  close and acts the next day); the paper's same-close version and "a day late" are shown as sensitivities.
- **Funds.** Scored years: the real ProShares funds SSO and UPRO (S&P 500 2x, 3x), QLD and TQQQ (Nasdaq-100 2x, 3x);
  their prices already include their ~0.9% fee, borrowing cost and daily-reset decay. Out = the real T-bill fund BIL.
  Fit years: simulated funds, k x the index's daily total return - (k-1) x (T-bill + a borrowing spread) - 0.95% a
  year. The spread was fitted once per fund on its real days before Sep 2016 (0.46-1.07% a year).
- **Costs.** 0.05% a side + 0.05% slippage = 0.10% a side; a switch (sell one fund, buy the other) costs 0.20%.
  Taxes are not modelled; every sale is counted.
- **Periods.** Fit: simulated, S&P Oct 1928 - Aug 2016, Nasdaq-100 Jul 1986 - Aug 2016. **Scored: Sep 1, 2016 -
  Nov 27, 2026 (123 months), real funds.**
- **The 5 tests (k = 5, bar P < 0.05 / 5 = 0.01):** T1 S&P filter -> SSO; T2 -> UPRO; T3 Nasdaq filter -> QLD;
  T4 -> TQQQ (each against holding SPY or QQQ); T5 a fixed 1.4x S&P (60% SPY + 40% SSO, rebalanced monthly; 1.4 =
  T1's volatility over SPY's in the fit years) against SPY. To pass: ahead of holding on return AND Sharpe, each with
  a block-bootstrap P < 0.01 (paired, 6-month blocks of monthly returns, 10,000 resamples), AND ahead of 10,000
  random timings with the same time in market and the same number of switches, each P < 0.01 (T5 has no timing).

## 2. Results, scored years (Sep 2016 - Nov 2026, real funds)

| | $2,000 became | Yearly | Sharpe | Worst fall | 2020 | 2022 | Switches a year | Worst day while in | P return / Sharpe (bootstrap) | P return / Sharpe (random timing) | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Hold SPY | $7,892 | +14.3% | 0.80 | -34% | -34% | -24% | 0 | -10.9% | - | - | - |
| T1 S&P filter -> SSO | $7,771 | +14.2% | 0.57 | -44% | -24% | -36% | 5.0 | -11.6% | 0.52 / 0.88 | 0.84 / 0.69 | no evidence |
| T2 S&P filter -> UPRO | $11,375 | +18.5% | 0.59 | -59% | -34% | -49% | 5.0 | -17.5% | 0.35 / 0.86 | 0.69 / 0.61 | more return, not more per unit of risk |
| T5 fixed 1.4x (60% SPY + 40% SSO) | $10,447 | +17.5% | 0.75 | -45% | -45% | -34% | 0 | -15.5% | 0.069 / 1.00 | - | more return, not more per unit of risk |
| Hold QQQ | $11,994 | +19.1% | 0.89 | -35% | -29% | -35% | 0 | -12.0% | - | - | - |
| T3 Nasdaq filter -> QLD | $21,010 | +25.8% | 0.81 | -45% | -41% | -39% | 4.4 | -18.7% | 0.17 / 0.65 | 0.40 / 0.25 | more return, not more per unit of risk |
| T4 Nasdaq filter -> TQQQ | $39,451 | +33.8% | 0.80 | -61% | -57% | -52% | 4.4 | -27.6% | 0.15 / 0.67 | 0.29 / 0.21 | more return, not more per unit of risk |

"2020" and "2022" are the worst falls inside Feb-Apr 2020 and calendar 2022. Time in the leveraged fund: 84% of days.

**The leveraged funds held with no filter (the warning case):**

| Fund | $2,000 became | Yearly | Worst fall | 2022 fall | Worst day |
|---|---|---|---|---|---|
| SSO (2x S&P) | $14,728 | +21.5% | -59% | -47% | -23.4% (Mar 16, 2020) |
| UPRO (3x S&P) | $20,965 | +25.8% | -77% | -64% | -34.9% (Mar 16, 2020) |
| QLD (2x Nasdaq) | $28,073 | +29.4% | -64% | -63% | -24.3% (Mar 16, 2020) |
| TQQQ (3x Nasdaq) | $40,688 | +34.2% | -82% | -81% | -34.5% (Mar 16, 2020) |

In this decade (a strong bull market with no long, slow crash) the unfiltered funds made *more* than the filtered
rules, because the filter's whipsaws cost more than the crashes it avoided. In a decade like 2000-2009 they are
wiped out: the simulated 3x Nasdaq fund fell **-99.98%** from 2000 to 2009 and had not recovered by 2016; the 3x S&P
fund fell **-99.9%** in 1929-32 and took until 1956 to get back.

**Against a mix with the same swings and no timing** (TABLES.md section 3): T1 lost to 64% SPY + 36% SSO ($10,163,
same -44% worst fall); T2 lost to 98% SSO + 2% UPRO ($14,885); T3 and T4 ended with somewhat more money than a
48% QQQ / 52% QLD mix ($19,669, worst -52%) and a 72% QLD / 28% TQQQ mix ($32,460, worst -70%), within luck (P
0.37-0.43), with about the same Sharpe (0.81 against 0.82; 0.80 against 0.78). So on the Nasdaq the filter's only visible gift was a
somewhat smaller worst fall than fixed leverage, not more growth.

**Random timing.** Shuffling each rule's own in and out spells: the S&P rules did *worse* than the typical random
timing (T1 +14.2% a year against a random median of +17.6%); the Nasdaq rules a bit better than the median (T4
+33.8% against +28.9%) but far from the top 1% (+56.6%).

**Why the filter didn't help since 2016** (extra.json): the bear markets were either fast or choppy. In Feb-Mar 2020
the S&P rule sold on Feb 28, bought back Mar 3, sold Mar 4, bought Mar 5 and sold Mar 6; it still fell less than SPY
(-24% against -34%). The Nasdaq rule sold on Mar 10, bought back on Mar 11 and so held TQQQ on Mar 12, when it lost
about 27% in a day: it fell more than QQQ (-41% and -57% against -29%). In 2022 the S&P rule switched 15 times and
fell up to 36%, against SPY's 24%. Calendar years ahead of holding (of 11, counting Sep-Dec 2016): S&P 2x
5, S&P 3x 6, Nasdaq 2x 7, Nasdaq 3x 9; the fixed 1.4x mix 9. In 2026 they sold in March, bought back higher in April,
and were caught by the Nov 5 drop (the 3x funds lost 13-19% that day) before selling again in November.

**A day late, or the paper's same close** (TABLES.md section 4). Acting one day later than planned changed the end
value of $2,000 from $7,771 to $6,851 (S&P 2x), $11,375 to $9,229 (S&P 3x), $21,010 to $31,072 (Nasdaq 2x) and
$39,451 to $69,357 (Nasdaq 3x). Swings that large from a one-day shift mean the results are mostly luck of timing,
not a stable edge. Only the day-late Nasdaq versions edged past QQQ's Sharpe (0.94 and 0.93 against 0.89); the same
one-day shift made the S&P versions worse.

**Volatility decay and costs, a year (log growth), Sep 2016 - Nov 2026:**

| Fund | k x the index | Lost to daily-reset decay | Lost to fee + borrowing + tracking | What the fund made |
|---|---|---|---|---|
| SSO | +27.0% | -3.3% | -4.1% | +19.5% |
| UPRO | +40.5% | -10.1% | -7.4% | +22.9% |
| QLD | +35.4% | -5.2% | -4.3% | +25.8% |
| TQQQ | +53.1% | -15.8% | -7.8% | +29.4% |

In plain terms: UPRO did not make 3 x SPY's 14.3% a year (43%); it made 25.8%. The decay matches the textbook
formula (k^2 - k)/2 x variance to within 0.2% a year. Borrowing costs rise with interest rates.

## 3. Results, fit years (simulated, before Sep 2016)

| | Yearly | Sharpe | Worst fall | 1929-32 | 1987 | 2000-02 | 2008 | Switches a year | Worst day while in |
|---|---|---|---|---|---|---|---|---|---|
| Hold S&P (SPY, 1928-2016) | +9.4% | 0.39 | -84% | -84% | -33% | -48% | -55% | 0 | -20.5% (Oct 19, 1987) |
| S&P filter, 1x | +8.9% | 0.47 | -48% | -22% | -33% | -13% | -18% | 5.5 | -20.6% (1987) |
| S&P filter -> 2x | +12.9% | 0.47 | -76% | -40% | -59% | -29% | -32% | 5.5 | -41.1% (1987) |
| S&P filter -> 3x | +16.0% | 0.50 | -91% | -56% | -78% | -43% | -44% | 5.5 | -61.6% (1987) |
| 2x S&P, no filter | +10.0% | 0.35 | -98% | -98% | -61% | -79% | -84% | 0 | -41.0% |
| 3x S&P, no filter | +7.9% | 0.36 | -99.9% | -100% | -80% | -92% | -96% | 0 | -61.5% |
| Fixed 1.4x S&P (T5) | +10.1% | 0.37 | -93% | -93% | -45% | -63% | -70% | 0 | -28.0% |
| Hold Nasdaq-100 (QQQ, 1986-2016) | +12.7% | 0.48 | -83% | - | -40% | -83% | -53% | 0 | -15.1% |
| Nasdaq filter -> 2x | +11.9% | 0.40 | -67% | - | -49% | -62% | -35% | 7.7 | -30.4% (1987) |
| Nasdaq filter -> 3x | +12.0% | 0.42 | -85% | - | -66% | -81% | -48% | 7.7 | -45.5% (1987) |

The windows show the worst fall inside each crash's dates (PLAN.md section 8); the S&P 2x rule's full worst fall ran
from Sep 1929 to Apr 1933 (-76%: the losses went on in the choppy 1932-33 market). The S&P 2x rule's P values here: 0.067 and
0.19 by bootstrap, 0.006 and 0.002 against random timing: it beat random timing, but even with 88 years it was not
clearly ahead of holding. On the real funds in 2008 the S&P 2x rule fell -32% (SSO held -85%, SPY -55%) and the
Nasdaq 2x rule -36% (QLD held -83%): the filter's best case is a slow crash like 2008.

**The simulation against the real funds:** the fitted borrowing spread was 0.65% (SSO), 0.46% (UPRO), 1.07% (QLD),
0.52% (TQQQ) a year. Out of sample (Sep 2016 - Nov 2026) the simulation ran ahead of the real funds by +0.11% (SSO),
+0.69% (UPRO), -0.10% (QLD) and +0.98% (TQQQ) a year (worst single-year gap 3.6%, TQQQ): the real 3x funds cost a
bit more than in their early years, so the simulated fit years may flatter them slightly.

## 4. Against our other options (same last day, Nov 27, 2026)

| Option | $2,000 became | Yearly | Worst fall |
|---|---|---|---|
| SPY held (Sep 2016 - Nov 2026) | $7,892 | +14.3% | -34% |
| QQQ held | $11,994 | +19.1% | -35% |
| Best filter rule (Nasdaq -> TQQQ) | $39,451 | +33.8% | -61% |
| BTC held (Sep 2016 - Nov 2026) | $208,060 | +57.4% | -83% |
| SOL held (Apr 2020 - Nov 2026; SPY made $5,727 over the same span) | $150,528 | +91.9% | -96% |
| Staked SOL | about 5% a year more than SOL held, in SOL | | |
| The memecoin rule (about -5% a trade) | 100 trades at -5% each leave about $12 | | |

These are hindsight numbers from one decade. BTC and SOL fell 83-96% on the way; the leveraged rules 45-61%.

## 5. What it would take in practice with $700-$2,000

- **Access.** SSO, UPRO, QLD, TQQQ and BIL are US-listed ETFs. Many brokers sell fractional shares, so $700 is
  enough. Some countries' rules block retail buyers from US-listed ETFs; local leveraged products then exist with the
  same daily reset, often with higher fees. Brokers usually ask you to confirm you understand leveraged products.
- **Work.** Check the index against its 200-day average after every close; act the next day. About 5 switches a
  year (10 trades). Acting a day late changed the 10-year result by up to $30,000 on $2,000, either way (section 2).
- **Costs.** The funds' own costs are large (above). Each switch costs ~0.2% in spreads and slippage, plus currency
  conversion if your account isn't in dollars. Each exit is a sale: in most places a taxable event, about 2-3 a year.
- **Risk warning (plain English).** A 3x fund can lose a third of its value in one day (UPRO -35% on Mar 16, 2020;
  a simulated -62% on Oct 19, 1987). If the index ever fell 33% in a day, a 3x fund would be worth about nothing. The
  200-day filter cannot react inside a day or over a weekend. Long sideways, choppy markets bleed a leveraged fund
  even when the index ends flat.
- **Forward paper test:** not proposed (nothing passed).

## 6. Honesty

- **Variants tried:** exactly the 5 frozen tests; every number for every one is reported (TABLES.md). The shown-only
  versions (unfiltered funds, 1x filter, same close, a day late, no/doubled costs, price-index signal) were fixed in
  the plan and computed once alongside. They are not tests: only the day-late Nasdaq versions had a higher Sharpe
  than QQQ (0.93-0.94 against 0.89), and the same one-day shift hurt the S&P versions.
- **What was seen when.** Before the plan: round 6's trend results (the unleveraged 200-day line on SPY since 1993)
  and general knowledge of the big crashes and of the funds' strong 2016-2026 decade. Before scoring: the fit-year
  results (they set L = 1.4 by the plan's fixed rule) and, by accident, the S&P 500's monthly average level for Oct
  and Nov 2026 and the days UPRO/TQQQ moved more than 25% (amendment 1). After scoring: only extra.py (descriptive:
  drawdown dates, switch dates), nothing re-scored.
- The data checks passed the plan's rule: Yahoo and stockanalysis.com agreed on every daily change of all 7 funds
  (1,254 common days, max gap 0.01%); the built S&P total return matched ^SP500TR within 0.08% a year on average
  (1988-2025); ^IRX matched Ken French's RF within 0.13% a year; BIL ran 0.11% a year under the bill (its fee).

## 7. Limits

- One scored decade (123 months), dominated by a Nasdaq boom: a 10-year test can't tell a 2-3% a year edge from luck,
  and a different decade (2000-2009) would look the opposite for the unfiltered funds.
- The fit years are simulated: no leveraged funds or T-bill funds existed before 2006/2007, and 1930s borrowing at
  T-bill + 0.5-1% is generous. The S&P 500 before 1957 is Yahoo's back-filled ^GSPC (the 90-stock index); its
  dividends are Shiller's monthly figures spread evenly over each month. Nasdaq-100 dividends before QQQ (1999) are
  assumed at 0.5% a year; Yahoo does not serve the Nasdaq-100 total-return index, so QQQ + its fee stands in after.
- The next-close trade assumes the closing price; a real order during the day gets a different price. Taxes and
  currency costs are not modelled. Sharpe is measured on monthly returns.
- The paper is dated March 2016; this study scores from September 2016 (as briefed), so Mar-Aug 2016 counts as fit.

## 8. Sources

- Gayed, M. and Bilello, C., "Leverage for the Long Run - A Systematic Approach to Managing Risk and Magnifying Returns
  in Stocks", SSRN, March 3, 2016. Summaries read: CXO Advisory,
  https://www.cxoadvisory.com/volatility-effects/leveraging-the-u-s-stock-market-based-on-sma-rules/ ; QuantConnect,
  https://www.quantconnect.com/learning/articles/investment-strategy-library/leveraged-etfs-with-systematic-risk-management
- Prices, dividends, ^GSPC, ^SP500TR, ^NDX, ^IRX, BTC-USD, SOL-USD: Yahoo Finance chart API,
  https://query1.finance.yahoo.com/v8/finance/chart/SPY?period1=-1500000000&period2=...&interval=1d&events=div,split
- Second source for the fund closes: stockanalysis.com, https://stockanalysis.com/api/symbol/e/spy/history?range=10Y&period=Daily
- Shiller's monthly S&P 500 dividends (public mirror): https://raw.githubusercontent.com/datasets/s-and-p-500/main/data/data.csv
  (original: http://www.econ.yale.edu/~shiller/data.htm)
- Ken French daily factors (RF): https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html
- Fund facts (daily-reset 2x/3x funds, fees): https://www.proshares.com
- Our earlier results: research/quant/round6/trend/RESULTS.md (unleveraged trend rules), round 4 (staking SOL).

## 9. Files and rerun

All in `research/quant/round8/leverage/`: PLAN.md (with amendments), fetch.sh, common.py, checks.py (checks.json),
selftest.py, train.py (train_results.json, frozen.json), score.py (results.json), report.py (TABLES.md), extra.py
(extra.json), RESULTS.md.

```
S=<an empty scratch folder>
bash research/quant/round8/leverage/fetch.sh $S          # ~15 minutes when Yahoo rate-limits; ~11 MB
cd research/quant/round8/leverage
PY=/home/user/ClaudeBot/.venv/bin/python
R8LEV_RAW=$S $PY -I selftest.py
R8LEV_RAW=$S $PY -I checks.py
R8LEV_RAW=$S nice -n 10 $PY -I train.py                 # seconds
R8LEV_RAW=$S nice -n 10 $PY -I score.py                 # seconds
$PY -I report.py
R8LEV_RAW=$S $PY -I extra.py
```

Yahoo revises its history now and then, so a rerun on a later download can differ slightly.
