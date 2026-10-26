# Jackpot days: what drives the day-to-day swings in BOOST's rate of big winners? (Oct 26)

research/jackpot_days_study.py (downloads with flags, then the report from the cache in ~5 s; deterministic). Nothing
from 2026-10-17 00:00 UTC on is read: graduations are listed backwards from an Oct 16 migration, a coin's candles are
requested only to 10 minutes after its graduation and only when that is before the cut, the loader refuses a candle
at or after it, and the market series stop at Oct 16. Every number below is from that run.

## In plain English

**A clean NO.** Nothing on the pre-specified list tells a jackpot-rich day from a poor one in advance, so the bot has
nothing to size by and no day to skip. Read the day-to-day swings as noise to carry, as TAILS_OCT26.md models them.

1. **The panel.** F has 13 usable days. This study adds 87 days (Jul 22, BOOST's first whole day, to Oct 16) of
   every graduate's behaviour. Each day draws 30 SOL-quoted, non-Mayhem graduations at random from pump.fun's main
   migration wallet, 2,653 coins in all. A day's **jackpot-rate proxy** is the share of its graduates at 2x+ the
   graduation price at g+300 s, the fixed sale's moment. Over the panel it is 10.4%.
2. **The market has jackpot days too, but they don't repeat and they don't match F's.** The proxy's days differ by
   more than sampling explains: a day's own spread is about +-3.3 points around 10.4% (dispersion 1.34 a df, p
   0.018). That is about the size of F's own wander (+-3 points around 7.8%). A good day says nothing about the next
   (lag-1 autocorrelation +0.02). On F's 13 days the market proxy does not follow F's jackpot rate: r -0.37 [-0.77,
   +0.23], where one shared day factor would give about +0.34. Coin by coin the measurement is right (the candle
   price at g+300 s finds F's jackpots: 14 of 17 at the 1.8x line, 4 false of 245). So F's jackpot days look specific
   to the rule's coins, or chance, rather than a market-wide tide.
3. **None of the 11 drivers survives** the pre-specified train/test rule: SOL's and BTC's prior-day return and
   volatility, pump.fun's revenue, launches and graduations the day before, weekday, the buyback's USD size,
   weekend or holiday, and yesterday's proxy. Weekday and weekend passed the lenient screen on Jul 22 - Sep 10 and
   failed on Sep 11 - Oct 16. The buyback in USD has the only full-panel slope whose interval excludes zero (+1.0
   points a SD [+0.2, +1.9]), and it is nothing after correction (Holm p 0.18) and nothing on the training half.
4. **What could hide.** At 30 coins a day the daily proxy is mostly sampling noise (reliability 0.27). The panel
   would reliably see only a driver that explains about 60% of the days' own spread. A modest driver could be missed.
   It would not matter, though: a forecast of the bot's day has to correlate about 0.5 with the bot's own day effect
   to add even 8% to the profit, by skipping forecast-negative days (a perfect one adds 38%, r 0.3 adds 1%). Nothing
   measured comes close.
5. **Two things worth knowing.** (a) The market's jackpot rate rose through the panel, +1.8 points a month [+0.7,
   +3.0]: July 7.4%, August 9.8%, September 10.4%, Oct 1-16 13.5%. F's fortnight sat at the high end (its 13 days
   11.8%). Nobody has checked whether the rule's own rate follows the market's month by month. If it does, F
   overstates the long-run jackpot rate (section 5). (b) On a secondary outcome, the typical coin's pop (the day's
   mean ln x5, not the jackpots), the day after a hot pump.fun day (revenue above its prior week) had weaker pops
   out of sample. It is a lead for the typical coin, not for jackpots (on the 2x share the slope is -0.6, p 0.45).

**Recommendation.** Change nothing in sizing or scheduling. Keep the certification's day-level variance as
tail_study models it: the panel confirms that jackpot days exist market-wide and that nobody can call them ahead. If
the owner wants the question closed for good, section 7 has a cheap forward check on the bot's own journal from
Nov 1. It is optional.

## The numbers to remember

| | |
|---|---|
| Panel | 87 days (Jul 22 - Oct 16); 2,653 non-Mayhem SOL graduates, 30-31 a day, drawn from 57,659 migrations |
| Proxy (2x+ at g+300 s) | 10.4% pooled (1.8x+ 13.4%); a day's own spread +-3.3 points, sampling +-5.5 |
| Day clustering, market-wide | dispersion 1.34 a df, p 0.018; no memory (lag 1 +0.02) |
| Slow drift | +1.8 points a month [+0.7, +3.0]; Jul 7.4%, Aug 9.8%, Sep 10.4%, Oct 1-16 13.5% |
| The proxy against F's days | r -0.37 [-0.77, +0.23] (a shared factor gives ~+0.34); coin by coin 97% agree |
| Drivers surviving (primary) | 0 of 11 |
| Smallest effect seen | ~2.6-2.7 points a SD (a driver explaining ~60% of the days' own spread) |
| A day forecast's worth | skipping bad days: perfect +38%, r 0.7 +19%, r 0.5 +8%, r 0.3 +1% of the profit |

## 1. The panel

- **Graduations.** These are the signatures of pump.fun's main migration wallet, which signs about 3 in 4
  migrations (day_after_study's wallet). They were paged backwards from an Oct 16 22:19 migration to Jul 14 through
  the public Solana RPC: 57,659 fall in the panel, 345-1,084 a day (the count is short for the last 1.7 hours of Oct
  16). Each UTC day's signatures were shuffled with a fixed seed and read in that order, round-robin over days: 19,020
  transactions read, 18,718 of them migrations, 94% SOL-quoted. The curve's Mayhem flag (read now) marks 46-56% of
  SOL graduations in every month. Eight flagged July/August coins were spot-checked: all were at ~0.000x the
  graduation price within minutes, as day_after_study found for October.
- **Prices.** GeckoTerminal 1-minute candles of each eligible coin's canonical PumpSwap pool, from 2 minutes before
  graduation to 10 after. The price at g+300 s is the last close at or before it (the bot's `followup.summarize`
  rule). All 2,653 coins had candles. The first candle opens at a median 1.00-1.01x `GRAD_PRICE_SOL` in every month,
  so the graduation price is the same reference throughout.
- **Market series** (cut at Oct 16). SOL and BTC daily and hourly candles from Binance's public data API. pump.fun's
  daily revenue from DefiLlama. Launches a day from pump.fun's mint authority, which signs every create: the 1,000
  creates before six fixed hours a day, rate = 1,000 over the time they span. The result runs 20-60 thousand a day
  and tracks the revenue.
- **Not reachable, and not routed around:** pump.fun's own APIs (a Cloudflare challenge from this network).
  GeckoTerminal allowed ~8-15 requests a minute, not the planned 30. The panel therefore has 30 coins a day, not 100.
  The stopping rule ("stop when every day has 30") was fixed at 16:20 UTC, before any outcome beyond a 4-coin dry run
  had been seen.

## 2. The proxy, and whether it measures F's jackpots

**Coin by coin, yes.** F's bought graduates with candles (245 of them, from this sample and day_after_study's
downloads; 17 F jackpots among them):

| line on the g+300 s candle price | F jackpots caught | false | agreement |
|---|---|---|---|
| 1.8x | 14 of 17 | 4 | 97.1% |
| 2.0x (the primary) | 9 of 17 | 0 | 96.7% |
| 2.2x | 9 of 17 | 0 | 96.7% |

F buys at a median 0.89x the graduation price, so its +100% after costs sits near 1.8x. The 2.0x line is stricter
but catches no false ones. The two lines' daily shares correlate +0.90.

**Day by day, no.** Over F's 13 days (proxy at 30 coins a day; F's jackpots a day 3/28 ... 8/70):

| proxy | r with F's daily jackpot rate | with F's daily mean a buy |
|---|---|---|
| 2x, all coins | -0.37 [-0.77, +0.23] | -0.41 [-0.79, +0.18] |
| 2x, without F's own coins | -0.07 [-0.60, +0.50] | |
| 2x, 06-24 UTC only (F's hours) | -0.34 [-0.75, +0.26] | |
| 1.8x | -0.36 [-0.76, +0.24] | -0.48 [-0.81, +0.10] |
| the day's mean ln x5 | +0.11 [-0.47, +0.62] | -0.23 [-0.69, +0.37] |

If the market and the rule shared one day factor, the noise in both (F's daily rate has reliability 0.43, the
proxy's 0.27) would cap r at about +0.34. Every version is below that, most of them negative. Thirteen days can't
prove the two differ, but nothing here says the rule's jackpot days are the market's. The proxy measures market-wide
days; F's day clustering is either particular to the coins the rule picks or chance (F's own dispersion test was p
0.004-0.017).

## 3. How much day-to-day there is to explain

- Pooled 10.40%. The daily sd is 6.43 points, of which sampling at 30 coins is 5.51 and the days' own 3.32
  (reliability 0.27). Dispersion chi2 116 on 86 df (1.34 a df), p 0.018. Around a centred 15-day mean the days' own
  spread is 3.50 points, so it is day-to-day variation, not just slow drift.
- **No memory.** Autocorrelation at lags 1-7: +0.02, -0.20, +0.06, +0.04, -0.12, -0.02, +0.09 (white noise +-0.21).
- **A slow rise.** By ISO week: 4.5% (W30, Jul 22-26), 10.6, 9.2, 9.2, 10.1, 10.6, 9.4, 11.9, 6.7, 13.3, 12.4, 11.9,
  15.3% (W42, Oct 12-16). The linear trend is +1.82 points a month [+0.69, +2.96] (Newey-West). October minus Jul 22 -
  Sep 30 is +3.8 points [-0.7, +8.2] (days resampled). The 1.8x line rose the same way (10.6, 12.7, 14.1, 15.4% by
  month).

## 4. The drivers (pre-specified; y = the day's 2x proxy in points, slope a SD of the driver)

Train Jul 22 - Sep 10 (51 days), test Sep 11 - Oct 16 (36). To survive, a driver needs train p < 0.10, then on the
test half the same sign at one-sided p < 0.05 after Holm, and R2_oos > 0.

| driver (day d) | full panel, 95% | p (Holm) | shift p | train, p | test, p (1-sided) | R2 oos | verdict |
|---|---|---|---|---|---|---|---|
| SOL's return, d-1 | -0.71 [-1.51, +0.08] | 0.08 (0.71) | 0.25 | -0.38, 0.30 | -0.87, 0.11 | +0.02 | no |
| SOL's volatility, d-1 | +0.67 [-0.69, +2.03] | 0.33 (1.00) | 0.28 | +0.36, 0.58 | +0.98, 0.19 | +0.01 | no |
| BTC's return, d-1 | -0.27 [-0.97, +0.42] | 0.44 (1.00) | 0.61 | -0.40, 0.35 | +0.07, 0.53 | -0.00 | no |
| BTC's volatility, d-1 | -0.07 [-1.26, +1.11] | 0.90 (1.00) | 0.91 | -0.11, 0.83 | -0.20, 0.45 | -0.00 | no |
| pump.fun revenue, d-1 vs week | -0.63 [-2.27, +1.01] | 0.45 (1.00) | 0.33 | -0.14, 0.82 | -3.63, 0.05 | +0.00 | no |
| launches, d-1 vs week | -0.79 [-2.26, +0.68] | 0.29 (1.00) | 0.31 | -0.82, 0.23 | -1.82, 0.15 | +0.00 | no |
| graduations, d-1 vs week | -0.46 [-1.76, +0.84] | 0.49 (1.00) | 0.60 | -0.89, 0.17 | +1.16, 0.68 | -0.01 | no |
| weekday (F test)* | F 2.26 | 0.046 (0.46) | | p 0.011 | p 0.18 | -0.15 | screened, failed |
| buyback in USD (SOL x 17.58) | +1.05 [+0.19, +1.90] | 0.016 (0.18) | 0.04 | +0.23, 0.64 | +1.31, 0.23 | +0.03 | no |
| weekend or holiday | -0.93 [-2.01, +0.14] | 0.09 (0.71) | 0.37 | -1.56, 0.02 | -0.00, 0.50 | -0.04 | screened, fail |
| persistence (proxy, d-1) | +0.12 [-1.00, +1.24] | 0.83 (1.00) | 0.85 | -0.53, 0.34 | +0.36, 0.64 | -0.04 | no |

\* Weekday means, Mon..Sun: 15.1, 9.8, 8.0, 12.6, 9.9, 7.4, 10.2%.

**Power.** The test half would see a slope of 2.7 points a SD 80% of the time; the full panel after Holm, 2.6. That
is a driver explaining about 60% of the days' own 3.3-point spread. Anything as big as that is ruled out. Anything
smaller is not.

## 5. Secondary and exploratory (not the decision)

- **The 1.8x line:** nothing survives (SOL volatility and weekday screened, both failed on the test half).
- **The day's mean ln x5** (the typical coin's pop, not the jackpots). Two drivers pass the same rule. The first is
  **pump.fun's revenue vs the week before**: after a hotter-than-usual day the next day's pops were weaker (full
  panel -5.1 ln-points x100 a SD [-9.4, -0.8]; test -14.5, Holm p 0.001; R2_oos +0.08; test-half Spearman -0.47, p
  0.004). The second is **BTC's prior-day return**, which is fragile (test-half Spearman -0.06, p 0.73). This is 33
  looks over 3 outcomes, and neither touches the jackpot share (on the 2x proxy -0.6, p 0.45, and -0.3, p 0.44).
  Even taken at face value, the revenue lead is a forecast correlated ~0.28 with the market's typical pop. Its
  correlation with the bot's own day would be lower, which by section 6 is worth about nothing.
- **The level (exploratory).** If the rule's jackpot rate follows the market's month by month, F's fortnight
  (market proxy 11.8%, against 9.7% before October) overstates the long-run rate by roughly a fifth: 7.8% would be
  ~6.4% over Jul 22 - Sep 30. TAILS_OCT26.md puts zero edge on ALL at 5.4%. This is not established: the day-level
  link failed (section 2), and the October rise is +3.8 points [-0.7, +8.2]. It is one more reason to plan on the
  sceptical +3% a buy rather than F's level, and to read the certification's rolling-window rule as the guard
  against a level that moves.

## 6. What the bot could do, and what a forecast could ever be worth

Nothing survived, so there is nothing to size by and no pause to add. Two facts make that a robust answer rather
than a power failure:

- **The ceiling on the value of a day forecast** (F's own numbers: +4.64% a buy, the day effect's sd 9.1 points a
  buy net of sampling, the days' means sd 15.2). A forecast correlated r with the bot's day effect lets the bot skip
  the days it forecasts below zero. The gain a buy, averaged over all days:

  | r | gain a buy | of the profit | days skipped |
  |---|---|---|---|
  | 1.0 (perfect) | +1.78 points | +38% | 31% |
  | 0.7 | +0.87 | +19% | 23% |
  | 0.5 | +0.37 | +8% | 15% |
  | 0.3 | +0.05 | +1% | 5% |
  | 0.2 | +0.00 | 0% | 1% |

  Sizing by forecast instead of skipping scales the same way, with r squared. Only a strong forecast (r 0.5+) is
  worth building. The panel rules out drivers that strong for the market's days. The market's days in turn don't
  visibly track the bot's (section 2), which cuts any market-wide driver's correlation with the bot's day further.
- **The day effect is real but memoryless.** Jackpot days exist, both on F and market-wide, and they do not
  persist. So the certification's day-level variance (tail_study's model: a day's jackpot rate wanders +-3 points
  around its mean) is the right description, and nothing can be scheduled around it.

## 7. A forward check (optional; pre-registered sketch, from Nov 1)

If the owner wants the question closed on the bot's own data, the journal already holds everything needed. Its
`graduates` table is every graduation the stream reports with its 5-minute price: Mayhem coins fall to ~0 at once,
and a USDC pool is not the canonical SOL pool. The shadow book gives the rule's daily jackpot rate and mean a buy.
Register before Nov 1 (UTC days Nov 1 - Dec 30, 60 days, read once):

- H1 (the link): the market proxy (2x+ at g+300 s, every SOL non-Mayhem graduate of the day) correlates positively
  with the rule's same-day jackpot rate; one-sided p < 0.05 on the 60 days.
- H2 (the one lead): pump.fun's revenue on d-1 vs its prior week predicts a lower rule mean a buy on d; one-sided p
  < 0.025 (Newey-West, lag 7).
- Act only if H2 holds AND the forecast's correlation with the rule's daily mean a buy is 0.5 or more (the lower
  95% bound at least 0.3). That is the size at which section 6 says skipping or sizing pays at all. Otherwise the
  question is closed. H1 alone changes nothing in trading. It tells whether market-wide data can stand in for the
  bot's own days in future studies.

## Caveats

- 30 coins a day makes each day's proxy noisy (reliability 0.27). The NO covers drivers as large as ~60% of the
  days' own spread, not small ones. Section 6 is why small ones don't matter.
- The panel covers graduates, not the rule's buys. The rule's coins are graduates that climbed through 85% while
  the scanner watched (median entry 0.89x). Its day effect did not visibly match the market's, so a driver that
  moved the market's days might still not move the rule's, and vice versa. F's 13 days can't test drivers of
  the rule's days directly.
- The main migration wallet signs ~3 in 4 migrations; the sample assumes which wallet signs is unrelated to how the
  coin trades after graduation.
- The Mayhem flag and the quote currency are read now from each curve and transaction (not prices; nothing after
  the cut). Launches a day are estimated from six ~45-minute windows a day, and SOL's and BTC's days are UTC.
- DefiLlama's API returns its whole series. The download keeps only days before Oct 17, and one exploratory call
  printed later revenue values to this session's screen; no pump.fun coin price after the cut was requested.
- Two choices changed before the final data, both recorded in the script's docstring: weekday uses a one-way F
  test (the HAC Wald was unstable at 36 days), and the stopping rule was fixed after GeckoTerminal's limits showed.
