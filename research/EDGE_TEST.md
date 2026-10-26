# The forward edge test: PROPOSED (Oct 20), its clock has NOT started

The fifth outside review (GPT, read-only, Part B against dbdab92) proposed one forward test of the only question that
matters for real money: does the bot's own rule, as it would really trade, make money after costs on coins nobody
has looked at yet? This page writes the proposal down, says what already exists, what is missing, and how likely it
is to answer in time. Nothing here changes a trade.

## What exists already

The certification (memebot/strategy/certify.py) is a forward test of this kind: whole UTC days, a mixture of bets
that a lucky look can't fool, its own share of a 5% error budget for every test the bot ever runs, 90 days a test,
GO at 40 / 120 / 240 for tests 1 / 2 / 3 with 14+ days, 1,000+ buys, the last 14 days' mean a buy above 0 and the
last 28 days' mean a buy at least half
the test's (with 20 of them active; it was "the last 14 days positive" until Oct 26, Ideas #353). It differs from
the proposal in two ways:

- **Who it counts.** Every buy of the 1-minute replay (the shadow book). B.1 (research/entry_bias_study.py) showed
  that population is not the bot's: on our own Oct 2-16 data 498 of its 1,178 buys were coins the bot's look can't
  make (fast graduates, and 113 brief spikes at -63% each), and the replay never bought 96 of the bot's own 407.
- **How it prices them.** The replay's entry is a minute's open; the bot's is its own decision plus its fill delay.

## The proposal, to freeze before its clock starts

| | |
|---|---|
| Population | Every coin whose look passed in the **opportunity ledger** ("opp" events, recorded from this pull): the coins the bot's own rule could buy, whatever the gate, the slots or paper then did. Mayhem coins out; the night skip as frozen at the start. |
| Entry | The ledger's decision time plus the bot's measured fill delay, at the 1-second price then. |
| Exit | The bot's: the 30 s hybrid and the agent-timed sale on 1-second prices (HYBRID_1S_VERSION 3), the 2 h time stop. |
| Costs | The larger of the book's and the cost audit's, per component (Ideas #341), fixed before the clock starts. Amended Oct 22 (eighth review): the audited costs used to be reported beside a book-cost primary, which wouldn't answer the question if the audit found the book too kind. |
| Admission | A frozen **reference portfolio**: the bot's slot count, the certification's 8-stake daily loss budget, a constant stake. A coin that finds every slot taken is not bought, as live. |
| Coverage | Every calendar day counts, a day without buys at 0; no day is dropped after the fact (an outage can coincide with the market's worst hours). While the scanner is down the reference account admits nothing new and holds what it has at its frozen worst case. The ledger's "up" records measure the gaps; a registered coverage limit, if passed, means no GO, not a shorter test. (Amended Oct 21, seventh review, finding 13: this row used to leave out days with under half uptime, which contradicted the COVERAGE section below. The section's rule stands.) |
| Score | certify's mixture on whole days, under the next test number from certify_tests.json (it spends its own share of the 5%), 90 days. Read any time (Ville's inequality allows it); it decides at GO or at day 90. |
| Beside it, never deciding | Paper against the reference portfolio, coin by coin (the report's four-way "every trigger both ways" line already does most of this); a decay watch (the last 14 days and the last 28 against the whole test). |

## Will it answer?

research/go_timing_study.py simulated the certification on F's own days (Oct 2-14, already read), before any forward
data: at F's +2.3% a buy at book costs, GO within 90 days 8% / 4% / 2% of the time (tests 1 / 2 / 3), and about never
without F's single best coin. At +4% a buy 39-60%, at +6% 84-94% (median day 40-53), at +8% always (median day 26-35).
A day's result swings by ~8 stakes against a mean of ~1: most of the swing is the many -30 to -80% losers, and the
edge itself is the tail (capping winners in the score keeps it valid but leaves nothing to find). So a forward test
of today's rule, this one or the certification, can only confirm an edge of +4 points a buy or more in 90 days. A
thinner one is hard to tell from zero in that time: a plain t-test on F's spread needs ~7,000 buys for +2% a buy. That
is a power calculation under F's distribution, not a proof that no test could (sixth outside review, finding 10).

## What has to be built before the clock starts

1. The opportunity ledger: **built Oct 20** (memebot/engine.py `_opp`; the report's "opportunity ledger" line). It
   needs the pull and a restart; it starts filling then.
2. A scorer anchored at the bot's decision: each ledger coin entered at its decision time plus the fill delay on the
   1-second prices, sold by the bot's exits. Not built. Its inputs are recorded from Oct 21: the ledger's "price"
   events hold the curve on-chain at each look and 7 s later, for every coin the look passed (bought or not); and
   (sixth review) each coin the rule passed, bought or not, gets a decision path once its longest hold is over
   (ShadowBook.decision_paths_once, the journal's `decision_paths`, kept forever): its own trades' prices from a
   minute before the decision to 15 minutes after, around the graduation to g+420 s and/or around the 2 h stop (both
   when the graduation is within 3 minutes of it), each window's opening price, and the buyback agent's buys. Since
   the seventh review (version 2): it is chosen from the rule's passes as they happened (`rule_passes`, never
   overwritten) and anchored at the first pass's validated time. The agent's buys are also found from what was known
   at each buy. The raw trades around each exit moment (slot, place in the slot, transaction, amounts, both prices)
   go in `decision_raw`, pruned after raw_retain_days. A window whose pages didn't reach its start is tried again,
   then kept marked incomplete. "Covered" means the pages reached the start, not that pump.fun kept every trade. Its
   specification is below.
3. The reference portfolio over the ledger, and a read-once script with its record (research/registry.py). BUILT
   Oct 26 (round 4) with the scorer of item 2: research/scorer.py, memebot/strategy/scorer.py, the design and the
   freeze list in research/SCORER_OCT26.md. Not frozen: its constants stay None until the cost audit is read.

## The sixth review (Oct 21): what to record, and the scorer to build

The opportunity record, after the sixth review's Part A (research/REVIEW_OCT15.md):
- the rule's own checks run before the account's, and each coin records whether they ran (`rule_check`);
- the decision's own time (`decided_at`, the ledger's `decided_at` / `scan_at`);
- every watch has an end, through restarts;
- the scanner's coverage counts only the time scans worked (`ok_s`);
- the decision paths above.

Not recorded: failed attempts' costs and account-level state over midnight. They come with the reference account.

After the seventh review (Oct 21, research/REVIEW_OCT15.md):
- each decision keeps four clocks: the scan that saw it (`scan_at`), the fresh on-chain read done (`validated_at`),
  the order sent (`submitted_at`) and its outcome (`outcome_at`). The ledger's decide event carries all four. The
  trade's `rule_passes` lists every validated time the rule passed;
- `rule_check` is "pass" only when the mint check answered and the small-buy check had its climb. Paper still buys
  a coin whose mint couldn't be read, but that coin doesn't count;
- a restart restores a watch's next look time exactly (an overdue look runs at the first scan, as the running loop
  does). A slot wait has no look. Each watch end is written once: the ledger is read first, and a failed write leaves
  the watch open for the next restart. Only watches since the ledger began are touched;
- a watch whose coin was seen at 85% but never in range at a look ends "no look in range before the wait ran out",
  not "never reached 85%";
- the certification fails closed: a history it can't trust shows STOPPED in place of GO. GO needs the last 14 days
  all settled. A test's due days are written before it is renewed. An archived test keeps its whole verdict, its
  first GO day and whether it is complete; an early stop is marked invalid.

Still not recorded: attempt ids (a decision is keyed by its coin and its times) and the fill's landing slot in paper.

THE SCORER, adopted as its specification (GPT's twelve steps):
1. Freeze the contract before the first eligible midnight: the entry rule, the clock, costs, the latency model, the
   reference account's rules, the missing-data rule, the scoring version.
2. Opportunities come from the ledger, not the replay; every observed candidate, with its id.
3. Decisions read only what was known by then (a candle's close after the candle).
4. The full rule judged apart from the account's gates; a check that couldn't run stays unresolved.
5. The decision's own time (validation done), with the earlier observations beside it.
6. One continuous reference account in time order: slots, balance, exposure, the slot wait, loss limits; positions
   and reserved capital carried across midnight.
7. Entry execution at the modelled landing (a latency distribution frozen from measurement, fixed seed), priced on
   the state then; failures and paid retries modelled.
8. The bot's own exit machine: g+30 on what was known then, else the agent's buy in the window and the sale's delay;
   the 2 h stop from the entry.
9. Each result with its token amounts, fees, cash flows and exit time, so capital is released when it really is.
10. Missing data conservatively: an admitted position is never dropped; a frozen worst-case rule; no GO when
    unresolved eligibility or coverage passes its registered limit.
11. Paired diagnostics: paper against the reference account on the same opportunities and costs, the population,
    execution and pricing differences reported apart.
12. Settle and archive as the certification now does: admissions stop at day 90, the last days settle, the verdict is
    archived before the next test (certify.ensure_test, Part A finding 7).

The paired diagnostic it replaces the report's "every trigger both ways" line with, keyed by opportunity. Each kind of
mismatch, and what it points to:

| Mismatch | Points to |
|---|---|
| replay buys, rule refuses | the entry population |
| rule passes, replay doesn't buy | a missing opportunity |
| the account admits, paper doesn't | gates, slots, balance, execution |
| paper buys, the account refuses | an implementation disagreement |
| both buy at different prices | the clock, freshness, delay, impact or fees |
| entries match, exits differ | the hybrid, the agent's timing, graduation detection |
| gross matches, net differs | the costs |

GPT's proposed alarms: no unexplained rule or admission disagreement; unmatched eligible records over 1%
investigated; a paired mean gap over 2 points after 100 matched outcomes inspected. These are engineering checks, not
tests.

COVERAGE (GPT's point 4): the certification already keeps every calendar day, a day without buys at 0, and never drops
a poorly covered day after the fact (an outage can coincide with the market's worst hours). The reference account
should do the same: no new admissions while the bot can't trade, conservative accounting for what it already holds.

THE FORECAST (GPT, 1a): an explicit sceptical model on F's two weeks (+12.6% and +4.8%, weighted 1:3, prior N(0, 5^2),
sampling sd 6, regime sd 3) gives about +2.8 points a buy forward, about 29% that it is at or below 0, 90% model range
-5.3 to +10.8. research/edge_forecast_study.py (Ideas #337) gave +2.5 to +6.7 and about 9 in 10 above 0 under its
priors. Plan on about +3% a buy; whatever the next untouched blocks show replaces both.

## The seventh review (Oct 21): the order, the smallest scorer, missing prices, the freeze list

THE ORDER (finding 12). The scorer can be written as software first. But its execution model has to be settled and
versioned before any forward result can pick it: costs, fill delay, failures, retries. Ideas #341's cost audit is
designed and frozen now, and the scoring contract is timestamped before its confirmation window starts. The audit
samples landed swaps only, so it can't measure this bot's own decision-to-landing latency or how often its attempts
fail (an unlanded attempt leaves no swap to sample, and another wallet's submission time isn't visible). Those come
from the bot's own live attempts, the controlled live stage. Until a measured latency distribution exists, a GO from
the scorer is conditional on the frozen execution model. It can't claim that model has been validated for this bot's
live execution. Solana charges fees on failed transactions too, and pump.fun's fee depends on market cap, so the
model carries both, not price impact alone.

THE SMALLEST TRUSTWORTHY SCORER (finding 13): one deterministic event replay with one continuous reference account.

| Component | Minimum design | The check that settles it |
|---|---|---|
| Opportunity identity | Immutable opportunity and attempt ids; every rule result and reason | Every paper buy and every rule pass reconciles to one opportunity |
| Causal clock | Observation, validation, submission and landing times apart | Changing later events never changes an earlier decision (a perturbation fixture) |
| Admission | A fixed stake, slots, balance, exposure, slot waits and loss reserves across midnight | Cash and tokens reconcile after every event |
| Execution | Finite-size fills, the fees then, latency and failure, fixed beforehand | Matches decoded transaction examples |
| Exit machine | The real hybrid observation and deadline, causal agent detection, the fallback and retries | Makes the engine's decisions on the same event fixtures |
| Missing evidence | Admitted positions kept, a frozen worst-case rule | Removing a price never improves the score or frees capital |
| Settlement | Immutable complete day records, explicit incomplete-test states | Restart and rollover fixtures keep every obligation |
| Diagnostics | Paper against the reference account by opportunity | No unexplained admission mismatch before a GO |

A PAPER BUY WITHOUT A REPLAY PRICE STAYS AN OBLIGATION (finding 14). First, did the frozen reference account admit
that opportunity?
- Admitted: price its entry and exit from the approved evidence, in order. Still unpriceable at the fixed settlement
  deadline: charge the reserved worst case, including the bounded fee allowance.
- Refused: keep the paper buy as an admission mismatch. Don't force it into the reference portfolio.
- Can't tell whether it was eligible or admitted: keep it unresolved and apply the registered no-GO rule.
The fixture: removing price evidence never raises the score or silently frees capital. (Superseded Oct 22 by the
eighth review's correction below: for an account it can, through later slots; missing evidence that could change an
admission blocks GO.) One mismatch is already
fixed: paper used to keep its pre-latency price when the curve completed before the fill. It now refuses the buy,
as the research replay does (graduated before the fill).

WHAT THE SCORE PROVES. The mixture is a valid test only under its stated null (each day's result has a conditional
mean of at most 0) and valid loss bounds. Ville's inequality makes reading it at any time safe. It says nothing about
future profit, and it can't repair a biased choice of inputs. Its `max(0, 1 + 2^-k S)` never stands in for the
bound: the biggest bet is 1/16 of the score per stake (BET_KS from 4), and the day's 8-stake budget (STAKE_CAP)
keeps a day at -8 or better while each buy stays within its reserve. So a day's factor stays at 0.5 or more, and the
floor is never reached. A buy that lost more than its reserve counts as a broken bound and blocks GO.

FREEZE BEFORE ANY FURTHER FORWARD OUTCOME IS READ (finding 15): the exact code and config fingerprint; the candidate
population and opportunity identity; every clock convention; the reference account's balance, stake, slots and
midnight rules; fees, latency, failures and retries; agent identification and the fallback exits; the missing-data
deadlines and loss reserves; the coverage and no-GO limits; how a buy is assigned to a day and settled; alpha's
allocation and rollover; which analyses are diagnostics and which decide; the cost audit's sampling and stopping
rules (Ideas #341); and the exposure and amendment log (research/EXPOSURE_LOG.md).

THE THREE FIRST CHANGES, and where they stand:
1. The opportunity record and clock: done except attempt ids (above), with tests for restarts, ends written once and
   the clocks' order (tests/test_review_oct21b.py, tests/test_review_oct21c.py). A future-data perturbation fixture
   comes with the scorer.
2. A certification that fails closed: done. It covers corrupt history, a stale backup beside old journals, a damaged
   old journal, an incomplete recent window, settling before renewal, an early stop archived as invalid, and the
   engine never writing an old test's days under new settings.
3. The reference-account scorer against complete evidence: built Oct 26 (research/SCORER_OCT26.md), not frozen. Its
   cost contract (#341) is frozen first.

## The eighth review (Oct 22): the contract, tightened

THE ORDER, as the review set it: (1) freeze the cost audit's sampling protocol (Ideas #341, rewritten); (2) run it
and read it once; (3) settle and freeze the scorer's primary execution model from it; (4) check the scorer on
fixtures from data already seen; (5) start its clock at a new eligible midnight. The software can be written
alongside. A model changed after seeing forward results needs a new test.

THE EXIT MACHINE is more than "g+30, then the agent's buy". The scorer reproduces, through the engine's own decision
code or as frozen rules, each of (memebot/portfolio/exits.py, the engine's sale loop): the g+30 hybrid call, and its
late case (first judged more than HYBRID_LATE_S after g+30: held to the normal sale, not judged); a hybrid sale once
decided stays decided and is retried; a failed BOOST sale is tried again every 10 s while its window is open, the
slippage limit x1.6 for each slippage failure, up to its cap; the agent-timed sale's window (boost_agent_from_s to
boost_agent_deadline_s) and its fallback; the buyback-done exit (sell_when_boost_done); the g+360 fallback
(exit_after_graduation_s); the 2 h time stop and max_hold_hours. Every exit setting is now in the certification's
fingerprint too.

MISSING EVIDENCE, corrected. "Removing a price never raises the score" isn't true for an account: with one slot, a
position held unpriced to its deadline can keep out later trades that would have lost, so charging its own worst
case can still beat the fully observed run. The rule instead:
- missing evidence that could change eligibility, admission, an exit's timing or a later slot means no GO until it
  is resolved;
- an admitted obligation that is otherwise unambiguous is kept and charged the frozen loss and fee reserve.
The fixture: missing data that changes later admissions must block GO.

FREEZE CONCRETE VALUES, not subjects: the full code and config hash (the certification's 8-character fingerprint
checks settings, it isn't a freeze), the account's balance and stake, the order admissions are made in, every
enabled exit, the latency and failure model and its seed, retry and fee bounds, what evidence is kept and for how
long, the missing-data decisions, the coverage limits, the settlement deadlines, test-number allocation and the
exposure history (research/EXPOSURE_LOG.md). The check: two people implementing it from the same events produce the
same account ledger without making a policy choice.

THE SCORE'S FLOOR: the argument (bets at most 1/16 a stake, days at -8 stakes or better, so every factor stays at
0.5 or more) holds while the bound holds. `score()` itself applies the floor to whatever it gets, so a corrupt day
could hide behind it: the GO check now counts any day under the budget as a broken bound, which blocks GO, and a
ledger with a gap, a repeat or days out of order stops it.

WHAT THE CERTIFICATION ISN'T (ninth review): it scores the replay's buys the bot's look could make, priced by the
replay, and leaves out the coins the replay never bought (no_entry). More days of it can't show the intended
account's return; that needs the reference account above. Its GO stands only on the ledger as written (days past
their write time that only the report computed hold it back, since Oct 22), and on a test whose identity matches the
lifetime record. The scorer should call the engine's own exit decision (decide_exit, its precedence of emergency,
dead-coin and other enabled exits included), not re-implement this page's paragraph.

THE COLLECTOR, after the eighth review: windows run from the first pass to the last pass or the actual entry, so a
buy after a slot wait is inside them; a window counts as covered only on a real answer with every trade read; a
coin whose fetch keeps failing gets an explicit incomplete record. Still not kept: reserves, the fee configuration,
failed attempts, the landing slot, and the observations the engine's own agent detector uses (supply and pool-token
changes at its observation time). The causal trade-pattern detector is a different detector, so the scorer either
keeps those observations or freezes which detector it uses.

MEASURING EXECUTION before money, cheapest first:

| Step | What it can show | What it can't |
|---|---|---|
| Instrumented paper, transaction building, simulation, the fork rehearsal | local delays, quote and build failures, compute, accounting, recovery | landing delay on mainnet, the real failure rate |
| A few tiny mainnet memo or self-transfer probes, if approved | this machine's and this provider's landing and confirmation times, with fees but no position | contention on the swap accounts, price moves, route failures |
| The bounded live stage (STATUS.md section 3) | our own attempts, landed and failed, their fees, delays and drag | how far a small sample generalizes |

A simulated transaction isn't sent, and a sendTransaction answer isn't a landing; devnet tokens aren't real. No
step without spending shows the full mainnet failure rate. Before any pilot every attempt is recorded, landed or not:
the validation, build, send, acknowledgement, first sight and confirmation times; the signature, landing slot,
route, fees, retries and final state; an unknown outcome kept apart from a confirmed failure; failure rates over
attempts, not round trips.

## My call

Oct 21, after running the same simulation on only the coins the bot's own look could buy (research/go_timing_study.py,
last section): on F those made +8.1% a buy at book costs against +2.3% for everything the replay counts, and the
certification would say GO within 90 days 70-86% of the time instead of 2-8% (36-60% without the single best coin).
So the population is most of the answer, and this test matters now, not later. (Oct 21, research/edge_forecast_study.py: there are fewer of these coins a day, so on them +6% a buy gives GO in 90 days only ~30% and +8% ~70-75%; averaged over a sceptical belief about the edge, a GO in the first 90 days is about 1 in 4.) A first step needs no new scorer
(BUILT Oct 21, certify.eligible with boost.bot_would_buy, by explicit decision classes since the fifth review's Part A):
the certification counting only the replay's buys whose recorded decision says the bot's look could make them (the
report's B.1 split), priced as today. It leaves out the paper bot's buys the replay never made (on F 91, 90%
graduated) until the decision-anchored scorer (2) exists. It changes the certification's fingerprint, so it is best
done in the same update as the pending one (one new test number, not two). The night, P, T, M and E tests keep the
population they were registered with.

One caution for every update: a change to the settings that change what a trade makes starts the certification's
next test number, which needs a higher score (40, then 120, then 240). At a real edge each step costs a few days;
batch such changes into one update when you can.
