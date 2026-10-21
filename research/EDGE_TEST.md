# The forward edge test: PROPOSED (Oct 20), its clock has NOT started

The fifth outside review (GPT, read-only, Part B against dbdab92) proposed one forward test of the only question that
matters for real money: does the bot's own rule, as it would really trade, make money after costs on coins nobody
has looked at yet? This page writes the proposal down, says what already exists, what is missing, and how likely it
is to answer in time. Nothing here changes a trade.

## What exists already

The certification (memebot/strategy/certify.py) is a forward test of this kind: whole UTC days, a mixture of bets
that a lucky look can't fool, its own share of a 5% error budget for every test the bot ever runs, 90 days a test,
GO at 40 / 120 / 240 for tests 1 / 2 / 3 with 14+ days, 1,000+ buys and the last 14 days positive. It differs from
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
| Costs | The book's (primary, as the certification); the audited ones reported beside them. |
| Admission | A frozen **reference portfolio**: the bot's slot count, the certification's 8-stake daily loss budget, a constant stake. A coin that finds every slot taken is not bought, as live. |
| Coverage | The ledger's hourly "up" records say when the scanner was down. A day the scanner was up under half of is left out, decided by uptime alone before any result is read. |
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
   minute before the decision to 15 minutes after, around the graduation to g+310 s (or around the 2 h stop), and
   the buyback agent's buys. Its specification is below.
3. The reference portfolio over the ledger, and a read-once script with its record (research/registry.py). Not built.

## The sixth review (Oct 21): what to record, and the scorer to build

The opportunity record, after the sixth review's Part A (research/REVIEW_OCT15.md):
- the rule's own checks run before the account's, and each coin records whether they ran (`rule_check`);
- the decision's own time (`decided_at`, the ledger's `decided_at` / `scan_at`);
- every watch has an end, through restarts;
- the scanner's coverage counts only the time scans worked (`ok_s`);
- the decision paths above.

Not recorded: local quote-receipt and submission times apart from the decision's, failed attempts' costs, and
account-level state over midnight. They come with the reference account.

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
