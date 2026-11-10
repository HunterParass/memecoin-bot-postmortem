# Can the pool's first 30 seconds call the jackpots better than "1.1x"? (Nov 8-10)

## In plain English

- **Verdict: NO. Keep the 1.1x rule as it is.** Nothing changes in the bot.
- I read the first 30 s of 345 pools on-chain (F's own graduated buys, Sept 25 - Oct 16) and tried 35 other g+30
  rules that use how busy the pool is, or the SOL that came in.
- The rule that looked best on the earlier coins did **worse** than 1.1x on the later ones: **-2.6 points a
  graduated buy [90%: -6.2, +0.9]** (the other split: -1.9 [-4.9, +0.9]). None of the 35 beat 1.1x.
- Why: the price at g+30 already holds the useful part. "Net SOL in" is the price in other words. How many trades,
  failed trades and snipers there are says nothing about the result at 300 s (correlation +0.03, -0.01, +0.01).
- The 1.1x rule kept 9 of the 10 jackpots (3x or more) in the sample.
- Who buys (apps or bots, sniper dumps) could only be read on 8 coins: too few to say anything. Not worth more
  requests: the Helius budget is full.
- What to do: nothing. No forward test proposed.

**How to read this.** VERIFIED = measured here on-chain (public RPC, read-only) or computed from F. REPORTED = a
third party's claim. Points are points of the stake. Blinding: only coins graduated before Oct 17 (the script
refuses later ones); F is already-read data. No exposure to log.

## 1. What was read (VERIFIED)

`research/g30_call_study.py` (the method is in its docstring; the per-coin table is
`research/g30_call_features.csv`).

- **Coins:** F's 1,132 graduated rule buys in a fixed random order (seed 30); the run stopped at 352, of which 345
  were usable. A random sample of the whole period, Sept 25 21:45 - Oct 16 21:25 UTC.
- **A coin, ~6 requests:** the boost vault's signatures (the migration and the agent's buys), the pool's signatures
  from the migration to g+30 (counts and failures; no wallets), and three transactions: the migration, the last
  pool trade by g+30, and the agent's buy at 294-306 s. Prices come from the pool's two balances plus the 17.58
  virtual SOL, as the bot prices a pool.
- **x30** = the price at g+30 over the nominal graduation price: the hybrid's own number.
- **The 300 s price** = the price just before the agent's buy at 294-306 s (our sale lands 1-3 s after that buy).
- **Entry** = the replay's fill where F has it, else F's median (0.893 of the graduation price).
- **Deep reads:** every pool transaction in g..g+30 decoded for 8 coins (933 transactions).

| The pool's first 30 s, 345 coins | median | 10% | 90% |
|---|---|---|---|
| Successful trades (agent left out) | 360 | 72 | 1,124 |
| Failed transactions | 274 | 98 | 1,116 |
| Trades in the migration's slot and the next two (snipers) | 11 | 1 | 17 |
| Net buyer SOL by g+30, agent left out | -0.7 | -14.1 | +13.7 |
| x30 | 1.03 | 0.73 | 1.39 |
| Price at ~300 s (x the graduation price) | 1.05 | 0.27 | 1.69 |

- The pool opens at 1.00x the graduation price (10%-90%: 1.00-1.02).
- 25 pools had more than ~4,000 transactions in 30 s; their trade count is a lower bound (busier than every cut).
- x30 was at 1.1x or more on 130 of 345 (38%). Jackpots: 10 at 3x the entry, 25 at 2x.
- Two things the code had to handle: a failed migration attempt can come before the real one, and pump.fun
  sometimes funds the vault and creates the pool in two transactions.

**Cross-check against F.** On 340 coins the on-chain "x30 under 1.1" call agrees with F's replayed hybrid on 82%
(F's replay used 1-minute candles for many coins). The hybrid's gain coin by coin ranks the same way (rank
correlation +0.72).

## 2. The test (fixed before any result was computed)

- **Today's rule (H0):** hold if x30 >= 1.1, else sell at g+30.
- **35 candidates, all judged at g+30:**
  - price only: hold at 1.0 / 1.05 / 1.2
  - price AND busy: x30 >= X and the trade count in the top 67% / 50% / 33% (cuts from the training coins)
  - busy only
  - price OR busy
  - net buyer SOL >= 0 / 2 / 5 / 10
- **Score:** points a graduated buy against the plain 300 s sale: (sale price - 300 s price) / entry x 100, 0 for a
  held coin. Prices only (the same sale costs on both sides). 90% intervals by resampling coins (2,000 draws).
- **Walk-forward:** pick the best training mean, score it once on the test coins against H0, coin by coin.
  - Primary: train Sept 25 - Oct 8 (193 coins), test Oct 9 - 16 (152).
  - The topic's split: train Sept 25 - Oct 1 (35 coins), test Oct 2 - 16 (310).
- **A candidate wins** only if its out-of-sample difference to H0 has a 90% interval above 0.

## 3. Results (VERIFIED)

**What goes with the 300 s result** (rank correlation, training coins, primary split):

| x30 | net buyer SOL | trades | failed | snipers | trades in 0-10 s | opening price |
|---|---|---|---|---|---|---|
| +0.44 | +0.44 | +0.03 | -0.01 | +0.01 | +0.03 | +0.01 |

Net SOL and the price carry the same information: in a pool the price is set by what came in. The counts carry
none. Jackpots by trade count (training thirds): 2 of 63, 0 of 66, 4 of 64: no pattern.

**Walk-forward:**

| Split | Picked on training | Picked, test | H0, test | Picked minus H0 |
|---|---|---|---|---|
| Primary | hold if x30 >= 1.1 OR trades in the top 67% | -1.6 [-5.3, +1.7] | +1.1 [-4.0, +5.8] | **-2.6 [-6.2, +0.9]** |
| Topic's | hold if x30 >= 1.2 OR trades in the top half | -1.7 [-4.6, +1.0] | +0.1 [-3.4, +3.8] | **-1.9 [-4.9, +0.9]** |

**Every candidate out of sample:** none of the 35 has an interval above 0 on either split.

- The best: "hold if net SOL >= 0": +0.8 [-1.8, +3.7] and +1.1 [-0.7, +3.1]. Noise, and it is a price rule in
  disguise (about "hold at 1.0x and up").
- Busy-only rules are the worst: top third -6.6 [-11.2, -2.0] and -4.4 [-8.0, -1.0]. A busy pool is not a jackpot.
- A higher bar (1.2x): -2.1 [-4.9, +0.4] and -1.5 [-3.6, +0.5]. Lower bars (1.0, 1.05): within +-1.5 of 1.1x.

**Jackpots kept by the 1.1x rule:** 9 of 10 at 3x (6 of 6 training, 3 of 4 test); 19 of 25 at 2x.

**A side finding, not a verdict.** In this sample the hybrid itself is about level with the plain 300 s sale:
-1.1 [-5.5, +3.3] on Sept 25 - Oct 8 and +1.1 [-4.0, +5.8] on Oct 9 - 16. The earlier study had +4.4 [-0.2, +8.6]
on 270 coins (Ideas #283). The intervals overlap, the pricing differs (here the price just before the agent's
buy, there 1-second candles 2 s late), and the bot's own "paper vs shadow by exit" line is the registered place
to read it. No change proposed.

## 4. Who trades in the first 30 s (8 coins, VERIFIED; too few for a rule)

| x30 | 300 s result | Trades | Buyers | Buy SOL | Sell SOL | Via another program | Snipers | Bought | Dumped by g+30 |
|---|---|---|---|---|---|---|---|---|---|
| 0.10 | -89% | 12 | 3 | 0.8 | 3.6 | 75% | 0 | 0 | 0 |
| 0.86 | -86% | 140 | 63 | 9.2 | 17.0 | 81% | 11 | 1.1 | 0 |
| 0.99 | +25% | 220 | 136 | 13.0 | 14.6 | 8% | 9 | 0.7 | 0 |
| 1.08 | +63% | 18 | 16 | 2.8 | 0.9 | 28% | 8 | 2.1 | 0.9 |
| 1.13 | +46% | 189 | 140 | 15.0 | 10.9 | 9% | 7 | 2.4 | 0 |
| 1.13 | -2% | 191 | 129 | 13.8 | 10.5 | 38% | 7 | 2.2 | 1.0 |
| 1.18 | +35% | 42 | 30 | 7.7 | 2.7 | 38% | 10 | 5.2 | 0.6 |
| 1.36 | +83% | 90 | 57 | 24.2 | 9.9 | 34% | 4 | 0.4 | 0.2 |

- **Distinct buyers** follow the trade count (rank correlation +0.93), so the 345-coin test already covers them.
- **Programs:** 71% of the 879 transactions call PumpSwap directly. The rest go through other programs:
  FLASHX8D.. 10%, 6Vo3245e.. 5%, DF1ow4ts.. 4%, Jupiter v6 3%, others 7%. I could not match these addresses to
  Axiom, Photon, GMGN or Trojan, so "retail app share" here means "through any other program". Apps that call
  PumpSwap directly and pay their fee by a transfer would count as direct.
- **Sniper dumps are small:** snipers (4-11 wallets a coin) sold 0-1 SOL by g+30. They mostly still hold at g+30.
- The two crashes had the highest share through other programs (75%, 81%). Two coins. A hint, nothing more.
- These pools are the quieter ones (deep reads skipped pools over 250 transactions to spare the shared RPC).

## 5. Limits

- 345 coins, 10 jackpots: a real gain under ~3 points a buy could hide in these intervals. Reading the other 780
  coins would narrow the trade-count answer, but its correlation is +0.03: there is nothing to narrow.
- Who buys (apps, snipers) is the untested part. A proper test needs ~150 requests a coin on a few hundred coins:
  ~15 hours on the public RPC, or Helius credits the bot doesn't have. I don't recommend it: the one hint is on 2
  coins.
- The 300 s price is the price before the agent's buy, not the bot's fill. Both exits use the same pricing, so the
  comparison between rules holds; the levels are before costs.

## 6. What to do

1. Nothing in the bot. The hybrid stays at 30 s and 1.1x; the fingerprint (1eef0f8e) is untouched.
2. No forward test: no candidate earned one.
3. If the owner ever wants the "who buys" question answered, the script's `deep` command does it; budget the
   requests first.

## Files

- `research/g30_call_study.py`: collect / deep / report / features.
- `research/g30_call_features.csv`: 345 coins, mechanism features and their pre-Oct-17 prices.
- `tests/test_g30_call_study.py`: 6 tests (prices from balances, the rules, the cuts, the event decoding).
- Raw reads: `data/g30_call/` (not in git).

```
python research/g30_call_study.py collect --hours 3     # resumable; public RPC, one request every 3.4 s
python research/g30_call_study.py deep --coins 8
python research/g30_call_study.py report
```
