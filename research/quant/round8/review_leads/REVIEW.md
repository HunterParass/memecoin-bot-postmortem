# Outside review of the two leads (Dec 1, 2026)

Reviewed: `research/quant/round8/cef/`, its follow-up `research/quant/round8/cefevents/`, and
`research/quant/round8/shortnew/` (plans, results, tables, every script, the committed result files).

## The verdict

**Lead 1, closed-end funds (buy the 10 widest discounts): sound with caveats.** The sums are right. The headline is
too rosy.
1. **Half the lead comes from 5 funds, 4 of them pipeline funds that happen to have survived.** EMO, TYG, SRV and
   NML (plus the Korea Fund) gave 52% of the gain. The dead-fund list shows 22 funds of the same kind died in
   2018-2025, several right after the March 2020 crash. The test could only ever pick the ones that came back. A
   fairer figure is the study's own "no energy funds" run: about +5.5% a year over the basket, not +10%.
2. **The follow-up's claim that the missing funds "most likely made the rule look worse" is not supported.** That
   count has no prices in it. It assumes every dead fund paid out at full value. Most were merged into another
   closed-end fund, which pays nothing extra. Read it as "unknown", as the first study said.
3. **Even if real, it does not beat SPY, and the proposed paper test is a coin flip.** Without energy funds the
   rule made about 11.7% a year against SPY's 14.2%. The 36-month paper test has roughly even odds of passing even
   if the edge is real (the study says so itself). Outside the US, tax withheld on the payouts would take another
   1.5-3% a year that SPY does not lose.

**Lead 2, shorting new Binance listings for 7 days: sound with caveats: the sums are right, the "pass" is not safe.**
1. **The pass depends on two coins that were left out.** ACT and PNUT (Nov 2024) were excluded as pump.fun tokens.
   Both rose sharply in the days after listing (from memory, not checked here, on purpose). If each had been one
   more wipe-out, the result is P = 0.03, a fail. Even one more gives P = 0.015.
2. **The pass is inside the noise of the test itself.** Re-running the same bootstrap with other random seeds gives
   P from 0.0074 to 0.0100 against a bar of 0.01. Grouping by 2 months instead of 1 gives 0.0103. The honest
   reading is "P about 0.01 to 0.03", with the direction already known from an earlier study.
3. **The proposed paper test (60 shorts) cannot settle it.** With swings this large, 60 trades have about a 50%
   chance of passing if the edge is real. It needs about 140 trades (2.5 years), or a second, independent sample
   that exists today (other exchanges' listings).

**The multiple-testing context (both leads).** With about 250 frozen tests in the project, pure luck produces about
2 results at P = 0.0085 or better (an 88% chance of at least one) and a 39% chance of one at P = 0.002. So two
"passes" at these levels are what luck alone would give. What lifts the CEF lead above that is outside the test:
the same rule, with nothing tuned, also worked in 2003-2016 (P 0.002) and has 40 years of published research behind
it. The short has weaker support: its earlier years gave P 0.07.

**Nothing found blocks a paper test of either lead.** No look-ahead that changes a verdict, no arithmetic error. But
both paper tests as sketched would likely waste the months: fix the designs first (last section).

---

## What was checked and how

- Read every plan, result, table and script of the three studies, and the committed JSON/CSV files.
- Re-ran what needs no download, on a scratch copy: `cef/selftest.py`, `cef/dryrun.py`, `shortnew/selftest.py` (all
  pass), and the three `report.py` (the regenerated TABLES.md files are identical to the committed ones).
- Rebuilt lead 2's main numbers from `shortnew/trades_score.csv` with `check_shortnew.py` (in this folder): 168
  trades, mean +7.20%, 9 wiped out, P 0.0085 and 0.0026. They match.
- Hand checks against fresh public data (8 small requests, generic User-Agent):
  - CEF, April 2020, EMO and TYG (the two biggest contributions, `cef/inspect.json`): Nasdaq prices and NAVs give
    EMO +90.0% (12.35 / 6.50), NAV +70.7%, discount -21.19%; TYG +81.6%, discount -19.79%. All match to the digit.
  - Short, JTO (Dec 9-16, 2023): 1 - 2.9261 / 3.3505 = +12.67%, funding +1.12%, costs 0.21%: +13.58%. Matches
    `trades_score.csv` (0.135789). SOMI: 1.1555 / 0.4502 = 2.57x, matches. SENT's funding (-22.5%) matches the
    hourly rates of Jan 29-30, 2026.

Severity words: **blocks** (a paper test should not start before it is fixed), **should fix**, **minor**.

---

## Lead 1: closed-end funds (round8/cef, round8/cefevents)

### C1. Survivors of the pipeline-fund crash carry half the lead. Should fix (before believing the size).

- `cef/inspect.json`: `share_from_top5_funds` 0.52; the five are EMO, TYG, KF, SRV, NML, and KYN is 7th. Four of the
  five (five of the top seven) are leveraged pipeline (MLP) funds. The three best fund-months are all April 2020
  (EMO +90%, TYG +82%, KYN +50%), bought at the end of March 2020.
- `cefevents/census.csv`: 22 funds with MLP / energy / midstream / pipeline in the name were alive at the end of
  2016 and are gone, against 17 energy and infrastructure funds in the test's list (`cef/robust.json`). Among the
  dead: Nuveen's two energy MLP funds (gone May 2020), Goldman Sachs MLP Income Opportunities (Sep 2020), Duff &
  Phelps Select MLP (liquidation announced Mar 27, 2020), Cohen & Steers MLP (2021), Fiduciary/Claymore (2022),
  Salient (2022), Center Coast Brookfield, four First Trust funds, three Tortoise funds, two ClearBridge funds.
- Why it matters: at the end of March 2020 the real list of "10 widest discounts" would have been drawn from about
  twice as many pipeline funds. Funds forced to sell everything at the bottom could not bounce back, and those are
  the ones that later died. The test's list holds only the ones that recovered. The same applies to which pipeline
  funds the rule held going into March 2020.
- Direction: flatters the rule in its single most important month. Size: unknown without the dead funds' prices.
- What survives: `cef/robust.json` `rule3_without_energy_infrastructure_funds`: +5.5% a year over the basket
  (P 0.0037), +4.1% over own NAV (P 0.0066), +11.7% a year in total. Both still under 0.01, but this run was made
  after the score.
- **Fix:** treat "+5.5% over the basket, +4% over NAV" as the working estimate, not +10%. Before a paper test, try
  to get March-May 2020 prices and NAVs for the 22 dead pipeline funds (sponsors' monthly NAV press releases and SEC
  reports are public) and redo the April 2020 pick by hand.

### C2. cefevents' survivorship conclusion is overstated. Should fix (wording).

- `cefevents/RESULTS.md:18-21` says the 211 exits were "all paid out at or near NAV" and the missing funds "most
  likely made round8/cef's rule look slightly worse". `:149-160` turns that into "-0.3% to +1.5% a year".
- The census (`cefevents/census.py`) has no prices. The way out is a keyword search (`census.py:91-105`), and 109 of
  the 121 "conversions" also matched merger words (`census.json` `way_out_query_overlap`), which the study admits.
- A merger of one closed-end fund into another is done at NAV for NAV, but the holder gets shares of the other
  closed-end fund, which trade at their own discount. No discount is paid out. The dead list is dominated by such
  sponsor clean-ups: about 88 of the 219 have municipal-fund names, and BlackRock, Nuveen and Eaton Vance account
  for about 95 (`census.csv`). The rough sum at `RESULTS.md:153-158` counts all 21 exits a year as discount-closing.
- It also ignores what the dead funds did before they died (C1), which the text mentions and then sets aside.
- **Fix:** reword to "direction unknown; the exit itself rarely paid a discount buyer; the pipeline funds of 2020
  are the open risk". Count only cash exits (liquidations, open-endings, conversions to an ETF) as paying NAV.

### C3. The $2 minimum price was applied to split-adjusted prices. Minor (about -0.7% a year), should fix.

- `cef/core.py:108-111` applies `MIN_PRICE` to the panel price; `cef/prepare.py:217-220` loads Nasdaq's prices,
  which are adjusted backwards for later share splits. `cef/checks.json` (`split_fixes`) shows EMO's NAV was
  rescaled for its 1-for-5 reverse split of July 2020 while its price needed no fix: the price was already adjusted.
- Checked: Nasdaq shows EMO at $5.95 on Mar 30, 2020; the price actually traded was $1.19. At the time, EMO failed
  the $2 screen. Its April 2020 month (+90%) is the single largest contribution in the test: 8.3 points of the
  118-point total (`inspect.json`), about 0.7% a year of the 10. TYG ($2.27 as traded) passes; SRV was not checked.
- A later split changing an earlier screen is a small look-ahead.
- **Fix:** apply the price screen to the price as traded (adjusted price x the split factor on that day); re-run.
  In a paper test, use the quoted price on the day.

### C4. No look-ahead found in the signal or the returns. (Checked; no action.)

- Signal: yesterday's price over yesterday's NAV (`core.py:99-102`), traded at today's close (`core.py:121-123`).
  The NAV dating check (`checks.json`: correlation with SPY 0.75 on the same day, about 0 a day either side) shows
  Nasdaq dates a NAV on the day it is struck, so it is public before the next close.
- Payouts: the same Yahoo amounts on the same ex-dates drive the price return and the NAV return
  (`prepare.py:304-335`), so "rule vs own NAV" is like for like. Trading a day later still passes (P 0.004 and
  0.009).
- The rule uses no fitted setting, so 2003-2016 (+7.6% a year over the basket, P 0.002) is a second sample, though
  with a worse survivor gap and Yahoo prices.
- The five amendments were made before any return was computed; they are data-cleaning rules and I see no way they
  steered rule 3 beyond C3.

### C5. Costs are fair for the sizes, thin at the edges. Minor.

- 0.15% to 0.55% a side (`core.py:114-115`) is reasonable for $70-$200 orders; a small order can trade near the
  close with a limit order in the last minutes. The picks lean to thin funds (DMA, HGLB, SRV, CAF), where the
  bid-ask gap is often 0.5-1.5%.
- With double costs the rule fails its own bar: P 0.011 over the basket, +2.7% over NAV with P 0.049
  (`robust.json`). So the "discount" half of the edge is cost-sensitive.
- Not in any number: tax withheld at source for a non-US holder (15-30% of a payout near 9% of the price is
  1.5-3% a year), and whole-share rounding on $70 positions (several picks cost $30-$60 a share).
- **Fix:** record real bid and ask (already proposed). State the owner's tax position in the paper plan.

### C6. The statistics are done correctly. Minor notes.

- Block bootstrap over months, 6-month blocks, centred (`core.py:311-321`); monthly holds do not overlap, so the
  overlap problem of other studies does not arise. The random-portfolio check is the uncentred one. Reproduced.
- The random check's 0.0005 is its floor (1 in 2,001); it mostly repeats "beat the basket".
- A fund's missing monthly return is set to 0 (`core.py:248`). It cannot trigger for survivors; in a paper test with
  dying funds it must be a real exit value.

---

## Lead 2: shorting new listings (round8/shortnew)

### S1. The pass depends on leaving out ACT and PNUT. Should fix (an owner decision before any paper test).

- `shortnew/blinding.json` `excluded_listings`; applied at `shortnew/prepare.py:28-30`; rule at `PLAN.md:37-39`.
  The decision was made from names before prices, as a caution about the bot's blinding rule (which covers coins
  graduated on or after Oct 17, 2026; these two are from 2024).
- Both were listed on Nov 11, 2024 and, as far as I recall, roughly doubled or more within days of the day-2 close.
  I did not download them, to respect the study's own choice. If the main session judges it allowed, check it in
  two requests.
- Effect (`check_shortnew.py`): one more wipe-out: mean +6.5%, P 0.015. Two: mean +5.9%, P 0.030. Both fail.
- "Skip coins born on pump.fun" is a rule a trader can follow (the address is known in advance), so the 168-trade
  result is a fair test of that narrower rule. But the filter was not chosen for trading reasons, memecoins are
  where the squeezes are (NEIRO, a wiped-out trade, is one), and the evidence without the filter is weaker.
- **Fix:** the paper plan must say in writing whether pump.fun-born listings are traded. If they are skipped, say
  the edge is claimed only for the rest. Report both ways.

### S2. P = 0.0085 is not distinguishable from the 0.01 bar. Should fix (how it is described).

- `shortnew/study.py:182-196`. Seeds 1-10 give 0.0086, 0.0087, 0.0081, 0.0079, 0.0087, 0.0081, 0.0100, 0.0091,
  0.0074, 0.0079. One seed in ten is a fail.
- 2-month blocks: 0.0103. Entered a day later: 0.0196. 10% maintenance margin: 0.0214 (`context.json`). Double
  costs: 0.0100 (`TABLES.md:78`). Fit years: 0.07.
- The size of the edge is steady across these (+6.3% to +7.2% a trade); only the P wobbles around the bar.
- The direction was known beforehand (stated in `PLAN.md` and `RESULTS.md`): round 6 had seen spot buyers lose 8.7%
  over the same week in the same years. So the "unseen" years tested costs, funding and wipe-outs, not whether new
  listings fall.
- **Fix:** describe it as "about +6-7% a trade, P between 0.01 and 0.03, direction known in advance", not a pass.

### S3. No look-ahead found; the mechanics are right or on the cautious side. (Checked; minor notes.)

- Entry uses only dates and prices up to the entry close (`engine.py:73-82`); the 10% perp/spot check is known at
  entry. The listing list includes coins later delisted.
- Wipe-out at about 1.9x, judged on last-trade highs with a 5% maintenance margin (`common.py:38`,
  `engine.py:93-108`): Binance uses the mark price and usually a lower margin rate for small positions, so this is
  cautious. Funding paid moves the wipe-out point closer, as it should (`engine.py:93`).
- Funding stamps in Binance's files carry a few milliseconds of jitter (checked: 0-8 ms). The window tests at
  `engine.py:89` and `:111` then count the payment at the entry instant and drop the one at the exit instant for
  some trades, the reverse for others. Each trade still gets the right number of payments. Minor. A real trader
  should enter just after 00:00 UTC, not before, when funding is sharply negative.
- Costs (0.07-0.30% a side) are fair for $70-$200: these perps trade $100M+ a day in their first week (checked on
  JTO, SOMI, SENT).
- 73 of the 168 "new listings" are old coins newly listed on Binance whose perp already traded (TON, ONDO, HYPE,
  TAO...). They did worse (+5.2%, 5 wiped out) than same-day perps (+9.7%, 4 wiped out). Not an error; worth
  recording separately.

### S4. The risk shape is the real issue for a $700-$2,000 account. Should fix (in the paper plan).

- Median +13.8%, mean +7.2%: the rule earns small and loses whole positions. 9 wipe-outs in 168 is 5.4%, and the
  plausible range from a sample this size is roughly 3% to 10%. At 10% the mean falls to about +2%.
- Near misses: 12 trades went above 1.8x and 13 above 1.7x; ETHFI lost 81% without a wipe-out.
- The "10% of the account per short" sizing and its $5,665 were picked after the score (the study says so).
- Three years of mostly falling altcoins. In 2023, a mixed year, the rule lost 5.7% a trade.
- **Fix:** fix the sizing before the paper test (5-10%), and score the paper account's worst fall, not only the
  mean.

---

## What a paper test must record

### Lead 1 (closed-end funds), if the owner says yes

1. **The whole list, every month, saved the same day.** Every US-listed closed-end fund with a daily NAV, from a
   list taken that day (not a later one): ticker, close, bid, ask, NAV and its date, volume, payouts. Nasdaq drops a
   fund's history when it dies, so data not saved that day is gone. This is what removes C1 and C2.
2. **Funds that die stay in.** Record the announcement, the terms (cash at NAV, an ETF, or shares of another
   closed-end fund) and the value actually received. Never a 0% return for a missing month (C6).
3. **Screens on the prices as traded that day** (C3): $2 minimum, $100,000 a day, NAV at most 3 days old.
4. **Real costs:** bid and ask at the close for each buy and sell; the paper fill is the ask for buys and the bid
   for sells. Also the after-tax payout for the owner's country (C5).
5. **Three results side by side, fixed now:** the rule; the rule without energy and pipeline funds; SPY. The claim
   to test is the smaller one (+4% a year over the picks' own NAV), and the bar should include "not behind SPY".
6. **Length:** 36 months gives about even odds. Either accept that in writing before starting (a miss proves
   nothing) or do the cheaper step first: the dead pipeline funds of 2020 (C1 fix).

### Lead 2 (shorting new listings), if the owner says yes

1. **The rule in writing first:** which listings count (all new USDT spot listings, or not pump.fun-born ones: S1),
   entry time (just after 00:00 UTC two days after the listing day), 1x isolated, exit 7 days later, size per short
   (5-10% of the account, fixed), no changes later.
2. **Every listing, including skipped ones,** with the reason. The same paper short for the skipped pump.fun-born
   coins if the blinding rules allow recording them; if not, a count of them.
3. **What the public files do not keep:** best bid and ask and the depth for $200 at the entry and exit minute, the
   mark price (not the last trade) at each day's high, Binance's maintenance margin and funding interval for that
   coin on that day, and whether the perp opened before the spot listing (S3).
4. **Every funding payment with its time,** and the account's value day by day, to score the worst fall (S4).
5. **Enough trades:** about 140 shorts (2.5 years at 5 a month) for an 80% chance of seeing a real +7% edge at
   P < 0.05. With 60 the chance is about 50%. A faster independent check, before any paper test: the same frozen
   rule on other exchanges' new perp listings in 2023-2026 (public history, no account).
6. **Stop rules fixed in advance:** more than 10% of shorts wiped out after 60, or the paper account down 30%.

## Files

- `REVIEW.md` (this file), `check_shortnew.py` (rebuilds lead 2's numbers from its committed trades; no download).
- Nothing in the reviewed folders was changed. Scratch downloads (8 small files) were not committed.
