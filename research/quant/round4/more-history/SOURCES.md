# More history from before Aug 9: what exists, what's free, what's real (round 4, Nov 26 2026)

## The answer

1. **No free older data adds BOOST weeks.** BOOST started on Jul 21 and our data starts on Aug 9, so at most 19
   days are missing. No free source has them ready to use.
2. **One free older set is real, but short.** Slinky21's "Memecoin Corpus" (Jun 5 - Jul 14, free, no account)
   matches the chain trade for trade. But only Jul 4 - 14 is whole (about 10 days), and all of it is before BOOST.
   It also misses each coin's first seconds and has no pool trades.
3. **How sure: high.** I checked 30 of its coins against the chain itself: 98% of their trades are there, and 150 of
   150 checked trades are exact. I also measured every day for holes. I searched Hugging Face, Zenodo, figshare,
   Kaggle, GitHub and the papers. Everything else is paid, too old or too thin.
4. **The 19 BOOST days, two ways.** pumpdata.fun sells them for about $70 if ordered by Dec 1 (about $175 after).
   The free chain archive (Old Faithful) also has them, but as about 8 TB to stream with new code: days of laptop
   time.
5. **Nothing for you to do now.** There's one question at the end: skip, use the free 10 days as a pre-BOOST stress
   test (no steps for you), or buy the 19 days (PC steps).

## The sources

Spans are what each source holds **before Aug 9 2026**. "Verified" means checked against the chain or our old pack.

| Source | Span before Aug 9 | Fields | Licence | Cost | Account | Size for the span | Verified | Verdict |
|---|---|---|---|---|---|---|---|---|
| **Slinky21/Pumpfun_Memecoin_Corpus** (Hugging Face; same files mirrored by jocry, zizizzzzz, HYUKI5) | Jun 5 - Jul 14 2026 (no Jun 18, Jul 3 or Jul 12). **Whole only Jul 4 - 14 (10 days)**; Jun 5 - 24 has big holes inside coins, Jun 25 - Jul 2 small ones | Curve trades: signature, wallet, side, SOL, tokens, virtual reserves, curve %, its own receive time (microseconds, ~1.2 s after the block). Coins table (creator, Mayhem flag, curve address). 5,701 migrations. **No slot or index in block, no PumpSwap trades** (post-graduation 15 s polls only) | MIT on the card, CC BY 4.0 in its text; both allow research. Credit: "Slink Dev (slink21taken). PumpFun Launch Corpus. 2026." | $0 | None | 6.7 GB in all; Jul 2 - 14 is ~2.6 GB | **Yes**: against the chain (30 coins, Jul 13 - 14) and the reserve-link test (every day) | Free and real, but 10 whole days, all before BOOST, no pools. At most a pre-BOOST stress test for never-graduate filters; useless for the sale |
| streppy/solana-pump-open-2025q4, -2026q1, -2026q2, -2026q3 (Hugging Face) | None yet: four empty repos made Nov 22 (only `.gitattributes`). The main repo's README names held-out "exam months" 2025-12, 2026-03, 2026-06 and 2026-07 | (Would be the main repo's layout, which fresh_data.py already reads) | MIT (the main repo) | $0 | None | - | No (nothing to check) | **Watch.** If 2026q3 fills, Jul 21 - Aug 8 might come free, in a format we already read |
| streppy/solana-pump-open (also -slim, pool-edge-open-raw, alt-launchpads-open) | None: its first day is Aug 31 (partial, epoch 1026), then Sep 1 and Oct 1 on | pump.fun and PumpSwap events | MIT | $0 | None | - | Yes (round 3, Oct 6) | Nothing older; already used for Oct 7 - 16 |
| Slinky21/Pumpfun_v2_dataset (our old pack's source) | Starts Aug 8 21:15; one folder (`p01_2026-08_to_2026-11`), no earlier one | Chain trades, swaps, migrations | CC BY 4.0 | $0 | None | - | It is the pack | Nothing earlier, no v1 |
| **Old Faithful** (files.old-faithful.net, the whole Solana ledger) | Everything. Jul 21 - Aug 8 = epochs 1005 - 1013 | Raw blocks and transactions (pump.fun's own events inside) | Public | $0 | None | ~0.8 - 0.9 TB an epoch, **~7.5 - 8 TB** for the 19 days (epochs 1005 and 1010: 822 and 844 GB) | Sizes and epoch dates read (no data) | The only free complete source for the BOOST days. Needs a new decoder (Anza's Jetstreamer, Rust) and ~1 - 2 days of the laptop's line at 90 MB/s; the cloud reads ~8 MB/s (~11 days). No per-program extract exists: its address index lists signatures, then each transaction is a separate read (~100M+ for 19 days) |
| **pumpdata.fun** (bulk archive) | From pump.fun's first day | Landed and failed curve and PumpSwap trades: block time, slot, index in block, wallet, side, SOL, tokens, reserves, fee, error; events | Internal research use; no redistribution (aggregate results publishable) | $100 for 30 days until Dec 1 (list $250), by the day: **Jul 21 - Aug 10 ≈ $70** (list ≈ $175). A free day of your range before paying | An order with an email; card or USDC | ~1.5 GB a day (its Oct 15 sample) → ~30 GB | Its Oct 15 sample's format (round 3); no row match against our pack yet | **The cheapest complete route** to the 19 BOOST days |
| datastore.sh | Windows counted back from today | Decoded pump.fun instruction and event tables | Its own data licence (not read) | $200 last month, **$500 last 6 months** (the one that holds Jul 21 - Aug 8, and the blinded days too), $2,000 all | Checkout email; USDC or SOL | - | No | Dearer; its window would bring blinded days to strip |
| Bitquery Data Store | Back to Nov 25 2025 at most | Trades with wallets and block times (no curve-reserve field listed) | Bitquery Data License | $300 a month window, $1,500 for 6 months | Name, work email, licence check | - | No | Dearer |
| Dune | Decoded pump.fun and PumpSwap tables | - | Terms of service | Free plan: dashboards only; queries need a paid plan (7-day trial with a card) | Account and card | - | No | Not needed |
| Google BigQuery (crypto_solana_mainnet_us) | Unknown for 2026: it stopped updating on Mar 31 2025 per Google's forum, and a Nov 2025 post saw a multi-day lag | Raw transactions and instructions, to decode ourselves | Public dataset | 1 TB of queries free a month, then ~$6.25 a TB | Google account | Not checkable without one | No | Unverified; too uncertain to plan on |
| Flipside, Allium | Decoded Solana tables | - | - | Free terms unclear (Flipside); enterprise (Allium) | Account | - | No | No |
| CMU "Meme Coin Factories" (KiltHub, CCS'26 paper) | Jan 14 2024 - Jan 14 2026 | Postgres dump: pump.fun events, token transactions, transfers | CC BY 4.0 | $0 | None | 354 GB download, 1 - 2 TB restored | No | Too old (before BOOST; partly before PumpSwap) and too big |
| MemeTrans / MELT (Georgia Tech) | 2024 - 2025 (coins that moved to Raydium) | Parsed transactions | CC BY-NC 4.0 | $0 | None (Google Drive) | >1 TB raw | No | Too old (before PumpSwap) |
| Tr4m0ryp/trenches-pumpfun-forward-2026-08 | Aug 6 - 13 2026 | Polls every 75 s, 1,361 curve paths; no trades | Non-commercial | $0 | None | 0.1 GB | No | No trades |
| Smaller sets | biznus1 (PumpSwap only, paid packs, none in Jul - Aug 2026); DataStore and Bitquery samples (<= 1,000 rows); Ashxr (Nov 2025 cohorts from Dune); akilx (Oct 2); Zenodo's RED-PUMP and kin (one row a coin); arXiv 2610.39458 (88 h, no data release); Kaggle (nothing found) | - | - | - | - | - | - | No |

## How the free set was checked

The Corpus ends Jul 14 and our pack starts Aug 9, so its rows can't be matched to the old pack's on a shared day.
I checked it against the chain itself instead, after first checking that method on the old pack.

1. **The method, on known-complete data.** Six Aug 10 coins from our old pack were compared with the chain's own
   lists of every transaction that touched each coin's curve (Solana's free public RPC, no key). Every pack trade
   was on the chain's list. Some chain transactions had no pack trade. I decoded 40 of those, and none held a
   trade: they were bots that read the curve and stopped. So the method scores the pack at 100% on all 6 coins
   (`oldpack_vs_chain_aug10.json`).
2. **The Corpus against the chain.** I took 30 coins that reached 85%, whose whole lives fall inside one file
   (Jul 13 22:45 - Jul 14 13:15): 15 graduated and 15 that didn't. Then I decoded the chain transactions missing
   from the Corpus.
   - **Coverage.** The Corpus holds 16,228 of their ~16,508 chain trade transactions: **98.3%** pooled, a median of
     98.4% a coin, 67% at worst (a coin with 22 trades).
   - **Fields.** 150 of 150 decoded matches are exact: SOL, tokens, side, wallet and both virtual reserves.
   - **Extra rows.** 3 of its 16,231 transactions aren't on the chain's list (1 of them never landed).
   - **Times.** Its clock runs a median 1.2 s after the block (0.9 - 1.3 s across coins).
   - **Where the gaps are** (`corpus_gap_where.py`, 3 coins): the missing trades are almost all in each coin's first
     ~1 - 6 seconds, the launch snipes before the collector picked the coin up. In one coin, 59 of 65 were there.
   - Results: `corpus_vs_chain_jul14.json`.
3. **Every day, without the chain (the reserve-link test).** A buy moves the curve's virtual SOL up by exactly its
   SOL, and a sale moves it down. So in a whole record, the curve's state before each trade is some other trade's
   state after it, whatever order the rows came in. A missing trade breaks a link. (A run of missing trades at
   the very start breaks only one link, which is why point 2 is needed too.) I ran it on every Corpus file,
   reading only six number columns, on non-Mayhem coins that reached 60% (`corpus_links.py`,
   `corpus_links_by_day.csv`).

| Days | Trades linked | Coins 99%+ whole | Coins reaching 85% that are 99%+ whole | Graduation labels |
|---|---|---|---|---|
| Jun 5 - 17 | 13 - 43% | 2 - 6% | ~0% | none (0 a day) |
| Jun 19 - 24 | 45 - 66% | 5 - 8% | ~0% | 2 - 68 a day |
| Jun 25 - Jul 2 | 97 - 99% | 11 - 28% | ~0% (11 - 163 coins a day) | 0 - 16 a day |
| **Jul 4 - 14** (no Jul 12) | **99.2 - 99.8%** | **74 - 90%** | **80 - 96%** (4,272 coins in all) | 24 - 172 a day |

So only Jul 4 - 14 is usable. Even there, graduation has to be taken from each coin's completing trade, as
history_v2.py does, not from the label. Coins open on today's standard curve (30 SOL and 1,073M virtual tokens). 97% of rows say so exactly; the rest
are the known unit glitch and ~50 USDC coins. No coin was Mayhem before Jun 20, and 29.5% were from Jul 4.

Downloads: about 1.6 GB in all, every file dated Jun 5 - Jul 14. That was 0.56 GB of files plus ~1 GB of number
columns read straight from the dataset. All of it was deleted afterwards. No file dated on or after Oct 17 was
opened.

## What changed on pump.fun, and from when older data is comparable

V = verified here (pump.fun's docs repo commits, the Corpus's own tables, the chain); R = reported by others.

| When | Change | Source | For "will it graduate from 85%" | For the sale into the buyback |
|---|---|---|---|---|
| Mar 20 2025 | PumpSwap opens; graduates move there instead of Raydium | R | older data is another venue | none before |
| Nov 7 2025 | Mayhem mode and `create_v2` in the IDLs | V (docs) | Mayhem coins aren't standard curves; the bot skips them | Mayhem gets no buyback |
| Jan 9 / Feb 17 / Mar 19 / Apr 22 / May 7 2026 | Creator-reward sharing; cashback coins (until Sep 12); permanent fee distribution; a new fee recipient; USDC-paired coins | V (docs) | small fee and coin-mix changes; same curve | - |
| Jun 16 2026 | Activity down ~80% in three months | R (The Block) | a quieter market | - |
| Jun 20 - 22 2026 | Mayhem goes from 0% to ~30% of launches | V (Corpus) | the k check drops them | - |
| Jun 30 2026 | Tokenized agents closed to new coins | R | - | - |
| **Jul 21 2026** | **BOOST: PumpSwap's virtual quote reserves, ~17.6 SOL bought back after each SOL graduation.** Graduations roughly doubled within a week (2.5% to 4.7% of launches, The Block) | V (docs Jul 15, research/PUMP_CHANGES_NOV15.md) | **why people finish curves changed** | **the trade begins** |
| Aug 22, Sep 18, ~Oct 9 | Faster Solana slots | R/V | none | none |
| Sep 9, Sep 12, Oct 8, Nov 4 | Custom pairs; holder rewards (cashback ends); synthetic migration (the overflow buy); the buyback retimed | V (research/PUMP_CHANGES_NOV15.md) | fewer SOL coins | Oct 8 and Nov 4 change the sale itself |

**From when older data is comparable:**

- **(a) "Will this coin graduate from 85%":** from **Jul 21 2026**. Before that, the curve, its 85% point and the fees
  are the same, but no buyback was waiting at graduation. Fewer people raced to finish curves, and graduations
  were about half as common. Jun 20 - Jul 20 is the same machine in a different market. It's fine as a stress test
  ("does the filter still point the right way?"), but not for fitting, and not to pool with Aug - Oct. Before ~Mar
  2026, the coin mix and fees drift further. Before Mar 20 2025, there's no PumpSwap at all.
- **(b) The sale after graduation (the buyback):** from **Jul 21 2026** only. Nothing earlier has a buyback. And
  Jul 21 - Oct 7 is one era: Oct 8 changed how pools open, and Nov 4 changed the buyback's timing. Our pack already
  covers Aug 9 - Oct 8 of that era, so **Jul 21 - Aug 8 (19 days) is everything that can be added**.

## A packing plan

No verified free source covers 4+ extra weeks, so this plan is for the two nearest options. Neither is started.
Each needs the owner's yes first.

**Option 2: the free Corpus, Jul 4 - 14 (pre-BOOST stress test). Cloud only, no owner steps.**
- Download files 00010 - 00017 plus `tokens.parquet` (~2.6 GB, ~6 min in the cloud).
- Write an adapter, like fresh_data.py's, into the trade layout history_v2.py's curve step reads:
  - block time = its clock minus ~1.2 s, rounded down;
  - no slot or index, so the trade order comes from its microsecond clock (a small change to history_v2's `ord`);
  - real token reserves = virtual minus 279.9M;
  - creator fee left empty;
  - Mayhem coins dropped by the coins table's flag.
- Build the curve and wallets tables only. There are no pools, so there are no BOOST outcomes.
- Flag the coins whose first Corpus trade comes more than 2 s after creation (their first seconds are missing).
  Wallet features that use a coin's first seconds are biased.
- Keep it as a separate pack that qlab locks like the fresh days. Never mix it with Aug - Oct.
- About half a day of agent work. The pack is under 0.5 GB.
- It can answer one thing: "does a never-graduate filter still predict never-graduating before BOOST?" About 4,270
  coins reached 85% there. It can't say whether the filter makes the trade money.

**Option 3: Jul 21 - Aug 10 from pumpdata.fun (the BOOST days). The laptop.**
- Order Jul 21 - Aug 10, so that Aug 9 - 10 overlap the old pack. First, ask for Aug 10 as the free trial day.
- Claude checks the trial day row for row against our Aug 10, the way round 3 checked Oct 6. Pay only if it
  matches.
- Claude writes a pumpdata adapter (curve trades, PumpSwap swaps and migrations, into Slinky21's layout), as
  fresh_data.py did for streppy. Then history_v2.py's curve, pools and build steps and quant_pack run unchanged.
- Disk: ~30 GB download, a ~2.5 GB pack. Time: ~1 - 2 h on the laptop.
- It goes to its own data-repo branch, locked in qlab, with a TEST.md registered before any row is read.
- These 19 days have never been read by anyone. That makes them a second one-shot exam, about twice as long as
  Oct 7 - 16.

**Option Old Faithful (free, the same 19 days).** A Jetstreamer plugin that keeps pump.fun's and PumpSwap's events,
written out in streppy's layout. Then fresh_data.py's adapters read it.
- Streaming: epochs 1005 - 1013, ~8 TB. That's 1 - 2 days of the laptop's line at best, plus decoding.
- Building and testing the plugin: several days of agent work.
- Worth it only if paying is ruled out.

## The question for the owner

> Free older data can't add BOOST days: BOOST began Jul 21, and the one free set (Jun 5 - Jul 14) has 10 whole days,
> all before it. Which do you want?
> 1. Nothing more for now.
> 2. The free 10 days, as a pre-BOOST stress test of the never-graduate filters. It's free, Claude does it in the
>    cloud, and there are no steps for you.
> 3. Buy Jul 21 - Aug 10 from pumpdata.fun: ~$70 if ordered by Dec 1, ~$175 after. It's the only option that tests
>    the filters on the trade itself. The steps are below, all at the PC.

**If 3: every step at the PC** (after Claude says the reader is built):

1. Open pumpdata.fun/pump-fun-bulk-data. Ask for the free trial day: Aug 10 2026, trades and events.
2. Save the files into the folder Claude names in the ClaudeBot folder. Don't send Claude the download link.
3. Run the one command Claude gives you, then send Claude the CHECK lines it prints.
4. If Claude says it matches: order Jul 21 - Aug 10 2026 (trades and events). Pay by card or USDC.
5. Save those files in the same folder, then run the command Claude gives you.

## Exposure

None of any outcome. I read dataset cards and folder listings that show counts of chain events after Oct 17
(streppy's README, as in the Nov 21 and Nov 22 rows). They're mechanism counts with no coin or result, logged in
research/EXPOSURE_LOG.md (Nov 26, ~19:30 - 20:30 UTC).

## Files here

- `footers.py`: reads remote parquet footers only (schema, rows, a column's min and max), to date files before
  opening any.
- `corpus_vs_chain.py`: compares a source with the chain, coin by coin. Modes: `corpus` (Jul 13 - 14) and `oldpack`
  (the calibration, Aug 10). It uses the free public RPC and decodes pump.fun's TradeEvents.
- `corpus_gap_where.py`: where in a coin's life the missing trades are.
- `corpus_links.py`: the reserve-link test on any set of Corpus files, local or remote.
- `corpus_vs_chain_jul14.json`, `oldpack_vs_chain_aug10.json`, `corpus_links_by_day.csv`: the results. Mints,
  counts and shares only, no prices.
