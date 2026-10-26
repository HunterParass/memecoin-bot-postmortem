# BOOST buyback monitor (Oct 26)

BOOST's whole edge is pump.fun's buyback after each graduation. The bot used to learn about a change in the buyback
from its shadow results, which lag by days and are noisy. Now it reads the buyback itself from the chain, ten minutes
after each graduation. That covers the bot's own coins and a sample of the others. It sends one Telegram/email message
when a number changes. Code: `memebot/strategy/buyback_watch.py`. Calibration: `research/boost_monitor_calibrate.py`.

**At a glance:** about 1 h from a change to the alert (35-45 min if coins stop getting boosted), a false-alarm bound
under 0.1 a year, ~60-80 RPC requests an hour. The alert never trades. Only PumpSwap's on-chain switch pauses buys, as
before.

## 1. What the bot already watched

| What | Where | How often | What it does |
|---|---|---|---|
| PumpSwap global config: `boost_enabled`, the buyback's 5,000 bps, pool fees | `engine.boost_watch_once`, `data/pumpswap_config.py` | hourly (first read at start) | an "error" message on any change; `boost_enabled = 0` pauses BOOST buys, paper too |
| Program redeploys (curve, PumpSwap, fees) | `engine.program_watch_once` | hourly | an "error" message |
| Held coins' pool BOOST (virtual SOL plus kept fees, first pool read) | `_note_pool_boost`, `_pool_boost_watch` (#241) | once a held coin | a "status" message when 3 of the last 5 held coins are 10%+ off 17.585 |
| The agent's buys on held coins (the mint's supply falls along with the pool's tokens) | `fast_exits_once` (#263) | every 2 s while held | no alert: it times the sale (294-306 s) |
| pump.fun's `boost_mode` for held coins | `boost_mode_once` | every 10 s until the sale | no alert: the report's buyback line (#287) |
| The agent's buy times on the rule's coins (pump.fun's trades API) | `decision_paths_once` (`agent_buys`) | ~2.5 h+ after the decision | no alert |
| Shadow graduation share | `_grad_watch` (#232), the shadow gate | per closed shadow trade | a heads-up below 80%; real money off at the fail-fast cut |
| Every graduation the stream reports | `graduates` table and its 24 h follow-up | each | no alert, and no buyback data |

The gaps:

- Nothing measured the buyback on coins the bot doesn't hold. At most 2 coins are held at a time, and only until ~300 s,
  so the end at ~340 s is never seen.
- #241 reads the *credited* BOOST, the pool's virtual SOL. It is set when the coin migrates and stays put even if the
  agent stops buying.
- `boost_mode` depends on pump.fun's web API, which is behind Cloudflare (watch doc, risk 1).
- The boost authority wasn't decoded.
- Nothing counted the share of graduations that get boosted.

## 2. How the buyback works on-chain

This comes from pump.fun's `pump_amm` IDL (pump-public-docs, `idl/pump_amm.json`), checked against live accounts on
Oct 26:

- **GlobalConfig** holds `buyback_basis_points` at byte 899, `boost_authority` at 907 and `boost_enabled` at 939. Live
  values: 5000, `HTVZVEQMBsNanubDPTs3CxDAEGNFQHJY8c1441iy2S5r`, 1. Since this change the decoder reads the authority too.
- **The migration funds the vault.** The migration (`MigrateV2`, usually signed by `9C4nRv…`) calls `init_boost`. That
  funds the **boost vault**, the wrapped-SOL account of the PDA `["boost_vault", pool]`, with **17.584505 SOL**.
- **The authority spends it.** It calls `boost_buy_and_burn(quote_amount_in, min_base_amount_burned)`, spending the
  vault into the pool and burning the tokens it buys. The **last buy closes the vault** (42 of 42 coins in the first
  pass).
- **The pool's virtual SOL keeps the funded amount**, which is why the #241 watch can't see the buying itself.
- **Mayhem coins get nothing.** A Mayhem coin's migration names the vault but never funds it. CORRECTED Oct 26
  (research/QUOTE_COINS_BOOST_OCT26.md): coins quoted in USDC or PUMP do get a buyback, paid from a vault in their own
  quote token (20.69% of the quote, the same agent and rhythm); this monitor looks only for a wrapped-SOL vault.
- **The vault's history has extra transactions.** Besides the buys, other wallets retry the migration in the first
  0-3 s (0-3 retries a coin), and some buys fail (0-9 a coin, once 60+). The monitor counts only the transactions in the agent's
  rhythm: back from the last one, gaps of 8-60 s.

## 3. What the monitor reads, and what it costs

From the graduations the stream reported, the monitor reads the bot's own coins (any coin in the shadow book) and the
newest others. It reads 12 an hour that are SOL-quoted and not Mayhem. A Mayhem or other-quote coin costs one read and
doesn't count against the 12. Each coin is read ten minutes after it graduates. A buyback still running is read again
every 5 min, up to 30 min.

| Request | For | Gives |
|---|---|---|
| `getMultipleAccounts` (pool and vault; shared by the coins of one pass) | every coin | SOL-quoted?, Mayhem?, the credited BOOST, SOL left in the vault |
| `getSignaturesForAddress(vault, 1000)` | SOL, not Mayhem | the migration's time, the buys' times: count, first, last, median gap |
| `getTransaction` (the migration) | boosted | what the vault was funded with |
| `getTransaction` (the last buy) | boosted | the vault before that buy, the SOL it put in the pool, who signed |

Per coin that's **4 requests for a boosted coin and 1 for an ineligible one**. These were counted on the fake RPC in
`tests/test_buyback_watch.py` and match what the calibration made.

- **SOL spent:** the vault after the migration, minus the vault before the last buy, plus what the last buy put in the
  pool. Only token balances are used, so no event layout has to be kept up to date.
- **Requests per hour at the defaults:** ~12 × 4 + ~12 × 1, plus 4 for each graduation of the bot's own coins. That's
  **about 60-80 an hour (1.5-2k a day)**. One held coin's 2 s pool poll alone is 1,800 an hour.
- **Its own RPC client:** 1 request/s on a private RPC, 0.5 on the public one. It never queues the requests that price
  open positions.
- **Lowering the cost:** if your provider charges more for history calls, set `strategies.boost.buyback_watch_per_hour`
  lower. At 6 the cost halves and detection takes twice as long. `buyback_watch: false` turns the monitor off.

## 4. Calibration (read-only, public RPC, Oct 25 02:06 - Oct 26 03:03 UTC)

I took 120 graduations, evenly spaced, from the migration wallet's last 1,000 transactions. Each was read by the
monitor's own `probe()` at 0.8 requests/s:

```
python research/boost_monitor_calibrate.py --n 120 --out <file>
```

- **Which coins:**
  - 110 were SOL-quoted, 9 were quoted in other tokens, and 1 couldn't be read (rate-limited).
  - **48 of the 110 were Mayhem** (44%, none funded).
  - **62 of 62 of the rest were boosted.** A first pass on 68 other migrations agrees: 42 of 42 boosted, 17 Mayhem
    unfunded, 9 other quotes.
- **Per boosted coin (62):**
  - **SOL bought: 17.584505 on all 62** (sd 0.4 µSOL). It equals the vault's funding and the pool's virtual SOL.
  - **Buys: 26-31** (median 29, 5-95% 28-30).
  - **Median gap: 12 s on all 62.** Single gaps run 11-13 s, sometimes 24-36 s when a turn is missed.
  - **First buy: median 2 s** after the migration (5-95% 1-7 s; 18, 20 and 34 s once each).
  - **Last buy: 328-357 s** (median 340.5, 5-95% 329-351).
  - **Signer: HTVZ… on 62 of 62.**
  - No buyback was still running ten minutes in.

## 5. Rules, thresholds, expected false alarms

For each number, the monitor takes the last 20 coins that have it. The baseline is the median of the coins read in
the 7 days before those 20. Until there are 30, Oct 26's values stand in. A change means k of the 20 sit outside the
band, on the same side.

The "back" message comes when at most k/3 of the 20 are outside. One message lists everything that changed at once.
The alert state is kept in the journal (kv `buyback_watch`), so a restart doesn't repeat it.

| Number | Oct 26 | Band (the larger of) | k of 20 | Outside on Oct 25-26 |
|---|---|---|---|---|
| SOL bought per coin | 17.58 | ±5% (16.71-18.46) | 12 | 0 of 62 |
| Buys per coin | 29 | ±3 / ±10% (26-32) | 12 | 0 of 62 |
| Seconds between buys (median) | 12 | ±2 s / ±25% (9-15) | 12 | 0 of 62 |
| First buy after graduation | 2 s | ±20 s (to 22 s) | 12 | 1 of 62 (34 s) |
| Last buy after graduation | 340 s | ±20 s / ±6% (320-360) | 12 | 0 of 62 |
| SOL graduations boosted | 100% | below 50% = not boosted | 7 | 0 of 104 (both passes) |
| Buys signed by the config's authority | 100% | | 12 | 0 of 62 |
| Graduations whose pool it could read | ~92% | | 15 | 9 of 120 (other quotes) |

The last-buy band is set by the sale: the bot sells on the agent's buy from 294 s, by 306 s at the latest. The rule
fires once most coins end before ~320 s, while the sale still lands inside the buyback.

**False alarms.** I took the 95% upper bound of each per-coin outside rate: 3/62 = 4.8% where none was seen, and
3/104 = 2.9% for the share boosted. The chance that 20 normal coins put k outside is then:

- **The continuous numbers (k = 12):** at most 1.4e-11 a check. That's under 1e-5 a year even if each of the ~220k
  yearly checks were independent.
- **Share boosted (k = 7):** at most 9e-7 a check. That's about 0.005 a year over independent 20-coin windows, and
  under 0.1 a year if every check counted on its own.
- **Readable (k = 15):** with other quotes at 7.5-13%, about 1e-10 or less: nil.

The realistic risk is a measuring fault, not chance. For example, a node that returns a short signature list would
undercount the buys. Against that: the read waits 10 minutes, takes up to 1,000 signatures, skips a list that fills
the page, and keeps an unreadable coin out of the numbers.

**Detection time.** The monitor reads 12 eligible coins an hour plus the bot's own:

- **A smaller buyback, fewer buys, another rhythm, an earlier end, another signer:** about 1 h after the change, plus
  the 10-min wait.
- **Coins no longer boosted:** 7 eligible coins, about 35-45 min.
- **Partial cuts:** half the coins cut is caught in 94% of 20-coin windows, a third in 51% (and soon after over sliding
  windows).
- **The official switch:** within the hourly config read, as before.
- **The shadow gate, for comparison:** it needs 50 closed shadow trades, which takes days.

## 6. What the owner sees

- **Telegram and email** (kind `error`, sent right away), for example:
  > pump.fun's BOOST buyback looks different on-chain: SOL bought per coin fell from 17.58 SOL to 9.00 SOL (12 of the
  > last 20 coins under 16.71 SOL); buys per coin fell from 29 to 15 (12 of the last 20 coins under 26); last buy after
  > graduation fell from 339 s to 171 s (...). Nothing in the trading changes by itself (only the on-chain switch
  > pauses buys); the shadow results will show it days later. research/BOOST_MONITOR_OCT26.md says what to check;
  > `memebot report` has the buyback line.

  When it recovers, a `status` message: "pump.fun's BOOST buyback is back inside its usual range: ...".
- **`memebot report`**, after the buyback line:
  - "BOOST buyback on-chain: N graduations read in 8 days, the last 4 min ago; over the last 20 boosted: 17.58 SOL a
    coin in 29 buys 12.0 s apart, the first 2 s and the last 340 s after graduation; 20 of the last 20 SOL graduations
    boosted, signed by HTVZVE…; inside its 7-day range". On a change, it ends "CHANGED: …" instead.
  - "PumpSwap's BOOST switch (read hourly): ON, 5000 bps of fees to the buyback, authority HTVZVE…".
- **`memebot doctor`:**
  - **FIX** "pump.fun's BOOST buyback is switched OFF on-chain: BOOST buys are paused", or "BOOST buyback changed: …".
  - **OK** with the line above when nothing changed.
  - **NOTE** when nothing has been read yet, or no graduation in 6 h (check the migration stream).
- **The journal:** each graduation's numbers are kept in the `buyback_probes` table, and each message is an event with
  kind `boost_buyback`.

## 7. What to do on each alert

The monitor never changes the trading. A real-money pause is your call, with `/pause` in Telegram (new entries stop; open coins keep their exits).
In paper, keep running: the shadow book then measures the new regime.

- **Switch OFF (the config message, `boost_enabled True -> False`):** nothing to do. BOOST buys are paused, paper too.
  Held coins sell as usual and nothing is force-sold. Buys resume when the config says ON again.
- **SOL bought per coin fell:** a smaller buyback means a smaller pop to sell into. Pause real money if it fell by a
  quarter or more. Read the shadow results over the next days. Re-run the calibration script for the new numbers.
- **The end moved (last buy earlier), fewer buys, or another rhythm:** the agent-timed sale (294-306 s) relies on a
  buy every ~12 s until ~340 s. If most coins now end before ~306 s, the sale lands after the buyback: pause real
  money until a replay finds the new sale time. A later end is probably harmless.
- **First buy later:** the buyback starts late. Watch the hybrid's g+30 calls and the next days' results.
- **Fewer SOL graduations boosted:** pump.fun has narrowed BOOST to some coins, or stopped funding vaults without the
  switch. The `buyback_probes` rows with state `unboosted` list the coins. Compare them with the boosted ones (cashback
  flag, creator fee, …). Pause real money until the rule can tell them apart.
- **Another signer:** the hourly config message should say so too, since `set_boost_authority` changes the config.
  If it doesn't, look at one of the buys on an explorer. The program only lets the configured authority spend the
  vault, so a code problem is more likely.
- **Pools it can't read:** pump.fun changed how coins migrate (a new pool or program). Check the program-slot
  messages. The monitor is blind until it's updated.

## 8. The on-chain switch

`boost_enabled = 0` already did the right thing, and I checked it: `_boost_can_buy` refuses every BOOST buy, paper
included. Nothing else reads the flag, so open positions keep their normal exits and nothing is force-sold.

- **Read failures:** a failed read keeps the last known state.
- **Restarts:** after a restart the flag is clear until the first read, which runs as the loops start.
- **Upgrading the bot:** this change also stops a config field the bot only starts reading (the authority) from
  counting as a change. Without that, the upgrade would have sent a false "settings changed" message.

No new pause logic was needed.

## 9. What didn't change

- **The certification fingerprint is unchanged:** `policy_fingerprint` with the default `Config` is **212d7ad3**
  before and after the change, and the example config's is the same. The new settings
  (`strategies.boost.buyback_watch`, `buyback_watch_per_hour`) aren't read by it.
- **Trading code is untouched.** The engine gains an attribute, one method and one 60 s loop, and the settings check
  now ignores a field it newly decodes.
- **Tests:** 13 new tests in `tests/test_buyback_watch.py`, using a fake chain and no network. The full suite passes.

## 10. Blinding

Every number here is mechanism data for coins that graduated Oct 25-26: amounts, counts, timings, the signer, and
whether a coin was boosted. I computed no prices or returns. The only pool balance used is the pool's SOL account
before and after the last buy, taken as a difference (what that buy put in) and never printed. I never read the
pool's token reserves, and I opened no journal.
