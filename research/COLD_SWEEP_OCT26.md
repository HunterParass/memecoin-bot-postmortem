# Cold sweep: profits out of the hot wallet (Oct 26 2026, round 4; Ideas #32)

**Short answer.** Today every profit stays behind the trading wallet's key, the profit vault's USDC included: the
vault swaps SOL to USDC *inside the same wallet*. Any code that runs on the PC can read that key
(research/SECURITY_OCT26.md), so a compromised PC loses the stake, every profit made so far and the vault. The new,
optional **cold sweep** moves what the bankroll holds above `cold_sweep.keep_sol` (your stake budget), and the
vault's USDC, to a wallet you hold on a hardware wallet or a phone. The PC knows only its public address, so what
has left can't be taken from the PC. It is off by default, moves real money only (paper says once a day what it
would move), and changes nothing while off (its settings are not in the certification's fingerprint).

What a compromised PC can then take: `keep_sol`, plus at most what built up since the last sweep (normally under a
minute's worth, more while the daily cap or a new address's 24 h hold is holding it back), plus any coins still held.
What it can't take: anything already swept.

## 1. Where profits go today

| Step | Code | Where the money is |
|---|---|---|
| A position closes with a profit | `Engine._on_closed`, engine.py:2868 `self.vault.on_close(pnl)` | `profit_sweep.stable_pct` (50%) of it is queued; the rest stays as SOL in the trading wallet. With `money_manager.enabled` nothing is queued until the bankroll reaches its target, then everything above it |
| The queue reaches `min_sweep_sol` (0.1) | `_maybe_sweep` / `_sweep`, engine.py:2914-2952 | `executor.swap_to_stable(...)` |
| Live | `LiveExecutor.swap_to_stable`, execution/live.py:909 | A Jupiter /build swap SOL -> USDC. `route_build.check_route` (`_check_swap`, route_build.py:320) only lets the swap pay **into our own token account**, so the USDC lands in the trading wallet's USDC account |
| Paper | `PaperExecutor.swap_to_stable`, execution/paper.py:268 | Simulated |

"The bot never trades the vault" (portfolio/vault.py) is a rule of the bot's own code. It keeps profits from being
traded away. It does nothing against someone holding the key: one SPL transfer moves the USDC, one System transfer
the SOL. The signing guard, the simulation and the price floors only check transactions the bot itself builds.
An attacker signs their own.

**What the owner can lose if the PC is compromised** (a pushed commit, a poisoned library, malware: section D in
SECURITY_OCT26.md): the whole trading wallet. That is the stake, every profit kept as SOL, the vault's USDC, and any
coins held. A key in `.env` or a keypair file is read in paper mode as much as live. After a GO at 0.05 SOL stakes
on 5-10 SOL (research/TAILS_OCT26.md), everything the bot ever made adds to that number, month after month.

## 2. The design

```
minute pass (record_equity_once), nothing in flight, not /pause'd, live: kill switch off and cash confirmed
  -> ColdSweep.step (memebot/execution/cold_sweep.py), inside the engine's sweep lock
     1. read the pin (~/.memebot/cold_address.json); none, unreadable or the trading wallet itself: alert once, stop
     2. a new or changed address: alert now (Telegram + instant email), hold it hold_hours (24) from now
     3. paper: once a day "would move X SOL (and $Y USDC) to ABCDEF...UVWXYZ"; stop
     4. settle any earlier sweep still open (sent, outcome unknown): look it up by signature; while one is open, stop
     5. SOL: min(bankroll - keep_sol, daily_cap_sol - last 24 h), and no more than the wallet holds beyond
        risk.reserve_sol + 0.01; nothing under min_sweep_sol
     6. build one System transfer -> check_transfer -> simulate -> sign -> journal "sent" -> send -> settle -> journal
     7. USDC (cold_sweep.usdc), once the vault has banked min_sweep_usdc more than went cold: all of our USDC
        account, within daily_cap_usdc;
        the same steps with an idempotent create of the cold wallet's USDC account and one TransferChecked
```

- **Settings** (`memebot set cold_sweep.KEY=VALUE`): `enabled` false, `keep_sol` 5.0 (the bankroll kept for
  trading: cash plus open positions at cost, or at their value when they're down), `min_sweep_sol` 0.1, `daily_cap_sol` 2.0, `usdc` true,
  `min_sweep_usdc` 10, `daily_cap_usdc` 500, `hold_hours` 24. There is **no address setting**. `memebot set
  cold_sweep.address=...` is refused and points to `memebot cold-address set`.
- **The address**: `memebot cold-address set ADDRESS` writes `~/.memebot/cold_address.json` (owner-only), outside
  the bot's folder. It refuses an address that isn't a wallet's (off the ed25519 curve: a token account or a
  program's account; a program's or a mint's address; the trading wallet itself). It refuses to run without an
  interactive terminal. It prints the address in groups of 4 and asks you to type its first 6 and last 6 characters
  **as your cold wallet's own screen shows them**. `show` prints it; `clear` removes it, after you type `clear`.
- **The guard** (`check_transfer`, the same approach as route_build's signing guard, read from the compiled message
  that is signed): our wallet is the only signer, no lookup table, only a compute limit and price (paying at most
  0.0002 SOL in priority fee), then exactly one System transfer from us to the pinned address of exactly the
  computed lamports. For USDC: one TransferChecked of exactly the computed units of that mint, from our associated
  account to the pinned wallet's associated account (both derived locally), after at most one idempotent create of
  that account for that wallet. Anything else is refused before signing: another program, an Approve or
  CloseAccount, a second transfer, another destination, another amount.
- **The simulation** (before signing): it must succeed, the destination must gain exactly the amount, and our wallet
  must lose exactly the amount plus at most the fees (plus, for USDC, the new account's rent). It is a second check,
  not the first: the destination and the amount are fixed by the guard whatever the node says.
- **Records**: a `cold_sweeps` row is written *before* sending (status `sent`), so the daily cap counts a sweep even
  if the bot dies while it settles. It is then updated to `landed`, `failed`, `expired`, `unknown` or `dropped`. The
  journal gets an event (`cold_sweep`, `cold_sweep_failed`, `cold_address`, `cold_sweep_problem`,
  `cold_sweep_paper`). Each try also writes an `order_attempts` row with side `transfer`, strategy `cold_sweep`,
  its steps, signature, fee and outcome.
- **Messages**: each sweep is sent as `status` (Telegram, and an instant email by default). It names the address
  (`ABCDEF...UVWXYZ`), the signature and the 24 h total against the cap. An address change, a refusal or a missing
  pin is sent as `halt`.
- **One at a time**: a sweep whose outcome isn't known blocks the next until a node says what became of it (or, 10
  minutes on, that it never landed). A transaction byte-for-byte equal to an earlier sweep (a node handing out a
  stale blockhash) is refused: the network would drop it as a duplicate, and the earlier one's "confirmed" would
  book a sweep that never happened.
- **The books**: SOL swept is a withdrawal (`risk.on_withdrawal`), as the vault's sweep is, so it never trips the
  drawdown kill switch. A sweep of unknown outcome is booked as if it landed. If it didn't land, the minute's wallet
  read puts the cash back. The daily summary's "since the start" result counts SOL moved to the cold wallet, as it
  counts the vault, and adds a line: moved so far, the last 24 h against the cap, the address.
- **Stopping it from the phone**: `/pause` stops sweeps as well as entries. No Telegram command can set or change
  the address (test).

## 3. Threat check: a tampered config pointing the sweep to an attacker

| Attack | What stops it | Test |
|---|---|---|
| config.yaml gets `cold_sweep.address: <attacker>` (a commit, a pasted "fix", the Claude review's proposal applied by hand) | There is no such setting. The config loader drops unknown keys, `memebot set` refuses it, and the address is read only from the pin file. The review doesn't relay `cold_sweep.*` proposals anyway (`review.TUNABLE`) | `test_neither_config_yaml_nor_telegram_can_name_the_address` |
| config.yaml sets `keep_sol: 0`, a huge cap, `hold_hours: 0` | Only moves your own money to your own address sooner. `hold_hours: 0` removes the wait after a change, but not the alert | |
| Telegram (someone inside your account) | No command writes the pin. `/switch` writes its two frozen keys only. `/pause` stops the sweep, and `/resume` can only re-enable a sweep to your address | same test |
| A commit carrying the pin file | It lives in `~/.memebot`, outside the repository. git never writes there | |
| A misread or swapped address at setup (clipboard malware, a lookalike sent to you so it sits in your history: "address poisoning") | You type 6 + 6 characters read off the cold wallet's own screen. 4 + 4 is within a vanity generator's reach: 58^8 ~ 1.3e14 keys, about 1.5 days at an assumed 1e9 keys/s. 6 + 6 isn't: 58^12 ~ 1.4e21, tens of thousands of years | `test_the_address_is_set_at_the_pc_...` |
| A wrong kind of address (a token account, a program, the mint, the trading wallet) | Refused when pinned and again before signing | same, and the guard test |
| Malware rewrites the pin file | The next minute's look sees a changed address. You get an alert naming the old and new addresses, and nothing goes to the new one for 24 h from when the bot noticed, whatever the file claims | `test_a_changed_address_is_told_and_held_...` |
| A malicious RPC node or Jupiter | Nothing comes from them but a blockhash and balances. The transaction is built here, and the guard reads the signed message. A simulation that says something else happened is refused before signing | `..._a_lying_simulation_is_refused` |
| A node that answers "confirmed" for a sweep that didn't land | The books count a withdrawal that didn't happen. The minute's wallet read corrects the cash. `execution.verify_rpc_url` covers fills, not this | |
| Code pushed to the PC (attacker D) | **Nothing in the bot.** Such code can read the key and take the hot wallet directly. It would gain nothing from rerouting sweeps that it couldn't take faster itself. What the cold sweep guarantees is that what already left stays out of reach. The real fix for D is SECURITY_OCT26's protected `release` branch | |

The alert on a changed address is your signal. If you didn't just run `memebot cold-address set` yourself, someone
can write files on the PC, and so read the key. Send `/pause`, then move what is left in the trading wallet from
your phone.

## 4. What it protects, and what it doesn't

It protects:
- Profits already swept: from a compromised PC, a leaked key, a bot bug or a bad sale.
- It holds the hot wallet near `keep_sol` as long as a day's excess stays under `daily_cap_sol` (anything above
  the cap goes the next day). The vault's USDC leaves too.
- With `keep_sol` at the stake budget, the bankroll stops growing past it: no compounding, which is what
  research/TAILS_OCT26.md recommends for the first 60 live days (0.05 SOL stakes on 5-10 SOL, no money manager).

It doesn't protect:
- The stake itself (`keep_sol`), coins held in open positions, or profit made since the last sweep: up to a day's
  worth above the cap, and everything during a new address's 24 h hold.
- The cold wallet's own security: its seed phrase must never be on this PC, in a photo or in a cloud note.
- A phone wallet on a phone that is compromised, or one whose seed phrase is backed up to the same cloud account
  as the PC.
- Mistakes you confirm: the 6 + 6 check only works if you read them off the wallet's own screen.

With the cold sweep on, consider `memebot set profit_sweep.enabled=false`. The vault's SOL -> USDC swap costs a
swap's fees and is a taxable disposition (below). The cold sweep moves SOL as SOL. Keep the vault only if you want
profits in a stablecoin. Its USDC then goes cold too.

## 5. How to set it up

1. **Get a cold wallet.** Best is a hardware wallet that supports Solana: its screen shows the address
   independently of the PC. Second best is a phone wallet (Phantom, Solflare, Backpack) on your phone, never on the
   bot's PC. Write its recovery phrase on paper only. Copy its receiving address (SOL; the same address takes
   USDC).
2. **Pin it at the PC**: `memebot cold-address set <ADDRESS>`. Compare the printed groups with the address on the
   wallet's own screen (the hardware wallet's display, or the phone wallet's Receive page), then type its first 6
   and last 6 characters as the wallet shows them.
3. **Turn it on**: `memebot set cold_sweep.keep_sol=5` (your stake budget), `memebot set cold_sweep.enabled=true`,
   then `memebot restart`. To start carefully, also `memebot set cold_sweep.daily_cap_sol=0.2`.
4. **Expect the alert**: "Cold sweep address pinned: ABCDEF...UVWXYZ. Nothing goes to it before ...". That's normal.
   The first sweep comes a day later, as a message with its signature. Check it on solscan.io and in the cold
   wallet. A fresh journal (the switch to real money uses one) starts the hold again.
5. **To change it**: run `memebot cold-address set NEW` at the PC (alert, 24 h hold). To stop: `memebot set
   cold_sweep.enabled=false`, or `memebot cold-address clear`.
6. **In paper**: the same setup. Once a day it says what it would move, and the daily summary has a line. Nothing
   moves.

## 6. Tax note (Canada; general information, not tax advice)

- **Moving SOL or USDC between two wallets you own isn't a disposition.** The CRA lists "transfer of crypto-assets
  between wallets that you own" among transactions that "do not result in a taxable disposition"
  (research/TAX_CANADA_OCT26.md, section 3.3, VERIFIED there). No gain or loss arises. For capital property your
  SOL's average cost is pooled across every wallet you own (section 3.4), so the cost simply goes with it.
- **The vault's SOL -> USDC swap is a disposition** of SOL (same doc, "Every swap is a taxable event"). Sweeping SOL
  as SOL avoids that event.
- **The transfer's fee** (about 0.0001 SOL) is paid in SOL, which is itself a tiny disposal of SOL (section 3.5's
  reading). For a business it's an expense. The cold wallet's USDC account rent, paid once, stays in an account you
  control: not a disposition, like the token-account rent in section 3.5.
- **Records**: the `cold_sweeps` table and the `cold_sweep` events keep each transfer's time, amount, destination,
  signature and fee (keep them six years, section 3.7). The CRA's list asks for "the wallet addresses used" and each
  year's opening and closing balances, so the cold wallet belongs on it. `memebot tax-export` doesn't list the
  transfers. That is right, since they aren't dispositions, but their fees aren't in it either (fractions of a cent
  each; a follow-up). In Koinly, add the cold wallet as your own wallet, so the transfers import as internal
  transfers, not as sends.

## Files and tests

- `memebot/execution/cold_sweep.py` (new): the pin, `check_transfer`, the builders, `ColdSweep.step`.
- `memebot/config.py`: `ColdSweepConfig`, `Config.cold_sweep`, and the `setting_problem` hint.
- `memebot/engine.py`: `self.cold`; `_cold_sweep` (books the withdrawal); one spawn in `record_equity_once`; the
  daily summary's line and result.
- `memebot/cli.py`: `memebot cold-address`.
- README, Ideas #32.
- `tests/test_cold_sweep_oct26.py`, 16 tests with fakes only: a node that runs transfers on its own ledger,
  throwaway keypairs, a pin in a temporary folder. They cover the guard (destination, amount, fee, extra
  instruction, other signer, unknown program, lookup table, bad destinations, USDC variants), the pin (at the PC
  only, `memebot cold-address` without a terminal, the 6 + 6 check, owner-only file, refusals, clear), config and
  Telegram can't name it, defaults and the fingerprint, a live sweep end to end (hold, signature, exact transfer,
  journal, order_attempts, message, cap), a changed address, a lying simulation, a node that doesn't simulate (no
  alarm, retried), unknown outcomes and settling, a stale blockhash, a sweep interrupted by a stop, USDC, a missing
  pin or the hot wallet pinned, paper's report, and the engine's books and `/pause`.

Left as follow-ups: the dashboard's "since the start" still counts only the vault (`dashboard/data.py`). `memebot
report`'s order-attempt line counts a `transfer` among sales. The tax export leaves out the transfers' fees.
