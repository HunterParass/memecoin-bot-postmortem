# Real money: go or no-go? (Sept 29 2026)

**Verdict: NO-GO. Our bot stays in paper mode.** This page says why, what would change the answer, and
what has to be done before the first real trade. Re-read it after two weeks of paper trading on the
current rules.

**Oct 6 update (research/ROUND3.md, Ideas #251-#254): still NO-GO, more firmly.** On the bot's real rule,
early October's graduates made +25% / +9% / 0% a trade before costs on three days (about break-even after
costs, worse each day), and at the ~90 trades a day a 24/7 bot makes, the sizing in the table below (6.7% a
trade, a 25-30% kill switch) trips the kill switch within ~2 days in every simulated month; on that data no
size and kill-switch setting ends the median month above the start. The paper data from the home PC decides.

**Oct 8 update (research/ROUND3.md 15-18, Ideas #266-#278): still NO-GO.** The cost audit found the shadow book ~4
points a trade too pessimistic, but an independent audit then showed the research's own prices need ~4.5-5 points
of costs, never-graduates lose ~80%, and the live share for the rule as configured (small-buy skip on) is 12 of 16
(75%; 18 of 22 = 82% without the skip). Break-even is ~86-90% graduating; the audit's estimate is about -5% a trade
(90% range -21% to +9%). Oct 8, twenty watches (final): 32 of 41 (78%) as configured, 45 of 54 (83%) without the skip,
44 of 49 (90%) replayed from the bot's own scans; only the home PC's paper trades can say which one the bot really gets.
The skip dropped 13 coins there and all 13 graduated (Jul-Sep said the opposite), and on the 272 October graduates
the skipped kind made +21% a trade against +6% (ROUND3 21): with the skip on, October's graduates made +8.6%, not
+12.6%, so the rule as configured needs ~94% graduating. Turning the skip off is the first change to make. No rule cuts the big losses (the dead-coin exit and
every stop failed out of sample). Built for real money: a 10% limit on the BOOST sale (at 3% ~1 sale in 5 failed
and sold 10 s later into the dump), faster sales, live P&L that no longer counts the refundable token-account rent.

## Why not now

1. **No proven edge.** Replayed trade by trade on every coin it could have bought (all 2,373 downloaded,
   Sept 30; research/POSTMORTEM.md, "Final numbers"): buying at first sight lost −10.8% / −3.3% / −13.3%
   a trade (H1 Jul 21–Aug 21 / H2 Aug 21–Sep 25 / F every new coin Sep 25–28). Today's rule, looking again
   15 s after first sight and skipping climbs made of small buys, made +6.7% / +14.6% / +22.6% a trade,
   +2.29 SOL over the whole period at 0.05 SOL a trade, and +4.7% / +7.5% / −16.7% without each period's
   best coin. The best any version has done, but on history: the skip's cut was chosen on it, the forward
   test is 27 trades, and one trade swings ±117% ("How long until we know" below).
2. **Paper sales before Sept 30 were priced too low.** The bot's on-chain PumpSwap price left out the pool's
   virtual SOL (pump.fun's BOOST, 17.6 SOL a pool), so every paper sale after graduation was recorded 17% or
   more under the real price (fixed Sept 30, Ideas #209). Judge paper only on trades opened after the update
   (`memebot report --since`).
3. **No paper trades on the current rules yet.** The journal's BOOST trades used older rules (buy at
   60% with a −30% stop, then 85% at first sight). The second look started on Sept 29.
4. **The bot's own gate says no.** Live mode refuses BOOST buys until 200+ shadow trades over 14+ days
   average above 0%. Since Sept 29 the gate also uses the second-by-second replay where there is one
   (candles flatter the crashes), and the average must beat 0 by more than one standard error, so a
   couple of lucky coins can't open it. `memebot report` prints the verdict on its "Ready for real money"
   line.
5. **A small bankroll pays more in fees.** The research assumed 0.07 SOL trades. Fixed network costs
   weigh more on smaller ones:

   | trade size | curve buy | pool sell | fixed | round trip |
   |---|---|---|---|---|
   | 0.02 SOL | 3.8% | 2.8% | 3.6% | **10.2 points** |
   | 0.04 SOL | 3.8% | 2.8% | 1.8% | **8.4 points** |
   | 0.07 SOL | 3.9% | 2.8% | 1.0% | **7.7 points** |
   | 0.10 SOL | 3.9% | 2.9% | 0.7% | **7.5 points** |

   On 0.8 SOL, 2–3% of equity is 0.016–0.024 SOL a trade: ~2.5 points a trade worse than the research.
   The results above include costs at 0.07 SOL.
6. **The live path has never sent a transaction.** Buying through PumpPortal, selling through Jupiter,
   the pre-send simulation and the priority fees are all tested offline only. The cheaper route (#86,
   `execution.router: build`) has been simulated on live coins with `memebot swap-check`: on Sept 29,
   buys and sells on the curve and on PumpSwap would all have landed. Nov 8-9 (research/LIVE_DRYRUN_NOV08.md):
   the bot's own executor, stopped at the send, built and simulated 18 buys and sales on today's chain (after
   pump.fun's Nov 4 change): no program, layout or route error; a spam airdrop in the wallet would have blocked
   every trade (fixed), and `live-check --swap` works again without pump.fun's web APIs (run it at home once).

## What would make it a go (all of these)

**Our own data, on the current rules**

- [ ] `memebot report`: *Ready for real money: YES* (200+ shadow trades over 14+ days, above 0% by more
      than luck, second by second where replayed).
- [ ] Paper BOOST trades over the same two weeks: 50+ trades, averaging above +2% after fees, and still
      positive without the single best trade.
- [ ] The report's paper-vs-shadow line shows a gap under 3 points (paper fills match the replay).
- [ ] The BOOST switch was ON for a real share of those two weeks. If it is mostly OFF, live trading would
      barely trade. (Oct 3, #222: the switch now reads the graduation share, so it should be ON whenever
      the BOOST works; OFF means fewer than ~64% of the last 50 shadow trades graduated.)

**Everything else we know**

- [ ] A fresh forward test on the coins since Sept 28 (re-run research/fast_grads_download.py, then
      research/first_sight_study.py) comes out positive.
- [ ] The insider alarm's watch line in `memebot report` has been read. Whether it should sell is a
      separate decision (`insider_alarm`), not a condition for going live.

**Running it from home**

- [ ] The home PC ran `memebot supervise --paper` for 7 days in a row without an unplanned stop (no
      heartbeat alert emails).
- [ ] From school: Telegram `/status`, `/pause` and `/sellall yes` all answer. They are how you stop it.

**You**

- [ ] Only money you can afford to lose completely. Most memecoin traders lose, and this strategy loses
      ~88% on every coin that doesn't graduate.
- [ ] If you're under 18, a parent or guardian is in on it. Exchanges need an adult to buy SOL anyway.

## Before the first real trade

| # | What | Why |
|---|---|---|
| 86, 218 | `execution.router: build` and 0.0001 SOL priority fees (the defaults since Oct 5) | Swaps from Jupiter's fee-free router, assembled, checked and simulated by our bot: no PumpPortal 0.5%, no Jupiter fee; the book's round trip at ~0.05 SOL falls from 8.0% to 6.1%. An older config.yaml needs `memebot set execution.router=build execution.priority_fee_sol=0.0001 strategies.boost.priority_fee_sol=0.0001`. Run `memebot live-check --swap` the week you go live: it simulates a buy and a sell on live coins without sending |
| 134 | ~~A staked "sender" RPC (Helius Sender)~~ Not needed (Oct 5) | BOOST has no stop and speed doesn't change the result (#220); the executor re-broadcasts until confirmed. Revisit only if live transactions fail to land |
| 132 | `execution.dynamic_priority_fee: true` | Pays the going rate on the coin's own pool instead of a fixed fee (until Oct 11 it asked about pump.fun's program and always paid the floor, #299). Its ceiling, `priority_fee_max_sol`, was 0.003 (6% of a 0.05 SOL trade); 0.0005 since Oct 13. An older config.yaml that sets 0.003 keeps it. **Oct 26 (research/LANDING_OCT26.md): leave it OFF for the first live stage.** On 28 of 30 BOOST sale pools it would sit at its 0.00005 SOL floor (it reads each slot's lowest landed fee, mostly 0), below today's fixed 0.0001, which already beats ~75-94% of landed trades; one known fee while landing is measured |
| 299 | The Oct 11 live-path fixes (Solana's 200 ms slots) | A dropped sale is known dead at ~30 s, not 45 s; a stale build is rebuilt, not sent; a failed sale books its fee; swaps ask for the compute they use; one slow sale no longer freezes the other coins' exits. Tested offline (tests/test_live_audit_oct10.py); `memebot live-check --swap` the week you go live |
| 133 | Keep `execution.simulate_before_send: true` (the default) | A broken or malicious transaction is caught before it's sent |
| 131, 218, 235 | BOOST buys at `strategies.boost.buy_slippage_bps: 800` (the default since Oct 3) | Sandwich bots take up to the slippage limit; 8% refuses 0–1.2% of buys (research/COSTS.md). Measured Oct 5: 0 of 4,326 curve buys and 0 of 1,202 sales at our size (0.01–0.1 SOL) were sandwiched on 74 BOOST coins; after the first live week, `memebot sandwich-check` checks our own fills (Nov 7, research/MEV_SNIPERS_NOV06.md: 96% of sandwiches now span blocks, which that check, same-slot and on pump.fun's blocked trade list, can't see; read across blocks, 6.4% of curve buys of our size sat inside a sandwich-shaped round trip, ~0.06 points a buy, and 0 of 144 sales: keep the limits, rebuild the check from the chain before real money). Sept 29's "5–10% skips the fast graduators" was at first sight; with the look at +15 s the price barely moves before the buy lands |
| 269, 270, 271 | `strategies.boost.sell_slippage_bps: 1000` (the default since Oct 8), faster sales, rent booked as refundable | At 3% the BOOST sale failed on 13–26% of trades and the retry 10 s later cost ~1.2 points a trade; 0 of 1,202 sales at our size were sandwiched. Each second of sale latency costs ~1 point. Before Oct 8 every live trade's P&L read ~3% low (the token account's rent, refunded at the close, was booked as a cost). Optional: `strategies.boost.priority_fee_sol: 0.00002` once real fills show buys land (Ideas #272) |
| 222 | The shadow switch on the graduation share, not the average | Replayed on today's rule, "last 20 trades above +5%" kept -327 of +1,433 points in Jul–Aug and the result flips with the window (research/EXTERNAL_STRATEGIES.md). A graduation switch almost never trips on healthy history and still catches a broken run. Built Oct 3 and on by default (`strategies.boost.shadow_gate_mode: graduation`, last 50 trades, off under ~64%): check your config.yaml doesn't set `average` |
| 260 | `memebot tax-export` (built Oct 8, a full ledger Oct 26) | Every real trade is recorded with its fees and SOL/USD; at year end `memebot tax-export --year 2026` gives an accountant a ledger of every acquisition and disposal in CAD, business or capital (research/TAX_CANADA_OCT26.md), and a Koinly CSV. Also keep the wallet's own history from a block explorer, and note deposits (their cost: `--sol-cost`) and withdrawals |
| – | A fresh wallet holding only the stake (`memebot wallet new`), backed up offline | The key never leaves your PC, but keep the risk small |
| 309 | The security steps at the end of research/SECURITY.md | The code now checks every transaction it signs, every graduation on-chain and every mint before a buy, and Telegram's `/update <hash>` installs only the version you saw. Yours: keep the wallet small and move profits out, keep the key file outside the ClaudeBot folder, GitHub two-factor, Telegram two-step verification, and `memebot live-check --swap` must pass (the guard refuses Jupiter instructions it doesn't know) |
| 311 | The live path, rehearsed (Oct 13) | Real trades on a mainnet fork (research/live_rehearsal.py): the bot's own live code, Jupiter's real routes, pump.fun's real programs, no money. It found that the signing guard refused Jupiter's new route_v2 (every live trade would have failed; fixed), then ran four BOOST trades end to end. Real costs there match the cost model (1.25% each way, ~0.0001 SOL a transaction). Re-run `python research/live_rehearsal.py curve` and `pool` the week you go live |
| 294, 298 | Bankroll and size (Oct 11) | The bot sizes BOOST at `risk.risk_per_trade_pct` ÷ 30% (1.5 today: 5% of equity) and real money skips any trade under `risk.min_position_sol` (0.05). So 0.8 SOL at 5% never trades live (0.04 SOL). research/bankroll_floor_study.py, eight weeks simulated: the smallest setup that grows in the median is ~10 SOL at 1% a trade (`risk_per_trade_pct` 0.3) when 85% of buys graduate (+10%, 41% of runs below start), ~5 SOL at 2% (0.6) at 88%, and none at 82%. A bankroll of exactly minimum ÷ size freezes after its first losses: fund ~2x that. Read the graduation share first, then pick the bankroll |
| 199 | Kill switch sized to the strategy | Paper ignores the kill switch now (`risk.paper_ignores_pauses`), real money doesn't. Replayed over 300 trades, a 25–30% kill switch trips in 97–100% of runs at 5–7% a trade, good months included; at 2% a trade a 40% kill switch trips in ~7%. Pick `risk_per_trade_pct` and `max_drawdown_pct` together, from that table (POSTMORTEM, Sept 30) |
| 207 | Trade size vs fees | Today's rule by trade size (Sept 30, per trade Jul–Aug / Aug–Sep / Sep 25–28): 0.01 SOL +1.6 / +9.5 / +17.6%, 0.02 SOL +5.2 / +13.1 / +21.1%, 0.05 SOL +7.3 / +15.2 / +23.2%, 0.10–0.25 SOL +7.8 / +15.6 / +23.6%, 1 SOL +5.6 / +13.3 / +21.1%. Fees stop mattering around 0.05 SOL; above ~0.25 SOL watch for sandwich bots (#204) |
| – | First live week | `risk.max_open_positions: 1` and the smallest size. The point is to check fills and landing times against paper, not to make money. Since Oct 26 this is the first live stage below |

## The first live stage (Oct 26, round 4)

The stage research/STATUS.md section 3 proposes (0.05 SOL fixed, one position, 100 round trips or 14 days, the day
paused at 0.10 SOL lost, the end at 0.25 SOL lost or 0.25 SOL down from the peak, its timing, cost and pause rules)
is an **execution check, not a profitability test**. It measures what nothing without money can: landing times,
failures and costs on our own fills. Freeze it before the first order and start it only with your approval.

**Expect it to end early, whatever the edge** (research/TAILS_OCT26.md section 4, the stage simulated as proposed at
~20 buys a day; 0.25 SOL is 5 stakes, about one bad day's spread):

| Edge a buy | Ends on its loss rule | After a median | Reaches 100 round trips | Ends in profit |
|---|---|---|---|---|
| F's (+11%) | 35% | 55 round trips | 65% | 80% |
| +4% | 51% | 52 | 49% | 61% |
| +3% | 54% | 53 | 47% | 58% |
| zero | 61% | 50 | 39% | 46% |

So read it as an execution check only. ~50 landed round trips measure landing times and failure rates well enough,
but an early end says nothing against the edge (half the stages at +4% end that way), and a profit nothing for it
(46% of zero-edge stages end up). **The end-loss is your decision, made in writing before the first order:** 0.25 SOL
(as proposed) gives the measurement in about half the stages and ends the rest after ~50 round trips; ~0.5 SOL (10
stakes) is what it takes to reach 100 round trips most of the time, at up to twice the money at risk for a
measurement 50 round trips mostly give already. The result must not change it.

**What the bot enforces** (memebot/risk/stage.py, execution/live.py; tests/test_live_stage_oct26.py):
- No entry on a quote over 2 s old: a buy whose route quote is over 2 s old at the send is refused unsent (a missed
  buy costs nothing). Sales, urgent or not, and profit sweeps are exempt: refusing a sale keeps the stake in a coin
  being sold for a reason (each second a BOOST sale lands later costs ~1.2 points), its minimum out is held to our own
  price floor whatever the quote's age, and the 10 s rebuild still guards its blockhash.
- New buys pause after: a decision-to-landing delay over 20 s; 2 landings over 10 s within 10 in a row; from 20 round
  trips on, execution drag more than 2 points a round trip over the cost model's estimate made at the decision (what
  the buy and its sales paid short of the decisions' own prices, plus every transaction fee, failed sales and failed
  buys included); an unknown outcome (a transaction sent and never settled).
- A pause sells nothing: open positions are still managed and sold. It is saved with the risk state (a restart keeps
  it), sent by Telegram and email with the rule and its numbers, and nothing loosens by itself: only `memebot
  reset-kill-switch`, after a written diagnosis, clears it. The rules then read only the orders after that reset.
- `memebot report` has the stage's lines (round trips of 100, day of 14, each rule's reading, buys by priority fee for
  #272, the pause in force); `memebot doctor` and `memebot status` show a pause. Paper computes the same rules on its
  simulated steps and only says when real money would have paused; it trades on, its buys labelled as before.

**Not enforced by the code (yours to set or watch):**
- The size: 0.05 SOL fixed and `risk.max_open_positions: 1`.
- The length: the report counts the round trips and the days, says when either is up and reminds you of the review
  by hand after the first 10; stop it then (`/pause`, or `mode: paper`).
- The loss limits in SOL: the daily limit and the kill switch are percentages of equity. On a bankroll of B SOL,
  `risk.daily_loss_limit_pct` 10/B and `risk.max_drawdown_pct` 25/B (50/B for a 0.5 SOL end) set them from the
  start. They count an open position at its value when it's down, not as lost: at most one stake apart with one slot.
- A balance or position mismatch, a duplicate transaction, a program change (an alert only) or a sandwich: the
  reconciliation, the alerts and `memebot sandwich-check` show them; the pause is yours.
- The buy-fee experiment (#272): the random 0.0001 / 0.00002 SOL assignment isn't built. Its non-inferiority margin
  must be frozen before it is; the report already counts failures and landing times by the fee each buy paid.

## How to go live (only when every box above is ticked)

1. `memebot wallet new`, back up the file offline, and send it only the stake.
2. `.env`: `MEMEBOT_WALLET_KEYPAIR_PATH=wallet.keypair.json` and `MEMEBOT_I_UNDERSTAND_THE_RISKS=yes`.
3. `config.yaml`: `mode: live`, plus the size and first-week settings above.
3b. `memebot new-journal`: real money starts on a fresh journal (the paper one is kept). The bot refuses to start
    live on a journal with paper trades in it: paper positions, the paper kill switch and paper equity would
    carry over (engine audit, Oct 6).
4. `memebot restart` (or `memebot supervise`), and check `memebot status`.

## How to stop

- From the phone: `/pause` (no new buys), `/sellall yes` (sell everything), `/killswitch` (stop all trading).
- At the PC: set `mode: paper` in config.yaml, then `memebot restart`.

## How long until we know (Sept 30)

One BOOST trade under the check rule swings about ±117% around an average of a few %: the typical trade
loses ~9%, and a rare 10x coin makes the month. Replaying the history's real trade mix (the check rule's
~300 buys, shifted to a chosen true edge), the chance that the readiness gate says GO:

| True edge a trade | 200 trades | 500 trades | 1,000 trades |
|---|---|---|---|
| −5% | 3% | 2% | 1% |
| 0% (break-even) | 11% | 12% | 12% |
| +5% | 31% | 47% | 64% |
| +10% | 61% | 87% | 98% |

That is with today's bar (average above 0 by one standard error, `live_min_shadow_sd: 1`). At two standard
errors a break-even strategy almost never passes (0–1%), but a real +5% edge passes only 3% / 9% / 19% of
the time. Proving +4% a trade at the usual 95% needs ~3,200 trades; at ~10 of our bot's buys a day, most of
a year. So:

- Two weeks of paper can rule out a clearly losing rule, not prove a winning one. A GO at 200 trades is a
  1-in-9 chance of luck if the true edge is zero.
- The numbers that settle fastest are the ones to watch first (see the next section): graduation share after the look, the
  typical (median) trade, the jackpot rate per 100 trades, and first sight vs look again on our own coins
  (`memebot report`).
- If the gate says GO early, the only sensible real-money size is one you are fine losing entirely.

## Read the graduation share first (Oct 1, Ideas #212)

`research/failfast_study.py` resamples today's rule's 441 historical trades. Two findings:

**The rule needs about 80% of its buys to graduate to break even.** A graduated trade averages about +21%
(sold into the BOOST), and one that never graduates about −85%. So the average is roughly
g × 21% + (1 − g) × (−85%), which is zero near g = 80% (84% on H1, 78% on H2; 74–86% in the resampling).
The long history periods are **called coins**, picked by a call channel, and 84–90% of their buys graduated.
On **every new coin** (the forward test F, Sept 25–28, which is what our bot sees) it was 74% on 31 trades.
That is below break-even, and F's average was positive only because of one big coin (−17% a trade without
it). With 75% graduating and called-coin-sized winners, the rule averages −5% a trade. The graduation
share settles far faster than the average: ±4 points at 100 trades, ±3 at 200.

**A broken run shows in the middle trades and the graduation share, not the average.** At a 5% false alarm
each, the scorecard's verdict now flags "something looks broken" when the average without the best and worst
10% of trades, or the graduation share, falls below what fewer than 1 in 10 healthy runs show at that trade
count. Healthy here means every new coin's 75% graduating:

| Trades | Middle 80% below | Graduated below | Catches: fills 15 pts worse / no BOOST pop / 60% graduating |
|---|---|---|---|
| 50 | −37% | 64% | 41% / 42% / 72% |
| 100 | −33% | 68% | 61% / 65% / 95% |
| 200 | −29% | 70% | 85% / 90% / 100% |
| 500 | −26% | 72% | 100% / 100% / 100% |

The average alone catches less at every count. The old verdict ("average above 0 and 75%+ graduating")
said "different from the history" in about 80% of healthy runs at 75% graduation, so it is gone. When nothing
looks broken, the verdict reads the graduation share against the ~80% break-even: above, below, or too close
to call (±1.64 standard errors).

## Our first live week (Oct 2, Ideas #213, #214)

169 shadow trades (Sept 25 - Oct 2, research/shadow_oct2.csv): +14.9% a trade, typical +0.6%, 90.5%
graduated (break-even ~80%), 4 jackpots. Resampled, there's about a 92% chance the true average is above
zero (85% after a 3-point allowance for real fills). Without the best coin it's +5.5%, without the best
three 0.0%: two or three big coins carry each week, as in the history. The BOOST itself shows no sign of
wearing off over 10 weeks, though more traders now crowd the last climb. Still paper only: 169 trades is
a few percent of the ~3,200 it takes to prove a +4% edge.

## What to expect even if it passes

The results have a heavy tail: most days end a little down, and a few coins make the month. At ~20 BOOST
buys a day (the forward test's rate), 0.04 SOL a trade and +3% a trade, that's about 0.024 SOL a day,
around $3. The point of going live would be to prove the edge on real fills, not to get rich. The
honest alternative, if two weeks of paper don't clear the bar, is that this market has no retail edge
our bot can reach, and it stays in paper.
