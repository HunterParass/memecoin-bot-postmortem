# The decision-anchored scorer with a reference account: BUILT Oct 26 (round 4), NOT FROZEN

research/EDGE_TEST.md specified it (GPT's twelve steps, the seventh review's eight-part table, the eighth review's
tightened contract) and research/STATUS.md section 3 lists it as step 2 before any real money. This page is its
design: what it computes per decision, how each step maps to code, what is frozen and how, how it relates to the
certification, every choice the owner must freeze with a recommended value, and what remains before its clock can
start. The code: memebot/strategy/scorer.py (the library), research/scorer.py (the contract and the read),
tests/test_scorer.py (20 tests on synthetic journals). Nothing here changes a trade.

## What it computes, per decision

The unit is an **opportunity**: one coin, one watch of the opportunity ledger, anchored at the first "decide" record
whose rule check passed (`validated_at`: the fresh on-chain read done). It is the bot's own decision time, never the
replay's entry (a minute's open) and never paper's fill. Every decision of the watch is kept (a slot wait's second
look is a second decision at its own `validated_at`).

For each opportunity, in the order of its decisions, the **reference account** asks, with only what it held at that
moment: is the rule's pass recorded ("pass"; "unchecked" stays unresolved; a refusal by the rule or the look is not an
opportunity); is a slot free (positions hold theirs until their sale lands; an unresolved one to its settlement
deadline); is there cash for the stake; does the day's budget allow it (certify's rule: the day's settled result less
every open position of the day and the new one at the reserve stays above -8 stakes). A refusal is a **missed buy**
("slots full", "balance", "budget"), counted in the day's opportunities. An admission is possible only at a recorded
decision: the account never invents a look the bot didn't make.

An admitted opportunity is **executed** on the coin's own trades (the journal's `decision_paths`, version 4): the buy
lands at `validated_at` plus a latency drawn from the frozen distribution with a random stream keyed by the
opportunity (so a later event never moves an earlier draw), at the price standing then (the last trade at or before
the landing second). It **fails** with its fee when the curve completed before the landing, when the fill is more than
the bot's `buy_slippage_bps` above the decision's price, or on the frozen failure draw. A filled buy is then handed
to the engine's own exit decision, `portfolio/exits.decide_exit`, fed the prices as the bot could have known them (a
trade at second T from T+1, at the bot's read cadence; the graduation at the stream's delay; the buyback agent's buy
at the read after its causal pattern showed) and the clock-driven moments it acts on (the g+30 hybrid call and its
late window, the agent's window, the fixed sales, the 2 h time stop from the entry, the max hold). The sale lands
after the frozen sale latency at the price standing then; a failed sale pays its fee and is tried again after the
engine's retry delay (the hybrid's call stands, as in the engine), up to a frozen number of tries. While the scanner
was down (the ledger's "up" records) nothing is read and the position is held.

The result is the net return in stakes under the frozen costs (buy side, the sale's venue side, the fixed fees,
every failed attempt's fee), with its entry and exit times, so cash and the slot are released when they really are.
A trade without evidence for a moment it needs (no decision path, an incomplete record, a sale landing outside a
covered window, a scanner that never came back) is **unresolved**: kept, charged the reserve (one stake plus the fixed
fees) at its day's settlement deadline, its slot held to that deadline. A path not collected yet is "waiting" and the
day isn't final until it comes or 48 h pass.

Days: every calendar day from the clock's start, a day without buys at 0, settled 6 h after it ends; a trade is the
day of the decision that admitted it, a missed opportunity the day of its first pass. Each day carries the
certification's cohort (admitted, net in stakes, budget refusals, unresolved, bound violations), its opportunities,
missed buys by reason, fills, graduates, refused and unresolved eligibility, the scanner's hours up, and the **net
value per assigned opportunity** (the day's net over its passing opportunities, missed and failed buys included:
the eleventh review's primary outcome).

Score: `certify.score` on the day cohorts (the mixture of bets, read any time by Ville's inequality) and
`certify.go_check` under test `TEST_J`'s share of the 5% and all of certify's conditions (the last 28 days settled,
20 active, their mean a buy at least half the test's, no broken bound), plus three no-GO rules of this scorer:
unresolved rule checks over 1% of decisions; an unresolved admitted position that held a slot while an opportunity was turned
away (resolving it could change that admission: the eighth review's corrected missing-evidence rule); more short
coverage days than the limit (no GO, never a shorter test). Beside it, never deciding: the eight-part table with each
component's check and what the run found, and paper against the account by opportunity (the seven mismatch kinds and
GPT's two alarms).

## The twelve steps, in code

| Step | Where |
|---|---|
| 1 Freeze the contract before the first eligible midnight | research/scorer.py's constants (`FREEZE`, `CONTRACT_HASH`, `TEST_J`, `COSTS`, `LATENCY_S`, `FAIL_RATE`, the stake, balance and slots) and `Contract` (every other value with its default); `frozen()` refuses to run on any None or a hash mismatch |
| 2 Opportunities from the ledger, every candidate with its id | `read_journal`: the "opp" events' "decide" records; `Opportunity.id` = mint @ first pass; the replay's and paper's answers attached beside, never used for the result |
| 3 Decisions read only what was known by then | `PricePath.known_at` (a trade at T from T+1); `_draw` keyed by opportunity; admissions from earlier exits only; the perturbation test `test_a_later_event_never_changes_an_earlier_decision` |
| 4 The full rule apart from the account's gates; a check that couldn't run stays unresolved | `Decision.passed` / `refused`; `Opportunity.eligibility` ("pass", "refused", "unresolved"); the unresolved share's no-GO |
| 5 The decision's own time, the earlier observations beside it | the anchor is `validated_at`; `scan_at`, `submitted_at`, `outcome_at` kept on the Decision |
| 6 One continuous reference account in time order | `run_account` and `Ledger`: slots, cash, the day budget, slot waits at recorded decisions, positions and cash across midnight |
| 7 Entry at the modelled landing, priced on the state then; failures and paid retries | `execute`: the keyed latency draw, `standing_at`, the three failure cases with `buy_fee_pct` (no buy retry: the bot makes none) |
| 8 The bot's own exit machine | `_sell` drives `decide_exit` on the known prices; the sale's latency, failure draw, `sell_fee_pct`, retries |
| 9 Each result with its amounts, fees, cash flows and exit time | `Trade`; `Ledger.settle_to` releases cash at the landing; the reconciliation after every event raises on a mismatch |
| 10 Missing data conservatively; no GO on unresolved eligibility or coverage past the limit | `Trade.unresolved` charged the reserve; `Result.blocking`; `Result.problems` |
| 11 Paired diagnostics | `paired`: the seven mismatch kinds, the alarms; `eight_part_table` |
| 12 Settle and archive as the certification does | `research/scorer.py`: `scorer_ledger.json` (final days written once, never rewritten, a changed day STOPS), `scorer_verdict.json` at the test's end through research/registry.py (read once) |

The eight-part table (the seventh review, finding 13) is printed by every run with each component's minimum design,
its check and the result on that run. Two checks are not met today and say so: "Execution: matches decoded
transaction examples" is NOT YET (no measured landing time or failure rate until the first live stage), and the
exit machine's buyback-done exit (`sell_when_boost_done`) never fires in the scorer because the evidence doesn't hold
pump.fun's buyback mode for coins the bot didn't buy (the agent-timed and fixed sales do the work on a BOOST coin).

## What is frozen, and how

Everything the result depends on is a field of `Contract`: the six constants the owner sets, the stake, balance and
slots, the budget, the slippage limit, the sale's latency and retries, the graduation and read delays, the seed, the
settlement and evidence waits, the test's length, the coverage and unresolved limits, the bot's BOOST exit settings
(`ExitConfig.model_dump()`), the certification's settings fingerprint (`certify.policy_fingerprint`: the costs, the
trigger and wait settings, the scoring versions) and the versions of the records it reads (decision paths 4, the
1-second scoring 3, the ledger layout 2, the scorer 1). `Contract.hash()` (sha256 of all of it, 16 hex characters) is
the test's identity. The freeze is one commit that sets the six constants, `CONTRACT_HASH` among them; `FREEZE` is
that commit's UTC time, and the clock starts at the next UTC midnight. At every run the contract is rebuilt from the
code and the config and hashed again: a value changed after the freeze (a constant, an exit setting, a cost setting,
a scoring version) refuses to run with "changed after the freeze". The freeze commit's hash and the contract's hash go
on research/EXPOSURE_LOG.md's registered-tests table when the owner freezes.

A clock before Oct 17 00:00 UTC (the pre-registered tests' windows) is refused; today's code refuses to run at all.

## How it relates to the certification

It does not replace it. The certification (memebot/strategy/certify.py) keeps deciding what it decides today: its
population is the replay's buys the bot's look could make, priced by the replay at the book's costs, leaving out the
paper bot's buys the replay never made. The scorer's population is the bot's own decisions, priced at its own clock
through a frozen execution model, with a reference account's slots and budget. Both score with the same mixture and
the same GO conditions, and both are advisory: a GO from either is followed by the checks in STATUS.md section 3 and
the owner's decision; neither turns real money on by itself. The owner can decide later which one gates money. The
scorer shares the 5% error budget with the certification through its test number (`TEST_J`, certify.alpha). A GO
from the scorer is conditional on its frozen execution model until a landing time and a failure rate are measured
(the seventh review, finding 12).

## The freeze list: every choice, its recommended value, and why

`python research/scorer.py --propose` prints the recommended values and the hash they give; set them in one commit.

| Choice | Recommended | Why |
|---|---|---|
| `FREEZE` | the freeze commit's UTC time, after the cost audit (#341) has been read and the fixtures checked | the eighth review's order: freeze the audit, run and read it, settle the execution model from it, check the scorer on fixtures, then start at a new eligible midnight |
| `TEST_J` | the highest test number in certify_tests.json plus 2 (the bot's running test, its one pending renewal on the update, then this) | one 5% family for every test the bot ever runs. The bot's `identity_problem` stops its own test if a higher number appears in certify_tests.json, so the scorer keeps its number here and in its own record; recording it in the lifetime file needs a one-line certify change (ignore scorer entries), left to the freeze commit. If the bot later renews to the same number both spend alpha_j: say so on the exposure log |
| `COSTS` | `--propose` after the audit: the larger of the book's at the stake and the audit's PRIMARY per component (buy side, pool sale, curve sale, fixed; a failed attempt's fee each side). The book at 0.05 SOL: buy 3.33, pool sale 2.31, curve sale 3.33, fixed 0.44, extra sale 0.21, fees 0.21 / 0.21 points | Ideas #341 as rewritten Oct 22: the audit can only make the costs more conservative |
| `LATENCY_S` | `(7.0,)` until the first live stage has 20+ landed buys, then those values | the research's 7 s after the look (boost.ENTRY_REACT_S) is the only number there is; the audit can't measure it (landed swaps only). A GO stays conditional on it |
| `FAIL_RATE` | 0.04 until 100+ live attempts, then the measured share | paper's rate, conservative against the audit's (the twelfth review) |
| `STAKE_SOL` | 0.05 | the first live stage's size and paper's floor; the audited costs are sized at 0.07 and read ~0.1 point kind at 0.05 (twelfth review), which the larger-of rule at 0.05 absorbs |
| `BALANCE_SOL` | 1.0 | 20 stakes: the budget (8 stakes) and two slots never bind on cash, so "balance" refusals stay a diagnostic of a drawdown, not a rule; the first live stage's bankroll |
| `SLOTS` | 2 | the bot's max_positions (Ideas #253, the owner's); a third slot changes the scorer's contract, not the certification's fingerprint (Ideas #344 decides it) |
| `stake_cap` | 8.0 | certify's STAKE_CAP: the bound the mixture's validity needs |
| `buy_slippage_bps` | 800 | the bot's own limit: a fill past it fails on-chain |
| `sale_latency_s` | 2.0 | boost.TICK_DELAY_S, the research's reaction time; the twelfth review: calibrated at ~1.5 s, ~1.2 points optimistic at 2.5 s (unmeasured, Ideas #348) |
| `sale_retry_s`, `max_sale_tries` | 10.0, 30 | the engine retries a failed BOOST sale every ~10 s while its window is open; 30 tries bounds a sale to 5 minutes before the position is unresolved |
| `graduation_known_s` | 2.0 | the migration stream's delay as seen in paper (unmeasured precisely; a larger value only delays the hybrid's call, which the late rule handles as the engine does) |
| `read_every_s` | 2.0 | the bot's pool and curve read cadence (the eleventh review took the 0.5 s burst out) |
| `seed` | 26 | any fixed integer; the draws are keyed by opportunity, so it only sets the stream |
| `settle_s`, `evidence_wait_s`, `test_days` | 6 h, 48 h, 90 | certify's: the longest hold, the time a path can take to be collected, the test's length |
| `min_up_s`, `max_short_days` | 12 h, 18 | the slot test's 12 h rule for a counting day; 18 is a fifth of the test: more short days than that and the account's days mostly say nothing (an outage can coincide with the worst hours: no day is dropped, the test is refused) |
| `max_unresolved_share` | 0.01 | GPT's alarm level for unmatched eligible records (over 1% investigated) |
| the day a trade belongs to | the admitting decision's day; a missed opportunity its first pass's | the decision is the account's act and the day budget applies to the decisions made that day; certify assigns by entry day, which is the same day except for a slot wait across midnight |
| missing evidence | charged the reserve at the day's settlement deadline, the slot held to it; no GO while it held a slot through a refusal | the eighth review's correction: for an account a missing price can raise the score through later slots, so only the admissions it could change block GO |
| the scanner's gaps | no read while an "up" record doesn't cover the moment; the sale at the first read after; a bot that never came back leaves the trade unresolved | EDGE_TEST's coverage rule: the account admits nothing new while the bot can't trade and holds what it has |
| admissions only at recorded decisions | the first pass and any later pass (a slot wait) | the account can't read the chain in the past; an invented look would be the replay's population again |
| the buyback-done exit | never fires | the evidence has no buyback mode for unbought coins; stated on the eight-part table |
| `exits`, `policy`, `versions` | the bot's as of the freeze | in the hash: a change is another test |

## What remains before the clock can start

1. The cost audit (Ideas #341): set its `FREEZE` and `SALT`, run `--collect` daily for 14 days on the home PC, read it
   once. The scorer's `COSTS` come from its verdict (`--propose` reads cost_audit_verdict.json).
2. The home PC's update: the journal must hold the ledger's "decide" records with `rule` and `validated_at` (from
   Oct 21), decision paths version 4 (Nov 21, below) and `position_id` on bought decisions (Oct 26, for the paired
   table).
   The home PC has been down since Oct 20.
3. `--propose`, then the freeze commit: the six constants, `CONTRACT_HASH`, the commit's hash and the contract's hash on
   research/EXPOSURE_LOG.md's registered-tests row; the test number's note.
4. The alpha allocation: either the one-line certify change so the scorer's test can be recorded in certify_tests.json
   (not made here: certify.py is untouched and its fingerprint unchanged, c482bc9e), or the owner accepts the overlap
   caveat above.
5. A measured landing time and failure rate (the first live stage) replace the placeholders; until then every GO
   from the scorer is conditional on the frozen execution model, and the eight-part table says so.
6. The dry run on F (`--dry-run-csv research/shadow_oct16.csv`, exploratory data read Oct 16) exercises the account,
   the settlement, the score and the tables with the replay's results re-costed (F has no decision paths and no
   decision clocks: the anchor there is the replay's buy time). It refuses any row on or after Oct 17 and is never a
   verdict. On F: 642 rule buys the look could make, 432 admitted by two slots, 210 missed; the execution model itself
   has only been exercised on synthetic paths (tests/test_scorer.py).

Known limits, kept on purpose: the sale's reference price is the last trade at or before the landing second (a block
can hold a dump and the buys that lift it back: a coin flip the research takes the median of; here the last trade,
frozen); the entry window's trades are evidence for a graduation inside it (the collector reads every trade in the
window, pool trades included); the bot's own agent detector reads supply changes the evidence doesn't hold, so the
scorer uses the causal trade-pattern detector (boost._agent_buys_causal), as EDGE_TEST.md allows when the choice is
frozen; no attempt ids (a decision is keyed by its coin and its times, as the ledger is).

## The paths from the chain (version 4, Nov 21)

pump.fun's trade list refuses the home PC, so every version-3 path failed (`memebot doctor`, Nov 15: 807 kept, 0
complete). Version 4 reads them from the chain (memebot/data/chain_paths.py, `strategies.boost.chain_paths`, on with a
Helius RPC): the curve's TradeEvents (the price after each trade from its virtual reserves, pump.fun's priceSol), the
canonical pool's Buy/SellEvents (the price after each trade from its amounts and the pool's token reserve, which
constant product gives without the pool's virtual SOL), the agent's BoostBuyAndBurnEvents (the pool's SOL, virtual SOL
and tokens after each buy: exact, as research/quote_boost_study.py prices them), and the agent's whole run from its
boost vault. Each event's token reserve is checked against the pool's token vault in the transaction's balances; a
mismatch, a trade with no event, an unreadable event, a window whose pages didn't reach its start, or a pool or stop
window without the price standing at its start leaves the window not covered. The agent's boost_buy_and_burn emits two
events for its one buy, the pool's BuyEvent (the buyer the PDA ["boost_vault", pool]) and then its
BoostBuyAndBurnEvent (the same tokens): they are one trade, the agent's row, checked against the vault once (until
Nov 21 they were read as two buys, so every agent buy mismatched and no graduate's pool window was covered; on 4 pools
of Oct 5 the agent's buys were the only mismatches). Same record, same fields; `src` says
"chain"; the graduation time the chain finds stays in the record (the replay and the certification keep the book's
own). The failed v3 records are read again under v4's own tries, after the new coins.

What differs, and what the scorer does about it. A busy pool is mostly an MEV bot's trade-less probes, so the pool is
read only around the moments the exits act on: `graduation` is g+28 to g+44 (the hybrid's call at g+30 on the price
standing at g+29, its landing at g+32, one retry's at g+42), `sale` is g+292 to g+322 (the agent-timed sale from g+294,
the fixed one landing at g+308, one retry's); `entry` runs on the curve to the graduation (into the pool's first 15 s
for a decision that close to it). With today's exits nothing decides between those windows (no stop, no trailing, no
take-profit). The scorer (memebot/strategy/scorer.py) takes a price only from the evidence of the window that holds the
moment (its opening price or a trade in it, never an earlier window's across a gap), fails a buy landing after the
graduation without needing a price then, and leaves a trade unresolved (charged the reserve) when the bot was up at a
moment its exit acts on with no evidence there (the hybrid's call not yet made by g+44, a sale retry due after the
window, the fixed sale or the 360 s exit outside it): never priced at a later read. Where it still differs from the
full v3 windows:

- the read cadence restarts at each window's start, so the read that sees the agent's buy can fall on the other second
  of the 2 s rhythm; the outside review of v4 estimates that in ~3% of held trades this moves the agent-timed sale by
  a whole agent cycle (~12 s, the next buy);
- a second failed sale attempt, or the scanner down through a window, leaves the trade unresolved where the full
  windows would have priced it;
- the agent detector (`agent_buys_causal`, the same rule) now reads the agent's own buys from its vault, not every
  wallet's trades in the window: a second wallet trading in the agent's rhythm is no longer seen (on pump.fun's list it
  could have been flagged too).

An exit setting that acts on prices between those moments (a stop, `dead_coin_pct`) would need the full windows again:
a new version.

Costs: ~80-110 Helius credits a graduate, ~20-30 a coin that never graduated (10 a call of 100 transactions), about
4,000-4,500 a day at ~50 rule passes a day. Pacing (data/chain_paths.py): a day's allowance of 5,000 at most, less when
the month's course with this recorder spending its allowance every day left would pass 90% of the budget; spread
through the day with no hour over twice its share; nothing while the meter is `tight`. A refused read (rate limit,
server error, a method the plan lacks) pauses the reads without spending a try. The blockTime filter goes straight to
a window, so the source reaches any date; the bot re-reads only the coins it still holds (30 days), after the new ones.
