# Token unlocks: the plan, fixed before any price was downloaded (Nov 30, 2026, ~16:00 UTC; committed 16:04)

**Question.** When a large block of a crypto token's supply unlocks (team, investor or ecosystem vesting), does
the price fall around the unlock in a way a simple rule can use after costs, on years the rule was not tuned on?

**What had been read when this was written.** The unlock schedules (DefiLlama's public emissions files: dates,
amounts, recipients; no prices), CoinGecko's coin list (ids, tickers, contract addresses) and Binance's lists of
symbols. From these, the event counts in section 2. No price, return or funding rate of any token had been
downloaded or read. The files' `unlockUsdChart` field (unlock values in dollars, i.e. a price) is never opened.
Anything changed later goes in the Amendments table at the end, with the time and whether it was decided before
any of its data was read.

Nothing is built or traded. Daily data only.

## 1. Prior work (read Nov 30, 2026)

| Source | Sample | Finding |
|---|---|---|
| Keyrock, "From Locked to Liquidity: What 16,000+ Token Unlocks Teach Us" (Dec 2024), keyrock.com | 16,000+ unlock events, 40 tokens; prices relative to ETH; days -30 to +30; no significance tests | 90% of unlocks put pressure on price. The decline starts in the 30 days before and speeds up in the last week; prices "stabilise within roughly 14 days" after. Team unlocks are the worst (headline -25%); investor unlocks "slow, minimal" declines; ecosystem unlocks the only positive kind (+1.18% on average). Bigger unlocks drop 2.4x more, but >10% of supply did no worse than 5-10%. The authors suggest leaving ~30 days before a big unlock and coming back ~14 days after (not tested). |
| Tokenomist, "Do token unlocks crash prices? What 236 events show" (Jun 2026) and glossary "unlock price impact" (body paywalled; numbers from its public summary) | 236 large unlocks | Median month around the unlock: -16.3% against BTC, but only -4.9% against matched tokens without an unlock. Established tokens: -2.6% (p 0.42, nothing); newly listed tokens: -16.0%. For unlocks of 10%+ of market value, funding was negative on 44 of 100 unlock days against 24 normally (crowded shorts). |
| Kim, "The 72-Hour Shock? Preliminary Evidence from 52 Token Unlock Events on Binance", SSRN 6632838 (2026) | 52 Binance unlocks, 2023-2025 | 46 of 52 fell within 72 hours (mean -17%); no control group; called preliminary and correlational. |
| A practitioner backtest, "I Backtested Shorting Token Unlocks: Here's Why I'm Not Trading It Yet" (Coinmonks/Medium, Apr 2026) | 59 Binance perpetuals, unlocks over 5% of supply | Beta-adjusted move from day -30 to +30: -15.1% (95% CI -24.8% to -5.5%); the author judged it not tradable on its own. |
| Stock-market analogue: Field and Hanka, "The Expiration of IPO Share Lockups", J. Finance 56(2), 2001; Ofek and Richardson (2000); Brav and Gompers, RFS 16(1), 2003 | US IPOs | A known lockup expiry still brings a ~-1.5% 3-day abnormal return and +40% volume, larger with venture backing: a public, dated supply event that is not fully priced in, because shorting is costly. |

What the literature predicts, and so what is tested: a decline in the month before the unlock, worst for team and
investor unlocks and for big ones; a bottom near the unlock day; flat after about two weeks; ecosystem unlocks not
negative. Much of the raw drop is the whole market falling (against BTC -16%, against similar tokens -5%), which is
why both nulls below compare with similar tokens and with the same token at other times. Rule 3 (buy at the unlock)
is tested because the literature says prices bottom there.

## 2. Data (public, keyless, about one request a second, generic User-Agent "research-script/1.0")

| What | Source |
|---|---|
| Unlock schedules | DefiLlama's public emissions dataset: `https://defillama-datasets.llama.fi/emissionsProtocolsList` and `.../emissions/<slug>` (375 tokens). DefiLlama's API endpoints for the same data (`api.llama.fi/emissions`) now answer 402 (paid plan); this public file bucket is what its site reads and needs no key. Each file: per-recipient sections with the daily cumulative unlocked amount, and `unlockEvents` with each cliff (recipient, category, amount) and each linear stream (tokens a week, start, end). |
| CoinGecko id -> ticker; Solana addresses | CoinGecko `api/v3/coins/list` (with `include_platform=true` for the blinding check) |
| Which tickers trade on Binance | data.binance.vision bucket listings (includes delisted symbols) and Binance spot `exchangeInfo` (data-api.binance.vision) |
| Spot prices, daily (UTC days) | Binance spot klines, `data-api.binance.vision/api/v3/klines?interval=1d` (keyless market-data host), from 2020-01-01 |
| Perpetual prices and funding | Binance USD-M monthly files on data.binance.vision: `futures/um/monthly/klines/<SYM>/1d/` and `futures/um/monthly/fundingRate/<SYM>/` (fapi.binance.com answers 451 here) |
| Ticker check (one price level per token at three dates, not a return) | DefiLlama coins API `coins.llama.fi/batchHistorical` for `coingecko:<id>` |

Raw files go to the scratch folder, one new empty folder per source, never into the repo; deleted at the end.

**Universe.** Of 375 DefiLlama tokens, 166 map (CoinGecko ticker -> Binance spot `<TICKER>USDT`) and 157 of them also
have a USD-M perpetual. Out: 147 not on Binance spot, 56 without a usable CoinGecko id, 2 sharing one ticker (QI),
2 tokenized stocks (CoinGecko ids containing "tokenized-stock": shares, not vesting tokens), and by blinding
pump.fun's own token and one tokenized stock first unlocking after Oct 17, 2026.
Tokens not on Binance are left out rather than taken from a second exchange: Binance alone gives enough events
(below), and one venue keeps prices, costs and funding consistent. That is a limit (section 9).

**Ticker check (before any return).** For each mapped token, Binance's daily close is compared with DefiLlama's
CoinGecko-based price for that id at three dates (25%, 50% and 75% through the token's Binance history after its
first DefiLlama unlock). It is the same coin if at least 2 of 3 agree within 10%; otherwise the token is dropped.
(This catches tickers reused by another coin, e.g. Binance's AI or GRAM.) Prices are used only from the later of
Binance's first close and DefiLlama's first unlocked day; if a token's Binance series has a gap of more than 30
days, only the part after the last such gap is used. Perpetual closes must agree with spot within 5% on at least
95% of common days, or that token's perpetual is not used.

**Event counts from the schedules alone** (large = at least 1% of the unlocked supply the day before; tokens in
brackets; before requiring Binance prices around the event, which will cut these):

| Filter | Fitting (day 0 Mar 2020 - Nov 2024) | Scored (Dec 2024 - Oct 2026) |
|---|---|---|
| ALL: team/investor + ecosystem cliff >= 1% | 617 (52) | 587 (59) |
| BIG: the same >= 5% | 175 (48) | 141 (41) |
| TEAMINV: team/investor cliff >= 1% | 502 (47) | 407 (51) |
| ECO: ecosystem cliff >= 1% | 277 (27) | 237 (33) |
| LINEAR: a team/investor linear stream starting, adding >= 1% in its first 30 days | 32 (25) | 24 (21) |

**Blinding (kept).** Out: any token created on pump.fun (a CoinGecko Solana address ending in "pump") and pump.fun's
own token (conservatively); any token first traded (Binance's first close) or first unlocked (DefiLlama) on or after
2026-10-17. Nothing about the owner's bot is opened.

## 3. Definitions

- **Day 0**: the UTC date of the unlock. Prices are Binance daily closes (end of each UTC day), so day 0's close is
  after the unlock (DefiLlama's unlock times are mostly 00:00 UTC). "Sell N days before" = at the close of day -N.
- **Size**: the day's unlocked amount / the unlocked supply at the end of day -1. Unlocked supply = the sum of all
  DefiLlama sections' unlocked amounts (burned sections left out): DefiLlama's modelled stand-in for circulating
  supply. Also recorded: the amount as a share of total supply.
- **Recipient groups** (DefiLlama categories): team/investor = `insiders` + `privateSale`; ecosystem =
  `noncirculating` + `ecosystem` + `community` (foundation, treasury, ecosystem and community funds). Public sale,
  airdrop, farming, staking and liquidity never make an event. A day's team/investor and ecosystem amounts are
  summed separately; a day can count for both.
- **Cliff** = a block released that day. **Linear** = the start of a team/investor stream (rate before 0), sized by
  what it adds in its first 30 days.
- **The five filters** (at most 5, fixed now): ALL (team/investor + ecosystem cliff >= 1%), BIG (>= 5%), TEAMINV
  (team/investor cliff >= 1%), ECO (ecosystem cliff >= 1%), LINEAR (linear start >= 1%). "Any large event" (used
  by the nulls) = a day that meets any of the five.
- **Eligible event**: Binance spot closes on every day from day -45 to day +30 for the token and for BTC.
  Fitting set: day 0 from 2020-03-01 to 2024-10-31 (so day +30 is by Nov 30, 2024). Scored set: day 0 from
  2024-12-01 to 2026-10-30 (day +30 by Nov 29, 2026, the last complete day). Events with day 0 in Nov 2024 are in
  neither set.
- **Returns**: simple close-to-close returns. "Against BTC" = (1 + token return) / (1 + BTC return) - 1 over the
  same days. **Basket of similar coins**: the other universe tokens that have a team/investor vesting schedule in
  DefiLlama (not BTC, ETH or tokens without one), with no large event (any filter) with day 0 from 7 days before the
  span's start to 30 days after its end, with closes on the span's first and last day and listed on Binance at least
  45 days before the start, and in the same age group as the event token (on Binance < 365 days or >= 365 days at
  day 0; all ages if fewer than 5; the event is left out of that comparison if fewer than 3). Equal weights, bought at
  the start and held: the basket return is the plain mean of the members' returns over the span.
- **Average path** (descriptive): the mean and median of the price against BTC and against the basket from the
  close of day -31 to each day from -30 to +30, by size (1-2%, 2-5%, 5-10%, >= 10%), by group (team/investor only,
  ecosystem only, both), cliff vs linear, and by token age (< 1 year vs >= 1 year on Binance). Every eligible event
  counts (monthly tranches overlap; noted). The basket for the path is the one for the span day -31 to +30.

## 4. Rules, windows and trades (k = 50 variants)

| Rule | Trade | Windows (sell/short at the close of day a, buy back/cover at the close of day b) |
|---|---|---|
| R1 AVOID (spot, long-only) | A holder sells at day a and buys back at day b. Gain over holding = -(spot return a->b) - 2 x 0.1% | A (-30, 0) the month before; B (-7, +3) the last week and 72 hours after; C (-14, +14); D (-30, +14) Keyrock's suggestion |
| R2 SHORT (USD-M perpetual, 1x, isolated margin) | Short at day a, cover at day b. Return = -(perp return a->b) + funding received - 2 x (0.05% + slippage) | A, B, C, D as for R1 |
| R3 BUY AT THE UNLOCK (spot) | Buy at day a, sell at day b. Return = spot return - 2 x 0.1% | E (0, +14); F (0, +30) |

5 filters x (4 + 4 + 2) windows = **k = 50** variants. Nothing else is scored.

**One trade at a time per token.** For each token and variant, events are taken in date order; an event is traded
only if its entry day is after the exit day of the token's previous trade in that variant (later events inside an
open trade are ignored, as a simple rule would). The event path (section 3) uses every event.

**Perpetual details.** Entry and exit at the perpetual's daily close. Funding: at each funding time after the entry
close and up to the exit close, the short receives (pays, if negative) the rate x the position's value, taken as
the entry value x that day's close / the entry close. Slippage a side by the perpetual's median daily quote volume
over the 30 days before entry: >= $100M 0.02%; $20-100M 0.05%; $5-20M 0.10%; < $5M 0.25%. A trade needs at least
7 days of perpetual history before entry (else no R2 trade). **Squeeze rule**: if any daily high from entry to exit
reaches 1.9x the entry price, the 1x short is liquidated: the trade loses 100% of its margin.

## 5. Costs (fixed now)

Spot 0.1% a side (R1, R3 and their nulls). Perpetuals 0.05% a side plus the slippage above, plus actual funding (R2
and its nulls). No borrowing, no leverage. Taxes ignored (no country assumed).

## 6. Nulls and the test

For each trade (gain G after costs):
- **N1, similar coins on the same days**: the same rule, same days and costs, on the basket (section 3); for R2 the
  basket's members' perpetuals with their own funding (members without a perpetual over the span are left out;
  fewer than 3 left = trade left out of N1). D1 = G - basket gain.
- **N2, the same token on random non-unlock days**: the same rule, same length and costs, applied to the same token
  starting on every other day of the same period (fitting or scored) whose stand-in day 0 has no large event (any
  filter) of that token within 7 days either side, with prices over the whole span. T = the mean over those starts
  (at least 20 needed, else the trade is left out of N2). D2 = G - T.
- **Test**: one-sided P that the mean D is above 0, by a circular moving-block bootstrap over calendar months
  (trades grouped by their event's day-0 month; blocks of 2 months, empty months kept; 20,000 draws; centred:
  P = (1 + #{T* - T >= T}) / 20,001). The same for the mean net G (reported).
- **Bar (scored period only, all required)**: mean net G > 0 after costs; P(D1) < 0.05/50 = **0.001**; P(D2) <
  0.001; the fitting period's mean D1 and mean D2 both above 0; at least 30 scored trades. Any of the 50 variants
  can pass; Bonferroni over all 50 pays for that.
- **The fitting period's role**: the sign check above, and naming each rule's "pick" (the variant with the highest
  fitting mean net G among those with mean D1 > 0 and D2 > 0; if none, the highest mean of D1 and D2) in
  `frozen.json`, committed before the scored period is computed. The picks are reported first.

## 7. Time split

Fitting: events with day 0 to 2024-10-31 (prices to 2024-11-30). Scored, once, with everything frozen: events with
day 0 from 2024-12-01 to 2026-10-30 (prices to 2026-11-29). The fitting set is computed, read and frozen first; then
the scored set is computed in one run, after `frozen.json` is committed.

## 8. What gets reported (RESULTS.md)

"The answer" first (5 plain points, what it means for the owner, next action). Then: the average path around
unlocks by size, group, cliff/linear and age (fitting and scored); every variant's trades, trades a month, mean and
median net gain, win rate, D1, D2, their P values, pass/fail (fitting and scored); the worst trade of each rule
(for R2: the worst short squeeze, its biggest move against, and whether it hit the squeeze rule); dollars on
$2,000 (per trade, per year, and how many trades are open at once on average); against holding BTC and SOL,
staking SOL (~5% a year) and the memecoin rule (~-5% a trade) over the scored period; what it would take with
$700-$2,000; honesty (variants, what was seen when); limits; sources; files and rerun commands.

Sensitivities, shown but never scored: spot costs with the same volume slippage as perpetuals; trading one day
later; only tokens on Binance >= 1 year; dropping the 1% most extreme trades.

**If something passes** (section 3 of the brief): a forward paper test is sketched (what to record, how long, the
bar), proposed only, nothing built.

## 9. Known limits (fixed now)

DefiLlama's schedules are today's documented versions, modelled rather than read from chains, and occasionally
revised after the fact; an unlock may have been delayed, staked or never sold. "Unlocked supply" is DefiLlama's
model, not CoinGecko's circulating supply. Only tokens on Binance spot (USDT) are covered: big, liquid tokens. Events
whose window runs past a delisting are lost (survivorship). Tickers renamed on Binance (e.g. MATIC -> POL) keep only
the new symbol's history.

## Amendments

| When (UTC) | Change | Before any of its data was read? |
|---|---|---|
| Nov 30, ~16:06 | Binance publishes funding only as monthly files, and November 2026's file does not exist yet. So R2 (and its nulls) use only trades whose exit is by 2026-10-31, the last day with funding; R1 and R3 keep the data end of 2026-11-29. Perpetual klines are fetched as monthly files too (to Oct 2026). | Yes: no price or funding had been downloaded. |
| Nov 30, ~16:20 | Fetch fix, not a design change: the download script's symbol pattern skipped one-letter tickers (F, S, W); they were fetched. | Yes. |
| Nov 30, ~16:25 | Redenominations: the ticker check showed QUICK's Binance close 1,050x DefiLlama's price early on (QUICK's 1000:1 redenomination in 2023). Rule added: if a close changes by a factor above 20 from one day to the next, only the part after the last such jump is used (cuts QUICK before 2023-07-21 and SUN before 2021-06-18). | Yes: only price levels (3 dates a token) and the jump dates were seen; no return was computed. |
| Nov 30, ~16:55 | Download scope, not a design change: perpetual files are fetched only for the 143 tokens that can enter R2 (a team/investor vesting schedule, so a possible basket member, or a large event); the other 15 (e.g. BTC, DOGE, LTC) never enter it. | Yes. |
| Nov 30, ~19:43 | All perpetual files are in; `checks.py` was rerun on the full download (as designed): 143 usable perpetuals. QUICK's perpetual now fails the 95%-agreement rule over its full history, so it is out of the scored R2 (it was in the fitting run for its Sep-Nov 2024 days). Funding files are missing for a few months in which a contract traded (ICP May 2021 - Aug 2022, JUP Jan 2024): funding counts as 0 there. | Yes: perp and spot price levels only; no scored return. |
| Nov 30, ~19:45 | Dead contracts: Binance's monthly perpetual files go on after a delisting with zero volume and one flat price (seen for FTM, BAL, ALPHA, ACX, STG and others). Rule: a perpetual day with zero volume is not tradable (treated as missing), in both periods. The fitting run was redone with this rule (and the new perpetual list): only R2's D1 moved, by at most 0.05 points; no pick changed (`frozen.json` stands as committed). | Yes: only the volumes and closes of a few dead months were looked at; no scored return. |
| Nov 30, ~19:55 | Bug fix in a sensitivity that is shown but never scored: "dropping the 1% most extreme trades" kept every trade when the extremes were tied (-100% wipe-outs); it now drops them by rank. The scored run was repeated with the fix: every scored number came out identical. | No: found after the scored run (19:47); it touches no scored number. |
