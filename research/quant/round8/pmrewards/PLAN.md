# Polymarket liquidity rewards for a small passive market maker: plan (written before any price or trade was read)

Written Dec 1, 2026, committed 03:51 UTC. Before writing it I read only: the Polymarket docs cited below, the API field lists,
the reward fields (min size, max spread, reward configs; no price field printed) of 5 closed Gamma markets ending
Nov 10-12 and of 5 open Gamma markets, and 3 rows of the CLOB rewards listing (their rate per day, min size, max
spread and "competitiveness" number; no token price, spread or trade). No price, order book or trade of any market was
read. Later changes go in the Amendments table (section 11).

**Plain note.** Using Polymarket needs an account (a crypto wallet holding USDC/pUSD); its international site blocks
or limits people in some countries, and trading on it is a form of betting. Only adults in places where it is
allowed may use it; anyone should check their local rules first. This study opens no account and places no order.

## 1. The question

Polymarket pays "liquidity rewards" each day to accounts that keep resting limit orders near the midpoint of eligible
markets. Could a small passive market maker ($700-$2,000) earn more from rewards and the spread than it loses to
better-informed traders who trade against its orders (adverse selection), and beat T-bills?

## 2. The rules of the program (from the docs, read Dec 1, 2026)

- **Liquidity rewards** (https://docs.polymarket.com/programs/liquidity-rewards.md): each eligible market has a
  minimum qualifying order size (shares), a maximum qualifying spread v (cents from the size-cutoff-adjusted
  midpoint) and a daily reward pool. An order at distance s scores S(v, s) = ((v - s) / v)^2 x b (b = in-game
  multiplier; taken as 1). Q_one = sum of S x size over a maker's bids on YES and asks on NO; Q_two = asks on YES and
  bids on NO. Q_min = max(min(Q_one, Q_two), max(Q_one, Q_two) / c) when the midpoint is in [0.10, 0.90], else
  min(Q_one, Q_two); c = 3.0. The book is sampled once a minute at a random offset (up to 1,440 samples a UTC day);
  each sample's Q_min is divided by the sum over all makers; the day's share is the sum of those, normalised again,
  times the day's pool. Paid daily at midnight UTC; payouts under $1 are not paid. On sports markets after the game
  starts, an order counts only after resting for the taker delay.
- **Maker rebates** (https://docs.polymarket.com/programs/maker-rebates.md): a share of taker fees, by the maker's
  30-day weighted volume sum(C x p x (1 - p)); under $200,000 the rate is 0%. A $700-$2,000 account cannot get near
  $200,000 a month (at p = 0.5 that is $800,000 of fills), so **maker rebates are taken as zero** (any special
  campaign is unknown and ignored).
- **Fees and gas** (https://docs.polymarket.com/trading/fees.md): makers pay no fee; takers pay C x rate x p x (1 - p).
  Orders are signed off-chain and matched by the operator, so a maker pays no gas per order. Deposit and withdrawal
  costs of third parties are not counted.
- **Holding rewards** (some long-dated markets, `holdingRewardsEnabled`): not counted (noted as a small extra).

## 3. Feasibility checks (part F)

| # | Question | How |
|---|---|---|
| F1 | Current reward settings per market | CLOB `GET /rewards/markets/multi` (public), every page: rate per day, min size, max spread, start/end dates |
| F2 | Past reward settings | (a) Gamma closed markets: field check showed `clobRewards` = null on 5 closed markets (min size and max spread remain); check 20 more. (b) CLOB `GET /rewards/markets/{condition_id}` on 10 closed markets (docs: "present and future" configs only). (c) Note the current configs' start dates. |
| F3 | Past order books (needed for others' competing depth) | docs: books and the websocket are live only; `prices-history` holds midpoints, not depth. Say plainly if none exists. |
| F4 | Past trades | data-api `GET /v2/trades?condition=` (3-year window, taker rows) |
| F5 | Past reward payouts | per wallet: data-api `GET /v2/activity?user=&type=REWARD` (public); per market or in total: CLOB earnings endpoints need an account's L2 keys (not public) |
| F6 | Maker rebate history | `GET /rebates/current?date=&maker_address=` (public per address); tier table above |

**Verdict rule:** a full historical test of rewards needs past pools and past competing depth. If F2 and F3 find
neither, a full historical test is impossible, and the study does parts L and H below (part H's rewards then rest on
today's pools and today's competition, stated as modelled).

## 4. Data (public, keyless, about one request a second, User-Agent "research-script")

CLOB `https://clob.polymarket.com` (`/rewards/markets/multi`, `/rewards/markets/{id}`, `POST /books`), Gamma
`https://gamma-api.polymarket.com/markets` (metadata, tick size, tags, creation dates), data-api
`https://data-api.polymarket.com/v2/trades` and `/v2/activity`, the US Treasury daily bill rates (13-week, as in
round8/xvenue), stooq.com daily SPY (or say it was not reachable). Raw downloads go to the scratch folder (one new
empty folder per source), are never committed, and are deleted at the end.

**Blinding filter, by script, before any title is shown or saved:** drop a market whose question, slug, event slug,
event title or tags mention pump.fun / pump / meme / memecoin, or that is about a crypto asset other than Bitcoin,
Ethereum, Solana or XRP (crypto words or a Crypto tag without one of those four names). AI model names and identifiers
are replaced by "[model]" in every title and slug before saving (the list is stored encoded in the script). Nothing
about the owner's bot is opened.

## 5. Part L: live snapshot (now, once; a second read ~3 hours later if time allows)

- **Frame:** every market in the rewards listing with a config active today (start <= Dec 1 <= end, rate > 0), after
  the blinding filter.
- **Books:** both outcome tokens' books via `POST /books`. If on the first 20 markets the two books mirror each other
  (YES bids = 1 - NO asks at every level), the YES book alone is used; otherwise YES bids and NO asks (as 1 - price)
  are combined, and likewise for the other side.
- **Adjusted midpoint:** the best bid (ask) is the highest bid (lowest ask) at which the cumulative size from the top
  reaches the min size; mid = their average. A market whose adjusted book is one-sided, or whose adjusted spread is
  wider than 2 x v, is flagged "thin" (its midpoint is not trusted; reported separately, and counted in the upper
  bound only in a sensitivity).
- **Others' score:** sum over book levels within v of the mid of S(v, s) x size, separately for the buy side (Q1) and
  the sell side (Q2). **Central:** Q_others = min(Q1, Q2), all levels counted. **Optimistic** (better for me):
  max(Q1, Q2) / 3 counting only levels whose size reaches the min size.
- **My quote:** a two-sided quote of S shares at distance d on each side scores Q_me = S x S(v, d) and locks about S x
  (1 - 2d) dollars. My day = rate x Q_me / (Q_me + Q_others), if the book stayed like the snapshot all day.
- **Upper bound for an account of $700 and of $2,000:** greedy allocation (first unit = the min size, then steps of
  10% of it) to the market with the highest extra reward per extra dollar, all money in quotes, at each of the three
  distances of section 7 (d = v/4, v/2, 3v/4), central and optimistic, thin markets out (and in, as a sensitivity).
  Assumes: never filled (no adverse selection), others never react, book as in the snapshot all day. This is a
  ceiling, not a forecast.
- **Also reported:** count of reward markets, total daily pool, its spread over markets (top 10/50 share), rates by
  category, typical spreads, competing depth inside the band (dollars and Q), the "reward per unit of Q" by market.

## 6. Part H: trade-history test (hybrid: trades are real, rewards are modelled)

- **Fixed set (chosen from the listing by rate, dates and events only, before any trade is read):** markets of the L
  frame created before 2026-11-01 00:00 UTC, at most 2 per event (the 2 highest rates), the top 40 by rate per day.
  Frozen and committed (set.csv) before their trades are downloaded.
- **Window:** Nov 1 00:00 - Dec 1 00:00 UTC. **Fit** = market-days Nov 1-20; **test** = Nov 21-30 (one third), scored
  once after the fit results and the headline choice are committed.
- **Trades:** `/v2/trades?condition=` taker rows, newest first, until before Nov 1 (at most 80 pages of 1,000 a market;
  a market that hits the cap keeps only its complete days). Each row becomes a YES-equivalent print: a buy (sell) of
  the first outcome at p is a buy (sell) of YES at p; a buy (sell) of the second outcome at q is a sell (buy) of YES at
  1 - q.
- **Reference price (trade-confirmed):** r = (last YES-equivalent taker-buy price + last taker-sell price) / 2, both
  from prints strictly before the moment and within the last 60 minutes; without both, no quotes rest (and no
  reward accrues) until there are.
- **Quotes:** bid = r - d rounded to the nearest tick (ties down), kept only if below r; ask = r + d rounded to the
  nearest tick (ties up), kept only if above r; tick from Gamma (`orderPriceMinTickSize`); prices must lie in
  (0, 1). Size S = the market's rewards min size in shares on each side. Quotes move with r.
- **Fills (queue position assumed last):** a YES-equivalent taker sell printing strictly below my bid fills my whole
  bid at my bid; a taker buy strictly above my ask fills my ask. A filled side is re-posted 60 seconds later. At most
  one fill per side per transaction.
- **Inventory:** position x in YES shares (negative = holding NO). The bid is off while x >= 3S, the ask while
  x <= -3S.
- **Marking:** at each UTC day end x is marked at the day's last YES-equivalent print (a trade-confirmed price; if
  none that day, the previous mark). Daily trading P&L = change in cash + change in marked value. Inventory carries
  over; the final mark is the last print before Dec 1. No market of the set settles inside the window (they are open
  on Dec 1), so settlement is covered by part S.
- **Rewards (modelled):** at each minute of a day, my Q_min from the sides resting then (score from each side's actual
  distance to r, the formula of section 2 including the single-sided rule and the [0.10, 0.90] range judged at r),
  my share = Q_me / (Q_me + Q_others) with Q_others the market's central value from part L; the day's reward = the
  market's rate today x the sum of the minute shares / 1,440. Assumed: today's pool and today's competition held all
  November.
- **Capital per market-day:** K = 4 x S dollars (the quote plus up to 3S of inventory). **Net per market-day** =
  trading P&L + reward. Return per dollar-day R = sum(net) / sum(K); T-bill per dollar-day T = the 13-week rate / 365
  (daily, average over the days used); excess E = R - T.
- **Costs:** maker fee 0, gas 0, rebates 0 (section 2). Nothing else.

## 7. Variants (k = 3, fixed now) and the headline

| Variant | Distance d from r on each side | Score if exact |
|---|---|---|
| V1 near | v / 4 | 0.5625 |
| V2 middle | v / 2 | 0.25 |
| V3 far | 3v / 4 | 0.0625 |

v is each market's max spread. Rounding to the tick can make variants coincide on coarse-tick markets; that is
reported, not fixed. The headline variant = the best fit-period E. All three are scored on the test period.

## 8. The bar, the nulls and what is uncentred

- **Bar (per variant, test period):** E > 0 with P < 0.05 / 3 = 0.0167, P = share of 10,000 resamples of market-days
  (seed 20261201) with E <= 0; **and** it beats the random-entry null below with its uncentred position < 0.0167.
- **Null 1, random entry:** for each market-day, each of the variant's fills is replaced by a buy or a sell (coin
  flip) of the same size at the price of a randomly drawn YES-equivalent print of the same market-day, under the same
  inventory caps and marking; rewards are the variant's own (identical). 1,000 draws (seed 20261201). **Uncentred
  position** = the share of null draws whose test-period total net is at least the variant's. (Rewards are the same in
  both, so this tests the trading leg: spread earned minus adverse selection.)
- **Null 2, T-bills:** T above; the bar.
- **Sensitivities (shown, not judged):** rewards with the optimistic competition; rewards only on days on or after the
  market's current config start date; fills also on prints at my price (queue first).

## 9. Part S (descriptive) and part W (descriptive)

- **S, settlement:** 20 markets drawn at random (seed 20261201) from Gamma markets that closed Nov 1-30, 2026 with
  volume >= $100,000 and a book (blinding filter applied), run through the headline variant's trading leg up to their
  close, inventory paid at the final outcome. Rewards unknown (pools of closed markets are not public); trading leg
  only. Shows what holding inventory into the result costs.
- **W, what real makers earn:** wallets that appear as makers in one page (1,000 most recent rows, `taker_only=false`)
  of each fixed-set market and never as the taker on that page; 100 drawn at random (seed 20261201); each wallet's
  REWARD (and MAKER_REBATE) rows dated Nov 2026 from `/v2/activity`. Reported only as totals and percentiles; no
  address, name or profile is saved in this folder.

## 10. What gets reported

F table with plain verdicts; L: pools, competition, the upper bound for $700 and $2,000 a day (central, optimistic;
3 distances); H: per variant and period, market-days, fills a day, spread captured, mark-to-market (adverse
selection), rewards, net per dollar-day, a year, E, 90% interval, P, null position, sensitivities, and the $700 and
$2,000 accounts in dollars; S and W; comparison with T-bills, holding SPY and BTC, staking SOL (~5% a year) and the
memecoin rule (~-5% a trade); a forward recorder as a sketch only (the owner decides; nothing is built).

## 11. Amendments

| When (UTC) | Change | Why | Before any of its data was read? |
|---|---|---|---|
| Dec 1 ~04:00 | The rewards listing is walked (sorted by rate, highest first) until two pages in a row hold no market with a rate, instead of every page: 9,500 rows read, 8,237 markets with a rate active today, 7,593 after the blinding filter (644 dropped). | The listing holds 20,000+ rows and later pages slow down; the rest carry no reward. | Yes: no price, book or trade had been read (the listing's price fields were saved to scratch, not looked at). |
| Dec 1 ~04:07 | The fixed set (set.csv, 40 markets, $9,209 a day of pools) is frozen as planned. Two of its markets (the Ornn A100 / H100 index ranges for Nov 30) end at the window's end; they stay. No sports game is in it (game markets are created days before the game, so none was created before Nov 1). | Recorded as found. | Yes: frozen before any trade or book was read. |
| Dec 1 ~04:12 | Added part T (descriptive, not judged): the markets that carry the $2,000 central upper bound at d = v/2 (up to 40, by reward in that allocation) get their trades since Nov 17 (or creation) and the part H simulation (V2, trading leg marked at the last print, rewards modelled from the snapshot), to see whether the ceiling survives fills. | The snapshot showed the upper bound (~$1,000-$2,300 a day) comes from thin, mostly short-lived markets (daily weather, esports, mentions, index ranges near their end) that the fixed set cannot contain (it needs markets created before Nov 1). | No for the books (the snapshot had been read); yes for these markets' trades (none read). |
| Dec 1 ~04:13 | Blinding filter widened: markets about listing or delisting a crypto token (e.g. WLFI) and words such as exchange names, tether, USDT, USDC now count as crypto (dropped unless only the four majors are named). 7,554 markets remain (39 more dropped); the live metrics were recomputed; the fixed set is unchanged (checked by rebuilding it). | Two WLFI delisting markets showed up in the first part T list: the first filter missed them. Only their titles and books were seen; no memecoin and nothing about the bot. | No (seen in the part T list); none of their trades was read. |
| Dec 1 ~04:14 | Code fix: the trade feed leaves the token id empty, so the side of each print is read from `outcome_index` (0 = YES). The first fit run had read every print as a NO print (YES and NO prices mixed, -30% a dollar-day); it is void. | A bug, found because the first fit run was impossible (prices bimodal around p and 1 - p). | No: found on the fit period; no test-period result had been computed or read. |
| Dec 1 ~04:16 | Added a fifth sensitivity, shown and not judged: "all day", rewards as if the quote rested every minute of the day at the share it had while the reference was trade-confirmed (a day with no confirmed minute gets the market's average). Headline variant by the plan's rule: **V2** (fit E +15.8% a year, P 0.34; fit_choice.json). | The fit showed the trade-confirmed reference exists only ~23% of minutes, so the registered model credits rewards for under a quarter of the day; a real maker would quote from the live book all day. | No: added after the fit results were read; before any test-period result was read. |
| Dec 1 ~04:22 | Part S details: closed markets listed one end-day at a time (Gamma refuses offsets past ~2,000): 6,294 listed, 5,725 eligible after the blinding filter and a clean result; each is simulated over the 30 days before its close (or from its first trade). SPY from one Yahoo chart request (stooq.com answered with a browser check and was not used). | Mechanics. | Yes: before any part S trade was read. |
| Dec 1 ~05:05 | Second snapshot taken at 05:00-05:02 (53 minutes after the first, not ~3 hours), to finish within the session; compared in compare.json. Added part S2 (descriptive, not judged): 10 city/kind pairs drawn at random (seed 20261201) from today's daily-temperature reward markets; their markets for Nov 27-29 with volume >= $1,000 and a clean result (170, partS2_set.csv); the V2 trading leg from creation to the result, against a modelled reward = the median, over today's markets of the same city and kind, of pool x the share of one min-size quote at v/2 (snapshot 1, central), for every day of the market's life. | Daily temperature markets are the largest slice of the paper ceiling, the second snapshot showed their empty books persist, and part T could not see their results. | No for the books; yes for these markets' trades (none read). |
| Dec 1 ~04:25 | Part W also reads the public maker tier of the 100 sampled wallets (one request) and the dates of their rebate payouts. | Part W showed small makers receiving rebates in November, against the docs' $200,000 rule. | No: after part W's payouts were read. |
