# Beyond memecoins: steady yields a small Solana bot could earn (round 4, Nov 26 2026)

## The answer

1. **Staking is the bar, and nothing beat it once risk is counted.** A big liquid staking token (JitoSOL) earned
   **6.7% a year** over the last two years: 7.9% in year 1, 5.5% in year 2, 4.8% a year now. On 10 SOL that is about
   **+0.67 SOL a year** (0.55 in the bad year, ~0.48 at today's rate). It never had a losing day or month. Risk: low
   (the staking contract failing, or a short price dip if you must sell in a hurry).
2. **Lending is worse than staking for SOL and only so-so for dollars.** Lending SOL on Kamino earned **5.4% a year**
   (0.54 SOL on 10 SOL), less than staking with more risk. A 2x "loop" (borrow SOL against JitoSOL) earned **5.8%**:
   also less than plain staking, because borrowing SOL cost more than staking paid in 19 of 25 months. Lending USDC
   earned **5.2% a year in dollars** (6.5%, then 4.0%), about $37 a year on 10 SOL's worth (~$705 today).
3. **The carry trade (hold SOL, short the same SOL on a perp exchange) is a dollar position, not a SOL yield.** At a
   Solana venue's costs it earned **8.2% a year in dollars** (about $58 a year on $705): 13.0% in the hot first year,
   **3.8% in year 2, less than plain USDC lending (4.0%)**. Shorts paid funding in 8 of 25 months, and a thinner safety
   margin would have been **liquidated** by SOL's +28% day (Mar 2, 2025). The biggest Solana perp venue, **Drift, was
   hacked for ~$285M on Apr 1, 2026**: anyone running this trade there lost their deposit. Risk: high for a beginner.
4. **Nothing else checked survives fees:** gaps in funding between venues (+0.3% a year after fees) and LST discounts
   (the Oct 26 study). Jupiter Perps can't do the trade at all: shorts pay a fee there instead of collecting funding.
5. **Recommendation: if you want idle SOL to earn something, stake it (JitoSOL or another big one, ~10 minutes, once),
   and don't build anything.** No paper test is worth running now. Rerun this study monthly (about 10 minutes) and
   reopen the carry trade only if the conditions in section 9 come true.

Next action for you: none. Staking any idle SOL is optional and your call; it is not something the bot needs.

V = computed here from raw history I downloaded and checked; C = the venue's or a website's own claim;
R = reported in the news. Year 1 = Nov 1 2024 - Oct 31 2025; year 2 = Nov 1 2025 - Nov 26 2026.

## 1. The comparison table

"After costs" includes entry and exit and, for the carry trade, every margin transfer. Returns are in each
strategy's own money: SOL strategies in SOL, dollar strategies in US$.

| Strategy | In | 2-year average, a year | Year 1 | Year 2 | Worst 12 months in a row | Now (last 30-90 days) | Losing months | Worst month | On 10 SOL, a year | What can go wrong | Owner's time |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **JitoSOL (staking)** (V) | SOL | **6.7%** | 7.9% | 5.5% | 5.5% | 4.8% | **0 of 25** | +0.4% (a month) | **+0.67 SOL** (0.48 at today's rate) | the stake pool's contract; a short price discount in a panic (redeemable at value for 0.1%); yields keep falling as inflation is cut | 10 min once |
| mSOL, INF, jupSOL (V, a trend fit: +-0.5) | SOL | 6.9 / 8.0 / 7.3% | 8.5 / 10.5 / 9.2% | 6.0 / 6.1 / 6.0% | - | C: 4.7 / 5.3 / 5.2% | - | - | +0.69 / 0.80 / 0.73 SOL | the same | 10 min once |
| Kamino SOL lending (V) | SOL | 5.4% | 5.7% | 5.0% | 4.9% | 4.1% | 0 of 25 | +0.3% | +0.54 SOL | everything staking has, plus the lender's contract, bad debt, withdrawals stuck when 96% is lent out (Jul 8 2026) | 15 min once |
| 2x JitoSOL loop on Kamino (V) | SOL | 5.8% | 7.7% | 3.9% | 3.9% | - | 0 of 25 (behind staking in 20) | +0.0% | +0.58 SOL | SOL borrow spikes (27% a year on Jul 8 2026); a JitoSOL depeg near 45% liquidates it | 30 min, then watch |
| **Kamino USDC lending** (V) | US$ | **5.2%** | 6.5% | 4.0% | 3.9% | 4.5% | 0 of 25 | +0.1% | +$37 (10 SOL's worth, $705) | the contract; bad debt; USDC losing its peg; 51 days above 95% lent out | 15 min once, plus selling SOL |
| **Carry trade, Solana venue** (V: Hyperliquid's funding at Pacifica's costs, JitoSOL long) | US$ | **8.2%** | 13.0% | **3.8%** | 3.2% | funding 5.5-7% a year | 3 of 25 | **-0.66%** (Feb 2026) | +$58 (+$27 in year 2) | **the venue failing (Drift, Apr 2026)**; liquidation on a SOL spike; funding negative for months; two platforms' risks at once | a bot, hourly checks, alerts; hours to set up |
| Carry, all of it on the venue as collateral (V, Drift-style) | US$ | 10.3% | 22.1% | 4.6% | 1.7% | - | 9 of 25 | -1.76% | +$72 | **the whole stake** is on the venue: this is what Drift's users lost | as above |
| Carry, plain SOL long (no staking) (V) | US$ | 3.9% | 7.6% | 0.5% | -0.1% | - | 8 of 25 | -0.93% | +$27 | as above, for half the pay | as above |
| Cross-venue funding gap (V) | US$ | +0.3% a year after fees (Pacifica vs Hyperliquid) | - | - | - | - | - | - | ~$2 | two leveraged positions on two venues | not worth it |
| Jupiter Perps short (C, docs) | US$ | negative by design | - | - | - | shorts pay ~0.0016% an hour (~14% a year, the docs' example) | - | - | - | it costs you instead of paying | - |

**What the table says, in plain words.**
- In SOL, staking beat every SOL alternative in every year, with the least risk.
- In dollars, the carry trade beat USDC lending by 3 points a year on average, but all of that came from the first
  year (a hot market: funding 44% a year in Nov 2024). In year 2 it earned less than USDC lending, with far more risk.
- The carry trade's extra ~$20 a year on 10 SOL (nothing in year 2) is small next to one venue failure. Drift's took
  every deposit. With a third of the stake on a venue, that is about 2.5 years of the whole trade's pay at year-1 rates
  and 9 years at year-2 rates, gone in a day.
- SOL fell from $169 to $70 (-58%) over these two years. In SOL, any dollar strategy looks huge, and in dollars,
  staking looks terrible. That is SOL's price, not the strategies. Choosing dollars or SOL is a separate decision.

## 2. Staking (liquid staking tokens)

**How it works.** You swap SOL for an LST such as JitoSOL (on Jupiter, in under a minute). The LST's pool stakes the
SOL with many validators, and each JitoSOL slowly becomes worth more SOL. You can swap back any time (Jupiter: under
1 bp a round trip at 10 SOL, research/BEYOND_MEMECOINS_OCT26.md), or redeem at the pool's value for 0.1%.

**JitoSOL, realized (V).** From Jito's daily pool lamports and token supply. Checked against the chain today: the
stake pool account reads 1.313534 SOL per JitoSOL, the same as Jito's API to 6 digits.

| | Year 1 | Year 2 | 2 years | Worst / median / best 12 months (13 windows) | Last 90 days |
|---|---|---|---|---|---|
| JitoSOL, SOL earned a year | 7.92% | 5.50% | 6.66% | 5.53% / 6.46% / 7.93% | 4.80% |

- Month by month it fell steadily, from 9-10% a year (late 2024) to 4.7-4.8% (Oct-Nov 2026). It had no losing day in
  753 days. Jito's own claimed APY matched the realized figure within 0.7 points in every month, and within 0.1 in a
  typical month (lst_monthly.csv).
- **Why it fell:** Solana's inflation is cut 15% every year by design, and more SOL is staked. Validators voted on
  faster cuts in 2026; sources disagree on which passed. Projections put the nominal yield at ~3-5% next year (R:
  [Galaxy](https://www.galaxy.com/insights/research/solana-inflation-0411-crypto-simd),
  [21Shares](https://21shares.com/en-us/insights/solana-simd-550-simd-553-staking-yield),
  [Pine Analytics](https://pineanalytics.substack.com/p/understanding-simd-0411)). Plan on ~4-5%, not 6.7%.
- **What staking really does:** most of it only keeps your share of SOL from being diluted by new issuance (~4%
  inflation now, R: Pine Analytics). It is the cost of not losing ground, not free money.

**Other LSTs (V, less precise).** No free daily pool-value history was found for mSOL, INF or jupSOL. Their yields
come from DefiLlama's daily prices: the slope of log(LST price / SOL price) over each year, with outliers dropped.
The same fit on JitoSOL gave 8.2% / 5.5% against the exact 7.9% / 5.5%, so expect about +-0.5 points.

| | Year 1 | Year 2 | 2 years | Today's claim (C, DefiLlama) |
|---|---|---|---|---|
| mSOL (Marinade) | 8.5% | 6.0% | 6.9% | 4.7% |
| INF (Sanctum) | 10.5% | 6.1% | 8.0% | 5.3% |
| jupSOL (Jupiter) | 9.2% | 6.0% | 7.3% | 5.2% |

All the big LSTs land within about a point of each other. INF looked highest, but its number is the least certain.
Marinade's API reads 1.4203 SOL per mSOL today.

**Risks.** A bug in the stake-pool program (SPL stake pool, years in use); the market price dipping below value in a
panic (you can redeem at value for 0.1%, or wait an epoch); Solana has never slashed stakers. Native staking from a
wallet app skips the LST contract but locks the SOL for ~2 days to unstake.

## 3. The carry trade: hold SOL, short SOL perps, collect funding

**How it works.** A perpetual future tracks SOL's price. Every hour, the side that is more crowded pays the other
"funding". When more people bet on SOL going up, longs pay shorts. Holding 1 SOL and shorting 1 SOL perp cancels
SOL's price, so you hold dollars that collect the funding. If the long leg is JitoSOL, you also keep its staking yield.

### 3.1 Funding history (V: every hour or 8-hour payment, downloaded and averaged; + = shorts are paid)

| Venue (what it is) | History I could get | Mean, % a year | Year 1 | Year 2 | Last 90 days | Hours shorts paid | Months negative | Worst month |
|---|---|---|---|---|---|---|---|---|
| Hyperliquid (own chain, the cross-check) | Nov 1 2024 - Nov 26 2026, every hour (18,141 of 18,141) | **5.8** | **11.0** | **0.9** | 5.5 | 27% | 8 of 25 | -17.6 (Feb 2026) |
| Pacifica (order book, settles on Solana) | Jun 2 2025 - Nov 26 2026 (99.9% of hours) | 3.2 | - | 1.1 | 7.2 | 27% | 6 of 18 | -12.8 (Feb 2026) |
| Velocity (Drift relaunched after the hack) | Jul 6 - Nov 26 2026 (99% of hours) | 10.6 | - | - | 25.7 | 22% | 1 of 5 | -49.7 (Jul 2026) |
| Binance (centralized, cross-check only) | Nov 1 2024 - Oct 31 2026, every 8 h | 1.1 | 2.5 | -0.3 | 4.0 | 40% | 9 of 24 | -13.4 (Feb 2026) |
| OKX (centralized, cross-check only) | Aug 26 - Nov 26 2026 (its API keeps 3 months) | 2.5 | - | - | 2.4 | 34% | 1 of 4 | -0.1 |
| Jupiter Perps (C, docs) | no funding: shorts pay an hourly borrow fee (~0.0016% an hour in the docs' example) and 0.06% to open and close | negative | | | | | | |

- **Where they overlap, Pacifica matched Hyperliquid:** 3.21% vs 3.12% a year over 542 days, daily correlation 0.71.
  That is why the two-year estimate uses Hyperliquid's funding at a Solana venue's costs.
- **Velocity is different:** 10.7% vs Hyperliquid's 6.0% over the same 143 days, correlation 0.21. Its thin market
  ($2k-11k a day of SOL trading in two reads on Nov 26) mostly sits at the default rate, with wild months (Jul -50%,
  Sep +47%).
- **43% of Hyperliquid's hours paid exactly the default 0.00125% an hour (10.95% a year).** The average is lower
  because shorts pay in falling markets: Feb-Apr 2025, Oct-Nov 2025, Feb-Mar 2026, Jun 2026. The longest run of
  negative months was 3.
- **Pre-hack Drift is missing.** Drift's public data (data.api.drift.trade, the drift-historical-data-v2 bucket) is
  gone. The relaunched Velocity API starts on Jul 6 2026, so Drift's own Nov 2024 - Mar 2026 funding is unknown here.

### 3.2 The trade, simulated hour by hour on two years (V)

The setup (analyze.py, simulate_carry):
- **The money.** 10 SOL at the start. Two thirds stays in the wallet as JitoSOL; one third is sold for dollars as
  margin on the venue, where the bot shorts as much SOL as the wallet holds. The margin is 50% of the short.
- **The bot's check** (daily, or hourly in the second row). When the margin falls under 30% of the short or rises over
  80%, the bot moves money to bring it back to 50%: it sells or buys JitoSOL on Jupiter and resizes the short.
- **Costs:** 5 bps a swap, the venue's taker fee each way, and the venue's transfer costs.
- **Liquidation** is checked against every hour's high price.

| Variant | 2 years, a year | Year 1 | Year 2 | Worst 12 months | Losing months | Worst month | Biggest dip | Margin transfers | Lowest margin (liquidation at 5%) | Costs, 2 years |
|---|---|---|---|---|---|---|---|---|---|---|
| **Main: Hyperliquid funding, Pacifica costs, daily check** | **8.2%** | 13.0% | 3.8% | 3.2% | 3 of 25 | -0.66% | -1.1% | 31 | **8.8%** (Mar 2, 2025) | 0.5% of capital |
| same, hourly check | 8.3% | 13.0% | 4.1% | 3.6% | 2 of 25 | -0.62% | -1.1% | 39 | 17.1% | 0.6% |
| on Hyperliquid itself (its fees, bridging, $1 withdrawals) | 7.0% | 11.3% | 3.0% | 2.5% | 7 of 25 | -0.86% | -1.3% | 31 | 8.8% | 2.9% |
| plain SOL long (no staking) | 3.9% | 7.6% | 0.5% | -0.1% | 8 of 25 | -0.93% | -1.6% | 31 | 8.8% | 0.5% |
| Binance's funding instead | 3.9% | 5.3% | 2.3% | 1.6% | 5 of 24 | -0.60% | -0.9% | 30 | 8.2% | 2.4% |
| all on one venue (JitoSOL as collateral, Drift-style)* | 10.3% | 22.1% | 4.6% | 1.7% | 9 of 25 | -1.76% | -5.1% | 0 | (would survive SOL x6) | 0.1% |
| Pacifica's own funding, Jun 2025 - Nov 2026 (541 days) | 5.6% | - | - | 3.1% | 3 of 18 | -0.41% | -0.8% | 17 | 21% | 0.3% |
| Hyperliquid's funding, same 541 days | 5.7% | - | - | 3.2% | 3 of 18 | -0.66% | -1.1% | 17 | 21% | 0.3% |
| Velocity's own funding, Jul - Nov 2026 (142 days) | 11.5% | - | - | - | 1 of 5 | -2.0% | -3.2% | 4 | 26% | 0.1% |

\* The one-venue version pays the borrow rate on the short's loss while SOL is above the entry price and earns the
supply rate on its gain below it (Kamino's USDC rates stand in for the venue's).

**The safety margin decides survival (V, main setup):**

| Margin kept (share of the stake hedged) | Checked daily | Checked hourly |
|---|---|---|
| 25% (80% hedged) | 10.1% a year, but **liquidated** (35 hours under maintenance) | 9.8%, 1 hour under maintenance (lowest 2.7%) |
| 50% (67% hedged) | 8.2%, lowest 8.8% | 8.3%, lowest 17.1% |
| 100% (50% hedged) | 6.3%, lowest 50% | 6.6%, lowest 58% |

**The SOL moves the short had to survive (V, Binance hourly prices):**
- The price: $169.09 (Nov 1 2024) to $295.83 (Jan 2025) to $60.13, now $70.47.
- The biggest rises: **+28.5% within a day** (from Mar 1 2025 17:00 UTC: the US "crypto reserve" weekend), +68.8%
  within 7 days (from Jan 13 2025), and +70.2% within 30 days (from Nov 4 2024).
- A short with a 25% margin, checked daily, would have been closed at a loss on Mar 2 2025.

**What it really earned, piece by piece (main setup, 2 years):**
- Funding paid in 8.9% of the starting capital.
- Staking on the two thirds held as JitoSOL added about 9%.
- Costs took 0.5%.
- In year 2, funding brought only 0.7%: the trade was essentially "staking on two thirds of the money, in dollars".

### 3.3 Venue risk: what happened to Drift (R)

- **The hack.** On Apr 1 2026 attackers took Drift's admin permissions and drained about $285-295M of user assets.
  Drift said it was not a smart-contract bug: a compromised multisig, attributed to a North Korea-linked group. Trading,
  deposits and withdrawals were frozen
  ([Bloomberg Law](https://news.bloomberglaw.com/financial-accounting/solana-based-defi-project-drift-hit-by-285-million-exploit),
  [The Hacker News](https://thehackernews.com/2026/04/drift-loses-285-million-in-durable.html),
  [TRM Labs](https://www.trmlabs.com/es/resources/blog/north-korean-hackers-attack-drift-protocol-in-285-million-heist)).
- **The repayment plan.** Victims got $1 recovery tokens, paid from a pool funded by future fees, up to $127.5M from
  Tether and up to $20M from partners
  ([CoinDesk](https://www.coindesk.com/business/2026/05/05/drift-outlines-a-recovery-plan-for-users-after-usd295-million-dprk-linked-exploit),
  [Drift update](https://www.drift.trade/updates/drift-recovery-update-june-3-2026)).
- **The relaunch.** Drift came back as **Velocity** in July 2026, settling in USDT
  ([SolanaHub](https://solanahub.de/en/news/drift-recovery-relaunch-update/)).
- **The repayment so far (V, Velocity's public data, Nov 26).** Its fees sent **$863 to the recovery pool in the last
  30 days** ($2,055 of fees). Its SOL perp traded $2k-11k a day (two reads) with ~2,000-2,200 SOL open on each side. USDT deposits are
  $2.1M.
- **For the carry trade:** whoever ran it on Drift in March 2026 held a frozen claim in April. In the one-venue
  version that was the whole stake; in the split version, the margin third.

**Today's alternatives on Solana (V, Nov 26 snapshots):**
- **Pacifica:** order book, settles on Solana, $24M a day of SOL perps, 174k SOL open. It launched Jun 2025 and its
  public record is 18 months.
- **Velocity:** above.
- **Jupiter Perps:** no funding for shorts.
- **Others not checked:** GMTrade (GMX on Solana), Phoenix's perps, Bullet. No free funding history found.
- **Hyperliquid** ($111M a day of SOL, 4.06M SOL open) is its own chain: SOL or USDC must be bridged there and back.

**Can you use them from Canada?**
- Hyperliquid's terms bar Ontario residents (R, secondary:
  [Data Wallet](https://www.datawallet.com/crypto/hyperliquid-supported-and-restricted-countries),
  [CoinPerps](https://www.coinperps.com/learn/hyperliquid-restricted-countries)).
- Pacifica's docs bar the US and sanctioned regions, "not limited to" those
  ([Pacifica](https://pacifica.gitbook.io/docs/trading-on-pacifica/overview)).
- Velocity's terms weren't found.
- Binance and Bybit were cross-checks only: Bybit's API blocks this machine's country, and Binance's futures API
  answers HTTP 451.
- Check the terms for your province before any real money.

## 4. Lending on Solana

**Kamino main market (V).** From Kamino's daily reserve history. The realized return is the growth of the deposit
token's value (1 / its exchange rate), which matched Kamino's own APY figure within 0.1 points.

| Kamino | Year 1 | Year 2 | 2 years | Worst / median 12 months (14) | Last 30 days | Losing months | Highest share lent out | Days above 95% lent |
|---|---|---|---|---|---|---|---|---|
| SOL supply | 5.72% | 5.03% | 5.35% | 4.87% / 5.06% | 4.06% | 0 | 96.6% (Jul 8 2026) | 3 |
| USDC supply | 6.47% | 4.02% | 5.19% | 3.90% / 4.01% | 4.48% | 0 | 96.3% (May 14 2026) | **51** |
| USDT supply | 5.96% | 3.02% | 4.42% | 2.87% / 3.31% | 4.99% | 0 | 96.1% (Apr 18 2026) | 22 |
| SOL borrow (cost) | 7.66% | 6.71% | 7.17% | - | 5.35% | - | peak 27.2% a year (Jul 8 2026) | - |

When almost everything is lent out, depositors can't withdraw until borrowers repay or the rate pulls new deposits
in. On those 51 USDC days, a withdrawal could have waited.

**Others (C, DefiLlama's figures; shorter history):**
- Save (ex-Solend) main pool: SOL ~2.3% a year, USDC 5.8% then 3.5%.
- Jupiter Lend (since Feb 2026): USDC 3.9%, SOL 4.1%.
- Loopscale (since Sep 2025): USDC 6.2%.
- MarginFi, now Project 0: every SOL/USDC pool under $1M today, after big withdrawals.

**What went wrong at lenders (R):**
- Loopscale lost $5.8M to a price-feed manipulation in Apr 2025 and froze withdrawals
  ([Cointelegraph](https://cointelegraph.com/news/solana-s-loop-scale-halts-lending-after-5-8-m-hack)).
- DefiTuna's USDC pool was left with $580k of bad debt in Jul 2026
  ([SigintZero](https://sigintzero.com/blog/defituna-580k-lending-exploit)).
- Solend took $6M of bad debt from one loan in 2022
  ([The Block](https://www.theblock.co/amp/post/185259/solend-accrues-6-million-in-bad-debt-from-a-single-underwater-loan)).
- MarginFi saw $150M+ withdrawn in two days in Apr 2024
  ([CoinDesk](https://www.coindesk.com/tech/2024/04/11/marginfi-leader-resigns-on-fiery-day-for-major-solana-lender)).
- Kamino reports no bad debt through the Feb 2026 SOL drop (55,600 liquidations), the Drift hack and June 2026's
  deleveraging. That is its own claim ([Kamino risk](https://kamino.com/docs/risk);
  [Blockworks Q2 2026](https://blockworks.com/api/investor-report/kamino-token-holder-report-q2-2026/pdf)), and one
  outside analysis disputes how its liquidations are timed
  ([DEV](https://dev.to/kbrandwijk/kamino-lends-3-billion-twap-promise-that-doesnt-apply-when-it-matters-1ib2)).

**Lending SOL** earns less than staking it, and adds the lender's risk on top. **Lending USDC** is the honest
baseline for dollars. Getting there means selling SOL, which is a bet on SOL's price, not a yield.

## 5. The 2x JitoSOL loop (V)

**How it works.** Deposit JitoSOL, borrow SOL against it, turn the SOL into more JitoSOL: 2 SOL staked for each
SOL owned (50% of the collateral borrowed). It earns 2 x the staking yield minus the SOL borrow rate.

- **Result:** 2 years 5.80% a year (7.69% in year 1, 3.87% in year 2; worst 12 months 3.87%), after 0.2% to get in and
  out. Plain JitoSOL: 6.66%.
- **Why it fails:** borrowing SOL cost more than staking paid in **19 of 25 months**, and the loop trailed plain
  staking in **20 of 25 months**. Borrow rates spike when everyone loops at once (27% a year on Jul 8 2026).
- **The caveat:** this uses the main market's SOL borrow rate. Kamino's separate Jito market may price SOL borrowing
  a little differently. **No.**

## 6. Other ideas, checked only where public data allowed

| Idea | Result | Verdict |
|---|---|---|
| Funding gap between venues: each week, short where last week's funding was higher and buy where it was lower (V, read after the fact) | Pacifica vs Hyperliquid (78 weeks): the gap averaged 5.2% a year in size but flipped often (week-to-week correlation 0.42); after 4 taker fees a switch, **+0.28% a year of the position**. Velocity vs Hyperliquid (21 weeks): +13.5% a year, but **91% of it from 3 weeks**, on a market trading $2k-11k a day that was hacked in April | No |
| LST discounts (buy an LST under its value, redeem) | research/BEYOND_MEMECOINS_OCT26.md: every LST sat inside its redemption fee; routers close the gap | No (not redone) |
| JLP, USDC/USDT rotation, stablecoin dips | research/BEYOND_MEMECOINS_OCT26.md: JLP is a market bet (-45% drawdown); the USDC/USDT rule is real but ~$1.4 a month | Not redone |
| Strategy vaults run by others (e.g. "Neutral Trade" funding vaults on DefiLlama, 3-8% claimed) | C only; no history I could check, plus a manager's risk on top | Not studied |

## 7. How a bot would run each, and what it would take

The bot today:
- signs locally with its own wallet (memebot/execution/wallet.py);
- swaps only through Jupiter /build, and checks every instruction before signing (memebot/execution/live.py,
  route_build.py);
- has paper mode and Telegram.

It has no staking, lending or perp code.

| Strategy | What a bot would do | New code | Worth it? |
|---|---|---|---|
| Staking | One Jupiter swap SOL to JitoSOL; show its SOL value in /doctor | almost none: it is a swap the route checker already handles. Or the owner does it by hand in a wallet app | Only if the owner wants idle SOL staked. No bot needed |
| SOL or USDC lending | Deposit and withdraw on Kamino | Kamino's own instructions, which the route checker refuses today: a new, audited path for real money | No (do it by hand if ever) |
| Carry trade | Every hour: read funding, margin and price; rebalance through Jupiter when the margin leaves its band; alert on Telegram; stop when funding stays negative | a perp venue client (Pacifica signs API requests with a Solana key), deposits and withdrawals, a margin monitor, a kill switch, its own paper mode: weeks of work, and a second key-handling path to secure | No, not at these returns |

## 8. Recommendation

1. **Keep idle SOL in a big LST, or stake it natively from a wallet app,** if you want it to earn. Expect ~4-5% a
   year from here, and treat it as protection against dilution, not profit. Ask the accountant how Canada treats
   swapping SOL for an LST and the yield it grows (research/TAX_CANADA_OCT26.md doesn't cover staking).
2. **Don't build the carry trade, lending or the loop.** None is clearly better than staking once risk is counted.
   The carry trade's two-year edge over USDC lending came from one hot year, and year 2 lost to plain lending. One
   venue failure costs more than many years of its extra pay.
3. **No paper test now.** The bar below is what would make one worth running.

## 9. What would reopen the carry trade (and the paper test it would get)

Rerun fetch.py and analyze.py once a month (~10 minutes). Reopen only if **all** of these hold:
- **Funding is high and steady:** Hyperliquid's and Pacifica's last-90-day funding are both above 10% a year, so the
  trade would beat USDC lending by ~5 points.
- **A safe venue exists on Solana:** $10M+ a day of SOL perps, 12+ months without an incident, public funding
  history, and terms that allow your province.
- **The yield holds after costs in a fresh window**, not just in the backtest.

If they do, the paper test would be:
- **Recorded every hour:** the venue's funding, mark and oracle price, Jupiter quotes for 10 SOL both ways, and the
  simulated position: margin ratio, transfers and costs.
- **The rule:** 50% margin, hourly checks.
- **How long:** 90 days.
- **The bar to go live:** net above Kamino USDC's supply rate + 3 points a year over the 90 days; the margin ratio
  never under 15%; no recording gap over 1%; the venue's terms checked; and the owner's yes.

## 10. Methods, data, limits

**Raw history downloaded (V), all public and keyless, at one request every 1.2 s.**
- **Funding:**
  - Hyperliquid fundingHistory, `POST https://api.hyperliquid.xyz/info`: hourly, complete.
  - Binance `https://data.binance.vision/data/futures/um/monthly/fundingRate/SOLUSDT/`: 8-hourly to Oct 31 2026.
    November is missing: `fapi.binance.com` answers HTTP 451 here.
  - OKX `https://www.okx.com/api/v5/public/funding-rate-history?instId=SOL-USDT-SWAP`: the last 3 months only.
  - Velocity `https://data.velocity.exchange/market/SOL-PERP/fundingRates/{y}/{m}/{d}`. A short's rate is
    fundingRateShort / oraclePriceTwap; it equalled the longs' rate in every hour.
  - Pacifica `https://api.pacifica.fi/api/v1/funding_rate/history?symbol=SOL`.
- **Prices:** Binance spot SOLUSDT hourly candles, `https://data.binance.vision/data/spot/` (USDT taken as US$).
- **Staking:**
  - Jito `POST https://kobe.mainnet.jito.network/api/v1/stake_pool_stats`: daily.
  - The chain today: the Jito stake pool account through `getAccountInfo` on `https://api.mainnet-beta.solana.com`.
  - mSOL today: `https://api.marinade.finance/msol/price_sol`.
  - LST and SOL daily prices: `https://coins.llama.fi/chart/{coin}`.
- **Lending:** Kamino `https://api.kamino.finance/kamino-market/7u3HeHxYDLhnCoErrtycNokbQYbWGzLs6JSDqGAv5PfF/reserves/{reserve}/metrics/history`
  (SOL d4A2prbA..., USDC D6q6wuQS..., USDT H3t6qZ1J...).
- **Claims (C):** DefiLlama `https://yields.llama.fi/pools` and `https://yields.llama.fi/chart/{pool}`.
- **Snapshots:** Velocity `/stats/markets` and `/recovery-pool/fees`; Hyperliquid metaAndAssetCtxs; Pacifica
  `/api/v1/info/prices`.

**Not available or blocked.**
- Drift's pre-hack data: `data.api.drift.trade` fails (502), and the drift-historical-data-v2 bucket is empty.
- Bybit's API is geo-blocked from this machine. Binance's futures API answers 451.
- No free daily pool-value history for mSOL, INF or jupSOL; DefiLlama prices stand in for them.
- DefiLlama's yield charts start Feb 2025 - Feb 2026 for many pools.

**Costs used.**
- Swaps: 5 bps (Jupiter measured under 1 bp at 10 SOL on Oct 26, the rest is room for impact).
- Taker fees: Pacifica 0.04% ([docs](https://docs.pacifica.fi/trading-on-pacifica/trading-fees)), Hyperliquid
  0.045%, Velocity 0.02% (its API), Binance 0.05%.
- Hyperliquid transfers: 0.1% bridging and $1 a withdrawal.
- Maintenance margin: 5% (2.5% on Hyperliquid and Binance).
- Jupiter Perps fees from [its docs](https://docs.jup.ag/user-docs/trade/perps-and-jlp/fees).

**Limits.**
- **Two years is two samples of "a year":** one hot (late 2024), one cold (2026). The past isn't a promise, and
  staking yields are scheduled to keep falling.
- **The main carry estimate borrows Hyperliquid's funding,** because no Solana venue has two years of it. Pacifica
  matched Hyperliquid over 18 months, but Drift's history is gone.
- **The simulation is kinder than reality:**
  - it assumes the bot never fails, transfers land at once and idle margin earns nothing;
  - liquidation is a touch of maintenance on the hourly high;
  - funding and price come from different venues (Pacifica-cost rows: Binance's price with Hyperliquid's funding).
- **Not modelled:** taxes and the owner's own time.
- **Not checked by hand:** each venue's terms for the owner's province.

**Blinding.** No memecoin, BOOST-rule, journal or paper result was opened; this study needed none. The shared
scratch folder held another agent's files, which I left unread. Nothing for research/EXPOSURE_LOG.md.

## 11. Files and how to rerun

| File | What it holds |
|---|---|
| fetch.py | downloads everything above into a scratch folder (~390 requests, ~8 minutes) |
| analyze.py | builds the files below from the raw downloads (~10 seconds) |
| summary.json | every number in this report |
| lst_monthly.csv | JitoSOL realized vs claimed by month; other LSTs' claims |
| funding_monthly.csv | each venue's funding by month (% a year) and share of hours shorts paid |
| carry_monthly.csv | each carry variant's return by month |
| lending_monthly.csv | Kamino supply/borrow by month; others' claims |
| loop_monthly.csv | the 2x loop vs plain staking by month |

```
RAW=/path/to/scratch/beyond_raw
/home/user/ClaudeBot/.venv/bin/python -I research/quant/round4/beyond/fetch.py --raw $RAW
/home/user/ClaudeBot/.venv/bin/python -I research/quant/round4/beyond/analyze.py --raw $RAW
```

To move the window, change START/END in fetch.py and T0/T_END/Y1/Y2 in analyze.py.

### Month by month (V)

| month | SOL at month end | JitoSOL yield, % a year | Hyperliquid funding, % a year | Pacifica funding | share of hours shorts paid (Hyperliquid) | carry that month (main) | Kamino USDC supply, % a year | Kamino SOL borrow |
|---|---|---|---|---|---|---|---|---|
| 2024-11 | $238 | 9.1 | +43.7 |  | 0% | +3.02% | 10.2 | 7.7 |
| 2024-12 | $189 | 9.0 | +28.4 |  | 6% | +1.94% | 14.2 | 8.8 |
| 2025-01 | $232 | 10.0 | +11.1 |  | 7% | +1.30% | 7.3 | 8.9 |
| 2025-02 | $148 | 9.1 | +1.3 |  | 30% | +0.34% | 6.3 | 10.1 |
| 2025-03 | $125 | 8.2 | -1.8 |  | 47% | +0.26% | 4.8 | 5.7 |
| 2025-04 | $148 | 8.0 | -5.9 |  | 53% | +0.08% | 4.6 | 6.5 |
| 2025-05 | $156 | 8.1 | +10.6 |  | 15% | +1.07% | 4.6 | 7.4 |
| 2025-06 | $155 | 7.2 | +6.9 | +10.8 | 16% | +0.67% | 4.9 | 7.3 |
| 2025-07 | $172 | 6.9 | +19.9 | +10.3 | 8% | +1.60% | 5.4 | 7.6 |
| 2025-08 | $201 | 6.9 | +11.8 | +10.8 | 9% | +1.17% | 4.2 | 7.8 |
| 2025-09 | $209 | 6.5 | +10.8 | +10.8 | 5% | +0.95% | 5.2 | 7.8 |
| 2025-10 | $187 | 6.3 | -4.8 | -0.1 | 23% | -0.01% | 4.4 | 6.5 |
| 2025-11 | $133 | 6.0 | -2.4 | +4.4 | 50% | +0.13% | 3.7 | 6.4 |
| 2025-12 | $125 | 6.0 | +5.5 | +3.0 | 23% | +0.59% | 3.6 | 5.8 |
| 2026-01 | $106 | 6.1 | +3.1 | +2.0 | 23% | +0.41% | 2.8 | 5.7 |
| 2026-02 | $84 | 5.8 | -17.6 | -12.8 | 85% | -0.66% | 2.8 | 7.1 |
| 2026-03 | $83 | 6.0 | -9.7 | -6.2 | 72% | -0.23% | 1.6 | 6.2 |
| 2026-04 | $83 | 5.7 | -0.5 | -5.9 | 50% | +0.27% | 3.8 | 5.8 |
| 2026-05 | $82 | 5.4 | +3.2 | -5.0 | 32% | +0.49% | 5.8 | 7.4 |
| 2026-06 | $74 | 5.4 | -2.2 | -2.1 | 47% | +0.03% | 4.6 | 7.5 |
| 2026-07 | $73 | 5.2 | +5.9 | +8.6 | 20% | +0.61% | 4.3 | 10.2 |
| 2026-08 | $103 | 5.1 | +8.7 | +6.9 | 7% | +0.88% | 4.7 | 6.8 |
| 2026-09 | $118 | 5.0 | +7.2 | +3.7 | 15% | +0.70% | 5.0 | 6.7 |
| 2026-10 | $96 | 4.7 | +7.1 | +10.2 | 13% | +0.58% | 5.7 | 6.2 |
| 2026-11 (to the 26th) | $70 | 4.8 | +1.4 | +7.8 | 36% | +0.19% | 3.7 | 5.1 |

Kamino USDC supply and SOL borrow here are Kamino's own daily APY averaged over the month. They matched the realized
deposit growth within 0.1 points a year.
