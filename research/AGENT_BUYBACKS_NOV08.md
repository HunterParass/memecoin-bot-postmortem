# pump.fun's Tokenized Agent buybacks: a second BOOST? (Nov 8)

## In plain English

- **No.** The agent buybacks are real, on-chain and on a fixed clock, but far too small to trade.
- pump.fun's buyback robot runs **four times a day, at 00:33:47, 06:33:47, 12:33:47 and 18:33:47 UTC**, then
  again every 5 minutes for ~15-25 minutes. It makes **~17 buybacks a day** (~3.4 SOL a day in all), a third of
  them in one coin.
- A typical buy is **0.11 SOL into a pool holding 158 SOL**: it moves the price by about **0.13%** (a single BOOST
  buy moves it ~0.7%, and BOOST makes 29 of them). The biggest buy into a real pool moved it 1.8%; 1 of 71 sampled
  buys cleared 3% (2.2 SOL into a dead curve coin). A round trip costs 3-5%, so there is nothing to catch.
- The feature closed to new coins on June 30, 2026, so the flow shrinks: ~115 buybacks a day in August, ~23 in
  September, ~17 now.
- **What to do:** nothing. Close the topic. A one-line monthly check is in section 5 in case pump.fun reopens it.

## 1. What it is (VERIFIED on-chain unless marked R)

| | |
|---|---|
| Program | `AgenTMiC2hvxGebTsgmsD4HHBa8WEcqGFf87iwRRxLo7` ("pump_agent_payments", Anchor). The IDL ships inside the npm package `@pump-fun/agent-payments-sdk` (published Feb 12 - Mar 24 2026; 2.0.0 on Mar 13) |
| Announced | Mar 13 2026 15:41 UTC on pump.fun's developer channel (t.me/pump_tech_updates): "an entirely new smart contract that works on top of our Pump bonding curve and Pump AMM smart contracts", `buybackBps` = "how much of the agent's revenue is reserved for buybacks, which happen automatically over time" |
| Where the money comes from | (a) invoices: a payer calls `agent_accept_payment` (amount, memo, start/end time) in SOL or USDC, into a per-coin, per-currency vault; (b) **the coin's own creator fees**: the same robot calls pump.fun's `DistributeCreatorFees` / `TransferCreatorFeesToPump` first, which moves the coin's accrued creator fees into the agent's vault (43% of its transactions are this step, most failing with "Insufficient fees... minimum vault balance 0.65 SOL") |
| Is anyone paying agents? | Barely. The program's 1,000 newest signatures (Nov 7-8, ~68 an hour) were sampled every 25th: **0 of 39 were agent instructions**; all were third-party launcher transactions (`CreateCoinAndBuyBondingCurveV3` on `6Vo3245e…`, 32 different signers) that only list the program among their accounts. The buybacks are funded by the coins' creator fees, not by agent invoices |
| Who buys | `agent_buyback_trigger` can only be signed by the **global buyback authority** `GmFrDZT2cdrqykgTikVdXbe8EtCgzUDM9VsDhQnwsUsG`, read from the program's GlobalConfig `ALeLWphFxNVNXpXFEC4Ssf2Jan1Wki72Us8tXMMrQuQZ` (protocol authority `FFWtrEQ4B4PKQoVuHYzZq8FabGkVatYzDpEVHsK5rrhF`). One pump.fun key run off-chain, like BOOST's HTVZ agent |
| What one buyback does | `agent_distribute_payments` splits the vault by the creator's `buyback_bps` into a buyback vault and the creator's withdraw vault; `agent_buyback_trigger` swaps the buyback vault into the coin on the venue the authority names (`swap_program_to_invoke`: the bonding curve before graduation, PumpSwap after) and **burns** the tokens in the same transaction. Every sampled agent had `buyback_bps` = 10000 (all to buybacks) |
| Coins | **233,878 agents ever created** (GlobalConfig `tokenized_agent_sequence`, Nov 8). pump.fun closed the launch option on **Jun 30 2026** (R: Crypto Briefing, Crypto Times, Tangem: "existing tokens remain unaffected"). Alon (R, coinspot.io): mostly used for standard tokens; "excessive griefing, unnecessary PVP" |
| Press vs chain | Press (R: KuCoin flash/BlockBeats, Phemex, TronWeekly): buybacks "trigger once US$10 of revenue accrues" and their cadence is "probabilistically determined, to avoid frontrunning". The chain shows a **fixed 6-hour clock** (section 2) and a 0.65 SOL creator-fee floor. pump.fun's own disclaimer (403 from here; R via search) says "fixed intervals", "centrally controlled by the Pump Platform" |

## 2. The schedule (VERIFIED: 13,000 signatures of the buyback authority, Aug 10 - Nov 8)

The authority's transactions come in **runs**. From the 1,000 newest (Oct 5 - Nov 8, 165 runs):

- Runs start at **00:33, 06:33, 12:33 and 18:33 UTC**: 138 of 165 starts fall in those four hours; the median
  start is 2,026 s past the hour (p10-p90 1,602-2,030 s), i.e. **33:47** nearly every time. The rest are catch-ups
  30-60 minutes later and odd one-offs (Oct 15 04:48: 70 transactions in one go).
- Inside a run: a burst at +0 s, then more at **+5, +10, +15, +20, +25 min** (300-second steps: the job loops every
  5 minutes while something is left to do). The median run has 5 transactions and lasts ~15 minutes.
- Per day (all its transactions, buybacks and fee sweeps): median 28 since Oct 5. Over the whole history: ~200 a
  day Aug 10-23, **7,039 on Aug 24** (a one-off sweep 18:34-19:01 UTC), ~150 a day to Aug 31, ~40 in September,
  ~30 in October, ~20 in November. By month: Aug 10,606, Sep 1,209, Oct 1,031, Nov (8 days) 149.

So the timing is known to the second, which is BOOST-like. The size is not.

## 3. The sizes against the pools (VERIFIED: every 8th of the 1,000 newest transactions decoded, 125)

Decoded from the program's own events (`agentBuybackTriggerEvent`, `agentDistributePaymentsEvent`) and the
transaction's inner transfers: the quote pushed into the venue and the venue's quote balance right after it.
Impact = 2 x quote / venue depth before the buy (constant product; on the curve the depth is the 30 virtual SOL plus
the real SOL, research/agent_buyback_study.py `impact_pct`).

| | Value |
|---|---|
| Transactions sampled | 125 of 1,000 (Oct 5 - Nov 8, 33 days) |
| Of which buybacks | **71 (57%)**; the other 54 are the creator-fee sweep (`DistributeCreatorFees`, mostly "insufficient fees") |
| So, buybacks a day | ~568 in 33 days = **~17 a day**; **~3.4 SOL a day in all** |
| Venue | 58 PumpSwap (graduated coins), 13 bonding curve |
| Coins | **37 distinct mints** in 71 buybacks; `7Hgf…pump` alone 23 (32%), `AzeN…pump` 10, `2yey…pump` 4, 34 others once each |
| Currency | SOL in all 71 (USDC is enabled but unused in the sample) |
| Quote spent per buyback | **median 0.111 SOL**, p90 0.364, max 2.18 (a curve coin, Oct 6 18:58) |
| Venue depth after | median 158 SOL; min 0.16 SOL (a dead curve) |
| Tokens burned per buyback | median 0.010% of the 1B supply |
| **Price impact** | **median 0.13%**, p90 1.04%, max 14.3% (the 2.18 SOL curve buy); **8 of 71 over 1%, 1 over 3%** |
| Biggest into a real pool | 0.19 SOL into a 21 SOL PumpSwap pool: 1.8% (Oct 10); 0.31 SOL into 40 SOL: 1.6% (Oct 13) |
| The most-bought coin | 23 buys, median 0.24 SOL into a ~957 SOL pool: **0.05% a buy**, ~1.5 SOL a day, ~0.3% of the pool a day |
| What pump.fun pays | ~7,300 lamports a transaction plus a 0.0001 SOL transfer to `HFqU5x63…` (a Jito tip account, R) |

BOOST for comparison (research/MECHANICAL_FLOWS_NOV06.md): 17.58 SOL per coin, ~21% of the raise, 29 buys of ~0.61
SOL at ~0.36% of a ~170 SOL pool each, i.e. ~0.7% of price per buy, on 650-700 coins a day.

## 4. Could buying before and selling into it pay? NO (mechanism arithmetic; no price was needed)

- The move to catch is the buyback's own impact: median 0.13%, p90 1.0%. The audited BOOST round trip costs
  4.5-4.7% (research/COSTS.md); a PumpSwap-only round trip is still ~2.5-3% with fees, slippage and your own impact
  (a 0.1 SOL buy in a 21 SOL pool moves it ~1% by itself). Even the best pool case (1.8%) is under water before the
  buyback arrives.
- Stacking: the most-bought coin gets ~1.5 SOL a day into a ~957 SOL pool, ~0.3% a day of mechanical buying, less
  than the pool's own fee drag on a round trip.
- The only buys over 3% are into **dead bonding-curve coins** (0.2-2.7 SOL of real SOL, no other traders): the
  curve's 1.25%-a-side fee takes 2.5% of any round trip, and the only counterparty for your sale is the curve
  itself, whose price the buyback lifts by 1-14% once every 6 hours at best, if the creator-fee floor is met at all.
- The buyback is **predictable, tiny, and shrinking** (the launch option is closed). It fails on the one axis that
  makes BOOST work: size against the pool.
- Blinding: this verdict uses amounts, balances, counts and timings only. No coin's price or return was read, and
  these coins are not BOOST-rule coins.

## 5. If pump.fun reopens the feature (a one-line watch, not a registered test)

`python research/agent_buyback_study.py global` once a month. If `agents_created` rises again (233,878 on Nov 8),
run `sigs` + `sample` + `report` and re-read section 3. Worth a proposal only if a typical buy is >= 1% of its venue
(BOOST's single buys are ~0.7% and there are 29 of them). Nothing to pre-register now: there is no flow to test.

## 6. Reproduce (public RPC at <= 0.3 requests a second)

```
python research/agent_buyback_study.py global             # 1 call: the authority and the agent count
python research/agent_buyback_study.py sigs --pages 1     # 1 call a page of 1,000 signatures
python research/agent_buyback_study.py batches            # no network (research/agent_buybacks/ba_times.json)
python research/agent_buyback_study.py sample --step 8    # 1 call a transaction
python research/agent_buyback_study.py report             # no network (research/agent_buybacks/sample.json)
```

Kept in research/agent_buybacks/: global.json (the Nov 8 read), ba_times.json (the 12,995 successful block times,
13 pages), sample.json (the 125 decoded transactions). Tests: tests/test_agent_buyback_study_nov08.py (the
decoders on one real Nov 8 buyback transaction, tests/fixtures/agent_buyback_tx_nov08.json, and the schedule and
impact maths). ~170 RPC calls in all, Nov 8 05:10-05:45 UTC.

## Sources

- On-chain (V): the program's GlobalConfig; `getSignaturesForAddress` of the buyback authority (13 pages); 125
  decoded buyback-authority transactions and 3 fee-sweep transactions read in full.
- The SDK (V): npm `@pump-fun/agent-payments-sdk` 2.0.0 (dist/index.d.ts carries the IDL); pump-fun/pump-fun-skills
  `tokenized-agents/SKILL.md` (the invoice flow, SOL/USDC).
- pump.fun's developer channel (V): t.me/s/pump_tech_updates, Mar 13 2026 15:41 UTC.
- Press (R): KuCoin flash (Mar 14), Phemex, TronWeekly, bloomingbit, The Defiant (Mar 2026); Crypto Briefing (Jun
  30), Crypto Times, Tangem, hokanews, coinspot.io (Jul 1-2 2026) on the closure. pump.fun/docs/tokenized-agent-
  disclaimer returns 403 from this container (quoted through search summaries only).
