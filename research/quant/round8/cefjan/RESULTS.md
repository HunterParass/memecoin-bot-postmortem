# Closed-end funds at the turn of the year: results (Dec 1, 2026)

## The answer

1. **No.** Buying the closed-end funds whose discount widened most into late December, and selling at the end of
   January, did not beat buying all closed-end funds for the same weeks. Over the 10 test year-ends (Dec 2016 -
   Jan 2026) it made **+3.4%** per six-week trade after costs. All funds together made **+3.6%**. On $2,000 that is
   **$68 against $73** a year.
2. **None of the 5 versions passed.** The best (the 10 widest discounts on Dec ~20) made **+4.5%** per trade, 0.85%
   more than all funds (**$17 a year on $2,000**). It was ahead in only 5 of 10 years, and one year (2021/22,
   pipeline funds) made all of that lead (P = 0.21; the bar was 0.01). The equity-only, muni-only and
   last-day-of-December versions were all within 0.3% of their baskets.
3. **The January half of the story is real, but it lifts all funds alike.** From Dec ~20 to Jan 31 the typical
   discount narrowed by about **1 point** (in 8 of 10 years; 2 points in 2003-2016). Fund prices beat their own
   holdings by **+1.4%** in those weeks. The December half was missing: from mid-November to Dec 20 the typical
   discount hardly moved.
4. **Little of round8/cef's winning rule comes from the turn of the year.** December and January gave **25%** of its
   lead over the basket in 2017-2026, where an even share would be 16%. Most of the extra was one month (January
   2022, +10.5%). Without that month the share is about even (17%).
5. **Data warning found on the way:** for 8 months in 2013-14, Nasdaq's "NAV" for about 70% of funds was just the
   market price. No test date here was affected, and neither were round8/cef's test years. Its 2013-14 fit months
   carry the fault.

**What it means for the owner.** The year-end trick adds nothing you could use. If you ever run the "10 cheapest
closed-end funds" rule (round8/cef), there is no need to time it around Christmas, and its lead is not a hidden
January effect. That lead stands as it was. Nothing here touches the memecoin bot.

**Next action for you: none.**

## How it was done

- **Plan first.** `PLAN.md` (question, data, definitions, costs, 5 rules, nulls, split, bar) was committed at 02:33
  UTC on Dec 1, before any download was opened. Changes and notes are in its Amendments table.
- **Funds and data.** These are round8/cef's 322 US-listed closed-end funds that have a Nasdaq NAV symbol (equity 106,
  taxable bond 93, muni 72, other 51). Everything was re-downloaded the same way:
  - daily NAVs from Nasdaq (2000 - Nov 2026);
  - prices from Nasdaq from Nov 28, 2016, and from Yahoo before that;
  - distributions and splits from Yahoo (one request per fund), counted the same way for the price and the NAV;
  - 13-week T-bill rates from the US Treasury.

  The daily panel was built with round8/cef's own `prepare.py`, unchanged. Its data checks came out identical to
  round8/cef's, and its rule 3 rebuilt to the same numbers (+16.3% a year, +9.99% over the basket, P 0.0019).
- **Dates.** Each year-end uses these dates:
  - reference: the last trading day on or before Nov 15;
  - entry: the December trading day nearest Dec 20 (or the last trading day of December for V5);
  - exit: the last trading day of January.

  Trades are at the closing price.
- **Signal, known at entry.** Discount = price / NAV - 1, using the day before entry (NAVs come out after the close).
  Widening = that discount minus the Nov 15 discount.
- **Eligible.** round8/cef's screens apply: price at least $2, 6 months of trading, at least $100,000 traded a day,
  and a NAV no older than 3 days.
- **Costs** are 0.10% to 0.50% each way by trading volume, plus 0.05% slippage (about 0.7% for the round trip).
- **The 5 rules (fixed before any data).**
  - V1: the 10 funds at a discount whose discount widened most.
  - V2: the 10 widest discounts.
  - V3: V1 among equity funds only.
  - V4: V1 among muni funds only.
  - V5: V1 with entry on the last trading day of December.
- **Benchmarks.**
  - The equal-weight basket of all eligible funds (V3: equity; V4: muni), with no costs (the buy-and-hold
    alternative, which is stricter).
  - The picks' own NAV return.
  - 2,000 random 10-fund picks from the same pool, with the same costs.
  - The same rules moved to every other month (placebo).
- **Split.** Nothing was fitted: the brief fixed all the dates. The 14 year-ends with January in 2003-2016 were
  scored and committed first (02:58:54 UTC) as in-sample evidence. The 10 test year-ends (Dec 2016 - Jan 2026) were
  then scored once (02:59:02).
- **The bar (each rule, 0.05 / 5 = 0.01).** A rule needed all of the following:
  - beat the basket with P < 0.01 (bootstrap over the 10 years);
  - beat its own NAV with P < 0.01;
  - also P < 0.01 on an exact sign-flip test of both gaps (stricter than the brief: a bootstrap over only 10
    numbers is too optimistic);
  - fewer than 1% of the random picks as good (the uncentred check).
- **How little data this is.** Ten year-ends are ten numbers. A true edge of 1.5% a year-end with the usual
  year-to-year spread would pass less than one time in five. Only a big edge seen almost every year could pass.

## Results

### The verdict (test year-ends Dec 2016 - Jan 2026; per six-week trade, after costs)

| Rule | net | basket | own NAV | vs basket | P | vs own NAV | P | random share | ahead of basket | pass? |
|---|---|---|---|---|---|---|---|---|---|---|
| V1 widening, all CEFs | +3.42% | +3.64% | +1.92% | **-0.22%** | 0.65 | +1.51% | 0.069 | 0.20 | 4 of 10 | no |
| V2 widest, all CEFs | +4.48% | +3.64% | +3.46% | **+0.85%** | 0.21 | +1.02% | 0.038 | 0.0015 | 5 of 10 | no |
| V3 widening, equity | +5.13% | +4.85% | +3.26% | **+0.28%** | 0.28 | +1.87% | 0.011 | 0.028 | 6 of 10 | no |
| V4 widening, muni | +2.02% | +1.85% | +0.96% | **+0.17%** | 0.22 | +1.06% | 0.083 | 0.0005 | 5 of 10 | no |
| V5 widening, last day of Dec | +2.82% | +2.52% | +1.24% | **+0.30%** | 0.33 | +1.58% | 0.029 | 0.0065 | 7 of 10 | no |

The P's shown are the bootstrap ones; the sign-flip P's (TABLES.md section 1) were similar or higher. No rule came
close on the basket: all five gaps over the basket were luck-sized. V2 beat the random picks only because the random
picks pay the same ~0.7% costs, while the basket pays none. Over the same weeks SPY made +2.9% a year-end and
T-bills +0.3%.

**Each year (gain over the basket):**

| Year-end | V1 | V2 | V3 | V4 | V5 | basket | SPY |
|---|---|---|---|---|---|---|---|
| 2016/17 | +1.1% | -0.9% | +1.5% | -0.6% | +1.1% | +4.5% | +0.5% |
| 2017/18 | -3.7% | +3.3% | +1.6% | -0.6% | -2.5% | +0.6% | +5.6% |
| 2018/19 | +3.2% | -0.5% | +2.7% | +0.6% | +4.6% | +12.0% | +9.8% |
| 2019/20 | -0.1% | -3.2% | -0.7% | -0.2% | -0.4% | +1.8% | +0.3% |
| 2020/21 | +1.3% | +0.5% | -0.1% | +0.8% | +1.4% | +2.1% | +0.6% |
| 2021/22 | -0.4% | +10.0% | +0.7% | +1.2% | +1.4% | -2.4% | -1.1% |
| 2022/23 | -4.0% | +0.5% | -2.8% | +0.2% | -3.5% | +8.2% | +6.8% |
| 2023/24 | -0.5% | +0.9% | +0.1% | -0.1% | +0.3% | +2.5% | +3.1% |
| 2024/25 | +1.3% | -0.0% | +0.8% | -0.7% | +0.6% | +3.5% | +1.8% |
| 2025/26 | -0.2% | -2.1% | -1.1% | +1.0% | +0.1% | +3.5% | +1.7% |

V2's lead came from one year: 2021/22, when pipeline funds bought about 20% below NAV (TYG +16%, NML +15%, EMO
+22%, SRV +14%) rallied while the basket fell 2.4%. Without that year, V2 trailed the basket by 0.2% a year-end.

### In-sample year-ends (January 2003 - January 2016; scored first, nothing chosen)

| Rule | vs basket | P | vs own NAV | P | random share |
|---|---|---|---|---|---|
| V1 widening, all CEFs | +0.84% | 0.077 | +3.80% | 0.001 | 0.001 |
| V2 widest, all CEFs | -0.75% | 0.91 | +2.75% | 0.025 | 0.52 |
| V3 widening, equity | +0.37% | 0.24 | +2.64% | 0.008 | 0.006 |
| V4 widening, muni | +0.25% | 0.25 | +2.78% | 0.006 | 0.0005 |
| V5 widening, last day of Dec | +0.41% | 0.31 | +2.85% | 0.004 | 0.003 |

Without the faulty year-end 2013/14 (after the score), V1 was +1.07% over the basket (P 0.036). So the widening
rule looked mildly promising before 2016 and then trailed the basket in 2017-2026 (-0.22%). The widest-discount rule
did the reverse. Neither is a stable effect.

### The discount from November to February

Median discount of the funds eligible at the Dec ~20 entry (full table by year: TABLES.md section 6):

| Average over | Nov 15 | day before entry | last Dec | last Jan | widening (Nov 15 to Dec ~19) | narrowing (to Jan 31) |
|---|---|---|---|---|---|---|
| 2003-2016, all funds (without 2013/14) | | | | | +0.05 points (wider in 7 of 13 years) | +2.2 points (narrower in 11 of 13) |
| 2003-2016, all funds (as scored) | -6.8% | -6.5% | -5.8% | -4.4% | +0.05 points (8 of 14) | +2.1 points (12 of 14) |
| 2017-2026, all funds | -7.1% | -7.5% | -7.1% | -6.4% | -0.13 points (6 of 10) | +1.0 point (8 of 10) |
| 2017-2026, equity / muni / bond | | | | | +0.1 / -0.2 / -0.3 | +0.9 / +0.6 / +1.2 |

- **January narrowing: yes.** The biggest years were 2008/09 (+9.5 points) and 2007/08 (+5.4) before 2017, and
  2018/19 (+3.8) and 2022/23 (+2.4) after: years that followed a sell-off.
- **December widening: not visible on average.** It shows up in some years (about 1-2 points in 2004, 2005, 2008, 2018,
  2021, 2022 and 2024) and not in others. The basket's price beat its NAV by +1.4% from Dec ~20 to Jan 31 in 2017-2026 (+2.6% before 2017),
  more than in any other month window. So there is a turn-of-year move, but it is market-wide.
- **Placebo months:** moving the widening rule to other months gives a gain over the basket between -0.8% and +1.8%;
  December ranks 7 of 12 in the test. For the widest-discount rule, December ranks 3 of 12 in the test and 12 of 12
  in 2003-2016. The rules' December is not special.

### How much of round8/cef's rule 3 came in December and January

Rule 3 was rebuilt with round8/cef's code on this panel (identical: +9.99% a year over the basket). Its monthly gains
over the basket were summed by calendar month (TABLES.md section 7):

| | Dec + Jan share of the gain over the basket | even share | average Dec/Jan month | average other month |
|---|---|---|---|---|
| Test (Jan 2017 - Nov 2026) | **25%** (+25 of +99 points) | 16% | +1.32% | +0.74% |
| Fit (2003 - 2016) | **20%** | 16% | +0.76% | +0.61% |

- In the test, January did well (+2.15% a month over the basket, 8 of 10 positive) but December did not (+0.41%).
  Before 2017 it was the reverse (December +2.35%, January -0.94%).
- One month, January 2022 (pipeline funds), gave +10.5 points. Without it, December and January give about 17%,
  an even share.
- The discount-closing part of rule 3 (its gain over its own NAV) leans more on these months: 40% of it in the test
  and 54% before 2017. That fits the market-wide January narrowing above, which every fund shares.
- The year-end picks overlap little with rule 3, except the widest-discount version. V2 shared 8 of its 10 funds
  with rule 3's end-of-December picks; V1 shared none.
- So the turn of the year explains a little, and not reliably, of rule 3's edge. Most of it came from other months
  (April 2020 alone gave +21 points).

## Against holding SPY and our other options ($2,000; Dec 20, 2016 - Jan 30, 2026)

| Option | Result |
|---|---|
| V2 (best version): in the trade 6 weeks a year, T-bills the rest | $3,747 |
| V1 (the tax-loss idea): same | $3,368 |
| All-CEF basket in the same weeks, T-bills the rest (no costs) | $3,452 |
| SPY in the same weeks only, T-bills the rest | $3,224 |
| SPY held all along | **$7,061** |
| round8/cef rule 3 (10 widest discounts every month; Jan 2017 - Nov 2026) | $8,966 |
| Staking SOL | about +5% a year on top of SOL's price (SOL itself fell 96% at worst) |
| The memecoin rule | about -5% a trade (-$100 per $2,000 trade) |

Per $2,000 trade: V2 made about +$90, V1 +$68, the basket +$73, SPY +$58 (the same weeks). Each beats the memecoin
rule easily. None is better than just holding the funds, and a once-a-year six-week trade leaves the money idle
the rest of the year.

## What it would take in practice ($700 - $2,000)

Nothing passed, so this is for completeness only.
- You would need a broker that sells US-listed shares with no or tiny commissions.
- Once a year, on about Dec 20, you would buy 10 funds of $70-$200 each and sell them on the last trading day of
  January: 20 trades a year.
- A $1 commission on a $70 position is 1.4% each way. That alone is more than any gap measured here.
- **Taxes, in general terms (no country assumed):**
  - Tax-loss selling exists because many tax systems let losses realised by the end of the tax year offset gains.
    Where the tax year does not end in December, the December pressure on local holders differs.
  - The trade itself makes short-term gains.
  - Buying in late December often means receiving the funds' year-end distributions within days. The total returns
    here count them, but they are usually taxable income. For holders outside the US, the US often withholds 15-30%
    of them at source.
  - Check your own rules.

## Honesty

- **Tried:** 5 rules, fixed in the plan before any data (k = 5, so P < 0.01 each). Nothing was fitted. Each rule was
  scored once on the test year-ends.
- **When (UTC, Dec 1):**
  - plan committed 02:33:58 (downloads started ~02:31, none opened);
  - data checks and in-sample scoring, committed with `frozen.json` at 02:58:54;
  - the one-time test score ran at 02:59:02 and was committed at 02:59:11.
- **After the score:** test-year discount paths, rule 3 by calendar month, and `checks.py`: the NAV data fault, the
  in-sample results without 2013/14, the basket against SPY, and rule 3's Januaries. These are reported as they came
  out and change no verdict.
- **Seen before the plan:** round8/cef's and round8/cefevents' full write-ups. Among them were the monthly median
  discount in three crash windows, including Dec 2008 -14% then Jan 2009 -6%, and Nov 2022 -7% then Dec 2022 -10%.
- **Departures from the brief:**
  - an extra, stricter sign-flip test in the bar;
  - "2003-2016 year-ends" read as the 14 year-ends with January in 2003-2016;
  - no date was fitted, because the brief fixed them all;
  - variants 3-5 apply to the widening signal, and a widening pick must be at a discount at entry;
  - V3 and V4 are judged against their own-type baskets (the all-CEF basket is in TABLES.md);
  - Yahoo was asked once per symbol for all 325 symbols, as in round8/cef (it holds all distributions and the
    pre-2016 prices). It answered "too many requests" a few times and the script backed off.

## Limits

- **Ten year-ends.** The test cannot see a small edge. A fail here means "no big, steady edge", not "no effect at all".
- **Survivorship.** The fund list is today's survivors. At the end of 2016, round8/cefevents' census counts 521
  listed CEFs alive. 284 of them are in this list, and 259 were eligible at the Dec 2016 entry. By Dec 2025 the gap
  had shrunk (312 eligible here; 339 census funds still alive, plus funds launched after 2016). The missing funds
  mostly merged or converted at NAV later. Their year-end behaviour is unknown, and the basket shares the same gap.
- **Data.**
  - The NAV fault of Oct 2013 - Jun 2014 (and Dec 6, 2021) is described above. Other one-day oddities may remain.
  - Pre-2017 prices come from Yahoo with its split adjustments undone. 8 funds have no history before Nov 28, 2016.
- **Model.** Trades are at closing prices with modelled costs. Real fills in late December, when spreads widen, may
  be worse. Taxes are ignored.

## Sources

- Nasdaq public API (keyless), NAVs and prices:
  https://api.nasdaq.com/api/quote/XADEX/historical?assetclass=mutualfunds and
  https://api.nasdaq.com/api/quote/ADX/historical?assetclass=stocks
- Yahoo chart API (pre-2016 prices, distributions, splits, SPY):
  https://query1.finance.yahoo.com/v8/finance/chart/ADX?interval=1d&events=div,split
- US Treasury daily bill rates:
  https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/2025/all?type=daily_treasury_bill_rates&field_tdr_date_value=2025&page&_format=csv
- Fund list, panel builder and rule 3: research/quant/round8/cef/. Census of dead funds:
  research/quant/round8/cefevents/census.csv.
- Literature:
  - Brauer & Chang (1990), "Return seasonality in stocks and their underlying assets: tax-loss selling versus
    information explanations", Review of Financial Studies 3.
  - Starks, Yong & Zheng (2006), "Tax-loss selling and the January effect: evidence from municipal bond closed-end
    funds", Journal of Finance 61.
  - Thompson (1978), Journal of Financial Economics 6.
  - Lee, Shleifer & Thaler (1991), Journal of Finance 46.
- SOL and staking figures: research/quant/round8/cef/RESULTS.md and research/quant/round8/pead/RESULTS.md.

## Files and rerun

In research/quant/round8/cefjan/:
- PLAN.md, RESULTS.md and TABLES.md (all tables);
- frozen.json and fit_results.json (in-sample year-ends);
- results.json (the test, with every year's picks and returns) and picks.csv;
- paths_fit.json and paths_all.json (discount paths), rule3.json, checks_after.json and panel_checks.json.

```
P="nice -n 10 /home/user/ClaudeBot/.venv/bin/python -I -B"; C=../cef; R=<scratch>/r8cefjan  # raw, not committed
$P $C/fetch_nasdaq.py $R nav; $P $C/fetch_nasdaq.py $R price; $P $C/fetch_tbill.py $R
$P $C/fetch_yahoo.py $R/yahoo @$R/lists/yahoo_list.txt    # the 322 tickers + SPY, AGG, MUB, one a line
$P panel.py $R                # round8/cef's prepare.py -> $R/panel/panel.npz, panel_checks.json
$P fit.py $R; $P paths.py $R fit          # in-sample year-ends, frozen.json
$P test.py $R                             # the one-time score: results.json, picks.csv
$P paths.py $R all; $P rule3.py $R; $P checks.py $R; $P report.py
```
