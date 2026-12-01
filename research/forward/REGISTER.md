# Forward (paper) tests: the register (Dec 1, 2026)

Five no-money forward tests, registered on Dec 1, 2026 (UTC) under the owner's standing yes for beneficial paper
tests. For each: the rule (frozen), what had to change to run it forward, the data, the read dates, the bar, the
power, stop rules, and what a pass or a fail would mean. The read scripts are committed with this file and must not
change; how to run each read is in [README.md](README.md).

**Plain-English summary (for the owner).** Nothing to do now. Each test reads itself from public data on fixed
dates; nothing runs daily except one small monthly recorder for the fund test (CEF). Honest odds of a clear answer
at the final read, if the past edge is real: SHORTNEW about 4 in 5 (in 4 years; but two independent checks
failed, so expect a fail, probably stopped early), STAKEROUTE about 9 in 10 (6 months,
but the prize is tiny: ~0.01 SOL on 10 SOL), USHOURS about 1 in 20 (it cannot really be tested in a year), TREND
about 4 in 5 for the volatility rule and 1 in 3 for the 200-day line (7 years), CEF about 4 in 5 (10 years).

**Sixth test, added later on Dec 1 (section 6): MOMLS**, buying the 5 strongest and shorting the 5 weakest of the
20 most traded Binance perps each week. Honest odds of a pass at its final read (2 years): about 1 in 5 even if the
past edge is real; expect a fail, quite possibly stopped at the first read in Dec 2027.

## Rules for every read (fixed now)

1. **Registered before any forward data existed.** Every window starts on or after 2026-12-01 00:00 UTC, and nothing
   dated Dec 1, 2026 or later was read: every validation ran on windows that end by Nov 30, 2026. The CEF recorder's
   first snapshot (data to Nov 30, 2026; prices and NAVs only, no return computed) is look-back for the first
   decision (Dec 31, 2026).
2. **Frozen scripts.** Each read script refuses to run before its read date and uses a fixed data end, so running it
   later gives the same answer. Their SHA-256 hashes are in README.md. Any change, even a bug fix, is an amendment:
   logged in the table at the end of this file (and in research/EXPOSURE_LOG.md's Amendments) with "before any of its
   data was read?", before the read it affects.
3. **Interim reads are for monitoring only.** A test may claim a pass early only if every part of its bar is met at
   P < 0.001 (0.001 replaces each 0.05 or 0.025). Otherwise an interim read says "no early claim" and the test goes on,
   unless a stop rule says to stop (a stop is a fail). The final read is the verdict, pass or fail, and is not re-run
   with other settings.
4. **Do not peek.** Running a read before its date, or computing any of its numbers another way, is an exposure: log
   it in research/EXPOSURE_LOG.md the same day.
5. **One bar per test.** Each test has its own one-sided bar (0.05 unless stated). Five tests are registered
   together: if all five rules were worthless, the chance of at least one false pass is about 23%. So a single pass
   means "worth a closer look", not proof, and no money moves without the owner's yes.
6. **Blinding (must keep).** SHORTNEW never prices a pump.fun token, decided by name and address before any price is
   requested, and never prices a listing first traded Oct 17 - Nov 30, 2026. Nothing here touches the owner's bot,
   its journal or research/shadow*. Tickers that contain an AI model's name are masked in every output by the scripts.
7. **Sources.** Public and keyless only, gently: data.binance.vision and data-api.binance.vision (about one request a
   second), Nasdaq via curl (at least 2 s apart), Yahoo's chart API only where nothing else has the data (5 minutes'
   wait after a 429), the US Treasury's bill-rate CSV, Jito's and Kamino's public APIs, CoinGecko's coin list (names
   and addresses), the Ken French data library. Generic User-Agent "research-script"; never changed to get around a
   limit. Raw downloads go to the scratchpad, never into the repository.

---

## 1. SHORTNEW: short a new Binance listing's perpetual for 7 days

**Source.** research/quant/round8/shortnew test 1 (the one rule that passed: 168 shorts, +7.2% a short, P 0.0085),
round8/leads_sens (with ACT and PNUT: 170 shorts, +6.5%, P 0.016; ~220-240 shorts for 80% power),
round8/review_leads (fix the design first: rule in writing, pump.fun stated, enough trades, stop rules), round8/shortpop
(on Upbit/Coinbase listings the same short made +1.1%: the effect, if real, is specific to brand-new Binance tokens).

**The rule (frozen, unchanged).** For each new Binance spot listing: D = the coin's first Binance day (its USDT pair's
first day; no other pair of that coin traded earlier). Its USD-M perpetual is base + USDT, or with a 1000, 1000000, 1M
or 10000 prefix. P = the first day of the perp's last run of daily candles (gaps over 7 days split runs) that starts
by D + 30. **Short at the close (00:00 UTC) of day E = max(D + 1, P + 1)**, only if E <= D + 30, the perp has a close
at E, and that close is within 10% of the spot close x the multiplier. 1x, isolated margin. **Cover at the close of
E + 7**, or earlier: a wipe-out when a day's open or high reaches (2 + funding received - entry cost) / 1.05 of the
entry (about 1.9x; -100% of the margin), or the perp's last close if it is delisted. Costs: 0.05% fee a side plus
slippage by the perp's median daily volume over the 30 days before (0.02-0.25%; doubled in the perp's first 7 days;
forced exits twice the bucket, floor 0.25%). Funding received or paid at every settlement. Code: shortnew's
engine.py, copied unchanged.

**Changes needed to run it forward (stated and justified).**
- *The listing list.* shortnew used round 6's hand-made list (to Oct 16, 2026). Forward, an automatic finder applies
  round 6's rules: every USDT spot pair on data.binance.vision or in Binance's exchangeInfo; first day = its first
  daily file's date (file names only: no price is read to find listings); excluded: stablecoins, fiat, pegged,
  wrapped, staked, leveraged and tokenized-stock tokens (round 6's lists, copied verbatim), coins with an earlier
  Binance pair in any quote, and renames or swaps by round 6's price check (the new pair's first price equals an
  ended pair's last price x a power of 10, within 5%), counted only for a pair that stopped trading 0-3 days before
  D. Round 6 used that check as a flag and decided by hand from announcements; a 30-day window flagged 23 of 2025's
  89 real listings by chance (delistings come in batches), while every real 2025 rename ended 1-3 days before its
  successor started, so the window was set to 0-3 days on 2025's names, dates and first prices only (no returns).
  A swap at another ratio (MKR to SKY, 1:24,000) is not caught.
- *pump.fun, automatic and conservative.* shortnew decided by hand from CoinGecko names (uncertain = out). Forward: a
  listing is out if its ticker is in shortnew's blinding.json or if any CoinGecko coin with that ticker has a Solana
  mint ending in "pump". Decided before any price of the coin is requested; such coins are never downloaded. This
  drops some real non-pump listings that share a ticker (7 of 2025's 89 listings, 8%); the edge is claimed only for
  the rest.
- *Null coins.* shortnew's pool rule (10 established perps a month, 12+ months of funding files, not stablecoins,
  indexes or pump.fun, not a listing coin within 365 days; seed 20261130 + month number). shortnew's hand decisions
  stand for every base it checked; a perp base new since Nov 2026 is out if its ticker is shared with a pump-mint coin.
  Listing days for the 365-day rule: shortnew's listings.csv plus every listing the finder sees from Oct 17, 2026.
- *Data end.* Funding is published as monthly files, so each read uses data through the last day of a complete month
  (Nov 30), run on or after Dec 10. A trade counts if its 7-day exit falls on or before that day.
- *T-bills.* shortnew's tbill_daily, with its date index extended past 2026 (otherwise later T-bills would read 0).
- *Window.* The brief said "perps whose first trading day is on or after 2026-12-01". The frozen rule is keyed on
  the spot listing day D, and 73 of shortnew's 168 shorts had a perp before the spot listing (pre-market). So the
  window is **listings with D on or after 2026-12-01** (every entry is then on or after Dec 2, 2026); a perp that
  started trading before Dec 1 still counts if its coin's spot listing is in the window.

**Pump.fun and the review's question (S1), in writing:** pump.fun-born listings are not traded and not recorded.
The edge is claimed only for new Binance listings that are not pump.fun tokens (or share a ticker with one).

**Reads.** Interim 1: data to 2027-11-30, run from 2027-12-10. Interim 2: to 2028-11-30, from 2028-12-10. Interim 3:
to 2029-11-30, from 2029-12-10. **Final: data to 2030-11-30 (listings Dec 2026 - Nov 2030), run from 2030-12-10.**

**The bar (shortnew's, at 0.05 for one forward test).** All of: at least 30 shorts; mean net return per short minus
T-bills over the same days > 0 with P < 0.05; mean (short - random-shorts null) > 0 with P < 0.05; and fewer than 5%
of 10,000 random null paths (one null coin per short) as good (the uncentred position). P = block bootstrap over
listing months, 10,000 draws, seed 20261130 (shortnew's study.py). Every wipe-out counts at -100%.

**Expect about zero (said plainly).** Two independent checks of this rule have failed since it passed:
round8/shortpop (the same short after Upbit and Coinbase listings: +1.1% a short, P 0.35) and round8/shortxv (the
same short on 71 brand-new OKX and Hyperliquid listings: -4.2% a short, P 0.77, 1 wipe-out in 9). So shortnew's pass
now looks like a Binance-only quirk or luck. The test stays registered because it costs nothing and the forward read
is the honest final answer; the most likely outcome is a fail, ended early by the futility stop below.

**Stop rules (fixed now; checked at every interim read from the first, Dec 2027; a stop ends the test as a fail).**
(a) **Futility: 60 or more shorts and a mean return per short after costs and funding of 0 or less**; (b) 100 or more
shorts and no gain over T-bills; (c) more than 10% of shorts wiped out after 60 or more; (d) the paper account (10% of
the account per short, shorts may overlap: shortnew's context.py sizing, from $2,000) below $1,400. At ~4 kept
listings a month the first interim read should have about 53 shorts, so (a) applies from the first read if it
holds 60 or more, else from the second (about 106).

**Power at the final read (shortnew/power.py).** Drawing whole listing months of shortnew's 168 scored shorts plus
ACT and PNUT (the review's fairer edge: +6.4% a short) and testing both parts of the bar: about 212 shorts are
expected by Nov 2030 (4.8 listings a month in 2023-2026, less the 8% the pump.fun name rule drops), which gives
**80%** power at that edge (230 shorts: 80%, 300: 87%), and 33% if the edge is half as big. With the stop rules, the
whole test passes 77% of the time at that edge (7% wrongly stopped early); if the true edge is zero (what the two
independent checks suggest), it passes 3% of the time and is stopped early by futility 61% of the time. Expected
shorts at the reads: about 53, 106, 159, 212.

**What it means.** Pass: shorting brand-new Binance coins for a week kept paying in new data, so it may be worth a
careful small real test (still the owner's call, with the wipe-out risk). Fail: the 2024-2026 result was luck or has
faded; drop it.

**Script and validation.** research/forward/shortnew/read.py (validate.py, selftest.py, selftest_engine.py,
power.py). Run on 2025's listings (data to Oct 31, 2026), the finder found all 89 of round 6's 2025 listings and all
6 of its hand-decided renames (A, AWE, D, FORM, HEI, S), plus stablecoins and PUMP, correctly left out. It kept 80 of
the 89: 7 dropped by the conservative pump.fun name rule, 2 by the rename rule (EPIC, whose predecessor ERN ended 3
days before at the same price, probably a real rename round 6 missed; STO, probably a chance match). **All 80 shorts
both have match shortnew's trades_score.csv exactly** (return, funding and highest price: largest difference 0.0);
8 random-shorts null means differ by at most 0.0005 (the random coins' volume history before the entry depends on
which months were downloaded). Those 80 made +8.7% a short (shortnew's 89: +10.7%); these years were seen, so this
is a mechanics check, not evidence. Self-tests: shortnew's engine self-test (copied) and the forward parts (blinding
by name, the entry rule, the rename check, the date lock, the name filter).

---

## 2. STAKEROUTE: which liquid-staked SOL earns most, and does the 90-day leader keep leading?

**Source.** research/quant/round8/stakeroute (test 2 passed: one switch JitoSOL -> jupSOL on Dec 2, 2024, +0.17 SOL on
10 SOL over two years; its RESULTS.md proposed this 26-week forward record).

**The rule (frozen, unchanged).** Start with 10 SOL in JitoSOL at 00:00 UTC on Dec 1, 2026. Every Monday 00:00 UTC,
among the big 4 LSTs (JitoSOL, mSOL, bnSOL, jupSOL), move from the holding H to the LST B with the best trailing
90-day yield (V(t) / V(t - 90 days))^(365/90) - 1 if (y_B - y_H) x 90 / 365 > c(H, B), the frozen switch cost
(10 bps; 13 bps out of bnSOL). Marked at value (SOL per token) at the end. Code: stakeroute's sim.py, build_lst.py and
frozen.json, copied unchanged.

**Data.** JitoSOL's value from Jito's public pool stats (TVL / supply), the other LSTs' from Kamino's daily oracle
history (LST / JitoSOL, times Jito's value), as the source; the 90 days before the window as look-back. All 13 LSTs
(and INF from Kamino's GM-Sanctum market) are reported: which route earned the most SOL.

**Changes needed (stated and justified).** (1) The proposal recorded each pool's on-chain value weekly and a live
Jupiter quote per switch; no job runs weekly here, so the values come from the source's own historical sources
(checked against the pools' on-chain state within 1.4 bps) and the switch cost is the frozen one. (2) The proposal's
"no week where the held token's swap price is more than 0.5% under its value" is dropped: no keyless source keeps
real swap prices (round8/lst found DefiLlama's history off by up to 0.7%). (3) The source's block-bootstrap P is
reported but not required: over 26 weeks it is dominated by the one-off 10-bps switch cost in week 1 (on Dec 2025 -
Jun 2026, where the rule did exactly what it should, P was 0.20), while the proposal's own bar has no such test.

**Window and reads.** Dec 1, 2026 00:00 to Jun 1, 2027 00:00 UTC (26 weeks). Interim: data to 2027-03-02, run from
2027-03-09. **Final: data to 2027-06-01, run from 2027-06-08.**

**The bar (the source's proposed paper-test bar plus its random-pick null).** All of: (1) the rule switched and ends
at least 0.003 SOL ahead of holding JitoSOL on 10 SOL (3 bps: twice the 1.4-bps gap between these values and the
pools' own), after the frozen costs; (2) on at least 80% of the decision Mondays whose next 4 weeks lie inside the
window, the 90-day leader of the big 4 earned at least JitoSOL's yield over those 28 days; (3) at most 5% of 2,000
random-pick paths (the same number of switches on random Mondays, each to a random other big-4 LST, seed 12346) end
at least as well. If the rule never switches, the verdict is "NO SWITCH" (stay in JitoSOL; not a pass).

**Power.** On every 26-week window of the source's two years (weekly starts, Dec 2024 - Nov 2026), this bar said
PASS in 75 of 79 (95%), and in 22 of 26 windows starting from Dec 2025 (85%); none had no switch. Caveat: at Nov 30,
2026 jupSOL's 90-day lead over JitoSOL (0.39 points a year) is just under the 0.41 points a switch needs, so the
first Mondays may not switch.

**Stop rules.** None (26 weeks, no money).

**What it means.** Pass: holding the big LST with the best 90-day yield beat JitoSOL again, by about 0.01 SOL on
10 SOL in 6 months (about $1): real but tiny. Fail or no switch: keep JitoSOL; switching is not worth the bother.

**Script and validation.** research/forward/stakeroute/read.py (validate.py, selftest.py, power.py). On the source's
own scored window (Dec 2024 - Nov 2026) read.py gives test 2's numbers exactly (11.51923 vs 11.34941 SOL, one switch
on Dec 2, 2024, P 0.0001, random share 0.0025). Its daily values match the source's lst_daily.csv to < 1e-7 on every
day but the first look-back day (an edge effect, never used). On a 26-week window (Dec 2025 - Jun 2026) fresh data and
the source's committed values give identical results. Self-test: a lasting lead passes, equal yields never switch,
a too-small gap never switches, a lead that reverses fails, one switch costs exactly 0.1%.

---

## 3. USHOURS: BTC long only outside US stock hours, on the perpetual with maker fees

**Source.** research/quant/round8/sessions, point 4 / test V4 (failed on spot: $1,045 vs $6,976 for holding; gross of
fees it would have made $12,729; a fee of 0.03% a side wiped the edge out). The pattern was seen on its scored
years, so only new data can test it.

**The rule (frozen).** Hold a 1x long in Binance's BTCUSDT USD-M perpetual at all times except US stock hours
(Mon-Fri 09:30-16:00 New York time, daylight saving handled, US holidays not removed); out (USDT) during them. As in
the source, the rule trades in cycles from each US close to the next US open inside the window (it starts and ends
in cash). Prices: 30-minute closes (the last trade before each boundary). **Costs: 0.03% a side** (0.02% maker fee +
0.01% slippage: the source's "low" perpetual level). **Funding** paid or received at every settlement while long (a
settlement at the exit instant is not paid, at the entry instant it is). Code: sessions' lib.py (cycles, daily
series, bootstrap, random-hours nulls), copied unchanged; the nulls are extended to include funding.

**Changes needed (stated).** The source scored spot at 0.12% a side; the brief moves it to the perpetual with maker
fees (the only way the rule could pay). The comparison is holding the same perpetual (1x, every funding payment, one
entry and one exit at 0.03%); holding spot BTC is reported as context.

**Window and reads.** Dec 1, 2026 00:00 to Dec 1, 2027 00:00 UTC. Interim: to 2027-06-01, run from 2027-06-08.
**Final: to 2027-12-01, run from 2027-12-08.**

**The bar (the source's V4 bar at 0.05).** All of: higher annual net log return and higher Sharpe than holding the
perpetual, each with P < 0.05 (paired circular block bootstrap of daily returns, 4-week blocks, 20,000 draws, seed
20261134); and both random-hours nulls (the out-of-market block placed at random times in each weekday, anchored and
circular, 20,000 draws each, funding included) with P < 0.05.

**Power (said plainly: no feasible length gives decent power).** Simulated from the seen years (Dec 2022 - Oct 2026,
4-week blocks): at the edge those years showed at these costs (-3.0% a year against holding the perpetual) a one-year
read passes the "beat holding" part 6% of the time (chance level); even at +10% a year, 13%; at +20%, 18%. A one-year
test would need about +75% a year for 80% power, and at +10% a year it would take about 57 years. Expect a fail even
if the effect is real but modest; a pass would be a surprise worth a second look.

**Stop rules.** None (one year, no money).

**What it means.** Pass: skipping US stock hours beat simply holding BTC on the perpetual even after maker fees and
funding. Fail: the US-hours pattern is too small or too unstable to pay for 260 round trips a year; just hold.

**Script and validation.** research/forward/ushours/read.py (validate.py, selftest.py, power.py). On the source's
scored years read.py's data path and the copied engine reproduce V4 exactly (every return, Sharpe, $2,000 and P,
including both random-hours Ps: difference 0.0), and its funding loader reproduces the source's long/short perpetual
extra to 1e-14. The registered rule on those (seen) years: -3.0% a year against holding the perpetual (P 0.57;
Sharpe 0.97 vs 0.91), random-hours P 0.025 and 0.024: a fail, so the maker-fee version was no better in-sample.
Self-test: a planted US-hours effect passes, a random walk fails, costs and funding are counted exactly (the weekday
16:00 UTC settlement falls in US hours and is skipped), and the funding-aware null equals the source's with no funding.

---

## 4. TREND: the 200-day line on SPY and volatility targeting on QQQ ("safer for less")

**Source.** research/quant/round6/trend: volatility targeting on QQQ (21 days, 10%) passed as "safer for less"
(worst fall -14% vs -35%, P 0.0004); the 200-day line on SPY (1993-2026, worst fall -23% vs -55%, P 0.0001) was not
the frozen choice and was named "a candidate to pre-register for a forward test".

**The rules (frozen, unchanged).**
- **A. 200-day line on SPY:** each day, in SPY (total return) if its close is above its 200-day average, else in
  T-bills; signal at a close, trade at the next close; 2 bps a side on the fund and on the T-bill fund.
- **B. Volatility targeting on QQQ:** at each month-end close, weight = min(1, 10% / sqrt(252 x mean of the last 21
  daily squared returns)); traded at the next close and held through the month; the rest in T-bills; 4 bps x the
  change in weight.
Each enters the window in the state its signal says (signals use prices before Dec 1, 2026). Cash: the Ken French
daily risk-free rate to its last day, then the US Treasury's 13-week bill rate (the source's rule). Code: round6/trend's
common.py and rules.py, copied unchanged.

**Data.** Yahoo's chart API for SPY and QQQ closes and dividends (one request each per read: the source's source;
Nasdaq serves no ETF dividends), the Ken French daily factors, the Treasury's bill rates.

**Window and reads.** From Dec 1, 2026. Interim reads 1-6: data to Nov 30 of 2027 ... 2032, each run from Dec 10.
**Final: data to 2033-11-30 (7 years), run from 2033-12-10.** Chosen from the power calculation below.

**The bar (the source's test 2, per rule, at 0.025 = 0.05 split over the two rules).** The rule's worst fall is
smaller than holding's with P = max(P_boot, P_rand) < 0.025, where P_boot is the paired circular block bootstrap
(63-day blocks, 10,000) and P_rand the share of 10,000 random timings with the same time in the market and switches
(month weights shuffled for B) that fall no deeper. Sharpe against holding (test 1) is reported, not required.

**Power (from history: every window of L years starting each quarter; passes at P < 0.025).**

| Rule | 3 years | 4 | 5 | 7 | 10 | 15 |
|---|---|---|---|---|---|---|
| B. Volatility on QQQ (1999-2026) | 26% | 44% | 62% | **79%** | 93% | 100% |
| A. 200-day line on SPY (1994-2026) | 7% | 16% | 21% | **33%** | 45% | 65% |

For B, windows from 2017 on (after its publication) passed more often (5 years: 85% of 20 windows; few windows). **For
A, no feasible length gives decent power**: its smaller fall only shows when a slow crash happens in the window
(2000-02, 2008); a 7-year read has about a 1-in-3 chance. Seven years is the shortest length where B reaches ~80%.

**Stop rules.** None (no money; monitoring reads only).

**What it means.** Pass (B): the volatility rule again kept the falls smaller than holding QQQ, beyond luck: a calmer
ride for less growth, not a richer one. Pass (A): the 200-day line again sidestepped a crash. Fail: no proof that the
smaller falls come from the rule's timing rather than from simply holding less (a fixed 60/40 mix does much the same).

**Script and validation.** research/forward/trend/read.py (validate.py, selftest.py, power.py). On the source's own
periods (the latest 3 years, Dec 2023 - Nov 27, 2026, and after publication: A from Nov 1993, B from Jan 2017)
read.py reproduces round6/trend's results.json exactly for both rules (growth, worst fall, Sharpe, time in, $2,000 and
all four P values: largest difference 0.0). Self-test: the line steps aside in a slow crash, trades a day after the
signal, pays 4 bps a switch and earns the cash rate when out; the volatility weight is exactly 10% / (2% x sqrt 252)
on a steady 2% daily move.

---

## 5. CEF: the 10 widest-discount closed-end funds (round8/cef rule 3), with a monthly recorder

**Source.** research/quant/round8/cef rule 3 (+10% a year over the basket, P 0.002), round8/leads_sens (as traded:
+9.4% over the basket, +4.6% over own NAV; without energy funds +5.5% / +4.1%; ~10 years for 80% power),
round8/review_leads (survivors: half the edge from five funds; record dead funds), round8/deadcef (free data drop a
dead fund's history within weeks, so the survivor question can only be answered going forward).

**The rule (frozen, unchanged; the $2 screen on the price as traded, per leads_sens).** At each month's last trading
day d, among eligible US closed-end funds, buy the 10 with the most negative discount P(d-1) / NAV(d-1) - 1, equal
weight, at d's close; hold to the next month's last trading day. Eligible: price and NAV on d-1 (NAV at most 3
trading days old), price as traded at least $2, at least 126 trading days since the first price, median daily dollar
volume over the 63 trading days to d-1 at least $100,000 with trades on 50+ of them, discount between -60% and +150%,
no unresolved price/NAV scale jump in the last 13 months. Costs a side by volume: 0.10% ($5M+), 0.20% ($1-5M), 0.35%
($250k-1M), 0.50% (less), plus 0.05% slippage, on every traded amount. Funds that stop trading earn their last
return, then T-bills. Code: round8/cef's core.py (engine), copied unchanged.

**The recorder (research/forward/cef/record.py).** Run once a month, a few days after the month ends; it saves every
fund's daily Nasdaq close, volume, NAV and adjusted NAV for the month (plus the 12 days before, so the previous month
end is re-recorded on today's scale), Yahoo's distributions and splits, and one status row per fund, into
snapshots/YYYY-MM.csv, and keeps funds.csv (every fund ever seen, never removed). Universe: round8/cef's 322 funds
plus any listed fund newly matched to a Nasdaq NAV symbol by round8/cef's own rules (copied universe.py). Safe to
re-run (rows already saved are kept). An optional mid-month run (--mid) catches a fund that dies early in a month.
First snapshot: Nov 2026 (Sep 1 - Nov 30, 2026: the look-back for the first decision), recorded Dec 1, 2026,
04:36-05:31 UTC: all 322 funds with daily prices and NAVs (63 days each), 313 with distributions, 5 share splits,
SPY; 21,870 rows, 1.1 MB (later months, about 30 days each, about 0.4 MB). No new fund was matched that day.

**Changes needed (stated).** Data come from the monthly snapshots, not from today's Nasdaq/Yahoo histories: that is
the point (dead funds stay in, prices are as traded). Share splits between snapshots are put on one scale from the
re-recorded overlap days (round8/cef's clean-factor rule); the as-traded price is the one recorded in the month
itself. Distributions are Yahoo's (round8/cef's Amendment 5), recorded monthly. Fund age uses the first price seen
since Apr 1, 2026 (older funds count as old enough). AGG and MUB (rule 2 only) are not recorded.

**Window and reads.** First decision: the last trading day of Dec 2026; holding months from Jan 2027. Read n (n = 1 to
9, interim): holding months Jan 2027 - Dec (2026 + n), run from Jan 20 of 2027 + n. **Final read 10: 120 holding
months, Jan 2027 - Dec 2036, run from 2037-01-20.**

**The bar (round8/cef's, at 0.05).** All of: mean monthly net return minus the equal-weight basket of all eligible
funds > 0 with P < 0.05; minus the held funds' own NAV return > 0 with P < 0.05 (centred circular block bootstrap
over months, 6-month blocks, 10,000 draws, seed 20261130); and fewer than 5% of 2,000 random portfolios from the same
pool (same counts and replacements) as good. Reported alongside (not the bar): the same rule without energy and
infrastructure funds, and SPY.

**Power (round8/leads_sens, P < 0.05 on both the basket and own NAV).** At the edge without energy funds (+5.5% and
+4.1% a year): 32% at 36 months, 46% at 60, **80% at 120**; at the all-funds edge (+9.4% / +4.6%): 36%, 54%, **88%**.
The random-portfolio part mostly repeats the basket part. These assume the past edge holds; it may shrink.

**Stop rules.** None. If a month's snapshot is missed, the read uses what exists (live funds can be re-recorded
later; a fund that died in the gap cannot).

**What it means.** Pass: buying the 10 cheapest closed-end funds beat both the average fund and what the funds
themselves earned, with dead funds counted: the discount edge is real after survivors are fixed. Fail: the past
result was mostly survivors and luck.

**Scripts and validation.** research/forward/cef/record.py, read.py, validate.py, selftest.py. The recorder ran once for
Nov 2026 (above; a second run filled the 3 funds Yahoo had refused). The panel built from that snapshot: no glitches,
the 5 reverse splits put on one scale (Nasdaq adjusts past prices but not past NAVs), no unresolved jump. On Oct 29,
2026 (the day before round8/cef's last decision) the snapshot's 10 widest discounts among funds at $2 or more hold 8
of round8/cef's 10 picks in the same order; the other two (GDL and MXE) trade under the $100,000-a-day screen that
this check could not apply (the snapshot starts Sep 1). Prices and NAVs only: no return was computed. Self-test on
made-up snapshots: the 10 widest eligible discounts are picked ($1.50 and thin funds never), the first month costs
exactly its volume tier, a Nasdaq-style 1-for-5 reverse split makes no fake return or discount jump and reads $3 as
traded, a distribution leaves a 0% total return, a fund that stops trading earns its last return then T-bills, and the
read refuses to run early. The rule-3 engine itself is round8/cef's core.py, unchanged.

---

## 6. MOMLS: 30-day momentum long/short on the 20 most traded Binance perps, rebalanced weekly

Added on Dec 1, 2026 (UTC), after the other five, under the owner's standing yes; it changes none of them (scripts in
commit 95bd749). With six tests registered, if all six rules were worthless the chance of at least one false pass is
about 26%.

**Source.** research/quant/round9/mlquant's 30-day momentum long/short baseline (its monthly top 20 USD-M perps, long
the top fifth and short the bottom fifth by 30-day return, 0.5x a side, rebalanced daily). On Aug 2024 - Nov 2026 it
made +78.6% a year gross, +42.3% at normal costs and +13.3% at doubled costs (worst fall -55%, traded 139x the account
a year, P 0.17 against holding BTC). It was a baseline seen after the fact, not a test, so only new data can test it.
For: round9/cryptorev (momentum at 3-7 days in its 2020-2024 fit years, P 0.009 at 3 days); Liu, Tsyvinski & Wu
(2022), crypto momentum as a published factor. Against: round6/altmom (long-only momentum lost: the whole altcoin
market fell); mlquant's own development months (Jan 2021 - Jul 2024), where the same daily rule made +14% a year
gross but lost 8% a year at normal costs.

**The rule (frozen; read.py's docstring has every detail).** Every Monday 00:00 UTC (t): take the eligible Binance
USD-M USDT perpetuals, keep the 20 with the highest median daily quote volume over the 30 UTC days before t (a day
without a candle counts 0), rank them by their 30-day return (the close at t over the close at t - 30 days; ties by
symbol), and **go long the top 5 and short the bottom 5, each 1/5 of the account (1x gross a side, dollar neutral)**,
at the closes at t. Positions drift with prices during the week; each Monday every position is traded back to its new
target. Eligible (decided from names, file names and file sizes only, before any price is read):
1. USDT perpetuals (no underscore). Base = the symbol without USDT and without a 1000000, 10000, 1000 or 1M prefix.
2. Not a stablecoin, fiat or pegged token (a list, or any base starting or ending with USD); not gold, a commodity, an
   index or another non-crypto contract; not a tokenized stock, ETF or company contract; not a wrapped or staked coin
   (frozen lists in read.py); **not a pump.fun token**: mlquant's and shortnew's lists, and, for a perp first listed
   from Feb 2024 on (pump.fun opened Jan 19, 2024) whose base shortnew did not clear by hand, any base that a
   CoinGecko coin with a Solana address ending in "pump" uses as its ticker (CoinGecko's list as of the read, applied
   to every week of it).
3. Listing age: its first monthly aggTrades archive file is for month(t) - 3 or earlier (60-90 days of history).
4. A perp first listed on or after Dec 1, 2025 (from then on Binance listed stock and commodity perps, which no keyless
   source tells apart from coins by name) counts only if the Binance spot pair base + USDT has a daily candle file
   dated before the first of month(t). So perp-only coins listed from Dec 2025 on are left out.
5. Activity pre-filter: of those, the 150 with the largest monthly aggTrades file for month(t) - 1 (a trade count,
   known when that month ended); only these are ranked by volume.
6. A close at t and at t - 30 days; of two perps on one base, the higher-volume one.

Costs (mlquant's normal costs): on every traded amount, a 0.05% fee (Binance USD-M taker, VIP 0) plus slippage by the
perp's mean daily quote volume over the 30 days before t ($1B or more 0.05%, $200M-1B 0.10%, less 0.20%). Funding:
every real settlement, paid by longs and received by shorts (negative rates the other way), on the position's value
at the previous daily close; a settlement exactly at Monday 00:00 belongs to the week that ends. Cash earns 0. A held
perp without a candle keeps its last close; one that does not trade at the next Monday is closed there at that close
(a delisting). If the account reaches 0 it is wiped out (a fail).

**Changes from the source (stated and justified).**
- **Weekly instead of daily** (the brief): the daily version traded 139x the account a year and costs sank it.
- **Top 5 and bottom 5 at 1x a side** (the brief) instead of the top and bottom fifth (4 of 20) at 0.5x a side: the
  same picks give about twice the source's returns, swings and costs.
- **A weekly top 20** by the 30 days' median volume instead of a monthly one by the previous calendar month, with
  rules 2-5 written so a script applies them to coins listed after today.
- **The bar at normal costs**; the source's bar used doubled costs (reported here as context).

**Data.** data.binance.vision only (Binance's futures API refuses this network): the monthly aggTrades listing (file
names and sizes), monthly daily-candle files (daily files for a month not yet published) and monthly funding files,
only for the months that hold window days or the 30-day look-back; spot daily-candle file names (rule 4); CoinGecko's
coin list (names and addresses, rule 2); the US Treasury's daily bill rates (13-week coupon equivalent, the rate
published the day before). **Note:** on Dec 1, 2026 at about 20:46 UTC the Treasury moved its bill-rate CSVs to
archive files listed in a manifest (`/api/rates/manifest.json`); the older one-file-a-year URL in fwcommon.py now
answers 404. MOMLS reads the new files (the old URL is its fallback); the other tests' scripts are not changed here.

**Window and reads.** Weekly from **Monday 2026-12-07 00:00 UTC** (the first rebalance; its look-back starts
2026-11-06). Interim read 1 (monitoring only): the 51 weeks to 2027-11-29, run from 2027-12-10. **Final: the 103
weeks to 2028-11-27, run from 2028-12-10.** Each read covers the whole weeks that end by Nov 30, so November's
monthly funding files exist by the read date (a read stops with "run later" if they do not). A read takes about 1-2
hours of downloads at one request a second.

**The bar (both parts; P < 0.05 at the final read, P < 0.001 for an early claim at the interim read).**
1. **Beats T-bills:** mean weekly net log return minus the T-bills' > 0 with P < 0.05 (circular block bootstrap of
   the weekly differences, 4-week blocks, 10,000 draws, seed 20261207, centred, one-sided). Reported too: the
   **uncentred position**, the share of resampled means at or below 0.
2. **Beats random long/short picks with the same turnover:** the rule ends above the median of 10,000 random paths
   and fewer than 5% of them end with at least as much money (P = (1 + that count) / 10,001; the share itself is the
   uncentred position). Each random path picks from the same 20 names each Monday, keeps as many names on each side
   as the rule kept, moves as many straight from one side to the other as the rule did, and fills the rest at random
   from names it does not hold (mlquant's same-turnover null, weekly); same weights, costs and funding.
Reported, not required: the gross and doubled-cost results, turnover, costs and funding a year, the worst fall.

**Power (power.py; from the weekly rule's own spread on Jun 2020 - Jul 2024 only, so the lead's seen months stay
out).** The registered rule's weekly net return minus T-bills had a yearly spread (standard deviation) of 73% on those
217 weeks. Test windows were drawn as 4-week blocks of those weeks (jointly with the T-bills and 2,000 of the random
paths), shifted to a chosen edge, and read with the whole bar, the futility stop and early claims (400 windows each).
Edge = the yearly Sharpe ratio of the weekly return over T-bills; the lead's own is about 0.48 (+42.3% a year at a
Sharpe of 0.54 with cash at 0, T-bills +4.1%).

| Edge | 1 year | 2 years | 3 years | 4 years | 5 years |
|---|---|---|---|---|---|
| The lead's own (0.48) | 16% | **19%** | 21% | 24% | 27% |
| Half the lead's (0.24) | 10% | 11% | 9% | 10% | 13% |
| The weekly rule's own before Aug 2024 (0.11) | 6% | 10% | 7% | 6% | 7% |
| None (0: the false-pass rate) | 7% | 6% | 6% | 4% | 5% |

**Said plainly: the lead's own edge gives under 50% power even at 3 years (21%), so the test is registered at 2 years,
as the brief asked.** At that edge 80% power would take about 27 years. The futility stop ends it at the first read
about 30% of the time even at the lead's edge, and about half the time if there is no edge.

**Stop rules (checked at the interim read).** (a) **Futility:** if the cumulative return after costs and funding is
at or below the T-bills' over the same weeks, the test ends as a fail. (b) A wiped-out account ends it as a fail.

**What it means.** Pass: buying the 5 strongest and shorting the 5 weakest big perps each week kept paying on new
data after costs and funding, beyond random picks: worth a closer look (still the owner's call; it would need a
futures account that can short, 10 positions and 2x gross exposure; Binance futures are not open everywhere). Fail:
the Aug 2024 - Nov 2026 result was luck or has faded; drop it.

**Script and validation.** research/forward/momls/read.py (selftest.py, validate.py, power.py; results in
validation.json and power.json). Every validation window ends by Aug 1, 2024; read.py refuses historical windows past
that day and every read before its date.
- *The source's numbers.* read.py's engine, cost model and data path rebuild mlquant's daily 30-day momentum baseline
  on its development months (decisions Jan 2021 - Jul 2024) to rounding: gross +14.05% a year vs TABLES.md's +14.0%
  ($3,204 vs $3,196), normal costs -8.34% vs -8.3% ($1,464 vs $1,463), doubled -26.4% vs -26.3% ($668 vs $669);
  Sharpe, worst fall, turnover (142.5 vs 142), costs and funding all within rounding. The small gaps come from
  mlquant's 4-hour candles and the Aug 1, 2024 00:00 settlement, left out so no file from the lead's months is read.
- *The registered rule on Jun 1, 2020 - Jul 29, 2024 (217 weeks).* Always 20 names (BTC, ETH and BNB every week);
  89% overlap with mlquant's monthly top 20 (lowest 55%); the 150-name pre-filter's worst member rank 133 (beyond 100
  in 5 weeks); ICP's 5 missing funding months count 0. $2,000 became $3,133 at normal costs (+11.4% a year; gross
  +30.5%, doubled costs -5.1%), worst fall -69%, turnover 98x the account a year, costs 16% a year, funding received
  13% a year; T-bills $2,220; random picks' median $550. **P vs T-bills 0.40 (uncentred 0.40), P vs random 0.063:
  it would have failed the bar.** Those were mlquant's development years (seen before), so this is a mechanics check,
  not evidence.
- *Self-test on made-up data:* the name rules, the pre-filter and rule 4, the picks (one perp per base, ties), exact
  costs and funding signs, drift, a delisting, the random null's turnover, a planted momentum effect passing and a
  random walk failing, the futility stop, both Treasury layouts, the date locks and name masking.

**Departures from the brief (MOMLS).**
1. "Top 20 by trailing volume" is ranked by the 30 days' median daily quote volume after a 150-name trade-count
   pre-filter from the archive's file listing, so a read downloads about 150 perps a month instead of all ~800 (its
   recall was checked above).
2. Rule 4 leaves out perp-only coins listed from Dec 2025 on: it was the only automatic, keyless way found to keep
   Binance's stock and commodity perps (most of the ~310 listings since Dec 2025) out. About 5% of mlquant's scored
   top-20 member-months were perp-only coins; only 5 of its 560 (under 1%) were coins listed from Dec 2025 on, which
   rule 4 now leaves out.
3. The bar uses normal costs (the source's bar doubled them; reported).
4. Reads cover the whole weeks that end by Nov 30 (51 and 103 weeks) so they run on Dec 10 with the other tests; power
   was computed at 52 and 104 weeks.
5. T-bills come from the Treasury's new archive files (the site changed today), with the old URL as a fallback.
6. Part 2 of the bar also needs the rule above the random median, and its uncentred position is the share of random
   paths at least as good (the same number as its P, give or take one path).

---

## Departures from the brief

1. **A fifth test (CEF) with a monthly recorder**, added at the lead's request during the work (the owner's standing
   yes covers it). The recorder saves each month's daily prices, NAVs and volumes, not only month-end values, because
   rule 3 needs the day-before price and NAV, a 63-day volume screen and distributions; a month is about 0.4 MB
   (the first, with three months of look-back, 1.1 MB).
   Distributions come from Yahoo (Nasdaq serves none for NYSE funds), so the recorder uses Yahoo monthly; when Yahoo
   is busy, a second run the same day fills the gaps.
2. **SHORTNEW's window is keyed on the spot listing day**, not on the perp's first day (the frozen rule is keyed on
   the spot listing; 73 of its 168 shorts had a perp before the spot listing). Its listing list is found by a script
   with round 6's rules (renames only by the price check), and pump.fun is decided automatically and conservatively.
3. **STAKEROUTE's bar** is the source's own proposed paper bar plus its random-pick null, without the bootstrap
   (dominated by the week-1 switch cost over 26 weeks) and without the swap-price check (no keyless history); switch
   costs are the frozen ones, not live quotes.
4. **USHOURS** is compared with holding the same perpetual (funding counted on both sides); spot is context.
5. **TREND's final read is at 7 years**, not 3-5: the shortest length where the volatility rule reaches ~80% power;
   the 200-day line has no feasible length with decent power (said above). Each rule's bar is 0.025 (0.05 split).
6. **Bars at 0.05** (0.025 for TREND's two rules) instead of the source studies' 0.01: each source used 0.05 divided
   by its number of variants; each forward test registers one rule (two for TREND). Interim early claims need
   P < 0.001.
7. **CEF power is taken from round8/leads_sens** (its simulation of exactly this bar), not recomputed.

## Amendments

| When (UTC) | Test | Change | Before any of its data was read? |
|---|---|---|---|
| Dec 1, 2026, ~21:30 | CEF, SHORTNEW, TREND (shared fwcommon.py; trend/read.py) | Amendment 1: the T-bill SOURCE only. The Treasury redesigned its site on Dec 1 (~20:46 UTC) and the old per-year bill-rate CSV URL now answers 404; `fwcommon.treasury_year_csv` reads the same rates from the archive files listed in its manifest (`/api/rates/manifest.json`), cut to each year and written in the old layout, with the old URL as the fallback. No rule, window, bar or read date changed. Checked: 2019, 2024 and 2026 parse (250, 250, 229 rows); every forward selftest passes. New hashes in README.md. | Yes: no forward window has data yet; nothing was read. |
