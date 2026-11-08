# Is paper's simulation realistic for the chain-era coins? (Nov 8, 2026)

## In plain English

1. Paper's fees are right: pump.fun charged exactly 1.25% on the curve buys and 1.24% on the PumpSwap sales we read
   (36 sales of our size at 280-320 s on 4 Nov 6 coins; VERIFIED on-chain). Paper charges 1.25% on both.
2. Paper's extra slippage is padding: a trade of our size moves the curve 0.09% and the pool 0.16%, which paper already
   charges as impact; its random 0.2-1.0 x 0.8% on top (0.96 points a round trip) has no counterpart on the chain.
   Paper's fixed costs read ~0.9-1.0 points a round trip too pessimistic (4.0 vs ~3.0 at 0.05-0.10 SOL).
3. Where paper is too optimistic: timing and failures. In the sale window the pool moves fast: a seller's price was a
   median 1% under the price 0.8 s earlier, and 6 of 35 sales of our size (17%) filled over 10% under it; paper's
   landing lottery is 4%. A live sale lands ~1-2 s later than paper's 0.9 s requote; after a buyback purchase the pool
   is -0.8% at 0.8 s, -0.5% at 2 s, -1.0% at 3.2 s (noisy, n = 9-12).
4. Net: about a wash. Paper over-charges ~1 point of padding and under-charges roughly 0.5-1 point of latency and
   failed sales. No fill-model change proposed today; the sample is small (1 coin's curve buys). Re-run the probe when
   its collection finishes and read section 2 again before deciding.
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

Source so far: the MEV probe's Nov 6 cache (research/mev_probe.py; 4 real-climb BOOST coins graduated 19:52-20:30
UTC, every successful pool transaction g+280..320 s and the curve's last 120 s), read by
`python research/paper_realism_probe.py analyse --mev <that folder>`. The probe's own collection (`collect`: recent
BOOST coins from the migration wallet, the curve from 80% of the graduation price to the migration, the pool
g+278..322 s, failed signatures with error codes) was still running on the shared public RPC (~1 call every 8-13 s
under its rate limits) when this was written: re-run `analyse --out <its folder> --mev ...` to add its coins.

Coins graduated after Oct 17: only single trades' fees, impact and second-scale moves are computed; no price level, no
buy-to-sale return.

| | chain (mean [90% interval, coins resampled], median) | paper |
|---|---|---|
| Curve buy fee, 0.05-0.10 SOL at 85-97% | 1.250% (n=2 on 1 coin) | 1.25% |
| Curve buy own impact | +0.092% | 0.08-0.17% plus 0.48% extra slip |
| Curve's move in the 2 / 5 slots before the buy | -0.57% / -1.27% (n=2) | met by the 0.9 s requote |
| Buyers' priority fee | median 41 uSOL, no tips | 100 uSOL |
| Failed curve attempts in the stretch | 60% of 3,429 signatures (bots' spam; codes not in this cache) | 4% of orders |
| Pool sale fee, 0.05-0.10 SOL at g+280..320 s | 1.236% [1.227, 1.250], median 1.250 (n=36 on 4 coins) | 1.25% |
| Pool sale own impact | +0.161% [+0.103, +0.190], median 0.119 | size / (pool SOL + size) ~0.05-0.10 plus 0.48% |
| Pool's move in the 2 / 5 slots before the sale | mean -16.6% / -20.8% (whale dumps in the window), median -1.04% / -1.09% | met by the requote |
| Sales filled under 0.90x the price 2 / 5 slots before (a 10% limit fails) | 6 of 35 / 7 of 32 | landing lottery 4%, plus its own 0.9 s check |
| Pool price k slots after a buyback purchase (+2 / +5 / +8 / +12) | -0.78% / -0.50% / -1.01% / -0.37% (n=9-12, medians -0.33 / -0.06 / -0.67 / +0.67) | paper sells at ~+1-3 s; live ~+2.5-5 s |
| Sellers' priority fee | median 4 uSOL, p90 300; 9 of 36 tipped (median 10 uSOL) | 100 uSOL, no tip |
| Failed pool attempts in the window | 42% of 1,167 signatures (bots) | 4% |

Round trip at our fees (fee + own impact + fixed, no padding): chain 3.18 / 3.03 / 2.96 points at 0.05 / 0.075 / 0.10
SOL against paper's 4.05 / 3.96 / 3.95: paper is 0.9-1.0 points pessimistic on costs. Intervals need the probe's own
coins (one coin holds all the curve buys so far).

Checks that hold: the pool reconstruction from each trade's own amounts agrees with the next trade's to 0.01% (median)
on all four pools; the implied virtual SOL is 14-17 SOL (the BOOST less kept fees), so the sale's impact formula
paper uses (constant product on real plus virtual SOL) is the right one.

## 3. Where paper is too optimistic or too pessimistic

- Too pessimistic (~1 point a round trip): the 0.48% extra slippage on each side is padding with no on-chain
  counterpart at our size; the curve impact formula (size/60) is about double the real 0.09%.
- Too optimistic (roughly 0.5-1 point, poorly measured): paper's sale requote sits ~1-2 s earlier than a live landing,
  and the pool in the 280-320 s window falls ~0.3-1% a second right after buyback purchases, with 17-22% of real sales
  of our size filling over 10% under the price 1-2 s earlier (a 10% limit fails them; paper's lottery is 4%).
  A failed sale sells later at a worse price (#269: each second ~0.7-1.2 points).
- Right: both fees; the sale's impact formula; the fixed fee (others pay less, paper's 100 uSOL is a choice).

## 4. Proposed fill-model fix (the owner's decision: it starts a new certification test)

Not yet. The over- and under-charges roughly cancel, and the under-charge rests on 35 sales from 4 coins. If the
probe's own coins confirm the sale-window numbers, the honest change would be: drop the extra slippage padding and
instead raise paper's sale latency to ~2 s and let the landing check fail on the real path (it already can), which
moves paper closer to live without inventing a cost. Any such change touches the policy fingerprint, so it waits for
the owner and a test boundary (research/TEST_CALENDAR_OCT26.md).

## 5. Files, blinding, what next

- research/paper_realism_probe.py (collect / analyse), tests/test_paper_realism_probe.py (9 tests: the decoders'
  offsets checked against pump_amm's IDL, the curve and pool arithmetic, paper's components against CostModel).
- Blinding: no exposure. Single trades' fees, impact and 1-10 s moves only; pool price levels were never printed.
- Next: finish the probe's collection (6 coins, ~3 h on the shared RPC) and re-read section 2; then measure the
  bot's own live attempts' latency in the first live stage, which no other wallet's trade can give.
