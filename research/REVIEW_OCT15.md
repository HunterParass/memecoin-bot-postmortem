# Outside review, Oct 15 (ChatGPT, read-only, at commit e7e320f), checked against the code

The reviewer read the docs and code, ran nothing, and left the held-out data alone. Each finding below was checked
against the files it cites; all nine hold. What each means for us and what we do about it:

| # | Finding (short) | Checked | Matters for | What we do |
|---|---|---|---|---|
| 1 | The real-money gate, the size line and the break-even replay the 300 s sale, not the hybrid + agent-timed sale the bot trades (cli.boost_book passes only the stop, the sale time and the time stop; Ideas #301 noted it, never fixed) | holds | the go/no-go itself | **Done Oct 15:** each closed shadow trade also gets a result under the bot's exits (the hybrid), from its stored 1-second path, else its candles; the gate, scorecard, break-even, size line and live-check read it (tests/test_policy_results.py). The agent-timed sale isn't in it (it needs the agent's buys; ~+1 point, so the numbers stay a little conservative) |
| 2 | The break-even bar is an estimate (measured from 5 graduates and 3 never-graduates) but the scorecard treats it as fixed: only the graduation share gets a +- | holds | reading "85% vs ~86% needed" | **Done Oct 15** with finding 7's score: the report's "day-resampled" line (whole days resampled together: the share, both means, the break-even) |
| 3 | The agent-sale validation picks the agent wallet partly from trades after the sale decision (agent_sale_validation.identify uses g+285..312) | holds | #263's +1.06 | Small: its early-only sensitivity was +1.02 [+0.19, +1.92]; the bot itself detects the agent by supply, not by wallet. Read the agent sale's own paper fills when the export comes |
| 4 | Paper sleeps for its latency, then fills at the price from before the sleep (execution/paper.py): a falling price never costs paper anything | holds | paper's optimism, most in dumps and for the agent's ~3 s lift | **Done Oct 15:** paper re-reads the coin's price on-chain (curve or pool) after its latency and fills against that (tests/test_paper_requote.py) |
| 5 | Trades over an hour keep only their first 15 minutes of 1-s prices (PATH_MAX_WINDOW_S, EARLY_PATH_S), so the 2 h never-graduates fall back to candle prices | holds | the never-graduates' loss, the biggest number in the break-even | **Done Oct 15:** the 2 h curve sale is priced on the curve's own trades (a curve's price moves only when someone trades, so the last trade before the sale is what a sale gets then); one lookup a trade, the gate uses it, and the report's "never-graduates' time-stop sales" line shows it beside the candle price (tests/test_policy_results.py). Our own impact on a dead curve (~0.05% at our size) stays inside the book's cost allowance |
| 6 | The night skip has the thinnest evidence of the adopted rules, and the export plan had dropped the original interval and let a search over other hours stand in for it | holds (my wording) | the night decision | Fixed Oct 15, before the export exists: one primary test, the Oct 10 rule unchanged; other hours reported only (research/STATUS.md) |
| 7 | Far more than ~300 tests were run (an 1,800-rule sweep, 1,080 combinations, a 29-cell hybrid grid); the gate is consulted again and again at one standard error | holds | how much to trust a GO | **Report score built Oct 15** from the reviewer's spec (memebot/strategy/certify.py): a betting score on whole days (mixture of bets 1/16..1/1024, GO at 1/alpha_j with alpha_j = 0.05/(j(j+1)), 14 days and 1,000 buys, the last 14 days positive, an 8-stake daily loss budget), its test starting at the first midnight after the pull and renewed when the settings change; plus whole-day resampled intervals for the graduation share, the mean and the break-even (finding 2). In `memebot report` next to the current gate, which still decides. A zero-edge simulation stays under the false-GO bound (tests/test_certify.py) |
| 8 | The bankroll study pools 270 graduates with only 9 never-graduates (mean ~-67%, vs ~-81% elsewhere: ~2 points a trade worse) and leaves out the kill switch and overlapping positions | holds | the bankroll table (#298) | Note it there; rerun with the export's never-graduates |
| 9 | Live: an urgent sale goes out when the simulation is unavailable (only the static route checks remain); without the transaction's record, a fill is measured from the whole wallet while other exits run at the same time | holds | real money only | Before real money: the urgent fallback for sales only, logged loudly; the wallet fallback serialized (or the fill left unknown) so two trades can't blur each other |

The reviewer's three new test ideas (decisions unchanged by future data; outcomes collected for every eligible
buy, the unresolved ones booked as total losses; the result without each of the five biggest launch operators) are
sound and go in Ideas.txt as leads.

## The reviewer's dry run of its go/no-go (Oct 15), checked

On research/shadow_oct2.csv (the only trade-level file in the repo): 169 buys, +14.872% a trade, 90.5% graduated,
+5.48% without the best coin, score 1.686878 on the 6 whole days: all reproduced exactly here. Its own verdict:
insufficient data (6 days, 152 buys), as designed. At a zero edge its simulated test said GO in 0.03% of two-year
runs. Its time-to-GO table is optimistic for two reasons it partly states: it resampled only 6 days (their spread is
about half a single trade's, so the bad swings are missing) and ran at that week's 25 buys a day (the shadow book now
records ~100). It found a real weakness in its own design, which our version shares: tests that renew on a timer,
each needing a higher bar, leave a chance of never passing even with a real edge. To revisit once real data is in:
one test per settings version instead of a 90-day timer. Its break-even share on that week: ~75%, 95% range 69-83%.

## The live-path audit (Oct 15, ChatGPT read-only at 9e606a0), checked and fixed

Ten findings on the real-money path (paper unaffected except 8 and 10). All ten hold against the code; all ten are
fixed, each with a test that injects the fault (tests/test_live_path_audit_oct15.py; two were mutation-checked: the
test fails with its fix taken out). Real money was never on, so nothing was lost.

| # | Finding (short) | Checked | Fix |
|---|---|---|---|
| 1 | An urgent sale signs a third party's transaction unchecked when the simulation is unavailable (PumpPortal; Jupiter /order) | holds on the two non-default routers; the default /build route's instructions are checked one by one (check_route) | PumpPortal and /order transactions are never signed without a simulation, urgent or not, whatever `simulate_before_send` says: the sale fails and retries. /build keeps its urgent fallback, logged as an error |
| 2 | A stop mid-trade: a buy is journaled only after it settles; a sale's row and its position are two writes with a wallet read between them | holds | Every live transaction is journaled (signature, side, size) just before it is first sent; the outcome replaces that row. A sale and its position are one commit, before any await. A buy that landed while the bot was down (or came back unknown) is adopted as the position it would have been, from its record, else the wallet's tokens for the order's SOL after 2 min |
| 3 | One zero read closes a position; a failed look-up writes it off for good | holds | A zero read closes only if a fresh read 30 s later agrees. A look-up that fails postpones the close (up to an hour, then the write-off names the signatures to check) |
| 4 | Retries widen any sale to 9,900 bps (a 99% loss signed for) | holds | `execution.max_slippage_bps` (5,000): a normal sale stops at the emergency limit (2,500), an urgent one at 5,000 |
| 5 | Without a transaction record, two sales measured from the wallet each book both | holds | No wallet-wide SOL ever: a sale without its record stays unknown until the record prices it; a buy reads its own coin's tokens and the order's SOL |
| 6 | Jupiter /order: a timed-out execute escapes without its signature | holds (non-default router) | The signature is journaled before execute; a failed execute is an unknown outcome with it |
| 7 | The minute's wallet read can span a buy and deduct it twice | likely, as stated | Every order bumps a trade epoch at its start and end; a wallet read that spanned one isn't taken (the next quiet minute is) |
| 8 | A sale that nets less than its fees is booked as a positive amount | holds (live: abs(); recovery and paper: clamped to 0) | Signed proceeds everywhere (live, recovery, paper) |
| 9 | Failed-sale fees leave the cash but not the position's result | holds | They are charged to the position (its result and its fees) |
| 10 | Paper fills at the decision's old price when its price re-read fails | holds | A failed re-read fails the paper order (live can't trade then either); no reader keeps the old price |

Fork rehearsal re-run on this code (Oct 15, research/live_rehearsal.py pool, a graduated October coin, 0.05 SOL):
buy and sale both OK through the bot's own LiveExecutor, the book -5.60% against the wallet's -5.59%. The curve
mode needs pump.fun's coin list, which refuses this cloud server (HTTP 403): run `python research/live_rehearsal.py
curve` on the home PC before the first real trade. Still open from earlier: #272/#288 on the first real fills.

## The fix review (Oct 15, ChatGPT read-only, the diff 0165f3a..b0416fb), checked and fixed

It re-read the ten fixes: 1, 4 (under defaults), 5, 6, 7 and 8 closed; 2, 3, 9 and 10 partly; and six new problems,
two of them made by the fixes themselves. Every claim checked against the code holds. All fixed, each with a fault
test (tests/test_live_path_audit_oct15.py, the r-tests; the adoption fixes mutation-checked):

| Claim | Fix |
|---|---|
| A failed pre-send journal still sent the transaction | A buy that can't be journaled first isn't sent (a missed buy costs nothing). A sale still goes out, logged: a late exit can cost money, a missing journal row only a booking the wallet still holds |
| A buy's recovery record was cleared even when its position failed to save; the same for adoption | Cleared only once the position is on disk |
| `Store.trade` had no rollback: a failed position write left the trade update pending for the next commit | All or nothing: rolled back on any error |
| A recovered sale (`_close_missing`) still wrote the trade, awaited the wallet, then saved the position | One write before any await |
| "No record" was treated as "no sale"; one found sale closed a position another unresolved sale may have sold | Look-ups answer landed / failed / missing; a position closes only when its found sales cover its tokens or nothing is unresolved; missing waits up to an hour (looked at once a minute) |
| After the hour, the write-off was final | Its unresolved sales are looked up with every reconciliation for a week; a landed one is booked to the closed position |
| Adoption read the pending list, waited on the node, then wrote the old list back (a buy journaled meanwhile was lost); two adopters could both adopt | One adopter at a time; the list is re-read before it's written; the coin is checked again for a position after every wait |
| A pending buy was dropped on one zero read | Only when its record says it failed, or the wallet reads empty twice a minute apart long after its blockhash died |
| Estimated buy costs (no record in time) became final | Flagged as estimated and corrected from the record when it turns up |
| A skipped wallet sync could keep a double-counted recovered sale in the cash that sets the kill switch's peak | The risk checks wait for the next clean wallet read |
| `max_slippage_bps` wasn't absolute (`max()` with the emergency limit) | Absolute |
| Failed-sale fees were saved separately from the failed trade | One write |
| Paper filled at the old price when the chain answered without a quote | No quote is no price: the order fails |

Kept on purpose (its third "riskiest path"): an urgent sale on the default /build route may still be signed when the
simulation is unavailable. check_route has read every instruction by then: only swap programs, nothing of ours sent
to anyone else, and the swap instruction's own on-chain limits (at most the order's input, at least its minimum out)
checked. ~~The worst an unsimulated urgent sale can do is fill at its minimum~~: round 3 showed this didn't hold (below).
The fork rehearsal's pool round trip passes again on this code (the book -5.60%, the wallet -5.59%).

## Round 3 (Oct 15, the diff b0416fb..02a3334), checked and fixed

The round-2 fixes held where it looked (adopter races, rollback, the slippage ceiling, failed-sale fees, empty paper
quotes). The new correction code didn't, and the loss bound above was wrong. Every claim holds; all fixed, with fault
tests (the q-tests; the direction check and the once-only correction mutation-checked):

| Claim | Fix |
|---|---|
| **The urgent /build bound didn't hold:** a direct pump.fun/PumpSwap instruction's limits were checked without its direction, so a sale could carry a buy of the same coin whose SOL limit was compared with the sale's raw token budget (millions of units): a tampered route could have spent SOL instead of selling | A direct pool trade must go the order's way (a buy instruction only in a buy order, a sell only in a sale), so its limits are read in the right units. With that, the bound in the paragraph above holds |
| A late sale could be credited again after a stop between the credit and its removal from the pending list | Applied once: a landed row for that signature means it has applied; the credit, its trade row and the pending list are one commit |
| A correction whose write failed was still marked done; the in-memory position changed first | It stays pending; memory changes only after the write holds |
| An estimated buy cleared its recovery record before registering its correction; a write-off saved before registering its late sales | Both in the same commit as the position |
| The cash-dirty guard didn't cover a position's close or the profit sweep | Neither moves the risk peak nor banks on an unconfirmed cash figure |
| A correction left the trade rows and fees behind | The sale's row becomes the landed sale and its fees join the position's; an estimated buy's row takes the record's SOL and fees, marked as corrected |
| An unreadable record counted as "failed" | Only a readable record of a transaction our wallet wasn't in is a failure; no meta or unparseable balances are unresolved |


## Round 4 (Oct 16, the diff 02a3334..a3f2631), checked and fixed

The round-3 fixes held where it looked (the replay window, failed corrections, cash-dirty on closes and sweeps,
trade rows and fees, the opcode reversal). Five new findings, all holding; all fixed, with fault tests (the w-tests;
the swap-slot rule, the booked-sales filter and the copy fix mutation-checked):

| Claim | Fix |
|---|---|
| **An urgent sale could still sign a plain SOL transfer as its "swap"**: nothing required the swap slot to hold a swap, and a SOL transfer only had to land in one of our accounts (into one of our token accounts, out of the spendable wallet, with no sale) | The swap slot must hold a Jupiter exact-in route or a pump.fun/PumpSwap trade. SOL leaves the wallet only to wrap a buy's input, into our wrapped-SOL account, at most the order's amount in all; a sale route may move none. The real /build buy and sale (fixtures, fork rehearsal) still pass. With the direction check of round 3, an unsimulated urgent sale is now bounded by its own limits |
| A partial sale whose settlement write failed, its proceeds then saved by an ordinary position save, could be booked again by the recovery or a late correction | Each position keeps the signatures whose proceeds it holds (booked_sigs, saved with it whichever write saves it); recoveries and corrections skip them. A refused settlement write is kept and retried every minute until it holds |
| An estimated buy whose settlement failed lost its correction, and adoption dropped its record because a position row existed | The position remembers the buy that opened it and whether its cost was estimated; adoption settles such a buy from its position (trade row, recovery record, correction in one commit); the settlement write is retried too |
| A pending entry correction without its buy row (the previous revision could leave one) was deleted as "already corrected" | Three outcomes: applied, already, unresolved. Without a buy row the record's row is written and the entry corrected; without a position it stays pending |
| Some incomplete records (no account keys; no token balances) still counted as "failed" | Only a complete record (keys, balances and token balances present) of a transaction our wallet wasn't in is a failure |
| Correcting a closed position saved it with its full size as "remaining" (`dataclasses.replace` re-ran `__post_init__`) | A plain copy, every field kept |

## Round 5 (Oct 16): ChatGPT as an attacker (one API or one RPC node, not our key), at 5a9b96e

Seven findings. Every acceptance path it named exists in the code; all are closed (the v-tests, plus the sweep test
in tests/test_signing_guard.py):

| # | Attack | Fix |
|---|---|---|
| 1 | A tampered Jupiter `/order` response: a plain transfer to the attacker in place of the swap, with `slippageBps: 10000` so our minimum became zero. **The profit sweep (on by default) signed `/order` transactions.** | A real run signs nothing built whole by someone else: `/order` and PumpPortal are refused for live trades (and live start refuses `execution.router` other than `build`). The sweep goes through `/build`, where every instruction is read. The order's minimum out uses our slippage only |
| 2 | Either whole-transaction builder adds a CloseAccount of one of our empty token accounts to the attacker (unwatched by the simulation) | Closed by 1 (those builders aren't signed); on /build, check_route only lets a close pay us |
| 3 | Closing the input account skipped the simulated token-spend check | A closed input account counts as spending everything it held |
| 4 | PumpPortal buy replaced by a transfer to the attacker plus one raw token unit | Closed by 1 |
| 5 | One dishonest RPC node reports a sale that never landed (confirmation and record), or returns another signature | The node's returned signature is never taken over our own. A second node (`execution.verify_rpc_url`, another provider) can be set: a record counts, and a fill is booked, only when both nodes return the same one. Without it, the main node is trusted: **set it before real money** (the live start says so) |
| 6 | A node reporting other decimals turns the order's amount into 10x the raw tokens | A sale whose node-reported decimals differ from the position's (6 for pump.fun coins) isn't sent |
| 7 | A `/build` route through an attacker's pool with a near-zero quote and minimum (the floor came from the same response) | Every /build swap's minimum must also clear our own price (the engine's on-chain or indexer read): what the input is worth there, less the order's slippage and 10 points. The fork rehearsal now passes our price on its sales (the buy's fill price): two real round trips passed it, so the units are right |

Assumptions now stated, not fixed: with no second node, one dishonest RPC node can still misreport balances and
records; Jupiter's /build is trusted to quote, and each swap's on-chain limits plus our price floor bound what a bad
route can cost (slippage + 10 points). The /order and PumpPortal paths stay in the code with their own guards and
tests, for paper/research use, and can't sign in a real run.

## The pre-registration review (Oct 16, ChatGPT read-only at e462ea9), checked and fixed

ChatGPT read the certification score and the tests waiting on the home PC's data (F, V90, the night test, P and W)
for ways a result could be read favourably after the fact. Ten findings; each checked in the code, and all ten hold
(one sub-point I first read as wrong, the V90 graduation share, holds too: the export's `graduated` is "graduated
while the rule held it"). Everything was fixed before any of the data exists; each script marks its change "ADDED OCT
16". Tests: tests/test_certify_history_oct16.py, tests/test_night_test.py, tests/test_prereg_review_oct16.py.

| # | Finding | Fix |
|---|---|---|
| 1 | The certification score read only the 30 days the shadow book keeps in memory, so a 90-day test silently became a rolling one (old losing days dropping out could raise it) | It scores every day since the test began. The bot writes each settled day into a ledger in the journal once (7 h after the day ends, an hour after a start); a written day never changes, even if its trades are rescored. The report reads the ledger and computes the days not yet written the same way |
| 2 | The night rule said "night below day" without mean or median; its interval was for night minus day, not the night mean; the report's night line used a different, pooled test from 15 coins | `research/night_test.py`: the one test, written out in full (buy hours, whole days from Oct 10, audited costs, 3+ buys a side, 10 nights, medians on more than half the nights, the night mean and its own day-block interval below 0, INSUFFICIENT apart from FAIL, the first decisive run kept). The report line is now a diagnostic that never recommends a setting |
| 3 | Certification counted an unresolved trade only if the paper bot had bought it, so a missing outcome could drop out | Every trigger today's rule buys counts, whatever the paper bot did; any result not in by the day's deadline counts as a total loss |
| 4 | F and L4 used the trigger's time; the night skip uses the buy's | The export has `buy_time_utc`; L4 is the buy's hour (rerun on S: same verdict). F's window is defined on trigger times on purpose (that's what keeps it apart from S) and now has an end. ret_pct stays F's registered result; the hybrid is reported beside it |
| 5 | V90 summed the rule's settled trades and the variant's numeric ones separately, so an unresolved side counted as 0 on one side only; its never-graduate share reused the rule's own "graduated while held" | V90 compares only triggers settled on both sides (no trade = 0 on either); over 5% unresolved and it isn't read. Each variant now records its own graduated-while-held and the export carries it |
| 6 | The settings fingerprint missed the execution cost settings; the report never checked today's settings or the 90-day end; the test count lived in the journal, so a fresh journal reset alpha spending | The fingerprint covers the cost settings, the trigger and wait settings and the agent-timed sale's window. The report shows a test whose settings changed from its ledger only, never as GO, and says when a test has ended; the bot renews it while running. The count lives in `certify_tests.json` next to the journal as well and continues from the higher of the two |
| 7 | F's skip value ("over ALL buys") was over the buys that had the feature | The skip value and its interval are over every buy (a missing feature = not skipped); Fisher stays on the covered ones. Rerun on S/W: the screen's verdict is unchanged (none) |
| 8 | P/W ended at the newest closed buy, not 6 h before the newest trade; W compared partial weeks; the hybrid's fallback wasn't stated | The end is 6 h before the journal's newest trade; unresolved buys are counted (over 5%: not read); W counts a week only with both weekend days and 3+ weekdays (2+ weeks needed); where each result came from is printed |
| 9 | F had no end to its window; P/W's forward checks had no numbers; P's minimum data wasn't in its rule | F stops 8 h before the export's newest trigger and is read once. P/W's forward checks are coded with their numbers (`--confirm-from`, P's frozen `--cut`); the minimums are written into the rule; each discovery verdict is written next to the journal and repeated, not re-decided |
| 10 | The open-trade reserve (1.01 stakes) wasn't tied to the cost model, settled results weren't checked against it, and the null wasn't stated | One buy's worst case comes from the book's costs (the stake plus a buy's and two sales' fixed fees); a settled result past it is counted and blocks a GO. The null is now written in the module: given the earlier days, each day's capped result has a mean at or below 0 |

Nothing here changes what the bot buys or sells, or the paper numbers. The certification test hadn't started yet (it
begins at the first midnight after the home PC pulls), so the broader fingerprint costs no alpha.


## ChatGPT's research review of the losses (Oct 19, read-only at 36ee25e), checked

| # | Claim | Verdict | Done |
|---|---|---|---|
| 1 | The paper bot and the shadow replay can make different g+30 calls (graduation time, decision time, price source, missing prices) | Holds (memebot/portfolio/exits.py: first pool price in g+30..g+60, none means hold; boost.py hybrid_on_path: the last path price before g+30) | The candle-scored trades are now scored on 1-second prices like the paper bot's call; per-position logging of the paper call is the next step |
| 1a | The 1-minute candle score reads the minute's close (look-ahead) | Holds. On 364 graduates with 1-second truth: +2.2 points a graduate too good, a different call on 12% | ShadowBook.hybrid_seconds_once rescoring (one request a trade) |
| 1b | A path read at g+30 can be stale; seconds are floored | Holds in the code; on the 1-second sets the last price before g+30 was 0 s old (median), at most 6 s | Rescoring requires a price no older than 10 s |
| 2 | The wallet-cluster snapshot runs beside the buy, not before it | Holds | ent_read_s recorded; E counts a read 10 s+ late as missing (amended before E is read) |
| 2b | "Public funder" = 30+ cached wallets is a heuristic | Holds | Noted |
| 3-5 | Dump-operator inventory, consolidation before the dump, linked holders' sales after graduation | Ideas | Parked (Ideas #324) |
| - | The insider alarm counts balance drops as sales | Holds | Noted (the alarm is in watch mode) |


## The second review of Oct 19 (ChatGPT read-only, the diff 1f4501a..ff28db2), checked and fixed

| # | Claim | Verdict | Done |
|---|---|---|---|
| 1 | The 1-second replay still decides differently from paper (last candle g+20..g+30 vs paper's first pool quote from g+30; no search of the rest of the window) | Holds | `hybrid_on_seconds`: from g+30 the first pool price known, none by g+60 means hold ("late"), as paper; both clocks are the pool's creation time from swap-api (paper moves its clock to it after its pool lookup, `migrated_moved_s`) |
| 2 | beforeTs sent in milliseconds; everything else sends seconds; the fake API shared the mistake | Holds, and worse than "likely": checked live, the ms request answered with the coin's newest candles (g+854 s to 5 days later), never g+20..g+30, so most trades kept their candle score | Seconds; the test's fake API now answers as the live one does (newest `limit` candles before beforeTs in seconds) and asserts the units |
| 3 | Scoring methods mix under one policy key; the entry stays the candle replay's | Holds (no double count) | Each 1-second score records its method version (`hybrid_1s.v` = 2); version-1 scores are scored again; only trades whose fixed sale and entry come from the same candle replay are rescored; the export has `policy_src`; the studies count 1-second path, 1-second candle and 1-minute candle scores apart and their verdict records keep the counts |
| 4 | A 1-second candle's close is read at its own timestamp; the g+32 fill can reuse an older price | Holds. Checked live on two coins: a candle's close matches the trades of the second that STARTS at its timestamp (39 of 89 seconds vs 10 for the second ending there) | A close is known only once its second is over; a pool price stands until the next trade (an AMM), so carrying it is the real price, and `carried` records when no trade landed between decision and fill |
| 5 | ent_read_s starts inside the task and ends before the funder lookups; it doesn't tie to the replay's buy; untimed rows are accepted | Holds | The snapshot records the bot's decision (`ent_decided_at`), the holder read after it, waiting included (`ent_seen_s`), and completion (`ent_done_s`). E counts a snapshot only if read within 10 s of the decision AND within 10 s of the replay's buy; untimed rows are kept out and counted; E's window starts at the first timed one |
| 6 | Late snapshots still set E's cuts | Holds | The top-third cuts come from the counting snapshots alone |
| 7 | E's and T's "read once" isn't enforced; T runs when E isn't read | Holds | `entities_verdict.json` next to the journal: each test's first decisive verdict with its window, buys, export SHA-256 and result sources; later runs print it first. E and T read independently. Found while testing: a lead with under 10 rows of its feature returned a final "no"; it is now "not read yet" |
| 8 | The forward checks skip the unresolved gate; W can reach past its four weeks; paceconfirm gives P's date to W without W's verdict | Holds | Each forward check gates on its own period's unresolved buys, runs only on its own discovery LEAD, W from W's own date; W's two weeks come from the first four that start on or after its date |
| 9 | The held-exit sample needs candles to g+302, which could drop the crashes | Holds in the code; checked: 0 of 90 and 0 of 53 held coins dropped, no base sale on a close 10 s+ old | Written into the study |
| 10 | The held-exit TEST wasn't untouched by exit research; "NO" doesn't mean harm | Holds | The docstring is corrected (Oct 13's leads used the same 53 coins) and says what "no" means |
| 11 | "Public" funder by count can erase an operator; failed lookups read as unlinked | Holds | A failed lookup (rate limit, timeout) is no longer kept and is tried again; `ent_found_pct` (the share of the top 10's holding traced) and `ent_public_pct` are recorded; E counts a snapshot only with funders found for 50%+ of the top 10's holding |
| 12 | /research keeps only what fits in six messages and says the rest is "in the bot's window" | Holds | The whole output is saved in logs/research/; a long one sends its verdict lines first and says where the file is |
| 13 | stderr and exception text go to Telegram unredacted | Holds (no leak found) | Both pass through the log redactor with the .env secrets |
| - | T's boundary: record the exploratory population | Done | research/shadow_oct16.csv: 3,914 trades, SHA-256 647e836449ea7c8e..., newest trigger 2026-10-16 22:18:24 = T_AFTER |

None of this changes what the bot buys or sells. Any version-1 score a journal holds is scored again by itself. E's
data starts with the pull that carries this version: at ~60 rule buys a day it needs about a week for its 400 buys,
so E reads from about a week after that pull; T (no timing involved) reads from Oct 24 as planned.


## The third review of Oct 20 (GPT read-only, the diff ff28db2..d8078fd), checked and fixed

| # | Claim | Verdict | Done |
|---|---|---|---|
| 1 | The paper bot stamps a pool price with the time it asked, so an answer at g+65 passes the g+60 deadline | Holds | `fast_exits_once` (and the curve reads) judge prices at the time they came back; a test fails on the old code |
| 2 | The 1-second scores don't reproduce paper's quote failures and clock; the tick path reads a trade at its own second (look-ahead) | The second holds; the first is by design | `path_known_price`: a trade is known once its second is over, on the path as on the candles (the hybrid, the exit-timing and spike lines). The shadow book scores the RULE with prices as they were; paper's own misses (no quote, a late clock) are what the parity line measures, not something to copy into the book. Scoring is versioned (`POLICY_SCORING_VERSION` 2, in `policy_key`), so every trade is scored again |
| 3 | Trades whose version-1 tries ran out keep their biased candle score for good | Holds | Tries count per method version (`hybrid_1s_tries_v2`); why a reading failed is recorded; a stored 1-second call is reused when a trade is scored again (no new request) |
| 4 | Certification can mix scoring rules: the fingerprint lacks the scoring versions, and a day can be written before its trades' final scores | Holds | Both versions are in the fingerprint (a change starts the next test number; old ledgers stay as they were); a day is written only once its trades are finally scored, or 48 h after it ends |
| 5 | P's forward check can run without its record, or on a date and cut the command gives | Holds | The record dates each check and gives P's cut (from "cut", or the verdict's "G <= c" for older records); a command that disagrees is refused; no record, no check. `/research paceconfirm` now passes `--confirm` only |
| 6 | P/W read today's night and small-buy settings; /research reads the repo's config, not the bot's | Holds | P/W's population is frozen as the discovery read it (night skip on, small-buy and slow-market skips off); /research passes the bot's own config to every step |
| 7 | The slow-market count mixes the bot's decision-time count with the replay's; the gap was rounded | Holds | `pace_live_*` (the bot's decision) and `pace_*` (the replay's buy, which the rule results use) are kept apart; the gap is kept to the millisecond; the scorecard says "the rule buys these", not "were bought" |
| 8 | E's coverage leaves unresolved owners out of its denominator; 400 buys can pass with 10 usable rows | Holds | Coverage is over the whole top 10's holding; E reads only with 200+ snapshots that count (amended before E is read) |
| 9 | E tests a delayed snapshot, not a deployable filter; no lower bound against the replay's buy | Holds | Stated in the pre-registration (an association; deployability measured before any trading change); a snapshot more than 60 s before the replay's buy is missing |
| 10 | Read-once depends on files and order: E/T fell back to the export's folder; outcomes printed before a later lead turned out unreadable; forward checks weren't kept | Holds | `research/registry.py`: a record plus an append-only log, the first verdict in either counts, the JSON replaced atomically; E/T/M refuse to read without the bot's config; every lead is checked readable before any outcome is printed; forward checks keep their first verdict |
| 11 | W chooses weeks before the unresolved gate; its deadline wording | Holds | The gate covers every candidate week that has ended before any is chosen; the deadline is stated exactly (the first four ISO weeks starting on or after the date) |
| 12 | The parity line accepts minute-candle twins, drops "late", miscounts clock moves, mixes entry differences into the cost | Holds | Structured twin calls (and how each was read, counted); "late" read; clock moves counted after the call only (`hybrid_moved_s`); "the call itself" priced on the twin's own prices, apart from the total gap |
| 13 | /switch writes non-atomically, doesn't verify the result, reads stale state, works in live, errors unredacted | Holds | Written beside the file and renamed over it after checking the setting comes out as asked; state read from the file; one change per restart; refused in live mode (change real-money settings at the PC); errors redacted |
| 14 | Failed funder lookups retried at every buy; old "unknown" entries stuck | Holds | A 10-minute cooldown per failing wallet; one lookup per wallet at a time, shared; "unknown" entries kept before Oct 20 are traced once more |
| 15 | The /research summary misses lowercase stops, cuts its header, claims a file it didn't save | Holds | Case-insensitive, wider verdict-line match; the verdict lines span as many messages as they need; "saved" only after the write succeeds |

Part B, recorded not built: two new entry hypotheses (repeat dump participants among the holders; transfers concentrating
inventory before the buy) need collectors we don't have; they are written up with the reviewer's protocol in Ideas #328.
The reviewer's ranking (night best supported, then P; T most exposed to noise) and its caution that our studies overlap
in dates and scoring, so they aren't independent confirmations, are noted; a joint false-positive estimate is open.

What this costs: every policy result is scored again (from the journal; the 1-second calls are reused), and the
certification test restarts under the next number when the home PC updates. Trading is unchanged except the paper bot's
g+30 deadline, now judged on the price's real arrival.

## The fourth review's Part B (Oct 20): B.1 and B.2, measured

B.1, "is the shadow book's entry biased?" (research/entry_bias_study.py, Ideas #329): yes, two ways that pull apart.
On the same 1-second prices the 1-minute replay and the bot's look share most buys, and on shared buys the replay pays
~1-2% more; on clean graduates it reads 1-5 points a buy high (it "buys" fast graduates at a minute's open seconds
before graduation, which no bot could fill). On our own journal (Oct 2-16) 498 of its 1,178 buys were coins the bot's
look couldn't make, among them 113 brief spikes that closed a minute at 85%+ and crashed (-63%, 80% never graduated):
the book reads -1.2% a buy where the bot's own buys read +5.8%. Built: the split in the report's decision lines. Not
built: the gate and the tests still read the replay's buys as registered; reading only the bot's own look's buys is
put to the next review.

B.2, "power and the chance one passes by luck" (research/power_study.py, Ideas #330), simulated on data already read,
before any pending test's data: as registered, T and M at 400 buys passed 27-29% of the time at the effect as found,
the night test 50% at 10 nights, and P's forward check held 26-34% of the time with no effect at all; together a 32-42%
chance that something passes with nothing real. Amended before their data is read (no bar lowered): night 20 nights,
P's forward check 28 days with its day-block interval below 0, T and M 1,200 buys, E 800 counting snapshots. With
nothing real, 13-23% that one passes; each pass still needs its forward check.

## The fourth review (Oct 20, GPT read-only, the diff d8078fd..d6fb95b), checked and fixed

| # | Finding | Verdict | What was done |
|---|---|---|---|
| 1 | The shadow book's entry is a different rule from the bot's look (a minute's close, no look when the trigger is already past 85%, no 97% cap, no 2-h wait) | Holds (it is B.1) | Measured on the same 1-second prices and on the journal's own decisions (research/entry_bias_study.py): on our triggers the book reads ~7 points a buy LOW (brief spikes the look refuses, -63% each), on clean graduates 1-5 HIGH. The report shows the split and now every trigger both ways (both buy, only the replay, only the bot's look, neither, and where both buy how far the replay's entry is from paper's in time and price). Not changed: the replay that every pending test reads, as registered; switching the tests and the certification to the bot's own look is put to the next review with the rest of "is the edge real" |
| 2 | Version-2 calls saved by d8078fd lack "seen"/"fill": reusing a "hold" raises and stops policy_once and the certification after it | Holds | A stored call is used only if complete, of a method that decides as today's, made for the trade's graduation time and today's settings (version 3 records them); anything else is read again. policy_once guards each trade, puts the ones it can't score yet at the back of the queue and reads one coin's candles at a time |
| 3 | The report's GO counted days the ledger was holding back; after 48 h a candle score counted as final | Holds | One rule for both: the report stops where the ledger waits, and a hybrid still scored on 1-minute candles counts its fixed sale (certify.final_result). In the fingerprint, so the test restarts under its next number |
| 4 | A "1-second" hold kept the candle replay's sale, which reads into the minute's close | Holds | Version 3 of the 1-second scoring prices a kept coin's sale on the same 1-second prices with the same fill rule as the hybrid's sale (one request, to g+304). T, M and E keep their registered outcome (ret_pct) |
| 5 | Read-once can fail: a missing config gives defaults; JSON-only verdicts aren't in the log; no lock; damage skipped | Holds | research/registry.py: a damaged record or log stops the reading; JSON-only verdicts are copied into the log before any write; a lock file per reading (a stale one taken over after 2 h); the studies need the config file to exist |
| 6 | M's features carry no time they became known; some describe the paper bot's moment | Holds (size unknown) | The holders, climb, crowd and held-time groups now record when they were observed; M reads a group observed after the replay's buy as missing, and prints how many buys that hit and how many predate the stamps |
| 7 | The exit menu's baseline sold at g+300 while the alternatives filled at g+302; "hold 2x" peeked at g+302; reads up to a second early; never-graduates had no data end | Holds | Fixed and rerun: no conclusion changes (quick sales +1.3 / +2.0 points a graduate, intervals across 0: "no clear difference", not "as good") |
| 8 | The ceiling study chose its cut from the test period, compared with a random q rather than the flagged share, and didn't purge | Holds | Training cuts, the flagged share, an 8-h purge: +4.3 and +5.1 points a buy vs +1.1 and +0.3 random (before +4.4 / +4.0); M itself unchanged |
| 9 | The slow-market skip mixed the paper bot's decision into the replay; old live counts stayed under the replay's name | Holds | Judged on the replay's own count only; counts carry a method version and older ones are counted again; the gap isn't rounded at all |
| 10 | E couldn't tell old-method snapshots from new | Holds | Each snapshot records ent_v; only method 3 counts and E's window starts at the first of them |
| 11 | A kept forward check broke the ordinary pace run (no "end") | Holds | Each record printed by its own fields |
| 12 | A funder lookup whose callers were cancelled was thrown away | Holds | The shared lookup keeps its own result and cooldown; expired cooldowns are dropped |
| p2 | The path writer used int(), not floor | Holds (one second late, before t0 only) | floor |
| p7 | The pace gap was still rounded to the ms | Holds | Not rounded |
| - | Rescoring loaded every saved candle set each pass; unscorable trades blocked the queue | Holds | Per-coin reads, a fair queue (finding 2) |
| - | M's plain scorer vs scikit-learn at the thresholds | Checked | A synthetic test at every split threshold, a hair either side and missing: identical to 1e-9 |
| B.3 | A coin without quote metadata passes as SOL | Covered already | The scanner reads each coin's bonding curve on-chain, and a curve not quoted in SOL decodes to nothing, so it never triggers; only the no-RPC fallback trusts the field |
| B.3 | Any supply decrease counted as the BOOST agent's buy | Holds | A burn counts only with the pool's tokens down by at least half as much: the agent buys from the pool, a holder burning their own doesn't touch it |
| B.1 | The entry-rules line read the path a second early | Holds | Read when each second is over |
| B.2 | Power: E 800 snapshots and 14 days, 20-30 nights, P with day-block evidence | Agreed | Night 20, P 28 days with its interval, T/M 1,200 buys (done before this review arrived); E now 800 |
| B.4 | Three tool-style features to record (same-slot cohort share, fresh commonly funded share, transfer-only share) | Recorded | Ideas #332, with Ideas #328: new collectors, after E/T/M read |

Not verifiable from code (the reviewer's UNKNOWN): whether every amendment preceded any look at its data. What the
repository shows: the night test printed counts only (INSUFFICIENT); T, M, E and P's forward check have never run;
`/research` keeps every run's output in logs/research on the home PC, which is where a reader would check.

## The fifth review's Part B (Oct 20, GPT read-only, against dbdab92): is the edge real, and how would we know?

| # | Point | Verdict | What was done |
|---|---|---|---|
| 1 | The population: the shadow book's "680 coins the bot could make" are the replay's buys filtered by the look, not the bot's own buys | Holds | 96 of the bot's 407 buys were never bought by the replay. Said so in entry_bias_study.py and Ideas #331. The fix is a population of the bot's own decisions: the opportunity ledger below |
| 2 | No record of what the bot could have bought: the shadow book keeps one decision a coin, the last ("slots full" overwrites what ended the watch) | Holds | **Built: the opportunity ledger.** Each trigger's stages as "opp" events, kept forever, never overwritten: watch, look passed, the gate's and the order's answer (bought, or why not), the end of the watch (and why), restores after a restart, and the scanner's hours (scans that worked, failed, backed off, offline; a sleep is never counted as up). A report line shows the funnel. Recording only: no decision changes |
| 3 | GO timing under fat tails: how long would the certification take? | Holds (worse than thought) | research/go_timing_study.py on F's own days: at F's +2.3% a buy, GO within 90 days 8% / 4% / 2% (tests 1-3); +6% a buy 84-94%; +8% always. The certification works; the edge is too thin for any 90-day test to show |
| 4 | A forward edge test of the bot's own decisions, with a frozen reference portfolio and 1-second scoring anchored at the decision | Agreed, proposed | research/EDGE_TEST.md: the protocol, what exists (the certification), what is missing (the decision-anchored scorer, the reference portfolio). Not started: at today's edge it can't answer in 90 days either |
| 5 | The night test's FAIL turned the skip off whenever PASS failed: not showing nights lose isn't showing they pay | Holds | Amended before any night of its window was read: PASS keeps the skip, NIGHTS PAY (the night mean's interval above 0) turns it off, anything else is INCONCLUSIVE and the skip stays. Simulated: with the night loss as found, a wrong turn-off went from 40% to 0% |
| 6 | P's forward check HOLDS on SLOW trailing REST, which doesn't show that skipping SLOW pays | Holds | Amended before its period was read: the skip is proposed only if SLOW's own mean has its day-block interval below 0 too; "HOLDS, NO GAIN SHOWN" leaves it off. With no effect it now holds-and-proposes 3-5% of the time (7% before) |
| 7 | The jackpot counts mix cost bases | Holds | 43 coins (6.3%) at the book's costs, 50 (7.4%) at the audited ones; both now stated |
| 8 | Each settings change starts the certification's next test, with a higher bar | Holds | Measured (item 3): a few days each at a real edge. Said in EDGE_TEST.md and STATUS: batch such changes |
| 9 | Paper against the replay, and a decay watch | Mostly there | The report's four-way "every trigger both ways" line and the certification's last-14-days rule; the reference portfolio (item 4) would make the paper comparison exact |

## The fifth review's Part A (Oct 21, GPT read-only, at dbdab92), checked and fixed

| # | Finding | Verdict | What was done |
|---|---|---|---|
| 1 | "Could buy" was everything outside the five CANT_BUY prefixes, so rule refusals (creator fee, unsafe mint), "waiting for", blank and unlisted decisions counted; the report called the group "the bot's own buys" | Holds | Explicit decision classes (boost.decision_class: bought, account, look, rule, unknown; versioned in the certification's fingerprint). The certification counts bought + account only (bot_would_buy, CERT_RESULT_VERSION 4); an unlisted string is unknown, never buyable. The report says "the coins the bot would buy ... (shadow prices, not paper's fills)" and counts the rule-refused and undecided apart. On F: 677 at +5.9% (was 680 at +5.8%); the daytime certification set 566 at +8.1% (was 568), its GO rates unchanged. The opportunity ledger (82b2ed9) already keeps each stage apart going forward |
| 2 | The night test's window (from Oct 10) wasn't untouched: the Oct 16 read of F reported its night buys through Oct 16 (lead L4) | Holds | Amended before any night from Oct 17 is read: the window starts Oct 17 00:00 UTC, after F's last trigger; 20 nights, about Nov 7. The report now hides the night coins' and the slow-market coins' results until their tests have read them (ShadowBook.verdict_kept on the read-once records); the dashboard still lists each coin to the owner, who changes no test. Recorded: as of Oct 21 no one who sets or amends a test has read a night or slow-hour result from the bot's journal after Oct 16. One disclosed exception, later the same day: the quote study's own replay of the SOL coins of Oct 21 03:08-07:04 (research/EXPOSURE_LOG.md; seventh review, finding 11) |
| 3 | The entry study's look read the second starting at the look (its close comes a second later); its agreement check compared buy-or-not only; no scan grid | Holds | One clock: decisions read closed seconds, fills and sales the second they land in. Rerun: buy-or-not changes on 1 of 138 and 6 of 593 coins; the bot's rule +5.2 / +5.8 points a trigger (was +5.6 / +5.9); the cap, minute-close and jackpot conclusions stand. The check now compares fill time and price too (all both-buy coins within 1 s and 0.5% under the old clock); a 5-s scan-grid row by phase (W +4.9 to +6.6, O +6.9 to +7.6) |
| 4 | The power simulation didn't apply the tests' own rules: T's missing feature read as "not flagged" in Fisher, a 10/10 floor instead of T/E's preflight, E drawn from counting snapshots only, E read at 400 not its amended size; the 99-100% bootstrap agreement not reproducible | Holds | The simulation keeps whether each buy carries the feature (Fisher on those, the skip value over all, the 10-buy preflight); E is drawn from its whole window and read at 800. Rerun: power and null rates barely move (T/M null 4%). `--validate` added and run: 40 draws a case, the shortcut agrees with the bootstrap on all null draws; with the effect T1 39/40, M1 39/40, T2 36/40 (the shortcut slightly optimistic near the bar) |
| 5 | The family rate is a scenario, not a validated error rate: independence, E's x3, random slow hours, day-shaped nights | Holds | Labelled as scenarios; the union bound (valid under any dependence) printed beside the independent figure; sensitivity runs: night-shaped nights, P with slow hours in a daily block or the same hours every day (no effect: 2% and 10%; the latter includes the time of day's own effect, which the gain bar would have rightly skipped). As amended: at most 10% (22% at break-even), 17% with the worst generators |
| 6 | Telegram could say "working" while replies failed; a malformed HTTP 200 reset the alarm clock; the bot's own message failures never started the alarm | Holds | Replies are checked (HTTP 200 and ok) and a failure is its own problem with its own clock; getUpdates must return Telegram's list before the health resets; the alarm covers reading, replying and the bot's own messages, once each. Only the message is ever retried, never the command. Strangers' messages still don't raise an alarm |
| 7 | The "same exit" comparison took the bot's return from its replay, which can value a never-graduate at the end of its data | Holds (no number moved) | Both sides now go through the same exit with the same coverage; pairs without an exit price are counted and left out. None of the bot's buys in W or O were valued at the end of their data, so the results are the same |
| 8 | The spike check counted candles as seconds; F's times used mktime (local time, DST) | Holds | Seconds at 85%+ with the price carried between trades: the spikes a median 28 s (not 16), the bot's buys 122 s (not 66); gaps over 30 s counted. UTC parsing with calendar.timegm (this machine is on UTC: nothing moved) |
| 9 | Raw error text (Telegram descriptions, exception messages) went into the health state, /status and the alarm; chat and user ids in the logs | Holds | Everything stored or sent is redacted first (the token, the .env secrets, the chat id); ids in logs show their last 3 digits |
| 10 | A failed webhook removal was reported as done and never retried; doctor read a broken getWebhookInfo answer as "no webhook" | Holds | Marked removed only when Telegram confirms it; at most 3 tries a process; doctor says it couldn't check |
| - | M's value on the coins the bot would buy (Ideas #336) was cross-fitted (one half fitted on the later half) | Checked (the reviewer's point on M's half-splits) | Forward only (fitted on Oct 2-7, scored Oct 8-14): +1.4 [-0.4, +4.5] points a buy, against +2.1 cross-fitted |
| - | Whether P/T/M/E were amended before any of their data was seen | Checked | P's period starts Oct 17, T/M's window after F (Oct 16 22:18), E's at its first method-3 snapshot (Oct 20+): none of them has been read. The report's slow-market line is now hidden until P reads |

## The sixth review's Part A (Oct 21, GPT read-only, at 193259b), checked and fixed

The bot's code had changed since 193259b only in d311294 (the look's own on-chain prices in the ledger), so every
finding applied to the current code.

| # | Finding | Verdict | What was done |
|---|---|---|---|
| 1 | An account refusal (paused, switch off, no SOL price, ...) returned before the fresh on-chain checks (graduated, creator fee, back under 85%, past 97%), yet counted as a coin the rule buys; paper skipped live's mint check | Holds | The rule's own checks now run first, the account's after (memebot/engine.py `_boost_order`), so an account refusal means the coin passed the whole rule read fresh on-chain. Each such trade records `rule_check` ("pass", or "unchecked" when the curve couldn't be read and paper went on with the list's price); `bot_would_buy` counts only "pass" (DECISION_CLASSES_VERSION 2). Paper runs the mint check too and refuses a real problem; a mint it can't read refuses for real money only. The small-buy rule, when on, is checked whatever the account says. The ledger's "decide" now keeps the rule's answer (`rule`), the account's (`gate`, `gate_why`), the action (`bought`, `decision`) and the decision's time apart. No trade changes: a refused coin is never bought either way |
| 2 | The certification scores a fixed or hybrid sale, not the agent-timed sale; the fallback for a candle-scored hybrid (its fixed sale) "never flatters" isn't true | Holds | The fallback is now the lower of the two scores (CERT_RESULT_VERSION 5). The agent-timed sale still isn't scored: the 300 s sale is valued at g+300 (the agent's timing measured +1.06 points a graduate, L3, so this should understate on average; stated as a measurement, not a bound). The executable scorer is Part B's item 2 |
| 3 | P's 28-day check could pass on trades from one day | Holds | Verified on the example (one day, 10 SLOW at -20%, 20 REST at +5%: every condition passed). Amended before P's period (Oct 17 - Nov 13) is read: 20+ covered days and 10+ days with both SLOW and REST buys, else NOT ENOUGH DAYS, a kept verdict under which the skip stays off. The power simulation applies it too; its rates don't move (every simulated day is covered and has both: 49% / 3% at 28 days, recorded 48% / 3%) |
| 4 | A missing or damaged lifetime record let the test number, and alpha's share, start over | Holds | Fails closed (certify.lifetime, HistoryError): a damaged record stops the test (its .bak, written with it each time, is tried first); a missing one beside a fresh journal is rebuilt from the old journals' own test numbers (`memebot new-journal` keeps them in the folder), and an old journal it can't read stops it; only a folder with no other journal is a first install. The bot logs and journals the stop; the report says STOPPED |
| 5 | The ledger didn't guarantee every watch an end (restarts, slot waits, offline spells, crashes, failed writes); "decide" carried the scan's start time; buy_delay_s was 0 on watched coins | Holds | Each watch's state is kept in its shadow trade (the first scan at 85%, the wait for a slot, its end). After a restart a watch within its wait is restored with its look's schedule (and its slot wait); one past it gets its end ("the wait ran out while the bot was down"). A watch that runs out while the coin wasn't seen is "wait ran out unobserved", not "never reached 85%". A failed ledger write is counted and warned about. "decide" carries `decided_at` (after the order) and `scan_at`; `buy_delay_s` runs from the coin's own trigger, and `buy_decided_at` is kept. Ledger version 2. Not done: the synchronous SQLite write per event (a few a trigger; to measure before changing) and a separate opportunity id (a mint triggers once: the scanner's `seen`) |
| 6 | "Scanner up" counted failing, backed-off and offline spells | Holds | "up" records carry `ok_s`, the time between two scans that both worked; written every 10 minutes (was hourly) and back to back. The report shows the time running and the time seeing coins apart |
| 7 | The 90-day renewal dropped the old test's last days (still settling); "the last 14 days" meant the last 14 ACTIVE days | Holds | An expired test stays until its last day is written (or the longest a day can be held, 7 h + 48 h); its ledger is kept under its own key, its final state goes into the lifetime record, and the next test starts at its end (a date fixed when it started). GO needs the last 14 calendar days positive with 10+ of them having buys |
| 8 | The read-once registry accepted {"night": null} and malformed log lines, which read as "never read" | Holds | Every entry is checked when read (research/registry.py): anything malformed stops the reading. The report's own check (`verdict_kept`) needs a real verdict, so a broken record keeps the test's coins hidden |
| 9 | The report's "every trigger both ways" line used the old population and the broken buy_delay_s | Holds | It uses `bot_would_buy` (the certification's population), the decision's own time, and counts undecided triggers apart |
| 10 | The GO study is sensitivity analysis, not an end-to-end forecast; "no honest test could detect a smaller edge in 90 days" isn't established | Holds | Labelled as conditional simulations under F's distribution, with the differences listed (exit times, independent days, the score checked on one sequence, calendar vs active days, location shifts, the small-buy exception, the no-edge scenario); the claim is now a power calculation under F's distribution (go_timing_study.py, EDGE_TEST.md) |
| - | A test (shadow trades moving to their own table) failed since Oct 21 for any code | Fixed | It placed trades on a fixed date that aged out of the book's 30-day load window: now relative to the clock |

The decision table the reviewer listed matches the code; "already holding it" stays a RULE decision (not counted) until
a reference portfolio handles duplicate positions (Part B). Whether each amendment preceded any look at its data:
unchanged since the fifth review (none of P, T, M, E or the night test has read its window); this review's one
amendment (P's days) is before P's period ends on Nov 13.

## The sixth review's Part B (Oct 21, GPT read-only, at 193259b): research

| # | Point | Verdict | What was done |
|---|---|---|---|
| 1a | Don't carry F's +8.1% forward: a sceptical model gives ~+2.8 points a buy, ~29% at or below 0, 90% range -5.3 to +10.8; M's forward-only +1.4 [-0.4, +4.5] is the planning number, not +2.1 | Agreed | Recorded in EDGE_TEST.md beside research/edge_forecast_study.py's +2.5 to +6.7: plan on about +3% a buy. M's forward-only figure was already the one quoted (#336) |
| 1b | Start preserving the scorer's inputs now, for every candidate including those paper never buys; paths existed only for the replay's buys, a long hold's for 15 minutes | Holds | Built: decision paths for every coin the bot's rule passed, bought or not (ShadowBook.decision_paths_once; the journal's `decision_paths`, kept forever): prices from the coin's own trades at the decision, around the graduation (or the time stop), and the buyback agent's buys. With Part A's decision times, rule checks, watch ends and coverage. The twelve-step scorer is adopted as the specification (EDGE_TEST.md). pump.fun's retention: unknown, as the reviewer says (Oct 4-5's 1-second candles were gone by Oct 21 while their trades weren't: an observation, not a guarantee) |
| 1c | The daily loss budget isn't a reference portfolio: no two-slot limit, no balance across days | Holds | Recorded: the reference account (scorer step 6) comes before calling the certification evidence about an account's earnings. Not built |
| 1d | A cost audit on other wallets' fills, frozen design, before any live stage | Agreed | Ideas #341 (proposed; after the scorer). The trade records already give exact price impact; fees, rent and failures need the transactions |
| 1e | Replace the four-way line with a paired table keyed by opportunity; alarms | Agreed | The mismatch table and alarms in EDGE_TEST.md, built with the scorer. Part A finding 9 fixed the current line's population and timing meanwhile |
| 2 | Finish E/T/M/P before any new trading rule; the three holder features are collectors, not alpha | Agreed | No new rule. Ideas #332 stays a collector, after E/T/M read |
| 3 | A GO must not turn real money on by itself; the paper default latency is 900 ms, not 7 s; sandwich protection isn't guaranteed; a first live stage with frozen limits | Agreed | Said in STATUS.md (section 3), with the proposed first stage (0.05 SOL, one position, 100 round trips or 14 days, 0.10 SOL a day / 0.25 SOL in all, the timing, cost and pause rules), to freeze before the first order and start only with the owner's approval. The ~7 s fill is a research assumption (#220: 1 s vs 7 s changed nothing); the real landing time is unmeasured |
| 4 | The biggest risk is certifying a surrogate population and exit, then deploying a different account; deleting poorly covered days after the fact is a selection | Agreed | The certification keeps every calendar day (a day without buys at 0) and drops none; the reference account should do the same (EDGE_TEST.md) |

The reviewer's three first changes: (1) a trustworthy opportunity record: done in Part A and 1b above; (2) the
decision-anchored reference-account scorer: specified, not built; (3) freezing the research before reading fresh
outcomes: P's day count amended before its period is read, the night/E/T/M holds unchanged, the cost and latency
audits before any live stage.

## The seventh review (Oct 21, GPT read-only, at 6d6d14f), checked and fixed

The reviewer's corrected reading of the sixth review's claims, which this section accepts: A1 implemented but "the
whole rule checked" overstated; A4, A5, A7 and A8 partial; B1b a collector, not yet a guarantee; B1c-e specified, not
built. "Every finding fixed" and "a trustworthy opportunity record: done" said more than the code guaranteed.

| # | Finding | Verdict | What was done |
|---|---|---|---|
| 1 | "pass" didn't mean every live check passed: paper recorded `mint_check` "unread" beside `rule_check` "pass"; a failed climb read went on without the small-buy check; a missing `rule_check` counted as a pass; extra awaited reads can move timing | Holds | `rule_check` is "pass" only when the mint check answered and, with the small-buy rule on, the climb was read. Paper still buys a mint it couldn't read, but that buy doesn't count. The certification counts only a recorded "pass" (`bot_would_buy(strict=True)`); the report still reads old trades by their class. CERT_RESULT_VERSION 6. Timing equivalence for every asynchronous path isn't proven: the delayed-response comparison belongs to the scorer's perturbation fixture |
| 2 | Restarts weren't equivalent: an overdue look was pushed to the next minute and a slot wait got a minute-grid look; the end and the trade's "ended" were two writes (a crash between them gave a second end, and a failed end was marked ended anyway); watches over 2 days were skipped; a coin seen at 85% but never in range at a look read "never reached 85%" | Holds | The next look's time is kept with the trade (`look_due`) and restored exactly; an overdue look runs at the first scan, as the running loop does; a slot wait gets no look. The ledger is read before an end is written, so there's one end even after a crash between the writes. A failed end write leaves the watch open for the next restart. Every watch since the ledger's first record is handled, with no 2-day limit (older ones never had a watch in the ledger). A new end, "no look in range before the wait ran out" (DECISION_CLASSES_VERSION 3, a look decision, not counted). The two writes aren't one transaction; they are made safe to repeat instead |
| 3 | Three incompatible decision times (the shadow's `decided_at` was the scan, `buy_decided_at` the same, the ledger's after the order) | Holds | Four clocks: `scan_at`, `validated_at` (the fresh on-chain read done), `submitted_at`, `outcome_at`, in the trade's features and the ledger's decide event. `decided_at` and `buy_decided_at` are the validated time, which the parity line reads. Every validated pass is listed in `rule_passes` |
| 4 | Certification: a readable stale backup could hand out a spent test number; a malformed old journal raised an ordinary exception; the report printed GO before checking the history; after the wait a restart archived an incomplete test without settling it; the archive had no full verdict; the 14-day window summed whichever days had settled | Holds | The old journals count for the number every time; a malformed one raises HistoryError. The history is checked first and is part of GO ("STOPPED: the test's history can't be trusted"). The engine writes the running test's due days before renewing it, only under its own settings. The archive keeps the whole GO check at its end, the first GO day, and complete or invalid (an early stop is invalid, never read as a full test). GO needs every one of the last 14 days settled ("some not settled yet"). One check (`go_check`) serves the report, the ledger and the archive. `final_result` now says the lower of two scores isn't a bound on the real hybrid |
| 5 | `ok_s` counts list scans, not full observability; the last interval was lost; an old record could overlap negatively; the registry accepted `{"verdict": null}`; `verdict_kept` skipped malformed lines; P's words overstated | Holds | Failed curve reads after a good scan are counted (`curve_failed`). The last interval is written at a clean stop (a crash still loses it). Each record's span is clamped at 0. An entry needs a non-empty verdict, or calls. `verdict_kept` fails closed on any malformed record or line. P's docstring says what "a covered day" and "a day with both" mean; no rule changed. P's power rates: not re-verified by the reviewer |
| 6 | The decision windows were insufficient: chosen by the final overwritten decision; quiet windows lost their opening price; incomplete windows became final; "covered" was pagination only; the stop window used the decision's time; g+310 too short; no transaction identity; the agent found retrospectively | Holds | Version 2: chosen by `rule_passes` and anchored at the first; each window's opening price; incomplete windows retried, then kept marked; windows to g+420, and both near the stop (a 180 s margin); raw slot-ordered trades with their transaction around each exit moment (`decision_raw`, pruned); the agent found from what was known at each buy, beside the whole-window pattern. "Covered" is documented as pagination. Not kept: reserves and fees per trade (both prices and the amounts are, so impact is exact; fees need the transactions) |
| 7 | `curve_k` divided by r-1 before checking it; no acceptance rule; a migration-crossing trade isn't one ordinary swap | Holds | The check comes first; the completing trade is left out; a coin is used only if its trades agree on k within 2% (10+ trades). 8 coins failed, all non-SOL, and 4 had been in the table. That the fields mean exactly this isn't proven; decoded transactions would settle it |
| 8 | The trade/candle check was weaker than claimed: no explicit seconds; the hybrid read the current second; a missing quote price read as no move or came from later; a buy without an exit price dropped out | Holds | Explicit whole seconds; the hybrid's call reads the last closed second; a quote price older than 2 minutes, or none before, is missing; an unpriced buy is counted. A full decision table: 176 of 185 (coin, phase) agree, the 9 others from graduation timing; on the 71 both buy, the fill a median 0 s apart, the entry 0.1%, the hybrid's call on all 71, the return 0.9 points |
| 9 | The SOL comparison isn't a fair estimate of the quote's effect; "never-graduates could only make it worse" isn't a bound | Agreed | A same-pipeline SOL control added (-73 / -33 points a buy); the differences listed; the claim removed; the call is "not enough reason to expand", not "they lose" (Ideas #339) |
| 10 | The board-completeness proof fails | Holds | Withdrawn. Measured instead: 1,407 polls, gaps a median 20 s and at most 46 s; all 45 polls made while one of our coins stood at 85%+ listed it; the graduated board's polls overlapped by a median 137 coins, once by 1. The watcher now writes every poll's finish (`polls.jsonl`). What would settle it is listed (Ideas #340) |
| 11 | The blinding note and this file's "no one has read a night result after Oct 16" conflict | Holds | research/EXPOSURE_LOG.md (new): the exposures and amendments in time order. Both statements name the exception. The Oct 21 night stays in the night test as registered. P's day amendment came about 5 h after the exposure; recorded as such (a structural fix that can only make P harder) |
| 12 | The order: freeze the cost audit's design now and the execution model before the scorer's clock; #341 can't measure our own latency or failure rate; a repeatedly inspected interval mustn't decide when to stop | Agreed | EDGE_TEST.md's order. Ideas #341: a fixed 400 buys and 400 sale legs, read once; wallet, leg and partial-sale rules frozen; what it can't measure stated |
| 13 | The smallest trustworthy scorer; the spec contradicted itself on coverage; the mixture's validity; `max(0, ...)` isn't the bound | Agreed / Holds | The eight-part table in EDGE_TEST.md. Coverage: every calendar day counts (the proposal row fixed). The floor is never reached: bets are at most 1/16 a stake and a day can't fall under -8 stakes while the reserves hold, and a broken reserve blocks GO |
| 14 | A paper buy without a replay price must stay an obligation; paper kept its old price when the curve completed before the fill | Holds | The three cases in EDGE_TEST.md. Paper now refuses such a buy, as the research replay does. A sale from a completed curve keeps the decision's price (the position moves to the pool) |
| 15 | The freeze list; no measured latency yet | Agreed | EDGE_TEST.md. A GO from the scorer is conditional on its frozen execution model until a measured latency exists |

The reviewer's three first changes: (1) the opportunity record and clock: done, apart from attempt ids; (2) a
certification that fails closed: done; (3) the reference-account scorer: not built, and the cost contract comes
first. Tests: tests/test_review_oct21b.py (updated to the new meanings) and tests/test_review_oct21c.py (new).

## The eighth review (Oct 22, GPT read-only, at 0a611f3), checked and fixed

The reviewer read 0a611f3; the head moved to cd5e779 during the review (STATUS lines only). It found "the
opportunity record and clock: done" and "a certification that fails closed: done" still overstated. Each point,
checked against the code:

| # | Finding | Verdict | What was done |
|---|---|---|---|
| 1 | A recorded pass had two meanings: a climb read that didn't reach the climb's start still gave a pass; `rule_passes` was appended before a rule refusal passed in by the caller (the small-buy climb, the skipped hours, a slow market) was read | Holds | A pass is appended only once every refusal is known (an account refusal still counts). An incomplete climb is recorded as `climb_check: "incomplete"`. It stays a pass because live buys it too, the small-buy rule being off by default and judging only a climb it saw start |
| 2 | Restarts: the existing-end check ran only for expired watches; a failed end write was lost for good on a terminal decision or a buy; trades past the 30 days in memory were never ended; the expiry boundary was `>=` against the loop's `>`; a slot wait's next look was dropped, so a restarted bot could buy earlier | Holds | One end per watch, from the ledger: one function writes every end and keeps a failed one for a retry at each scan; at a restart every ledger watch without an end gets one, whatever its trade says and however old (`_reconcile_ends`). A watch the ledger already ended isn't restored and takes the end's reason. The saved look time is the loop's own (a passed look clears it, slot waits included), and the boundary is `>`. Watch ends and trade marks are still two writes, made safe to repeat, not one transaction |
| 3 | `submitted_at` came before the account's checks, which can refuse without sending; failed buys had no clocks on the trade; an exception left no outcome; the wall clock can step back | Holds | Stamped where the executor is called, and absent when nothing was sent. Every decision's clocks go on its trade (`decision_clocks`). An exception still writes its decide event ("error: ...") and is raised again. Each clock is at least the one before it |
| 4 | The start (`write=False`) skipped settling but could still renew an expired test; old-settings obligations unrecorded; three exit settings missing from the fingerprint; `first_go` dated a catch-up to its last day; ledger continuity not checked | Holds | An expired test with the same settings isn't renewed at the start or during the start grace; the first pass that settles does it. Every exit setting is in the fingerprint (`exits.model_dump()`). `first_go` checks each day of a catch-up in turn. A ledger with a gap, a repeat or days out of order stops GO and invalidates the archive. A day under the budget counts as a broken bound. An archive names the days it never settled (`unsettled_from`, `unsettled_days`). Reconciling a restored journal's identity against the lifetime record beyond its test number: not done |
| 5 | `curve_failed` counted thrown batches only and wasn't reported; a failed flush dropped its interval; the report's verdict check differed from the registry's (an empty test name, the calls' contents) | Holds | Every curve that didn't answer is counted (`curve_missing`) and the report says how many. A record whose write fails is written at the next flush. One rule for both readers (memebot/strategy/readonce.py): a non-empty test name, and a non-empty verdict, or calls that are a non-empty dict of non-empty strings |
| 6 | The windows were anchored at the first pass (a slot wait buys later); "covered" accepted an empty non-answer and skipped unreadable trades; repeated failures left no record; the agent detector isn't the engine's | Holds | Windows run to the last pass or the actual entry; covered needs a real trades list with every trade read; an explicit incomplete record after the last failed try. The engine's own detector observations (supply and pool-token changes) aren't kept: recorded as a gap in EDGE_TEST.md |
| 7 | Curve constants: the numerical guards are in, but the saved k values came from the first version, and the 2% statistic isn't the maximum discrepancy | Holds | Every saved coin's k recomputed with today's code (`--rek`) and the study rerun (its docstring has the numbers). The acceptance statistic is documented as the q90/q10 spread; decoded transactions remain the real check |
| 8 | Unpriced buys counted but excluded from the means | Holds | Said in the table (none in these sets) |
| 9 | The comparison is exploration | Agreed | Unchanged |
| 10 | The board measurements needed labels: polls rebuilt from returned coins miss empty answers; "45 polls" were coin-poll pairs; graduated rows took the loop's time | Holds | Reads polls.jsonl when present, says which source it used; "45 (coin, poll) pairs, 44 polls"; the watcher stamps graduated rows with their own request |
| 11 | The exposure log left out the Oct 20 night amendments and called the edge test started | Holds | Both amendments added (before today's window, after F's Oct 10-16 nights were read). The edge test's row now says its clock hasn't started, and so does the quote study's note |
| 12 | #341 mixed "first 200" with 400, and left the windows, inventory and deadlines open | Holds | Rewritten: a fixed 14-day window, up to 400 buys (200 a band), read once at a fixed deadline, TOO FEW under 100 buys or 7 days, sale windows that don't overlap, first in first out, fees never spread away, unreadable transactions counted, achieved precision reported, and the primary costs the larger of the book's and the audit's |
| 13 | The minimum scorer; the floor holds only with the bound | Agreed | EDGE_TEST.md: the eight-part design stands; the exit machine listed in full; the missing-evidence rule corrected (missing data that could change admissions blocks GO); concrete values to freeze; the floor caveat |
| 14 | A completed-curve sale filled at the old price | Holds | Paper now refuses it as live would; it is retried and goes through the pool once the position has moved |
| 15 | No measured latency | Agreed | EDGE_TEST.md: the three-step measurement table, and every attempt recorded before any pilot |

Tests: tests/test_review_oct22.py, one for each counterexample the review described (20 tests), plus the updated
ones in tests/test_review_oct21b.py and tests/test_paper_requote.py. The reviewer's point about the clock pin in
tests/conftest.py stands: it hides the 30-day loading boundary, so tests of that boundary set their own clock.

## The ninth review (Oct 22, GPT read-only, at aa4d6ae), checked and fixed

The reviewer read aa4d6ae (it didn't move during the review). Its most serious finding was a bug the eighth round
added; the rest narrowed the eighth round's claims.

| Point | Verdict | What was done |
|---|---|---|
| Two end-write failures in a row: the retry passed `retried` twice and raised TypeError, every scan, before the watched coins were checked | Holds (new bug, the worst) | The retry merges its keyword; any error in it is logged and never stops the scan |
| A failed ledger read meant "no end", so a second end could follow | Holds | `_ledger_end` raises LedgerUnread; a watch it can't check is neither restored nor ended, and is tried again. `_end_watch` reads the ledger before every write and defers on a failed read |
| Reconciliation gave up after one failed read, and matched only a mint's latest watch | Holds | Retried at each scan until it reads; every watch is matched with its own end (before the same mint's next watch) |
| A failed state write can leave a restart with an older look time than the running loop | Holds, not fixed | Known and open (below): both are writes to the same journal; when one fails the other usually does too. A restart could look up to a minute earlier |
| An account pause hid the night skip and the slow-market skip, so a coin the rule refuses was recorded as a pass | Holds | The rule's own refusals run whatever the account says and win over it |
| An exception after the order went out lost `submitted_at` and said "not bought" even with a position open | Holds | The send time is carried over in a `finally`; the error record says bought when a position opened |
| A restored journal could carry on a spent or closed test | Holds | `identity_problem`: a test number whose start or settings differ from the record, a test older than the record's latest (unless it is being renewed: then it gets a new number) or one the record closed stops the test (HistoryError) and the report (STOPPED) |
| A ledger of another test or other settings read as an empty one, and the report recomputed every day, so GO was possible on days never written | Holds | `ledger_problem` names a ledger of another test or other settings; a day past its write time that only the report computed holds GO back ("not in the ledger yet") |
| `first_go` could be lost by a crash between writes | Holds | Derived from the written ledger itself (`first_go_day`) in the archive |
| `unsettled_*` described only a missing suffix | Holds | Every missing day of the 90 is counted, wherever it falls |
| `{"trades": null}`, `{}` and skipped rows counted as covered, in both readers | Holds | Both readers need a real trades list with every trade read (a raw trade also needs its transaction and price) |
| "Actual entry" was the replay's entry | Holds | The windows follow the bot's own order (`buy_submitted_at`), else the last pass; the record keeps both |
| A covered window with no price counted as complete; old v2 records were never revisited | Holds | Complete needs an opening price or a trade in each window; DECISION_PATH_VERSION 3 collects old records again, with tries counted per version |
| Board capture rebuilt its at-85% polls from returned coins | Holds | Uses polls.jsonl when the watch wrote one |
| #341's windows overlap near the stop; the band edge, prior inventory and the cost statistic were open; a plain cap could fill in a few days | Holds | Windows by precedence (hybrid, agent, stop, other); bands [0.05, 0.075) and [0.075, 0.10]; prior holdings first out; the component's mean sets the cost; at most 15 a day per band |
| The reversal study's split wasn't clean; the excess was gross; week blocks may be too short; the universe is today's survivors; the "account" isn't one; the Solana check isn't a venue comparison; published evidence is mixed | Holds | A clean-boundary diagnostic (the same pick; TEST +2.14%, excess net of costs +2.18 [+1.06, +3.15], 4-week blocks [+1.07, +3.10]); the rest stated in its docstring. The registered verdicts stand |
| `--rek` and the "all 158" claim can't be checked from source | Noted | The study now says when a saved k predates today's code |
| EDGE_TEST.md still held the superseded "removing a price never raises the score" | Holds | Marked superseded; the certification's limits (replay-priced, no no_entry coins) stated; the scorer to call the engine's own exit decision |

KNOWN AND OPEN after the ninth review (a later review needn't report these unless new code makes them worse):
- watch ends and the trade's own marks are separate writes (made safe to repeat, not one transaction), and a failed
  state write can leave a restart with an older look time;
- no immutable watch or attempt ids;
- the clocks are wall-clock times, clamped into order;
- the engine's own agent-detector observations, reserves, fee configuration and landing slots aren't kept;
- the reference account and scorer aren't built; the certification is replay-priced and leaves out no_entry coins;
- the reversal study's universe is today's survivors, and its "account" isn't a cash simulation;
- no measured latency or failure rate.

Tests: tests/test_review_oct22b.py, one for each counterexample (15 tests); the certification tests that expected
GO on unwritten days now write the ledger first.

## The Oct 22 live paper smoke run and upgrade test (before the home PC's update)

The code at aa4d6ae plus the ninth round's fixes, run live in paper in the cloud container against the real APIs,
each run on its own scratch journal. Read only through the mechanics checks (memebot/strategy/ledger_check.py: counts,
orderings, the certification record) and a warnings/errors grep; one slip while stopping a run is in EXPOSURE_LOG.md.

| Run | What it checked | Result |
|---|---|---|
| 1: default settings (night skip on), 02:20-02:32 UTC | first start, the ledger, a clean stop | No errors; 3 watches, 3 ends; clocks in order; the stop flushed its uptime record |
| 2: the same journal, night skip off, 02:32-02:44 | a settings change at a start, real paper buys | 2 paper buys, rule "pass", their clocks in order; 5 watches, 5 ends. Found the two bugs below |
| 3: the same journal, restarted, 02:45-02:49 | restore and reconcile | The coin still watched at the stop was restored, and its end written a second later (it graduated while the bot was off); uptime records leave the gap, none overlap |
| Upgrade A: the Oct 18 version (36ee25e, the home PC's most likely) for 5 minutes, then today's code on its journal | schema upgrade, a stale lock file, a test not yet started | No warnings or errors; the lock didn't block; the test kept its number under the new settings (`replaced_before_start` names the old) |
| Upgrade B: as A, with the old test moved back to Oct 19 and its days written by the Oct 18 code's own `settle` | the home PC's case: a test that started and has days written | Test 1 archived with its 2 written days under its own key, marked invalid with 88 days unwritten (the settings changed); test 2 starts at the next midnight; the record and its `.bak` agree |

The certification record and its fingerprint are the same from 36ee25e to ee2f3ff (Oct 20 01:47) apart from a
setting that's off by default, so upgrade A and B cover every version the home PC could be on (it stopped answering
on Oct 20 morning, before 82b2ed9).

Two bugs found and fixed (6f7e3f0):
- **Curve reads for other launchpads' coins.** The scan asked the chain for the curve of every coin on the
  graduating board, Meteora DBC coins included. Those never have a pump.fun curve, and an empty answer was read
  again at every scan, so they made most of the "curve reads that didn't answer" (290 in 10 minutes). Only plain
  pump.fun coins are read now, and a coin the chain answered without waits a minute; a failed batch is still read
  again at the next scan. Run 2 after the fix: 37 in 10 minutes, at the same scan rate.
- **A settings change before a test's first day spent a test number.** Run 2's start archived test 1 (which had
  observed nothing) and started test 2, so the GO bar rose from 40 to 120 for nothing seen. A test that hasn't
  started and has no ledger days now takes the new settings and keeps its number, unless a later number was already
  handed out. On the home PC this doesn't apply (its test started Oct 17): the update starts one new number, as
  planned.

Tests: tests/test_smoke_oct22.py; tests/test_review_oct22b.py (the kept number); the certification tests that
counted on a new number before a test's start now change the settings after it.

## The tenth review (Oct 22, GPT read-only, narrow: Part A at most 5 findings, Part B ideas that add edge)

The reviewer started at dac557c and finished at a2ef806 (the smoke-run commits landed during it), read-only.

**Part A: one finding, and it holds.** The report's GO came from the written ledger plus the days it computed itself,
and the ninth review's guard held GO back only for a day 55 hours past its end. A day settled 6 hours after it ended
could tip the report to GO before the bot had written it (a restart's grace holds the write back an hour). Fixed: the
GO is the written ledger's own, as of its last day (the same check the archive's `first_go_day` makes); the figures
shown still include the days computed here, and a line says when those would make it GO but aren't written yet.
Reproduced first: 26 written days of 38 buys (988, under the 1,000 needed) and a 27th settled but unwritten read GO.

**Part B and its cost section, checked:**

| Idea | Verdict | What was done |
|---|---|---|
| 1. Uptime: the supervisor, autostart and an outside heartbeat | Holds; already built | The owner's weekend list (README: `-AtStartup`, the BIOS "Restore on AC power loss", healthchecks.io) |
| 2. Poll the pool every 0.5 s around the two sales | Half holds | research/poll_speed_study.py on margin_study's Oct 4-6 tapes, paired: at the ~300 s agent-timed sale nothing at the live path's 1.5-2.5 s to landing (+0.19 [-0.19, +0.68] at best); the review's "1.2 points a second" was the sale's landing latency, not the poll. At the g+30 hybrid's call, +0.24 to +0.72 points a coin it sells, every interval spanning 0, and the shadow book already judges at exactly g+30. Built for the hybrid only: `hybrid_poll_s` 0.5 s from one interval before g+30 until the call is made (taken out in the eleventh review: on the whole exit it gains nothing) |
| 3. A lower buy priority fee | Holds as a live question | Ideas #272: a random 0.0001 / 0.00002 SOL per buy in the first live stage (below), never in paper |
| 4. A third BOOST slot | Holds, larger than the review guessed | F (Oct 2-16, exploratory): with 2 slots the bot takes 68-74% of the rule's buys, with 3 84-88%; the extra buys average the same as the rest. Not changed: Ideas #253 left slots to the owner. `max_positions` isn't in the fingerprint, so it doesn't restart the certification |
| 5. JitoSOL bought at a discount to its redemption value | Doesn't hold today | One read (Oct 22): Jupiter pays 11 bps under the stake pool's value, the size of the exit fee; the review's 1% trigger is 9x that. Parked |
| Cost 2: paper fills whatever the price did on the way | Holds | Paper now reads the price as the order is built and again after its latency, and applies live's two checks (compared on the wrong quantities until the eleventh review): the price floor before sending (unsent, no fees) and the slippage on the way (failed, fees paid). Found while fixing it: a manual or alarm sale (`sell_position`) priced its order from the indexer, whose lag after a crash sets a floor live refuses; it now takes the chain's price first |
| Costs 1, 3, 4, 5: the delay chain, fixed fees, the pads, the 60 SOL curve depth | Known or small | The delay chain needs the live stage (KNOWN AND OPEN); the fees and pads are in research/cost_audit_study.py; at 0.05 SOL a never-graduate's sale moves a ~30 SOL curve by ~0.1% |

Tests: tests/test_review_oct22c.py (the GO from the written ledger, the burst's window, paper's two checks, the
chain's price for a manual sale); tests/test_paper_requote.py and tests/test_trading.py read prices as the build and
the landing now do.

## The eleventh review (Oct 22, GPT read-only, narrow, at bdd19b5)

Four Part A findings; all four hold.

| Point | Verdict | What was done |
|---|---|---|
| 1. The written-only GO ignored newer evidence: a settled loss, a day still waiting for its scores or a broken bound left a written GO standing | Holds (the tenth round's fix dropped the old condition) | GO needs both: the written ledger passes as of its last day, and everything settled now (the computed days included) passes too. A line says when the ledger's GO is withdrawn for now. Reproduced first |
| 2. Paper's two checks compared the wrong quantities: impact counted against the slippage (a 9% fall with 1% impact failed a 10% sale live fills), and a move in the order's favour before the build didn't count toward the floor | Holds | Paper compares outputs as live does: the quote (the build's price less fees and the impact, quoted at the build's price) less the slippage against live's floor, then the landing against the quote. A test decides a grid of 324 orders a side both ways (cases within 0.1% of a boundary left out), live's own `_reference_floor` on the same numbers: it fails on the tenth round's code and passes now |
| 3. The 0.5 s burst was a sleep after each pass (curve reads, pool reads and up to 1 s of exit jobs before it), sped up every held coin's reads, and shared the 8-a-second RPC limit with buys and sales | Holds | Moot: the burst is gone (4) |
| 4. The poll study fixed the hybrid's call at 30 s; a faster read can call a coin differently | Holds, and it decides | research/poll_speed_study.py now replays the whole exit on every graduate: -0.02 [-1.36, +1.27] to +0.27 points; a 0.5 s read calls ~5% of draws differently, mostly selling a coin rising through 1.1x that the 2 s read keeps, and those are worth what the earlier sales gain. The burst and its setting are taken out; the exit settings are as before bdd19b5, so this round adds nothing to the fingerprint |

Part B, checked:
- **A third slot (its first pick):** the paired test it asks for doesn't need two paper accounts: the shadow book holds
  every rule buy with its sale time, so 2 and 3 slots can be replayed on the same buys. Registered in Ideas #344 (28
  days from Oct 23, read once, a kill rule). Its exposure point stands: 0.10 to 0.15 SOL open at once, 15% of a 1 SOL
  bankroll if three never-graduates overlap.
- **A shorter sale path:** the wallet branch read the SOL balance, the token balance and the account inventory one after
  another; they now run together (memebot/execution/live.py, `_build_trade`). It saves time only when that branch is
  slower than the route request, which only the live stage can show; per-stage timings are added to its list.
- **The buy-fee experiment:** its primary outcome is now net value per assigned opportunity, missed and failed buys
  included, and the cheaper fee needs a frozen non-inferiority margin to win (research/STATUS.md).
- **Exchange-coin reversal (#342):** Kraken's entry tier is 0.40% maker / 0.80% taker (its fee page, Oct 1, 2026); at
  0.05 SOL a trade we never leave it. A 1.6% round trip instead of the study's 0.30% leaves ~+0.84% a trade.
- **Spot/futures carry:** Kraken's derivatives aren't offered to Canadian residents; at this bankroll it's ~0.0001 SOL
  a day anyway. Not pursued.

Tests: tests/test_review_oct22c.py (the withdrawn GO; paper against live on the same numbers); the burst's test is
gone with it.

## The Oct 26 code audit (Claude, a2ef806..82f8545, before the home PC's update), checked and fixed

Seven findings, each reproduced by a test that failed on 82f8545 (tests/test_audit_oct26.py); all seven hold.

| Point | Verdict | What was done |
|---|---|---|
| 1. The report's GO needed the newest settled day in its 14-day window, and a day with a trade still waiting for its final score stays out for up to 48 h: with one such trade a day (no candle covering g+30), a GO the ledger wrote never showed | Holds (the eleventh round's "withdrawn" rule had no way back) | GO is checked on every settled day with each waiting trade counted as a total loss (-reserve): it can't hide a loss that way, and a GO that holds then holds whatever the score turns out to be. The figures shown are as before; a line says when GO holds with waiting trades at their worst. The ledger is unchanged |
| 2. The slot test never counted an unresolved buy (an open shadow trade has no entry time, and that was checked first), so its 5% rule couldn't fire | Holds | A buy's day is its trigger's until it resolves; unresolved buys are counted |
| 3. The slot test could lock its read-once verdict on Nov 13 with 21 counting days, though its window runs to Nov 20 | Holds (an ambiguity in the registration) | No verdict before the window's 28 days have ended: INSUFFICIENT until then. Registered Oct 22; amended before any of its data was read (research/EXPOSURE_LOG.md) |
| 4. Paper filled a non-urgent route whose price impact is over its slippage; live refuses it unsent | Holds; BOOST's 0.05-0.1 SOL against 85+ SOL pools never gets near its 8-10% | Refused unsent in paper, when paper knows the impact (the curve's model, or a pool of known liquidity: its 5% stand-in for an unknown pool doesn't refuse). The parity grid now models live's impact refusal too |
| 5. Paper drew its "failed to land" lottery (fees paid) before the refusals live makes before sending: ~4% of the orders live refuses unsent paid fees in paper | Holds; tiny | The refusals come first (the build's price read, then the impact and floor checks), then the latency, the lottery and the landing check |
| 6. Once a test ended, the 14-day window wanted days past its end that no test computes: from 30 h after its 90th day, an ended test's GO read as withdrawn | Holds | The window stops at the test's last day |
| 7. The 24 h follow-up read each moment's price from the minute starting at it, up to 60 s late | Holds; research data only | The last close at or before the moment (a candle closes at its start + 60 s); summaries carry "v": 2, and the export a v column (the laptop may have v1 rows) |

Checked and found correct by the audit: paper's side conventions and floor against live's `_reference_floor`; GO
never shows without both the written ledger and the settled days; the slot test's replay, re-costing and bootstrap;
the follow-up's windows, retries and give-up; the engine's graduation hook, pace fields and chain-priced manual sale;
the three-read gather. The upgrade from the home PC's version (journal written by 36ee25e, opened by this code) ran
clean: the settings fingerprint changes, so the running certification test is archived and the next starts at the
following UTC midnight (as planned), and the slot test counts only days after the update (36ee25e writes no "up"
records). Suspected, not tested, left as is: the report's slot line leaves held positions out of its replay
(report-only); an "up" record after a scanner gap carries the pace at its flush, not over its own interval. Checked
since: the graduates table's "pool" is PumpPortal's own field, a venue name ("pump" by default), not the pool's
address (memebot/data/pumpportal.py); the address can be found from the mint when it's needed.

## The twelfth review (Oct 26, Claude on another model as the outside reviewer, read-only, at 82f8545), checked and fixed

The outside-review role moved from ChatGPT to a separate Claude reviewer (narrow: Part A at most 5 findings ranked by
money impact, Part B ideas, a costs section). Three Part A findings; all three hold. Tests:
tests/test_review_oct26_fable.py (each failed at 82f8545).

| Point | Verdict | What was done |
|---|---|---|
| 1. The slot test (and the report's slot line) held each buy's slot to the shadow book's exit time. For a never-graduate whose coin stopped trading before the 2 h time stop, the replay ends at the last candle, while the bot holds it to the time stop (no stop): 144 of F's 208 never-graduates, 11% of its rule buys. A hybrid-sold graduate kept its slot to g+300 | Holds: it biased the registered statistic against the third slot exactly where it matters (dead coins holding both slots) | boost.slot_end: a never-graduate to the time stop, a graduate the hybrid sold (under today's exits) to g+30 + the reaction time, the rest to their sale. The slot test and the report use it. Amended before any of the window's data was read (research/EXPOSURE_LOG.md) |
| 2. A graduate's 24 h follow-up gave up after six hourly tries, so a site block over 6 h (Oct 16's lasted 16 h) lost every graduate due in it for good | Holds; research data only | A failed request backs off 1, 2, 4, then 6 h and is given up a week after the graduation; only answers without candles count toward the six tries |
| 3. `memebot export-graduates` wrote the rule's own coins' prices (x5m is the 300 s sale's level) inside the registered windows, which the report hides | Holds | The rule's coins from Oct 17 are left blank unless --unmasked (and the export says so). export-shadow has the same property and is left as is: the entities test reads it, and its use is logged |

Checked hard by the reviewer and found right: paper against live's floor (the grid decides both ways), certify's GO
rule, live's gathered reads, the pace keys, graduate_put, the slot test's verdicts and lock, the exit fingerprint.

Part B, ranked by the reviewer (Ideas #348-#350):
- **B1/B2, the sale path's clocks (#348):** time /build + simulate in paper with a watch-only key (nothing sent);
  then, live only, build the agent-timed sale ahead. The live per-attempt record measures the same clocks.
- **B3, a pace check around Oct 17** (pump.fun's 0.45% app fee started then, REPORTED; curve and pool fees
  unchanged, and the fee doesn't apply to Jupiter-routed swaps): every forward window starts after it. Noted, not
  registered: the "up" records carry the pace, and the tests' power reads F's baselines with that caveat.
- **B4, free a slot when the coin is dead (#349):** after the slot test.
- **B5, post-buyback drift on the graduates the rule didn't watch (#350):** once ~400 are kept.
- **B6:** nothing new outside memecoins; build the decision-anchored scorer so it can score any paper account.

Costs (the reviewer's): book 6.07% / audited 3.07% round trip at 0.053 SOL, verified; calibrated at a 1.5 s sale
latency and ~1.2 points optimistic at 2.5 s (unmeasured, #348). The audited costs are sized at shadow_size_sol 0.07
while the paper stake floors at 0.05 (fixed costs 0.31% vs 0.44%): the night and slot tests' audited line is ~0.1
point kind. shadow_size_sol is in the fingerprint, so it changes only with an update that starts a new test anyway.
Paper's fail rate (4%/2%) is conservative against the audit's; its 80 bps extra slippage leaves fills ~0.7 point
kind, and no decision rests on paper's fills.

## The Oct 26 fault-injection test (Claude, before the bot runs unattended again), checked and fixed

Eleven problems, reproduced by tests/test_chaos_oct26.py (14 cases, all failing at 00c75bf), fixed in 64e17b5:
paper cash saved apart from its trade (a hard stop within a minute double-counted a stake or lost a sale's proceeds);
a certification day written right after a long sleep, before the replays caught up; one refused journal write at a
trigger losing the scan's other triggers; a clock stepping back giving a watch two ends; a journal refusing writes
blocking every sale; rollback-mode SQLite letting any reader hold up every write (now WAL, a 2 s busy timeout);
rate-limit answers waited out however long they asked (now 30 s at most by default); one malformed board row
breaking every scan; most wakes from sleep restarting the bot; a second supervisor killing the running bot; and
`memebot simulate` writing a fake backup of the real journal. Not done: the paper vault sweep still saves cash by the
minute; a persistently refused write inside the trigger loop's decision updates still raises (a full disk). Held up
under the same injections: a stop mid-buy, restarts with open positions, the nightly backup during writes, a
graduation reported five times, a pool that never appears, null or extreme board fields.

## The thirteenth review (Oct 26, Claude on another model, read-only at 34d26cd), checked and fixed

The diff 82f8545..34d26cd (the day's ~25 commits). Tests: tests/test_review_oct26b.py (both failed at 34d26cd).

| Point | Verdict | What was done |
|---|---|---|
| A1. The new 28-day GO rule (the tail study's, adopted the same day) is weaker than the 14-day rule it replaced for the first two weeks after an edge vanishes, and says nothing while a test is 28 days old or younger (the window is the whole test, so "half the test's mean" always holds): 28 strong days then 14 losing days read GO | Holds (on the tail study's generator: F's edge 28 days then none, read at day 42, GO 62% under the new rule against 41% under the old) | GO needs both: the 28-day share rule and the last 14 days' mean a buy above 0 (CERT_RESULT_VERSION 8; no test had started under 7). On the generator this costs a real +3% edge nothing at day 90 |
| A2. scan_source=fallback is in the fingerprint and restarts the certification, while net-check's advice and the docs recommend it without saying so | Holds (kept in the fingerprint: it changes which coins trigger) | `memebot set` now says when a change touches the certification's settings (a new test, a higher bar); the runbook already said so |
| A3. research/graduates_test.py printed the rule's own graduates' holding shares on every run, INSUFFICIENT included, inside other tests' windows | Holds | Printed only with its verdict (amended before its window starts; EXPOSURE_LOG) |

Part B, noted: the live stage's 2 s quote-age rule in the executor (round 4's pause-rule work), a reported-only
2-slot line in the entry-level test (later), the AND rule's numbers rerun in the tail study (done for the tests).
Checked hard and found right: the worst-case GO is conservative for every condition; paper's pre-send and landing
checks match live; attempts never raise into an order; the entry-level test is symmetric; the graduates test's
values; the tax ledger's identities; WAL copies; the supervisor's wake logic; the cost audit's salted draw.
