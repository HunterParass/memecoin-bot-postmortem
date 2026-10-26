# The books against the wallet (Oct 26, 2026, round 4)

**Short answer.** Each live trade is booked from its own transaction record, and the engine's reconciliation
(engine.reconcile_once) already repairs the *tokens*: it adopts buys that landed unsettled, prices sales of unknown
outcome, closes positions whose tokens are gone and reports coins held without a position. No code checked whether
the *money* adds up. In live mode the cash is overwritten from the wallet every quiet minute (engine.py:3682, and
after each sale at 2904), so any SOL the journal didn't book, or booked wrong, ends up in the cash without a trace:
the equity, the kill switch's peak, the vault and the trade-by-trade P&L stop agreeing with each other, and nothing
says so. The new books check (memebot/portfolio/books_check.py) compares the wallet with the journal every 5 minutes
and 30 s after each trade. It sorts each difference into explained or unexplained, writes a journal row per check,
adds a `memebot doctor` line and alerts on what stays unexplained. It only reports: it never trades and never changes
the books. Paper mode skips it. Tests: tests/test_books_check_oct26.py (22). Not run against mainnet: this container
has no wallet, and nothing was sent.

## 1. Every way the books can drift from the wallet

"Books" means the journal: trade rows (a buy's SOL out, a sale's in, a failed order's fee), positions, the vault's
sweeps. "Wallet" means the wallet's lamports plus every token account's lamports (their rent, wrapped SOL) and
tokens. The error column is the largest the books can be wrong by from that cause alone.

| # | Source | What the code does (file:line) | Handled before? | Largest error | The books check |
|---|---|---|---|---|---|
| 1 | **A buy of unknown outcome** (sent, never settled: timeout, no record, a dropped answer) | live.py:511, 554, 577 return UNKNOWN_OUTCOME; try_enter blacklists the coin and alerts (engine.py:1082); the buy stays in BUYS_IN_FLIGHT and `_adopt_buys_locked` (2992) adopts it from its record, else after ADOPT_WAIT_S from the wallet's tokens for the order's SOL (an estimate `corrections_once`, 3079, fixes later) | Yes, while it is looked up | The stake plus up to 0.006 SOL of new accounts and its fee (0.05 SOL trade: ~0.058). If the buy is dropped by mistake (the wallet read empty twice, 10+ min after), that amount is never booked | Explained (range −(size + 0.008) to 0) while in BUYS_IN_FLIGHT; unexplained after, and its coin shows as an orphan |
| 2 | **A sale whose record never came** (or of unknown outcome) | live.py:548-554 keeps it unknown (never priced from the wallet: finding 5). `_tokens_gone` (3217) and `_close_missing` (3241) price it from its record; without one it waits LOOKUP_GRACE_S (1 h), then the position is written off at 0 and the sale is looked up for CORRECTION_KEEP_S (7 days) | Yes, for 7 days | The sale's whole proceeds (the wallet holds more than the books). After 7 days it's permanent | Explained (fee to no limit) while the position is open or the sale is in LATE_SALES; unexplained after |
| 3 | **Rent and its refund** | A buy's new token account (0.00151 SOL Token-2022, 0.00204 SPL) isn't booked as a cost: it comes back at the close (live.py:545). The buy books the close's fee instead, CLOSE_ACCOUNT_FEE_SOL 0.00001 (live.py:57). `reclaim_accounts` (2872) closes the account after the exit, a daily catch-all (3724) whatever a failed close left | Yes (since Oct 8) | The close costs 5,440 lamports (accounts.py:39-41), less when 8 share a transaction, but 10,000 are booked: the books under-report by ~0.0000046 SOL a trade, ~0.005 SOL after ~1,100 trades. With `close_empty_accounts: false` the buy books the rent as spent while the account keeps it: +rent per coin | Rent is counted wherever it sits (wallet + accounts). Close-fee slack explained (±0.00001 a buy); `close_empty_accounts: false` rent explained |
| 4 | **Failed transactions' fees** | A landed, failed transaction's fee comes from its record (`_fee_paid`, live.py:582), else the fee it was built with; charged to the cash and the position (engine.py:2763-2766) and to the failed trade's row; a failed buy's to the cash (1076). A failed **sweep's** fee leaves the cash (2938) but no trade row: only its attempt record has it. An order of **unknown outcome** that landed and failed paid a fee nobody books | Partly | Unknown-outcome failures: up to ~0.0015 SOL each (urgent sale: 3x a 0.0005 priority fee). Failed sweeps: ~0.0001-0.0006 each | Failed rows' fees and sweeps' fees (order_attempts) are in the ledger; unknown-outcome orders explained while looked up |
| 5 | **pump.fun's volume accumulator** (0.00135 SOL, once per wallet and program: research/LIVE_PATH_OCT26.md #14) | It isn't our token account, so `fill_from_tx` leaves it in the first buy's cost (live.py:75-116): booked as that buy's fee. Not refundable | Yes | 0 when the buy has its record. An estimated buy (no record) misses it: −0.00135 (curve) or −0.0027 (both programs) until corrected | Matches; an estimated entry is explained (±0.008) until its record replaces it |
| 6 | **Dust** | A sale of 99.5%+ of the balance sells all of it (live.py:319); `apply_sell` closes a position with 0.5% or less left (portfolio.py:129); only empty accounts are closed, dust is burned only for mints named by hand (accounts.py) | Yes | 0.5% of a position's tokens | Within 0.5%: "dust", explained |
| 7 | **Airdropped spam tokens** | `_reconcile_orphans` (3307) prices coins without a position and ignores any under `reconcile_min_sol` (3324): spam is usually unpriced, so it was never reported. Someone else paid its account's rent; the daily reclaim closes empty ones (address-poisoning spam) and that rent lands in the wallet unbooked | No | +0.002 SOL a spam account; the token itself is worth nothing to us (its links are the danger) | Alerted once per coin ("never traded": don't open its links); its rent explained (accounts the bot didn't open, tracked since the anchor); `memebot reconcile accept --mint` silences it |
| 8 | **The owner's deposits and withdrawals** | The cash takes the wallet's balance every quiet minute (3682): a deposit becomes equity and raises the kill switch's peak; a withdrawal reads as a loss to `risk.update_equity` (risk/manager.py:59) and can trip the drawdown kill switch or the daily limit. Only the profit sweep counts as a withdrawal (`risk.on_withdrawal`, 2942) | No | The whole amount | Unexplained: alerted on two checks in a row; `memebot reconcile accept` records it as the owner's (it doesn't touch the risk state: below) |
| 9 | **Token-2022 transfer fees** | `mint_problem` (pool_price.py:147) refuses a mint with a transfer-fee extension before every live buy (engine.py:603, 2000); fills read the tokens from the record; SOL has no fee | Yes, by construction | 0 for coins the bot buys | A held coin more than 0.5% short is "short" (alerted), whatever the cause |
| 10 | **A restart mid-trade** | Every live transaction is journaled before it goes out (`trade_in_flight`, store.py:292; BUYS_IN_FLIGHT, engine.py:1044); `run()` adopts landed buys at start (3801); unknown sales are looked up by reconciliation | Yes | As 1 and 2 while unresolved | No anchor until 120 s without an order (a blockhash lives ~60-90 s), and the anchor leaves out every order whose booking may still change: its effect is in the anchor's wallet already |
| 11 | **A crash between the send and the journal write** | A buy whose pre-send journal write fails isn't sent; a sale is sent anyway (live.py:459-471). Then it has no row: the tokens go, the proceeds arrive, `_close_missing` finds no sale to look up and writes the position off at 0. A settlement the journal refuses (a locked database) is retried every minute (`_retry_unsaved`, 1143) | Partly | The sale's proceeds, permanently | Caught: the coin reads "short", then the proceeds stay unexplained after the write-off. Checks wait while a settlement write is pending |
| 12 | **Re-broadcasts** | The same signed transaction, the same signature (live.py:896): it lands once or not at all. A stale route is rebuilt only before signing | Yes | 0. One caveat: "expired" is the main node's block height. A node that wrongly reports a landed sale as expired makes it an ordinary failure (not unknown), so nothing looks it up and its proceeds go unbooked (round 5's one-dishonest-node assumption) | That case shows as #11 |
| 13 | **The vault** | `record_sweep` stores the amount asked (2943) while the cash takes the fill; the sweep's fee is in no trade row; `stable_usd` comes from the USDC measured. The owner moving USDC out (research/SECURITY.md advises it) leaves the vault's books high forever | Partly | ~0.0001-0.0006 SOL a sweep; USDC: whatever was moved | Sweep fees come from the attempt records; the wallet's USDC is compared with the vault (tolerance $0.50 or 0.5%); `accept --usdc` |
| 14 | **A wallet read that straddles a trade** (finding 7) | The trade epoch (`_order_out`, 1151) discards such a read (2904, 3682) | Yes | A whole trade, briefly | The check uses the same epoch, never reads while an order is out, and runs 30 s after each trade |
| 15 | **Jupiter /order's fee estimate** (live.py:390) | Not on the real-money path: a live run refuses any router but `build` | n/a | n/a | n/a |
| 16 | **A dishonest RPC node** | Records count only when `execution.verify_rpc_url` agrees; balances are read from the main node | Stated assumption | Anything | The check reads the main node too: not covered |

## 2. What was built

**memebot/portfolio/books_check.py** (new). The engine starts it in live mode only (engine.py:3832-3835, next to
the reconciliation loop). It ticks every 15 s and makes an RPC call only when a check is due:
`execution.books_check_interval_s` (300) after the last one, or 30 s after the trade epoch moved. It waits while an
order is out, a settlement write is pending or the network is down. Each check makes three reads: `getBalance`, and
`getTokenAccountsByOwner` once per token program (the new `LiveExecutor.wallet_snapshot`, live.py:206). A check whose
reads straddle an order is discarded.

- **SOL.** The anchor is the first quiet check of a live journal: the wallet (lamports + every account's lamports)
  and the journal's booked total, saved in kv `books_anchor`. Each check computes drift = (wallet now − wallet then)
  − (booked now − booked then + transfers the owner accepted). Known causes explain it as ranges: a buy of unknown
  outcome still looked up, a sale of unknown outcome or a late sale still looked up, an estimated buy cost, the
  close fee booked ahead, rent of accounts someone else opened, and rent kept when `close_empty_accounts` is off.
  The part outside them is unexplained. Totals are summed over the whole journal each time, so a correction that
  rewrites an old row counts. Orders unresolved at the anchor are left out for good.
- **Tokens.** Every mint held, against the open positions, with no anchor. Each mismatch gets a class. Explained:
  dust, pending buy, pending sale, written off (an unsellable coin stays in the wallet), accepted. Unexplained:
  airdrop (never traded), orphan, short, extra.
- **Vault.** The stablecoin in the wallet against `vault.state.stable_usd`, plus the USDC moves the owner accepted.
- **Alerts.** One Telegram/email message ("error") and a `books_drift` event when something stays wrong on two checks
  in a row: SOL beyond `execution.books_drift_alert_sol` (0.005; again only after it moves by another 0.005), each
  coin once, the vault once. A difference that clears and comes back is reported again. Coins the engine's orphan
  check already alerted aren't repeated.
- **Journal.** One row per check in `books_checks`: status, wallet, rent, drift, the explained range, unexplained SOL,
  vault, token issues, JSON details. Owner entries go in `books_adjustments`. Both tables are created by the module,
  so store.py's schema is untouched. Rows that found nothing are kept 30 days; the rest are kept forever.
- **The owner's side.** `memebot doctor` shows the last check: OK, FIX on a drift, NOTE if unread or stale.
  `memebot reconcile` shows the last check, its explanations, the last 10 checks and your entries.
  `memebot reconcile accept` records the last check's unexplained SOL and USDC as your own deposit or withdrawal;
  `--sol X`, `--usdc X` and `--mint M` record a given amount or token (accepting right after a deposit works too).
  `memebot reconcile rebase` starts measuring again from the next check. The running bot reads these at its next
  check; they don't touch cash, positions, the risk state or trading.

Shared files: config.py (2 settings), live.py (`wallet_snapshot`), engine.py (4 lines in `run`), cli.py (the command,
its parser, the doctor line), README (one row). Paper behaviour is unchanged, and certify's fingerprint on the
defaults is unchanged (712b5165 / 12561b7c).

## 3. Tests (tests/test_books_check_oct26.py, fakes only)

The tests use a fake chain whose balances move the way a real wallet's do. A buy pays the stake, the fee, the new
account's rent and, once, the volume accumulator. A sale pays its fee. A close returns the rent less 5,440 lamports.
Fills are booked the way `fill_from_tx` books them, and the journal is written the way the engine writes it. Cases
covered:

- A round trip with rent, the volume account and the close; a second buy.
- Paper skipped; `run()` starts the check for real money only.
- Scheduling: waits for orders and pending writes, runs after each trade settles, discards reads that straddle an
  order.
- A failed read is journaled and never treated as an empty wallet.
- No anchor until quiet after a restart; the anchor survives one.
- Deposit and withdrawal alerted on the second check, cleared by `accept`; `rebase`.
- A failed order's fee booked; an unbooked fee explained while it is looked up; a failed sweep's fee taken from its
  attempt record.
- A buy of unknown outcome: explained while looked up, adopted with no drift, alerted if dropped.
- An order unresolved at the anchor never reads as drift.
- A late sale: explained, then alerted after the week; or corrected with no drift.
- A sale sent without its journal row is caught.
- An estimated buy cost is explained until its record corrects it.
- An airdrop is alerted once, its rent and an empty spam account's reclaimed rent are explained, and `accept --mint`
  silences it.
- Dust versus a real shortfall; a written-off coin still in the wallet; rent kept with `close_empty_accounts` off.
- Vault: a sweep and its fee match; a USDC withdrawal is alerted, then accepted.
- `LiveExecutor.wallet_snapshot`.

Five mutants were each caught: no exclusions at the anchor, no pending-sale range, no sweep fees, no foreign-rent
range, no straddle guard.

## 4. Not covered, and what to decide

- **The risk state still takes a withdrawal for a loss.** Accepting it here doesn't change the kill switch's peak. If
  a withdrawal trips it, `memebot reset-kill-switch`. A follow-up could hand accepted transfers to
  `risk.on_withdrawal` through a kv request the engine picks up, the way `kill_switch_reset_at` works.
- **It only reports.** A large unexplained loss of SOL doesn't pause buying. Whether it should (e.g. stop new buys
  past −0.02 SOL unexplained) is the owner's call.
- **Edge cases the ranges don't cover** (each ≤ ~0.002 SOL or rare): a spam account closed and re-created at the
  same address; an account of a coin the bot once traded re-created by an airdrop; two unknown sales of one position
  on both sides of an anchor, booked as one row; a sweep whose attempt record failed to write.
- **One dishonest RPC node** can fake the balances this reads (#16).
- **First live week:** look at `memebot reconcile` daily. The close-fee slack, the volume accumulator and the first
  real fills are where the books and the wallet will first disagree, if they do.
