# The day after graduation: what is registered on the `graduates` table (Oct 26, Ideas #346)

Written before any day of its window and before the update that fills the table has run on the home PC. The test is
`research/graduates_test.py` (read once, `research/registry.py`); its docstring repeats every choice below. Nothing
here may be re-tuned after the data is seen; anything added later is marked as added.

**One hypothesis is registered (H1, park the give-ups).** The other questions were looked at and are not worth a
test (section 3); the test prints them on the new data as reported-only lines.

## 1. What the exploratory data says (research/day_after_study.py, Oct 2-16)

Data: coins that graduated Oct 2 00:00 - Oct 17 00:00 UTC only. The shadow book F (`research/shadow_oct16.csv`),
GeckoTerminal 1-minute candles of each coin's canonical PumpSwap pool for 24 h after graduation, summarised with the
bot's own `followup.summarize` (so every number below is a `graduates` field), and Solana's public RPC. Groups:
**R** the rule's bought graduates (255 downloaded of 987), **T** the other graduated triggers (261 of 1,187), **A** a
random sample of every migration (272 SOL-quoted coins from 697 sampled transactions of pump.fun's main migration
wallet, which signed 10,873 migrations in the 15 days, ~725 a day), split into **A1** not Mayhem (140) and **A2**
Mayhem (132, by the curve's flag). 95% intervals resample UTC days (both groups' coins of a drawn day together).

- **Half of all graduations are Mayhem coins that dump at once** (A2: median 0.000x the graduation price at 5 min;
  91% never trade after 23 h). Most graduations never come near the bot's scanner (78% of A was never a trigger).
- **The day after, for coins that got the buyback** (medians, x the graduation price, R / A1): 5 min 0.91 / 0.78,
  30 min 0.090 / 0.107, 1 h 0.068 / 0.080, 6 h 0.063 / 0.066, 24 h 0.057 / 0.061. Dead (no trade after the minute):
  by 6 h 8.6% / 8.6%, by 23 h 59% / 54%; all graduations (A) 16.5% and 72%.
- **The rule's graduates against the other buyback graduates:** the same typical path (R - A1 median x6h -0.003
  [-0.014, +0.002]), but more of them stay at the graduation price: at 1x+ at 6 h 7.1% vs 2.1% (+4.9 points [+1.1,
  +8.4]), at 24 h 4.3% vs 0.7% (+3.6 [+1.8, +5.4]). Too few to make holding pay (#308 measured that: -50 to -100
  points a trade).
- **No second entry after the buyback.** 180 entry/filter/hold cells on A, on A's coins that held the buyback (x5m 0.3+) and on R (buy at
  30 min, 1 h, 2 h or 6 h; all, still trading, at 1x+, under 0.3x; hold 1 h, 6 h or to 24 h; 3.5% a round trip): 3
  positive means (the best the same R cell twice, n 28, +9.4% [-5.5%, +24.2%], median -7.5%), 0 positive medians. On
  all 527 downloaded graduates that held the buyback (36 cells): 0 positive means; "still at 1x+ and trading at 1 h,
  sold an hour later" -11.6% [-24.0%, -0.2%], median -27.2%. Same answer as #243 on Oct 4-5.
- **The coins the bot gave up on graduate later, and those are worth a lot.** Of the rule's 192 give-ups (bought,
  sold on the curve by the 2 h time stop or the book's 6 h), 15 graduated before the cut, 13 of the 190 whose next
  24 h ended before it within 24 h of the buy (**6.8% [4.0%, 11.4%]**; 2.0-16.9 h after the buy, 6 of them within 6 h).
  They got the buyback: x5m 0.46-4.11 (median 1.14, above R's 0.92), so selling them 5 min after graduation would have
  returned 1.42 stakes on average (median 1.28) against 0.53 at the shadow book's give-up sale.
- **Where they come from:** the curve at the 2 h time stop (read on-chain, 184 of 190 give-ups) is at its floor
  (under 0.08x) for 126 give-ups: none graduated within 24 h and their price 24 h after the buy equals the 2 h one
  (median ratio 1.00). Above the floor: 0.08-0.2x 1 of 27 graduated; 0.2-0.5x 6 of 19 (32%); 0.5x+ 6 of 12 (50%).
  The others above the floor lost part of their 2 h price by 24 h (median 0.31-0.81 of it).
- **Keeping every give-up 24 h instead of the 2 h sale** (sold 5 min after a late graduation, else on the curve at
  24 h): **+0.045 stakes a give-up [+0.003, +0.093]** (days; coins [-0.004, +0.107]), about **+0.7 points a rule
  buy** (16% of the rule's buys are give-ups). Keeping only the give-ups above the floor gives the same (+0.043): the
  floor coins neither gain nor lose. With every kept non-graduate put at the curve's floor (the bound the journal
  alone gives) +0.016 [-0.037, +0.080].
- Also measured: 37 of the 1,114 triggers the rule never bought (never at 85% while watched) graduated later (3.3%
  [2.4%, 4.5%]); the bot never holds them, so nothing follows.

Questions and variants looked at: 5 questions (the path, dead shares, the rule's coins against the rest, a second
entry, the give-ups); 8 groups described, 20 R-vs-A/A1 comparisons, 216 second-entry cells, 2 late-graduation rates,
4 price bands and 8 keep-vs-sell lines (4 policies x the curve and floor values), 27 power settings. Only the
give-ups' late graduations survived as a pattern with a mechanism; about 5% of the 216 cells would look good by chance
alone, and none did.

## 2. H1: park the give-ups

**Why it could pay (the mechanism).** The bot buys at 85-97% of the graduation price and gives up 2 h later if the
coin hasn't graduated, selling on the curve. A bonding curve can't fall below its start price (0.068x the graduation
price: every token sold back), and two thirds of the give-ups are already there at 2 h, so keeping those costs
nothing. A give-up that completes its curve later graduates like any other coin, and every graduate gets pump.fun's
buyback, so it can be sold near 1x the graduation price (F's 13: 1.42 stakes against 0.53 at the time stop). The
late graduates come from the give-ups still well above the floor at 2 h, which can also slide further if they don't
graduate; the test weighs both. The time stop exists to free the bot's slot (config: "a coin still on the curve
after 2 hours isn't going to graduate soon; free the slot"; two slots): a parked coin frees it as the sale does. Earlier
studies never tested this: #306 sold never-graduates *earlier*; #308/#313 were about holding *graduates*.

**The policy measured.** At the time stop, sell nothing and free the slot; if the coin graduates within 24 h of the
buy, sell it 5 min after graduation (x5m, in the buyback); otherwise sell it on the curve 24 h after the buy.

**Definition, on the journal (exactly what `graduates_test.py` computes):**
- *Window:* rule buys from **2026-10-28 00:00 UTC** (the first UTC midnight after this registration; committed later
  than Oct 27, START moves to the first UTC midnight after the commit, a change made in that commit), and not before
  the `graduates` table's first row (the update that adds the table). A buy is read once the journal's newest
  graduation is 2 days + 2 h after it (any late graduate's follow-up is then due), and only if the scanner's `up`
  records cover at least 90% of its next 24 h (else a missed graduation would read as none; left out and counted).
- *Give-up:* a shadow trade with `bot_would_buy(t, strict=True)`, closed, sold on the curve (`graduated_at` None or
  after its `exit_ts`).
- *Late graduate:* a `graduates` row with the same `mint` and `ts` after the buy (`entry_ts`) and at most 24 h after.
- *Values, in stakes, at the audited costs* (`SideCosts.realistic` re-netted from the book's, as `slot_test.py`):
  sell = 1 + the book's result under the bot's exits (`ShadowBook.result`) / 100; keep = `after24.x5m` x
  `GRAD_PRICE_SOL` / entry price, bought on the curve and sold on PumpSwap, for a late graduate; for any other
  give-up the curve's price 24 h after the buy, read on-chain (the last successful curve transaction before then,
  price from the curve's token balance), sold on the curve. Valued at the floor (0.068x, never above the truth): a
  late graduate whose follow-up was given up, a curve that can't be read, a curve that had sold out by 24 h without a
  row in the table.
- *The statistic:* **G = mean(keep - sell) over the give-ups**, stakes a give-up; 95% interval resampling the buys'
  UTC days (5,000 draws, seed 346).
- *Sample size:* **N = 400 give-ups** (about 32 days at F's 12.7 a day, ~42 at 9.5 if the night skip or slots thin the
  rule's buys). INSUFFICIENT under 400, or when over 10% of the late graduates have no follow-up, or over 10% of the
  kept non-graduates have no curve price.

**Decision rule and what each verdict changes:**

| verdict | when | what changes |
|---|---|---|
| PARK | G's interval above 0 | Build the parked give-up as a shadow line (no trading): the time stop frees the slot without selling, the coin is sold into the buyback if it graduates within 24 h, else on the curve at 24 h. Paper only after that line's own check; live after paper. |
| SELL | G at or below 0 | The 2 h time-stop sale stays; parking is dropped. |
| INCONCLUSIVE | G above 0, interval reaching 0 | The time stop stays; nothing is built. |
| INSUFFICIENT | see above | Run it again later. |

The first run that isn't INSUFFICIENT is the verdict (`graduates_test_verdict.json` next to the journal); later
runs print it first and their own numbers only as "after the verdict".

**Power** (the registered test on the 184 priced exploratory give-ups resampled, 300-400 simulations a cell, two
runs; days of 12.7 give-ups, or 9.5):

| true effect | N 300 | N 400 (registered) | N 500 |
|---|---|---|---|
| as measured (+0.045 a give-up) | PARK 64-70% | **PARK 82-84%**, SELL 0% | PARK 86-92% |
| 3/4 of the late graduations | PARK 32-33%, SELL 6% | PARK 48-49%, SELL 4% | PARK 56-59% |
| half of them | PARK 5-7%, SELL 29-32% | PARK 8-10%, INCONCLUSIVE 65-67%, SELL 24-25% | PARK 10-12% |

(Half the late graduations is swapped in by replacing each drawn late graduate with a drawn non-graduate half the
time; the non-graduates above the floor lose part of their price by 24 h, so the mean can fall below 0.) The estimate
rests on 13 late graduates, so its own interval is wide (+0.003 to +0.093): PARK is likely only if the exploratory
effect is about right. A real effect at half its size would most often read INCONCLUSIVE, which builds nothing.

**Caveats.** x5m stands in for the bot's real exit of a late graduate (the hybrid sells at g+30 under 1.1x, else at
the agent's buy near g+300); for these coins x5m is close to the g+300 sale. The curve reads at test time need a
working RPC (config's `api.rpc_url` or `--rpc`; the address is never printed). The policy assumes a parked coin holds
no slot; holding the slot for 22 more hours would cost buys (two slots) and is not what this tests. The test reads
24 h only; give-ups graduating later (26 h and 77 h in F) count as non-graduates. Not measured either (added Oct 26 before
the commit, it changes nothing in the test): a parked coin keeps its stake tied up for up to 22 more hours, about 13
at once at F's rate (~0.65 SOL at 0.05 SOL stakes), which the account's exposure limits would have to allow.

## 3. Looked at, not registered

- **A second entry after the buyback:** no cell positive on the pooled data (216 cells, 0 positive medians); #243
  found the same on Oct 4-5. A registered test of the best cell would only confirm noise.
- **The rule's graduates against the market's:** a description, no decision follows (holding them loses, #308).
  `graduates_test.py` prints it on the window's graduations: at 1x+ at 1 h / 6 h / 24 h and no trade after 6 h / 23 h
  for every graduation, the instant dumps, the rule's graduates and the other graduates that held the buyback.
- **How many graduates are dead by 6 h and 24 h:** the same reported-only lines answer it on the new data.
- **Triggers never bought that graduate later** (3.3%): the bot never holds them.

## 4. Blinding

Only coins that graduated before 2026-10-17 00:00 UTC were priced. The migration list was paged backwards from a
migration of Oct 16 22:19 UTC, so no later migration was listed. Later graduations of never-graduates were looked
for only among transactions before the cut; the newest-first signature lists of those curves did return later block
times (no prices), which were discarded unprinted. 4 bought give-ups and 9 other never-graduates have completed curves
without a migration found before the cut: they were treated as not graduated by the cut and none of their prices
were read (the give-ups' price analysis covers 184 of 190).
No price of a coin that graduated on or after Oct 17 was fetched or printed.
