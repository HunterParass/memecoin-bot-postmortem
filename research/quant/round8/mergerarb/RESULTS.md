# Merger arbitrage and SPAC trust arbitrage for a small account: results (Nov 30, 2026)

## The answer

1. **Mostly no. The merger-arbitrage funds you can buy made only a little more than T-bills.** MNA (the main
   merger-arb ETF) made **+2.7% a year** since Dec 2009: $2,000 became **$3,143**. T-bills: $2,574. SPY: **$17,907**.
   That small edge is not proven (P = 0.11; the bar was 0.01). Since 2019 MNA made *less* than T-bills.
2. **One fund passed the bar, but only against T-bills.** The Merger Fund (MERFX), the oldest one, beat T-bills by
   **about 2% a year since 1989** ($2,000 became $12,120; T-bills $5,892; P = 0.003). But from 1993, when SPY
   starts, SPY ended with almost 6 times as much ($60,602 vs $10,630). Since 2019 its edge shrank to +0.9% a year
   (not proven). It fell 12% in 2008 and 9% in March 2020.
3. **Buying takeover targets yourself could not be tested with free data.** Every completed target vanishes from
   free price sites, and SEC blocks anonymous scripts from reading the filings. The filings do show the risk: of
   1,649 US cash takeovers (2009-2026), about 95% closed, in about 5 months. When one broke, the stock fell **10% on
   average** within a month and up to **57%**: **-$228 on a $400 position**. Each deal earns a few percent, so one
   break wipes out several wins.
4. **SPAC trust arbitrage (buy a SPAC 3% or more below its cash, redeem at the vote) made +2.1% a year over
   T-bills in 2021-2026, but that is not proven either** (P = 0.04; the bar was 0.01). A $2,000 account with 5 slots
   became **$2,549** (T-bills $2,427, SPY $4,207). A $25 redemption fee wipes the edge out; a 1% trading spread
   halves it. Only about 2 SPACs a day were cheap enough.
5. **Against our other options:** all of these did far better than the memecoin rule (about -5% a trade), but none
   comes close to holding SPY. They yield about 2-5% a year, close to what staking SOL pays (~5%), with different
   risks.

**What it means for the owner.** Merger arbitrage is real: you get paid for carrying the risk that a deal fails.
But after fees it comes to T-bills plus 0-2% a year, and it falls when markets crash. It is a place to park cash,
not a way to grow it. With $700-$2,000, doing it yourself means 3-5 positions, where one broken deal costs
$100-$230. SPAC arbitrage paid a little more than T-bills, but only before fees a small account often pays.
Nothing here is worth building.

**Next action for you: none.**

---

## How it was done

The plan (`PLAN.md`) was committed before any price was downloaded. Its Amendments table logs every later change,
with its time and whether it came before its data was read.

**Two data walls, found before the plan (metadata only), changed the design.**
- **SEC refused the generic client.** It refused the "research-script/1.0" User-Agent (HTTP 403, "Undeclared Automated
  Tool") for its document archive. So no offer price, proxy price table or trust amount could be read from filing
  text. Two other SEC services did answer: full-text search (efts: which filings contain a phrase, with form, date
  and company) and the JSON APIs (data.sec.gov: each company's filing list with 8-K item numbers, and XBRL numbers).
  No contact details were sent anywhere.
- **No keyless source keeps delisted stocks.** Yahoo answers "symbol may be delisted" for every completed target
  tried (TIF, TWTR, ATVI, CTXS, NUAN, CERN, SPLK, SGEN, LNKD...). Stooq now needs a JavaScript check, and Nasdaq's API
  and MarketWatch refuse too. So a deal-by-deal backtest of A (spreads, returns per deal) was impossible. A is
  measured through the funds that do it for a living (C), plus what the filings show without text.

**C, the funds (C1 MNA, C2 MRGR, C3 ARB, C4 MERFX; ARBFX and GABCX shown).** These are daily total returns from
Yahoo (close plus dividends), in calendar months. Nothing is fitted, so each fund is scored once on its whole
history. 2019 - Nov 2026 is shown alongside. Cash is the 13-week T-bill rate (^IRX); FRED refused this network.
^IRX agrees with the T-bill ETF BIL within 0.6% every year.

**B, SPAC trust arbitrage (B1).**
- *Universe:* every 424B4 prospectus (2016 - Jun 2026) containing "blank check company", "trust account" and
  "initial business combination": 1,431 SPACs.
- *Dates, from each SPAC's filing list:* completion D (the first 8-K with item 5.06, end of shell status), the vote
  V (the last 8-K with item 5.07 within 45 days before D), and the decision day T = V minus 6 trading days.
- *Trust value per share (TPS):* from XBRL. Rules, in order: the redemption price per share; temporary-equity
  carrying amount / shares; trust assets / shares. Only values filed before a day are used on that day, grown at
  0.79 x the T-bill rate. With no value, $10.00.
- *Rule:* buy the first day the close is at least Y below the known TPS (cost 0.50%). Hold to T, then redeem at the
  TPS at the vote. If the market at T is more than 2% under that estimate, sell at the market instead. Positions are
  marked at the lower of the close and the known TPS, so deal "pops" never count.
- *Y = 3%*, chosen from {0, 0.5, 1, 2, 3%} on 2018-2020 entries, then frozen and committed. Scored once on entries
  from Jan 2021 to Nov 27, 2026.
- *Prices:* Yahoo's close under the SPAC's ticker today, turned back into the traded price with Yahoo's split events.
  Only SPACs whose ticker still trades have a history: 443 of 1,431, and only 79 of the 597 that listed in 2021.

**A, the takeover facts.**
- *Universe (efts):* DEFM14A/DEFM14C proxies with "in cash, without interest" and without "exchange ratio", plus
  SC 14D9 tender-offer responses with "net to the seller in cash" and "Agreement and Plan of Merger". 2009 - Nov
  2026, one deal per target, 1,649 deals.
- *Outcomes, from each target's filing list:* completion is a Form 25 or 15 delisting. A break is an 8-K item 1.02
  (termination) without completion items, within two years.
- *Losses:* for the 18 broken targets that still trade, the price change around the break, from Yahoo.

**The bar** (fixed in advance; k = 5, so P < 0.01): the mean monthly return over T-bills must be above zero by a
circular block bootstrap over months (6-month blocks, 10,000 resamples). For B1 it must also beat random entry days
(10,000 draws, same number of trades). Losses are shown in dollars.

## Results

The full tables are in `TABLES.md`. The main numbers:

**C: the funds a beginner can buy (scored test, whole history)**

| | Fund | Months | A year | Over T-bills a year | $2,000 became | T-bills | SPY | Worst month | Worst fall | P | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| C1 | MNA (ETF) | Dec 2009 - Nov 2026 | +2.7% | +1.2% | $3,143 | $2,574 | $17,907 | -8.6% Mar 2020 (-$171) | -16.7% (-$334) | 0.105 | no evidence |
| C2 | MRGR (ETF) | Jan 2013 - | +2.3% | +0.5% | $2,736 | $2,568 | $12,923 | -4.2% (-$84) | -13.2% (-$265) | 0.285 | no evidence |
| C3 | ARB (ETF) | Jun 2020 - | +4.6% | +1.5% | $2,667 | $2,429 | $5,235 | -1.9% (-$38) | -5.6% (-$112) | 0.072 | no evidence |
| C4 | MERFX (mutual fund) | Feb 1989 - | +4.9% | +2.0% | $12,120 | $5,892 | $60,602 (from Feb 1993; MERFX then: $10,630) | -7.6% Sep 1990 (-$152) | -15.1% (-$302) | **0.003** | **beats T-bills** |

Since 2019 (shown, no verdict), over T-bills a year: MNA -0.4%, MRGR +1.7%, ARB +1.5% (from mid-2020), MERFX +0.9%
(P 0.16-0.56). By era, MERFX made +2.5% (1990s), +1.9% (2000s), +2.4% (2010-18) and +0.9% (2019-26) over T-bills.
MNA made +2.5% in 2010-18 and -0.4% since. The edge has been thinner since 2019. All four have a beta to SPY of
only 0.05-0.14, yet they fall in crashes: MNA -16% in March 2020, MERFX -12% in 2008. Holding less
SPY did better than three of them: a fixed 33% SPY / 67% T-bill mix with MNA's ups and downs turned $2,000 into
$5,103 against MNA's $3,143. MERFX was the exception ($10,630 vs the mix's $9,882 since 1993). The other old funds
looked like MERFX: GABCX +2.1% a year over T-bills since 1993 (P 0.0004, no verdict) and ARBFX +1.7% since 2000.

**B1: SPAC trust arbitrage, Y = 3% (entries Jan 2021 - Nov 2026)**

| Trades | Over T-bills a year (pooled) | P_boot | P vs random entries | $2,000 account (5 slots) | T-bills | SPY | Worst month | Account's worst fall |
|---|---|---|---|---|---|---|---|---|
| 73 | +2.1% | 0.038 | 0.0015 | $2,549 | $2,427 | $4,207 | -2.5% | -10.3% (-$273) |

- *Per trade:* an average discount at entry of 4.8% and a median hold of 314 days.
- *Redeemed (48 trades):* +5.9% a trade on average, +2.7% over T-bills. *Sold (8):* -4.0% on average.
- *Worst trade:* -25% (Priveterra, 2023). The worst sales look like days when the estimated deadline fell after
  the real one, so the shares could no longer be redeemed. A trader reading the proxy would avoid those.
- *Random entry days on the same SPACs* averaged -1.6% a year against T-bills, because they bought at the 2021
  premiums. Buying only at a discount clearly matters; earning more than T-bills from it is not proven.
- *Sensitivities (no verdict), over T-bills a year:* Y = 0: -1.4%. A $25 fee per redemption: -0.6%. A 1%
  half-spread: +1.1%. Selling at the market near the vote (keeping deal pops): +7.2% (P 0.007). That last one is not
  a fair number: only SPACs whose merged company survived have prices, so the pops are survivors'.
- *Fit years (2018-2020 entries), Y = 3%:* +0.17% a month over T-bills (t = 1.5).

**A: US cash takeovers in the filings (descriptive)**

| | Deals | Completed | Broken | Broken, then sold to another | Unresolved | Days to close (median, 90th pct) |
|---|---|---|---|---|---|---|
| Announced 2008-2018 | 977 | 943 | 13 | 10 | 11 | 139, 249 |
| Announced 2019 - Nov 2026 | 672 | 618 | 14 | 13 | 27 (mostly still pending) | 154, 267 |

On an average weekday in 2019-2025, about 40 of these deals were pending at once. Broken targets that still trade
(18 deals) were 10% lower (median 5% lower) 20 trading days after the break 8-K than 5 days before it. One in ten
fell 39% or more; the worst fell 57% (on a $400 position: -$41 average, -$154 one-in-ten, -$228 worst). The broken
share here (3-4%) is a floor. It starts at the definitive filing, so deals that broke earlier are missing, and it
can't read why an 8-K says an agreement ended.

## Compared with T-bills, SPY, BTC, SOL, staking SOL and the memecoin rule

| Over | T-bills | SPY | BTC | SOL | SOL staked (~5%) | Merger funds | SPAC rule B1 |
|---|---|---|---|---|---|---|---|
| Jan 2019 - Nov 2026, $2,000 became | ~$2,486 | $6,535 | $31,991 | - | - | MNA $2,408, MERFX $2,662 | - |
| Jan 2021 - Nov 2026 | $2,427 | $4,207 | $4,128 | $94,752 | ~$126,000 | MNA $2,239, MERFX $2,395 | $2,549 (account) |

The memecoin rule loses about 5% a trade. Everything here loses far less than that, and SOL's and BTC's huge wins
came with crashes of 50-90% along the way. The merger funds behave like T-bills with occasional 10-17% drops in
crashes: a different job from SPY, BTC or SOL. Staking SOL pays about the same yield, but in SOL, which swings far
more than any of these.

## What it would take in practice ($700 - $2,000, no country assumed)

- **The funds:** one purchase. MNA, MRGR and ARB trade like stocks; one share cost $30-47 on Nov 27, 2026. MERFX and GABCX are
  mutual funds, and some brokers have minimums or fees for them. Fees inside the fund are about 0.75-1.6% a year
  and are already in these returns. Funds pay a yearly distribution, which most tax systems tax every year.
- **Doing deals yourself (A):** about 40 deals are pending at any time, so choice is not the problem. Spreads are
  usually a few percent for a few months, and the deals that pay more are the ones the market thinks may break. With
  $2,000 you can hold 3-5 deals of $400-$700. One break (a 10-57% fall) erases the profit of several completed deals.
  Many targets are small companies with wider spreads. A beginner also has no way to judge antitrust or financing
  risk better than the professionals pricing it.
- **SPACs yourself (B):**
  - *Positions:* 5 slots of $400. On an average day, 3-4 SPACs (of those with prices) were 3% below their trust in
    2021-2022, and fewer than 1 in 2023-2024. The account took 20 of 73 signals because money stayed tied up for
    about a year a trade.
  - *Redeeming:* you must ask your broker to redeem 2 business days before the vote. Some brokers charge $25-$50
    for that, which on $400 kills the edge (6% of the position).
  - *Trust value:* you need to read each SPAC's trust per share, extensions and deadlines from its filings.
  - *Availability:* many SPACs are quoted only on US exchanges; non-US brokers may not offer them.

## A forward paper test (proposed only; nothing built)

MERFX passed against T-bills on its whole history, but not since 2019 and not against SPY. If the owner ever wanted
a "T-bills plus" parking place, a paper record would be the honest next step.
- *What to record:* each month-end, MERFX's and MNA's price with any distribution, and the 13-week T-bill rate
  (BIL as a check).
- *How long:* 36 months.
- *The bar:* the fund's total return above BIL's by at least 1% a year, and no fall worse than -15% from a peak.

At a 1-2% a year edge and 3-5% a year of ups and downs, even 36 months cannot prove the edge statistically. It
would only show whether it is still there. Not recommended over simply holding SPY for growth, or T-bills for safety.

## Honesty: what was tried, and what was seen when

- **Five variants were scored, once:** C1-C4 and B1. B's Y was chosen among 5 values on 2018-2020 entries only.
  Shown without a verdict: ARBFX, GABCX, the 2019-2026 cuts, 5 B1 sensitivities, the A facts.
- **Amendments** (all in PLAN.md):
  - *Before any price was read:* (1) the SPAC universe by prospectus wording, because efts reports today's SIC and
    merged SPACs drop out of "6770". (2) The cash rate is ^IRX. (3) Implementation details. (4) Extra XBRL tags,
    which found nothing: SEC's XBRL API carries only standard tags.
  - *After looking at a dozen labelled deals (no prices):* (5) a break must come within two years.
  - *After seeing the first fit (2018-2020 trades), before any scored entry (6):* SPACs without an XBRL trust value
    were sold at the vote price, which handed them survivors' deal pops (+279%, +96%). Marking positions at the
    market until the vote made a pop and its reversal swing the pooled months by tens of percent. Rule 3 overstated
    the trust before late 2021. All three were fixed (a $10.00 fallback, marks capped at the known trust value, rule
    3 only from Sep 2021) and the fit was rerun. The first fit had also picked Y = 3%.
  - *One code fix before the scored run:* MERFX predates SPY.
  - *After the scored run:* `extra.py` added descriptive numbers only (eras, holding comparisons, a
    distribution repair).
- **Data problem found after scoring:** Yahoo misses some year-end fund distributions, which show up as one-day
  December drops of 5-8%. Examples: MERFX in Dec 1990-93, probably ARB in Dec 2021. This understates those funds.
  Treating such days as distributions raises MERFX to +2.7% a year over T-bills (P 0.0001) and ARB to +2.1%
  (P 0.052, still above the bar). The verdicts don't change.

## Limits

- *A untested:* no deal-level returns. Spreads, returns per deal and the variants "only spreads above X%" and
  "excluding hard regulatory approvals" could not be measured from free data, so the funds stand in for A.
- *The A filters are imperfect:* "without exchange ratio" drops some cash deals whose proxies mention option
  exchange ratios, and the list holds about 90 deals a year where the market has more. The break count can't read
  8-K text: "broken, then sold" mixes real topping bids with unrelated terminated agreements (Beckman Coulter 2011
  looks like one). Only 18 broken targets still trade, so the loss sizes leave out those that went bust or were sold.
- *B covers survivors:* only SPACs whose ticker still trades (443 of 1,431; 13% of the 2021 class). SPACs that
  liquidated, the cleanest trust arbitrage, are missing.
- *B's trust values are partial:* about half the usable SPACs have no XBRL trust value. They use $10.00, so they
  rarely signal once interest has built up. The vote date comes from 8-K filing dates (up to 4 business days late),
  which sometimes put the decision day after the real redemption deadline. That gives losses a real trader would
  avoid, so B1 is, if anything, understated.
- *Fund selection:* MERFX, GABCX and ARBFX are survivors. Merger funds that closed are not in the sample.
- *Taxes and currency are not modelled.*

## Sources

- SEC EDGAR full-text search: https://efts.sec.gov/LATEST/search-index (the user interface is
  https://www.sec.gov/edgar/search/). SEC filing lists: https://data.sec.gov/submissions/CIK##########.json. SEC
  XBRL facts: https://data.sec.gov/api/xbrl/companyfacts/CIK##########.json. SEC's document archive
  (https://www.sec.gov/Archives/) refused the generic client and was not used.
- Yahoo Finance chart API: https://query2.finance.yahoo.com/v8/finance/chart/MNA (likewise MRGR, ARB, MERFX, ARBFX,
  GABCX, SPY, BIL, BTC-USD, SOL-USD, ^IRX, each SPAC's and broken target's current ticker).
- The funds' expense ratios (about 0.75-1.6% a year) are approximate, from general knowledge; the fund pages were
  not read.
- Mitchell, M. and Pulvino, T. (2001), "Characteristics of Risk and Return in Risk Arbitrage", Journal of Finance
  56(6). Klausner, M., Ohlrogge, M. and Ruan, E. (2022), "A Sober Look at SPACs", Yale Journal on Regulation 39(1).

## Files and rerun

In `research/quant/round8/mergerarb/`:
- `PLAN.md` (plan and amendments), `RESULTS.md`, `TABLES.md`.
- `results.json` (scored run), `train_b.json` and `frozen.json` (B fit), `facts_a.json` and `deals_a.csv` (A),
  `extra.json`, `checks.json`.
- Code: `net.py` (gentle HTTP), `fetch_sec.py`, `fetch_yahoo.py`, `fetch_all.sh`, `universe.py`, `spac.py` (the B
  engine), `facts_a.py`, `checks.py`, `selftest.py`, `fit_b.py`, `score.py`, `extra.py`, `report.py`,
  `probe_xbrl.py` (the metadata probe).

Rerun (about 2 hours of downloads at one request a second, then about a minute of computing):

```
S=<scratch folder>          # set the same path in common.py (SCRATCH) and fetch_all.sh
P="/home/user/ClaudeBot/.venv/bin/python -I"
$P fetch_yahoo.py $S yahoo_funds MNA,MRGR,ARB,MERFX,ARBFX,GABCX,SPY,BIL,BTC-USD,SOL-USD,^IRX
$P fetch_sec.py efts $S && $P fetch_sec.py efts_spac2 $S
$P universe.py deals && $P universe.py spacs
bash fetch_all.sh            # SPAC and target filing lists, XBRL, Yahoo histories
$P checks.py && $P selftest.py && $P fit_b.py && $P score.py && $P facts_a.py && $P extra.py && $P report.py
```
