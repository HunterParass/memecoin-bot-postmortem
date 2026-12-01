# Closed-end fund events: results (Dec 1, 2026)

## The answer

1. **Buying a fund right after it announces a tender offer did not pay.** On 87 such trades in 2017-2026, each
   made **+1.5%** in about 10 weeks after costs. Just holding all closed-end funds over the same weeks made **+2.4%**.
   So each $2,000 trade ended about **$17 behind** simply holding the basket. Activist settlements did worse
   (**-1.9%** per trade against the basket, 24 trades).
2. **The news barely moves the price.** On a tender offer the gap to NAV shrinks from **-8.7% to -7.9%** the next
   day, and three months later it is back at -8.7%. Most tenders buy back only part of the shares, so the gap stays.
   Rights offerings do the opposite: the gap widens by about **4 points** within a month.
3. **Buying after an activist's first filing (13D) was a bit better, but luck-sized.** 116 trades: **+1.0%** per
   3 months over the basket (P = 0.15; the bar was 0.0125). One trade (the Korea Fund in 2026, +53%) made most of
   it: without the 5 best trades the edge is zero. **No rule passed.**
4. **These events explain little of round8/cef's winning rule** (the 10 widest discounts). Only 2% of its
   fund-months had a tender offer under way (3% of its gain); counting activist campaigns too, 6% of fund-months
   and 16% of its gain. Without them it still beat the basket by **+9.0% a year** (instead of +10.0%).
5. **Of about 521 listed closed-end funds alive at the end of 2016, 219 (42%) were gone by Nov 2026**, and 211 of
   those left by a merger, a conversion or a liquidation, all paid out at or near NAV (8 unclear). Exits like that
   pay discount buyers, so the missing funds most likely made round8/cef's rule look slightly **worse**, not better
   (a rough range: -0.3% to +1.5% a year). They cannot explain its 10-point lead.

**What it means for the owner.** "Buy the news" does not work for closed-end funds: by the time a tender offer or a
settlement is filed, the price has moved as far as it will, and holding on earns less than the basket. The earlier
"buy the 10 cheapest funds" result does not come from these events, and the funds missing from its list probably
did not flatter it. That makes round8/cef's lead a little more believable, but nothing new here is worth money or a
paper test.

**Next action for you: none.**

## How it was done

- **Plan first.** `PLAN.md` (question, data, event definitions, rules, costs, nulls, split, bar) was committed at
  00:58 UTC on Dec 1, before any price was opened. Changes are in its Amendments table.
- **Funds with prices.** The 322 listed CEFs of round8/cef, with their daily price, NAV and distributions
  re-downloaded the same way (Nasdaq NAV symbols and prices, Yahoo before Nov 28, 2016 and for distributions, US
  Treasury bills) and assembled with round8/cef's own `prepare.py`, unchanged. Its data checks came out identical to
  round8/cef's, and rule 3 rebuilt to the same numbers (+16.3% a year, +9.99% over the basket, P 0.0019).
- **Events, from SEC filings only** (SEC full-text search and data.sec.gov; SEC's document archive refuses an
  anonymous client, so no filing text was read, only which filings contain which words, with their dates):
  - *Tender offer (T)*: the fund's SC TO-I / SC TO-C filings, grouped when less than 60 days apart. A group is a
    tender for preferred shares (kept apart) when most of its documents name auction-rate or other preferred shares.
    Announced = first filing; completed = last filing (the final result).
  - *Settlement (S)*: the fund's 13D, proxy, 8-K or tender filings containing "standstill", grouped by year.
  - *Activist start (A)*: an activist's first 13D on the fund in 12 months (round8/cef's list and exclusions).
  - *Rights offering (R)*: Yahoo books a rights offering's price adjustment as a small "split" (e.g. 1027:1000);
    the announcement is the first filing that mentions a rights offering in the 120 days before.
  - Only filings whose subject is the fund itself count (some funds in the list are activists too).
- **The rules (k = 4, fixed in advance).** Buy at the close of the first trading day after the filing date (a filing
  made after the close carries that day's date). R1 tender offers: sell the day before the final tender filing
  (about the expiry date, which the offer states in advance), at most 63 trading days (~90 calendar days). R2
  settlements and R3 activist starts: hold 63 trading days. R4: all three pooled. One position per fund at a time.
  Same entry screens as round8/cef (price at least $2, recent NAV, at least $100,000 traded a day, 6 months listed).
  Costs 0.10-0.50% a side by trading volume plus 0.05% slippage, both ways.
- **Two nulls.** (1) The equal-weight basket of all eligible CEFs over the same days (no costs). (2) The same fund on
  every ordinary day of the same period (at least 60 trading days before and 126 after any of its events), same
  holding time and costs.
- **The split and the bar.** One setting was fitted on 2005-2016 events: a minimum discount at entry
  (none, -3% or -6%; chosen -3%) and frozen (01:35:57 UTC) before the 2017-2026 test events were scored once
  (01:36:17 UTC). To pass, a rule needed at least 20 test events, a positive mean over both nulls with P < 0.0125
  each (block bootstrap over months), and fewer than 1.25% of random same-fund ordinary-day draws as good
  (the uncentred check).
- **The census (dead funds).** Every company that filed an annual or half-year fund report (N-CSR/N-CSRS) in 2016 and
  a proxy statement (DEF 14A) in mid-2015 to mid-2017 (listed funds must hold yearly meetings), plus round8/cef's
  funds: 1,094 candidates. Each was classified from its SEC filing list (BDCs, open-end funds and interval funds left
  out; listed if it ever had an exchange listing or delisting filing). Gone = no current listing; the date = its
  delisting (or deregistration, or last report). How it ended came from full-text search of its filings in the 30
  months before to 6 after: conversion words first, then merger words, then liquidation words.

## Results

### Events found (322 listed funds, 2005 - Nov 2026)

| Type | events | per year | note |
|---|---|---|---|
| Tender offer for common shares | 204 (88 funds) | 2-30 | busiest 2024 (30), 2019 (18), 2020 (16) |
| Tender offer for preferred shares | 69 | 0-12 | 2015-2018 and 2023-24 waves (auction-rate preferreds) |
| Settlement / standstill | 40 | 0-7 | |
| Activist first 13D | 183 | 2-33 | 2023 (33) and 2024 (29): the Saba wave |
| Rights offering | 22 (13 with an announcement found) | 0-6 | Yahoo lists only some |
| Dead funds' way out (no prices) | 219 | 9-41 | see the census below |

Full table by year in TABLES.md section 1.

### The discount around the news (average of all events with data; day 0 = filing day)

| Type | 60 days before | day before | day after | 20 days after | 63 days after | 120 days after |
|---|---|---|---|---|---|---|
| Tender offer (182 with data) | -9.5% | -8.7% | -7.9% | -7.8% | -8.7% | -8.8% |
| Settlement (38) | -8.4% | -7.0% | -6.2% | -6.7% | -6.8% | -6.5% |
| Activist first 13D (170) | -12.8% | -12.1% | -11.7% | -11.4% | -10.7% | -9.8% |
| Rights offering, announcement (12) | -1.6% | -0.8% | -0.9% | -4.9% | -4.9% | -3.2% |
| Rights offering, ex-date (19) | -1.5% | -2.4% | -6.0% | -7.1% | -5.1% | -4.7% |
| Tender for preferred shares (67) | +1.1% | +2.4% | +2.5% | +1.6% | +1.7% | +2.3% |

Tender offers narrow the gap by under 1 point, and it fades within 3 months (69% of them were narrower 20 days
later, against the basket +0.9 points). Activist targets start much cheaper (-12%) and drift 2 points narrower over 6
months (+1.4 points more than the basket). Rights offerings widen it by about 4 points. The median paths look the
same (TABLES.md section 3).

### The rules (test: entries Jan 2017 - Nov 25, 2026, after costs, per trade)

| Rule | trades | days held | discount at entry | net | basket | vs basket | P | same fund, ordinary days | vs those | P | uncentred | pass? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| R1 tender offers | 87 | 48 | -8.9% | +1.54% | +2.37% | **-0.83%** | 0.85 | -0.43% | -0.40% | 0.68 | 0.74 | no |
| R2 settlements | 24 | 63 | -6.8% | +1.08% | +2.94% | **-1.86%** | 0.90 | -0.50% | -1.36% | 0.83 | 0.87 | no |
| R3 activist 13D | 116 | 62 | -13.7% | +5.16% | +4.20% | **+0.96%** | 0.15 | -0.45% | +1.40% | 0.064 | 0.009 | no |
| R4 all pooled | 206 | 56 | -11.5% | +3.51% | +3.34% | **+0.17%** | 0.39 | -0.42% | +0.57% | 0.17 | 0.11 | no |

The bar was P < 0.0125 on all three checks. R3 cleared only the uncentred one. Fit period (2005-2016, no filter):
tender offers -2.4% per trade against the basket (58), settlements -4.4% (9), activist 13D +0.1% (46). Win rates in
the test: 36% (R1), 38% (R2), 57% (R3).

**Checked after the score** (not part of the bar): R3's five best trades were KF (Mar 2026, +53% over the basket),
EMO (Sep 2022, +21%), TDF (Mar 2022, +17%), RGT (May 2020, +15%) and RMT (Jan 2026, +12%); without them its mean is
-0.05% per trade. KF's gain came from Korean shares (its NAV), not the discount: the same fund drove round8/cef's
2025-26 gains. By year, R1 was negative in 5 of 10 years.

### What the events explain of round8/cef's rule 3 (Jan 2017 - Nov 2026)

| Fund-months with an event under way | fund-months | share of the rule's gain over the basket | rule 3 without them (swapped for the next cheapest) |
|---|---|---|---|
| Tender offer or settlement | 21 of 1,190 (1.8%) | 2.9% | +9.83% a year over the basket (P 0.002) |
| Activist 13D campaign | 52 (4.4%) | 13.5% | +9.08% (P 0.006) |
| Any of these | 73 (6.1%) | 16.3% | +9.04% (P 0.006) |
| Rule 3 as published | 1,190 | 100% | +9.99% (P 0.002) |

Of rule 3's 78 funds, 12 had a tender offer under way while held or within 12 months after a pick, and 33 had any
event (tender, settlement or activist campaign). The tender offers it caught were CAF, HFRO, SWZ and TYG.

### The census: what happened to the funds missing from round8/cef's list

| | funds |
|---|---|
| Listed CEFs alive at the end of 2016 (from SEC filings; the industry count was about 530) | 521 |
| ... still listed on Nov 30, 2026 | 302 (284 in round8/cef's list, 18 not: e.g. CET, TWN, JOF, ASA, ETO, BCX) |
| ... gone 2017 - Nov 2026 | **219 (42%)** |
| ... ... merger words only (merged into another fund) | 84 |
| ... ... conversion words (open-end, ETF or interval fund) | 121, but 109 of them also matched merger words |
| ... ... liquidation words only | 6 |
| ... ... nothing matched (other or unknown) | 8 |

Gone by year: 2017 12, 2018 32, 2019 19, 2020 14, 2021 41, 2022 9, 2023 14, 2024 24, 2025 17, 2026 37 (BlackRock,
Nuveen, MFS and Eaton Vance municipal funds in 2026). The text search cannot reliably tell a merger from a
conversion: merger papers often discuss open-ending as an alternative, or carry an activist's proposal. So read it as
"about 205 merged or converted, 6 liquidated, 8 unclear". The first matching filing came a median of 364 days before
the end.

**Which way does the gap push?** Mergers, conversions and liquidations all pay NAV: cash or ETF shares at full NAV,
or a merger partner's shares at NAV (which then trade at that partner's discount, usually smaller). Anyone holding a
fund at a wide discount when such an exit is announced gains part or all of that discount. A rough sum, with its
assumptions:
- About 21 such exits a year, from a pool of roughly 400 funds; rule 3 holds 10.
- If a dying fund was as likely as any other to be among the 10 cheapest: about 0.5 exits a year inside rule 3. If
  three times as likely (activists pick wide discounts; in this data their targets sat at -12% against a -7%
  median): about 1.6 a year.
- Each exit closes, say, 5-15 points on a slot worth 10% of the portfolio (+0.5% to +1.5%), less the ~0.3% that slot
  would have earned anyway: +0.2% to +1.2% of the portfolio per exit.
- So rule 3 misses about +0.1% to +1.9% a year; the basket misses about +0.4% (21 exits x 1/400 x ~7 points).
- Net, against the basket: about **-0.3% to +1.5% a year**. What the dying funds did in their earlier years (some
  merged after poor results) is unknown and could push either way, but they merged into similar funds at NAV.
- Conclusion: small, more likely in the rule's favour, and far too small to create its 10-point lead.

## Against holding SPY and our other options (Jan 2017 - Nov 2026, $2,000)

| Option | Result | Note |
|---|---|---|
| R1 tender offers, 10 slots of $200 (idle money in T-bills) | $2,783 | the same windows in the CEF basket: $2,943 |
| R3 activist 13D, 10 slots | $3,959 | basket, same windows: $3,467 (luck-sized gap) |
| R4 all pooled, 10 slots | $4,105 | basket, same windows: $3,756 |
| round8/cef rule 3 (10 cheapest CEFs) | $8,966 | |
| SPY | $7,408 | |
| T-bills | $2,579 | |
| Staking SOL | about +5% a year on top of SOL's price (~$3,250 from the yield alone over 10 years) | SOL itself fell 96% at worst |
| The memecoin rule | about -5% a trade (-$100 per $2,000 trade) | |

Per $2,000 trade: a tender-offer trade made about +$31 while the basket made +$47; an activist-13D trade made about
+$103 while the basket made +$84. Both beat the memecoin rule easily, but neither beats just holding funds or SPY.
The slot accounts are small because most slots sat in T-bills between events.

## What it would take in practice ($700 - $2,000)

Nothing passed, so this is only for completeness. You would need a broker with US-listed shares and no commission,
a daily check of SEC filings (tender offers, 13Ds), and 8-12 trades a year per rule of $70-$200 each. A $1
commission on a $70 position costs 1.4% each way, more than any edge seen here. Funds pay monthly distributions,
taxed and often withheld at source outside the US.

## Honesty

- **Tried:** 4 rules fixed before any data (k = 4, P < 0.0125 each) and one fitted setting with 3 values (entry
  filter none / -3% / -6%), chosen on 2005-2016 events (-3%). Nothing else was chosen.
- **When:** plan 00:58 UTC; scripts and Amendment 1 01:06 (after a dry run on made-up prices); event list, fit and
  frozen filter 01:35:57; the one-time test score 01:36:17. The fit-period discount paths were looked at during the
  fit; the test-period paths, rule 3's breakdown and the census came after the score.
- **Changed later** (PLAN.md Amendments 1-3): only filings whose subject is the fund count (before any event list
  was read); two census fixes after the score (the death date of merged funds; counting only funds that existed in
  2016), both before the way-out queries were read. The census has no prices or returns. A machine restart at 02:17
  interrupted the census download; it was resumed without changes.
- **Seen before the plan:** round8/cef's full results (including which funds drove rule 3), and source probes only.

## Limits

- **Survivors only for prices.** No free source keeps prices for dead funds (Nasdaq: "Symbol not exists"; Yahoo:
  "may be delisted"). So the rule test covers only events of funds still listed today. The events that close the
  whole discount (liquidations, open-endings, conversions, mergers) mostly end a fund, so they could not be priced;
  for those the census gives counts, dates and the announced terms (exit at NAV) only.
- **Dates from SEC filings.** Some announcements came first by press release (the tender path drifts +0.8 points in
  the 60 days before the filing), so a real trader might act a little earlier. Acting on the filing day's close
  instead of the next day would add about 0.4 points to a tender trade, still short of the basket.
- **Tenders were sold in the market, not tendered.** Tendering would add a little for the accepted shares (sold at
  ~98% of NAV instead of ~92%), but most offers buy back only part of the shares, and some are pro-rated.
- **Text search, not reading.** Event types come from which words a filing contains. Settlements and rights
  offerings are fewer than in reality (Yahoo lists only some rights offerings); the census can't separate mergers
  from conversions well. The census starts from 2016 annual-report filers, so funds launched and closed within
  2017-2026 are not counted.
- Costs are modelled, taxes ignored; one market and one decade of test data.

## Sources

- SEC EDGAR full-text search (filing metadata only): https://efts.sec.gov/LATEST/search-index?forms=SC%20TO-I,SC%20TO-C&ciks=0000002230
  and https://efts.sec.gov/LATEST/search-index?q=%22standstill%22&forms=SC%2013D&ciks=... ; filing lists:
  https://data.sec.gov/submissions/CIK0000002230.json
- Nasdaq public API (keyless): https://api.nasdaq.com/api/quote/XADEX/historical?assetclass=mutualfunds (NAVs) and
  https://api.nasdaq.com/api/quote/ADX/historical?assetclass=stocks (prices, last 10 years)
- Yahoo chart API (prices before Nov 2016, distributions, splits):
  https://query1.finance.yahoo.com/v8/finance/chart/ADX?interval=1d&events=div,split
- US Treasury daily bill rates: https://home.treasury.gov/resource-center/data-chart-center/interest-rates/
- round8/cef (fund list, 13D list, the panel builder and rule 3): research/quant/round8/cef/
- Brauer (1984), "Open-ending closed-end funds", Journal of Financial Economics 13. Brickley & Schallheim (1985),
  "Lifting the lid on closed-end investment companies: a case of abnormal returns", Journal of Financial and
  Quantitative Analysis 20. Bradley, Brav, Goldstein & Jiang (2010), "Activist arbitrage: a study of open-ending
  attempts of closed-end funds", Journal of Financial Economics 95. ICI Fact Book (fund counts).
- BTC, SOL and staking figures: research/quant/round8/cef/RESULTS.md and research/quant/round8/pead/RESULTS.md.

## Files and rerun

In research/quant/round8/cefevents/: PLAN.md, RESULTS.md, TABLES.md; events.csv (every event of the 322 funds) and
events_summary.json; fit_results.json and frozen.json; results.json and test_trades.csv (every test trade);
paths_fit.json and paths_all.json; rule3.json; census.csv (629 CEFs with status, date and way out) and census.json;
panel_checks.json.

```
P="nice -n 10 /home/user/ClaudeBot/.venv/bin/python -I -B"; C=../cef; R=<scratch>/r8cefevents   # raw, not committed
$P $C/fetch_nasdaq.py $R nav; $P $C/fetch_nasdaq.py $R price; $P $C/fetch_tbill.py $R
bash $C/yahoo_loop.sh $R                  # needs $R/lists/yahoo_list.txt: the 322 tickers + SPY, AGG, MUB
$P fetch_events.py $R                     # SEC event filings of the 322 funds
$P panel.py $R                            # round8/cef's prepare.py -> $R/panel/panel.npz, panel_checks.json
$P events.py $R                           # events.csv
$P fit.py $R; $P paths.py $R fit          # fit period, frozen.json
$P test.py $R                             # the one-time score: results.json, test_trades.csv
$P paths.py $R all; $P rule3.py $R
$P fetch_census.py $R lists; $P fetch_census.py $R subs; $P fetch_census.py $R modes; $P census.py $R
$P report.py                              # TABLES.md
```
