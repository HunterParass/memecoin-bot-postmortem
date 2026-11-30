# Token unlocks: can a simple rule profit from big unlocks?

## The answer

1. **No. None of the 50 versions passed.** I tested 3 rules around large team, investor and ecosystem unlocks
   (sell before and buy back after; short the perpetual future; buy at the unlock). The bar was P < 0.001 against
   two fair comparisons. The best one beat similar coins (P 0.0004) but not the same coins in other weeks (P 0.35).
2. **Prices did fall into big unlocks lately, but mostly with the market.** From Dec 2024 to Oct 2026 the average
   token fell **7%** in the month before a large unlock and **15%** by a month after. Most of that was the market:
   against similar coins with no unlock, the drop was **3%** by the unlock day and **5%** a month later. Unlocks of
   10%+ of supply were worse: **-16%** against similar coins by the unlock day. In 2020-2024 there was almost no
   drop against similar coins (-0.3% by the unlock day).
3. **It's the coin, not the date.** The same coins fell almost as much in weeks with no unlock. The nearest miss:
   short the perpetual 7 days before a team or investor unlock and cover 3 days after. It made **+1.0% a trade in
   2020-24 and +2.1% in 2025-26**, beating similar coins by 1.4 points both times (P 0.02-0.03). That is not
   enough, and against the same coins' other weeks it was weaker (P 0.10 and 0.30).
4. **Shorts get squeezed, and buying the unlock loses.** StakeStone (STO) ran from $0.11 to $1.87 (intraday) in the
   6 days before its April 2026 unlock: a $2,000 short was wiped out. 5 of 384 such shorts were wiped out, and
   shorts usually paid funding instead of earning it. Buying at the unlock, the supposed bottom, lost **2-11% a
   trade** in 2025-26.
5. **In dollars on $2,000:** that short made about **+$43 a trade** in 2025-26 (17 trades a month) and +$19 in
   2020-24. Shorting the same coins in random weeks made about 60% as much in 2025-26. Over those same two years
   BTC fell 38% (-$755) and SOL 70% (staked: -67%). The memecoin rule loses ~5% a trade (-$100).

**What it means for the owner.** Unlock calendars are public, and the selling they bring is real: coins in the
middle of big vesting schedules did worse than other coins in 2025-26 (and the typical one did in 2020-24 too). But
the drop is spread over the whole vesting period, not bunched around the unlock day, so there is no timing edge left
after costs. What made shorts pay in 2025-26 was mostly that altcoins fell; in the 2020-24 rise most versions of the
same shorts lost money, and some trades lost everything. The one useful read is a caution: a coin with years of
team and investor unlocks still ahead tends to lag. That was seen here, not tested as a rule. No paper test is
proposed.

**Next action for you: none.**

## How it was done

- **Plan first.** `PLAN.md` (question, data, definitions, 50 variants, costs, nulls, the bar, the time split) was
  committed at 16:04 UTC on Nov 30, 2026, before any price was downloaded. Seven later changes are in its
  Amendments table: six were decided before any scored return was computed; the seventh fixed a bug in a check
  that is shown but never scored.
- **Unlock data.** DefiLlama's public emissions files (375 tokens). Its API for this data now needs a paid key; the
  file bucket its website reads does not. Each file lists every vesting tranche: date, amount, recipient. An
  **event** is a day when team/investor or ecosystem tokens worth at least 1% of the already-unlocked supply are
  released.
- **Prices.** Binance spot daily closes for 159 tokens (each checked against DefiLlama's price at three dates, which
  caught reused tickers and QUICK's 1000:1 redenomination), and Binance USD-M perpetual closes and actual funding for
  143 of them.
- **Five filters.** ALL (team/investor + ecosystem cliff >= 1%), BIG (>= 5%), TEAMINV (team/investor >= 1%), ECO
  (ecosystem >= 1%), LINEAR (a team/investor stream starting, >= 1% in its first month).
- **Three rules, 50 variants.** R1: a holder sells before and buys back after (windows -30 to 0, -7 to +3, -14 to
  +14, -30 to +14 days). R2: short the perpetual over the same windows. R3: buy at the unlock (0 to +14, 0 to +30).
  One trade at a time per token. Costs fixed in advance: spot 0.1% a side; perpetuals 0.05% a side plus 0.02-0.25%
  slippage by volume, plus actual funding; a 1x short whose daily high reaches 1.9x the entry is wiped out (-100%).
- **Two nulls.** N1: the same rule, same days, on similar coins (other vesting tokens without a large unlock nearby).
  N2: the same rule on the same token, started on every day at least a week from any of its large unlocks. To pass,
  a variant had to beat BOTH with P < 0.001 (0.05 / 50, one-sided, block bootstrap over months), make money after
  costs, point the same way in the fitting years, and have at least 30 scored trades.
- **Time split.** Fitting: unlocks from Mar 2020 to Oct 2024 (prices cut at Nov 30, 2024 when loaded). Scored once:
  unlocks from Dec 2024 to Oct 2026 (prices to Nov 29, 2026; shorts to Oct 31, 2026, the last month with funding
  files). Each rule's best fitting variant (its "pick") was frozen and committed before scoring.

## Results

### How often (eligible events, with prices around them)

| Filter | 2020-24: events (tokens), a month | Dec 2024 - Oct 2026: events (tokens), a month |
|---|---|---|
| ALL: team/investor + ecosystem >= 1% | 477 (38), 8.5 | 553 (55), 24.0 |
| BIG: >= 5% | 121 (34), 2.2 | 133 (38), 5.8 |
| TEAMINV: team/investor >= 1% | 389 (35), 7.0 | 402 (49), 17.5 |
| ECO: ecosystem >= 1% | 214 (21), 3.8 | 207 (30), 9.0 |
| LINEAR: a stream starting, >= 1% in a month | 20 (15), 0.4 | 21 (18), 0.9 |

### The average path around an unlock (mean / median, % from the close 31 days before)

Scored years (day 0 Dec 2024 - Oct 2026):

| Group | Events | Measure | Day -14 | Day -7 | Unlock day | Day +14 | Day +30 |
|---|---|---|---|---|---|---|---|
| All large cliffs | 553 | price | -3.2 / -6.8 | -4.6 / -7.7 | -7.3 / -12.6 | -10.3 / -15.5 | -15.0 / -21.5 |
| | | against BTC | -3.7 / -5.6 | -5.5 / -8.6 | -7.9 / -11.5 | -10.9 / -15.1 | -14.9 / -18.7 |
| | | against similar coins | -1.0 / -3.4 | -2.0 / -5.0 | -3.3 / -6.6 | -3.9 / -9.0 | -5.3 / -10.8 |
| Unlocks >= 10% of supply | 48 | against similar coins | -5.2 / -6.0 | -8.3 / -12.1 | -15.7 / -17.1 | -17.0 / -23.7 | -21.9 / -25.0 |
| Team/investor only | 268 | against similar coins | -0.8 / -3.1 | -1.2 / -4.3 | -2.1 / -5.4 | -3.1 / -8.9 | -3.6 / -9.3 |
| Ecosystem only | 77 | against similar coins | +1.2 / -3.6 | -1.6 / -6.3 | -2.8 / -8.4 | +0.3 / -6.8 | -1.2 / -10.9 |
| Linear starts | 21 | against similar coins | -4.6 / -6.3 | -9.9 / -11.6 | -15.6 / -14.1 | -14.6 / -14.9 | -17.8 / -24.9 |

Fitting years (day 0 Mar 2020 - Oct 2024):

| Group | Events | Measure | Day -14 | Day -7 | Unlock day | Day +14 | Day +30 |
|---|---|---|---|---|---|---|---|
| All large cliffs | 477 | price | +2.5 / -2.3 | +3.0 / -4.0 | +2.7 / -6.2 | +6.7 / -8.2 | +6.9 / -14.0 |
| | | against BTC | -0.0 / -4.3 | -0.2 / -7.2 | -2.0 / -9.9 | -2.7 / -12.5 | -5.0 / -15.5 |
| | | against similar coins | +1.0 / -2.7 | +1.2 / -4.0 | -0.3 / -5.6 | -0.8 / -7.3 | -1.5 / -9.4 |
| Unlocks >= 10% of supply | 47 | against similar coins | +0.6 / -5.2 | -0.5 / -8.8 | +2.3 / -16.0 | -5.8 / -18.4 | -3.5 / -22.4 |
| Team/investor only | 201 | against similar coins | +0.7 / -2.9 | +1.8 / -4.5 | -0.2 / -6.2 | -0.1 / -6.9 | +0.9 / -8.9 |
| Ecosystem only | 69 | against similar coins | +3.5 / -2.6 | +3.3 / -4.5 | -0.9 / -4.7 | -0.1 / -8.0 | -4.4 / -9.5 |
| Linear starts | 20 | against similar coins | +9.5 / -5.1 | +34.1 / -2.5 | +20.1 / -5.4 | +26.5 / -9.5 | +24.3 / -1.2 |

How to read it: the median token lags similar coins in both periods, but the median single coin lags an average of
coins in most months anyway (a few big winners pull the average up). That is why the rules were judged against the
same coin's other weeks too (N2), and there the unlock weeks were not clearly worse. All tables, including token
age and size groups, are in `TABLES.md`.

### The rules: each rule's frozen pick, then the closest calls

Net = after costs, per trade. For R1, net is the gain over simply holding the token. D1 = the trade minus the same
rule on similar coins on the same days; D2 = the trade minus the same rule on the same coin in weeks far from its
unlocks. P = the chance that luck alone makes the average look this good (the bar: under 0.001 for both).

| Variant | Years | Trades | Net a trade | Median | Win rate | D1 (P) | D2 (P) | Passes? |
|---|---|---|---|---|---|---|---|---|
| **R1 pick**: avoid days -7 to +3 of a linear start | 2020-24 | 20 | +3.7% | +11.0% | 75% | +2.7% (0.33) | +4.7% (0.31) | |
| | 2025-26 | 21 | +8.9% | +7.4% | 71% | +6.1% (0.0006) | +6.8% (0.015) | no (D2; too few trades) |
| **R2 pick**: short days -7 to +3 of a team/investor unlock | 2020-24 | 272 | +1.0% | +2.1% | 59% | +1.4% (0.024) | +2.4% (0.095) | |
| | 2025-26 | 384 | +2.1% | +4.0% | 62% | +1.4% (0.032) | +0.9% (0.30) | no |
| **R3 pick**: buy at a linear start, hold 30 days | 2020-24 | 20 | +18.4% | -2.8% | 45% | +2.8% (0.36) | +13.8% (0.23) | |
| | 2025-26 | 21 | -5.5% | -11.2% | 33% | -3.1% (0.86) | +2.4% (0.36) | no |
| R1 all large cliffs, days -14 to +14 | 2020-24 | 455 | -3.0% | +4.5% | 58% | +1.1% (0.24) | -0.3% (0.54) | |
| | 2025-26 | 525 | +7.4% | +11.6% | 65% | +2.9% (0.0004) | +1.4% (0.35) | no (D2) |
| R1 big unlocks (>= 5%), days -30 to 0 | 2020-24 | 100 | -14.0% | +9.1% | 63% | -6.2% (0.73) | -10.8% (0.77) | |
| | 2025-26 | 99 | +8.3% | +12.4% | 71% | +8.4% (<0.0001) | +3.3% (0.17) | no (D2; fit sign) |
| R2 linear starts, days -14 to +14 | 2020-24 | 13 | -15.7% | +11.3% | 62% | +3.8% (0.20) | -13.0% (0.74) | |
| | 2025-26 | 20 | +18.1% | +26.1% | 80% | +12.6% (0.006) | +15.7% (0.0008) | no (D1; too few; fit sign) |
| R3 all large cliffs, days 0 to +14 | 2020-24 | 457 | +2.6% | -0.7% | 48% | -0.2% (0.59) | +2.5% (0.14) | |
| | 2025-26 | 528 | -3.4% | -6.2% | 38% | -0.7% (0.89) | +0.4% (0.43) | no |

All 50 variants in both periods are in `TABLES.md`. In 2025-26 every R1 and R2 variant made money after costs and
every R3 variant lost; in 2020-24 most R1 variants and most R2 variants lost. The direction of the market decided
the sign; the unlock decided little.

**The worst trades.** R2: StakeStone (STO), unlock of 6.9% of supply on Apr 3, 2026. A short opened 30 days before
(at $0.06) saw an intraday high 31x the entry; one opened 7 days before (at $0.11) saw 17x. Both are wiped out
(-100%); spot and perpetual agree. Funding charged to shorts was huge too (60-100% of the starting stake, as the
position grew with the price). In the R2 pick, 5 of 384 shorts were wiped out in 2025-26 (StakeStone, Starknet
twice, CyberConnect, Hashflow) and 3 of 272 in 2020-24. R1's worst: a holder who sold StakeStone 30 days before that
unlock missed a +140% rise. R3's worst: Kaito, -66% in the 30 days after a July 2026 unlock.

**Sensitivities of the picks** (2025-26, shown, not scored): trading one day later cuts the R1 pick's edge by
two-thirds (D1 +6.1% -> +2.2%, P 0.25); dropping the 1% most extreme trades lifts the R2 pick to +3.2% a trade
(the dropped trades are mostly wipe-outs); counting the same slippage on spot as on perpetuals changes little.
Details in `TABLES.md`.

## Against holding, staking and the memecoin rule

Over the scored span (close of Nov 30, 2024 to close of Nov 29, 2026), on $2,000:

| What | Result | On $2,000 |
|---|---|---|
| Hold BTC | -37.8% (-21% a year) | -$755 |
| Hold SOL | -70.0% | -$1,400 |
| Hold SOL staked (~5% a year) | -66.9% (-43% a year) | -$1,340 |
| Memecoin rule (~-5% a trade) | -5% a trade | about -$100 a trade |
| R2 pick (short before team/investor unlocks) | +2.1% a trade, 17 a month, 5-6 open at once | +$43 a trade at $2,000 each; roughly +$1,550 a year if $2,000 is split across the open shorts |
| Same shorts on the same coins in random weeks (N2) | +1.3% a trade | roughly +$940 a year |
| Same shorts on similar coins, same days (N1) | +0.7% a trade | roughly +$540 a year |
| R2 pick in 2020-24 | +1.0% a trade, 5 a month, 1-2 open at once (P 0.32 that it beat zero by luck) | +$19 a trade; roughly +$700 a year |

The yearly figures are rough (no compounding, $2,000 split evenly over the average number of open shorts). The
short rule's 2025-26 gain is mostly the falling altcoin market: shorting the same coins in random weeks earned about
60% of it. In a rising market the same shorts lose, and a single squeeze takes the whole stake.

## What it would take in practice ($700-$2,000, no country assumed)

- **Access.** Perpetual futures are not offered to retail customers everywhere (several countries ban or restrict
  them). Check local rules first; Binance's own futures API is blocked from some regions.
- **Work.** Read an unlock calendar (DefiLlama's is free) every few days; about 4 new shorts a week, each closed 10
  days later; 5-6 open at once. With $700 that is about $120 a position; Binance's minimum order (about $5-$100 of
  notional) allows it.
- **Risk.** At 1x a short can lose everything if the coin doubles; StakeStone did 17x in 6 days. Funding is paid
  every 4-8 hours and ran against shorts around unlocks (on average they paid 0.25% a trade in the R2 pick and
  0.7-2.5% in the 30-day windows; far more in a squeeze). Taxes on hundreds of short trades a year are extra.
- **Edge.** None proven: the expected gain over shorting the same coins at random times was +0.9 to +2.4 points a
  trade, within luck in both periods.

## Honesty

- **Variants: 50**, all fixed in the plan (3 rules x windows x 5 filters). No variant, window, filter, cost or null
  was added or changed after any return was seen.
- **What was seen when (UTC, Nov 30, 2026).** 15:47-16:00: unlock schedules, coin lists, Binance symbol lists (no
  prices). 16:04: plan committed. 16:20-16:25: price levels at three dates per token (ticker check), which led to the
  redenomination rule. ~16:28: a development run of the fitting years for the spot rules (prices cut at Nov 30, 2024).
  18:00: the fitting run; picks frozen and committed (`2a30a00`). ~19:44: the dead-contract rule for perpetuals; the
  fitting run was redone (only R2's D1 moved, by at most 0.05 points; picks unchanged); committed (`381c587`).
  19:47: the scored run, once. After it, one bug fix in a sensitivity that is never scored (the "drop the 1% most
  extreme trades" check kept every trade when the extremes were tied -100% wipe-outs); the rerun reproduced every
  scored number exactly.
- **Exposure:** none. No pump.fun token, no token first traded on or after Oct 17, 2026, nothing about the bot.
- **Departures from the brief.** Tokens not on Binance spot (147 of 375) were left out rather than priced from
  another exchange (Binance alone gave over 1,000 eligible events; one venue keeps costs and funding consistent).
  Shorts in the scored set end by Oct 31, 2026 (no November funding file yet). Daily data only.

## Limits

- DefiLlama's schedules are today's documented versions, modelled rather than read from the chain; some unlocks
  were delayed, restaked or never sold. "Unlocked supply" is DefiLlama's model, not CoinGecko's circulating supply.
- Only Binance-listed tokens: large, liquid ones (55 tokens had scored events). Small tokens may behave differently.
- The scored years were a falling market for altcoins, the fitting years mostly a rising one. Two years of 23 months
  is short: monthly tranches of the same tokens make the events far from independent (hence the month-block
  bootstrap).
- Liquidation is simplified (a 1x short is wiped out when a daily high reaches 1.9x the entry). Funding is counted
  as 0 in a few months whose files are missing (ICP 2021-22, JUP Jan 2024). Delisted perpetuals' zero-volume days
  were treated as missing. Events whose windows run past a delisting are lost.
- Slippage is a rough table by volume. Taxes are ignored.

## Sources

- Keyrock, "From Locked to Liquidity: What 16,000+ Token Unlocks Teach Us" (Dec 2024):
  https://keyrock.com/from-locked-to-liquidity-what-16000-token-unlocks-teach-us/ (16,000+ events, 40 tokens;
  declines in the 30 days before, stabilising within ~14 days; team unlocks worst; ecosystem +1.18%; no significance
  tests). Our 2025-26 paths match its shape; our 2020-24 paths do not, and against the same coins' other weeks the
  shape was not specific to unlocks.
- Tokenomist, "Do Token Unlocks Crash Prices? What 236 Events Show" (Jun 2026; body paywalled):
  https://insights.unlocks.app/do-token-unlocks-crash-prices/ ; figures from its public summary at
  https://tokenomist.ai/learn/glossary-term/unlock-price-impact and
  https://tokenomist.ai/research/what-the-market-does-around-a-token-unlock (-16.3% against BTC, -4.9% against
  matched tokens; established tokens -2.6%, p 0.42). Our 2025-26 "against similar coins" figure (-5.3% by day +30)
  is close to its matched-token figure.
- Kim, "The 72-Hour Shock? Preliminary Evidence from 52 Token Unlock Events on Binance", SSRN 6632838 (2026):
  https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6632838 (read via search summaries; SSRN refused the fetch).
- "I Backtested Shorting Token Unlocks: Here's Why I'm Not Trading It Yet", Coinmonks (Apr 2026):
  https://medium.com/coinmonks/i-backtested-shorting-token-unlocks-heres-why-i-m-not-trading-it-yet-42e237d40d9a
  (read via search summaries; Medium refused the fetch).
- Stock-market analogue: Field and Hanka, "The Expiration of IPO Share Lockups", Journal of Finance 56(2), 471-500
  (2001); Ofek and Richardson, "The IPO Lock-up Period: Implications for Market Efficiency and Downward Sloping
  Demand Curves", NYU working paper (2000); Brav and Gompers, "The Role of Lockups in Initial Public Offerings",
  Review of Financial Studies 16(1), 1-29 (2003). Cited from the published papers' known findings, not re-read here.
- Data: https://defillama-datasets.llama.fi/emissionsProtocolsList and
  `https://defillama-datasets.llama.fi/emissions/<slug>`;
  https://api.coingecko.com/api/v3/coins/list ; https://data-api.binance.vision/api/v3/klines ;
  https://data.binance.vision/ (futures/um monthly klines and fundingRate); https://coins.llama.fi/batchHistorical

## Files and rerun

All in `research/quant/round7/unlocks/`:

| File | What |
|---|---|
| `PLAN.md` | the plan, committed before any price, with the Amendments table |
| `RESULTS.md`, `TABLES.md` | this report; every table (all 50 variants, both periods, all paths, sensitivities) |
| `fetch.sh` | downloads (DefiLlama, CoinGecko, Binance spot and perpetual files) into a scratch folder |
| `events.py` -> `events_all.csv`, `tokens_llama.csv` | unlock events from the schedules (no prices) |
| `universe.py` -> `universe.csv` | DefiLlama token -> Binance symbol, exclusions (blinding, tokenized stocks) |
| `prices.py` | parses the Binance downloads into compact tables (scratch) |
| `checks.py` -> `checks.json`, `usable.csv` | ticker check, gaps, redenominations, perpetual vs spot, funding |
| `study.py` -> `train_results.json`, `paths_fit.csv`; `results.json`, `paths_test.csv`, `trades_test.csv` | the study (fit / scored); trades for the picks and the ALL filter |
| `freeze.py` -> `frozen.json` | each rule's pick, frozen before scoring |
| `report.py` | writes `TABLES.md` |
| `common.py` | paths, recipient groups, dates, costs |

Rerun (about 3 hours of gentle downloading, then about a minute of computing):

```
S=/path/to/scratch; R=research/quant/round7/unlocks; PY="/home/user/ClaudeBot/.venv/bin/python -I"
bash $R/fetch.sh $S llama; bash $R/fetch.sh $S meta; bash $R/fetch.sh $S platforms
R7U_SCRATCH=$S $PY $R/events.py && R7U_SCRATCH=$S $PY $R/universe.py
bash $R/fetch.sh $S spot $S/spot_symbols.txt
bash $R/fetch.sh $S um <file of perpetual symbols, one a line>
R7U_SCRATCH=$S $PY $R/prices.py && R7U_SCRATCH=$S $PY $R/checks.py
R7U_SCRATCH=$S $PY $R/study.py fit && $PY $R/freeze.py && R7U_SCRATCH=$S $PY $R/study.py test && $PY $R/report.py
```

Raw downloads were deleted at the end (about 0.6 GB).
