# ideas.md: Claude's working memory for this project

Read this first after a context reset or in a new session. Keep it current: update it after every merge, decision
or round of agents (newest facts win; delete what's stale). Ideas.txt is the numbered, owner-facing record of ideas and
verdicts (#1-#355); research/STATUS.md is where the research stands; docs/RUNBOOK.md is the owner's guide. This file is
the short version of all of it plus how we work, and a scratch list of ideas, however small.

Last updated: Nov 15, 2026 (the L99 and E120 build).

## 1. Standing rules from the owner (never break)

- Never print or ask for key values (.env holds the Anthropic key, the Telegram token, Helius, email...). Never ask
  the owner to paste tokens.
- BLINDING: don't open held-out data before its pre-registered test runs. No BOOST-rule outcomes (prices/returns of
  buy-and-sell) on coins triggered or graduated on or after 2026-10-17 00:00 UTC. The #342 reversal rule is never
  evaluated on data after 2026-10-23 00:00 UTC. F (research/shadow_oct16.csv, Oct 2-16) and shadow_oct2.csv are
  already-read exploratory data. Mechanism data (amounts, counts, timings, layouts) is fine.
- Any accidental outcome exposure goes in research/EXPOSURE_LOG.md the same day; any amendment to a registered test
  too (Amendments table), with "before any of its data was read?".
- Smoke-run journals: check mechanics only (the checker plus a warnings grep), never read trade results.
- The owner sends `memebot doctor --net` output only (doctor shows no results in paper since Oct 26), not reports,
  exports or screenshots, until the tests read.
- Push only to `claude/eager-volta-xefnr7`; no PR unless asked. No model identifiers in commits, code or docs.
- Commit messages end with:
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` and
  `Claude-Session: https://claude.ai/code/session_0115TKXpqqazVeySQEAq2vnE`
- Explain things to the owner in plain English (a beginner trader). Since Nov 7 ADHD MODE IS ON for every reply
  (the owner: "im too lazy to read all that"): .claude/skills/i-have-adhd/SKILL.md (MIT, ayghri/i-have-adhd):
  the next action first, numbered steps, 5 items a list at most, where things stand, real time estimates, no
  preamble or closing lines. Off only on "stop adhd mode". Nov 21: never mix phone and PC steps in one ask ("every time you tell me to do a remote telegram command and then a PC only command a angel cries"): prefer Telegram only (/update, then /doctor); if a step needs the PC, put every step at the PC (memebot update, then memebot doctor). Ask before outward-facing or hard-to-undo
  actions. Certification and registered-test changes are the owner's decisions (propose, then build on a yes).
- Outside reviews: ChatGPT ("Astra") used to review; put "Model: Astra" above each ChatGPT prompt and never shorten
  them. Since Oct 26 a Claude agent on Fable plays the reviewer (twelfth and thirteenth reviews). The owner prefers
  Opus for most agents and Fable only for tasks that need its level of complexity. Nov 9: round 6's 20 Fable agents
  used up the week's limit in a day ("cut it back a bit"): a few agents at a time, Fable only where it's needed.

## 2. Where things stand

- Nov 30: ROUND 6'S LP STUDY READ (research/quant/round6/lp/RESULTS.md; plan cb99d18; picks frozen on Feb-Nov 2025 (532d063); Dec 2025 - Nov 2026 scored once; k 5, bar P < 0.01 vs JitoSOL and, for SOL-USDC, also vs a 50/50 SOL/USDC hold): NOTHING PASSED. JitoSOL: 10 SOL -> 10.54. Own +-5% SOL-USDC range (Raydium, hourly bot): 8.57 SOL (13.5 SOL fees vs 18.4 SOL lost to price moves, 11 re-centers a month); result swings -66% to +342% on the pool's unmeasurable crowding. Kamino SOL-USDC vault +40.6% in SOL only because SOL halved (the plain 50/50 hold did +43.5%). JitoSOL-SOL pools +1.4% to +2.6% (half of staking). Non-contender to watch, not money: Raydium's old 0.25% full-range pool beat the 50/50 hold by 19.6 points (P 0.0046 vs 0.0023 needed), 18.8 of them from a Jun-Sep 2026 fee surge. Keep idle SOL in JitoSOL. Notes: the agent (a pre-lesson brief) read ideas.md in full, no post-Oct 17 BOOST outcome used; it overwrote an old scratchpad-root file (results_static.md) from an earlier agent: scratch only, nothing lost from the repo.
- Nov 30 17:09 UTC (the owner's Nov 12 reminder fired): pushed, Telegram only: /update (if not done), `/research paceconfirm` (the weekend test #156's forward check, weeks Nov 16-22 and Nov 23-29; the outage's unscored buys may make it NOT ENOUGH DATA, which isn't kept, so it's free to run now and again later), /doctor ~2 h after the update. Not owed: certification GO (test 3 runs Oct 31 - ~Jan 29, 2027; the owner's Nov 30 /today said "not yet"). A weekend HOLDS only allows proposing a weekend skip (the owner's call).
- Nov 30: ROUND 6'S CRYPTO MOMENTUM + NEW LISTINGS STUDY READ (research/quant/round6/altmom/RESULTS.md; plan 1fbf681 before any price; picks frozen on 2018 - Nov 2023 (ab2bfee); Dec 2023 - Nov 2026 scored once; 586 Binance USDT coins incl. 195 delisted; 39 variants, k 5, bar P < 0.01 vs BTC AND vs random picks): NOTHING PASSED. Top-20 momentum (4 weeks, weekly) $2,000 -> $58 (-69% a year, costs 13% a year); buying the biggest losers -75%; altcoin season -6%; the equal mix of all liquid coins -55% a year (alts fell). New Binance listings: bought an hour after open, held a week, -12.5% a trade (worse than BOOST's ~-5%); the pop is in the first minutes (first trade to next day: median +111%). Near miss: hold BTC only when above its price 4 weeks ago, +21% vs +14% a year, worst -25% vs -52%, P 0.39 (halves if traded a day late). Long-short still ~+1.1% a week before costs, ~0 after. Hold BTC / SOL+staking stays the simple winner. No paper test.
- Nov 30, evening: the owner: "more agents, don't stop until we're profitable (or until you find something big); our weekly limit reset ... lets just max that out". PLAN: keep 6 agents running (the 4-core limit), start the next from the queue (section 5, "Round 7+ queue") as each one hands back; every brief says read only sections 1 and 3 of ideas.md. Anything that passes still needs a registered forward paper test before money (the more we test, the more flukes: each study's own bar stays strict). ROUND 7 launched (research/quant/round7/, Opus, one core each): (1) listings/: Upbit, Binance (and Coinbase) listing announcements, the move by delay 1-300 s, a bot follower on another venue, before vs after (pump.fun coins after Oct 17 excluded); (2) insiders/: copying SEC Form 4 open-market purchases (all, clusters, CEO/CFO, large, Cohen-Malloy-Pomorski opportunistic) vs SPY and a same-sector, same-size null, fit 2004-2018 / score 2019-2026 (never any email in a User-Agent); (3) vaults/: Hyperliquid's HLP and user vaults picked by trailing return (closed vaults counted) vs USDC lending and a random-pick null; (4) unlocks/: token unlocks (sell or short before, by size and recipient), stops if no keyless schedule history exists. Still running from round 6: lp/, altmom/.
- Nov 30: ROUND 6'S TREND STUDY READ (research/quant/round6/trend/RESULTS.md; plan 1db385f before any price; lengths tuned on pre-publication data (French US market from 1927) / crypto before Dec 2023, frozen 0f60c17; scored once; 18 rules x 2 tests, k 36, bar P < 0.0014, each P the larger of a block bootstrap vs holding and a random-timing null with the same time in market and switches): NO RULE BEAT HOLDING ON SHARPE (best P 0.14). One "safer for less": volatility targeting on QQQ (21 days, 10%, no borrowing), 2017-2026 12.9% a year vs 19.6%, worst fall -14% vs -35% (P 0.0004); $2,000 -> $6,640 vs $11,720; a fixed 60/40 QQQ/T-bills ended equal but fell -22%; not on SPY (P 0.02). Faber on SPY since 2007: $10,310 vs $14,750, worst -21% vs -55%, missed random timing (P 0.002). The edge faded after publication (Faber Sharpe 0.56 vs 0.43 before, 0.56 vs 0.55 after); absolute momentum 8.3% vs 13.1% since 2014; GEM 4.4% vs 13.0% since 2015. Crypto Dec 2023 - Nov 2026: BTC 50-day line +30% vs +17% a year, worst -32% vs -53%, P 0.14 (22 switches a year); the tuned 100/200 crossover lost on all three (SOL -14% vs +13.5% staked). Not a finding: the classic 200-day line on SPY (not the frozen 100) cleared the drawdown bar (P 0.0001): a pre-registration candidate only. Minor exposure notes in its PLAN (SPY's daily change Nov 19-27 and a few BTC prices; nothing memecoin). No paper test.
- Nov 30: ROUND 6'S BOTS STUDY READ (research/quant/round6/bots/RESULTS.md; plan 309ca13 before any download; choices frozen 0530dc4; starts Dec 2024 - Nov 2026 scored once; k 18, bar P < 0.0028 vs holding AND a daily-rebalanced 50/50): NONE PASSES (best P 0.08). Binance grids (AI range, arithmetic/geometric), Pionex infinity grid, a 3Commas-style DCA safety-order bot, weekly recurring buy, buy the dip; $1,000, 13 weeks, a bot every Monday, 1-minute fills through by a tick, 0.1% fees. A bot mostly holds less coin: rising 2020-24 every bot trailed holding by 7-46 points a quarter (BTC grid +$43 vs hold +$218); falling test years they lost a bit less than holding but no less than 50/50. Zero fees don't fix grids. DCA bot: all 6 safety orders filled in every test run, worst open bag -$396 (BTC) to -$648 (SOL) on $1,000, fully loaded 57-76% of the time. Lump sum vs 52 weekly buys: lump sum ended higher 55-60% (2020-24 65-75%, since Dec 2024 11-40%); spreading softens bad starts (BTC worst tenth $544 vs $686). No paper test. The agent read ideas.md (CLAUDE.md says so): sections 1 and 3 plus a preview showing a few section-2 mechanism lines; no BOOST outcome after Oct 17 seen by its account (future briefs: read only sections 1 and 3).
- Nov 30 ~15:30 UTC: THE OWNER'S /research night + /today + /doctor (plus Nov 29's busy + doctor again). NIGHT: INSUFFICIENT (2,153 scored buys, 31 qualifying nights, 736 of 2,889 unscored = 25%, over the 5% gate; INSUFFICIENT doesn't use the read). /today: "certification not yet (test 3), warning not fired" (the expected read: nothing to do, paper keeps running) and "cert test 3: 30 days" with NO "6 voided". FOUND: VOIDS keyed test 3's start as 2026-11-02, but it started OCT 31 (doctor counts 20/23/26/30 days on Nov 21/23/26/30 are impossible from Nov 2; on-chain finding began Oct 30), so the owner's Nov 26 void never applied; CORRECTED to 2026-10-31 (days, extension and settings as given; EXPOSURE_LOG Amendments row; the playbook and readiness docs carry a correction; test 3 runs to Jan 29, 2027). /today said night READY while the test said INSUFFICIENT: its night line now counts as the test does (scored buys, the 5% gate). Levels READY by /today (28 of 28 days, 6,989 triggers) has the same 5% gate in its script (INSUFFICIENT costs nothing). Busy 766 of 800 closed (~Dec 1). PC on fca44aa (Nov 29 00:48; 41 behind: the Nov 29 fixes not installed). Doctor: backlog falling 1,026 -> 766 (look buys 74 -> 72); stalls down already (longest 23.1 s, 7 over 5 s, from 32.7 s / 65); journal 1,197 -> 1,256 MB in ~22 h (fast: watch); NEW pump.fun 403s (board 277 of ~15.8k, swap-api 659) with 1,248 scans from the chain (the fallback works); RPC 845k, on course for 860k. ASKED (Telegram only): /update, ~2 h later /doctor (expect "N days voided (scoring outage: 2026-11-21 to ...)", 6 to 9 with the extension), then /research levels.
- Nov 30: the owner: "MORE AGENTS! what else can we test". ROUND 6 (research/quant/round6/), four Opus agents, one core each, public keyless data, plan first, choices frozen before scoring, latest years scored once, nothing built or traded, no memecoin data: (1) trend/: simple trend and risk rules on what a beginner would hold (SPY, QQQ, BTC, ETH, SOL): Faber's 10-month MA, the 200-day MA, absolute and dual momentum, volatility targeting; same gain with smaller crashes? staked SOL's yield counted when out; (2) bots/: the exchanges' grid, infinity-grid, DCA safety-order and buy-the-dip bots on BTC/ETH/SOL 1-minute data vs holding and a rebalanced 50/50; DCA vs lump sum; (3) lp/: providing liquidity with idle SOL (SOL-USDC concentrated pools on Orca/Raydium/Meteora, LST-SOL pairs, Kamino/Meteora vaults) vs staking JitoSOL, in SOL terms; no GeckoTerminal; (4) altmom/: crypto cross-sectional and time-series momentum, reversal, altcoin-season rotation and the Binance new-listing effect vs holding BTC/SOL; every pair first listed on or after Oct 17, 2026 excluded (blinding).
- Nov 30: ROUND 5'S PREDICTION-MARKETS STUDY READ (research/quant/round5/predmarkets/RESULTS.md; plan f0b1ac5 first; the null's hindsight leak fixed on synthetic data before any real price; fit choices committed 7e2f43b; test = markets scheduled to end Dec 2025 - Nov 2026, scored once; k 18, bar P < 0.0028): NOTHING PAYS. 288,879 resolved Polymarket markets ($10k+), a seeded sample of 7,998 with hourly midpoints; costs = today's half-spreads (0.05-1.5 cents), today's taker fee, money locked to resolution. All 5 fit-chosen rules lost on the test year: favourite >= 95c a week out -0.4% a bet (fit +0.7%; lost 1.5% of bets, break-even < 1.1%; one loss erases ~90 wins), against <= 5c long shots -0.8%, drift -3.0%, fade a 30-point jump -0.7% (+13% gross, beats random hours by 7 points, costs take it all), favourites in 'other' -1.5%; every P > 0.5. The favourite-longshot bias was real in 2023-25 (7c contracts won 2.9%) and gone in the test year (7.6%). Kalshi (740 markets, real bid/ask and fee) agrees. Post-hoc only: favourites at 98c+ +0.4% a bet in both periods (1 loss in 621), can't be told from zero. No paper test. ROUND 5 IS CLOSED: news, calendar, ORB, politicians, prediction markets all read; none pays after costs; holding an index fund or staking beat every rule.
- Nov 30: ROUND 5'S POLITICIANS STUDY READ (research/quant/round5/politicians/RESULTS.md; plan cb2a2a3 before any price; data-rules amendment 8072c94 before any table; two code-vs-plan corrections after, verdict unchanged; k 24, bar P < 0.0021 vs SPY AND vs a same-sector, same-size random null): NO EDGE. Copying every disclosed Congress purchase at the open after the filing (16,413 buys, Feb 2014 - Nov 2026; House from the Clerk's 5,722 electronic PDFs, Senate from a mirror to Mar 2021) made +9.5% to +12.4% a year vs SPY +13.5% (1-1.5 points behind at 3-12 months, 4 behind at 1 month); random similar stocks did the same (+9.9-12.5%). Nothing lost to the median 26-day filing delay (-0.25% vs SPY over it); trade-date copying didn't beat SPY either. Nearest miss: 2+ members buying within 30 days, 12-month hold, +3.6% a year over SPY on the fitting years (P 0.0006) but not over the null (P 0.058): a mega-cap tilt (92% in the biggest fifth; QQQ beat SPY by more); scored years +1.7% (P 0.10). No fading: the 1-month copier was behind SPY all 6 years 2014-19. NANC +18.5% a year vs SPY +17.8% since Feb 2023 (fee ~0.75%); KRUZ gone. Gaps: 26% of House reports are paper scans (unread), 15% of trades lack prices (takeovers). No paper test. Round 5: 4 of 5 read, nothing pays; predmarkets still running.
- Nov 30: ROUND 5'S OPENING-RANGE STUDY READ (research/quant/round5/orb/RESULTS.md; plan e0a67aa first, filters frozen 5e2c261, Dec 1 2024 - Nov 25 2026 scored once; k 54, bar P < 0.00093): THE FIRST CANDLE LEANS A LITTLE, NO RULE PAYS. QQQ's 9:30-9:35 candle matched the rest of the day on 53.3% of 4,805 days since 2007 (P 0.00005; 58% in the holdout); SPY 51.9% (short of the bar); BTC/SOL at chance. The published 5-min ORB (Zarattini & Aziz 2023) reproduces on its own years at its zero-slippage costs ($25k -> $182.5k vs their $192.8k), but at our costs (1-2 bps a side) loses ~0.02% a trade on SPY/QQQ (holdout), ~0.01% over the 13 years outside its window, 0.05-0.13% on BTC/SOL; at its 4x leverage it lost 42% since publication. Edge before costs 0.02-0.03% = one round trip. Paper B's 'stocks in play' (Jan 2024 - Mar 2026): +0.17% a trade gross, -0.001% after 5 bps slippage, all in the best 1%. 0 of 20 filters helped (high VIX was a top training pick, the worst holdout). Post-hoc only: follow QQQ's candle with no stop +0.035% a trade since 2007 (P 0.014, 59% drawdown; ~25 years to confirm). The $25k pattern-day-trader rule is gone (FINRA, from Jun 4 2026); shorting still needs a $2,000 margin account. No paper test. Round 5 so far: 3 of 5 read, nothing pays; politicians and predmarkets still running.
- Nov 30: ROUND 5'S CALENDAR STUDY READ (research/quant/round5/calendar/RESULTS.md; plan 098ccca first; last 3 years scored once): NOTHING PAYS. 76 versions, best QQQ nights P 0.009 vs bar 0.00066. Real before publication, then faded (SPY nights P 0.00015 pre-2008; pre-Fed drift +0.48% a meeting -> +0.20% -> -0.20% last 3 years). Holding beat every rule (SPY nights +2.3% a year after costs vs hold +10.9%; turn of month +3.3% vs +4.8% at the same risk). CPI/jobs days move 5-16% more but rise 55-57% like any day. Crypto weekday/weekend/Fear & Greed: noise. Sources: Yahoo chart API (Stooq has a browser check), ALFRED for release dates (BLS blocks bots).
- Nov 30: ROUND 5'S NEWS STUDY READ (research/quant/round5/news/RESULTS.md; plan e3a5a96 first): following Elon's coin posts LOSES since 2022. 120 coin events (76 DOGE) from a public post dataset (ms times, to May 8 2025) + Binance 1 s klines. DOGE: 94% of the 5-min move done by +5 s since 2022 (24% in 2017-21); 30 s follower -> 5 min: +2.1% a trade 2017-21, -0.7% 2022-25 (73% lost); a 5 s bot -0.15%; no pre-post run-up (unlike the call channels). Filters: 48 of 51 that looked good early lost later; the 2 'passes' are coin flips (the plan's random-time null was too quiet: noted). He rarely names coins now. No paper test.
- Nov 29, later: the owner: "MORE AGENTS! what else can we test". Three more round-5 Opus agents (5 running in all; each one core): research/quant/round5/politicians/ (copy US Congress trades after the public disclosure: hold 1-12 months vs SPY and same-sector random stocks; trade vs disclosure date; did it fade once apps made it popular); research/quant/round5/predmarkets/ (Polymarket's public data: calibration, favourite-longshot bias, late drift, fading jumps; costs incl. locked-up money; restricted in some places); research/quant/round5/calendar/ (overnight vs day on SPY/QQQ, turn of month, pre-FOMC drift, CPI/jobs days, BTC/SOL weekday, Fear & Greed; before vs after publication). All: public keyless data, plan first, <= 5 filters, latest years scored once, nothing built or traded.
- Nov 29, night: the owner asked the real odds. Answered: ~1 in 20 that this project ever makes real money, and small if so (6,000 variants, nothing held; the rule's result follows the market's mood; fees ~3 points); day trading on news is worse for a beginner (Brazil: 97% of 300+-day day traders lost; Taiwan: <1% reliably profitable; our call-channel study: +17% before the post). The owner: "test it, but we would also run our own filters" and the first 5-minute candle of the US open. ROUND 5, two Opus agents, public keyless data, plans first: (1) research/quant/round5/news/: Elon's posts -> DOGE/BTC (data.binance.vision klines), share of the move gone by 5/30/60 s, follower at 30 s / 60 s / 5 min, <= 5 filters vs random-time nulls, fit early years / score latest once; (2) research/quant/round5/orb/: the first candle's prediction, the published 5-min ORB (Zarattini et al.) on SPY/QQQ (free intraday data, if any) and BTC/SOL at the US open, <= 5 filters, last 2 years scored once, the $25k pattern-day-trader rule.
- Nov 29, later: THE NOV 29 DOCTOR FIXES MERGED (6183f17; suite 1,667 passed, fingerprint 1eef0f8e, no risky file): (1) a GeckoTerminal budget refusal now starts the rescue's 2 h clock, and every open look buy 7 h past its trigger is queued for the chain each pass (overdue), chain answers applied first; (2) GT budget strict order look > shadow > variants > other > follow-ups (a class waiting or refused in 60 s holds those below; head waits 45 s); (3) ShadowBook.all_trades reads only rows memory lacks (the certification's 30-s settle was decoding the 1.2 GB journal), the weekly graduation-model refit runs in a worker thread on its own connection; store.query stalls now name their caller; curve_feed.prune left; (4) doctor: Updates names the installed commit (+ upstream, local edits), the certification line says why a void doesn't apply (ids only), the unscored line counts those with the chain. Amendment row logged (timing/order only; follow-ups for #351 get less GT while the book is busy). ASKED: Telegram /update, then /doctor ~2 h later: expect look-buy budget refusals ~0, the void note or its reason, the installed commit.
- Nov 29 ~17:00 UTC: THE OWNER'S /research busy + /doctor. V NOT READ YET (day 44 of 60; 1,039 buys with a volume, 958 closed; it reads at the first 800 all closed or on day 60 = Dec 16; old unscored look buys can hold it). Doctor: Updates 'up to date'; backlog FALLING (1,629 -> 1,026 waiting 7 h+, look buys 202 -> 74); the rescue works (51 look buys scored in 24 h, 0 failed, 8,007 credits) but its queue has 0 look buys while 74 look buys are unscored; GT budget refused 278 look-buy lookups while sending 453 variants and 361 follow-ups (rate 3/min); EVENT-LOOP STALLS up to 32.7 s (65 over 5 s) in store.shadow_load:632 (journal 1,197 MB; Nov 23: 13.7 s); the certification line LACKS the '6 days voided' note although the code prints it on a synthetic ledger (old code on the PC despite 'up to date', or the real ledger fails VOIDS' match: unknown). RPC 810k, on course for 860k of 1M. L99 day 14 (33 closed of 150, 26 failed buys); SD300 day 8 (357 decisions); recorders fine. A FIX AGENT is on: look buys outside the rescue, GT order (look buys first), the stalls, doctor diagnostics (the installed commit; why a void didn't apply). Nothing changes in trading; fingerprint 1eef0f8e. Then one Telegram /update + /doctor.
- Nov 28 17:08 UTC (the owner's Nov 12 reminder fired): pushed, Telegram only: /update (if not done since Nov 26), /research busy (test V: reads at the first 800 eligible buys since Oct 17 all closed; prints counts only until then; the outage's Nov 21-26 buys sit after the first 800), /doctor. Not owed yet: levels #347 (from ~Dec 1, STATUS item 8; the bot says when READY). The weekend `memebot doctor --net` waits for the owner's next PC session (never mix phone and PC asks). No /doctor from the owner since Nov 26: the scoring fix's install still unconfirmed (task #1).
- Nov 28 ~00:20 UTC: THE OWNER SENT A DASHBOARD SCREENSHOT (Results page: paper -25.1% since the Nov 15 top-up, shadow -6.4% a trade over 7 days, -7.1% over 14 days (519 trades), graduated after the buy 90% vs ~97% break-even), "dude we absolutly suck at trading". Logged in EXPOSURE_LOG the same day (no design choice pending: the void and the levels line were fixed Nov 26). Answered honestly: the BOOST rule loses in today's market (as T said, -5%), paper did its job (no real SOL lost), research found no fix; proposed: no live money on BOOST, let Nov 30 / Dec 1 read, then the owner decides stop / keep paper / new project. Reminded: only /doctor and registered reads.
- Nov 27 ~01:00 UTC: ROUND 4'S MOOD STUDY READ (research/quant/round4/mood/RESULTS.md; plan 26886d2 first): NO USABLE MOOD. 3 h / 6 h blocks: lag-1 +0.06 / +0.08 (P 0.16-0.21), block moods spread no wider than chance (~3-6 high-score buys a block; power: a 10-point mood caught <10%). 1 day: +0.31 (P 0.006) by the rule, but only with the frozen (e) fitted on those days; the walk-forward (e) gives -0.03; what persists is the sudden-death loading (+0.36), not the graduates' moon (+0.05). R1 (cold day -> skip risky) +1.97 fails the timing null (P 0.049 vs 0.0167); with out-of-sample flags it was worse than always filtering; R2 (hot -> risky only) -0.30. No spec. ROUND 4 IS CLOSED: stability, more-history, beyond, mood all read; the never-graduate and timing angles are exhausted on the data we have. Next real information: the registered live reads (Nov 30 certification, ~Dec 1 levels, SD300, FP, L99).
- Nov 27 ~00:30 UTC: ROUND 4'S BEYOND-MEMECOINS STUDY READ (research/quant/round4/beyond/RESULTS.md): staking is the bar and nothing beats it once risk is counted. JitoSOL 6.7% a year over 2 years (7.9 / 5.5; 4.8 now; ~4-5% ahead as inflation is cut), 0 losing months; ~+0.67 SOL a year on 10 SOL. Kamino SOL lending 5.4%; 2x JitoSOL loop 5.8% (SOL borrow > staking in 19/25 months); Kamino USDC 5.2% in $. Delta-neutral funding carry (JitoSOL long + SOL-PERP short, 50% margin): 8.2% a year in $, 13.0% in the hot year 1 and 3.8% in year 2 (below USDC lending); a 25% margin was liquidated on Mar 2 2025's +28% day; Drift was hacked Apr 1 2026 (~$285M). Recommendation: stake idle SOL if the owner wants (optional, by hand), build nothing, no paper test; monthly rerun (fetch.py + analyze.py) and section 9's reopen bar (both venues' 90-day funding >10% a year, a safe Solana venue, terms allowing the owner's province). Venue terms not checked by hand.
- Nov 26, late: the owner: "MORE AGENTS! what else can we research". Two Opus agents: (1) research/quant/round4/mood/: the stability study's rug-or-moon score swings sign by day (Spearman -0.31..+0.30 even on old days), so does the mood (high-score minus low-score buys' returns, only outcomes known before the block ends) persist from one block of hours to the next? Many switches in 58 days, unlike the regime study's one; plan first; at most 2 switching rules, only if it persists. (2) research/quant/round4/beyond/: outside memecoins, for ~10-20 SOL: LST staking (the baseline), delta-neutral funding carry (spot/LST long + SOL-PERP short), lending; public data only, no accounts; returns after costs, worst months, risks in plain words; a paper-test sketch only if one beats staking on risk.
- Nov 26, ~22:00 UTC: ROUND 4'S STABILITY STUDY READ (research/quant/round4/stability/RESULTS.md; plan e52d8c2 first): the never-graduate filters flipped on Oct 7-16 because THE GRADUATES THEY SKIPPED BECAME THE JACKPOTS. A still found the sudden deaths (AUC 0.71 old wf -> 0.68 fresh; never-grad AUC 0.61 -> 0.53 only because slow deaths moved into the kept buys), but A's skipped graduates made +44% each vs +7% kept (old: +12.3 / +12.8); it skipped 72% of the top-tenth graduates. Cost term 82-88% of the drop (A, B, (e)); base rate only ~-1.4; A's fixed cut skipped 44% not 30% (~3-5 points). NOT noise (0/33 old 10-day windows, 0/10,000 resamples); NOT the data (Oct 6 from both sources 99.985% of 1.01M trades, A's flags 92/92); present on Oct 7, before the Oct 8 change. New relation: who holds a coin (unknown wallets, few farmers, unsold bags) predicted how much a graduate made (67 of 87 inputs vs 3). LESSON: a never-graduate filter is a bet on graduate quality too; the sudden-death signal is a 'rug or moon' (variance) signal, not an edge. No use scored (gate closed). SD300 still informative as registered (expect NO GO); no change proposed. Data question: MY RECOMMENDATION is don't buy pumpdata.fun's 19 days (no candidate left to test; early BOOST weeks were their own market; SD300 measures the flip on today's market for free); the owner can still say 'buy' before Dec 1. The never-graduate research is done for now: new information comes from the registered live reads.
- Nov 26, ~21:00 UTC: ROUND 4'S MORE-HISTORY SCOUT READ (research/quant/round4/more-history/SOURCES.md): no free older data adds BOOST days. BOOST began Jul 21, so only Jul 21 - Aug 8 (19 days) can be added. Free: Slinky21's Pumpfun_Memecoin_Corpus (Jun 5 - Jul 14; verified vs the chain, 98.3% of trades, 150/150 exact) is whole only Jul 4 - 14, pre-BOOST, no pools, each coin's first ~1-6 s missing (biases A's early-buyer features). Paid: pumpdata.fun Jul 21 - Aug 10 ~$70 if ordered by Dec 1 (~$175 after; free trial day first, Aug 10 to match our pack; licence: internal research, no redistribution). Old Faithful ~8 TB + a new decoder. Watch streppy's empty 2026q3 repo. DECISION FOR THE OWNER, held until the stability agent reports (the $70 is worth it only if a filter's ranking held): 1 nothing, 2 the free 10 pre-BOOST days (cloud, no steps), 3 buy the 19 days (PC steps). Exposure row logged (mechanism counts only).
- Nov 26, night: the owner: "MORE AGENTS! back to the weakest feature" (never-graduates). ROUND 4, two Opus agents (not more: the never-graduate anatomy (r2-nevergrad: sudden vs slow deaths), time stops, exits, levels and regime are already done; more mining of the same 58 days finds flukes): (1) research/quant/round4/stability/: WHY A, B, (e) flipped on Oct 7-16: ranking collapse (AUC by week), the skip costing jackpots, noise (10-day windows of the old days), or a protocol/data change (Oct 8 overflow buy, the fresh pack's wallet record; Oct 6 recomputed from both sources); plan committed first; if the ranking held, at most 3 regime-robust uses. (2) research/quant/round4/more-history/: free pump.fun data before Aug 9 (no accounts, no payments, <= 3 GB format checks, verified on an already-read day). If (1) finds the ranking held, a live build for A (the free feed) comes back on the table.
- Nov 26, evening: THE CALL-CHANNEL STUDY READ (research/quant/round3/calls/RESULTS.md; plan fixed first, amendments logged in PLAN.md): following public Telegram call channels LOSES. 1,341 priced calls from 8 channels, Aug 10 - Oct 16: buy at post + 5 s, sell at 5 min = -1.9% a call after costs (90%: -4.6 to +0.9; median -3.1); 60 min -26%, 24 h -51%; the fixed 'half at 2x' rule -19%. The price rose a median +17% in the 5 min BEFORE the post; pre-post wallets +11%, post-post wallets -7% (worse on 76% of calls): followers are the exit liquidity. No channel clears the bar (0.05/180); gabbenscalls' +18.7% rests on 2 calls. ciagacallouts (the TikTok link) has deleted 98% of its posts and its links carry a referral tag. Calls on the rule's own coins come a median 83 min after graduation (82% after its ~300 s sale). No forward test proposed; the call recorder idea is CLOSED unless the owner asks. Exposure: the channels' own post-Oct 17 claims seen on screen, logged (Nov 26 row); no BOOST outcome. Data left in /home/user/claudebot-data{,-fresh,-combined}.
- Nov 26, later: BOTH AMENDMENTS MERGED AND LOGGED (before any read): certification test 3 voids Nov 21-26 (extension from Nov 27 while days are written with unscored buys, never past Dec 3); the levels test prints a per-buy line beside its number. Suite 1,647 passed, fingerprint 1eef0f8e, no risky file: one Telegram /update installs everything (scoring fixes included), then /doctor should show "6 days voided (scoring outage ...)" on the certification line.
- Nov 26: THE OWNER SAID YES YES (before any Nov 30 verdict was seen): (A) void Nov 21-26 in certification test 3 (the scoring outage; ledger kept, no version bump); (B) the levels test #347 prints the per-buy lift against a same-share random-skip null beside its registered number (verdict rule unchanged). Both being built; EXPOSURE_LOG rows go in at merge, the same day, before any read. Then one /update.
- Nov 26: NOV 30 READINESS MERGED (research/NOV30_READINESS.md): the certification will almost surely say "not yet" (~99% before the outage too); nothing is tied to Nov 30 (GO is checked every read). The outage can only push toward "not yet": each dark day was written as 7 buys at -1.0 stakes (unscored = lost), written days are final. Nov 21-26 affected: GO chance by Jan 31 at the October forecast 11.5% -> 5.6-6.4%; voiding those days restores 10.7%. DRAFT AMENDMENT (not applied): void Nov 21-26 in test 3 (ledger kept as written; no version bump). OWNER'S CALL, before any Nov 30 verdict is seen. Also merged: the rescue reads look buys of days not yet written first (suite 1,630, fingerprint 1eef0f8e; EXPOSURE_LOG row). Owner's Nov 30 steps (Telegram only): /today after 13:00 UTC, read the verdict line, /doctor.
- Nov 26: THE WEAKEST-LINK STUDY READ (research/quant/round3/weakest/RESULTS.md; plan and bar committed first): never-graduates are the weakest link (16.8% x -79% = -13.4 points a buy; graduates +12.3; the rule nets -1.0% a buy over the 58 pre-blind days) and the most exhausted (~3,500 variants). No piece has more than ~1 point a buy of realistic room. Lead: buy level 87.5% +1.1 a buy (+0.2 to +2.1), only while the rule loses (old +1.6, fresh -1.0), not significant at 42 tries; both walk-forwards lost. The 15 s look stays (+4.0 over first sight). Sale latency costs ~0.1 point a second in the first 2-3 s (not 1.2). FINDING FOR TEST LEVELS #347 (reads ~Dec 1): it scores points a trigger with no buy = 0, so a level that just buys less 'WINS' while the rule loses: a random 20-30% skip reads a false WINS in 32-36% of windows (meant 1.25%). Proposed amendment before it reads: print the per-buy lift against a random-skip null beside the registered number: OWNER'S CALL.
- Nov 26: the owner: "research on our weakest feature", then "MORE AGENTS! I'll update it" (installing d9cc04a). Agents: (1) weakest link: a points-a-buy scoreboard of every piece of the trade, then a deep study of the most realistic lever (research/quant/round3/weakest/); (2) public call channels backtested as a follower on the pre-blind days only, public web previews, no login (research/quant/round3/calls/); (3) Nov 30 certification readiness: how the scoring outage biases the read and the owner's steps (research/NOV30_READINESS.md). The owner declined a creator-earnings study ("is there money in making coins?": answered; no help with launches that take buyers' money).
- Nov 26 02:30 UTC (the owner's FP reminder): FP NOT READ YET. 14 days recorded (Nov 12-25), 45 coins traded on paper (counts only), under its 80: it extends day by day until 80 coins or day 28 (Dec 9's file, read Dec 10). At ~3 a day it should reach 80 around Dec 6-7. The daily cloud task commits every day. A re-check is scheduled for Dec 7 03:00 UTC. Still waiting on the owner: /update to d9cc04a (the second scoring fix) and /doctor; the night test read INSUFFICIENT again on Nov 24 (746 of 2,461 unresolved; resolved count stuck at 1,715 since Nov 22).
- Nov 23, later: THE SECOND SCORING FIX MERGED (suite 1,627 passed on a rebuilt venv: the cloud container was reset, .venv and the data folders /home/user/claudebot-data, -fresh, -combined are gone; re-clone the data repo if research needs it). Cause: swap-api's pool lookup 404 counted as a success and reset the fallback clock, then its candles 410, so no trade ever reached GeckoTerminal or the chain; the rescue needed a working lookup. Now: 410 means gone; the rescue fires on 2 h of failures (or never worked) past 7 h, look buys first; one GeckoTerminal budget (8/min, halves on 429, shadow book first, follow-ups last); non-standard curves re-read daily (saves up to ~10k credits a day); a stall watcher names where the loop stalls. The engine's own swap-api pool lookup is only an extra (the pool is derived). EXPOSURE_LOG row added. Needs /update, then /doctor a few hours later.
- Nov 23 ~16:45 UTC (the owner's /doctor after the fix): the new lines show the cause. pump.fun's swap-api answers 410 Gone (dead, not down); GeckoTerminal refuses most requests (5,552 429s vs 2,092 200s on the shadow client), and the 24 h graduation follow-ups (~10k a day, five requests each) share its budget with the shadow book; the chain rescue never fired (0 read, waiting 0) because its verdict comes only after a successful lookup. Backlog 476 (65 look buys). RPC fine (0 429s), on course for 808k. Event-loop stall up to 13.7 s. The fix agent is resumed: rescue on persistent failure, one GeckoTerminal budget with shadow trades first, swap-api treated as gone, cache non-standard coins' verdicts, the stall, the alarm's text.
- Nov 22 ~21:00 UTC: THE STUCK-SCORING FIX MERGED (suite 1,614 passed, fingerprint 1eef0f8e, no risky file): cause confirmed from the code: the chain rescue blocked the whole resolver (one coin's read took minutes, nothing else was looked up), the rescue only fired for coins with no candles, and its counts reset on every restart. Now the rescue runs in the background at ~7 h (look buys first, <= 8,000 credits a day, counts in the journal; backlog ~22k credits, look buys within ~3 h, the rest ~3 days). Background readers yield on 429s (Helius free: 10 req/s; the bot's 11 clients add up to ~28). The 19,327 'curve reads didn't answer' is mostly a counting artifact (pump.fun's board answers again; non-standard coins re-read every 60 s, lifetime total). New counts-only doctor lines settle the rest. EXPOSURE_LOG amendment logged. Needs the owner's /update, then /doctor a few hours later. Follow-up: non-standard coins re-read every minute (~1.4k-17k credits a day), left for after the next doctor.
- Nov 22 ~19:30 UTC: THE REGIME STUDY READ (research/quant/round3/regime/RESULTS.md; hypotheses committed first): no usable when-to-trade signal. 10 pre-stated rules, none clears; lead H10 (8 states of the previous day) kept 49% at +4.20% a buy, lift +5.32 (p 0.0005 by day shuffle) but misses the bar (49% kept, 4/9 weeks) and rests on one switch (it skipped quiet farm-heavy September, traded October); its working part is outcome-side (graduation share, own results), blinded after Oct 17; the mechanism half carries nothing. 79-variant search looks like noise. Since Oct 17 (mechanism only): quieter than any of the 58 days (boosted graduations ~430-660 a day vs 590-980), more farmed, the agent ~20 s sooner. Advice: build nothing now; R1 (a flag-only forward test spec) is there if the owner wants it (expect INCONCLUSIVE).
- Nov 22 ~18:00 UTC: the owner said YES to both (the regime study; the shadow-trade rescue at ~7 h, "we desperately need to fix this before even thinking of going live"). Night test read: INSUFFICIENT (25 of 20 nights, but 167 of 1,882 buys unresolved, over 5%). Doctor: shadow trades waiting 255 (88 older than a day, 27 the bot's look buys), GeckoTerminal 6 a day (was 54), on-chain curve reads that didn't answer 19,327 (was ~200), triggers 259 (321): likely since the decision paths started reading heavily (Nov 21 fixes). Agents: the fix (rescue + RPC priority + doctor diagnostics) and the regime study (combined 58 days; the fresh days now spent).
- Nov 22 17:08 UTC (the owner's Nov 12 reminder fired): asked by push for /research night (due since ~Nov 18) and /doctor on Telegram. Vault-keyed sale: no question asked (the agent's last buy was 324-327 s on Nov 21, above the ~312 s line in DECISION_PLAYBOOK_NOV15.md 3.2): it stays off until Jan 31 with the other held changes. The weekly `memebot doctor --net` waits for the owner's next PC session (never mix phone and PC asks). Still waiting on the owner: Study/Pause (regime study) and Yes/No (shadow-trade rescue at ~7 h).
- Nov 21 ~22:55 UTC: THE FRESH-DAYS TEST READ (research/quant/round3/fresh-data/READ.md, registered in TEST.md first): none of the 7 frozen candidates holds. Today's rule +9.36% a buy on Oct 7 - 16 (681 buys); the wallet-record filters A, B, (e) worked backwards (lift -11.3 / -11.8 / -6.3); E120 -4.0%, instant_pool_pos -6.8%, pool_scalp23 -0.7%, L99 +2.1% n.s. The rule's result swings by market stretch (old 48 days -3.7%, Oct 7-16 +9.4%, since Oct 17 about -5%). No $49 plan, no free-feed build. SD300 and L99 keep running as registered.
- Nov 21, late: DECISION PATHS' VAULT CHECK FIXED (merged): the buyback agent's buy emits two events (the pool's BuyEvent by its PDA, then BoostBuyAndBurnEvent); v4 counted both, so every window with an agent buy failed the vault check. Fixed and checked on real Oct 5 transactions (27 of 27 agent buys mismatched before, 0 after) and on today's format (booleans only). The 4 coins read before the fix keep incomplete paths (a re-read would cost ~143 credits a coin: not built). Needs /update (Telegram works). SHADOW TRADES STUCK: not the version fix; the chain rescue waits for GeckoTerminal's give-up (~28 h of uptime) when the candles hold nothing after the entry, and every restart resets the counts in memory; the rescue rule is the owner's Nov 9 amendment, so a change is the owner's call (proposal: rescue at 19 lookups when candles can't close the trade; keep counts in the journal).
- Nov 21, later: THE OWNER INSTALLED 6350e51 at the PC; the laptop is downloading the fresh days. Doctor: SD300 working (1 decision scored, 30 credits); recorders running (shadow flags 27; looks 0 so far: check next doctor); decision paths v4 reading (4 coins, 143 credits a coin, hourly cap working) BUT all 4 had pool events that didn't match the vault, so their windows count as uncovered: an agent is debugging it (mechanism only). Shadow trades: 7 older than a day still unscored (FIX), same as before the chain_candles fix. RPC on course for 730k of 1M.
- Nov 21, late: ONE UPDATE READY (Telegram works, no risky file): the decision paths' version-1 fix, the recorders Part 1 (built, reviewed: 1 blocker, the changepoint detector's missing +-15 SOL clip, and 7 shoulds fixed; 0 credits, ~0.3 MB a day, counts-only doctor line), and Telegram /doctor (the owner: no more phone-then-PC; /doctor runs memebot doctor on the PC and sends the output). Suite 1,573 passed, fingerprint 1eef0f8e. From now on ask for Telegram-only steps where possible (/update, then /doctor).
- Nov 21, night: THE OWNER INSTALLED e944c06 AT THE PC (Telegram refused: .gitattributes changed). Doctor: SD300 on (day 1, model check OK); L99 day 7 (13 closed of 150); RPC 511k, on course for 721k of 1M. BROKEN: decision paths v4, every chain read refused ("Transaction version (1) is not supported": chain_paths asked maxSupportedTransactionVersion 0; chain_tape has asked 1 since Nov 6). Fixed to 1 there and in chain_candles' getBlock (the shadow book's last-resort scorer; may explain 7 shadow trades unscored 1+ day), with a test that no request asks for 0. Needs /update (Telegram works: no risky file).
- Nov 21: BUY/SELL ROUND 2 (#406, research/quant/EXITS_ROUND2.md): x-stop, x-entry and x-hazard read, nothing clears. The hybrid's sale is as good as any (the pool is driftless while the buyback agent buys, then a ~-29% cliff); no buy time beats the look (the 20-40 s wait was the eligible set's post-look selection; on the look universe it is ~0); no curve sale clears (best: a changepoint sale on the net flow, +0.66, +0.18 after filter A; the insider alarm loses). Gains that survive are filters. x-audit (red team) agrees: nothing clears, no leak; every inflation was a universe, a weaker reference or a filter in disguise. The 14 recorder ideas are one bundle (research/quant/RECORDERS_NOV21.md): THE OWNER CHOSE PART 1 (free); build after SD300. Nov 21 also: fresh Oct 7-16 data found free (streppy/solana-pump-open), owner said yes to the laptop build (research/quant/round3/fresh-data/PLAN.md; TEST.md before scoring); a pool-holes data check is running.
- Nov 21, evening: FILTER ROUND 2 READ (#405, research/quant/round2/audit/AUDIT.md): A clears the walk-forward lines (reproduced, +4.8 lift, 7/8, 70% kept, kept buys ~+0.8%; look universe +4.16) but is thin before Sep 14 (+2.41) and needs the full wallet record (paid plan); B +6.5 (8/8, kept +2.4%) but not feature-level out of sample; the free-plan (e) misses by a hair (+4.3, 6/8, kept ~0%). THE OWNER CHOSE 1: (e) as registered paper test SD300 (research/PAPER_TEST_SD300_NOV21.md): built, reviewed (2 blockers fixed), MERGED 73e5438; starts at the owner's /update (7-day warm-up). Only counts show before its read (`/research sd300`). Also Nov 21: the owner asked why the money manager isn't growing the bankroll (paper 9.060 + vault 2.466; exposure logged): it is off by default, so profit_sweep banks 50% of each win and none of each loss; as built it is a hard switch (bank nothing until ~19.7 SOL, then all above), not a taper; its "auto" target assumes a 4% edge, and the rule loses.
- Nov 21: FILTER ROUND 2, r2-audit interim: the registry look-ahead is real (28,947 rows before the wallet's first trade; 4 after the fix) but does not carry A: A on the fixed registry +5.46 (+3.53 to +7.81) on ret, +5.28 on ret_look, 7/8, 70% kept, kept mean +1.41% / +0.99%; look-universe null p 0.0033. Fragile: one tie-sensitive feature moves A by ~0.5 and single folds by ~10 points. (e) (the free-plan registry) being rebuilt with both fixes; final verdicts next.
- Nov 21: DECISION PATHS V4 MERGED (fa53b4e): the recorder reads the chain via Helius (pump.fun's trade list refuses the home PC), with the outside review's 2 blockers and shoulds 3-8 fixed (holes no longer count as covered; pool reserves checked against the vault; daily allowance kept under 90% of the month's budget; Helius hosts only). Suite 1,503 passed, fingerprint 1eef0f8e. Needs the owner's /update.
- Nov 21: FILTER ROUND 2 (#405, research/quant/FILTER_ROUND2.md): the owner closed #349 (A) and asked to improve the filter on all the data. All 48 old-history days are research data now (the holdout is spent; baseline 2,835 buys, -3.69%); the bar, fixed before the agents ran: a stitched 8-week walk-forward gain of +2 points a buy or more on the same buys (ret and ret_look), interval above zero, 6 of 8 weeks, half the buys kept, live-computable, agreeing with F; then a registered forward paper test. Agents: r2-stack (combine round 1's survivors), r2-nevergrad (never-graduates), r2-live (live computability, parity with F), r2-audit.
- Nov 21: SLOT TEST READ (#344, the owner's /research slots): INCONCLUSIVE, 3 slots minus 2 +0.07 stakes [-10.48, +11.75] over 20 days (59 extra buys, 22% never graduated): live keeps 2 slots. Proposed to the owner: close #349 (free a dead coin's slot) since extra capacity adds nothing, or a quick old-history study first. Also offered: a Discord call logger built the allowed way (followed public announcement channels into the owner's own server), as a registered paper test; and a separate stocks project (paper first).
- Nov 15 ~19:45 UTC, the owner's doctor (home PC): L99 RUNS (day 1: 2 decisions, 1 bought, 1 closed; 95 RPC credits in 24 h); paper topped up to 10 SOL (`memebot paper-topup --to 10`, recorded as a deposit); RPC on course for 634k of 1M; crowding watch D: 76% of boosted coins farmed (54% on Nov 6); buyback agent's last buy at 324 s. BROKEN: decision paths 807 of 807 failed (pump.fun's trades API refuses the home PC): queued as a suggested task (feed them from the chain tape). 17 shadow trades waiting (16 under a day). No /update needed (notes only).
- Nov 15 ~19:25 UTC: the owner sent three registered reads. **T NO, M NO** (#323/#320 entities; E not yet, 217 of 800); **P NOT ENOUGH DAYS** (the slow-market skip stays off for good); W not yet. T's base line (logged): 1,311 rule buys since Oct 17 at -5.0 a trade after costs, 15% never graduated: the rule loses in today's market too (the holdout said -6.1%). L99 runs (day 1, no decision yet). The owner may top the paper wallet up to 10 SOL (`memebot paper-topup --to 10`; changes no test). E120 waits for the owner's 1/2/3.
- Nov 15, later: THE OWNER CHOSE A: L99 and E120 as registered paper tests (research/PAPER_TESTS_NOV15.md; "How it runs" has the build). L99 BUILT, runs from the next /update (paper_tests.l99, on; its own paper book in the journal's paper_tests table; `memebot l99`, /research l99, on /today; reads at 150 closed trades or 60 days; parity 601 of 601 with the auditor; its live universe is the research rule's exactly (first sight at 60%, a trade at 99% after it, 2 h window: the spec's first, wider wording was corrected before the start); ~0.1M Helius credits a month; fingerprint still 1eef0f8e). E120 NOT RUNNING: its rule is built and reproduces the research's 516 trades exactly (memebot/strategy/early_model.py, gbm_text.py), but its features need ~1,000 trades a coin for every coin seen: ~1.0-1.4M credits a month, over the free plan. OWNER TO DECIDE: a paid RPC plan (~$49/month), an amendment (features from the feed's states), or L99 alone. When L99 reads, log it in EXPOSURE_LOG the same day. Until then only its counts and timings may be read (doctor and /today show them).
- Nov 15 ~07:40 UTC: THE QUANT ROUND IS READ (#404, research/quant/EXAM_FINAL.md): 25 finalists from 14 agents (~2,300 variants), none passed and none reached +3% a trade with confidence on the hidden weeks. Leads for a forward paper test: strat-wild's wild_early_gbm (+3.40% on the holdout, 4/4 weeks, jackpot-led) and the 5-s late-curve rule (break-even on the holdout; fewer coins sit at 99% since Oct 8). Loss-cutting filters held on the same buys. Owner to choose: paper-test a lead, add filters in paper, or stop. Branches quant/* can be deleted (merged).
- Nov 15 ~06:33 UTC: QUANT EXAM ROUND 1 (#404, research/quant/EXAM_ROUND1.md): 12 finalists, none passed and none made money on the hidden weeks (today's rule -6.08% a buy there). The best (the 5-s look at 99%) went +7.62% -> -0.61%. The new rules beat today's rule by +4.5 to +6.6 points on the same coins, but stayed negative. No rule is ready; round 2 sits the rest; then the owner decides (a forward paper test of the late-curve rule, or stop).
- Nov 16: THE QUANT ROUND (#404): the owner chose A and asked for 7 agents (3 filter, 3 wild strategies, 1 exits). The laptop sends the old-history data to <owner>/ClaudeBot-data (research/quant_pack.py; owner makes the empty private repo, then `python research\quant_pack.py all --rate 0 --threads 6`); the agents use only research/quant/qlab.py and BRIEF.md. Discovery = days before 2026-09-14; the holdout from Sep 14 is the final exam, locked, scored once by the lead session. Survivors become a proposal for a fresh registered paper test.
- Nov 16: THE OLD-HISTORY BACKTEST READ (#400; pre-blind Aug 10 - Oct 6): the method matches F coin by coin (358 coins: +5.0% vs F +4.5%, median gap 1.6 points), and today's rule (the bot's look, daytime, hybrid, audited costs) made -3.7% a buy over 2,835 buys (median +1.3%; 2 of 9 weeks positive). Research questions on it: nothing helps except the buy level (87.5%/90% +2.8/+4.3 points a buy, still negative). Told the owner: no live money on BOOST as it stands; paper and the tests run on. Next is the owner's choice: search for a better rule on this data (then a fresh registered test), or move on.
- Nov 16: THE OWNER'S YES TO 1-4, BUILT: (1) the verdict-only line (`memebot verdicts`, Engine.verdicts_once every 6 h in its own process, kv "verdicts", one message the day either turns, /today's second health line); (2) the vault sale held (no change; the Nov 22 reminder says so); (3) the crowd watch v2 sees the curve's finisher; (4) the status line leads with wallet + vault. Fingerprint 1eef0f8e. When a GO or the warning is read, log it in EXPOSURE_LOG the same day. The owner is running the laptop backtest commands now.
- Nov 16: MERGED the backtest reviewer (Fable): population gap explained on two real trade files (Oct 5-6): 24% non-standard (Mayhem) curves (= the 67% vs 86% graduation gap), 31% bought to graduation at once, 46% ordinary; F's old list scanner caught 65% of those (median 15 s late): expect ~1.4x F's triggers, by design. Fixed: the bot's own look at 85% emulated (the certification counts look buys; F's refused entries lost 20%), the first look for every coin in SQL, judged once across days, versioned resumable steps, stale pool files detected, scratch WAL cleared, day-by-day replay (memory), exact order keys, curl rate in bytes, RACE_S=10. history_research.py now streams days too. OWNER'S FINAL COMMANDS: history_v2.py all --rate 0, calibrate, replay, history_research.py (no folders to delete).
- Nov 15: MERGED agents (4) the Nov 30 playbook (#402) and (2) pump.fun changes (#403; its EXPOSURE_LOG row: a relayed third-party 24 h price stat for all graduates, unused). DECISIONS FOR THE OWNER: (a) the verdict-only line in /today + Telegram (1-2 h); (b) the vault sale NOT on Nov 22 unless the last buy < ~312 s (the Nov 22 reminder updated); (c) fix the crowd watch's blind spot (~15 lines); (d) paper display: equity + vault first. Still running: the backtest reviewer.
- Nov 15: MERGED agent (3) paper vs shadow audit (#401, research/PAPER_GAP_NOV15.md): no code makes paper worse per coin (paper ~4 points of costs vs the book's ~6); the falling wallet is the vault display (one-way ratchet), luck at 5% stakes, share-of-wallet sizing, candle-scored hybrid since Oct 30, 2 slots. FIXED a paper bug: a pool appearing 50 s+ late was never priced, the coin written off at zero (pool_price.py; fingerprint 1eef0f8e). Proposals await the owner. Ask the owner their BUY size.
- Nov 15: MERGED agent (5) research/history_research.py (+ tests): one replay of the old history, then night, P, weekend, V, levels, slots, exits, W (5 of 43 features) on it, labelled "old history, reported only", no verdict file; C not run (needs wallets: history_v2's curve pass drops them). Re-run its tests after the reviewer's merge; it goes in the owner's final command set. A /research history Telegram command: not added (laptop-only data, 30 min limit, shares the bot's CPU).
- Nov 15: MERGED agent (1) other platforms: NO, stay on pump.fun (research/PLATFORMS_NOV15.md; STATUS "dropped"; Ideas #370). Mechanism count worth watching: BOOST coins ~500 a day on Nov 15 vs ~650-700 on Nov 6. Edited out a location guess about the owner from the doc.
- Nov 15: AGENTS RUNNING (the owner asked: a reviewer, then 5 research bots), each in its own worktree, nothing merged yet: (R) Fable reviewer of research/history_backtest.py + history_v2.py (bugs, the 2x population gap; the owner waits for its one final command set); (1) other platforms worth trading? -> research/PLATFORMS_NOV15.md; (2) pump.fun changes Aug-Nov vs our code -> research/PUMP_CHANGES_NOV15.md; (3) Fable: paper vs shadow code audit (no results read) -> research/PAPER_GAP_NOV15.md; (4) the Nov 30 decision playbook -> research/DECISION_PLAYBOOK_NOV15.md; (5) research/history_research.py: every research component on the old history (reported only, never a registered read). Merge each after review.
- Nov 15 (#400, the laptop's 2nd read): THE METHOD HOLDS: on the same 265 coins the replay gives F's own results (fixed sale +6.9% vs F +6.7%, median gap a coin 1.7 points, 82% within 5, graduation agrees 100%), and the data holds 1,283 of F's 1,285 triggers. THE POPULATION DOESN'T yet: with the 5 s look, ~913 triggers a day here vs 351-429 on F's full days, rule buys ~220 vs 117-137, graduated 67% vs 86%, means -10% to -26% a week (Aug 10 - Oct 6). Live, the scanner also judges a coin ONCE at its first 60%+ look (past 97% or 15%+ under its high = out for good), skips non-standard curves (mayhem: F has 2 of 3,914) and creator fees over 1%. All three now emulated (k and the fee per coin need a curve-pass rerun on the laptop); calibrate adds seen-vs-unseen means. Nothing concluded about Jul-Sep until the populations match.
- Nov 15: the "25x more buys" was mostly my comparison: F's look decision barely existed before Oct 9. F's own rule buys on full scanner days (Oct 5-8) were 115-137 a day from 300-430 triggers; the backtest had ~1,400 coins a day crossing 60%: ~4x. The backtest now emulates the scanner (a look every 5 s must find the coin at 60-97%; a coin jumping past 97% or graduating between looks is no trigger), and calibrate prints both books day by day plus how many of F's triggers this data has. Not emulated yet: the board's own coverage, standard curves and mayhem (need the reserves: a curve-pass rerun).
- Nov 15: #400's first laptop run (v2 data, 48 days Aug 10 - Oct 6): BROKEN numbers: weekly means +80% to +2,609% a buy over medians of -0.8% to +2.8%: dust PumpSwap swaps (a pool price is a swap's SOL over its tokens) priced exits anywhere. Fixed: pool swaps of 0.001 SOL+ priced 0.05x-50x the graduation price, curve rows up to 1.2x; the read prints percentiles, the mean without the top 1%, the top 5 buys, and matches F coin by coin. Also seen: ~1,330-1,490 triggers a day and ~440 rule buys a day here vs F's ~19 look buys a day on the same days: the live scanner sees a small part of the market (or the trigger here is looser); the coin match will say which. Graduated 84-89% a week, like F's 86%. Owner reruns build + calibrate + replay (no download).
- Nov 14: the owner said "go v2" and stopped the cloud download (slow: ~8 MB/s); the HOME PC runs it. BUILT research/history_v2.py: files -> curve -> pools -> build (resumable, 15 MB/s a download, 3 at once, DuckDB 2 cores), graduation read from the curve (reserves 0) since the migration files have holes; days across a trade/swap hole skipped. Tested offline (tests/test_history_v2_nov14.py, duckdb 2.0 in .venv here). Owner's commands: research/HISTORY_BACKTEST_NOV13.md, last section. Waiting on their calibrate + replay outputs (pre-blind: fine to read).
- Nov 14: four Hugging Face datasets checked for #400 (the owner found them via ChatGPT). USABLE: Slinky21/Pumpfun_v2_dataset (CC BY 4.0, free): Aug 10 - Oct 8 2026, no missing day by file name; `trade` = pump.fun's TradeEvent with the curve's virtual reserves (36 GB), `graduate` = migrations with the pool, `swap` = every DEX swap incl. `dex = 'pumpswap'` (277 GB: read filtered, remotely). One 12 h trade file checked: 1.58M curve trades, longest gap 35 s; file spacing up to 16 h, so check each file's span before use. It can replace Dune for Aug 10 - Oct 8 at $0. pumpdatafun sample: one day, Oct 15 (inside F): ledger-grade, reserves and failed trades: a free calibration day; its full archive is paid (quote) and holds blinded days. Slinky21 Memecoin Corpus: Jun 5 - Jul 14, before BOOST began: not usable for the rule. loopholetape launches: one row a launch, no prices; its mayhem flag (Aug 31 - Oct 16) can fill the backtest's mayhem gap; its rows from Oct 17 are blinded outcomes: never open them. Proposed: switch #400 to v2 (awaiting the owner).
- Nov 14, 17:08: the P + doctor reminder fired; pushed to the owner (they hadn't sent either). FP day 2 landed: 9 coins in 2 days (counts only): at that pace 14 days give ~63, under 80, so FP likely runs to its 28-day limit (reads ~Dec 10, not Nov 26). Crowd baseline collector relaunched again (32 coins).
- Nov 13 evening: the owner ran every /research command. Night INSUFFICIENT (16 of 20 nights, ~Nov 18); levels 13 of 28 days, 2,883 of 6,000 triggers (~Nov 28); slots window to Nov 19 (run Nov 20); P's forward check reads from Nov 14 06:00 (`/research paceconfirm`). `/research paceweek` printed the WEEKEND test's (#156) first read: LEAD (weekends -6.7 points vs weekdays), its forward check = the weeks of Nov 16 and Nov 23 (paceconfirm, ~Dec 1). It also showed the blinded window's level (EXPOSURE_LOG Nov 13): logged; reruns now print only a read discovery's verdict; paceweek removed from Telegram.
- Nov 13: #400 BUILT (research/history_backtest.py, tests/test_history_backtest_nov13.py): waiting on the owner's
  Dune account (they're thinking about it). Order once a key is in: discover, the one-day probe, --every 3, calibrate,
  replay. CORRECTED to the owner: Jul-Sep tuned the 85% rule, so it shows cold-month behaviour, not proof. The owner
  also sent the status line (equity 8.09 SOL, 17 of 41 wins, vault 1.53 SOL banked): EXPOSURE_LOG; explained that
  "equity" leaves the vault out (half of each win is swept, losses aren't) from the code only.
- Nov 13: OWNER SAID YES to checking the older-history backtest's cost (#400). Found: Dune (pump.fun's trades decoded,
  SQL on their servers) is the only workable route: a new account's 7-day trial (2,500 credits, API included) may be
  enough, else one month of Analyst (~$65-75, third-party figures). Our own RPC can't find the never-graduated
  triggers (the losers) and runs ~15 min a coin; Bitquery's archive is $70+/month on top of a plan; BigQuery's
  public Solana data lags. Next, on the owner's go: write and test the queries first, then the owner opens the trial
  and enters the key in the secure form; an end-date guard keeps every query before Sep 25 (blinding).
  Also answered "were Oct/Nov bad months" from public market data and F only (EXPOSURE_LOG, Nov 13).
- Nov 13, 02:00: FP's first day landed (Nov 12: 6 coins traded on paper; reads at 80 after 14 days, counts only).
  The crowd baseline collector (15) had died with a container restart (31 coins read): relaunched detached.
- Nov 12: the owner asked why not backtest instead of waiting. PROPOSED (awaiting yes/no): rebuild Jul 21 - Sep 24
  (BOOST began Jul 21; before F; unblinded; the current rule was never run on it) from a trade-history data service,
  for "does the rule survive a bad month" and a second look at V/night/W. Never Oct 17 on (blinded); not a
  replacement for the certification or the registered tests.
- Nov 12, 19:21 /today (counts only): code a37a70e (behind: send /update), unscored 7 h+ 20 (3 on Nov 9), tapes 666
  of 667, T/M 1,126 of 1,200 (~Nov 14), night 15 of 20 (~Nov 18), RPC on course 755k, cert test 3 10 days, buyback
  last buy 328 s. Doctor now splits the unscored by age (under a day: the chain rescue still trying; older: given up
  until a restart): if "older" grows, look at why the chain gives up.
- Nov 12: TEST REMINDERS BUILT (#399, the owner asked): the bot messages Telegram once when each registered test
  turns READY (notify.test_reminders, default on; V and W joined /today's calendar). Session reminders (send_later)
  cover the dated items, each at 17:07 UTC: Nov 14 P + doctor, Nov 20 slots, Nov 22 night + vault-sale switch-on +
  doctor, Nov 26 FP (02:30), Nov 28 levels + V + doctor, Nov 30 certification (list_triggers shows them).
- Nov 12, ~18:00: TEST V REGISTERED (the owner's yes): `/research busy`, reads on the blinded buys since Oct 17 at
  800 closed (likely at its first run). EXPOSURE logged: the owner described the paper bot's results in words (few
  jackpots, many small wins and losses, a small loss, 50%+ wins); nothing designed from it; owner reminded.
- Nov 12: THE OWNER'S TIKTOK/SSRN STRATEGIES TESTED (#397): 8 of 10 families fail on F; ONE LEAD: skip the busiest
  coins (5-min volume >= 100.6 SOL before the trigger): +9.7 points a buy out of sample on F (p < 0.001). Proposed
  to the owner: register test V on the blinded buys since Oct 17 before anything changes. Simulator artifact built.
- Nov 11: TEST FP REGISTERED (the owner's yes, #395): riding farmed coins, paper only, days from Nov 12, a cloud
  scheduled task records each day (trig_01DaR9vzknjSUe6tALmGRWAo, 00:43 UTC, into session
  session_01V1mucu7EdrBBvoHD4ATreP on Sonnet 5.5; the Nov 10 dry run: 24 pools, 13 farmed, 12 qualify, 12
  traded, 215 requests); reads ~Nov 26. Round 6 closed except 15's baseline download (it dies with each
  container restart: relaunch `crowd_baseline_study.py coins --before 4 --after 7` in its worktree; 30 coins read).
  The owner lost track: summary given Nov 11 (what changed in the bot vs what was ruled out). Still waiting on the
  owner's `memebot doctor --net` after the updates.
- Nov 9: CHAIN CANDLES merged (03, #392): a shadow trade GeckoTerminal can't score is scored from the coin's
  on-chain trades after ~7 h (agrees with GeckoTerminal: mean -0.16 points on 22 F coins). /today 16:45 (code
  567292a): unscored 7 h+ 3 (was 44), RPC on course 710k of 1M, buyback last 330 s, T/M 905 of 1,200 buys
  (~Nov 14), night ~Nov 22, cert test 3 day 8. The owner should /update again for the chain candles.
- Nov 9: LIVE DRY RUN merged (10, #391): the real-money path still builds and simulates on today's chain; fixed
  a spam-airdrop bug that would have blocked every live trade, and `live-check --swap` at home. Owner: run it
  once after updating. Open: wSOL in the wallet fails buys (never held); one sale sim 0.9% under its floor.
- Nov 9: A1's FIRST SCAN landed (905effe, 15:46 UTC: late, the usage limit; logged): 50 of 52 pools, DCA read,
  sells recorded; 0 candidates (needs 2 scans). Next scan Nov 16 00:05 UTC.
- Nov 9: FARMED COINS merged (05, #395): half of boosted coins are farmed (flat, not growing); riding them made
  +14-29% on 4 Oct 16 coins, but Nov 7's farms mostly sold during the buyback. Asked the owner: a 14-day
  paper-only test (frozen in the doc). 18 G30_CALL merged Nov 10 (#396: NO). Only 15's baseline is left.
- Nov 9: THE VAULT-KEYED SALE BUILT, OFF (#393, the owner's yes): switch on with the held changes (~Nov 22)
  via `memebot set exit_overrides.boost.boost_vault_sale_sol=3.1`, or at once if the agent's last buy drops
  under ~312 s. Fingerprint unchanged while off.
- Nov 9: SALE TIMING (14, #393) and SALE LANDING (02, #394) merged. Timing: sales from ~250 s on are all alike,
  but one more agent speed-up would push ~39% of today's sales past its last buy (-4.45 a graduate): proposed
  to the owner, a vault-keyed sale (<= 3.1 SOL left, from 240 s) at the next held-changes midnight. Landing:
  a second late costs ~0.1 points, nobody races the agent: nothing to build before live.
- Nov 9: the nightly Claude review moves to Opus 5.5 (claude-opus-5-5, the owner's yes; cheaper than Opus 5,
  same features). The PC's config.yaml may name claude-opus-5: `memebot set review.model=claude-opus-5-5`.
  Fable 5.2 (claude-fable-5-2) is out, 20% under Fable 5.1. The 4 paused round-6 agents (02, 05, 14, 18)
  restarted on the owner's word.
- Nov 9, later: TEST W REGISTERED on the owner's idea (#390): learn the jackpot pattern on a few days, use it on
  the next two (two versions: learn-3-use-2, and the owner's Mon-Wed -> Thu-Fri; p < 0.025 each). On the buys since
  Oct 30 (recorded, never read); `/research pattern`; reads ~early-mid December. On F it made nothing (5 tries).
- Nov 9: THE OWNER SAID YES TO BOTH (chain candles for the unscored trades; REVIEW15's amendments). REVIEW15's
  amendments built and logged (d1703b6, #387). Agent 03 told to wire the chain candles if they agree with
  GeckoTerminal (fingerprint unchanged), today, before P's Nov 14 read. RPC CUT MERGED (04, #389): feed_reads and
  quiet_pool_reads on by default, the model says 1.22M -> ~0.76M credits a month; feed_narrow built but off (the
  public node drops it). Watch the next doctor: RPC on course under 1M, getMultipleAccounts' share down. COSTS
  merged (01, #388): fees at the floor. The owner wants Fable only for complex tasks and fewer agents at once.
- Nov 8: THE UNSCORED TRADES ARE THE TOP RISK (#382): ~5 a day GeckoTerminal never scores stay open for good:
  night and P (both ~Nov 14) can end INSUFFICIENT for good, the certification and the below-the-plan warning
  are biased down (one a day fires the warning by ~day 96 with the plan true). Asked the owner again: chain
  candles for them (agent 03 prototypes it), needed before Nov 14. Tests read sooner otherwise (1.8x F's buys a
  day): certification GO possible ~Nov 30.
- Nov 7, late: DOCTOR (the PC on d810783, 5 updates behind). THE CHAIN TAPE WORKS on Helius free: curve trades
  52 of the last 24 h's 265 triggers (the rule's buys). RPC FIX: 204k used, on course for 1.22M of 1M at the last
  day's rate; that day held the one-off tape backfill (~500 buys since Oct 30), so expect ~0.9-0.95M after it:
  ~280 triggers a day (the chain finder) is the budget note's break-even. The bot's throttle already slows the
  record-only reads; if tomorrow's doctor is still over, slow the insider watch (insider_watch_poll_s 10 -> 20,
  ~-90k) or Helius Developer ($49). UNSCORED: 44 shadow trades open 7+ h: GeckoTerminal never answers for some
  coins (gecko_shadow MAX_LOOKUPS 40, then the trade stays open), and one the bot's look bought counts in the
  certification as -1.0046 stakes forever (cohorts' unresolved), though a dead coin's replay would sell at the
  30% stop: a pessimistic bias in the certification and the below-the-plan warning. Proposed to the owner:
  candles from the chain (the curve's trades) for the coins GeckoTerminal gives up on. Added to doctor (this
  update): how many of the 44 the bot's look bought, and the rule's buys since Oct 30 with a tape (T and M read
  at ~90%). Buyback 328 s (above the 312 s line).
- Nov 7: THE OWNER SAID YES TO ALL THREE ("I don't see why we wouldn't"): test C (registered: research/
  crowd_test.py, `/research crowd`; starts after T and M's read), the "below the plan" score (built:
  memebot/strategy/below_plan.py, in `memebot report` from Nov 8, report only), crowding watch D (built:
  memebot/strategy/crowd_watch.py, in report and doctor; set its alert after ~4 weeks of the bot's own baseline,
  ~Dec 8). RPC plan now ~860k of 1M credits a month (D ~25k, the chain tape ~70k).
- Nov 7: THE AGE CHECK CAME BACK (chain_gaps_check.py --ages 150, mechanism only): of 150 chain triggers of
  unknown age (439 of 1,938 since Oct 31), 82% under 2 h, 6% 2-12 h, 1% over 12 h, 11% still unknown after
  20,000 signatures (very busy curves), none failed. So at most ~4% of triggers are or may be over 2 h (F: ~5%
  of buys). Entries the same as F's (decided 0.884 vs 0.889, filled 0.891 vs 0.894, p90 0.938 vs 0.946); 9%
  first seen at 40%+, 68% of those read 0% below (in F such coins did better). VERDICT: the on-chain finder
  isn't what's losing; nothing found says the bot is broken. That doesn't show the edge is still there: the
  certification and the registered tests decide that. Asked the owner to `memebot update` to ce9d002 (chain
  tape + 312 s alarm; fingerprint unchanged, 1eef0f8e) and send doctor.
- Nov 6: SCREEN A1 SET UP (the owner: "set up A1"; e9fb00b, research/a1_screen.py, STATUS item 10). A cloud
  scheduled task, "A1 weekly scan (memebot)" (trig_01U77CaZr5bMo76HtTXk6Zei), wakes the dedicated session
  session_01V1muctanJdQGMhCnEt1tF5 (the repo checked out) every Monday 00:05 UTC, Nov 9 - Jan 4: it records
  the week's scan and pushes research/a1_screen/scan_<date>.json to this branch; Jan 4's run writes the
  verdict and disables the task. Check after each Monday that a scan landed (`git log -- research/a1_screen`);
  delete the task after Jan 4 if it is still on. Nothing for the owner to do.
- Nov 6: T AND M ARE ON HOLD (STATUS section 2, item 6). They read the trade tape from pump.fun's swap-api,
  refused since ~Oct 30; tapeless buys count toward their 1,200 but can't be flagged. Never run `/research
  entities` until doctor shows the tapes since Oct 30. The owner chose to restore the tape, free only: Vybe's
  free tier is ~310 requests a month (not enough), so it comes from Helius (getTransactionsForAddress, 10
  credits per 100 full transactions): memebot/data/chain_tape.py, strategies.boost.chain_tape (on), rule-passed
  coins only (~70k credits a month), backfilled; the crowd at the buy falls back to it too (053486e; logged as
  an amendment). Unverified until the PC runs it: that the free plan allows the method, its answer's wrapping.
- Nov 6 population check (chain since Oct 31 vs F's board): same trigger rate (286 vs 260 a day); fewer rule buys
  [WRONG, Nov 8, #382: 61 is the look's decision-class count, F's like-for-like is 33.5, so ~1.8x MORE] (61 vs 88:
  the night skip removes F's 17% night buys, most of the gap); first seen earlier (39% under 62% vs 24%: in F no
  different); more read 0% below the high (46% vs 26%: in F those did better, not worse); 23% of unknown age vs 0%
  (the 12 h check passes them; in F coins over 2 h old did worse but were ~5% of buys). No sign the bot is broken;
  the one gap is the unknown ages: offered a mechanism-only check of how many are old.
- Nov 6 doctor (mechanics): chain scan working (280 triggers in 24 h; F's board median was 197 a day), the
  GeckoTerminal fallback IS on (60 results from it in 24 h), certification test 3 (5875f66c) 4 days written,
  36 shadow trades unscored 7+ h, curve tapes 0 and decision paths 0 complete (both need swap-api's trades:
  Vybe's /v4/trades could replace it, untested), BOOST unchanged: 20/20 boosted, 17.58 SOL, 29 buys 11.0 s apart,
  last at 322 s (was ~345 s: watch it, the 300 s sale is still inside). RPC on course for 762k of 1M. The PC
  hadn't installed the 3 updates (the population check) yet. The owner hadn't registered that pump.fun blocks
  them: say such things plainly and up front, not inside a list.
- Nov 6: the owner reports paper losing nearly every day since ~Oct 31 (-10% since the top-up; logged). The
  suspect that can be checked without results: since Oct 30 the bot finds coins ON-CHAIN (pump.fun blocks the
  home connection), a different trigger population from F's board (age often unknown so the 12 h check passes,
  the high unknown so the below-peak check passes, coins the board never listed). Asked the owner to run
  research/source_population_check.py (counts and shares only) and send its table plus doctor.
- Oct 30: THE PC IS BACK and updated (doctor: up to date). pump.fun's board AND swap-api answer 403 (Cloudflare)
  from the HOME connection too, so BOOST saw no coin since the update (last trigger ~Oct 21), 11 shadow trades
  can't be scored and the 24 h follow-ups get no candles. The certification still shows test 2 (6 days): the
  new test hasn't started, so setting changes now are free. Asked the owner: chain-scan, then
  scan_source=fallback and (their call, recommended) shadow_data_source=fallback, then one restart; log the
  data-source switch as an amendment once they say yes. TOTP not set yet. Delete UPDATE_INSTRUCTIONS.md once
  doctor is clean.
- The home PC's power supply died (~Oct 22-23); a replacement was being bought. The laptop runs the bot meanwhile:
  fresh config (`memebot init --bankroll 0.8`), storage.db_path=data/laptop.db, starting_balance 10,
  risk_per_trade_pct 0.3, min/max position 0.05/0.1 SOL, money_manager on (target 10). Paper only. Keep the laptop's
  journal apart; never copy certify_tests.json between computers.
- UPDATE_INSTRUCTIONS.md (repo root, temporary): the owner's step-by-step for the PC's first update. It pins the
  hash to install (the reviewed commit before the note: 2f569d8ffeaa1257). After ANY new commit, move that hash
  to the newest code commit (never the note's own commit) in both places in the note. Delete the note after the
  PC's update.
- When the PC is back: docs/RUNBOOK.md section 1 (stop the laptop bot first; the FIRST update is by hand because the
  PC's Oct 18 version has no `memebot update`: git fetch, check the diff doesn't touch .env/config.yaml/data, merge
  --ff-only the hash Claude gives, restart Windows so the supervisor reloads; then doctor --net, net-check,
  chain-scan if Cloudflare blocks).
- Certification (memebot/strategy/certify.py, CERT_RESULT_VERSION 8): GO needs the score past 1/alpha_j (40/120/240
  for tests 1/2/3), 14+ active days, 1,000+ buys, the last 28 calendar days settled with 20 active and their mean a
  buy >= half the test's, the last 14 days' mean a buy > 0, no broken bound; checked on the written ledger AND on all
  settled days with waiting trades at their worst. The PC's update starts a new test. Plan on no GO before January.
- The edge: jackpot-driven (~1 buy in 13 makes the money; research/TAILS_OCT26.md). F: +4.6% a buy [-1.3, +9.8]
  (all), +11.5% (look-only). Plan on ~+3%.
- Registered tests (dates assume the PC runs daily; research/STATUS.md section 2, docs/RUNBOOK.md section 3): T/M/E
  entities ~Nov 1, night ~Nov 7, P paceconfirm Nov 14 (fixed window, may read "not enough days"), slots ~Nov 20,
  buy level (#347) ~5 weeks after the update, park the give-ups (#351, from Oct 28, 400 give-ups) ~early Dec, cost
  audit (#341: FREEZE and SALT unset; then 14 days of daily --collect), F1/F2 beyond-memecoins forward tests.
- Live sizing after a GO (tail study, corrected by the sizing study Nov 6, research/SIZING_FAT_TAILS_NOV06.md):
  0.05 SOL fixed stakes (`max_position_sol` 0.05 with `risk_per_trade_pct` 0.6: the tail study's 0.3 on 5 SOL
  computes exactly 0.05 and live skips sizes under the minimum, freezing after the first loss), 5 SOL in the
  wallet, kill switch 25%, money manager off, no compounding; the first live stage 0.05 SOL, 1 slot, 1.5 SOL,
  ending at 0.5 SOL lost. Proposed (owner's call, not built): a learned-edge gate and a loss budget counted from
  the start instead of the peak (the peak counts each jackpot as money at risk).
- Hosting: run at home (pump.fun's web hosts Cloudflare-block servers; the shadow book needs swap-api). Buy a UPS.

## 3. How I work (lessons)

- The container has 4 cores. 15 agents at once pushed the load to ~33 and made every test suite take 30+ minutes:
  run at most ~6 agents at a time. The full suite is ~4 min (~1,020 tests) on an idle machine.
- Every agent: isolation "worktree", told to check `git log -1` and fast-forward to the current HEAD, the blinding
  rules, no secrets, no commits, keep edits to engine.py/cli.py/config.py/README small, ruff E,F,W,I at 120, lines
  <= 120 chars, the surrounding code's style (short comments that say why).
- Merging: verify each claim against the code myself; copy new files; `git -C <worktree> diff > patch` then
  `git apply -3 patch`; resolve conflicts by keeping both sides' intent; full suite (or the affected test files when
  the machine is loaded) + `ruff check --select E,F,W,I --line-length 120` on touched files; log in
  research/REVIEW_OCT15.md / Ideas.txt / STATUS.md / EXPOSURE_LOG.md; commit; push. Never commit failing tests:
  open findings become `pytest.mark.xfail(strict=True)` until fixed.
- Read every agent-written doc before committing it (publishing), and grep it for keys.
- A finding the agent "fixed" may conflict with another agent's change (e.g. the buyback monitor's decoder vs the
  live-path test): run the other agents' tests after each merge.
- Date things in UTC (`date -u`); the owner's "morning" isn't a new UTC day.
- `memebot set` now warns when a change touches the certification's fingerprint.
- Fingerprint check: `policy_fingerprint(Config(), boost.FILL_MODEL)` (FILL_MODEL is 5, not 1). On defaults it is
  1eef0f8e since certification version 8 (c482bc9e was version 7: agents based on 34d26cd quote the old one).
  Prefer tests that compare with and without a setting over hard-coded values.
- Never use bare `git stash`/`stash pop` in the main checkout: the stash stack is shared with the agents' worktrees.
- Suggested follow-up tasks the owner starts run as separate sessions and push their own branch (e.g.
  claude/amazing-pascal-fuv016, the RPC cut): `git fetch origin` and `git branch -r` to find them; review, then
  cherry-pick onto claude/eager-volta-xefnr7.
- Research agents follow CLAUDE.md and open ideas.md, whose section 2 holds owner-sent outcome figures: tell every
  agent to read only sections 1 and 3 of it (round 6's bots agent previewed some of section 2, Nov 30).
- Don't `cd` into an agent's worktree in Bash (the session then treats it as the working directory): use
  `git -C <worktree>` and absolute paths.
- A cloud scheduled task that starts a FRESH session gets no repository (sources empty) and no connector tools:
  for this private repo it couldn't clone or push. Give it a dedicated session made with create_session
  (source_url, outcome_branch) and fire into that (persistent_session_id), with a dry run first.
- A registered-test fix: check the agent's scratch copy against main (it may predate a merge), apply by hand,
  log it in EXPOSURE_LOG's Amendments with "before any data was read?", and update the test's own docstring.

## 4. Round 4 (launched Oct 26 ~13:00 UTC, 15 agents): DONE

Merged: runbook (docs/RUNBOOK.md), hosting (research/HOSTING_OCT26.md), the thirteenth review (GO's 14-day mean),
live pause rules (memebot/risk/stage.py, Ideas #356: live only, no change to paper's numbers or the fingerprint),
registered tests audit + calendar (research/TEST_CALENDAR_OCT26.md, Ideas #357: five fixes, logged as amendments).
scorer (research/SCORER_OCT26.md, Ideas #358: built, not frozen), books vs wallet (Ideas #359: live, report only).
landing paths (research/LANDING_OCT26.md, Ideas #360), cold sweep (research/COLD_SWEEP_OCT26.md, Ideas #32: off by
default, live only; the books check counts its moves), security backlog (TOTP for /update /sellall /switch
/restart, a hashed requirements.lock, the --lan dashboard key, 16-char update hashes, normal slippage for /sellall).
RPC budget (research/RPC_BUDGET_OCT26.md, Ideas #361), price data without pump.fun (Ideas #362, merged OFF: the
owner decides whether GeckoTerminal-scored results count; Oct 26 ~15:35 UTC the owner said: leave it off for now),
soak test (research/SOAK_OCT26.md, Ideas #363: six slow reads fixed; the journal's size is the open problem),
USDC/PUMP-quoted coins (research/QUOTE_COINS_BOOST_OCT26.md, Ideas #364: NO), jackpot days
(research/JACKPOT_DAYS_OCT26.md, Ideas #365: NO). ALL 15 MERGED Oct 26 ~18:45 UTC; the short report was sent.

Merge each as it reports (the owner asked: "merge them as they come in").
When ALL of round 4 is merged: give the owner a SHORT report: what each topic researched or built, and whether it
changes the edge or the numbers (the expected result a buy, costs, GO timing, sizing) and how.
Notes for that report (one line a topic, as merged):
- Runbook: the owner's step-by-step guide; no effect on the numbers.
- Hosting: stay at home (Cloudflare blocks servers); buy a UPS; no effect on the edge.
- Thirteenth review: the 28-day rule could pass on a dying edge, so GO also needs the last 14 days' mean > 0
  (version 8); GO can only come later or the same, never sooner; no effect on the expected result a buy.
- Live pause rules: protect the first real-money weeks (stale quotes, slow landings, cost drag, unknown outcomes);
  no effect on paper or the edge; the stage ends on its loss rule ~half the time whatever the edge (decide the
  end-loss, 0.25 or 0.5 SOL, in writing first).
- Tests audit + calendar: five bugs that could have spoiled test answers, fixed before any data was read; the
  calendar (night ~Nov 12, P Nov 14, slots Nov 20, buy level ~Nov 28, graduates ~Dec 11, GO possible ~Nov 21);
  batch the setting changes. No effect on the edge; protects the answers (~11% false-change risk overall).
- Scorer: a second, stricter edge measure (the bot's own decisions, slots, missed and failed buys, real exit code);
  not frozen until the cost audit reads. No effect on the numbers yet; on F it admits 432 of 642 buys (2 slots).
- Books vs wallet: a live check that the SOL adds up (deposits, withdrawals, lost sale proceeds, spam rent); report
  only. No effect on the edge; it makes live P&L trustworthy.
- Landing: keep today's sending path; network fees ~0.33 points a round trip (already in the cost model's range);
  paid relays would cost ~1.9 points a transaction. No change to the edge; leave dynamic fees off.
- Cold sweep: profits above the stake go to a wallet the PC can't touch (off until the owner pins an address and
  turns it on). No effect on the edge; limits what a hacked PC can take to about the stake.
- Security backlog: a phone code for dangerous Telegram commands, exact hashed libraries, a locked LAN dashboard;
  /sellall no longer sells at 25% slippage. No effect on the edge.
- RPC budget: ~0.7M of Helius free's 1M credits a month at today's ~70 triggers a day; a meter and a doctor line now
  watch it. Then the two biggest users were cut where the read decides nothing (off-board watched coins once a
  minute, held curve coins far below graduation every 10 s): ~0.34M now, ~0.93M at 300 triggers a day; same buys,
  looks, ledger and exits on the same markets; fingerprint unchanged. No effect on the edge; costs $49/month (Helius
  Developer) before live or above ~300 triggers a day.
- Price data without pump.fun: GeckoTerminal's candles reproduce the book's results (+0.7 points a trade on F, a
  slight optimism). Off by default; only matters if pump.fun blocks the PC. No effect on the edge at home.
- Soak: the bot stays fast to 180 days after six fixes; the journal grows ~16 MB a day (3.6 GB at 180 days, backups
  ~25 GB). No effect on the edge; needs a pruning decision (migration_curves after 30 days).
- Quote coins: USDC/PUMP-quoted coins get the same buyback but the rule does 13-15 points a buy worse on PUMP coins
  and there are only ~16 a day. No change to the edge; don't extend.
- Jackpot days: no driver predicts a jackpot-rich day; nothing to size by. The market's jackpot rate rose Jul -> Oct,
  so F may overstate the long-run rate by ~a fifth: one more reason to plan on +3% a buy, not F's +4.6%.

## 4b. Round 5 (launched Nov 6, 10 Opus research agents, web research and docs only)

N1 BOOST crowding (alpha decay), N2 MEV/snipers' cost to us, N3 retail memecoin behaviour, N4 crypto anomaly
literature, N5 predictable mechanical flows (BOOST-like buyers), N6 other launchpads + pump.fun changes that
threaten BOOST, N7 smart-money persistence and copy trading, N8 Monte Carlo: edge vs luck (the owner's "simulate
10,000 outcomes"; F only), N9 sizing for fat tails, N10 memecoin bot landscape. ALL 10 MERGED by Nov 7: N10 bot
landscape (#366), N4 anomaly literature (#367), N3 retail behaviour (#368), N8 edge vs luck (#369: a bad week means
almost nothing; +3% vs 0% takes ~100-365 days), N6 launchpads (#370: no other BOOST; pump.fun sped the buyback up on
Nov 4, last buy ~327 s; a fixed 312 s alarm built), N9 sizing (#371: the tail study's live sizing would freeze after
one loss: corrected), N5 mechanical flows (#372: no second BOOST anywhere; F3, F4 and screen A1 proposed), N2
MEV/snipers (#374: ~0.1 points a round trip; sandwich-check must be rebuilt from the chain before live; 54% of
boosted pools are farmed, a risk to BOOST), N1 crowding (#375: the crowd was there when F was measured; no sign it
grew beyond July-August's level; 1-1.5 SOL a coin of extra selling would cancel the edge, so watch it: D), N7 smart
money (#376: copying wallets lost ~23% a trade out of sample; no BOOST filter; nothing to build). The population
check came back (no sign of breakage); the age check too (Nov 7: 1% over 12 h).

## 4c. Round 6 (launched Nov 8 ~05:10 UTC, 20 Fable research agents; the owner: "this time I want real results")

Nov 8 ~06:00 UTC every agent stopped at the weekly limit (reset Nov 9 10:00 UTC) and the container restarted (all
background downloads died). Nov 9 ~15:50 resumed only 03, 04, 10 and 01 (the owner: let a few finish, cut back);
02, 05, 14 and 18 stay paused until those report; 15's collector restarted by me (no agent; 21 coins read, 9 organic
before the cut); 13 is merged (its collector died, 6 coins is its answer).

The bar given to every agent: a number with an honest interval, out of sample or on-chain, or a built-and-tested
change with its measured effect; a clear NO counts; no literature-only reports. Mechanism data any date,
prices/returns only before Oct 17. Public RPC <= 0.3 req/s each (shared), no full test suite. Agents (resume with
SendMessage after a container restart): 01 COSTS_CUT a8275e737abd14464, 02 SALE_LANDING a98379178d6d46bbf, 03
CHAIN_CANDLES (prototype only; wiring waits for the owner's yes) a04bd4b4fa9cf23d6, 04 RPC_CUT a69e168512b3b85f5, 05
FARMED_COINS a49314df2f439ae45, 06 MAYHEM a4b94434c8a5ecf50, 07 AGENT_BUYBACKS aa03e7d6e2223d20f, 08 FEES_REBATES
aa08c45e6ff196ca5, 09 JACKPOT_PREDICTOR ad9eb3aee502e4230, 10 LIVE_DRYRUN a6caf46862c921892, 11 BOOST_FUTURE
ae5c006810ce62781, 12 TEST_CALENDAR ae5b5c3fba36516e8, 13 PAPER_REALISM af6b3f9a4aa3f6bf3, 14 SALE_TIMING
ac327bb98c95fe090, 15 CROWD_BASELINE a50195e164a96df3b, 16 TODAY_SCREEN acf138f23fc5bbbfc, 17 SKIP_RULES
ae0de95707103bb48, 18 G30_CALL a94c65b962e5f2216, 19 REVIEW14 (code) adae50325dff344d8, 20 REVIEW15_STATS
a4ebbe473c4f541d4. MERGED: 09 JACKPOT_PREDICTOR (#377: NO; the crowd's direction flips week to week), 17 SKIP_RULES
(#378: keep every skip; the scanner now counts its own cuts; a 1 h age shadow variant is the owner's call), 19
REVIEW14 (#379: 5 bugs fixed, A1's DCA match fixed; open: the crowd fallback's ~20-60k credits a month, decide with
the RPC cut), 08 FEES_REBATES (#380: nothing left to claim), 16 TODAY_SCREEN (#381: `memebot today` and /today
built), 12 TEST_CALENDAR (#382: sooner, but the unscored trades spoil several), 11 BOOST_FUTURE (#383: alerts built;
auto-pause proposed). 13 PAPER_REALISM (#384: 6 coins, about a wash; ~1 point of padding vs ~0.5-1 of sale latency;
its collector runs on for more coins in the scratchpad's paper_realism folder: re-run `analyse`). 07 AGENT_BUYBACKS
(#385: NO), 06 MAYHEM (#386: NO), 01 COSTS_CUT (#388: fees at the floor; direct instructions save no money), 04
RPC_CUT (#389: -37/38% in the model, on by default; feed_narrow off), 10 LIVE_DRYRUN (#391: works; spam-airdrop
blocker fixed), 03 CHAIN_CANDLES (#392: wired, rescue after ~7 h), 14 SALE_TIMING (#393: vault-keyed sale proposed),
02 SALE_LANDING (#394: NO), 05 FARMED_COINS (#395: not now; a paper test asked), 18 G30_CALL (#396: NO, keep 1.1x),
20 REVIEW15_STATS (#387: amendments C1, W1, W2, A1-1/2/3, TM-1 built Nov 9 on the owner's yes). NOTE for 15's merge:
REVIEW14 already fixed the closed-account bug (skip the wallet); keep that, drop 15's copy. Merge each as it reports
(verify against the code, blinding, read the doc, grep for keys); several touch memebot/cli.py (16, 19, 04): merge
by hand. Then a short report. 15 CROWD_BASELINE: code built, its on-chain baseline still collecting (worktree
agent-a50195e164a96df3b, `research/crowd_baseline_study.py coins --before 4 --after 7`, ~5-6 h, resumable; log
scratchpad/crowd_baseline_a50195_collect.log): when done, run its `report`, paste BASELINE into crowd_watch.py, fill
the doc's TBD sections, then merge (its constants test fails until then). Owner's yes Nov 9 to both: chain candles
for the trades GeckoTerminal gives up on (03 told to wire them, fingerprint unchanged) and REVIEW15's amendments
(all built Nov 9, #387). Open: test C's MAX_DAYS 60 or 90 (before C starts).

## 5. Ideas backlog (anything, however small; strike or move to Ideas.txt when done)

Round 7+ queue (the owner's Nov 30 "don't stop": launch the top one whenever an agent hands back; 6 at a time)
1. (LAUNCHED Nov 30 as round8/xvenue/) Prediction markets across venues: the same event on Polymarket and Kalshi
   priced apart by more than fees and locked-up money (true arbitrage; who may use each venue described generally).
2. (LAUNCHED Nov 30 as round8/positioning/) Crypto positioning signals: funding extremes, open interest,
   liquidations, US spot-ETF flows -> next day/week BTC, ETH, SOL (public keyless data only).
3. The volatility risk premium for a small account: CBOE's PUT/BXM indices vs SPY since publication; crypto covered
   calls if public option history exists; the minimum account each needs.
4. LST discounts on Solana: JitoSOL/mSOL trading below redemption value on DEXes, net of instant-unstake fees
   (history if public, else a forward recorder proposal).
5. Merger arbitrage and SPAC trust arbitrage as a retail investor could do them, vs T-bills.
6. Earnings drift (PEAD) from Nasdaq's public earnings-surprise data, after publication.
7. Sports value betting against Pinnacle's closing line (football-data.co.uk): documented, but books limit winners and
   it is gambling: only with a plain warning; lowest priority.
8. Cheap forward tests to pre-register (owner's yes): the classic 200-day line on SPY; volatility targeting on QQQ.

Strategy and research
- A reported-only 2-slot replay line in the entry-level test, printed only with its verdict (thirteenth review B4).
- Time the sale path in paper: /build + simulate for a watch-only key at each paper sale (#348 B1), then build the
  agent-timed sale ahead for live (B2).
- Free a slot when the coin is dead (no curve trade 20 min and under 0.5x), after the slot test reads (#349).
- Post-buyback drift study on graduates the rule didn't watch, once ~400 follow-ups are kept (#350).
- The 2 s price read and the 3% slippage retries each cost ~1.2 points (hosting study): check whether the sale's
  price poll and its retry slippage can be tightened (the poll study said no for the poll; re-check retries).
- Third slot is the one free lever (+30% stakes): watch the slot test (Nov 20).
- Jackpot predictor at the buy: needs to keep ~89% of jackpots in the kept half to pay; no lead so far.
- Idle money: USDC lending (~5.6%/yr) or JitoSOL (~4.6%/yr) beat every tested alternative strategy.
- A daily "is BOOST still the same" summary from the buyback monitor in the weekly message.
- Pace check around pump.fun's Oct 17 app fee (twelfth review B3): reported only.

Robustness and operations
- Journal size (soak test): prune migration_curves after 30 days + one VACUUM with the bot stopped (saves ~10.6 MB a
  day), backup_keep 3, raise warn_size_mb (trips ~day 85). Ask the owner; deleting data is hard to undo.
- Still on the event loop at 180 days: the after-graduation baseline (~2-3 s daily), the weekly model refit (4.5 s),
  the review context (0.8 s): move to worker threads with their own read-only connections (recipes in SOAK_OCT26.md).
- Switch the ~20 RPC calls that ask for `confirmed` commitment to `finalized` before Solana removes `confirmed`
  (landing study, Oct 26; under Alpenglow both read the same slot).
- Helius Sender SWQoS-only as a second send (needs a signing-guard change for one capped tip): build only if the
  first live stage shows re-broadcasts or expiries (Ideas #360).
- `memebot calendar`: print each registered test's read date and the command (from one table in code), and a
  Telegram reminder the day a test can read.
- A shared research/blind.py helper every study imports, refusing data after the cutoffs (one place for the dates).
- Doctor: an uptime-days line (how many counting days each test has so far: 12 h+ of "up" records).
- Alert when the journal or the -wal file grows unusually fast (normal: ~16 MB a day at 70 triggers a day).
- Re-run research/live_rehearsal.py automatically (fork, nothing sent) after every "pump.fun redeployed" alert.
- Back up certify_tests.json and the verdict files with the nightly journal backup.
- A post-mortem template for any real-money incident (what, when, journal rows, the fix).
- The PC autostart: a check that the supervisor itself is the new code after an update (version in the heartbeat).

Security
- Protected `release` branch the PC follows (owner action on GitHub). TOTP: built (owner runs `memebot totp-setup`).
- The lock (requirements.lock): rebuild it with the command at its top whenever pyproject.toml changes; checked on
  Windows for Python 3.11-3.14. The PC's first update installs from it by hand (docs/RUNBOOK.md section 1 step 3).
- A separate trading wallet with only the stake; cold sweep of profits (round 4).

Data
- On-chain candles for the shadow book (round 4), then the hosting question reopens (a server for live).
- Record the RPC/API usage per hour: built (round 4, the meter); the two biggest users cut (Oct 26, later).
- Keep a data manifest of what each research study needs and where it came from (containers lose data/).
