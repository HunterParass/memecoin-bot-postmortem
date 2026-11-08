# The fourteenth outside review (Nov 8): the Nov 6-7 code

In plain English
1. I read the new code of Nov 6-7 (the chain tape, crowding watch D, the "below the plan" score, test C, screen A1,
   the 312 s line, the doctor and report lines) and checked it against Helius's docs and pump.fun's program layout.
2. Five real bugs, each shown by a test that failed before the fix and passes after (tests/test_review14_nov08.py).
   None touches a trading decision or a registered test's result; three would have made a monitor read wrong.
3. The worst: crowding watch D threw away a whole coin whenever one of its top late buyers had closed their token
   account before graduation (a common flipper habit), three tries and gone. Fixed: that wallet is skipped.
4. Also fixed: an empty chain answer was saved as a coin's "tape" for ever; the chain was read 20 s after a trigger
   (its index of finalized blocks may still lack the last trades: now 120 s); the doctor's "T and M wait until ~90%"
   could never reach 90% once buys fell out of the 14-day backfill; screen A1 saved a pool in both its lists twice.
5. Not fixed, for you: the crowd-at-the-buy fallback reads the chain for every coin that reaches the buy level, not
   only the rule's buys (~60-100 coins a day, 10-20 credits each: ~20-60k Helius credits a month the 860k plan
   doesn't count). Nothing else found in below_plan, crowd_test, the 312 s floor, the engine/config wiring.
6. No blinding exposure. Next: merge, run the five new tests and the four Nov 6-7 test files; decide on item 5.

## What was checked, and how

Read: memebot/data/chain_tape.py; its use in memebot/strategy/boost.py (`_chain_tapes`, `_save_tape`,
`crowd_at_buy`'s fallback, `tape_coverage_line`); memebot/strategy/crowd_watch.py; memebot/strategy/below_plan.py;
research/crowd_test.py; research/below_plan_design.py; research/a1_screen.py; research/mechanical_flows_probe.py
(`scan_rows`, `dca_rows`, `dca_live`); the 312 s floor in memebot/strategy/buyback_watch.py; the doctor and report
additions in memebot/cli.py; the crowd_watch wiring in memebot/engine.py and memebot/config.py; and their tests
(tests/test_chain_tape_nov06.py, test_crowd_watch_nov07.py, test_below_plan_nov07.py, test_crowd_test_nov07.py,
test_a1_screen_nov06.py: 28 tests, all passing before and after).

Primary sources read (VERIFIED):
- Helius, getTransactionsForAddress reference: `limit` 1-1000 in both detail modes; `filters.blockTime` takes
  gte/gt/lte/lt/eq, `filters.status` succeeded/failed/any; the answer is `result.data` with `result.paginationToken`
  (null at the end); every item carries `slot`, `transactionIndex` and `blockTime` (integer or null).
- Helius pricing: "getTransactionsForAddress costs 10 credits per 100 full transactions returned, rounded up, with a
  10-credit minimum"; the free plan 1M credits a month.
- pump.fun's IDL (pump-public-docs, idl/pump.json), TradeEvent: mint, sol_amount u64, token_amount u64, is_buy bool,
  user pubkey, timestamp i64, then the reserves; its discriminator's first byte 189.

## Bugs found and fixed (each with a failing test in tests/test_review14_nov08.py)

| # | Where | What went wrong | Fix |
|---|---|---|---|
| 1 | memebot/strategy/crowd_watch.py:200-202 (`read_coin`) | A top late buyer with no transaction since the migration gets `getTokenAccountBalance`. A flipper who sold out on the curve and closed the account (rent back: Trojan, BonkBot, Photon do it by default) makes the node answer an error, `SolanaRpc.call` raises, and the WHOLE coin read fails; after 3 tries the coin is dropped. D's ~10 coins a day are then biased toward coins whose late buyers all held: the measure it watches (bags out before 294 s) reads low. | `RpcError` on that one call means "nothing to follow": the wallet is skipped, the coin is kept. Test `test_a_closed_token_account_doesnt_lose_the_coin`: before, RpcError; after, 2 late buyers, 1 followed, out_294 0.60. |
| 2 | memebot/strategy/boost.py `_chain_tapes` (was line 1949) | An empty chain answer (the index lagging, or a wrong address) went through `_save_tape`: `tape_n_trades` 0, `tape_complete` True, stored, and never read again (`"tape_n_trades" in features`). The doctor's coverage line counted it neither as a tape nor as given up. A curve at 85% has had hundreds of trades, so an empty answer is never a tape. | An empty answer counts as a failed try (retry after RETRY_AFTER_S), nothing saved. Test `test_an_empty_chain_answer_is_a_retry_not_a_tape`. |
| 3 | memebot/strategy/boost.py `_chain_tapes` (TAPE_DELAY_S 20 s) | The chain was read 20 s after the trigger, pump.fun's delay. Helius indexes finalized blocks (~13 s behind) and doesn't publish its index lag, so the last seconds before the trigger could be missing from a tape that is saved once and never re-read; T's `tape_buyers <= 123` is a count, so an undercount flags too many. The filter is the trigger's time, so a later read can only hold more. | `CHAIN_TAPE_DELAY_S = 120.0` for the chain path only. Test `test_the_chain_is_read_later_than_pumpfuns_list`. Judgment call on the value: 120 s is safe, nothing reads the tape in real time (M's model scoring waits for it, within the same minute-scale loop). |
| 4 | memebot/strategy/boost.py `tape_coverage_line` (was lines 3516-3517) | "given up" counted only buys whose 3 chain tries were spent. A buy older than VARIANT_BACKFILL_S (14 days) is never tried again, so it stayed "waiting" for ever, and the "~90% have one" bar could become unreachable (e.g. a pull after Nov 13 for the Oct 30 buys). | Out-of-reach buys count as given up. Test `test_doctor_counts_the_buys_out_of_the_backfills_reach_as_given_up`. |
| 5 | research/a1_screen.py:62 (`record`) | Two `scan_rows` calls (the busiest 40, then the seven tokens' pools), so the dedupe "a token's pool also among the busiest is scanned once" (the Nov 7 amendment's frozen text) held only inside each call: such a pool was scanned and saved twice a week, and a candidate in it would show double "scans" (two extra GeckoTerminal calls too). | One `scan_rows(tokens, TOP)` call. Test `test_a_pool_in_both_of_a1s_lists_is_saved_once`: before `['PUMPSOL', 'PUMPSOL']`, after `['PUMPSOL']`. Before A1's first scan (Nov 9), so no amendment is needed; the candidate rule itself is unchanged. |

Measured: the five tests fail on the Nov 8 HEAD (b68236d) and pass after; the 28 Nov 6-7 tests still pass;
`ruff check --select E,F,W,I --line-length 120` adds no issue on the touched files (boost.py keeps its 45 pre-existing
long lines, none mine).

## Found, not fixed (the owner's call or a design change)

1. **The crowd-at-the-buy chain fallback isn't limited to the rule's buys (VERIFIED in code; the credits REPORTED).**
   `crowd_at_buy` is spawned in `Engine._boost_order` (memebot/engine.py:2034) for every coin that reaches the buy
   level, before the rule's checks run, and since Nov 6 it falls back to the chain (10 credits a page, a second page
   when 100 transactions hold under 100 trades). The config comment and ideas.md's budget ("rule-passed coins only,
   ~70k a month", plan ~860k of 1M) count the tapes only. Population: in F (Oct 2-16, counts only) the crowd was read
   on a median 62 coins a day (827 of 3,914 triggers); today's ~61 rule buys a day and ~286 triggers suggest 60-100
   chain reads a day, i.e. ~20-60k credits a month on top of the plan. Proposals (either is small): (a) skip the
   fallback while `budget_tight()` (recording-only, like D does); (b) defer it to the record loop for the rule-passed
   coins only, keeping the buy's time as the filter (the chain answer is identical whenever it is read), which also
   covers test C's population exactly. Both change what test C records (a buy without the crowd isn't scored), so
   they are the owner's call before C's window starts.
2. **Crowding watch D follows the top late buyers by tokens BOUGHT, not held** (crowd_watch.py:174). A curve flipper
   who bought 2M at 90% and sold it before the migration ranks first and has no bag; bug 1 above made that crash, now
   it costs a wallet slot (TOP = 10) and two RPC calls. Ranking by net tokens held at the migration (bought minus sold
   on the tape) would follow the real bag-holders. A design change to a monitor the owner said yes to: propose.
3. **Screen A1's DCA flag matches frequency only** (a1_screen.py `candidates`: `abs(freq - gap_s) <= 20% freq`),
   while the frozen text says "median gap AND size match a live DCA order into the same token (within 20%)". Size
   can't be compared in general (`per` is in the input token's raw units), only for USDC/USDT-funded orders. Either
   amend the text to "gap" (before Nov 9) or price the stable-funded orders. The flag only labels candidates for a
   judgement by hand; it decides nothing.
4. **`scan_rows` reads GeckoTerminal's UTC timestamps with `time.mktime`** (local time). Gaps and spans are
   differences, so a constant offset cancels; only a 300-print window crossing a DST switch would be off by an hour.
   The scheduled task runs in UTC. `calendar.timegm` would be exact. Harmless today.
5. **D depends on the buyback monitor** (its rows): cli.py wires `crowd_watch` inside `if bc.buyback_watch:`, so
   `crowd_watch: true` with `buyback_watch: false` silently does nothing. Worth a line in config.py's comment.
6. **The chain tape's cut is whole seconds**: `blockTime < int(before_s)` excludes trades in the trigger's own second
   (pump.fun's cursor cut at the millisecond). Conservative (nothing after the trigger can enter); up to a second's
   trades fewer than pump.fun's list would hold. Not worth a change.
7. **`TX_CAP = 5`** in D: a followed wallet's 6th+ transactions in 0-360 s are ignored, so `out_294` is understated
   for very active sellers. A design choice; noted so the baseline isn't read as the whole picture.

## Checked and found right (VERIFIED by reading, the primary sources above, or the existing tests)

- chain_tape.py: the TradeEvent offsets (mint 8-40, sol 40-48, tokens 48-56, is_buy 56, user 57-89, timestamp 89-97)
  match the IDL; the event is taken from "Program data:" logs and emit_cpi inner instructions, each payload once;
  the coin's own events only; the price is SOL a whole token, the unit of GRAD_PRICE_SOL; the credit meter (base 10
  from TEN_CREDITS plus `ceil(n/100)*10 - 10`) equals Helius's "10 per 100 full, rounded up, minimum 10"; the page
  parser matches `result.data` / `paginationToken`; `transactionIndex` is in every item, so trades inside a block
  keep their order; `complete` is False whenever the newest `want` trades were trimmed or a page token remained.
- boost.py: `_chain_tapes` reads the rule-passed classes only ("bought", "account", the certification's), newest
  first, with its own tries; the chain answer can hold nothing after the trigger (the filter is `t.ts`), so the
  backfill can't add information the trigger lacked (the Nov 6 amendment's claim). `crowd_at_buy`'s fallback keeps
  `now` as the cut and marks `crowd_src`.
- crowd_watch.py: no price, SOL amount or return is kept (tokens, counts, slots, seconds); the tape's price serves
  only the 80% cut; `out_294` (< 294 s), `near_sale` (240-306 s of the tokens out by 360 s), dumpers (half the bag by
  360 s) and the after-agent count (0-2 slots) match the docstring; `farmed` counts the curve's signatures BEFORE the
  migration (bots fill the newest after it); the daily caps and `budget_tight()` hold; a failed coin is retried at
  most 3 times.
- below_plan.py: the factor `1 + lam (g(N) - min(S, cap))` has mean 1 under the plan when g(N) = E[min(S, cap)], which
  is how below_plan_design.py computes it (`np.minimum(s, DAY_CAP).mean()` over 8,000 days a cell, then smoothed), so
  the score is a non-negative martingale and Ville's bound (5% at FIRE 20) applies; the mixture of three lams is a
  martingale too; `1 + lam (min g - cap) > 0` for every lam (the test checks it); N past the table's end uses g(120),
  which is smaller than the true g there (g rises with N), so the bet only shrinks; days before START or before the
  test's start are left out; the design's admission mimics certify.cohorts (`settled - (open + 1) res < -cap`).
- crowd_test.py: C starts the midnight after the later of T's and M's window ends; before the read, counts only
  (the test asserts no "%" or "jackpot" in the text); the read at 1,200 needs the FIRST 1,200 scored buys all closed
  (no cherry-picking of closed ones); under 400 at day 60 + 1: INSUFFICIENT; the verdict is written once and repeated.
- buyback_watch.py: `under_floor` counts the last 20 boosted coins' `last_s < 312`; 5 of 20 alert once, cleared at
  1 or fewer; the `continue` sits after the band logic, so no metric's band check is skipped.
- mechanical_flows_probe.py: the legacy DCA account's 289-byte layout (user, in, out mints; then idx, next_cycle_at,
  in_deposited, in_withdrawn, out_withdrawn, in_used, out_received, in_amount_per_cycle, cycle_frequency; created_at
  at 280) reads the right fields for `left`, `per`, `freq` (REPORTED: from the Jupiter DCA IDL as I know it; the
  public SDK path I tried returned 404). `scan_rows` pages on until 40 non-pump, non-stable pools remain and dedupes
  within a call; a quote-side token's buys are the pool's "sell" prints, handled.
- cli.py / engine.py / config.py: the doctor's new lines are counts only (the unscored buys the look bought, the
  tape coverage); the report's below-plan line sits under the certification's; `crowd_watch_once` runs every 300 s
  and stops offline; D gets its own slow RPC client (0.5 a second, no retries), Helius only.

## Blinding

No outcome read. research/shadow_oct16.csv (already-read F) was opened for counts only: triggers a day, how many
had a crowd read, how many the rule bought. No price, return or graduation of any coin after Oct 16 was read; the
tests use fakes.

## Files

- tests/test_review14_nov08.py (new): six tests, five of which failed on b68236d.
- memebot/strategy/crowd_watch.py: bug 1.
- memebot/strategy/boost.py: bugs 2-4 (`CHAIN_TAPE_DELAY_S`, `_chain_tapes`, `tape_coverage_line`).
- research/a1_screen.py: bug 5.
- research/REVIEW14_NOV08.md: this file.

## What I'd build next

1. The crowd fallback's population (item 1 above): defer it to the record loop for rule-passed coins, keeping the
   buy's time as the cut, with a `budget_tight()` gate. ~20 lines in boost.py and engine.py plus a test.
2. D's ranking by net tokens held (item 2), and a `followed`-by-reason count (skipped: closed account, page full,
   no balance change) so the doctor shows how much of each coin D really saw.
3. A one-off check on the home PC (Helius): a research script that reads the chain tape for 20 rule buys that have a
   pump.fun tape from before Oct 30 (the bot itself never fetches a second tape) and compares `tape_buyers` and
   `tape_avg_buy_sol` row for row, to turn the Nov 6 "same rows" claim from REPORTED to VERIFIED before T and M read.
   Mechanism only: counts and SOL sizes before the trigger, no outcome.
