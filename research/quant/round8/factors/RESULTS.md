# "Smart beta" factor funds against plain SPY: the results (Nov 30, 2026)

## The answer

1. **No. None of the 5 factor funds tested beat simply holding SPY**, on return or on risk, after its fee. 0 of 5
   passed (the bar was P < 0.01; the closest came to P = 0.51). On $2,000 put in at launch:
   value (VTV, 2004) **$16,382** against SPY's **$19,448**; small-cap value (VBR, 2004) **$15,931** against
   **$19,448**; momentum (MTUM, 2013) **$11,453** against **$11,474**; quality (QUAL, 2013) **$10,548** against
   **$10,803**; low volatility (USMV, 2011) **$10,453** against **$15,084**.
2. **The "safer" fund was just "less stock".** USMV swung less than SPY (11% a year against 14%) and grew less
   (11.6% a year against 14.3%). A plain mix of 81% SPY and 19% T-bills, with the same swings, ended with **more
   money ($10,947) and a smaller worst fall (-28% against USMV's -33%)**.
3. **The funds held what they promised; the extra return just didn't come.** Each fund really was tilted to its
   factor (value, momentum, quality, low swings). The 9 other funds told the same story: equal weight (RSP) tied
   SPY since 2003 ($24,582 against $24,309); small-cap value IJS is ahead since 2000 only thanks to its first five
   years and has trailed since 2016; the global fund VT made **$8,898 against $15,872** since 2008. None beat SPY by
   more than luck.
4. **In up to 100 years of academic data, most factor premiums shrank by half or more once published.** Value earned
   **+5.3% a year before its 1992 paper, +2.0% after**; size +3.5% then +0.1%; momentum +8.8% then +4.7%;
   profitability +3.3% then +1.8%; investment +4.4% then +0.2%. The average drop was 55% (McLean and Pontiff found
   58%). After publication none of the five is clearly above zero. Only low volatility kept its edge, and only as
   "the market's return with less risk", not as more return.
5. **Waiting for a factor to pay is long and painful.** VTV has trailed its best point against SPY since **March 2007:
   19.7 years and counting**, at worst 35% behind. USMV since June 2016 (10 years, at worst 41% behind). Even if a
   factor truly added 2% a year, telling that from luck would take about **12 years (QUAL) to 120 years (MTUM)** of
   history; about 40 for VTV.

**What it means for the owner.** "Smart beta" funds are not an upgrade on a plain index fund. They bought real
exposure to the academic factors, but the factors themselves mostly faded after they became famous, and the funds
lagged or tied SPY. The "low volatility" fund's smoother ride cost more than simply holding a bit less stock and some
T-bills. It is the same answer as every earlier test: one cheap, plain index fund (S&P 500 or total market) is the
simple winner. Nothing to build or paper-trade.

**Next action for you: none.**

## 1. How it was done

- **Plan first.** `PLAN.md` and `frozen.json` were committed at 18:56 UTC, before any price or factor file was
  downloaded. They fixed the 5 tests (one fund per academic factor, the biggest in each family), the 9 funds
  reported without a verdict, the bar, the nulls, the periods and each factor's publication date (with citations).
- **Data.** Daily closes and dividends from Yahoo's chart API (each fund from its first trade to Nov 27, 2026);
  Ken French's monthly factor and portfolio files (to Sep 2026); T-bills from Yahoo's ^IRX (13-week bill); fees
  from each issuer's page. Checks before any comparison (`checks.json`): my close-plus-dividends total return matches
  Yahoo's adjusted close (drift under 0.01% a year for every fund); stockanalysis.com's closes match Yahoo's on
  every one of the last 5 years' days for SPY and the 5 tested funds (Stooq refused); ^IRX tracks French's
  T-bill rate (correlation 0.99); French's 2x3 portfolios rebuild his value, momentum, profitability and investment
  factors exactly.
- **Each fund's period.** From its first full month after launch to Nov 2026, with SPY and T-bills on exactly the
  same months. Monthly total returns (dividends reinvested), after the fund's own fee (it is inside the price).
- **The bar (k = 5, P < 0.05 / 5 = 0.01, one-sided).** A fund passes only if it beats SPY on yearly growth (for a
  calmer fund: beats the SPY/T-bill mix with the same swings) AND beats SPY's Sharpe ratio (return over T-bills per
  unit of swing), both by a paired block bootstrap over months (6-month blocks, 10,000 resamples).
- **What the funds hold.** Each fund's monthly return regressed on French's six factors (market, size, value,
  profitability, investment, momentum; Newey-West t), plus a low-minus-high variance factor for the low-volatility
  funds.
- **Before and after publication.** Each factor's average return (for low volatility, its CAPM alpha) from the
  start of French's data to the month its paper appeared, and after, as in McLean and Pontiff (2016).
- **One scoring run** at 19:10 UTC (8 seconds); every number below comes from it (`results.json`, `TABLES.md`),
  plus descriptive add-ons from `extra.py`.

## 2. The 5 frozen tests

| Fund (since) | $2,000 became | SPY, same months | Growth a year: fund / SPY | Swings a year: fund / SPY | Sharpe: fund / SPY | Worst fall: fund / SPY | P (return; Sharpe) | Verdict |
|---|---|---|---|---|---|---|---|---|
| VTV value (Feb 2004) | $16,382 | $19,448 | 9.6% / 10.5% | 14.5% / 14.6% | 0.59 / 0.64 | -59% / -55% | 0.72; 0.72 | no evidence, behind |
| VBR small-cap value (Feb 2004) | $15,931 | $19,448 | 9.5% / 10.5% | 19.0% / 14.6% | 0.48 / 0.64 | -62% / -55% | 0.68; 0.91 | no evidence, behind |
| MTUM momentum (May 2013) | $11,453 | $11,474 | 13.7% / 13.7% | 17.1% / 14.3% | 0.73 / 0.85 | -34% / -34% | 0.51; 0.75 | no evidence, behind |
| QUAL quality (Aug 2013) | $10,548 | $10,803 | 13.3% / 13.5% | 14.5% / 14.3% | 0.81 / 0.83 | -34% / -34% | 0.58; 0.62 | no evidence, behind |
| USMV low volatility (Nov 2011) | $10,453 | $15,084 (same-swing mix: $10,947) | 11.6% / 14.3% (mix 11.9%) | 11.2% / 13.8% | 0.89 / 0.92 | -33% / -34% (mix -28%) | 0.58; 0.58 | safer for less |

Every P is far above the 0.01 bar; most return gaps are negative. The same holds with 3- or 12-month bootstrap
blocks and with VTI (the total US market) as the benchmark (TABLES.md section 2).

## 3. The other funds (reported, no verdict)

| Fund | Family | Fee | Since | $2,000 became | SPY, same months | Growth a year: fund / SPY | Worst fall: fund / SPY | P (return; Sharpe) |
|---|---|---|---|---|---|---|---|---|
| IWD | value | 0.18% | Jun 2000 | $16,325 | $16,289 | 8.2% / 8.2% | -60% / -55% | 0.49; 0.49 |
| RPV | deep value | 0.35% | Apr 2006 | $12,554 | $16,325 | 9.3% / 10.7% | -75% / -55% | 0.68; 0.93 |
| IJS | small-cap value | 0.18% | Aug 2000 | $22,632 | $16,229 | 9.7% / 8.3% | -60% / -55% | 0.30; 0.53 |
| AVUV | small-cap value | 0.25% | Oct 2019 | $5,355 | $5,428 | 14.7% / 14.9% | -49% / -34% | 0.51; 0.77 |
| DFSV | small-cap value | 0.30% | Mar 2022 | $3,197 | $3,555 | 10.4% / 12.9% | -28% / -22% | 0.67; 0.73 |
| SPLV | low volatility | 0.25% | Jun 2011 | $8,838 | $14,175 | 10.1% / 13.5% | -36% / -34% | 0.74; 0.72 |
| RSP | equal weight | 0.20% | May 2003 | $24,582 | $24,309 | 11.2% / 11.2% | -60% / -55% | 0.48; 0.82 |
| LRGF | multi-factor | 0.08% | May 2015 | $7,221 | $8,450 | 11.7% / 13.2% | -36% / -34% | 0.92; 0.91 |
| VT | global stocks (context) | 0.06% | Jul 2008 | $8,898 | $15,872 | 8.4% / 11.9% | -50% / -47% | 1.00; 1.00 |

IJS is the one fund ahead of SPY by a clear margin since launch, but almost all of that came in its first years
(it beat SPY by 23 points in Aug-Dec 2000, then by 23, 8, 12 and 12 points in 2001-2004); it has trailed since Dec
2016. Over the last 10 years
every factor fund made less than SPY; over the last 5 years VTV, IWD, RPV and LRGF made a little more (VTV $3,641
against $3,419), within luck (P 0.10-0.44).

## 4. Did each fund deliver its factor? Yes; the factor just didn't pay

| Fund | Its tilt (French factor loading, t) | Alpha a year after the fee (t) | The factor itself while the fund was live |
|---|---|---|---|
| VTV | value 0.30 (9.9) | -0.5% (-0.8) | value -0.2% a year (t -0.1) |
| VBR | size 0.61 (22.3), value 0.32 (9.9) | -0.9% (-1.6) | size -0.5%, value -0.2% |
| MTUM | momentum 0.45 (7.6) | -0.6% (-0.4) | momentum +3.1% (t 1.0) |
| QUAL | profitability 0.17 (4.1) | -0.6% (-0.7) | profitability +2.1% (t 1.0) |
| USMV | market 0.72, i.e. 28% less market (t of beta - 1: -6.7); low-volatility 0.20 (6.7) in a second fit | -0.6% (-0.4) | low-vol CAPM alpha +8.1% (t 1.5) |
| SPY (1993 on) | market 0.99, size -0.15 | -0.1% (-0.7) | - |

Every fund with a target factor carried it, by the rule fixed in the plan (TABLES.md section 5 has all 14 and
SPY). None earned a reliable extra return beyond its factor tilts; the after-fee alphas of the 13 US funds sit
between -1.5% and +0.8% a year, none significantly positive (VT, which holds non-US stocks, shows -3.0% against
these US factors). In the funds' own years the factors they target mostly paid little or nothing.

## 5. Each factor before and after its paper (Ken French data, 1926/1963 to Sep 2026)

| Factor | Paper (published) | Before: % a year (t) | After: % a year (t) | Drop | Clearly above zero after? |
|---|---|---|---|---|---|
| Size (small minus big) | Banz (Mar 1981) | +3.5% (2.1) | +0.1% (0.1) | 97% | no |
| Value (cheap minus dear) | Fama and French (Jun 1992) | +5.3% (3.2) | +2.0% (0.9) | 62% | no |
| Momentum (winners minus losers) | Jegadeesh and Titman (Mar 1993) | +8.8% (4.7) | +4.7% (1.6) | 47% | no |
| Profitability (robust minus weak) | Novy-Marx (Apr 2013) | +3.3% (2.6) | +1.8% (0.9) | 46% | no |
| Investment (conservative minus aggressive) | Titman, Wei and Xie (Dec 2004) | +4.4% (3.3) | +0.2% (0.1) | 95% | no |
| Low volatility (CAPM alpha of low minus high variance) | Ang, Hodrick, Xing and Zhang (Feb 2006) | +7.5% (2.6) | +8.5% (2.1) | none (-14%) | yes |

- Average drop 55% (median 55%), close to McLean and Pontiff's 58% across 97 anomalies. Each drop on its own is
  uncertain (t of the change -0.6 to -2.0; only investment's is borderline), but together they point one way. With the earlier value paper
  (Rosenberg, Reid and Lanstein, 1985) the drop is 67%; with Fama and French (2015) for profitability, 35%.
- These are long-short numbers (buy one side, short the other), before trading costs; a beginner can't hold them.
  The long-only side a fund can buy, against the whole market: big cheap stocks +4.0% a year before 1992, +1.2%
  after (t 0.6); big recent winners +3.9% then +1.4% (t 1.3); big profitable firms +0.9% then +1.6% (t 1.8).
- Low volatility "survived" in a narrow sense: since 2006 the calmest fifth of US stocks earned about the market's
  return (-0.2% a year against it) with 28% less market exposure (CAPM alpha +2.7% a year, t 2.5). That is "same
  return, less risk". USMV carried that tilt, yet over 2011-2026 it still fell behind even a simple
  same-risk SPY/T-bill mix.

## 6. Tracking-error regret: how long each fund trailed SPY

| Fund | Longest stretch below its best point against SPY | Worst gap in it | Share of 5-year windows behind SPY |
|---|---|---|---|
| VTV | 19.7 years, Mar 2007 to now (still behind) | -35% | 90% |
| VBR | 9.9 years, Dec 2016 to now | -42% | 60% |
| MTUM | 5.3 years, Jan 2021 to Jun 2026 (caught up) | -28% | 51% |
| QUAL | 10.8 years, Feb 2016 to now | -12% | 74% |
| USMV | 10.4 years, Jun 2016 to now | -41% | 80% |
| RSP | 12.4 years, Jun 2014 to now | -30% | 55% |
| VT | 17.2 years, Sep 2009 to now | -46% | 100% |

Most beginners quit a fund after 2-3 bad years against the index. Every factor fund with 10 or more years of
history had a stretch of 5 to 20 years behind its own best point against SPY (the young AVUV and DFSV: almost 4
years so far). How noisy the race is: each fund's yearly result typically strays from
SPY's by 3% (QUAL, LRGF) to 16% (AVUV). With that much noise, a true edge of 2% a year would need about 12 years of
history (QUAL) to 38 (VTV), 74 (USMV), 113 (VBR) or 121 (MTUM) to clear the bar; a 1% edge, four times as long
(`extra.json`).

## 7. Against holding SPY, BTC, SOL, staking SOL and the memecoin rule

| On $2,000 | Last 10 years (Dec 2016 - Nov 2026) | Worst fall | Last 5 years (Dec 2021 - Nov 2026) | Worst fall |
|---|---|---|---|---|
| SPY | $7,745 (+14.5% a year) | -34% | $3,419 (+11.3%) | -24% |
| Best factor fund in the window | MTUM $7,543 | -34% | VTV $3,641 (+12.7%; P 0.31 vs SPY) | -17% |
| Worst factor fund in the window | IJS $4,504 | -48% | SPLV $2,788 | -17% |
| Global stocks (VT) | $6,129 | -34% | $3,181 | -26% |
| BTC | $160,566 (+55% a year) | -83% | $2,100 (+1%) | -72% |
| SOL (from Apr 2020) | - | - | $686 (-19% a year) | -96% |
| SOL staked (~5% a year added) | - | - | ~$876 | -96% |
| The memecoin rule (about -5% a trade) | after 20 trades about $717; after 50 about $154 | | | |

The factor funds sit in a narrow band around SPY; crypto's range is far wider in both directions (BTC's last 10
years were spectacular, its last 5 flat, with falls of 72-83% on the way). The memecoin rule loses steadily.

## 8. What it would take with $700-$2,000 (no country assumed)

- **One fund, bought once, held.** Any of these trades like a share; last prices (Nov 27, 2026): SPY $728, VTI $359,
  VTV $224, USMV $103, QUAL $55. With $700, one SPY share doesn't fit; a total-market fund (VTI) or a broker that
  sells fractional shares solves that. Several S&P 500 and total-market funds charge 0.02-0.03% a year, cheaper than
  SPY's 0.0945% (SPY is used here because it has the longest history).
- **Costs.** One purchase: a bid-ask spread of a few hundredths of a percent and whatever the broker charges (zero
  at many). The fee is taken inside the price.
- **Taxes.** Dividends over the last 12 months: SPY 1.0%, VTI 1.1%, value funds 1.3-2.1% (VTV 1.9%, RPV 2.1%), SPLV
  2.1%. Many tax systems tax dividends every year, so the higher-yield factor funds carry a small extra tax drag
  that is not in the numbers above.
- **Access.** Some countries restrict retail buying of US-listed funds; locally listed funds tracking the same
  indexes usually exist. Non-US residents often pay a withholding tax on US dividends.
- Nothing passed, so there is no factor version to sketch and no forward check to propose. If a smoother ride is
  wanted, a fixed split (for example 80% index fund, 20% T-bill fund) did the same job as USMV here, with no factor
  fund and no decisions.

## 9. Honesty: what was tried and what was seen when

- 18:52 UTC: metadata only (French files' sizes and dates, which sources answer). 18:56: plan committed.
  18:58-19:03: downloads and data checks (agreement statistics only). 19:05: checks, fees and self-tests committed.
  19:09: scoring and report code committed after a smoke run whose output (200 resamples, in the scratch folder) was
  not read. 19:10: the single scoring run. 19:12: `extra.py` (descriptive, after the results; logged in the plan).
- Variants: 14 funds (5 tested, 9 reported), each against SPY, with VTI and two other block sizes as sensitivities,
  and two common windows; 6 factors with one main split, 3 sensitivity splits and a three-way split. Only the 5
  tests had a verdict. No choice was changed after any return was seen.
- Amendments (all in PLAN.md): Stooq refused, so stockanalysis.com was the second price source (it returned 5 years,
  not 10); launch months from the data (DFSV first traded Feb 2022, not Jun 2022 as I had written); the post-results
  add-ons. The plan's paper samples were checked against two papers' text before the plan was committed.
- Known before starting, from general knowledge: value's long slump from 2007 to 2020, equal weight lagging in the
  mega-cap rally, minimum-volatility funds falling less in 2020 and 2022, McLean and Pontiff's 58%. The funds were
  chosen by size, not by past returns.
- No bot data, no memecoin data and nothing about pump.fun were opened; no secrets were read.

## 10. Limits

- **Short live records.** MTUM and QUAL have 13 years, USMV 15, AVUV 7, DFSV under 5. Section 6 shows that even 20
  years can't tell a modest true edge from luck. "No evidence" is not "proof of no edge"; it means the edge, if any,
  was too small to matter against the noise and the waiting.
- **One era.** 2004-2026 was dominated by large US growth and technology stocks, a bad stretch for value and small
  caps. A different 20 years (2000-2006, for instance) favoured them; the French history covers many eras and still
  shows the post-publication drop.
- **Survivorship tilt.** The funds were picked because they are big today; funds that closed are missing. That
  flatters the factor side, so the "no" is if anything conservative.
- **Academic factors are long-short and gross of costs;** the long-only legs are shown as the closer comparison.
  Low volatility is measured one way (CAPM alpha of the lowest minus highest variance fifth); other versions
  (betting against beta) were not tested.
- The same-swing mix has no fee on its T-bill part (a tilt in its favour of about 0.02% a year at USMV's weight,
  with a T-bill fund charging ~0.1%). The T-bill rate is the 13-week bill, about 0.2% a year from French's 1-month rate on average.
- Taxes are not modelled. Fees are today's; earlier fees were often higher, and those are inside the prices.
- US funds only (plus VT for context); non-US factor funds were not covered.

## 11. Sources

- Fund prices and dividends: Yahoo Finance chart API, `https://query2.finance.yahoo.com/v8/finance/chart/<ticker>`;
  check: stockanalysis.com history API, `https://stockanalysis.com/api/symbol/e/<ticker>/history`.
- Ken French data library: https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html (files
  `F-F_Research_Data_Factors`, `F-F_Research_Data_5_Factors_2x3`, `F-F_Momentum_Factor`, `Portfolios_Formed_on_VAR`,
  `6_Portfolios_2x3`, `6_Portfolios_ME_Prior_12_2`, `6_Portfolios_ME_OP_2x3`, `6_Portfolios_ME_INV_2x3`; CRSP data
  to Sep 2026).
- Fees: the issuer pages listed in `fees.json` and TABLES.md section 9 (SSGA, Vanguard, iShares, Invesco, Avantis,
  Dimensional), read Nov 30, 2026.
- McLean, R. D. and Pontiff, J. (2016), "Does academic research destroy stock return predictability?", Journal of
  Finance 71(1), 5-32, https://doi.org/10.1111/jofi.12365
- Banz, R. W. (1981), Journal of Financial Economics 9(1), 3-18, https://doi.org/10.1016/0304-405X(81)90018-0
- Fama, E. F. and French, K. R. (1992), Journal of Finance 47(2), 427-465,
  https://doi.org/10.1111/j.1540-6261.1992.tb04398.x
- Jegadeesh, N. and Titman, S. (1993), Journal of Finance 48(1), 65-91,
  https://doi.org/10.1111/j.1540-6261.1993.tb04702.x
- Novy-Marx, R. (2013), Journal of Financial Economics 108(1), 1-28, https://doi.org/10.1016/j.jfineco.2013.01.003
- Fama, E. F. and French, K. R. (2015), Journal of Financial Economics 116(1), 1-22,
  https://doi.org/10.1016/j.jfineco.2014.10.010
- Titman, S., Wei, K. C. J. and Xie, F. (2004), Journal of Financial and Quantitative Analysis 39(4), 677-700
  (working paper: https://www.nber.org/papers/w9951; sample Jul 1973 - Jun 1996)
- Ang, A., Hodrick, R. J., Xing, Y. and Zhang, X. (2006), Journal of Finance 61(1), 259-299,
  https://doi.org/10.1111/j.1540-6261.2006.00836.x
- Rosenberg, B., Reid, K. and Lanstein, R. (1985), Journal of Portfolio Management 11(3), 9-16; Haugen, R. A. and
  Heins, A. J. (1975), Journal of Financial and Quantitative Analysis 10(5), 775-784 (sensitivity splits).

## 12. Files and rerun

In `research/quant/round8/factors/`: `PLAN.md` (the plan and amendments), `frozen.json` (every fixed choice),
`fees.json`, `fetch.sh` (downloads), `common.py` (shared code), `checks.py` / `checks.json` (data checks),
`selftest.py` (synthetic tests), `score.py` / `results.json` (the single run), `report.py` / `TABLES.md` (all
tables), `extra.py` / `extra.json` (descriptive add-ons), this file.

```
S=/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8factors   # any empty folder
bash fetch.sh $S yahoo french stockanalysis         # ~1 request a second; Yahoo may rate-limit (it retries)
export R8FACTORS_RAW=$S
P="/home/user/ClaudeBot/.venv/bin/python -I"
$P checks.py && $P selftest.py && $P score.py && $P report.py && $P extra.py
```

A rerun on a later day downloads newer prices, but `end_date` in `frozen.json` keeps the cut at 2026-11-27 (French's
files will have more months, and Yahoo can revise dividend history, so small differences are possible).
