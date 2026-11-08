# Is paper's simulation realistic for the chain-era coins? (Nov 8, 2026)

## In plain English

1. Paper's fees are right: pump.fun charged exactly 1.25% on 21 curve buys of our size at 85-97% and 1.23% on 41
   PumpSwap sales of our size at 280-320 s (6 BOOST coins, Nov 6-8; VERIFIED on-chain). Paper charges 1.25% each.
2. Paper's extra slippage is padding: a trade of our size moves the curve 0.09% [0.08, 0.09] and the pool 0.15%
   [0.10, 0.18], which paper already charges as impact; its random 0.2-1.0 x 0.8% on top (0.96 points a round trip)
   has no counterpart on the chain. Costs alone: chain 3.0 points a round trip [2.96, 3.05] at 0.075 SOL vs paper 4.0,
   so paper reads ~1 point a trade too pessimistic.
3. Where paper is too optimistic: the sale's timing and failures. In the sale window the pool moves fast: a seller's
   price was a median 1% under the price 0.8 s earlier, and 6 of 40 sales of our size (15%) filled over 10% under it,
   where a 10% limit fails; paper's landing lottery is 4%. A live sale lands ~1-2 s later than paper's 0.9 s requote;
   after a buyback purchase the pool is -0.5% at 0.8 s, -0.3% at 2 s, -0.5% at 3.2 s (noisy, n = 10-13). The buy
   side is calm: the curve moved a median 0.00% in the 2 s before a buy of our size; 0 of 21 would hit the 8% limit.
4. Net: about a wash, leaning pessimistic. Paper over-charges ~1 point of padding and under-charges perhaps 0.5-1
   point of sale latency and failed sales. No fill-model change today (the owner's call anyway: it restarts the
   certification); the sale-side numbers rest on 5 coins.
5. Side fact: 24 of 27 SOL graduations in a 6-hour sample were Mayhem coins (no BOOST); the rule's coin is ~1 in 50
   migration-wallet transactions. The on-chain finder's population is thin by nature.

## 1. What paper charges (read from the code: VERIFIED)

Paper is the owner's equity line: `PaperExecutor` (memebot/execution/paper.py) fills every order with the cost model in
memebot/risk/costs.py. The shadow book scores the same coins differently (`FILL_MODEL` 5 in memebot/strategy/boost.py:
candle or second-by-second replays priced 2 s after the decision, `SideCosts` with a 2% / 1% slippage pad); this note
is about paper, since paper is what the owner watches.

| Step | What paper does (defaults) | Where |
|---|---|---|
| Quote | reads the curve's or the pool's price on-chain as the order is built | engine.py `_paper_requote` |
| Latency | sleeps 900 ms, then reads the price again: the fill price | `PaperConfig.latency_ms` |
| Refusals | before the send: impact over the slippage limit, or the route paying under the decision's price floor | `_build_check` |
| Landing | fails when the landed price x (1 - extra slip) is under the build price x (1 - slippage limit); pays the fee | `_landing_check` |
| Failure | 4% of orders fail after paying the network fee (2% for urgent sales) | `PaperConfig.fail_rate` |
| Curve buy | fee 1.25% of the stake; impact size/60 SOL in % (0.08-0.17% at 0.05-0.10 SOL); extra slippage uniform 0.2-1.0 x 0.8% (mean 0.48%); fixed 0.000105 SOL (0.0001 priority + base) | `_buy`, `CostModel` |
| Pool sale | fee by market-cap tier (1.25% under 420 SOL; the pool snapshot carries no market cap, so always 1.25%); impact size / (pool SOL incl. the BOOST's virtual SOL + size); the same extra slippage; fixed 0.000105 SOL | `_sell`, `venue_fee_pct`, `price_impact_pct` |
| Rent | the token account's deposit is refunded (close_empty_accounts): 0.00001 SOL a round trip | `account_cost_sol` |
| Sale timing | the fast loop (every 2 s) sees the buyback agent's buy (the supply burn), the sale is ordered, 900 ms later it fills at the pool's price then; 10% slippage limit | exits.py `boost_sell_on_agent_buy`, `boost_agent_from_s` 294 |

At 0.075 SOL paper charges about 4.0 points a round trip before the price's own moves: buy 2.0 (1.25 fee + 0.12
impact + 0.48 slip + 0.15 fixed), sale 1.95. The price's own move between the quote and the fill is not a charge: paper
meets it by reading the real chain price again after 0.9 s, which is what a live order meets too, only ~1-2 s later.

## 2. What the chain shows (VERIFIED on-chain, mechanism only)

Data: 6 real-climb BOOST coins (SOL-quoted, not Mayhem, boost credited), graduated Nov 6 19:52 - Nov 8 04:04 UTC:
4 from the MEV probe's Nov 6 cache (research/mev_probe.py: every successful pool transaction g+280..320 s and the
curve's last 120 s) and 2 from this probe's own collection on the public RPC (the curve from 80% of the graduation
price to the migration, the pool g+278..322 s, failed signatures with their error codes; one coin's pool was too busy
to page back to the window, so it holds curve data only). The probe's collection was still running (wants 6 coins)
when this was written: `python research/paper_realism_probe.py analyse --out <its folder> --mev <mev folder>` reads
everything collected so far.

Coins graduated after Oct 17: only single trades' fees, impact and second-scale moves are computed; no price level, no
buy-to-sale return.

| | chain (mean [90% interval, coins resampled], median) | paper |
|---|---|---|
| Curve buy fee, 0.05-0.10 SOL at 85-97% (n=21, 3 coins) | 1.250% [1.250, 1.250] | 1.25% |
| Curve buy own impact | +0.086% [+0.084, +0.091], median 0.091 | 0.08-0.17% plus 0.48% extra slip |
| Curve's move in the 2 / 5 slots before the buy | -0.03% / -0.12%, medians 0.00 / 0.00 | met by the 0.9 s requote |
| Buys over 8% above the price 5 slots before (the limit refuses) | 0 of 21 | refusals by the same rule |
| Buyers' priority fee | median 19 uSOL (p90 315); 6 of 21 tipped ~10 uSOL | 100 uSOL, no tip |
| Failed curve attempts in the stretch | 57% of 3,619 signatures (bots' spam; the coded ones: 7 "curve complete", 3 other, none slippage) | 4% of orders |
| Pool sale fee, 0.05-0.10 SOL at g+280..320 s (n=41, 5 coins) | 1.232% [1.219, 1.250], median 1.250 (5 sales at 1.20%) | 1.25% |
| Pool sale own impact | +0.153% [+0.099, +0.183], median 0.109 | size / (pool SOL + size) ~0.05-0.10 plus 0.48% |
| Pool's move in the 2 / 5 slots before the sale | means -14.6% / -18.0% (whale dumps in the window), medians -1.04% / -0.86% | met by the requote |
| Sales under 0.90x the price 2 / 5 slots before (a 10% limit fails) | 6 of 40 / 7 of 37 | landing lottery 4%, plus its own 0.9 s check |
| Pool price k slots after a buyback purchase (+2 / +5 / +8 / +12) | -0.48% / -0.26% / -0.47% / +0.12% (n=10-13; medians -0.19 / -0.05 / -0.37 / +1.40) | paper sells at ~+1-3 s; live ~+2.5-5 s |
| Sellers' priority fee | median 4 uSOL, p90 300; 11 of 41 tipped ~10 uSOL | 100 uSOL, no tip |
| Failed pool attempts in the window | 44% of 1,372 signatures; of the 1 coin with codes, 111 of ~200 failures were slippage (6004) | 4% |

Round trip at our fees (fee + own impact + fixed, no padding): chain 3.16 [3.11, 3.19] / 3.01 [2.96, 3.05] / 2.94
[2.89, 2.97] points at 0.05 / 0.075 / 0.10 SOL against paper's 4.05 / 3.96 / 3.95: paper is 0.9-1.0 points pessimistic
on costs.

Checks that hold: the pool reconstruction from each trade's own amounts agrees with the next trade's to 0.01% (median)
on all pools; the implied virtual SOL is 14-17 SOL (the BOOST less kept fees), so the sale's impact formula paper uses
(constant product on real plus virtual SOL) is the right one; the curve's fill against its pre-trade marginal price
is 0.09% for 0.05-0.10 SOL, as the constant product says.

## 3. Where paper is too optimistic or too pessimistic

- Too pessimistic (~1 point a round trip, VERIFIED): the 0.48% extra slippage on each side is padding with no
  on-chain counterpart at our size; the curve impact formula (size/60) is about double the real 0.09%.
- Too optimistic (roughly 0.5-1 point, weakly measured): paper's sale requote sits ~1-2 s earlier than a live
  landing, and in the 280-320 s window 15-19% of real sales of our size filled over 10% under the price 1-2 s
  earlier (a 10% limit fails them; paper's lottery is 4%). A failed sale sells later at a worse price (#269: each
  second ~0.7-1.2 points). The path right after a buyback purchase is gentler (-0.3 to -0.5% within 3 s, medians
  near 0), so a sale that lands on the agent's buy as designed loses less than the window's average seller.
- Right: both fees; the sale's impact formula; the buy side's calm (no drift, no refusals); the fixed fee (others pay
  less; paper's 100 uSOL is a choice).

## 4. Proposed fill-model fix (the owner's decision: it starts a new certification test)

Not today. The over- and under-charges roughly cancel, and the under-charge rests on 5 coins' sale windows. If more
coins confirm them, the honest change is: drop the extra slippage padding (0 instead of 0.2-1.0 x 0.8%) and raise
paper's sale latency to ~2 s, letting its existing landing check fail on the real path and resell as live would.
That moves paper toward live without inventing a cost. It touches the policy fingerprint, so it waits for the owner and
a test boundary (research/TEST_CALENDAR_OCT26.md).

## 5. Files, blinding, what next

- research/paper_realism_probe.py (collect / analyse), tests/test_paper_realism_probe.py (9 tests: the decoders'
  offsets checked against pump_amm's IDL, the curve and pool arithmetic, paper's components against CostModel).
- Blinding: no exposure. Single trades' fees, impact and 1-10 s moves only; pool price levels were never printed.
- Next: let the probe finish (6 coins, hours on the shared RPC) and re-read section 2; then measure the bot's own
  attempts' latency in the first live stage, which no other wallet's trade can give.
