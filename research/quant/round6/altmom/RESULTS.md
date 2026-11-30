# Crypto momentum, altcoin season and new Binance listings: results (Nov 30, 2026)

## The answer

1. **No. None of the 5 rules beat just holding BTC** on the 3 years they weren't tuned on (Dec 2023 - Nov 2026).
   Holding BTC turned $2,000 into **$2,994** (+14% a year). Nothing passed the bar fixed in advance (P < 0.01).
2. **Buying the coins that rose most lost almost everything.** The top 20 coins by 4-week rise, swapped weekly:
   $2,000 became **$58** (-69% a year). Random coins from the same list lost too (-57% a year): the whole altcoin
   market fell (an equal mix of all liquid coins: -55% a year). Chasing winners made it worse, not better. Buying
   the biggest losers instead was worse still (-75% a year).
3. **New Binance listings lose money for anyone who isn't first.** Buying about an hour after trading opens and
   holding a week lost **12.5% a trade** on average (median -24%; 172 listings). That's worse than the memecoin
   bot (~-5% a trade). The "listing pop" happens in the first minutes: from the very first trade the coin was up a
   median 111% the next day, but nobody can count on buying that first trade.
4. **One near miss: hold BTC only when it's higher than 4 weeks ago, otherwise sit in cash.** $2,000 became
   **$3,539** (+21% a year vs +14%) with half the worst drop (-25% vs -52%). But P = 0.39 (the bar was 0.01): 3
   years can't tell this from luck. Since 2018 it made +41% a year vs +18% for BTC, mostly by sitting out the 2018
   and 2022 crashes. A known idea, not a proven edge.
5. **"Altcoin season" switching (BTC or 10 big alts) lost 6% a year.** Holding SOL made +4% a year (~+9% with
   ~5% staking): $2,000 became ~$2,615.

**What it means for the owner:** the famous crypto momentum papers measured a real effect in 2014-2018, and the
long-short version still shows a small edge before costs. But a beginner can only buy (not short), and in the
last 3 years the coins you could buy mostly fell, while weekly swapping cost 13-24% a year. New listings are a
race won in the first minutes by faster traders; an hour later the price is already too high. Holding BTC (or SOL
and staking it) stayed the simple winner, again, as in all five earlier tests.

**Next action for you: none.**

## The verdict and the key numbers

| Scored years (Dec 3, 2023 - Nov 29, 2026, 156 weeks) | Yearly | Worst drop | $2,000 becomes | Traded a week (buys+sells) | Costs a year | P vs BTC | P vs random | Pass? |
|---|---|---|---|---|---|---|---|---|
| Hold BTC | +14.4% | -52% | $2,994 | - | - | - | - | benchmark |
| Hold SOL (staking ~5% a year on top) | +4.2% (~+9%) | -74% | $2,260 (~$2,615) | - | - | - | - | benchmark |
| Equal mix of all eligible coins (median 99) | -54.9% | -95% | $185 | 22% | 4.5% | 1.000 | - | null |
| 1. Momentum: top 20 by 4-week rise | -69.4% | -99% | $58 | 83% | 12.7% | 1.000 | 0.998 | no |
| 2. BTC only when up over 4 weeks, else cash | +21.0% | -25% | $3,539 | 27% | 2.1% | 0.388 | 0.106 | no |
| 3. Reversal: 20 biggest 1-week losers | -74.9% | -99% | $32 | 152% | 24.1% | 1.000 | 1.000 | no |
| 4. Altcoin season: BTC or 10 big alts by 2-week strength | -6.2% | -69% | $1,651 | 75% | 6.3% | 0.897 | 0.552 | no |
| 5. New listings: buy at day 2's close, sell a day later (per trade) | -0.3% a trade (median -1.9%) | - | $100 a listing: -$51 (BTC: +$30) | 172 trades, ~61 a year | 0.3-1.2% a trade | 0.987 | 0.856 | no |

Each rule's settings were picked on 2018-2023 (`frozen.json`, committed before the scored years were computed).
P is the chance that luck alone would look this good; the bar was below 0.01 against BTC AND against random picks.

**Without the best 1% of weeks** (the 2 best weeks of 156): BTC -0.2% a year, the BTC trend rule +7.6%, momentum
-75%, reversal -80%, altcoin season -19%. Crypto returns hang on a few huge weeks.

## How it was done

- **Question:** does buying the coins that rose most lately (momentum), or buying a coin the day Binance lists it,
  end with more money than just holding BTC (or SOL), after fees and slippage, on years the rule was not tuned on?
- **Plan first:** `PLAN.md` was committed (1fbf681) before any price was downloaded: the rules, the 39 variants,
  costs, nulls, time split and the bar. Changes after that are in its Amendments table.
- **Data:** daily candles for every Binance USDT spot pair ever listed: 790 pairs, the list taken from
  data.binance.vision's file folders plus Binance's public exchangeInfo (which keeps delisted pairs). Prices from
  Binance's public klines API; one random month of 20 pairs matched data.binance.vision's zip files candle for
  candle (613 days, 0 differences, `crosscheck.json`). Hourly candles for BTC and for each new listing's first day.
  No account, key or login; about one request a second.
- **Universe:** 586 coins, after removing stablecoins and fiat (29 pairs), leveraged tokens (50), wrapped or staked
  tokens (4), tokenized stocks (120, all listed from June 2026) and PUMP (pump.fun's own token: the brief says to open
  nothing about pump.fun; its file was deleted unread).
- **Survivorship:** 195 of the 586 coins were delisted by Nov 29, 2026 (2 in 2018, 2 in 2019, 6 in 2020, 3 in 2021,
  24 in 2022, 14 in 2023, 40 in 2024, 51 in 2025, 53 in 2026). Their full histories are still in both sources, so
  dead coins are in the test: a held coin that gets delisted is sold at its last price at the worst slippage.
  Five same-symbol redenominations (BNX, COCOS, DREP, QUICK, SUN: a 100x-1000x price change after a 4-6 day halt)
  split the history so no fake jump enters a return (`jumps.json`). LUNA's real crash (May 2022) is kept.
- **Blinding:** every pair whose first Binance day is on or after Oct 17, 2026 is excluded. In practice no crypto
  pair started in that window (only tokenized stocks did). Nothing about pump.fun or the owner's bot was opened.
- **Eligible each week:** at least 35 days of trading and a median daily volume of $5M+ over the last 30 days:
  4 to 198 coins a week in the fit years (median 42), 29 to 257 in the scored years (median 99).
- **Costs per trade side:** 0.10% fee plus slippage by volume (0.05% at $100M+ a day, 0.10% at $20-100M, 0.25% at
  $5-20M, 0.50% below that or when forced out); 0.50% for buying a new listing in its first hour. Cash earns 0.
- **Weeks** run Monday 00:00 UTC to Monday; signals use Sunday's close and trades happen at that price.
- **Time split:** settings chosen on Jan 2018 - Nov 2023 (309 weeks; 234 listings) by the highest compounded return
  after costs (listings: the best average vs BTC); frozen in `frozen.json` (commit ab2bfee); then the scored years
  Dec 2023 - Nov 2026 (156 weeks; 172 listings) were computed once, for all 39 variants.
- **Nulls:** holding BTC; 1,000 random portfolios with the same number of coins and the same number of swaps a week
  from the same eligible coins (for the BTC-or-cash and BTC-or-alts rules: the same number of weeks in, shuffled);
  an equal mix of all eligible coins. For listings: the average eligible coin bought and sold on the same days.
- **The bar:** 5 frozen rules, so P < 0.05/5 = 0.01 against holding BTC and against the random null, both on the
  scored years. P from a block bootstrap of the weekly differences (4-week blocks, 10,000 draws); for listings,
  resampling whole listing months.

## The five rules and their sources

| # | Rule tested (long only) | Source | Variants (fit years pick one) |
|---|---|---|---|
| 1 | Each week hold the top N coins by past L-week return | Liu, Tsyvinski & Wu (2022), Journal of Finance: 1-4 week momentum, top-minus-bottom fifth +2.5% to +4.1% a week in 2014-2018 | N 5/10/20 x L 1/2/3/4 weeks (12) |
| 2 | Hold a coin only when its own past L-week return is positive (BTC alone, or every eligible coin) | Liu & Tsyvinski (2021), Review of Financial Studies: BTC's week predicts the next 1-4 weeks | 2 x L 1-4 (8) |
| 3 | Buy the N biggest recent losers | Zaremba et al. (2021), IRFA; Bianchi, Babiak & Dickerson (2022): 1-day reversal, mostly in illiquid coins | 1 day or 1 week x N 5/10/20 (6) |
| 4 | Hold 10 big alts instead of BTC when they are stronger (past L weeks), or by the Altcoin Season Index (75% of top-50 alts beat BTC over 90 days) | Blockchaincenter's index (practitioner rule) | L 1/2/4/13, index (5) |
| 5 | Buy a coin on its first Binance spot day (USDT), sell h days later | Li, Luo, Wang & Wei (2024), SSRN: Binance listings +22.7% on the announcement day (2017-2021) | entry an hour in / day-1 close / day-2 close x h 1/7/30 days (9) |

## Results: every variant

Fit = Jan 2018 - Nov 2023 (choosing); scored = Dec 2023 - Nov 2026 (held out, run once). "Traded a week" counts buys
plus sells as a share of the money. Full tables, benchmarks and the long-short context: `TABLES.md`.

| Variant | Fit yearly | Scored yearly | Scored worst drop | $2,000 becomes | Traded a week | Costs a year | P vs BTC | P vs random |
|---|---|---|---|---|---|---|---|---|
| xs_N5_L1 | -41% | -74% | -99% | $36 | 175% | 26.2% | 1.000 | 0.809 |
| xs_N5_L2 | -42% | -77% | -99% | $26 | 138% | 20.8% | 1.000 | 0.909 |
| xs_N5_L3 | -20% | -88% | -100% | $3 | 124% | 18.9% | 1.000 | 1.000 |
| xs_N5_L4 | -9% | -87% | -100% | $5 | 109% | 16.8% | 1.000 | 0.998 |
| xs_N10_L1 | -22% | -58% | -96% | $150 | 162% | 24.2% | 1.000 | 0.210 |
| xs_N10_L2 | -19% | -72% | -99% | $46 | 124% | 18.7% | 1.000 | 0.944 |
| xs_N10_L3 | -18% | -80% | -100% | $15 | 108% | 16.3% | 1.000 | 1.000 |
| xs_N10_L4 | -10% | -77% | -99% | $26 | 95% | 14.4% | 1.000 | 0.997 |
| xs_N20_L1 | -5% | -60% | -97% | $126 | 145% | 21.8% | 1.000 | 0.299 |
| xs_N20_L2 | -7% | -56% | -96% | $167 | 106% | 16.1% | 1.000 | 0.286 |
| xs_N20_L3 | -5% | -67% | -98% | $70 | 92% | 13.9% | 1.000 | 0.980 |
| xs_N20_L4 **(pick)** | +4% | -69% | -99% | $58 | 83% | 12.7% | 1.000 | 0.998 |
| ts_btc_L1 | +10% | +10% | -28% | $2,649 | 53% | 4.1% | 0.577 | 0.304 |
| ts_btc_L2 | +38% | +13% | -39% | $2,904 | 32% | 2.5% | 0.521 | 0.240 |
| ts_btc_L3 | +38% | +19% | -32% | $3,366 | 28% | 2.2% | 0.423 | 0.152 |
| ts_btc_L4 **(pick)** | +53% | +21% | -25% | $3,539 | 27% | 2.1% | 0.388 | 0.106 |
| ts_pool_L1 | +22% | -23% | -71% | $912 | 53% | 8.4% | 0.966 | 0.014 |
| ts_pool_L2 | +37% | -20% | -71% | $1,037 | 39% | 6.1% | 0.932 | 0.539 |
| ts_pool_L3 | +32% | -30% | -79% | $700 | 33% | 5.3% | 0.982 | 0.748 |
| ts_pool_L4 | +31% | -19% | -69% | $1,079 | 30% | 4.7% | 0.943 | 0.829 |
| rev_d1_N5 | -95% | -99% | -100% | $0 | 1196% | 182.8% | 1.000 | 1.000 |
| rev_d1_N10 | -91% | -96% | -100% | $0 | 1138% | 172.7% | 1.000 | 1.000 |
| rev_d1_N20 | -86% | -93% | -100% | $1 | 1020% | 153.8% | 1.000 | 0.983 |
| rev_w1_N5 | -59% | -92% | -100% | $1 | 174% | 27.4% | 1.000 | 1.000 |
| rev_w1_N10 | -54% | -82% | -100% | $12 | 167% | 26.6% | 1.000 | 1.000 |
| rev_w1_N20 **(pick)** | -42% | -75% | -99% | $32 | 152% | 24.1% | 1.000 | 1.000 |
| alt_L1 | -3% | -13% | -69% | $1,298 | 106% | 8.7% | 0.978 | 0.789 |
| alt_L2 **(pick)** | +13% | -6% | -69% | $1,651 | 75% | 6.3% | 0.897 | 0.552 |
| alt_L4 | +3% | -3% | -60% | $1,829 | 51% | 4.2% | 0.852 | 0.525 |
| alt_L13 | -2% | -6% | -74% | $1,658 | 37% | 3.1% | 0.867 | 0.564 |
| alt_index | -16% | -23% | -75% | $902 | 16% | 1.3% | 0.996 | 0.987 |

Benchmarks: BTC +19.7% a year in the fit years (worst drop -80%), +14.4% in the scored years. The equal mix of all
eligible coins: -8.0% and -54.9%. The 10-alt basket held all the time: -16.9% and -9.2%.

**New listings** (406 listings: 580 USDT pairs started in 2018 - Oct 16, 2026; 138 were coins already trading on
Binance in another pair and 36 were renames or swaps such as MATIC to POL, `renames.json`):

| Variant | Trades (fit / scored) | Fit: mean log vs BTC | Scored: mean return | Median | BTC same days | Beat BTC | P vs BTC | P vs pool |
|---|---|---|---|---|---|---|---|---|
| nl_h1_h1 (an hour in, 1 day) | 234 / 172 | -0.153 | -6.2% | -11.9% | +0.1% | 27% | 1.000 | 1.000 |
| nl_h1_h7 | 234 / 172 | -0.275 | -12.5% | -23.6% | +0.8% | 23% | 1.000 | 1.000 |
| nl_h1_h30 | 234 / 172 | -0.382 | -19.7% | -36.8% | +1.7% | 21% | 1.000 | 1.000 |
| nl_c1_h1 (day-1 close) | 234 / 172 | -0.077 | -2.8% | -6.5% | +0.1% | 29% | 0.998 | 0.988 |
| nl_c1_h7 | 234 / 172 | -0.199 | -9.5% | -17.6% | +0.8% | 23% | 1.000 | 1.000 |
| nl_c1_h30 | 234 / 172 | -0.306 | -15.9% | -32.8% | +1.7% | 20% | 1.000 | 1.000 |
| nl_c2_h1 **(pick)** (day-2 close) | 234 / 172 | -0.058 | -0.3% | -1.9% | +0.2% | 41% | 0.987 | 0.856 |
| nl_c2_h7 | 234 / 172 | -0.138 | -8.7% | -16.1% | +0.7% | 23% | 1.000 | 1.000 |
| nl_c2_h30 | 234 / 172 | -0.240 | -16.6% | -31.3% | +1.7% | 18% | 1.000 | 1.000 |

Context, not a rule anyone can follow: from the very first trade of the first day to the next day's close, the
median listing was up 111% in the scored years (90% up) and 20% in the fit years (68% up). One hour later the
same trade was down a median 12% (scored) and 14% (fit). The paper's +22.7% is measured from the announcement,
on other exchanges, before Binance trading even starts.

**The long-short version (context only; a beginner can't easily short):** top fifth minus bottom fifth by past 1
week made +1.1% a week before costs in the scored years (P 0.016), +0.16% after costs (P 0.38). By 3-4 weeks it was
gone even before costs. In the fit years: +1.1% to +1.6% a week before costs (P 0.005-0.04), +0.4% to +1.0% after
(P 0.06-0.25). The edge the papers found still shows faintly before costs; after costs it is too small to
be sure of, and it needs shorting.

## Calendar years and the years after each paper

One continuous run, Jan 2018 - Nov 2026 (the frozen picks):

| Year | Hold BTC | Hold SOL | Equal mix, all coins | Momentum top 20 | BTC trend rule | Reversal | Altcoin season |
|---|---|---|---|---|---|---|---|
| 2018 | -71% | | -77% | -66% | -56% | -86% | -65% |
| 2019 | +85% | | -6% | +9% | +53% | -32% | +87% |
| 2020 | +348% | -36% (from Aug) | +136% | +242% | +336% | +15% | +388% |
| 2021 | +43% | +7,997% | +488% | +728% | +135% | +186% | +69% |
| 2022 | -65% | -94% | -86% | -90% | -23% | -90% | -78% |
| 2023 | +154% | +918% | +75% | +62% | +146% | +63% | +106% |
| 2024 | +133% | +110% | +4% | -40% | +69% | -27% | +57% |
| 2025 | -7% | -37% | -80% | -85% | +7% | -93% | -9% |
| 2026 (to Nov 29) | -35% | -47% | -64% | -75% | -7% | -73% | -52% |
| All, a year | +18.0% | | -27.5% | -30.8% | +41.3% | | +6.3% |

Momentum and altcoin rules had great years (2020-2021, when everything rose) and lost them back. After each paper
came out:

- Liu & Tsyvinski (working paper Aug 2018 / journal June 2021): the BTC trend rule made +51.9% / +30.5% a year vs
  BTC +29.4% / +9.8%; P vs BTC 0.12 / 0.13, vs random 0.002 / 0.007. Better than random timing, not reliably better
  than holding.
- Liu, Tsyvinski & Wu (May 2019 / April 2022): top-20 momentum -32% / -66% a year vs BTC +36% / +6%.
- Zaremba et al. (Nov 2021): buying the losers -71% a year vs BTC -0.5%.
- Li et al. (Feb 2024): the day-2 listing trade -0.8% a trade (161 trades), 2.7% behind BTC (P 0.999).

**Robustness (scored years, frozen picks):** trading a day later: BTC trend rule +11.2% a year (P 0.52), altcoin
season +7.1% (P 0.62), momentum -69%, reversal -75%. Double costs: BTC trend +18.5% (P 0.43), altcoin season -12%,
momentum -73%, reversal -80%, listings -0.7% a trade. Nothing changes the verdict; the trend rule's lead over BTC
shrinks by half if you trade a day late.

## Compared with the other options

- **Holding BTC:** +14% a year in the scored years ($2,000 to $2,994), +18% a year since 2018. Worst drop -52%.
- **Holding SOL and staking it (~5% a year):** SOL +4% a year in the scored years, so ~+9% with staking ($2,000 to
  ~$2,615). The owner already holds SOL.
- **The memecoin rule:** about -5% a trade. Buying new Binance listings an hour in and holding a week was worse
  (-12.5% a trade). The least-bad listing trade (day-2 close, one day) was about break-even (-0.3%), i.e. no edge.
- **Momentum, reversal, altcoin season:** all lost money in the scored years, most of it to a falling altcoin
  market plus 6-25% a year of trading costs.

## What it would take in practice ($700-$2,000, no country assumed)

- **Momentum (top 20, weekly):** about 20 buys and sells every Monday (83% of the money traded a week), ~1 hour a
  week, ~13% a year in fees and slippage. With $700, $35 a coin: many small top-up trades fall under Binance's $5
  minimum order and would be skipped. Every sale may be taxable where you live.
- **BTC trend rule:** one check a week (is BTC above its price 4 weeks ago?), ~14 trades a year, ~2% a year in
  costs. Easy to run on any exchange, but the test says its lead over holding BTC could be luck.
- **New listings:** you need to be on Binance (not open to residents of every country), watch its announcements
  and buy within the hour. The data says you'd lose.
- All of it needs an exchange account; nothing here was opened or traded.

## Honesty: variants, and what was seen when

- 39 variants in all (12 + 8 + 6 + 5 + 9), one picked per rule on the fit years: k = 5. Every variant is reported.
- **Before the plan (commit 1fbf681):** symbol names, file months, exchangeInfo, and whether the API serves
  delisted pairs (dates only). No price.
- **After the plan, before the fit run:** prices downloaded; amendments logged in PLAN.md: PUMP left out (before any
  of its data was read); a redenomination check that read only the 6 day-over-day moves beyond 20x; renames decided
  from names, dates and the entry price (no listing's return read).
- **Fit run, then frozen picks (commit ab2bfee), then the scored years run once, then the context runs.** No
  setting was changed after the scored years were seen.
- Two small departures from the plan's wording: the fit run's turnover field was renamed (buys plus sells; no
  number changed), and the "random null" for the BTC-or-cash and BTC-or-alts rules shuffles which weeks are in (as
  the plan says), since there is no pool to pick from.

## Limits

- **Three scored years is short**, and they were bad for altcoins (an equal mix of liquid coins lost 55% a year).
  In a strong alt market (2020-2021) momentum and altcoin rules looked great. The test answers "did it work in the
  last 3 years", not "can it ever work".
- Binance prices only; the papers used CoinMarketCap's whole market, value-weighted. Our coins are the ones Binance
  chose to list, often after they had already risen.
- Slippage is a model by volume, not a measured order book. Cash earns nothing (a yield on idle USDT would help the
  rules that sit in cash, mostly the BTC trend rule). Taxes are not modelled.
- Survivorship is handled for every pair still in Binance's own records; a pair missing from both sources could not
  be priced (none was found missing in the spot checks, but this can't be proven).
- Renames and swaps among new listings were judged by hand; a few may be misjudged either way.

## Sources

- Liu, Y., Tsyvinski, A. & Wu, X. (2022). Common Risk Factors in Cryptocurrency. Journal of Finance 77(2), 1133-1177.
  NBER WP 25882: https://www.nber.org/papers/w25882
- Liu, Y. & Tsyvinski, A. (2021). Risks and Returns of Cryptocurrency. Review of Financial Studies 34(6), 2689-2727.
  NBER WP 24877: https://www.nber.org/papers/w24877
- Zaremba, A., Bilgin, M. H., Long, H., Mercik, A. & Szczygielski, J. J. (2021). Up or down? Short-term reversal,
  momentum, and liquidity effects in cryptocurrency markets. International Review of Financial Analysis 78, 101908.
  https://ideas.repec.org/a/eee/finana/v78y2021ics1057521921002349.html
- Bianchi, D., Babiak, M. & Dickerson, A. (2022). Trading volume and liquidity provision in cryptocurrency markets.
  Sveriges Riksbank WP 413: https://www.riksbank.se/globalassets/media/rapporter/working-papers/2022/no.-413-trading-volume-and-liquidity-provision-in-cryptocurreny-markets.pdf
- Li, J., Luo, M., Wang, M. & Wei, Z. (2024). Cryptocurrency Listings on Cryptocurrency Exchanges. SSRN 4715718:
  https://ssrn.com/abstract=4715718 (extended abstract, AFT 2025:
  https://drops.dagstuhl.de/storage/00lipics/lipics-vol354-aft2025/html/LIPIcs.AFT.2025.11/LIPIcs.AFT.2025.11.html)
- Altcoin Season Index: https://www.blockchaincenter.net/en/altcoin-season-index/
- Data: https://data.binance.vision (file listing, cross-check) and https://data-api.binance.vision/api/v3 (klines,
  exchangeInfo), public and keyless.

## Files and rerun

In `research/quant/round6/altmom/`: `PLAN.md` (plan and amendments), `RESULTS.md` (this), `TABLES.md` (every
variant, both periods, context), `frozen.json` (the five picks), `results_fit.json`, `results_scored.json`,
`results_context.json`, `listing_trades_fit.csv` and `listing_trades_scored.csv` (every listing trade),
`renames.json`, `universe_counts.txt`, `crosscheck.json`, `data_checks.json`, `jumps.json`; scripts `common.py`,
`universe.py`, `list_symbols.py`, `fetch_klines.py`, `prepare.py`, `study.py`, `report.py`, `selftest.py`.

Rerun (Python with `-I`; downloads go to the scratchpad folder set in `common.py` or `ALTMOM_SCRATCH`; ~2.5 hours of
downloads at one request a second, ~10 minutes of computing):

```
python -I selftest.py
python -I list_symbols.py
python -I fetch_klines.py plan
python -I fetch_klines.py daily
python -I fetch_klines.py crosscheck
python -I fetch_klines.py firstdays
python -I prepare.py panel
python -I prepare.py crosscheck
python -I prepare.py jumps
python -I prepare.py candidates
python -I fetch_klines.py hourly
python -I prepare.py firsthour
python -I study.py --period fit
python -I study.py --freeze
python -I study.py --period scored
python -I study.py --context
python -I report.py
```
