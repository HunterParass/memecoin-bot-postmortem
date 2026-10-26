# Can the bot be drained, or its secrets leaked? (security round, Oct 12-13 2026, Ideas #309)

(Oct 26: remote control, the update path and the Claude review were reviewed in research/SECURITY_OCT26.md.)

**Short answer.** Before this round, yes: a few ways to lose the wallet existed, all needing something outside to go
wrong first: a tampered Jupiter or PumpPortal response, a malicious commit installed with `/update yes`, or a
Telegram command replayed. None was ever exploited (the bot has only run in paper mode, which signs nothing). They are
fixed in the code, with tests that fail on the old code. A few things only you can do are listed at the end.

Five read-only audits ran in parallel, each with crafted attacks or fake secrets, and every fix was checked before it
went in.

## What was found and fixed

| Area | Finding before the fix | Fix (commit) |
|---|---|---|
| Signing | The profit sweep (USDC) signed Jupiter's `/order` transaction with no check at all, in every mode. `router: auto` signed PumpPortal's transaction after a SOL-only simulation. On the default `/build` route a second Jupiter route could pay someone else from our USDC, a pool instruction other than a trade passed, the on-chain slippage and platform fee weren't read, and the simulating RPC received the signed transaction even when the bot refused it | Nothing third-party built is signed until it passes: one trade per route, the instruction's own on-chain limits match the order, every token account we hold keeps its tokens, owner, delegate and close authority (the "token guard"), and simulation only ever sees the unsigned transaction. Durable-nonce transactions are refused. 13 crafted attacks in `tests/test_signing_guard.py`, 12 of which succeeded before (47c229e) |
| Remote control | `/update yes` installed whatever was on the branch, with the wallet key loaded, after showing only commit titles the pusher writes. Telegram commands were replayed: `/restart yes` could loop for up to 24 h and a command sent while the PC was off ran at the next start. Any member of a group chat, an anonymous admin or a forwarded message counted as the owner | `/update` lists the exact commit (hash, signature, author, files) and installs only `/update <hash>` naming it (`live` added for real money); library or start-up-script changes must be installed at the PC; git and pip never get the secrets. Commands are confirmed with Telegram before acting, ignored after 5 min, and accepted only from the owner's private chat. Dashboard: DNS-rebinding check on the Host header (8ccb1e7) |
| Hostile coins and feeds | A PumpPortal message or a pool on DexScreener could mark a held coin "graduated" and force an early sale at 25% slippage (anyone can open a pool for a curve coin). The pool that prices our exits came from feeds. No check of the mint before a live buy | A feed's graduation is refused when the curve account reads not complete (it still stands when the chain can't be read: missing a real graduation costs more). Graduated coins are priced from their derived canonical PumpSwap pool. A live buy reads the mint first: no mint or freeze authority, no extension beyond the metadata ones (no permanent delegate, transfer hook or fee). 100 sampled pump.fun mints are all plain (f443c4d) |
| Secrets | No leak today: logs, `share`, `doctor`, `status`, the nightly review, the dashboard, Telegram, email, the journal, backups, exports and the whole git history were checked with fake secrets. Latent: tracebacks skipped the log redaction, printing the settings with Rich showed every key, a new wallet file was briefly world-readable and `chmod` does nothing on Windows, `.gitignore` missed wallet files with other names | Tracebacks and the real `.env` values are redacted in logs and `share`; settings print names only; wallet files are created owner-only (icacls on Windows); `.gitignore` covers `*keypair*.json`, `*wallet*.json`, `keys/` (e2ed1e4) |
| The web (incidents) | Real 2024-26 losses came from exactly these routes: poisoned libraries that patch `Keypair` (PyPI "semantic-types", 2025), a compromised `@solana/web3.js` (Dec 2024), fake "pump.fun bot" GitHub repos, Telegram bots' own flaws (Banana Gun, DEXX), tampered transactions to sign (Bybit), durable nonces (Drift, 2026) | Covered above; the rest is in "What only you can do" |

The repository is private, has no secrets in its history, and genuine pump.fun coins carry no dangerous token
extensions today.

## Still open (known, smaller)

- Simulation trusts the RPC. A lying RPC could make a bad transaction look fine; the static checks still hold. A
  second RPC just for simulation would close it.
- `router: auto` (PumpPortal, off by default) can still skim up to ~0.0175 SOL a buy inside its fee slack: keep the
  default `router: build`.
- An urgent sale with the simulation down still gets the static checks but no simulation (so an exit is never
  blocked).
- Libraries aren't pinned with hashes. `/update` from Telegram now refuses library changes, but `pip install` at the
  PC still resolves the newest versions. (Oct 26: fixed. requirements.lock pins them with hashes and `memebot update`
  installs from it; research/SECURITY_OCT26.md.)

## What only you can do (in order of value)

1. **Keep the real-money wallet small.** Fund it with the bankroll only, and move profits (the vault's USDC sits in
   the same wallet) to a separate wallet now and then. That caps any loss at what's in the bot.
2. **Run `memebot live-check --swap` before the first real trade.** The new guard refuses Jupiter instruction types
   it doesn't know; if the check says "unsafe route", tell Claude before going live.
3. **GitHub:** turn on two-factor login (a security key if you have one). Best: have the PC run a branch only you
   can merge (e.g. `release`, protected), and merge Claude's work into it after a look at the diff.
4. **Telegram:** Settings > Privacy and Security > Two-Step Verification (a cloud password), and check Active
   Sessions for devices you don't know.
5. **Keep the wallet key out of the ClaudeBot folder.** Put the keypair file in e.g.
   `C:\Users\<you>\AppData\Local\memebot\wallet.keypair.json` and point `MEMEBOT_WALLET_KEYPAIR_PATH` at it. Never
   use `MEMEBOT_WALLET_PRIVATE_KEY`, never a OneDrive-synced Desktop, never a USB stick.
6. **Limit the other keys:** a spending limit on the Anthropic key, a Gmail *app* password (never the real one),
   restrictions on the Helius key in its dashboard.
7. **Don't install other "solana" or trading-bot packages or GitHub tools into the bot's Python.** The worst real
   attacks came that way.
