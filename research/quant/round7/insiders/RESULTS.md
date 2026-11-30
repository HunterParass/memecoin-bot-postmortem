# Copying company insiders' open-market purchases: does a follower beat SPY? (Nov 30, 2026)

## The answer

1. **No.** On the years the rules were not tuned on (filings Jan 2019 - Nov 2026), buying what company insiders
   bought, at the first open after their filing went public, **did not beat just holding SPY**. Selling after 1 month
   ended about even: between **2% a year behind and 4% a year ahead** of SPY's +16.4% before realistic trading costs,
   well within luck (P 0.19 to 0.40; the bar was 0.008). Holding 3 to 12 months was mostly **3% to 7% a year behind**
   (only the "opportunistic" insiders were 1% to 3% ahead, also within luck).
2. **Insiders do pick better than chance, just not better than the index.** In the month after a purchase, their
   stocks beat random stocks of the same size and sector by about **0.8% a trade** (clear: P < 0.001). But insiders
   mostly buy small companies, and small companies lagged the S&P 500 badly since 2019: random similar stocks made
   **+8.8% a year against SPY's +16.4%**. Beating that weak group by a bit still left the follower level with SPY.
3. **The public arrives late.** About **1.2% a trade** of the move happens between the insider's trade and the
   first open a follower can buy (usually 1 to 3 days later). Over all years, a copy timed on the insider's own trade
   date beat SPY clearly (+1.4 points a month); nobody outside the company can trade that way.
4. **The old years looked great, and it faded.** On 2004-2018, six versions (all 1-month holds) beat both SPY (by
   7% to 14% a year) and similar stocks, passing the strict bar. Most of that came from 2004-2011; after 2012 the gain
   over SPY was small and unreliable, and none of the six held on 2019-2026. A second check with all ~3,800
   companies listed today (Nasdaq's 10-year prices) agrees: nothing beat SPY.
5. **It is not practical on $2,000 anyway.** Copying every purchase means 100 to 160 new buys a month and owning
   80 to 160 small stocks at once, about $12 to $25 each. With realistic costs for small stocks (0.5% a side) the
   1-month versions fall **2% to 10% a year behind SPY**.

**What it means for the owner:** the "insiders know something" effect is real, but a person copying the public
filings gets the leftovers, in small stocks that as a group trailed the index. An S&P 500 index fund did as well or
better with one purchase and no daily work. Same verdict as round 5's politicians study.

**Next action for you: none.**

## How it was done

1. **The plan came first** (PLAN.md, commit 766cfc5, before any price was downloaded): the follower, the costs, the
   benchmark and null, 9 strategies x 4 holds (k = 36), the bar P < 0.05 / 36 = 0.00139, and the time split (fit on
   filings 2004-2018, score 2019 - Nov 2026 once). Four amendments followed, all written before any price was read
   (PLAN.md, Amendments): renames found through the company's SEC id; Yahoo fetched in two passes; then in a seeded
   random order with a 21:00 UTC cut-off, because Yahoo was refusing most requests; and a second, larger check of
   the scored years with Nasdaq's 10-year public price history.
2. **Filings.** The SEC's own Form 3/4/5 data sets refused a generic User-Agent (this project never sends a contact),
   so the Form 4 filings came from OpenInsider, which republishes them without a login: every purchase ("P") filing
   from Jul 2003 to Nov 27, 2026 (422,131 rows, one insider in one filing each) and every sale filing (1,031,057
   rows, used only to sort insiders into routine and opportunistic). OpenInsider's own performance columns were never
   parsed.
3. **Prices: two sets, both "companies listed today".**
   - **Main (Yahoo, 2003-2026, total returns with dividends):** Yahoo, the source the plan named, answered most
     requests from 16:04 UTC with "Too Many Requests" (its limit is shared with other studies on this machine). So the
     4,402 listed tickers were fetched in an order fixed by a random seed, and the set is what arrived by 21:00 UTC:
     **2,793 tickers (63%), a random sample** of those listed today.
   - **Check (Nasdaq, Nov 2016 - Nov 2026, price-only):** all 4,394 listed tickers Nasdaq served. Dividends are left
     out for the stocks, the null and SPY alike.
   Companies that were taken over, went bust or moved to the pink sheets are missing from both (see Limits).
4. **The follower** buys at the open of the first trading day that starts at least 30 minutes after the filing was
   accepted, equal dollars in each buy, holds 21, 63, 126 or 252 trading days, pays 0.10% a side (stress check: 0.50%
   on the two smallest size fifths), and does not buy the same company again within 30 days. Its real portfolio
   (everything it owns at buy-and-hold value; SPY on days with nothing open) is compared month by month with SPY and
   with a **null**: for each buy, 20 random stocks of the same sector and size fifth, bought and sold on the same days
   with the same costs. P values come from resampling months in 3-month blocks (10,000 times).
5. **Liquidity floor:** a stock is bought (or drawn by the null) only if it traded a median $1 million a day over the
   63 trading days before. This removed 47% of the company-days insiders bought (mostly tiny stocks).

The 9 strategies: **A** every purchase; **C** cluster (3+ different insiders of a company in 30 days); **E** the CEO or
CFO buys; **L** $100,000 or more; **O** "opportunistic" insiders (Cohen, Malloy & Pomorski: insiders who traded in each
of the last 3 years but never in the same calendar month all 3 years; from 2007, as the data start in mid-2003);
and four filters on top of A: **F1** small companies (the two smallest size fifths), **F2** after the stock lagged SPY
by 10+ points over 3 months, **F3** the purchase raised the insider's holding by 20%+, **F4** the insider's first
purchase of the company in a year.

## Data

| What | Count |
|---|---|
| Purchase filings (one insider, one Form 4), Jul 2003 - Nov 27, 2026 | 422,131 |
| ... after zero-price rows (8,737), date typos (1,602) and amended repeats (6,822) | 404,970 |
| Sale filings (only to classify insiders) | 1,031,057 |
| Filings whose ticker (or the company's latest ticker) is not listed today | 54% of purchase filings from 2004 |
| Main set: priced purchase filings / companies | 115,767 / 2,624 (2,559 tickers; 2,793 in the Yahoo sample) |
| ... share of all purchase filings priced, by year | 15-19% (2004-2010), 24-26% (2011-2015), 31-45% (2016-2018), 41-57% (2019-2026) |
| ... buy days (one company on one day), from 2004 | 78,557; 37,232 below the liquidity floor; **41,024 kept** |
| ... signals after the 30-day repeat rule (A) | 22,257 (fit 12,160, scored 10,097) |
| Check set: priced purchase filings / companies (2017-2026) | 87,501 / 3,858 (3,829 tickers); 35,015 buy days kept |
| Delay from the insider's (first) trade to the filing | median 2 days (quartiles 1 and 4); 88% within 2 business days; 2.7% over 30 days |
| Insider classes (main set, filings from 2004) | opportunistic 12,325; routine 17,287; not eligible 74,471; before 2007 10,503 |

Prices: Yahoo and Nasdaq agree on SPY and 8 of 10 random stocks over the 10 years both cover (closes within 0.5% on
99.96%+ of days, opens on 98%+, 10-year open-to-open returns within 0.1%; price_check.json). Two differ: NC (10-year
returns +38% on Yahoo against +4% on Nasdaq: one applies an adjustment the other does not; 92% of days agree) and
SMSI (95% of closes within 0.5%, the same 10-year return).

## The main table (main set, Yahoo)

"A month over SPY" is the follower portfolio's average monthly return minus SPY's, in percentage points, with its P
(the share of resamples at or below 0). "Over the null" is the same against random stocks of the same sector and size.
"A year over SPY" is the follower's yearly growth minus SPY's. Fit = filings 2004-2018; scored = filings Jan 2019 -
Nov 2026. A candidate needs both P below 0.00139 on the fit; it holds if both P are below 0.05 / 6 = 0.0083 on the
scored years.

| Strategy | Hold | Fit: signals | Fit: a year over SPY | Fit: a month over SPY, P | Fit: over the null, P | Candidate? | Scored: signals | Scored: a year over SPY | Scored: a month over SPY, P | Scored: over the null, P |
|---|---|---|---|---|---|---|---|---|---|---|
| A all purchases | 1m | 12160 | +7.3 | +0.63, 0.0010 | +0.55, 0.0000 | yes | 10097 | +1.3 | +0.28, 0.2879 | +0.73, 0.0000 |
| A all purchases | 3m | 12160 | +4.8 | +0.44, 0.0091 | +0.22, 0.0021 | no | 10097 | -3.1 | -0.08, 0.5875 | +0.27, 0.0083 |
| A all purchases | 6m | 12160 | +3.8 | +0.36, 0.0182 | +0.11, 0.0541 | no | 10097 | -3.4 | -0.12, 0.6361 | +0.20, 0.0136 |
| A all purchases | 12m | 12160 | +4.0 | +0.38, 0.0091 | +0.13, 0.0154 | no | 10097 | -3.8 | -0.15, 0.6684 | +0.10, 0.0899 |
| C cluster (3+) | 1m | 2061 | +8.1 | +0.75, 0.0133 | +0.84, 0.0008 | no | 1678 | +2.7 | +0.86, 0.2168 | +1.22, 0.0734 |
| C cluster (3+) | 3m | 2061 | +5.1 | +0.51, 0.0348 | +0.32, 0.0504 | no | 1678 | -4.7 | -0.14, 0.5948 | +0.28, 0.1229 |
| C cluster (3+) | 6m | 2061 | +5.2 | +0.51, 0.0248 | +0.36, 0.0141 | no | 1678 | -5.4 | -0.22, 0.6518 | +0.11, 0.2696 |
| C cluster (3+) | 12m | 2061 | +5.1 | +0.50, 0.0207 | +0.30, 0.0165 | no | 1678 | -4.1 | -0.13, 0.5916 | +0.16, 0.1519 |
| E CEO/CFO | 1m | 3072 | +12.4 | +1.04, 0.0002 | +1.09, 0.0000 | yes | 3175 | +2.5 | +0.39, 0.2479 | +0.90, 0.0014 |
| E CEO/CFO | 3m | 3072 | +6.9 | +0.64, 0.0059 | +0.37, 0.0077 | no | 3175 | -0.9 | +0.13, 0.4074 | +0.60, 0.0006 |
| E CEO/CFO | 6m | 3072 | +5.2 | +0.50, 0.0189 | +0.18, 0.0757 | no | 3175 | -2.4 | +0.01, 0.5293 | +0.33, 0.0218 |
| E CEO/CFO | 12m | 3072 | +6.4 | +0.58, 0.0056 | +0.29, 0.0072 | no | 3175 | -3.5 | -0.07, 0.5887 | +0.20, 0.0967 |
| L large ($100k+) | 1m | 5723 | +11.8 | +0.97, 0.0001 | +0.81, 0.0000 | yes | 5959 | +0.7 | +0.29, 0.3368 | +0.84, 0.0036 |
| L large ($100k+) | 3m | 5723 | +7.1 | +0.62, 0.0020 | +0.38, 0.0010 | no | 5959 | -3.6 | -0.09, 0.6085 | +0.32, 0.0205 |
| L large ($100k+) | 6m | 5723 | +5.5 | +0.50, 0.0043 | +0.19, 0.0172 | no | 5959 | -4.6 | -0.18, 0.7081 | +0.18, 0.0897 |
| L large ($100k+) | 12m | 5723 | +5.3 | +0.48, 0.0034 | +0.22, 0.0045 | no | 5959 | -3.7 | -0.12, 0.6503 | +0.14, 0.0989 |
| O opportunistic | 1m | 2052 | +2.5 | +0.32, 0.1687 | +0.35, 0.0837 | no | 1953 | +4.0 | +0.48, 0.2339 | +0.88, 0.0050 |
| O opportunistic | 3m | 2052 | +5.1 | +0.48, 0.0359 | +0.26, 0.0533 | no | 1953 | +2.6 | +0.34, 0.2800 | +0.62, 0.0005 |
| O opportunistic | 6m | 2052 | +4.2 | +0.40, 0.0369 | +0.16, 0.0817 | no | 1953 | +1.4 | +0.26, 0.3445 | +0.47, 0.0062 |
| O opportunistic | 12m | 2052 | +2.8 | +0.30, 0.0819 | +0.09, 0.1509 | no | 1953 | +1.0 | +0.22, 0.3840 | +0.34, 0.0347 |
| F1 small companies | 1m | 5508 | +13.5 | +1.08, 0.0000 | +0.99, 0.0000 | yes | 4999 | +1.8 | +0.37, 0.2277 | +0.83, 0.0005 |
| F1 small companies | 3m | 5508 | +7.6 | +0.67, 0.0034 | +0.45, 0.0002 | no | 4999 | -5.1 | -0.22, 0.6402 | +0.23, 0.0374 |
| F1 small companies | 6m | 5508 | +5.9 | +0.54, 0.0094 | +0.24, 0.0111 | no | 4999 | -5.6 | -0.26, 0.6936 | +0.19, 0.0598 |
| F1 small companies | 12m | 5508 | +5.8 | +0.52, 0.0065 | +0.26, 0.0014 | no | 4999 | -6.6 | -0.35, 0.7704 | +0.04, 0.2103 |
| F2 after a drop | 1m | 4234 | +12.2 | +1.10, 0.0007 | +1.00, 0.0002 | yes | 5141 | -2.3 | +0.18, 0.4001 | +0.62, 0.0581 |
| F2 after a drop | 3m | 4234 | +5.3 | +0.55, 0.0284 | +0.25, 0.0764 | no | 5141 | -8.9 | -0.43, 0.7920 | -0.05, 0.4810 |
| F2 after a drop | 6m | 4234 | +4.2 | +0.46, 0.0438 | +0.16, 0.1410 | no | 5141 | -7.4 | -0.36, 0.7996 | -0.09, 0.6239 |
| F2 after a drop | 12m | 4234 | +4.7 | +0.49, 0.0283 | +0.21, 0.0733 | no | 5141 | -5.9 | -0.25, 0.7289 | -0.07, 0.5575 |
| F3 big stake (+20%) | 1m | 5915 | +8.9 | +0.77, 0.0023 | +0.65, 0.0003 | no | 4055 | +0.2 | +0.28, 0.3037 | +0.78, 0.0146 |
| F3 big stake (+20%) | 3m | 5915 | +5.9 | +0.53, 0.0028 | +0.31, 0.0019 | no | 4055 | -3.6 | -0.10, 0.5977 | +0.24, 0.0456 |
| F3 big stake (+20%) | 6m | 5915 | +4.5 | +0.42, 0.0084 | +0.17, 0.0168 | no | 4055 | -4.2 | -0.16, 0.6616 | +0.15, 0.0889 |
| F3 big stake (+20%) | 12m | 5915 | +4.8 | +0.44, 0.0034 | +0.19, 0.0017 | no | 4055 | -4.3 | -0.17, 0.6782 | +0.12, 0.1211 |
| F4 first in a year | 1m | 7720 | +8.2 | +0.71, 0.0009 | +0.69, 0.0000 | yes | 6390 | +3.7 | +0.50, 0.1859 | +1.00, 0.0001 |
| F4 first in a year | 3m | 7720 | +5.0 | +0.46, 0.0051 | +0.24, 0.0017 | no | 6390 | -2.8 | -0.05, 0.5330 | +0.29, 0.0210 |
| F4 first in a year | 6m | 7720 | +4.2 | +0.40, 0.0097 | +0.15, 0.0143 | no | 6390 | -4.6 | -0.20, 0.6757 | +0.11, 0.0845 |
| F4 first in a year | 12m | 7720 | +3.9 | +0.37, 0.0093 | +0.11, 0.0239 | no | 6390 | -4.3 | -0.18, 0.6665 | +0.07, 0.1149 |

**Verdict by the plan: "candidates failed on the scored years".** Six versions, all 1-month holds, passed on 2004-2018.
On 2019-2026 every one of them still beat random similar stocks (P 0.0000 to 0.058), but none beat SPY reliably (P 0.19
to 0.40). Of the 72 P values (36 against SPY, 36 against the null), 60 were below 0.05 on the fitting years (34 and
26) and 18 on the scored years (0 against SPY, 18 against the null); chance alone gives about 4. The edge over
similar stocks is real and lasted; the edge over SPY did not.

## The check with all listed companies (Nasdaq, 2017 - Nov 2026, price-only)

Here "fit" is only 2017-2018 (Nasdaq keeps 10 years), too short to select anything; the scored years are the same
2019 - Nov 2026, with about 50% more companies than the main set. SPY's dividends are left out like everyone's (SPY
+14.1% a year price-only).

| Strategy | Hold | Fit: signals | Fit: a year over SPY | Fit: a month over SPY, P | Fit: over the null, P | Candidate? | Scored: signals | Scored: a year over SPY | Scored: a month over SPY, P | Scored: over the null, P |
|---|---|---|---|---|---|---|---|---|---|---|
| A all purchases | 1m | 3044 | -2.5 | -0.19, 0.6394 | +0.33, 0.0002 | no | 15551 | -0.8 | +0.12, 0.4062 | +0.68, 0.0000 |
| A all purchases | 3m | 3044 | -4.6 | -0.35, 0.7572 | +0.05, 0.2329 | no | 15551 | -4.3 | -0.17, 0.6619 | +0.22, 0.0092 |
| A all purchases | 6m | 3044 | -5.3 | -0.41, 0.7983 | -0.10, 0.8105 | no | 15551 | -3.9 | -0.15, 0.6581 | +0.18, 0.0237 |
| A all purchases | 12m | 3044 | -5.6 | -0.43, 0.8306 | -0.13, 0.9331 | no | 15551 | -4.2 | -0.18, 0.6971 | +0.09, 0.1118 |
| C cluster (3+) | 1m | 486 | -8.9 | -0.68, 0.8134 | -0.26, 0.6800 | no | 2568 | +0.1 | +0.35, 0.2589 | +1.03, 0.0053 |
| C cluster (3+) | 3m | 486 | -10.4 | -0.84, 0.9294 | -0.49, 0.9816 | no | 2568 | -6.6 | -0.29, 0.7002 | +0.11, 0.2135 |
| C cluster (3+) | 6m | 486 | -8.7 | -0.70, 0.8914 | -0.29, 0.8926 | no | 2568 | -6.6 | -0.32, 0.7296 | -0.01, 0.4337 |
| C cluster (3+) | 12m | 486 | -9.5 | -0.76, 0.9012 | -0.39, 0.9611 | no | 2568 | -5.4 | -0.23, 0.6807 | +0.01, 0.3672 |
| E CEO/CFO | 1m | 885 | -8.2 | -0.65, 0.8441 | -0.29, 0.6729 | no | 4951 | -1.6 | +0.13, 0.4134 | +0.72, 0.0029 |
| E CEO/CFO | 3m | 885 | -10.4 | -0.84, 0.9109 | -0.76, 0.9917 | no | 4951 | -3.3 | -0.04, 0.5422 | +0.34, 0.0122 |
| E CEO/CFO | 6m | 885 | -10.9 | -0.87, 0.9205 | -0.83, 0.9996 | no | 4951 | -3.7 | -0.08, 0.5993 | +0.24, 0.0703 |
| E CEO/CFO | 12m | 885 | -9.4 | -0.76, 0.8899 | -0.67, 0.9822 | no | 4951 | -4.7 | -0.16, 0.6709 | +0.10, 0.2399 |
| L large ($100k+) | 1m | 1729 | +4.2 | +0.35, 0.2319 | +0.84, 0.0015 | no | 9196 | -1.0 | +0.15, 0.4256 | +0.76, 0.0011 |
| L large ($100k+) | 3m | 1729 | +1.0 | +0.11, 0.4188 | +0.44, 0.0319 | no | 9196 | -4.2 | -0.14, 0.6467 | +0.24, 0.0510 |
| L large ($100k+) | 6m | 1729 | -0.8 | -0.03, 0.5919 | +0.28, 0.2322 | no | 9196 | -4.5 | -0.18, 0.7067 | +0.18, 0.0703 |
| L large ($100k+) | 12m | 1729 | -1.8 | -0.12, 0.6863 | +0.20, 0.4367 | no | 9196 | -4.0 | -0.14, 0.6757 | +0.12, 0.1287 |
| O opportunistic | 1m | 535 | +1.0 | +0.11, 0.5250 | +0.40, 0.2955 | no | 2925 | -2.3 | +0.02, 0.5186 | +0.57, 0.0071 |
| O opportunistic | 3m | 535 | -4.1 | -0.30, 0.8114 | -0.21, 0.8363 | no | 2925 | +0.6 | +0.21, 0.3707 | +0.58, 0.0001 |
| O opportunistic | 6m | 535 | -4.9 | -0.36, 0.8467 | -0.40, 0.9977 | no | 2925 | +1.7 | +0.28, 0.3086 | +0.57, 0.0004 |
| O opportunistic | 12m | 535 | -4.8 | -0.35, 0.8331 | -0.28, 0.9396 | no | 2925 | +1.2 | +0.24, 0.3533 | +0.41, 0.0035 |
| F1 small companies | 1m | 1411 | -5.3 | -0.40, 0.7623 | +0.39, 0.0767 | no | 7660 | -0.5 | +0.18, 0.3465 | +0.88, 0.0001 |
| F1 small companies | 3m | 1411 | -4.9 | -0.38, 0.7367 | +0.10, 0.2914 | no | 7660 | -6.6 | -0.34, 0.7368 | +0.23, 0.0156 |
| F1 small companies | 6m | 1411 | -6.3 | -0.48, 0.7767 | -0.10, 0.8881 | no | 7660 | -5.5 | -0.26, 0.6918 | +0.20, 0.0389 |
| F1 small companies | 12m | 1411 | -6.4 | -0.50, 0.7896 | -0.13, 0.9242 | no | 7660 | -6.2 | -0.32, 0.7484 | +0.07, 0.1783 |
| F2 after a drop | 1m | 1190 | +2.0 | +0.23, 0.3293 | +0.63, 0.0134 | no | 8033 | -4.2 | -0.01, 0.5182 | +0.62, 0.0250 |
| F2 after a drop | 3m | 1190 | -4.9 | -0.35, 0.7298 | -0.01, 0.5307 | no | 8033 | -8.9 | -0.44, 0.8028 | -0.04, 0.5316 |
| F2 after a drop | 6m | 1190 | -5.8 | -0.43, 0.7584 | -0.23, 0.8585 | no | 8033 | -6.9 | -0.32, 0.7713 | -0.04, 0.5585 |
| F2 after a drop | 12m | 1190 | -5.4 | -0.41, 0.7728 | -0.24, 0.9133 | no | 8033 | -6.0 | -0.26, 0.7328 | -0.02, 0.5365 |
| F3 big stake (+20%) | 1m | 1294 | -3.8 | -0.29, 0.5913 | +0.32, 0.0037 | no | 6262 | -1.2 | +0.14, 0.3702 | +0.77, 0.0011 |
| F3 big stake (+20%) | 3m | 1294 | -3.8 | -0.28, 0.5932 | +0.24, 0.0341 | no | 6262 | -5.6 | -0.25, 0.7063 | +0.19, 0.0654 |
| F3 big stake (+20%) | 6m | 1294 | -5.2 | -0.40, 0.7026 | +0.07, 0.1158 | no | 6262 | -5.2 | -0.23, 0.7052 | +0.08, 0.1984 |
| F3 big stake (+20%) | 12m | 1294 | -5.8 | -0.45, 0.7729 | -0.13, 0.7544 | no | 6262 | -4.3 | -0.17, 0.6602 | +0.08, 0.2099 |
| F4 first in a year | 1m | 1922 | -1.3 | -0.08, 0.3709 | +0.51, 0.0021 | no | 9844 | +3.8 | +0.49, 0.1752 | +1.08, 0.0000 |
| F4 first in a year | 3m | 1922 | -4.4 | -0.32, 0.5953 | +0.21, 0.0444 | no | 9844 | -3.5 | -0.10, 0.5790 | +0.29, 0.0100 |
| F4 first in a year | 6m | 1922 | -5.8 | -0.44, 0.7198 | -0.15, 0.4765 | no | 9844 | -4.4 | -0.19, 0.6713 | +0.11, 0.0787 |
| F4 first in a year | 12m | 1922 | -6.3 | -0.49, 0.7790 | -0.20, 0.7062 | no | 9844 | -4.1 | -0.17, 0.6637 | +0.07, 0.1047 |

No variant beats SPY here either (best P 0.18; the strict bar for this many tests is 0.00139, and even 0.05 is not
reached). Against random similar stocks the 1-month versions again win clearly (A: +0.68 points a month, P 0.0000).

## What a follower would have lived through: the scored years (filings Jan 2019 - Nov 2026, main set)

"Worst stretch vs SPY" is the largest fall of the follower's wealth relative to SPY's, with its peak and trough.
"$2,000 became" starts on the first day the follower owned something (Jan 2019).

| Strategy | Hold | Months | Follower a year | SPY a year | Random similar stocks a year | Difference vs SPY | Months beat SPY | Worst stretch vs SPY | $2,000 became (SPY) | Small caps at 0.50% a side: a year over SPY |
|---|---|---|---|---|---|---|---|---|---|---|
| A all purchases | 1m | 95 (2019-01 to 2026-11) | +17.6 | +16.4 | +8.8 | +1.3 | 48% | -32% (2019-02-20 to 2020-03-18) | $7,204 ($6,608) | -4.7 |
| A all purchases | 3m | 95 (2019-01 to 2026-11) | +13.2 | +16.4 | +10.3 | -3.1 | 44% | -38% (2021-03-12 to 2025-04-14) | $5,325 ($6,608) | -5.0 |
| A all purchases | 6m | 95 (2019-01 to 2026-11) | +12.9 | +16.4 | +10.7 | -3.4 | 44% | -39% (2021-03-12 to 2026-10-13) | $5,212 ($6,608) | -4.4 |
| A all purchases | 12m | 95 (2019-01 to 2026-11) | +12.6 | +16.4 | +11.7 | -3.8 | 45% | -38% (2021-03-12 to 2026-10-13) | $5,101 ($6,608) | -4.3 |
| C cluster (3+) | 1m | 95 (2019-01 to 2026-11) | +19.1 | +16.4 | +10.0 | +2.7 | 49% | -44% (2019-02-20 to 2020-03-18) | $7,915 ($6,608) | -4.7 |
| C cluster (3+) | 3m | 95 (2019-01 to 2026-11) | +11.6 | +16.4 | +9.1 | -4.7 | 45% | -41% (2019-02-20 to 2020-03-18) | $4,763 ($6,608) | -7.0 |
| C cluster (3+) | 6m | 95 (2019-01 to 2026-11) | +10.9 | +16.4 | +10.6 | -5.4 | 43% | -43% (2019-02-20 to 2020-03-18) | $4,527 ($6,608) | -6.6 |
| C cluster (3+) | 12m | 95 (2019-01 to 2026-11) | +12.2 | +16.4 | +11.2 | -4.1 | 46% | -41% (2019-02-20 to 2020-03-18) | $4,970 ($6,608) | -4.8 |
| E CEO/CFO | 1m | 95 (2019-01 to 2026-11) | +18.9 | +16.4 | +7.9 | +2.5 | 52% | -39% (2021-02-12 to 2022-05-11) | $7,812 ($6,625) | -4.3 |
| E CEO/CFO | 3m | 95 (2019-01 to 2026-11) | +15.5 | +16.4 | +8.5 | -0.9 | 48% | -34% (2021-02-12 to 2025-04-14) | $6,238 ($6,625) | -3.0 |
| E CEO/CFO | 6m | 95 (2019-01 to 2026-11) | +14.0 | +16.4 | +10.5 | -2.4 | 44% | -43% (2021-03-19 to 2026-10-13) | $5,611 ($6,625) | -3.5 |
| E CEO/CFO | 12m | 95 (2019-01 to 2026-11) | +12.9 | +16.4 | +11.3 | -3.5 | 46% | -46% (2021-03-12 to 2025-04-14) | $5,205 ($6,625) | -4.1 |
| L large ($100k+) | 1m | 95 (2019-01 to 2026-11) | +17.1 | +16.4 | +7.3 | +0.7 | 46% | -33% (2019-02-05 to 2020-03-18) | $6,941 ($6,608) | -4.4 |
| L large ($100k+) | 3m | 95 (2019-01 to 2026-11) | +12.7 | +16.4 | +9.4 | -3.6 | 47% | -36% (2021-03-12 to 2025-04-14) | $5,140 ($6,608) | -5.2 |
| L large ($100k+) | 6m | 95 (2019-01 to 2026-11) | +11.8 | +16.4 | +10.2 | -4.6 | 45% | -39% (2021-03-12 to 2026-10-07) | $4,820 ($6,608) | -5.4 |
| L large ($100k+) | 12m | 95 (2019-01 to 2026-11) | +12.7 | +16.4 | +11.6 | -3.7 | 48% | -38% (2021-03-12 to 2025-04-11) | $5,129 ($6,608) | -4.1 |
| O opportunistic | 1m | 95 (2019-01 to 2026-11) | +20.3 | +16.4 | +9.0 | +4.0 | 53% | -36% (2020-01-27 to 2020-03-18) | $8,610 ($6,608) | -2.2 |
| O opportunistic | 3m | 95 (2019-01 to 2026-11) | +18.9 | +16.4 | +11.0 | +2.6 | 48% | -34% (2019-02-27 to 2020-03-18) | $7,844 ($6,608) | +0.6 |
| O opportunistic | 6m | 95 (2019-01 to 2026-11) | +17.8 | +16.4 | +12.0 | +1.4 | 49% | -37% (2021-03-12 to 2025-04-14) | $7,254 ($6,608) | +0.3 |
| O opportunistic | 12m | 95 (2019-01 to 2026-11) | +17.3 | +16.4 | +13.3 | +1.0 | 49% | -37% (2021-03-12 to 2024-07-05) | $7,059 ($6,608) | +0.4 |
| F1 small companies | 1m | 95 (2019-01 to 2026-11) | +18.1 | +16.4 | +8.3 | +1.8 | 46% | -36% (2021-03-19 to 2022-05-12) | $7,438 ($6,608) | -10.0 |
| F1 small companies | 3m | 95 (2019-01 to 2026-11) | +11.2 | +16.4 | +8.7 | -5.1 | 44% | -46% (2021-03-12 to 2025-04-11) | $4,627 ($6,608) | -8.9 |
| F1 small companies | 6m | 95 (2019-01 to 2026-11) | +10.8 | +16.4 | +8.7 | -5.6 | 41% | -46% (2021-03-19 to 2025-04-11) | $4,476 ($6,608) | -7.6 |
| F1 small companies | 12m | 95 (2019-01 to 2026-11) | +9.7 | +16.4 | +9.6 | -6.6 | 41% | -43% (2021-03-12 to 2026-11-20) | $4,160 ($6,608) | -7.8 |
| F2 after a drop | 1m | 95 (2019-01 to 2026-11) | +14.1 | +16.4 | +8.5 | -2.3 | 45% | -45% (2021-01-27 to 2022-05-11) | $5,653 ($6,608) | -8.2 |
| F2 after a drop | 3m | 95 (2019-01 to 2026-11) | +7.5 | +16.4 | +9.5 | -8.9 | 43% | -56% (2021-02-09 to 2026-11-23) | $3,538 ($6,608) | -10.7 |
| F2 after a drop | 6m | 95 (2019-01 to 2026-11) | +9.0 | +16.4 | +11.0 | -7.4 | 43% | -51% (2021-03-19 to 2026-10-13) | $3,933 ($6,608) | -8.4 |
| F2 after a drop | 12m | 95 (2019-01 to 2026-11) | +10.5 | +16.4 | +12.4 | -5.9 | 44% | -47% (2021-03-12 to 2025-04-14) | $4,392 ($6,608) | -6.5 |
| F3 big stake (+20%) | 1m | 95 (2019-01 to 2026-11) | +16.6 | +16.4 | +8.3 | +0.2 | 48% | -34% (2021-06-08 to 2022-05-11) | $6,696 ($6,608) | -5.8 |
| F3 big stake (+20%) | 3m | 95 (2019-01 to 2026-11) | +12.7 | +16.4 | +10.3 | -3.6 | 44% | -42% (2021-02-19 to 2026-10-19) | $5,147 ($6,608) | -5.5 |
| F3 big stake (+20%) | 6m | 95 (2019-01 to 2026-11) | +12.1 | +16.4 | +10.9 | -4.2 | 44% | -43% (2021-03-17 to 2026-10-13) | $4,938 ($6,608) | -5.2 |
| F3 big stake (+20%) | 12m | 95 (2019-01 to 2026-11) | +12.1 | +16.4 | +11.2 | -4.3 | 43% | -40% (2021-03-12 to 2026-10-13) | $4,915 ($6,608) | -4.8 |
| F4 first in a year | 1m | 95 (2019-01 to 2026-11) | +20.1 | +16.4 | +8.2 | +3.7 | 47% | -33% (2021-03-19 to 2022-05-11) | $8,460 ($6,608) | -2.1 |
| F4 first in a year | 3m | 95 (2019-01 to 2026-11) | +13.5 | +16.4 | +10.4 | -2.8 | 44% | -40% (2021-03-12 to 2023-11-10) | $5,443 ($6,608) | -4.6 |
| F4 first in a year | 6m | 95 (2019-01 to 2026-11) | +11.8 | +16.4 | +10.8 | -4.6 | 45% | -42% (2021-03-12 to 2026-10-13) | $4,815 ($6,608) | -5.5 |
| F4 first in a year | 12m | 95 (2019-01 to 2026-11) | +12.1 | +16.4 | +11.6 | -4.3 | 43% | -40% (2021-03-12 to 2025-04-11) | $4,920 ($6,608) | -4.8 |

## Trade date vs filing: how much is gone before the public can buy? (main set, all years)

Per trade, net % over SPY (90% interval). "Insider-timed" buys at the open after the insider's (first) trade date
instead of after the filing. "Gone before the public could buy" is the stock against SPY between those two opens.

| Strategy | Hold | Trades | Insider-timed: per trade over SPY | Gone before the public could buy | Follower: per trade over SPY | Insider-timed portfolio: a month over SPY, P |
|---|---|---|---|---|---|---|
| A all purchases | 1m | 22016 | +1.62 (+1.14 to +2.13) | +1.17 (+1.04 to +1.31) | +0.69 (+0.21 to +1.20) | +1.38, 0.0000 |
| A all purchases | 3m | 21843 | +2.31 (+1.31 to +3.51) | +1.18 (+1.03 to +1.31) | +1.24 (+0.31 to +2.35) | +0.92, 0.0006 |
| A all purchases | 6m | 21449 | +2.81 (+1.13 to +4.59) | +1.15 (+1.02 to +1.30) | +1.71 (+0.06 to +3.42) | +0.66, 0.0026 |
| A all purchases | 12m | 20631 | +4.69 (+1.30 to +8.57) | +1.13 (+0.99 to +1.27) | +3.63 (+0.33 to +7.42) | +0.55, 0.0078 |
| C cluster (3+) | 1m | 3692 | +2.44 (+1.57 to +3.42) | +1.01 (+0.82 to +1.22) | +1.31 (+0.45 to +2.26) | +1.90, 0.0000 |
| C cluster (3+) | 3m | 3663 | +3.87 (+2.22 to +5.86) | +1.02 (+0.82 to +1.23) | +2.73 (+1.02 to +4.79) | +0.70, 0.0049 |
| C cluster (3+) | 6m | 3608 | +4.40 (+1.57 to +7.37) | +0.99 (+0.80 to +1.20) | +3.39 (+0.44 to +6.54) | +0.47, 0.0339 |
| C cluster (3+) | 12m | 3473 | +9.06 (+1.89 to +16.78) | +0.94 (+0.74 to +1.14) | +8.72 (+1.14 to +16.91) | +0.40, 0.0486 |
| E CEO/CFO | 1m | 6151 | +2.28 (+1.59 to +3.02) | +1.11 (+0.94 to +1.28) | +1.12 (+0.47 to +1.83) | +1.84, 0.0000 |
| E CEO/CFO | 3m | 6090 | +3.30 (+2.00 to +5.07) | +1.12 (+0.93 to +1.28) | +2.12 (+0.82 to +3.89) | +0.77, 0.0008 |
| E CEO/CFO | 6m | 5960 | +4.01 (+1.46 to +6.72) | +1.08 (+0.92 to +1.25) | +2.86 (+0.27 to +5.66) | +0.48, 0.0244 |
| E CEO/CFO | 12m | 5706 | +7.36 (+1.76 to +13.62) | +1.06 (+0.89 to +1.23) | +6.49 (+0.76 to +13.11) | +0.40, 0.0379 |
| L large ($100k+) | 1m | 11540 | +2.15 (+1.54 to +2.77) | +1.60 (+1.42 to +1.78) | +0.74 (+0.14 to +1.38) | +1.96, 0.0000 |
| L large ($100k+) | 3m | 11448 | +3.09 (+2.02 to +4.37) | +1.61 (+1.41 to +1.78) | +1.48 (+0.49 to +2.67) | +1.26, 0.0000 |
| L large ($100k+) | 6m | 11209 | +3.33 (+1.52 to +5.21) | +1.58 (+1.40 to +1.77) | +1.63 (-0.15 to +3.43) | +0.98, 0.0004 |
| L large ($100k+) | 12m | 10697 | +5.73 (+1.87 to +10.12) | +1.55 (+1.36 to +1.73) | +4.22 (+0.37 to +8.67) | +0.87, 0.0023 |
| O opportunistic | 1m | 3952 | +1.91 (+1.24 to +2.63) | +1.15 (+0.93 to +1.37) | +0.82 (+0.20 to +1.51) | +1.40, 0.0000 |
| O opportunistic | 3m | 3924 | +3.33 (+1.86 to +5.04) | +1.16 (+0.93 to +1.38) | +2.33 (+0.90 to +3.98) | +0.64, 0.0028 |
| O opportunistic | 6m | 3858 | +4.30 (+1.86 to +6.83) | +1.11 (+0.89 to +1.34) | +3.21 (+0.79 to +5.65) | +0.47, 0.0167 |
| O opportunistic | 12m | 3708 | +6.90 (+1.80 to +12.57) | +1.08 (+0.86 to +1.30) | +6.11 (+1.06 to +11.83) | +0.27, 0.1025 |
| F1 small companies | 1m | 10377 | +2.41 (+1.82 to +3.08) | +1.53 (+1.33 to +1.71) | +1.13 (+0.57 to +1.77) | +1.95, 0.0000 |
| F1 small companies | 3m | 10283 | +3.08 (+1.83 to +4.60) | +1.54 (+1.32 to +1.71) | +1.59 (+0.44 to +3.03) | +1.29, 0.0001 |
| F1 small companies | 6m | 10074 | +3.58 (+1.48 to +5.73) | +1.50 (+1.31 to +1.69) | +2.08 (+0.08 to +4.20) | +1.24, 0.0023 |
| F1 small companies | 12m | 9689 | +5.10 (+1.15 to +9.56) | +1.48 (+1.27 to +1.65) | +3.65 (-0.17 to +8.04) | +1.10, 0.0062 |
| F2 after a drop | 1m | 9222 | +2.03 (+1.25 to +2.87) | +0.75 (+0.57 to +0.92) | +1.15 (+0.41 to +2.00) | +1.66, 0.0000 |
| F2 after a drop | 3m | 9134 | +2.90 (+1.21 to +4.92) | +0.76 (+0.56 to +0.92) | +1.91 (+0.30 to +3.87) | +0.98, 0.0198 |
| F2 after a drop | 6m | 8944 | +3.25 (+0.34 to +6.19) | +0.75 (+0.55 to +0.92) | +2.37 (-0.46 to +5.37) | +1.06, 0.0189 |
| F2 after a drop | 12m | 8538 | +7.43 (+1.11 to +14.49) | +0.71 (+0.51 to +0.88) | +6.81 (+0.38 to +14.14) | +1.10, 0.0141 |
| F3 big stake (+20%) | 1m | 9872 | +2.06 (+1.51 to +2.68) | +1.11 (+0.94 to +1.27) | +1.00 (+0.43 to +1.64) | +1.54, 0.0000 |
| F3 big stake (+20%) | 3m | 9816 | +3.19 (+1.80 to +4.84) | +1.11 (+0.94 to +1.26) | +1.97 (+0.65 to +3.56) | +0.72, 0.0005 |
| F3 big stake (+20%) | 6m | 9664 | +4.07 (+1.69 to +6.64) | +1.10 (+0.93 to +1.27) | +2.84 (+0.55 to +5.30) | +0.47, 0.0080 |
| F3 big stake (+20%) | 12m | 9344 | +7.17 (+2.32 to +12.60) | +1.06 (+0.89 to +1.22) | +6.13 (+1.38 to +11.53) | +0.36, 0.0261 |
| F4 first in a year | 1m | 13965 | +1.87 (+1.35 to +2.43) | +1.31 (+1.13 to +1.48) | +0.85 (+0.33 to +1.42) | +1.62, 0.0000 |
| F4 first in a year | 3m | 13865 | +2.73 (+1.69 to +3.98) | +1.32 (+1.13 to +1.49) | +1.49 (+0.51 to +2.64) | +0.95, 0.0001 |
| F4 first in a year | 6m | 13633 | +3.19 (+1.39 to +5.10) | +1.29 (+1.11 to +1.47) | +1.92 (+0.17 to +3.76) | +0.67, 0.0014 |
| F4 first in a year | 12m | 13122 | +5.42 (+1.37 to +10.09) | +1.25 (+1.07 to +1.43) | +4.35 (+0.36 to +9.00) | +0.54, 0.0066 |

A check added after reading these numbers (checks_after.json): when the two buys are 1 trading day apart the stock
had already gained a median 0.6% (mean 1.0%) over SPY; 2-3 days apart, a median 0.8% (mean 1.4%). The Nasdaq set
gives the same picture (+1.4% a trade on average). So most of the price reaction to the filing happens overnight,
before the first open a follower can use. This matches the studies: the market prices the filing within a day or two.

## After publication (no bar): a month over SPY, P / over the null, P

Lakonishok & Lee (2001) and Jeng, Metrick & Zeckhauser (2003) were published before this data starts, so every year
here is "after" them. Cohen, Malloy & Pomorski appeared in 2012.

| Strategy | Hold | 2004-2011 | 2012-2018 | 2019-2026 |
|---|---|---|---|---|
| A all purchases | 1m | +0.94, 0.0005 / +0.60, 0.0001 (n 6325) | +0.29, 0.1607 / +0.49, 0.0006 (n 5835) | +0.28, 0.2879 / +0.73, 0.0000 (n 10097) |
| A all purchases | 3m | +0.69, 0.0066 / +0.27, 0.0128 (n 6325) | +0.18, 0.2430 / +0.18, 0.0463 (n 5835) | -0.08, 0.5875 / +0.27, 0.0083 (n 10097) |
| A all purchases | 6m | +0.60, 0.0103 / +0.16, 0.0656 (n 6325) | +0.13, 0.3083 / +0.07, 0.2706 (n 5835) | -0.12, 0.6361 / +0.20, 0.0136 (n 10097) |
| A all purchases | 12m | +0.60, 0.0040 / +0.17, 0.0222 (n 6325) | +0.15, 0.2731 / +0.10, 0.1378 (n 5835) | -0.15, 0.6684 / +0.10, 0.0899 (n 10097) |
| C cluster (3+) | 1m | +1.42, 0.0005 / +1.39, 0.0000 (n 1134) | -0.00, 0.5154 / +0.21, 0.3095 (n 927) | +0.86, 0.2168 / +1.22, 0.0734 (n 1678) |
| C cluster (3+) | 3m | +0.94, 0.0125 / +0.59, 0.0247 (n 1134) | -0.01, 0.5172 / -0.00, 0.5343 (n 927) | -0.14, 0.5948 / +0.28, 0.1229 (n 1678) |
| C cluster (3+) | 6m | +0.81, 0.0155 / +0.49, 0.0253 (n 1134) | +0.14, 0.3475 / +0.19, 0.1890 (n 927) | -0.22, 0.6518 / +0.11, 0.2696 (n 1678) |
| C cluster (3+) | 12m | +0.77, 0.0157 / +0.39, 0.0380 (n 1134) | +0.14, 0.3343 / +0.20, 0.1563 (n 927) | -0.13, 0.5916 / +0.16, 0.1519 (n 1678) |
| E CEO/CFO | 1m | +1.86, 0.0000 / +1.58, 0.0000 (n 1561) | +0.16, 0.4197 / +0.58, 0.0549 (n 1511) | +0.39, 0.2479 / +0.90, 0.0014 (n 3175) |
| E CEO/CFO | 3m | +1.03, 0.0041 / +0.52, 0.0155 (n 1561) | +0.29, 0.2491 / +0.29, 0.1263 (n 1511) | +0.13, 0.4074 / +0.60, 0.0006 (n 3175) |
| E CEO/CFO | 6m | +0.89, 0.0067 / +0.32, 0.0609 (n 1561) | +0.16, 0.3883 / +0.14, 0.3624 (n 1511) | +0.01, 0.5293 / +0.33, 0.0218 (n 3175) |
| E CEO/CFO | 12m | +0.90, 0.0047 / +0.40, 0.0161 (n 1561) | +0.32, 0.2145 / +0.30, 0.0940 (n 1511) | -0.07, 0.5887 / +0.20, 0.0967 (n 3175) |
| L large ($100k+) | 1m | +1.36, 0.0005 / +0.88, 0.0003 (n 2640) | +0.46, 0.0684 / +0.67, 0.0012 (n 3083) | +0.29, 0.3368 / +0.84, 0.0036 (n 5959) |
| L large ($100k+) | 3m | +0.88, 0.0047 / +0.46, 0.0128 (n 2640) | +0.27, 0.1071 / +0.18, 0.0652 (n 3083) | -0.09, 0.6085 / +0.32, 0.0205 (n 5959) |
| L large ($100k+) | 6m | +0.73, 0.0072 / +0.22, 0.0727 (n 2640) | +0.19, 0.1649 / +0.08, 0.1212 (n 3083) | -0.18, 0.7081 / +0.18, 0.0897 (n 5959) |
| L large ($100k+) | 12m | +0.73, 0.0031 / +0.30, 0.0131 (n 2640) | +0.15, 0.2206 / +0.03, 0.2035 (n 3083) | -0.12, 0.6503 / +0.14, 0.0989 (n 5959) |
| O opportunistic | 1m | +1.11, 0.0374 / +0.86, 0.0322 (n 916) | -0.20, 0.6916 / +0.01, 0.4862 (n 1136) | +0.48, 0.2339 / +0.88, 0.0050 (n 1953) |
| O opportunistic | 3m | +0.91, 0.0409 / +0.52, 0.0456 (n 916) | +0.20, 0.2209 / +0.10, 0.2895 (n 1136) | +0.34, 0.2800 / +0.62, 0.0005 (n 1953) |
| O opportunistic | 6m | +0.75, 0.0342 / +0.23, 0.1039 (n 916) | +0.20, 0.2060 / +0.16, 0.1664 (n 1136) | +0.26, 0.3445 / +0.47, 0.0062 (n 1953) |
| O opportunistic | 12m | +0.54, 0.0954 / +0.10, 0.2367 (n 916) | +0.17, 0.2346 / +0.14, 0.1368 (n 1136) | +0.22, 0.3840 / +0.34, 0.0347 (n 1953) |
| F1 small companies | 1m | +1.50, 0.0001 / +1.17, 0.0000 (n 2820) | +0.61, 0.0648 / +0.78, 0.0033 (n 2688) | +0.37, 0.2277 / +0.83, 0.0005 (n 4999) |
| F1 small companies | 3m | +0.92, 0.0057 / +0.52, 0.0039 (n 2820) | +0.39, 0.1101 / +0.40, 0.0088 (n 2688) | -0.22, 0.6402 / +0.23, 0.0374 (n 4999) |
| F1 small companies | 6m | +0.76, 0.0110 / +0.30, 0.0374 (n 2820) | +0.30, 0.1711 / +0.20, 0.0743 (n 2688) | -0.26, 0.6936 / +0.19, 0.0598 (n 4999) |
| F1 small companies | 12m | +0.75, 0.0061 / +0.34, 0.0067 (n 2820) | +0.29, 0.1718 / +0.21, 0.0274 (n 2688) | -0.35, 0.7704 / +0.04, 0.2103 (n 4999) |
| F2 after a drop | 1m | +1.64, 0.0013 / +1.26, 0.0008 (n 2187) | +0.40, 0.1403 / +0.59, 0.0271 (n 2047) | +0.18, 0.4001 / +0.62, 0.0581 (n 5141) |
| F2 after a drop | 3m | +0.78, 0.0464 / +0.29, 0.1339 (n 2187) | +0.15, 0.2675 / +0.01, 0.3453 (n 2047) | -0.43, 0.7920 / -0.05, 0.4810 (n 5141) |
| F2 after a drop | 6m | +0.70, 0.0463 / +0.22, 0.1799 (n 2187) | +0.05, 0.3812 / -0.04, 0.4394 (n 2047) | -0.36, 0.7996 / -0.09, 0.6239 (n 5141) |
| F2 after a drop | 12m | +0.72, 0.0293 / +0.26, 0.1151 (n 2187) | +0.08, 0.3535 / -0.04, 0.4025 (n 2047) | -0.25, 0.7289 / -0.07, 0.5575 (n 5141) |
| F3 big stake (+20%) | 1m | +1.15, 0.0005 / +0.79, 0.0004 (n 3288) | +0.23, 0.2873 / +0.39, 0.0857 (n 2627) | +0.28, 0.3037 / +0.78, 0.0146 (n 4055) |
| F3 big stake (+20%) | 3m | +0.81, 0.0024 / +0.42, 0.0037 (n 3288) | +0.15, 0.2247 / +0.09, 0.1850 (n 2627) | -0.10, 0.5977 / +0.24, 0.0456 (n 4055) |
| F3 big stake (+20%) | 6m | +0.67, 0.0047 / +0.24, 0.0160 (n 3288) | +0.09, 0.3069 / -0.01, 0.3812 (n 2627) | -0.16, 0.6616 / +0.15, 0.0889 (n 4055) |
| F3 big stake (+20%) | 12m | +0.67, 0.0015 / +0.25, 0.0076 (n 3288) | +0.10, 0.2811 / +0.04, 0.2189 (n 2627) | -0.17, 0.6782 / +0.12, 0.1211 (n 4055) |
| F4 first in a year | 1m | +1.12, 0.0001 / +0.79, 0.0000 (n 4040) | +0.22, 0.2247 / +0.56, 0.0023 (n 3680) | +0.50, 0.1859 / +1.00, 0.0001 (n 6390) |
| F4 first in a year | 3m | +0.73, 0.0041 / +0.31, 0.0063 (n 4040) | +0.15, 0.2290 / +0.15, 0.0570 (n 3680) | -0.05, 0.5330 / +0.29, 0.0210 (n 6390) |
| F4 first in a year | 6m | +0.64, 0.0042 / +0.21, 0.0218 (n 4040) | +0.12, 0.2875 / +0.08, 0.1881 (n 3680) | -0.20, 0.6757 / +0.11, 0.0845 (n 6390) |
| F4 first in a year | 12m | +0.59, 0.0035 / +0.14, 0.0526 (n 4040) | +0.11, 0.2895 / +0.07, 0.1638 (n 3680) | -0.18, 0.6665 / +0.07, 0.1149 (n 6390) |

Over SPY the gain came mostly from 2004-2011 (A, 1 month: +0.94 points a month, P 0.0005); after 2012 it was a third
of that and not reliable. Over similar stocks the 1-month gain stayed (+0.60, +0.49, +0.73 in the three periods). The
"opportunistic" insiders of Cohen, Malloy & Pomorski did no better than the rest after their paper: 2012-2018 +0.01
points a month over similar stocks, 2019-2026 +0.88 (all purchases: +0.73).

## Year by year, all purchases (A, main set)

Follower / SPY / null, % in each calendar year of the full-sample portfolio.

| Year | Signals | 1m hold | 3m | 12m | Per trade, 3m hold: mean (median) over SPY |
|---|---|---|---|---|---|
| 2004 | 598 | +32.1 / +10.9 / +20.4 | +26.9 / +10.9 / +20.7 | +25.4 / +10.9 / +20.8 | +3.19 (+2.14) |
| 2005 | 650 | +20.3 / +4.8 / +6.8 | +9.1 / +4.8 / +9.4 | +6.4 / +4.8 / +9.9 | +2.28 (+1.04) |
| 2006 | 663 | +19.7 / +15.7 / +22.6 | +19.9 / +15.7 / +22.1 | +22.0 / +15.7 / +21.2 | +0.52 (+0.12) |
| 2007 | 859 | -2.6 / +4.9 / -1.7 | -4.1 / +4.9 / -2.0 | +1.8 / +4.9 / +1.3 | -1.24 (-1.51) |
| 2008 | 1166 | -16.5 / -36.8 / -34.2 | -22.8 / -36.8 / -32.8 | -30.4 / -36.8 / -33.3 | +3.30 (+2.46) |
| 2009 | 807 | +51.1 / +27.1 / +43.7 | +52.5 / +27.1 / +42.7 | +51.0 / +27.1 / +42.2 | +12.49 (+3.14) |
| 2010 | 683 | +30.3 / +15.0 / +22.4 | +30.0 / +15.0 / +25.2 | +29.3 / +15.0 / +25.8 | +2.06 (+0.83) |
| 2011 | 899 | -2.1 / +2.9 / -5.3 | -4.1 / +2.9 / -3.2 | -2.9 / +2.9 / -3.3 | -0.09 (-0.52) |
| 2012 | 685 | +33.7 / +16.1 / +20.5 | +24.3 / +16.1 / +21.0 | +21.3 / +16.1 / +20.5 | +1.59 (+1.13) |
| 2013 | 640 | +44.2 / +29.3 / +34.0 | +41.2 / +29.3 / +36.4 | +43.9 / +29.3 / +38.1 | +2.31 (+0.06) |
| 2014 | 731 | +7.8 / +14.4 / +6.5 | +5.3 / +14.4 / +10.2 | +6.3 / +14.4 / +9.9 | -2.01 (-2.00) |
| 2015 | 948 | -10.8 / -0.8 / -9.2 | -5.1 / -0.8 / -7.4 | -6.0 / -0.8 / -6.0 | -1.45 (-1.03) |
| 2016 | 836 | +33.5 / +14.7 / +20.2 | +34.1 / +14.7 / +24.2 | +31.7 / +14.7 / +23.9 | +5.12 (+2.55) |
| 2017 | 856 | +14.7 / +21.3 / +12.6 | +16.2 / +21.3 / +17.2 | +15.1 / +21.3 / +17.2 | -0.93 (-1.74) |
| 2018 | 1139 | -5.3 / -6.4 / -13.9 | -10.8 / -6.4 / -12.0 | -10.4 / -6.4 / -9.6 | +1.35 (+0.89) |
| 2019 | 995 | +33.7 / +34.0 / +26.4 | +36.9 / +34.0 / +29.0 | +36.0 / +34.0 / +29.4 | -2.70 (-3.00) |
| 2020 | 1332 | +17.3 / +18.2 / +13.3 | +20.5 / +18.2 / +16.0 | +19.2 / +18.2 / +17.8 | +9.11 (+1.32) |
| 2021 | 1182 | +37.7 / +28.6 / +14.6 | +24.0 / +28.6 / +16.3 | +23.6 / +28.6 / +21.4 | -4.72 (-3.99) |
| 2022 | 1339 | -16.3 / -18.0 / -20.1 | -19.0 / -18.0 / -20.3 | -18.7 / -18.0 / -18.1 | +1.85 (+0.72) |
| 2023 | 1190 | +26.4 / +24.7 / +11.9 | +16.6 / +24.7 / +12.9 | +17.9 / +24.7 / +15.5 | -1.97 (-4.54) |
| 2024 | 1100 | +24.7 / +26.4 / +17.2 | +21.4 / +26.4 / +19.3 | +19.6 / +26.4 / +16.8 | -0.63 (-3.00) |
| 2025 | 1445 | +27.7 / +17.7 / +15.0 | +13.8 / +17.7 / +11.4 | +11.8 / +17.7 / +12.3 | +1.32 (-2.90) |
| 2026 | 1514 | +2.5 / +7.6 / +0.0 | +5.4 / +7.6 / +4.8 | +6.4 / +7.6 / +5.2 | -0.83 (-1.84) |

## Compared with holding SPY, staking SOL and the memecoin rule

| Option | 2019 - Nov 2026 | Work |
|---|---|---|
| Hold SPY (S&P 500 fund) | +16.4% a year; $2,000 became $6,608 | one purchase |
| Copy all insider purchases, sell after 1 month (0.10% a side) | +17.6% a year; $7,204 (ahead within luck, P 0.29) | ~106 buys and sales a month (main set), ~160 with all listed stocks |
| ... with realistic small-stock costs (0.50% a side on small companies) | about 4.7% a year behind SPY | same |
| Copy all insider purchases, hold 12 months | +12.6% a year; $5,101 | ~1,170 open positions |
| Random similar stocks (the null), 1 month | +8.8% a year | - |
| Staking SOL | ~5% a year (in SOL, which itself swings) | little |
| The memecoin rule | about -5% a trade | daily |

## What it would take in practice ($700 - $2,000)

Not recommended, since nothing beat SPY. For completeness, a person would need:

1. **A broker that sells US stocks** to residents of their country, with **fractional shares** (on $2,000 each buy
   would be $12 to $25 for the 1-month copy, $2 to $15 for 12-month holds), and in most countries a US-dollar account
   to avoid paying currency conversion on every trade.
   Outside the US a W-8BEN form sets the US tax on dividends; local rules decide how frequent trading is taxed. UK and
   EU residents usually can't buy US-listed funds such as SPY, but single US stocks are fine.
2. **The filings daily:** OpenInsider (free) or SEC EDGAR; acting before the next open, every trading day.
3. **About 100-160 buys a month and as many sales** for "all purchases"; 15-30 a month for the narrower versions (C,
   O). Small companies trade with wide spreads: at 0.5% a side the 1-month copy loses about 5% a year against SPY.
   The US pattern-day-trader rule does not apply (holds are a month or more).
4. The simple alternative that did as well or better: one S&P 500 index fund.

## Honesty

- **Tried:** 9 strategies x 4 holds = 36 variants, the bar fixed first (P < 0.00139 on the fitting years, against SPY
  and against the null). Also measured, with no bar: the insider-timed copy, the gap, the three publication periods,
  year by year, the small-stock cost stress, and the Nasdaq check (amendment 4).
- **What was seen when.** The plan (766cfc5) before any price; the four amendments (56662cc, 77f9872) before any
  price was read; the hand review of the 60 most-bought unpriceable tickers (2e51ce9) and six same-company renames
  found in the name-check failures (e2d10b7, "frozen choices before scoring") before any return. Before that, two
  smoke runs of the analysis on partial price sets checked that the code runs; their outputs were deleted unread.
  The Nasdaq check ran first (its results committed in 0a31c51), then the main set at the 21:00 cut-off. Nothing was
  changed after any result was seen. The gap check (checks_after.py) was added after the results and is labelled so.
  OpenInsider's pages also carry its own 1-day to 6-month performance columns; the parser skips them and they were
  never printed or read. The main set also holds the 14 tickers fetched alphabetically before the random order was
  fixed (A to AAD; amendment 3).
- **Departures from the brief:** the SEC refused a generic User-Agent, so the filings came from OpenInsider (the
  brief's fallback). Yahoo refused most requests, so the main price set is a random 63% sample of listed companies
  rather than every company, and a second price set from Nasdaq (10 years, no dividends) was added as a check. The
  acceptance time is used as the brief asks, with 30 minutes to act (a filing accepted before 09:00 New York time is
  bought at that day's open). The "large purchase" variant is $100k+; "a large share of the holding" became filter F3
  (+20%). Opportunistic insiders are classified on open-market purchases and sales only (as the paper does), from 2007.
- **Not done:** no forward paper test is proposed, since nothing passed.

## Limits

- **Survivorship (the big one).** Both price sets hold only companies listed today. Those that were taken over, went
  bust or were delisted between 2004 and 2026 are missing: in the main set only 15-19% of 2004-2010 purchase filings
  could be priced. Survivors did better than average, so the 2004-2018 numbers (the follower +14.9% a year against
  SPY's +7.6%) are too rosy, and insiders often buy troubled companies, so the follower may be flattered more than the
  null. The scored years are less affected (41-57% priced). This bias favours the follower, so it strengthens the
  "no".
- **Two price sources, one partial.** The main set is a random sample (63%) of listed companies, fixed by a seed
  before any price was read; the Nasdaq check covers all of them for 10 years without dividends. They agree.
- **The acceptance time** is OpenInsider's (EDGAR's clock, New York time). Filings accepted in the evening are bought
  at the next open, which is what a person checking each evening could do.
- **Sectors are today's** (Nasdaq's list). Size is dollar volume, not market value. The null draws from companies
  with an insider purchase at some point, not the whole market.
- **Costs** are a flat 0.10% a side (stress 0.50% on small companies); taxes and currency conversion are not in the
  backtest (both cost a trader more than an index holder).
- **Scored-year power** at 6-12 month holds is low (one or two independent stretches), but the 1-month results have
  95 months and the direction is the same.

## Sources

- Insider filings: OpenInsider's screener, http://openinsider.com/screener (one page per month of filings, purchases
  `xp=1` and sales `xs=1`, 5,000 rows a page; robots.txt at http://openinsider.com/robots.txt blocks only three named
  SEO crawlers). Each row links the Form 4 on sec.gov.
- The SEC's Form 3/4/5 data sets, https://www.sec.gov/data-research/sec-markets-data/insider-transactions-data-sets,
  refused a generic User-Agent (HTTP 403) and were not used.
- Prices: Yahoo's public chart API, https://query2.finance.yahoo.com/v8/finance/chart/SYMBOL (and query1), and
  Nasdaq's public historical quotes, https://api.nasdaq.com/api/quote/SYMBOL/historical (10 years).
- Sectors: Nasdaq's stock screener, https://api.nasdaq.com/api/screener/stocks?tableonly=true&limit=25000&download=true
- Lakonishok, J. and Lee, I. (2001), "Are Insider Trades Informative?", Review of Financial Studies 14(1), 79-111,
  https://doi.org/10.1093/rfs/14.1.79
- Jeng, L., Metrick, A. and Zeckhauser, R. (2003), "Estimating the Returns to Insider Trading: A
  Performance-Evaluation Perspective", Review of Economics and Statistics 85(2), 453-471,
  https://doi.org/10.1162/003465303765299936
- Cohen, L., Malloy, C. and Pomorski, L. (2012), "Decoding Inside Information", Journal of Finance 67(3), 1009-1043,
  https://doi.org/10.1111/j.1540-6261.2012.01740.x
- Round 5's politicians study (research/quant/round5/politicians/): the follower, portfolio, null, bootstrap and name
  check are reused from it.

## Files

- `PLAN.md`: the plan and its four amendments.
- `fetch_openinsider.py` (polite monthly pages), `parse_openinsider.py` (pages to one table; the site's performance
  columns are never parsed), `ticker_list.py` (symbols to fetch), `fetch_yahoo.py` and `fetch_yahoo_loop.sh` (Yahoo,
  waiting out refusals), `fetch_nasdaq.py` (Nasdaq 10-year quotes), `build_prices.py` (price panel), `prepare.py`
  (stock rows, renames, name check, flags, buy days), `analyze.py` (the registered test), `report.py` (the tables),
  `check_prices.py` (Yahoo vs Nasdaq), `checks_after.py` (the gap check added after the results),
  `selftest_synthetic.py` (the pipeline on synthetic prices with a planted edge: it finds it).
- `aliases.csv`: the hand review (60 unpriceable tickers left out, 6 same-company renames).
- `yahoo_sample_symbols.txt`: the 2,793 tickers in the main set at the cut-off.
- `results.json` and `results_nasdaq.json` (every number above), `monthly_A.csv` and `monthly_A_nasdaq.csv` (all
  purchases by month: follower, SPY, null), `price_check.json`, `parse_stats.json`, `prep_stats_yahoo.json`,
  `prep_stats_nasdaq.json`, `checks_after.json`, `checks_after_nasdaq.json`.

## Rerun

About 5 hours, nearly all of it polite downloads. `S` is a scratch folder outside the repo; each source goes in its
own new, empty folder; scripts run with `python -I` from the repo. Yahoo drops delisted companies and changes its
limits, so a rerun will differ a little.

    S=<scratch>; Q=research/quant/round7/insiders; PY="python -I"
    # 1. filings (about 610 pages) and sectors
    $PY $Q/fetch_openinsider.py --out $S/dl_oi_P --side P --start 2003-07 --end 2026-11 --sleep 2.5
    $PY $Q/fetch_openinsider.py --out $S/dl_oi_S --side S --start 2003-07 --end 2026-11 --sleep 2.5
    $PY $Q/parse_openinsider.py --pages $S/dl_oi_P $S/dl_oi_S --out $S/work/filings.tsv.gz --stats $Q/parse_stats.json
    curl -sS -A research-script -H "Accept: application/json" -o $S/dl_nasdaq/screener.json \
        "https://api.nasdaq.com/api/screener/stocks?tableonly=true&limit=25000&download=true"
    # 2. prices: the listed tickers; Yahoo in the seeded order (see PLAN.md amendment 3), Nasdaq for the check
    $PY $Q/ticker_list.py --filings $S/work/filings.tsv.gz --screener $S/dl_nasdaq/screener.json --pass 1 \
        --out $S/work/symbols_pass1.txt
    $PY -c "import numpy as np; s=[x.strip() for x in open('$S/work/symbols_pass1.txt') if x.strip()!='SPY'];
    np.random.default_rng(20261130).shuffle(s);
    open('$S/work/symbols_pass1_random.txt','w').write('SPY\n'+'\n'.join(s)+'\n')"
    bash $Q/fetch_yahoo_loop.sh $Q $S/dl_yahoo $S/work/symbols_pass1_random.txt   # or $Q/yahoo_sample_symbols.txt
    $PY $Q/fetch_nasdaq.py --out $S/dl_nasdaq_px --symbols $S/work/symbols_pass1.txt \
        --screener $S/dl_nasdaq/screener.json --sleep 1.0
    # 3. for each price set D in (dl_yahoo, dl_nasdaq_px): panel, preparation, the test, the tables
    $PY $Q/build_prices.py --yahoo $S/D --out-panel $S/D.panel.npz --out-meta $S/D.meta.csv
    $PY $Q/prepare.py --filings $S/work/filings.tsv.gz --panel $S/D.panel.npz --meta $S/D.meta.csv \
        --aliases $Q/aliases.csv --screener $S/dl_nasdaq/screener.json --out $S/D.filings_ok.csv.gz \
        --out-failed $S/D.failed.csv --stats $S/D.prep_stats.json
    $PY $Q/analyze.py --panel $S/D.panel.npz --meta $S/D.meta.csv --filings $S/D.filings_ok.csv.gz \
        --screener $S/dl_nasdaq/screener.json --out $S/D.results.json --monthly $S/D.monthly_A.csv \
        [--start 2017-01-01 for the Nasdaq set]
    $PY $Q/report.py $S/D.results.json
    # 4. checks
    $PY $Q/check_prices.py --yahoo $S/dl_yahoo --nasdaq $S/dl_nasdaq_px \
        --symbols SPY,NC,TPB,RMIX,SMSI,MFIC,EG,VICR,AMTX,COFS,OPI --out $Q/price_check.json
    $PY $Q/checks_after.py $Q $S/D.panel.npz $S/D.meta.csv $S/D.filings_ok.csv.gz $S/dl_nasdaq/screener.json \
        2004-01-01 $Q/checks_after.json
    $PY $Q/selftest_synthetic.py $Q $S/selftest

## Appendix A: what a follower would have lived through, all years (main set, filings 2004 - Nov 2026)

| Strategy | Hold | Months | Follower a year | SPY a year | Random similar stocks a year | Difference vs SPY | Months beat SPY | Worst stretch vs SPY | $2,000 became (SPY) | Small caps at 0.50% a side: a year over SPY |
|---|---|---|---|---|---|---|---|---|---|---|
| A all purchases | 1m | 275 (2004-01 to 2026-11) | +16.0 | +10.6 | +8.2 | +5.5 | 53% | -36% (2014-01-30 to 2020-03-18) | $59,801 ($19,842) | +0.0 |
| A all purchases | 3m | 275 (2004-01 to 2026-11) | +12.9 | +10.6 | +9.9 | +2.3 | 51% | -38% (2021-03-12 to 2025-04-14) | $32,038 ($19,842) | +0.6 |
| A all purchases | 6m | 275 (2004-01 to 2026-11) | +12.2 | +10.6 | +10.4 | +1.6 | 51% | -39% (2021-03-12 to 2026-10-13) | $27,675 ($19,842) | +0.7 |
| A all purchases | 12m | 275 (2004-01 to 2026-11) | +12.3 | +10.6 | +10.7 | +1.7 | 51% | -38% (2021-03-12 to 2026-10-13) | $28,265 ($19,842) | +1.3 |
| C cluster (3+) | 1m | 275 (2004-01 to 2026-11) | +17.4 | +10.6 | +7.2 | +6.8 | 53% | -54% (2013-10-01 to 2020-03-18) | $77,672 ($19,842) | +0.2 |
| C cluster (3+) | 3m | 275 (2004-01 to 2026-11) | +13.0 | +10.6 | +9.3 | +2.4 | 51% | -50% (2013-10-04 to 2020-03-18) | $32,602 ($19,842) | +0.3 |
| C cluster (3+) | 6m | 275 (2004-01 to 2026-11) | +12.8 | +10.6 | +9.5 | +2.3 | 47% | -46% (2017-01-04 to 2020-03-18) | $31,719 ($19,842) | +1.2 |
| C cluster (3+) | 12m | 275 (2004-01 to 2026-11) | +13.4 | +10.6 | +10.2 | +2.8 | 49% | -42% (2013-10-04 to 2020-03-18) | $35,110 ($19,842) | +2.2 |
| E CEO/CFO | 1m | 275 (2004-01 to 2026-11) | +19.8 | +10.6 | +6.8 | +9.2 | 57% | -51% (2014-01-09 to 2020-05-13) | $124,172 ($19,842) | +2.8 |
| E CEO/CFO | 3m | 275 (2004-01 to 2026-11) | +15.1 | +10.6 | +9.8 | +4.6 | 54% | -37% (2017-01-04 to 2020-03-18) | $50,053 ($19,842) | +2.6 |
| E CEO/CFO | 6m | 275 (2004-01 to 2026-11) | +13.4 | +10.6 | +10.9 | +2.9 | 51% | -45% (2013-10-24 to 2020-03-18) | $35,525 ($19,842) | +1.8 |
| E CEO/CFO | 12m | 275 (2004-01 to 2026-11) | +13.8 | +10.6 | +10.9 | +3.2 | 51% | -46% (2021-03-12 to 2025-04-14) | $38,399 ($19,842) | +2.7 |
| L large ($100k+) | 1m | 275 (2004-01 to 2026-11) | +18.8 | +10.6 | +8.3 | +8.2 | 57% | -36% (2018-06-20 to 2020-03-18) | $101,824 ($19,842) | +3.5 |
| L large ($100k+) | 3m | 275 (2004-01 to 2026-11) | +14.3 | +10.6 | +9.8 | +3.7 | 53% | -37% (2018-06-20 to 2020-03-18) | $42,290 ($19,842) | +2.3 |
| L large ($100k+) | 6m | 275 (2004-01 to 2026-11) | +12.9 | +10.6 | +10.8 | +2.3 | 53% | -39% (2021-03-12 to 2026-10-07) | $31,861 ($19,842) | +1.6 |
| L large ($100k+) | 12m | 275 (2004-01 to 2026-11) | +13.1 | +10.6 | +10.8 | +2.6 | 53% | -38% (2021-03-12 to 2025-04-11) | $33,699 ($19,842) | +2.2 |
| O opportunistic | 1m | 239 (2007-01 to 2026-11) | +13.5 | +10.6 | +7.0 | +2.9 | 49% | -49% (2014-01-09 to 2020-03-18) | $24,909 ($14,845) | -2.6 |
| O opportunistic | 3m | 239 (2007-01 to 2026-11) | +14.6 | +10.6 | +9.6 | +4.0 | 51% | -37% (2018-06-26 to 2020-03-18) | $30,079 ($14,845) | +2.2 |
| O opportunistic | 6m | 239 (2007-01 to 2026-11) | +13.6 | +10.6 | +10.3 | +3.0 | 53% | -37% (2021-03-12 to 2025-04-14) | $25,174 ($14,845) | +2.1 |
| O opportunistic | 12m | 239 (2007-01 to 2026-11) | +12.6 | +10.6 | +10.5 | +2.0 | 51% | -37% (2021-03-12 to 2024-07-05) | $21,294 ($14,845) | +1.5 |
| F1 small companies | 1m | 275 (2004-01 to 2026-11) | +20.4 | +10.6 | +7.9 | +9.8 | 55% | -36% (2021-03-19 to 2022-05-12) | $138,301 ($19,842) | -1.8 |
| F1 small companies | 3m | 275 (2004-01 to 2026-11) | +14.3 | +10.6 | +9.2 | +3.8 | 53% | -46% (2021-03-12 to 2025-04-11) | $42,675 ($19,842) | +0.1 |
| F1 small companies | 6m | 275 (2004-01 to 2026-11) | +13.1 | +10.6 | +9.9 | +2.5 | 51% | -46% (2021-03-19 to 2025-04-11) | $33,339 ($19,842) | +0.7 |
| F1 small companies | 12m | 275 (2004-01 to 2026-11) | +12.8 | +10.6 | +9.9 | +2.2 | 49% | -43% (2021-03-12 to 2026-11-20) | $31,167 ($19,842) | +1.2 |
| F2 after a drop | 1m | 275 (2004-01 to 2026-11) | +18.0 | +10.5 | +8.1 | +7.5 | 52% | -45% (2021-01-27 to 2022-05-11) | $88,016 ($19,654) | +1.6 |
| F2 after a drop | 3m | 275 (2004-01 to 2026-11) | +11.2 | +10.5 | +10.1 | +0.7 | 48% | -56% (2021-02-09 to 2026-11-23) | $22,720 ($19,654) | -1.1 |
| F2 after a drop | 6m | 275 (2004-01 to 2026-11) | +11.0 | +10.5 | +10.7 | +0.5 | 49% | -51% (2021-03-19 to 2026-10-13) | $21,746 ($19,654) | -0.4 |
| F2 after a drop | 12m | 275 (2004-01 to 2026-11) | +12.0 | +10.5 | +10.8 | +1.5 | 50% | -47% (2021-03-12 to 2025-04-14) | $26,615 ($19,654) | +1.0 |
| F3 big stake (+20%) | 1m | 275 (2004-01 to 2026-11) | +16.8 | +10.6 | +8.3 | +6.3 | 55% | -34% (2021-06-08 to 2022-05-11) | $70,046 ($19,842) | +1.0 |
| F3 big stake (+20%) | 3m | 275 (2004-01 to 2026-11) | +13.4 | +10.6 | +9.8 | +2.9 | 53% | -42% (2021-02-19 to 2026-10-19) | $35,771 ($19,842) | +1.3 |
| F3 big stake (+20%) | 6m | 275 (2004-01 to 2026-11) | +12.3 | +10.6 | +10.3 | +1.8 | 53% | -43% (2021-03-17 to 2026-10-13) | $28,536 ($19,842) | +1.0 |
| F3 big stake (+20%) | 12m | 275 (2004-01 to 2026-11) | +12.6 | +10.6 | +10.5 | +2.1 | 53% | -40% (2021-03-12 to 2026-10-13) | $30,232 ($19,842) | +1.6 |
| F4 first in a year | 1m | 275 (2004-01 to 2026-11) | +17.7 | +10.6 | +7.5 | +7.1 | 57% | -33% (2021-03-19 to 2022-05-11) | $82,301 ($19,842) | +1.9 |
| F4 first in a year | 3m | 275 (2004-01 to 2026-11) | +13.5 | +10.6 | +9.9 | +2.9 | 52% | -40% (2021-03-12 to 2023-11-10) | $35,841 ($19,842) | +1.3 |
| F4 first in a year | 6m | 275 (2004-01 to 2026-11) | +12.3 | +10.6 | +10.3 | +1.7 | 53% | -42% (2021-03-12 to 2026-10-13) | $28,230 ($19,842) | +0.9 |
| F4 first in a year | 12m | 275 (2004-01 to 2026-11) | +12.3 | +10.6 | +10.7 | +1.7 | 52% | -40% (2021-03-12 to 2025-04-11) | $28,217 ($19,842) | +1.3 |

## Appendix B: per trade, all years (main set)

Net % over SPY a trade (90% interval by resampling months of entry), median, share that beat SPY; random similar
stocks over SPY; the follower over the null.

| Strategy | Hold | Trades done | Over SPY: mean (90%) | median | beat SPY | Random similar stocks over SPY | Over the null: mean (90%), P |
|---|---|---|---|---|---|---|---|
| A all purchases | 1m | 22020 | +0.7 (+0.2 to +1.2) | -0.1 | 49% | -0.1 | +0.8 (+0.6 to +1.0), 0.0000 |
| A all purchases | 3m | 21846 | +1.2 (+0.3 to +2.4) | -0.5 | 49% | +0.2 | +1.0 (+0.7 to +1.4), 0.0000 |
| A all purchases | 6m | 21451 | +1.7 (+0.1 to +3.4) | -1.5 | 47% | +0.4 | +1.3 (+0.7 to +1.9), 0.0001 |
| A all purchases | 12m | 20633 | +3.6 (+0.3 to +7.4) | -3.4 | 46% | +1.5 | +2.1 (+1.0 to +3.3), 0.0000 |
| C cluster (3+) | 1m | 3693 | +1.3 (+0.4 to +2.3) | +0.0 | 50% | +0.0 | +1.3 (+0.8 to +1.9), 0.0000 |
| C cluster (3+) | 3m | 3664 | +2.7 (+1.0 to +4.8) | +0.0 | 50% | +0.7 | +2.0 (+1.1 to +3.1), 0.0000 |
| C cluster (3+) | 6m | 3609 | +3.4 (+0.4 to +6.5) | -1.9 | 47% | +0.6 | +2.8 (+1.1 to +4.5), 0.0019 |
| C cluster (3+) | 12m | 3474 | +8.7 (+1.1 to +16.9) | -3.4 | 46% | +2.9 | +5.8 (+2.1 to +9.3), 0.0013 |
| E CEO/CFO | 1m | 6154 | +1.1 (+0.5 to +1.8) | +0.1 | 51% | -0.1 | +1.2 (+0.9 to +1.6), 0.0000 |
| E CEO/CFO | 3m | 6092 | +2.1 (+0.8 to +3.9) | -0.4 | 49% | +0.3 | +1.8 (+1.1 to +2.8), 0.0000 |
| E CEO/CFO | 6m | 5961 | +2.9 (+0.3 to +5.7) | -2.1 | 47% | +0.7 | +2.2 (+0.7 to +3.6), 0.0042 |
| E CEO/CFO | 12m | 5707 | +6.5 (+0.7 to +13.1) | -4.4 | 45% | +1.8 | +4.7 (+1.8 to +7.7), 0.0008 |
| L large ($100k+) | 1m | 11543 | +0.7 (+0.1 to +1.4) | -0.1 | 49% | -0.1 | +0.9 (+0.6 to +1.2), 0.0000 |
| L large ($100k+) | 3m | 11450 | +1.5 (+0.5 to +2.7) | -0.4 | 49% | +0.0 | +1.4 (+0.9 to +2.0), 0.0000 |
| L large ($100k+) | 6m | 11210 | +1.6 (-0.2 to +3.4) | -1.7 | 47% | +0.1 | +1.5 (+0.6 to +2.3), 0.0012 |
| L large ($100k+) | 12m | 10698 | +4.2 (+0.4 to +8.7) | -4.0 | 46% | +1.2 | +3.0 (+1.4 to +4.6), 0.0003 |
| O opportunistic | 1m | 3955 | +0.8 (+0.2 to +1.5) | -0.1 | 50% | -0.2 | +1.0 (+0.6 to +1.4), 0.0000 |
| O opportunistic | 3m | 3926 | +2.3 (+0.9 to +4.0) | -0.2 | 50% | +0.4 | +1.9 (+1.1 to +2.9), 0.0001 |
| O opportunistic | 6m | 3860 | +3.2 (+0.8 to +5.6) | -1.3 | 47% | +0.4 | +2.8 (+1.2 to +4.5), 0.0004 |
| O opportunistic | 12m | 3710 | +6.1 (+1.0 to +11.8) | -3.0 | 46% | +2.3 | +3.8 (+1.5 to +5.9), 0.0017 |
| F1 small companies | 1m | 10379 | +1.1 (+0.6 to +1.8) | -0.0 | 50% | -0.1 | +1.2 (+0.9 to +1.5), 0.0000 |
| F1 small companies | 3m | 10284 | +1.6 (+0.4 to +3.0) | -0.8 | 48% | +0.1 | +1.5 (+1.0 to +2.0), 0.0000 |
| F1 small companies | 6m | 10075 | +2.1 (+0.1 to +4.2) | -2.0 | 46% | +0.1 | +1.9 (+1.0 to +2.9), 0.0001 |
| F1 small companies | 12m | 9690 | +3.6 (-0.2 to +8.0) | -4.7 | 44% | +0.6 | +3.1 (+1.5 to +4.8), 0.0002 |
| F2 after a drop | 1m | 9224 | +1.2 (+0.4 to +2.0) | +0.0 | 50% | +0.0 | +1.1 (+0.7 to +1.6), 0.0000 |
| F2 after a drop | 3m | 9136 | +1.9 (+0.3 to +3.9) | -0.6 | 49% | +0.7 | +1.2 (+0.4 to +2.3), 0.0084 |
| F2 after a drop | 6m | 8946 | +2.4 (-0.5 to +5.4) | -2.3 | 47% | +0.9 | +1.5 (-0.2 to +3.2), 0.0734 |
| F2 after a drop | 12m | 8540 | +6.8 (+0.4 to +14.1) | -4.5 | 45% | +3.0 | +3.8 (+1.0 to +7.1), 0.0110 |
| F3 big stake (+20%) | 1m | 9873 | +1.0 (+0.4 to +1.6) | +0.0 | 50% | +0.0 | +1.0 (+0.7 to +1.3), 0.0000 |
| F3 big stake (+20%) | 3m | 9817 | +2.0 (+0.7 to +3.6) | -0.2 | 49% | +0.5 | +1.5 (+0.8 to +2.2), 0.0001 |
| F3 big stake (+20%) | 6m | 9665 | +2.8 (+0.5 to +5.3) | -0.9 | 48% | +0.9 | +1.9 (+0.7 to +3.1), 0.0014 |
| F3 big stake (+20%) | 12m | 9345 | +6.1 (+1.4 to +11.5) | -2.5 | 47% | +2.5 | +3.6 (+1.4 to +6.0), 0.0008 |
| F4 first in a year | 1m | 13967 | +0.9 (+0.3 to +1.4) | -0.0 | 50% | -0.1 | +1.0 (+0.8 to +1.3), 0.0000 |
| F4 first in a year | 3m | 13867 | +1.5 (+0.5 to +2.6) | -0.2 | 49% | +0.3 | +1.2 (+0.8 to +1.7), 0.0000 |
| F4 first in a year | 6m | 13634 | +1.9 (+0.2 to +3.8) | -1.1 | 48% | +0.4 | +1.6 (+0.8 to +2.3), 0.0003 |
| F4 first in a year | 12m | 13123 | +4.3 (+0.4 to +9.0) | -3.3 | 46% | +1.8 | +2.5 (+1.0 to +4.1), 0.0008 |

## Appendix C: practicality (main set; the Nasdaq set has about 50% more of everything)

| Strategy | Signals (fit / scored) | Companies | New buys a month, fit / scored | Open positions on an average day (1m / 3m / 6m / 12m hold, full) | Each buy on $2,000 (12m hold) | Small-company share |
|---|---|---|---|---|---|---|
| A all purchases | 12160 / 10097 | 2047 | 67 / 106 | 81 / 241 / 477 / 936 | $2 | 47% |
| C cluster (3+) | 2061 / 1678 | 1040 | 11 / 18 | 14 / 40 / 80 / 157 | $13 | 55% |
| E CEO/CFO | 3072 / 3175 | 1430 | 17 / 33 | 23 / 67 / 133 / 260 | $8 | 53% |
| L large ($100k+) | 5723 / 5959 | 1761 | 32 / 63 | 42 / 126 / 250 / 488 | $4 | 39% |
| O opportunistic | 2052 / 1953 | 1037 | 14 / 21 | 17 / 50 / 99 / 194 | $10 | 47% |
| F1 small companies | 5508 / 4999 | 1453 | 31 / 53 | 38 / 113 / 224 / 440 | $5 | 100% |
| F2 after a drop | 4234 / 5141 | 1806 | 24 / 54 | 34 / 101 / 200 / 390 | $5 | 48% |
| F3 big stake (+20%) | 5915 / 4055 | 1746 | 33 / 43 | 36 / 108 / 214 / 422 | $5 | 44% |
| F4 first in a year | 7720 / 6390 | 1991 | 43 / 67 | 51 / 153 / 303 / 594 | $3 | 43% |

## Appendix D: the Nasdaq check, scored years as lived (filings Jan 2019 - Nov 2026, price-only)

| Strategy | Hold | Months | Follower a year | SPY a year | Random similar stocks a year | Difference vs SPY | Months beat SPY | Worst stretch vs SPY | $2,000 became (SPY) | Small caps at 0.50% a side: a year over SPY |
|---|---|---|---|---|---|---|---|---|---|---|
| A all purchases | 1m | 95 (2019-01 to 2026-11) | +13.3 | +14.1 | +5.2 | -0.8 | 49% | -31% (2021-03-19 to 2024-06-18) | $5,352 ($5,666) | -6.6 |
| A all purchases | 3m | 95 (2019-01 to 2026-11) | +9.8 | +14.1 | +7.5 | -4.3 | 44% | -40% (2021-03-12 to 2026-10-19) | $4,175 ($5,666) | -6.2 |
| A all purchases | 6m | 95 (2019-01 to 2026-11) | +10.3 | +14.1 | +8.4 | -3.9 | 44% | -40% (2021-03-12 to 2026-10-13) | $4,317 ($5,666) | -4.8 |
| A all purchases | 12m | 95 (2019-01 to 2026-11) | +9.9 | +14.1 | +9.2 | -4.2 | 44% | -41% (2021-03-12 to 2026-10-13) | $4,207 ($5,666) | -4.8 |
| C cluster (3+) | 1m | 95 (2019-01 to 2026-11) | +14.2 | +14.1 | +3.8 | +0.1 | 47% | -36% (2019-02-21 to 2020-03-18) | $5,707 ($5,666) | -6.7 |
| C cluster (3+) | 3m | 95 (2019-01 to 2026-11) | +7.6 | +14.1 | +7.2 | -6.6 | 43% | -41% (2019-01-07 to 2020-03-18) | $3,549 ($5,666) | -8.7 |
| C cluster (3+) | 6m | 95 (2019-01 to 2026-11) | +7.5 | +14.1 | +8.6 | -6.6 | 43% | -43% (2019-01-07 to 2020-03-18) | $3,541 ($5,666) | -7.7 |
| C cluster (3+) | 12m | 95 (2019-01 to 2026-11) | +8.7 | +14.1 | +9.5 | -5.4 | 41% | -41% (2019-01-07 to 2020-03-18) | $3,863 ($5,666) | -6.1 |
| E CEO/CFO | 1m | 95 (2019-01 to 2026-11) | +12.6 | +14.2 | +4.7 | -1.6 | 51% | -43% (2021-02-12 to 2024-07-05) | $5,086 ($5,680) | -7.8 |
| E CEO/CFO | 3m | 95 (2019-01 to 2026-11) | +10.8 | +14.2 | +7.5 | -3.3 | 45% | -40% (2021-02-12 to 2026-11-23) | $4,497 ($5,680) | -5.3 |
| E CEO/CFO | 6m | 95 (2019-01 to 2026-11) | +10.5 | +14.2 | +8.4 | -3.7 | 46% | -46% (2021-03-19 to 2026-10-14) | $4,382 ($5,680) | -4.7 |
| E CEO/CFO | 12m | 95 (2019-01 to 2026-11) | +9.5 | +14.2 | +9.3 | -4.7 | 44% | -48% (2021-03-12 to 2025-04-14) | $4,091 ($5,680) | -5.2 |
| L large ($100k+) | 1m | 95 (2019-01 to 2026-11) | +13.2 | +14.1 | +4.6 | -1.0 | 45% | -37% (2021-06-25 to 2026-11-20) | $5,299 ($5,666) | -5.9 |
| L large ($100k+) | 3m | 95 (2019-01 to 2026-11) | +10.0 | +14.1 | +7.7 | -4.2 | 46% | -38% (2021-03-12 to 2025-04-14) | $4,231 ($5,666) | -5.7 |
| L large ($100k+) | 6m | 95 (2019-01 to 2026-11) | +9.6 | +14.1 | +8.0 | -4.5 | 44% | -40% (2021-03-12 to 2026-10-13) | $4,113 ($5,666) | -5.4 |
| L large ($100k+) | 12m | 95 (2019-01 to 2026-11) | +10.2 | +14.1 | +9.3 | -4.0 | 46% | -40% (2021-03-12 to 2025-04-14) | $4,284 ($5,666) | -4.5 |
| O opportunistic | 1m | 95 (2019-01 to 2026-11) | +11.8 | +14.1 | +5.2 | -2.3 | 48% | -40% (2021-02-24 to 2025-04-08) | $4,817 ($5,666) | -7.9 |
| O opportunistic | 3m | 95 (2019-01 to 2026-11) | +14.7 | +14.1 | +7.7 | +0.6 | 48% | -35% (2019-01-25 to 2020-03-18) | $5,906 ($5,666) | -1.3 |
| O opportunistic | 6m | 95 (2019-01 to 2026-11) | +15.8 | +14.1 | +8.8 | +1.7 | 49% | -38% (2021-03-12 to 2025-04-14) | $6,348 ($5,666) | +0.6 |
| O opportunistic | 12m | 95 (2019-01 to 2026-11) | +15.3 | +14.1 | +10.5 | +1.2 | 47% | -39% (2021-03-12 to 2025-04-14) | $6,149 ($5,666) | +0.6 |
| F1 small companies | 1m | 95 (2019-01 to 2026-11) | +13.6 | +14.1 | +3.2 | -0.5 | 48% | -38% (2021-03-19 to 2024-10-10) | $5,478 ($5,666) | -11.8 |
| F1 small companies | 3m | 95 (2019-01 to 2026-11) | +7.5 | +14.1 | +5.0 | -6.6 | 44% | -51% (2021-03-12 to 2025-04-11) | $3,536 ($5,666) | -10.3 |
| F1 small companies | 6m | 95 (2019-01 to 2026-11) | +8.6 | +14.1 | +6.4 | -5.5 | 42% | -48% (2021-03-19 to 2026-11-20) | $3,833 ($5,666) | -7.5 |
| F1 small companies | 12m | 95 (2019-01 to 2026-11) | +7.9 | +14.1 | +7.4 | -6.2 | 39% | -48% (2021-03-12 to 2026-11-20) | $3,645 ($5,666) | -7.4 |
| F2 after a drop | 1m | 95 (2019-01 to 2026-11) | +9.9 | +14.1 | +4.0 | -4.2 | 45% | -44% (2021-06-25 to 2026-11-23) | $4,219 ($5,666) | -9.9 |
| F2 after a drop | 3m | 95 (2019-01 to 2026-11) | +5.2 | +14.1 | +7.0 | -8.9 | 46% | -55% (2021-02-09 to 2026-11-23) | $2,984 ($5,666) | -10.8 |
| F2 after a drop | 6m | 95 (2019-01 to 2026-11) | +7.2 | +14.1 | +8.7 | -6.9 | 46% | -50% (2021-03-19 to 2026-10-13) | $3,463 ($5,666) | -7.9 |
| F2 after a drop | 12m | 95 (2019-01 to 2026-11) | +8.1 | +14.1 | +9.4 | -6.0 | 44% | -47% (2021-03-12 to 2025-04-14) | $3,699 ($5,666) | -6.6 |
| F3 big stake (+20%) | 1m | 95 (2019-01 to 2026-11) | +13.0 | +14.1 | +4.4 | -1.2 | 48% | -32% (2021-02-08 to 2026-10-21) | $5,228 ($5,666) | -6.9 |
| F3 big stake (+20%) | 3m | 95 (2019-01 to 2026-11) | +8.5 | +14.1 | +6.8 | -5.6 | 44% | -46% (2021-02-08 to 2026-10-19) | $3,812 ($5,666) | -7.4 |
| F3 big stake (+20%) | 6m | 95 (2019-01 to 2026-11) | +9.0 | +14.1 | +8.6 | -5.2 | 46% | -45% (2021-03-19 to 2026-10-13) | $3,933 ($5,666) | -6.1 |
| F3 big stake (+20%) | 12m | 95 (2019-01 to 2026-11) | +9.8 | +14.1 | +9.5 | -4.3 | 44% | -42% (2021-03-12 to 2026-10-13) | $4,173 ($5,666) | -4.9 |
| F4 first in a year | 1m | 95 (2019-01 to 2026-11) | +17.9 | +14.1 | +4.8 | +3.8 | 49% | -29% (2021-03-19 to 2022-05-11) | $7,323 ($5,666) | -1.9 |
| F4 first in a year | 3m | 95 (2019-01 to 2026-11) | +10.7 | +14.1 | +7.5 | -3.5 | 44% | -39% (2021-03-12 to 2024-07-05) | $4,447 ($5,666) | -5.2 |
| F4 first in a year | 6m | 95 (2019-01 to 2026-11) | +9.7 | +14.1 | +8.8 | -4.4 | 44% | -40% (2021-03-12 to 2026-10-13) | $4,148 ($5,666) | -5.4 |
| F4 first in a year | 12m | 95 (2019-01 to 2026-11) | +10.0 | +14.1 | +9.5 | -4.1 | 43% | -39% (2021-03-12 to 2025-04-11) | $4,246 ($5,666) | -4.6 |
