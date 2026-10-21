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
   events hold the curve on-chain at each look and 7 s later, for every coin the look passed (bought or not).
3. The reference portfolio over the ledger, and a read-once script with its record (research/registry.py). Not built.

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
