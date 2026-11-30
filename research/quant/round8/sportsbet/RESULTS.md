# Sports "value betting" against Pinnacle: results (Nov 30, 2026)

## The answer

> **Read this first.** Betting is gambling, not investing: the bookmaker sets the prices and keeps a margin. Bookmakers
> limit or close accounts that win, often within weeks or months. Sports betting is illegal or restricted in many
> places, so check the law where you live before anything else. It can be addictive; if betting stops being fun,
> national gambling help services are free and confidential. Nothing here was bet and no account was opened: this is
> a study of old odds.

1. **One of the five versions passed the bar, on paper.** The rule: bet when the best of ~35 bookmakers' last
   odds before kick-off beat Pinnacle's fair odds (its cut removed) by more than 0.5%, with "quarter Kelly" stakes
   (bigger stakes on surer, bigger edges). On seasons it was not tuned on (Aug 2020 - Jan 2026, 40,631 bets) it made
   **+2.9% of the money staked**. P = 0.0016 (the bar was 0.01), and it beat betting random outcomes of the same
   matches (P = 0.028). The same bets at equal stakes made only **+0.4%** and failed.
2. **The edge was on ordinary prices, not long shots.** Bets at odds 1.5 to 3 made about **+3% each**, just what
   Pinnacle's prices predicted. Bets at odds of 5 or more "should" have made +5% to +9% and **lost 3% to 18%**. Kelly
   stakes put little on long shots, so they kept the good part.
3. **It needs ~160 bets a week, and bookmakers stop winners.** In the famous study behind it, the authors made
   **+8.5% on 265 real $50 bets**; within a few months bookmakers cut their stakes to **$1.25 - $24**. This rule
   places 265 bets in **under 2 weeks**. In Britain, 47% of restricted accounts were winners, against 25% of all
   accounts.
4. **The money is small and bumpy.** With $2,000 (about **$8 a bet**), the average was **+$36 a week**, about
   **+$1,500 a season**. After 3 months there was still a **1 in 4 chance of being behind**; the worst dip was
   **-$1,364**. With $700 (about $3 a bet): **+$13 a week**. Just holding: $2,000 in SPY became **$4,581** over the
   same years, BTC **$16,203**, SOL **$86,342**.
5. **You couldn't really do it, and the data to check it is gone.** It needs accounts at dozens of bookmakers (many
   not open in a given country), a paid live-odds screen, and betting in the last minutes before kick-off. Pinnacle's
   odds vanished from the public files during 2025/26; this season's files have none.

**What it means for the owner.** This is one of the few rules in these studies to clear its bar, and it is not an
investment: it is a betting system that works only while bookmakers let you bet, at prices the old files can't
prove you could have got. The paper numbers say a small, real-looking edge existed at the very best bookmaker price
at kick-off. In real life, ~160 last-minute bets a week across dozens of accounts, for about $36 a week on $2,000,
until the bookmakers cut you off, is a part-time job with gambling risks, not a money machine. And with 100+ tests
run across these studies, one pass at P = 0.0016 could still be luck.

**Next action for you: none.** (Optional: say "test the exchange version" and an agent will check, on past data
only, the same rule with the Betfair Exchange in place of Pinnacle, since only the exchange's prices are still
public.)

---

## 1. The verdict: 5 frozen tests on the scored seasons 2020/21 - 2025/26 (closing odds)

| Test | Bets | Bets a season | Return on stake (90% range) | P | Random picks, same matches: mean, P | Passes? |
|---|---|---|---|---|---|---|
| 1. Kaunitz rule (best odds > 1/(1/average odds - 0.05)) | 1,230 | 205 | +7.37% (+1.7% to +13.1%) | 0.020 | +2.82%, 0.17 | no |
| 2. Best odds vs Pinnacle's fair odds, X = 0.5%, 22 leagues, equal stakes | 40,631 | 6,772 | +0.40% (-1.0% to +1.8%) | 0.32 | -0.54%, 0.11 | no |
| 3. The same, top-5 leagues only | 13,526 | 2,254 | -0.17% (-2.4% to +2.0%) | 0.55 | +0.41%, 0.67 | no |
| **4. Test 2's bets, quarter-Kelly stakes** | **40,631** | **6,772** | **+2.85% (+1.4% to +4.4%)** | **0.0016** | **+0.44%, 0.028** | **yes** |
| 5. Short favourites (Pinnacle odds <= 1.40) at Pinnacle's own price | 3,739 | 623 | -0.45% (-2.0% to +1.1%) | 0.69 | -11.82%, 0.0005 | no |

The bar (fixed before scoring): return on stake above 0 with P < 0.05 / 5 = 0.01 (bootstrap over calendar weeks)
AND better than betting a random outcome of the same matches at the same price and stake (P < 0.05). X = 0.5% and
T = 1.40 were picked on 2012/13 - 2019/20 and committed before scoring (`frozen.json`, commit d617572). Tests 2-5
need Pinnacle's odds, which the files carry only until Oct 18 2025 - Jan 14 2026 (by league), so their 2025/26 is
partial; test 1 uses the whole season.

How to read the other columns:
- **Kaunitz (test 1)** made +7.4%, but random picks in the same matches made +2.8% too: its matches are ones where
  one bookmaker's price on every outcome is far above the rest, which looks more like stale or wrong quotes than
  skill. P = 0.020 misses the bar.
- **Favourites (test 5)** show the famous bias is real: random picks at Pinnacle's prices lost 11.8%, short
  favourites lost only 0.45%. But that is still a loss after Pinnacle's cut. At the best price instead of Pinnacle's
  the same favourites made +2.4% (descriptive), which is test 4's story again.
- **Top-5 leagues (test 3)** did worst: the biggest leagues have the sharpest prices.

### Each season (return on stake; bets in brackets)

| Test | 2020/21 | 2021/22 | 2022/23 | 2023/24 | 2024/25 | 2025/26 (to Jan) |
|---|---|---|---|---|---|---|
| 1. Kaunitz | +11.2% (150) | +1.3% (409) | +12.7% (224) | -6.0% (228) | +20.0% (113) | +29.2% (106, whole season) |
| 2. Pinnacle, equal stakes | +0.5% (8,074) | -0.2% (9,858) | +3.2% (8,035) | +0.3% (7,370) | -0.2% (5,767) | -8.5% (1,527) |
| 3. Top-5 | +2.9% (2,807) | +1.1% (3,238) | +3.9% (2,762) | -4.1% (2,416) | -2.9% (1,850) | -21.1% (453) |
| **4. Quarter Kelly** | **+1.5%** | **+2.1%** | **+8.7%** | **+1.8%** | **+3.2%** | **-8.7%** |
| 5. Favourites | -4.0% (592) | +0.1% (683) | +1.5% (688) | -0.7% (805) | -0.6% (727) | +2.7% (244) |

Kelly made money in 5 of 6 seasons, but the most recent (partial) season lost 8.7%. Without its best season
(2022/23) it made +1.5%.

## 2. Where test 4's money came from (checks chosen after seeing the results; no verdicts)

These were added after the scores were seen (PLAN.md amendment, 21:30), to see whether the pass rests on something
fragile. They can't change the verdict.

| Bets (test 2's, scored seasons) | Bets | Won | Pinnacle said (equal stakes) | Actual, equal stakes | Actual, Kelly (P) | Share of the Kelly money |
|---|---|---|---|---|---|---|
| odds 1.0-1.5 | 622 | 78% | +2.1% | +6.1% | +2.2% (0.27) | 6% |
| odds 1.5-2 | 2,587 | 58% | +2.7% | +3.3% | +6.1% (0.0015) | 14% |
| odds 2-3 | 7,323 | 42% | +3.3% | +3.1% | +5.9% (0.0022) | 27% |
| odds 3-5 | 21,023 | 28% | +3.3% | +1.9% | +1.9% (0.083) | 41% |
| odds 5-10 | 7,080 | 15% | +5.3% | -3.3% | -2.3% (0.72) | 11% |
| odds 10+ | 1,996 | 6% | +8.8% | -17.9% | -11.7% (0.89) | 2% |

- **Pinnacle's fair prices were right up to odds of about 3 and wrong for long shots.** Removing Pinnacle's cut in
  proportion to each price (the usual simple method, frozen in the plan) leaves long shots looking likelier than they
  are, so their "edges" are mostly an illusion. Kelly stakes divide by (odds - 1), so they bet little there.
- **Not just a few suspicious prices.** The 1% largest Kelly stakes (407 bets, odds ~1.85, "edge" ~10%) carried 8% of
  the money and 36% of the profit; without them Kelly made +2.0% (P = 0.012). Keeping only edges up to 5% (the most
  believable prices): +2.6% (P = 0.0005).
- **It also held on the fit seasons:** Kelly beat equal stakes on Friday prices 2012/13 - 2019/20 (+4.9% against
  +2.2%) and on 2019/20 closing prices (+9.9% against +7.3%).
- **Earlier in the week it didn't hold up.** The same rule on Friday/Tuesday prices in the scored seasons: equal
  stakes -2.1%, Kelly +1.0% (P = 0.24), although Pinnacle's closing prices said those Kelly bets were worth +3.0%.
  The edge, such as it is, lives in the last minutes before kick-off.

## 3. Risk and money (scored seasons)

| Test | Won | Mean odds | Pinnacle said | Actual | Same bets at average odds | Worst losing run | Worst dip |
|---|---|---|---|---|---|---|---|
| 1. Kaunitz | 50.6% | 2.38 | +9.07% | +7.37% | -6.58% | 8 | 28 stakes |
| 2. Pinnacle, equal stakes | 29.9% | 4.40 | +3.87% | +0.40% | -7.65% | 32 | 235 stakes |
| 3. Top-5 | 28.6% | 4.74 | +4.00% | -0.17% | -7.61% | 31 | 258 stakes |
| 4. Quarter Kelly | 29.9% | 4.40 | +5.92% | +2.85% | -6.19% | 32 | 0.68 x the bankroll |
| 5. Favourites | 78.6% | 1.27 | -3.69% | -0.45% | -1.04% | 4 | 34 stakes |

- **At an ordinary bookmaker's price it all loses.** The same bets at the market's average odds lost 6-8% (tests
  1-4). Any edge exists only at the single best price of the moment.
- **Equal stakes of 1% would have gone broke.** Test 2 at $20 a bet on $2,000: +$3,232 in the end, but on the way
  it fell **$4,697** below its high, more than the whole bankroll. Too many bets for 1% stakes.

**Quarter Kelly with dollars (test 4), stakes from a fixed bankroll (no compounding):**

| Bankroll | Typical stake | Staked a week | Profit a week | A season | After 3 months (13 betting weeks): average (90% range), chance of being behind | After 52 betting weeks | Worst dip |
|---|---|---|---|---|---|---|---|
| $700 | $2.76 | $446 | +$13 | +$532 | +$165 (-$199 to +$575), 25% | +$658 (-$89 to +$1,451), 8% | -$477 |
| $2,000 | $7.87 | $1,275 | +$36 | +$1,520 | +$481 (-$566 to +$1,637), 24% | +$1,892 (-$233 to +$4,158), 7% | -$1,364 |

Letting the stakes grow with the bankroll (true Kelly) turns $2,000 into $67,952 on paper (worst fall -46%), but by
then each bet would be ~$250, ten to two hundred times the limits bookmakers put on winners. That figure is not
reachable.

## 4. How fast the bookmakers stop it

| Source | What it says |
|---|---|
| Kaunitz, Zhong & Kreiner (2017) | Backtest 2005-2015: 56,435 bets, +3.5%. Paper trading: 407 bets, +5.5%. Real money: 265 bets of $50 over 5 months, +8.5% ($957.50). "A few months after we began to place bets with actual money bookmakers started to severely limit our accounts": stakes capped at $1.25 (Sportingbet), $10.45 (Betway), $11.11 (Interwetten) and about $24 (William Hill). About 30% of the odds their screen showed had already changed at the bookmaker. |
| UK Gambling Commission, Jul 2025 (2024 data, 14.9 million active accounts) | 4.31% of accounts restricted. 46.78% of restricted accounts were in profit, against 25.42% of all accounts. The commonest tool is "stake factoring": of those accounts, 36% were cut to 1-9% of normal stakes and 22% to 1% or less (as reported). |
| Racing Post Big Punting Survey, Feb 2025 (~10,000 bettors) | 31.9% had at least one account restricted in the last 12 months; 43.6% ever. |

No public source gives a number of bets before a limit. The one documented case: a few months, at about 13 bets a
week. **This rule bets ~160 times a week**, so it reaches the paper's 265 bets in 1.6 weeks (test 1: 58 weeks; test
5: 18 weeks). If limits come after about 3 months, the $2,000 would have made about **+$480 on average (1 in 4
chance of being behind)** before stakes shrink to a few dollars. And the best prices come mostly from the "soft"
bookmakers, the kind that restricts winners.

## 5. Compared with holding SPY, BTC, SOL, staking SOL and the memecoin rule ($2,000)

| Option | Aug 2020 - Jan 14, 2026 (the betting window) | Aug 2020 - May 2026 | Worst fall |
|---|---|---|---|
| SPY (with dividends) | $4,581 (+16% a year) | $5,034 (+17% a year) | -24% |
| BTC | $16,203 (+47% a year) | $12,102 (+36% a year) | -77% |
| SOL (from Aug 11, 2020) | $86,342 (+99% a year) | $49,283 (+73% a year) | -96% |
| SOL staked (~5% a year more) | $112,679 | $65,504 | -96% |
| Test 4, quarter Kelly on a fixed $2,000, no limits | $11,122 (+$9,122 profit) | - | -$1,364 |
| The memecoin rule | about -5% a trade | | |

The betting figure assumes every best price was there, no limits for 5.5 years and ~160 bets a week; holding
needs one click. SOL from $3.30 in August 2020 is a once-in-a-decade start date, so its row flatters holding too. Even
so, on paper the betting rule beat SPY and lost to BTC and SOL.

## 6. What it would take in practice with $700 - $2,000 (no country assumed)

- **Accounts at many bookmakers.** The best price moves between ~35 books (the files count 35-37 a match where they
  say, to 2018/19); Kaunitz et al. used 32. Many are not licensed in a given country; using them may be illegal.
  $2,000 split across 10-20 books is $100-200 each.
- **A live odds screen with the sharp price.** Paid odds-comparison services; Pinnacle itself does not take
  customers from many countries, and its odds are no longer in the free files.
- **Betting in the last minutes before kick-off.** The edge was at closing prices, ~160 bets a week, many at the
  same kick-off time (Saturday afternoons). The Friday version did not hold up.
- **Costs the study ignores:** deposit and withdrawal fees, currency conversion, and taxes on winnings in some
  countries. At +2.9% of turnover, a 1% fee on money moved in and out matters.
- **Then the limits** (section 4), usually within weeks to months.

## 7. A forward paper test, if the owner ever wants one (proposal only; nothing built)

> Again: this is gambling. A paper test places no bets. Bookmakers limit winners, betting is illegal or restricted
> in many places, and it can be addictive (national gambling help services are free).

- **The blocker:** the frozen rule needs Pinnacle's closing odds, and the free files stopped carrying them (the
  2026/27 Premier League file's header has no Pinnacle columns; only its header was read). Two ways on: (a) an odds
  service with a key that includes Pinnacle (the owner's choice and the owner's key; agents never ask for keys), or
  (b) a new rule with the Betfair Exchange's closing price as the "sharp" reference. (b) is a different rule, so it
  needs its own historical test first, on 2024/25 - 2025/26 where both prices exist.
- **What to record:** every flagged bet (match, outcome, kick-off, best closing odds and the bookmaker offering it,
  the reference price, the quarter-Kelly fraction, the result), and for a random 30 flagged bets a month, whether
  that bookmaker is open to the owner and still showed the price at kick-off (looked up, never bet).
- **How long:** at least two full seasons (~13,000 bets). Honest power: if the true edge is +2.9%, one season would
  show it only about 1 time in 3, two seasons about 1 time in 2.
- **The bar:** Kelly-staked return on stake above 0 with P < 0.05 (bootstrap over weeks) over the registered period,
  AND the best price really available to the owner in at least 80% of the sampled bets. Even a pass would not remove
  the limits problem. No money before the owner's yes.

## 8. How it was done

- **Data.** football-data.co.uk's 308 main-league files (22 leagues: England 5, Scotland 4, Germany 2, Italy 2,
  Spain 2, France 2, Netherlands, Belgium, Portugal, Turkey, Greece), seasons 2012/13 - 2025/26, about 7,700 matches
  a season. Columns: Pinnacle closing PSCH/PSCD/PSCA (all seasons), market best and average closing MaxC*/AvgC*
  (from 2019/20), and the Friday/Tuesday-afternoon versions PSH..., BbMx/BbAv (to 2018/19), Max/Avg (from 2019/20).
- **The moment of the bet.** Main tests: just before kick-off, at the best closing odds, compared with Pinnacle's
  closing odds at the same moment. Nothing from the future is used. Pinnacle's fair probability of each outcome =
  (1/odds) / (sum of 1/odds over home, draw, away). Edge = best odds x fair probability - 1. A best price more than
  25% above Pinnacle's fair odds was treated as a likely error and skipped (frozen; results without it are in
  TABLES.md, and were a little higher).
- **Fit vs score.** X and T were picked on 2012/13 - 2019/20 by the highest week-clustered t-statistic. The best
  closing odds exist in only one fit season, so X was picked on the Friday prices (same edge definition), the one
  pair present in all 8 fit seasons (X = 0.5%). T = 1.40 was picked on Pinnacle's closing odds. Then the 5 tests
  were scored once on 2020/21 - 2025/26.
- **Statistics.** Return on stake = profit / money staked. P from 10,000 resamples of calendar weeks. Random null:
  2,000 runs betting a random outcome of each bet's match, same price column and stake.

## 9. Honesty

- **Plan first.** PLAN.md and the scripts were committed (56b9598) after only the files' headers and odds-column
  coverage had been read, before any result was opened. X and T were committed (d617572) before scoring. The 5 tests
  were scored once (ace06ee). Amendments are logged in PLAN.md: a reporting change to "bets a week" before scoring,
  SPY's source switched after Yahoo refused, and the post-hoc checks of section 2.
- **What was seen when.** The fit grids (TABLES.md section 4) were seen before scoring: the Friday-price fit was
  positive (+2.2% at X = 0.5%) and 2019/20's closing prices even more so (+7.3%). That is why this test was worth
  scoring, and also a warning: the scored seasons came in far lower (+0.4% equal stakes).
- **k = 5 here, but 100+ across the project.** At P = 0.0016, a fluke this strong turns up about once in 600 tries;
  across all the tests run in these studies, one such fluke is plausible. The fit-season support and the
  odds-band pattern (section 2) make this one look less like luck, but not certainly.
- Section 2 and the descriptive extras were chosen after seeing the results and can't pass anything.

## 10. Limits

- **The files can't show whether a price was really available** to a small account at that moment. The best price is
  the top of ~35 books' last quotes; some will be stale, suspended or void-able errors. This is the biggest doubt,
  and it points against the result.
- The best bookmaker is not named in the files, so the study can't tell which books, or how many accounts, it needs.
- Pinnacle's odds stop during 2025/26, so the scored window for tests 2-5 ends Oct 2025 - Jan 2026 (by league).
- "Closing" odds are as collected by the site's sources; their exact timing is not documented.
- 2020/21 was played mostly without crowds, a known time of mispriced home advantage; it was a middling Kelly season
  (+1.5%).
- Only 1X2 (home/draw/away) markets, 22 European leagues.

## 11. Sources

- football-data.co.uk: data files `https://www.football-data.co.uk/mmz4281/<season>/<league>.csv`; column notes
  https://www.football-data.co.uk/notes.txt (read Nov 30, 2026).
- Kaunitz, L., Zhong, S. & Kreiner, J. (2017), "Beating the bookies with their own numbers - and how the online sports
  betting market is rigged", arXiv:1710.02824, https://arxiv.org/abs/1710.02824 (v2, read Nov 30, 2026).
- UK Gambling Commission, "Commercial restrictions by betting operators" (blog, 23 July 2025),
  https://www.gamblingcommission.gov.uk/blog/post/commercial-restrictions-by-betting-operators
- Racing Post, "Betting account restrictions on the rise as two in five report being limited" (26 Feb 2025),
  https://www.racingpost.com/news/the-big-punting-survey/betting-account-restrictions-on-the-rise-as-two-in-five-report-being-limited-asfxC5q9xYDr
- SPY dividend-adjusted closes: stockanalysis.com (`/api/symbol/e/spy/history`, daily and monthly). BTC and SOL daily
  closes: Binance public data, https://data.binance.vision (BTCUSDT, SOLUSDT).

## 12. Files and rerun

All in `research/quant/round8/sportsbet/`: PLAN.md, RESULTS.md, TABLES.md (every table), fetch.sh, coverage.py and
coverage.json, common.py, selftest.py, train.py with frozen.json and train_results.json, score.py with results.json,
extra.py with extra.json, bench.py with bench.json, report.py.

```
S=<scratch folder>; P=<repo>/.venv/bin/python; cd research/quant/round8/sportsbet
bash fetch.sh $S                      # ~10 min, ~45 MB, about one request a second
$P -I selftest.py
$P -I coverage.py $S/fd coverage.json
$P -I train.py $S/fd                  # fit seasons only -> frozen.json
$P -I score.py $S/fd                  # scored seasons -> results.json
$P -I extra.py $S/fd                  # post-hoc checks -> extra.json
$P -I bench.py $S/bench               # -> bench.json
$P -I report.py                       # -> TABLES.md
```
