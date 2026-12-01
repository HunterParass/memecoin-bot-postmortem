# The Treasury auction cycle with plain bond ETFs: results (Dec 1, 2026)

## The answer

1. **No. None of the 5 auction rules passed** (the bar was P < 0.01 against holding the fund, against T-bills and
   against random timing). They were scored once on Jan 2019 - Nov 2026, after costs, with settings chosen on
   2003-2018 only.
2. **The best rule was "hold IEF for 5 days after every Treasury note or bond auction, T-bills the rest of the
   time".** It turned **$2,000 into $2,454** (+2.6% a year). That beat holding IEF (**$2,137**, +0.8% a year) and
   beat 99.4% of random-timing copies. But plain **T-bills did better: $2,492** (+2.8% a year).
3. **The dip before auctions is still there; the bounce after mostly is not.** In 2003-2018, IEF beat T-bills by
   0.16% in the 5 days after each 10-year auction. In 2019-2026 it lost 0.12% instead. Across all auctions, the
   "after minus before" swing halved: from +0.18% (very clear) to +0.08% (could be luck).
4. **Trading eats it, and bonds had a bad decade.** The rules switch 24-48 times a year. With a $1 commission on
   $2,000, every rule lost money (-0.8% to -3.5% a year). Over the same years IEF made +0.8% a year, TLT lost 2.1%
   a year, T-bills made +2.8% and SPY made +16.2%.
5. **The test could only catch a big effect.** On made-up data with the paper's effect size built in, the full bar
   was passed 0 times in 100. The effect would have to be about twice the published size to show up reliably.

**What it means for the owner.** The auction cycle is real: in 2003-2018 the pattern was as clear as the paper says.
But since 2019 it has been about half as big. A fund holder pays to switch, and holds the fund's risk while waiting.
That leaves nothing above T-bills. Nothing here needs building or a paper test. The plain choices beat every rule:
T-bills for safety, a broad index fund for growth. That is the owner's call, not financial advice.

**Next action for you: none.**

---

## How it was done

- **Plan first.** `PLAN.md` was committed (c509d0c, 02:58 UTC) before any price, dividend, yield or T-bill rate was
  downloaded. Before it, I read only the paper, the auction API's field names and the two fund pages' cost facts.
  Seven amendments followed, all before any real rule return was computed (PLAN.md, Amendments). The self-test on
  made-up returns ran next (809ece9). The settings were chosen on 2003-2018 only and frozen (832d47c). The scoring
  script was committed (7a2ce74) and then run once, at 03:24 UTC.
- **The paper** (Lou, Yan and Zhang, 2013): from 1980 to 2008, Treasury notes fell in the 5-10 days before each auction
  and recovered over the 5-10 days after. For 10-year notes the 5-day swing was about 0.24%. The cause: dealers must
  buy at every auction, so they sell beforehand to make room, and other investors are slow to step in.
- **Funds:** IEF (7-10 year Treasuries) and TLT (20+ year Treasuries), total returns: Nasdaq's daily closes plus
  dividends (Nasdaq's amounts where it has them, Yahoo's for the dates Nasdaq misses). **Idle money:** the Treasury's
  3-month yield, less a 0.10% a year fee (a T-bill ETF's cost).
- **Auctions:** every nominal Treasury note and bond auction of 2, 3, 5, 7, 10, 20 or 30 years, reopenings included
  (no bills, TIPS or floating-rate notes): 1,608 auctions from Jan 2002 to Dec 2026 (three of them scheduled) (Treasury's Fiscal Data API; the last five
  weeks from TreasuryDirect). Auctions close at 1:00 pm New York, three hours before the funds' 4:00 pm close.
- **Costs:** 2 bp of the money for each switch between the fund and T-bills (IEF's and TLT's median bid/ask spread
  is 0.01%; $0 commission at large US brokers). Stress: 12 bp a switch ($1 commission on each of two trades on
  $2,000).
- **The 5 frozen tests:**

| Test | Rule | Choices tried on 2003-2018 | Chosen |
|---|---|---|---|
| A1 | IEF from the close of each 10-year auction day for N days, T-bills otherwise | buy at the auction-day close or the day before; N = 1, 3, 5 | auction-day close, 5 days |
| A2 | TLT the same way after each 20- and 30-year auction | same | auction-day close, 5 days |
| A3 | IEF the same way after every counted auction (windows that overlap merge) | same | auction-day close, 5 days |
| A4 | The reverse: IEF always, except T-bills for the M days up to and including each 10-year auction | M = 1, 3, 5 | M = 1 (the auction day only) |
| A5 | IEF only when more dollars were auctioned in the last h days than are due in the next h days (the paper's "size imbalance") | h = 5, 10 | h = 5 |

- **The choice rule:** the highest net growth on 2003-2018 (ties to the paper's own 5-day window).
- **The bar (each test, scored years, main cost):** all three of
  - beat holding the fund (block bootstrap of the daily return gap, 21-day blocks, 10,000 draws), P < 0.01;
  - beat T-bills (the same), P < 0.01;
  - beat random timing, P < 0.01. Each month's in/out pattern was rotated by a random number of days, 10,000 times.
    P is the share of random paths that did at least as well (the uncentred position). It keeps the time in the
    fund, the window lengths and the month, and moves only the timing.

## Results (scored once: Jan 2, 2019 - Nov 30, 2026; 1,989 trading days)

| Test | Yearly return | $2,000 became | Hold the fund | P vs fund | P vs T-bills | P random | Passes? |
|---|---|---|---|---|---|---|---|
| A1 IEF after 10-year auctions | +0.78% | $2,126 | IEF +0.84%, $2,137 | 0.54 | 0.94 | 0.86 | no |
| A2 TLT after 20/30-year auctions | -0.49% | $1,923 | TLT -2.08%, $1,693 | 0.42 | 0.82 | 0.46 | no |
| A3 IEF after any coupon auction | **+2.62%** | **$2,454** | IEF +0.84%, $2,137 | 0.054 | 0.50 | **0.0055** | no |
| A4 IEF, out on 10-year auction days | +0.62% | $2,100 | IEF +0.84%, $2,137 | 0.69 | 0.78 | 0.37 | no |
| A5 IEF by net auction supply | +2.61% | $2,453 | IEF +0.84%, $2,137 | 0.16 | 0.52 | 0.071 | no |
| *T-bills* | *+2.82%* | *$2,492* | | | | | |

| Test | Time in fund | Round trips a year | Worst drop (fund's) | Sharpe (fund's) | Random paths' median | Stress cost: yearly, $2,000 became |
|---|---|---|---|---|---|---|
| A1 | 24% | 12 | -11.5% (-23.9%) | -0.51 (-0.24) | +1.9% a year | -1.62%, $1,758 |
| A2 | 41% | 15 | -34.3% (-48.3%) | -0.28 (-0.23) | -0.7% | -3.52%, $1,506 |
| A3 | 77% | 17 | -14.8% (-23.9%) | 0.00 (-0.24) | +0.2% | -0.82%, $1,873 |
| A4 | 95% | 12 | -28.4% (-23.9%) | -0.27 (-0.24) | +0.4% | -1.77%, $1,736 |
| A5 | 49% | 24 | -14.1% (-23.9%) | -0.01 (-0.24) | +0.9% | -2.17%, $1,681 |

Sharpe here is the return above T-bills per unit of swing; a negative one means less than T-bills.

**What the numbers say:**
- **A3 is the one interesting result.** Its timing really did beat random timing (P 0.0055): random copies of the
  same rule made a median +0.2% a year, and the rule made +2.6%. But it was in IEF 77% of the time, in years when IEF
  made less than T-bills. So it still lost to T-bills, and its lead over holding IEF (+1.7% a year) was P 0.054 (needed
  0.01). The monthly version of that test gave P 0.072.
- **A5** (the paper's size imbalance) looked similar but weaker (random P 0.071).
- **A1, A2 and A4** (only 10-, 20- or 30-year auctions) were no better than random timing.
- **Fit vs scored:** on 2003-2018, A3 made +4.74% a year, against +4.23% for holding IEF and +1.17% for T-bills.
  On 2019-2026, it made +2.62%, against +0.84% and +2.82%.

Full tables, with every year: `TABLES.md`. The fit years: `FIT.md`.

### The auction-day price path: fit years vs scored years

IEF's (or TLT's) return above T-bills, summed over the 5 days up to and including the auction day and over the 5
days after. Averages per auction, in % (standard error in brackets):

| Around | Years | Auctions | 5 days before | 5 days after | After minus before (t) |
|---|---|---|---|---|---|
| 10-year auctions, IEF | 2003-2018 | 167 | +0.02 (0.07) | **+0.16** (0.07) | +0.15 (t 1.4) |
| | 2019-2026 | 95 | **-0.22** (0.08) | -0.12 (0.11) | +0.10 (t 0.8) |
| 20/30-year auctions, TLT | 2003-2018 | 128 | -0.28 (0.16) | **+0.41** (0.18) | +0.68 (t 2.9) |
| | 2019-2026 | 174 | -0.37 (0.15) | -0.16 (0.14) | +0.21 (t 1.1) |
| Every counted auction, IEF | 2003-2018 | 933 | -0.02 (0.03) | **+0.16** (0.03) | +0.18 (t 4.4) |
| | 2019-2026 | 646 | -0.07 (0.04) | +0.01 (0.04) | +0.08 (t 1.6) |

(Auctions of different terms often fall within days of each other, so the "every auction" rows overlap.)

The 10-year yield, against its auction-day level (bp):

| Days from the auction | -5 | -3 | -1 | 0 | +1 | +3 | +5 |
|---|---|---|---|---|---|---|---|
| Paper, 1980-2008 (rise before, fall after) | -1.57 | | | 0 | | | -2.00 |
| 2003-2018 | -1.25 | -0.60 | -0.25 | 0 | -0.41 | -1.92 | -2.14 |
| 2019-2026 | -2.83 | -3.12 | -0.05 | 0 | -0.43 | +0.81 | +1.82 |

In 2003-2018 the pattern looked just like the paper's: yields rose into the auction and fell back after. In
2019-2026 they rose more into the auction (2.8 bp), then kept rising after it. Those were years of rising yields
(2021-2023), and the bounce did not come.

## Compared with T-bills, holding the bond fund, SPY, BTC, staking SOL and the memecoin rule

| What | Period | $2,000 became | Worst drop |
|---|---|---|---|
| T-bills (3-month yield, less a 0.10% fee) | Jan 2019 - Nov 2026 | $2,492 (+2.8% a year) | -0.1% |
| Best auction rule (A3, failed the bar) | same | $2,454 (+2.6%) | -14.8% |
| Hold IEF | same | $2,137 (+0.8%) | -23.9% |
| Hold TLT | same | $1,693 (-2.1%) | -48.3% |
| Hold SPY | same | $6,576 (+16.2%) | -33.7% |
| Hold BTC (round 8 merger-arbitrage study) | same | $31,991 | -77% in 2021-22 |
| Hold SOL / staked SOL at ~5% a year (same study) | Jan 2021 - Nov 2026 | $94,752 / about $126,000 | -96% |
| The memecoin rule | per trade | loses about 5% a trade | - |

BTC's and SOL's numbers come from short, lucky windows with crashes of 77-96%; they are not a guide to the future.
Every auction rule did far better than the memecoin rule's -5% a trade. But none beat T-bills, which take no effort.

## What it would take in practice ($700 - $2,000, no country assumed)

Nothing passed, so this is only what it *would* take, using A3:
- **Accounts:** a broker with $0 commissions, and fractional shares if possible (IEF is about $92 a share, so $700
  buys 7 shares). A T-bill ETF or money-market fund for the idle days.
- **Calendar:** the Treasury's auction schedule (treasurydirect.gov, "Upcoming Auctions"; dates are set months
  ahead). About 7 note and bond auctions a month.
- **Work:** buy IEF near 4:00 pm New York on an auction day; sell it 5 trading days after the last auction; repeat.
  About 17 round trips (34 orders, plus the T-bill side) a year. Orders must go in near the close, often in a
  working day.
- **Costs:** with $0 commission, about $0.40 a switch on $2,000 (the 2 bp assumed; the real spread is about a cent). With a $1 commission it is
  about $2 a switch, or $68 a year (3.4% of $2,000): more than any edge here.
- **Taxes, in plain words:** every sale can be a taxable event. That is 17 sales a year, all short-term (often taxed
  at a higher rate than long-term gains). Some countries also block or delay a loss when you rebuy the same fund
  soon after (the US "wash-sale" rule is one example). Holding a fund or T-bills means almost no sales.

## Honesty

- **Variants:** 23 settings were tried on 2003-2018 (6 + 6 + 6 + 3 + 2, all in `FIT.md`). 5 frozen rules were
  scored, once. Also computed on the scored years, all as context and not tests:
  - the stress cost;
  - the first-written random null ("non-auction days");
  - the paper's own 5-day window for A4 (the one test whose fit chose another setting);
  - the monthly version of the test against the fund;
  - the scored-period event paths.
- **The one context number that looks good:** A4 with the paper's 5-day window (T-bills for the 5 days up to each
  10-year auction, IEF otherwise) made +3.17% a year ($2,560), slightly above T-bills. Its random P was 0.0092. But
  its lead over T-bills was P 0.40 and over the fund P 0.016. The fit had chosen M = 1 (2003-2018 growth 3.62%
  against 3.60% for M = 5). It is not a test, it would not have passed, and picking it now would be choosing with
  hindsight.
- **Departures from the brief and the plan** (each logged in PLAN.md's Amendments before any rule return):
  - The random-timing test uses every rotation of each month's pattern, not only rotations away from auction days.
    The first-written version gave false alarms 1.5-6.5% of the time on made-up no-effect data, instead of 1%. It is
    still reported: on the real data it would have given A3 P 0.0002 and A5 P 0.033. A3 still fails the bar, because
    of its P against T-bills (0.50).
  - Random paths pay the rule's own trading costs (rotating month by month added switches unrelated to timing).
  - Dividends: Nasdaq's list misses most dividends before 2011-2013 and has none for SPY, so Yahoo's fill the gaps
    (one request per fund). Three of Yahoo's 2003 IEF amounts disagreed with the price drop and were replaced
    (2003 is a fit year only).
  - The auction term comes from each auction's own term, because the API's "original term" names the older note a
    few auctions reopened. Two $25-million "test" auctions were dropped.
- **What I saw when:** before the plan, only the paper and the auction calendar's field names. While checking the
  file format, the first and last closes of each fund (IEF $82.79 in July 2002 and $91.63 on Nov 30, 2026). During
  the data checks, only differences against Yahoo's total returns, not returns themselves. The fit-year report came
  before the scored run. The scored run ran once; nothing was rerun or changed after it.
- **Known before starting:** the broad history of bond prices (the 2022 bond crash, higher yields since). The rules
  were chosen on 2003-2018 only.
- **Not touched:** no secrets, no bot data, no accounts, logins or keys.

## Limits

- **Few events, noisy funds.** About 95 ten-year auctions in the scored years, and IEF swings about 1% in 5 days.
  The self-test (`selftest.json`) found that, at the paper's effect size, no rule passes the full bar (0 of 100
  made-up histories). At twice that size, 0-15% pass. So "failed" means "too small to use", not "proven gone".
- **Daily closes only.** The ETF's 4:00 pm close comes three hours after the 1:00 pm auction. An intraday trader
  could act at the auction itself; a fund holder can't do much better than the close.
- **Funds, not bonds.** IEF holds many notes, not the one being auctioned. The paper's effect was strongest in the
  auctioned note itself. Shorting notes and hedging (the paper's trade) needs a margin account and is not for a
  beginner.
- **The scored years were unusual for bonds:** a rising-rate stretch (2021-2023) that turned the usual "bounce after
  the auction" into further falls. A different 8 years might look different, in either direction.
- **Not modelled:** taxes, currency conversion, and the fund fees beyond those already in the prices (IEF and TLT
  charge 0.15% a year, already inside their prices; the T-bill fee is charged).

## Sources (all public and keyless; read Dec 1, 2026)

- **The paper:** Lou, D., Yan, H. and Zhang, J., "Anticipated and Repeated Shocks in Liquid Markets", Review of
  Financial Studies 26 (2013). Working paper read: FMG Discussion Paper 684 (June 2011),
  https://www.fmg.ac.uk/sites/default/files/publications/DP684.pdf (sample, timing, sizes, size effect: sections
  III-V, Tables II-VII as described in the text).
- **Auctions:** US Treasury Fiscal Data API, Treasury Securities Auctions Data (non-outcome fields only):
  https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/od/auctions_query
- **Auctions after Oct 22, 2026 and scheduled ones:** TreasuryDirect,
  https://www.treasurydirect.gov/TA_WS/securities/auctioned?format=json&type=Note&days=75 (and type=Bond),
  .../securities/announced?format=json&days=40, .../securities/upcoming?format=json
- **Yields and the T-bill rate:** US Treasury daily par yield curve, one CSV a year:
  https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/<year>/all?type=daily_treasury_yield_curve
- **Prices and dividends:** Nasdaq's public API, https://api.nasdaq.com/api/quote/<IEF|TLT|SPY>/chart?assetclass=etf
  (and /historical, /dividends). Yahoo Finance chart API (one request per fund, dividends and a cross-check):
  https://query2.finance.yahoo.com/v8/finance/chart/<ticker>?events=div
- **Fund costs:** iShares fund pages for IEF (https://www.ishares.com/us/products/239456/) and TLT
  (https://www.ishares.com/us/products/239454/): median bid/ask spread 0.01% (30 days to Nov 27, 2026), expense ratio
  0.15%, effective duration 6.78 and 14.79 years. Commissions: $0 at large US brokers since Oct 2019; Interactive
  Brokers' fixed pricing has a $1 minimum: https://www.interactivebrokers.com/en/pricing/commissions-stocks.php
- **Comparison figures (BTC, SOL, staked SOL):** research/quant/round8/mergerarb/RESULTS.md.
- **Not used:** FRED (it refuses this network).

## Files and rerun

Folder: `research/quant/round8/auctions/`.

- `PLAN.md`: the plan and its Amendments table.
- `common.py`: downloads (curl, generic User-Agent, 2 s apart) and loaders. `engine.py`: rules, nulls and tests.
- `fetch.py`: downloads (about 70 requests, a few minutes, ~3 MB) to a scratch folder.
- `checks.py` → `checks.json`: data checks. `selftest.py` → `selftest.json`: made-up data, false alarms and power.
- `fit.py` → `fit_results.json`, `frozen.json`, `FIT.md`: fit years only.
- `score.py` → `results.json`, `TABLES.md`: the scored run.

```
cd research/quant/round8/auctions
P="/home/user/ClaudeBot/.venv/bin/python -I"
$P fetch.py && $P fetch.py yahoo      # raw files go to the scratch folder named in common.py (S)
$P checks.py && $P selftest.py        # selftest: about 3 minutes
$P fit.py && $P score.py              # score: about 10 seconds
```

A rerun on a later day downloads newer data (the auction lists and the TreasuryDirect files move forward), so the
last weeks can differ slightly. The raw downloads were deleted after the run.
