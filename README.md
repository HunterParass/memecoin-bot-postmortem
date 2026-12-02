# memebot

> **This project is finished.** Start with [FINAL_VERDICT.md](FINAL_VERDICT.md): what was built, the 120+ tests and
> what they showed (the bot lost about 5% a trade on paper, and nothing tested beat simply holding after costs).
> Everything below describes the bot as it was built. No real money was ever traded.

A risk-first Solana memecoin trading bot. It watches new and trending tokens, rejects scams with
hard safety filters, scores what's left, enters only when the expected move beats trading costs,
and manages every position with automatic exits and account-level circuit breakers.

> ⚠️ **Read this before anything else.** Most memecoins go to zero, often within an hour. A bot
> doesn't change that. It applies rules faster and more consistently than a person can. **The bot
> starts in paper-trading mode (fake money, real market data).** Stay there until the journal shows a
> profit over hundreds of trades. Only use money you can afford to lose, from a fresh wallet that
> holds nothing else. Nothing here is financial advice.

**Running it at home:** [docs/RUNBOOK.md](docs/RUNBOOK.md) is the short, current guide (when the PC is back, daily checks, the tests' calendar, updates, the journal, real money, taxes, troubleshooting).

See **[RESEARCH.md](RESEARCH.md)** for the market research behind the design,
**[STRATEGY_RESEARCH.md](STRATEGY_RESEARCH.md)** for what the 2026 evidence says about entries, exits,
filters and sizing, **[CROWD_RESEARCH.md](CROWD_RESEARCH.md)** for who trades against us and how the bot
plans around them, and **[Ideas.txt](Ideas.txt)** for rated ideas that aren't built yet.

---

## How it works

```
 discovery                safety (hard filters)          scoring (0-100)
 ─────────                ─────────────────────          ───────────────
 PumpPortal: new tokens,  mint/freeze authority revoked  momentum, volume acceleration,
   graduations            no Token-2022 traps            buy pressure, organic activity,
 DexScreener: profiles,   holder concentration           liquidity, holder distribution,
   boosts                 RugCheck + Jupiter audit        socials, trade-flow quality
 Jupiter: trending,       serial launchers, dev dumps     minus safety risk points
   top organic            honeypot test-sell
        │                        │ fail = never buy                │
        └──────────► watchlist ──┴──────────────────────► strategies ─► risk manager ─► executor
                    (re-checked                            migration     size, limits,   paper or live
                     every 20s)                            momentum      cost vs edge,   (Jupiter / PumpPortal,
                                                           curve (off)   circuit         signed locally)
                                                           copytrade     breakers
                                                           (off)                             │
                         exits: stop loss · take-profit ladder · trailing stop · time stop ◄─┘
                                emergency (liquidity pulled, crash, creator selling)
                         journal: every token, decision, trade → SQLite (data/memebot.db)
```

### The strategies

| Strategy | What it trades | Default | Risk |
|---|---|---|---|
| `boost` | Watches pump.fun coins from 60% of the graduation market cap (recording curve trades and holders), buys once they reach 85%, sells 5 minutes after graduation into pump.fun's BOOST buyback; no stop (coins crash through stops), gives up after 2 h on the curve. Trades only while its own shadow trades of the last 24 h average above +5% | ON (paper-test it; see [research/POSTMORTEM.md](research/POSTMORTEM.md)) | High |
| `momentum` | Tokens 2h+ old, $300k–$60M market cap, trending up with accelerating volume | OFF (no better than random in the candle replay) | Lowest |
| `migration` | pump.fun tokens that just graduated, after the post-graduation dump settles | OFF (−7.1% a trade after fees on 2,344 graduations) | Medium |
| `curve` | Tokens still on the bonding curve with strong organic buying | OFF | High |
| `copytrade` | Tokens bought by several of *your* tracked wallets in a short window | OFF | Medium–High |
| `swing` | Established memecoins (BONK, WIF, POPCAT…): buy when the daily close crosses above its 20-day average while the memecoin market is rising, sell when it drops back below | OFF (no better than random over a year; experimental) | Medium |

**Why the bot lost money, and why BOOST:** [research/POSTMORTEM.md](research/POSTMORTEM.md) breaks the
migration strategy's average trade into parts. The coins it bought fell 51% in 6 hours on average, the
exits brought that back to −1%, its picks beat random ones by under 3 points, and fees cost 6. BOOST
is the one trade with a structural buyer behind it (pump.fun's own buyback). It runs hot and cold, so
the bot records every BOOST trigger as a shadow trade, even when it doesn't buy. It checks each one
against pump.fun's candles and only trades while those shadow trades are making money. `memebot
report` and the daily summary show the shadow results and whether BOOST trading is on. The same
triggers are also replayed under other rule sets (a tighter or wider stop, selling earlier or later,
a one-minute confirmation, ...), so after a few weeks the report shows which small change would have
done better on our own data. Each closed shadow trade is also replayed second by second on pump.fun's
trade history, with a 2-second reaction time; the report shows how far that is from the 1-minute
candle replay the switch uses.

**Sept 26: the BOOST edge didn't survive realistic fills.** Replayed second by second, coins often crash
through the stop within a second (someone dumps a bag), so stops filled near −50%, not −37%. With that
built into the replays the history is about −6% a trade and has no reliable edge. The bot's replays
now fill stops realistically, so the shadow switch keeps BOOST off unless it really works. Stay in
paper mode. The next test is whether the holders at the trigger predict the dumps (Ideas #172; it
needs a free Helius API key in `.env` as `HELIUS_API_KEY`).

### Protections that are always on
- **Safety filters** cannot be overridden by a high score.
- **Signal confirmation**: a signal must repeat on consecutive checks before the bot buys, which filters out one-tick fake pumps.
- **Cost check**: the bot skips trades where fees, tips and price impact eat the expected profit. Small trades are expensive on Solana.
- **Position sizing** by risk: by default a stop-loss hit costs about 1.5% of the account.
- **Daily loss limit** (8%): new trades pause until the next UTC day.
- **Kill switch** (25% drawdown): everything stops until you run `memebot reset-kill-switch`.
- **Loss-streak cooldown**, token re-entry cooldown, and a permanent blacklist after an emergency exit.
- **Strategy auto-pause**: a strategy whose last 25 trades have a profit factor below 0.8 stops trading and alerts you.
- **Hidden single holders** (entity-linked holders): right before every buy, the bot looks up who funded each
  top-10 holder. Wallets funded by the same source (or by the creator) count as one holder against the
  limits, which defeats "split the supply across 10 wallets" tricks. Exchange wallets are ignored.
- **Round-trip check**: right before every buy, the bot quotes buying at the real position size and then selling what it would receive. It skips the token if the round trip loses more than 12% (honeypot, thin pool or hidden tax).
- **Manipulation tells**: FDV more than 60× liquidity is rejected as fragile. Big moves on very few buys (thin-pool inflation), volume spikes with low organic activity (wash trading), and X links pointing at someone else's tweet ("tweet-riding") all cost score.
- **Internet drops**: if nothing gets through for 45 seconds the bot stops opening trades, keeps retrying,
  and when the connection is back it re-checks open positions straight away and waits 2 minutes for fresh
  data before trading again. You get an email about both.
- **Token-account deposits come back**: every token you buy locks ~0.002 SOL in a token account. The bot
  closes the empty account after each exit to get it back (it matters on a small bankroll).
- **One bot at a time**: a second copy refuses to start, so two bots can never trade the same wallet.
- **Crowd checks** (see "Trading around the crowd" below): a recent copy-trade wave, early buyers who
  haven't sold yet, fast-flipping bots and same-size bump bots all cost score.
- **Tight retry slippage**: a sell that didn't fill is retried at slightly wider slippage, but normal exits
  stay under 12% for their first 3 tries. Loose slippage is what sandwich bots feed on.
- **Stuck positions don't block the bot**: a position that can't be sold for 30 minutes is written off
  (the tokens stay in your wallet) so it stops using up a slot.
- **Live trading needs two switches**: `mode: live` in the config *and* `MEMEBOT_I_UNDERSTAND_THE_RISKS=yes` in `.env`.

### Learning features
- **Outcome tracker**: every token the bot evaluates is saved with its features, then followed for 4 hours
  and labeled (rugged? pumped +50% before -30%?). This is the bot's own training data.
- **Own ML models** (`memebot train`): gradient-boosted rug and pump models trained on that data with a
  time-ordered split. A model is only used live once it passes an out-of-sample quality gate. After that it
  adds a score component and can veto likely rugs.
- **Launch graduation model** (`memebot import-redpump`): trained on the public RED-PUMP-2026 dataset
  (860k pump.fun launches). The curve strategy only watches launches it rates well above the base rate.
- **Dev reputation database**: remembers every creator wallet, its graduations and collapses, and the
  wallet that funded it. It rejects repeat ruggers and wallets funded by the same source as known ruggers.
  For graduated coins it also looks up the creator's whole pump.fun history and rejects serial launchers
  (20+ earlier launches) and creators whose 5+ earlier launches never graduated: in real data their coins
  did 5–10 points a trade worse ([research/DEEP_RESEARCH.md](research/DEEP_RESEARCH.md)).
- **Profit vault**: 50% of every profit is banked in USDC, never traded, and only once the account is
  above its starting bankroll.
- **Cold sweep** (optional, real money only, off by default): what the bankroll holds above `cold_sweep.keep_sol`,
  and the vault's USDC, goes to your own hardware or phone wallet in one transfer the bot checks before signing.
  The vault's USDC sits behind the bot's key, the cold wallet's doesn't. Its address is pinned at the PC with
  `memebot cold-address set` (never in config.yaml, never from Telegram):
  [research/COLD_SWEEP_OCT26.md](research/COLD_SWEEP_OCT26.md).
- **Telegram control**: `/status /positions /pause /resume /sell X /sellall yes /killswitch /vault /review`.
  Only your own chat id is obeyed.
- **Nightly Claude review**: Claude reads the day's journal (trades, rejections, and what happened to
  rejected tokens) and writes `reports/review-DATE.md` with proposed config changes. Nothing is applied
  automatically. Needs paid API credit from console.anthropic.com (a Claude Pro plan doesn't include it).
- **Narrative radar**: when something goes viral, dozens of copycat tokens launch within minutes. The bot
  sees every pump.fun launch for free, so it spots these bursts ("'frog': 34 launches in 10 min, 12x
  normal") without paying for the X API or racing the tweet snipers. For now it only records and reports
  them (ML features + the daily email). Its score weight starts at 0 until the bot's own data shows that
  riding a hot narrative actually helps.
- **Email reports** (Gmail): alerts right away, an hourly digest of trades, and a daily summary.
- **Trade feed for graduated tokens**: bonding-curve tokens get wallet-level trade data from PumpPortal;
  graduated and established tokens now get it too, for free, from GeckoTerminal's latest-trades feed
  (open positions first, then the best candidates, within the free rate limit).
- **Graduation price curves**: every graduation's price is saved each minute for 120 minutes (`crowd.migration_curve_minutes`).
  `memebot migration-curve` shows the typical path, so you can see from real data when buying is cheapest.

### Trading around the crowd
Most people on the other side of our trades follow a playbook: a bot preset, a popular filter, a
copy-trade feed or a protocol rule. [`CROWD_RESEARCH.md`](CROWD_RESEARCH.md) maps them. What the bot does
with it:
- **pump.fun BOOST**: since July 2026 every graduating coin has 17.6 SOL of buy-and-burn orders spread over
  its first 5 minutes after graduation. The migration strategy now waits until minute 7 instead of buying a
  propped-up price at minute 4. If you hold a bonding-curve token when it graduates,
  `exits.sell_into_boost_pct` can sell part of it into those buys (off by default).
- **Take-profit walls** (`exits.front_run_walls`, off by default): the crowd's take-profits sit at round market
  caps ($100k, $1M ...) and at 2x/3x/5x the graduation price. A target just above one moves just below it, so
  we sell before their orders fill.
- **Copy-trade fade** (`strategies.copytrade.mode: fade`): from a home PC, copying a wallet means buying
  seconds after its followers, usually into the leader's exit. Fade mode flips it: a tracked wallet buying
  blocks our entry for 30 minutes. Paste wallets from a KOL tracker into `strategies.copytrade.wallets`.
- **Quiet hours** (`risk.quiet_hours_edge_multiple`, off by default): demand a bigger edge 06–10 UTC, when
  spreads are ~40% wider.
- **Backtest before trusting**: `memebot backtest --compare` runs every entry rule (including the migration
  timing and the flush-reversal idea) against random entries on your downloaded pools.

---

## Quick start (step by step for beginners)

You need **Python 3.11+** ([python.org](https://www.python.org/downloads/)) and **git**
([git-scm.com](https://git-scm.com/download/win), or `winget install --id Git.Git -e` on Windows).

**Windows: use Command Prompt, not PowerShell.** PowerShell blocks the `activate` script by default,
and then `pip` installs into the wrong Python and the `memebot` command isn't found. In a PowerShell
window, type `cmd` first to switch. Every time you come back: `cd %USERPROFILE%\ClaudeBot` then
`.venv\Scripts\activate` (the prompt shows `(.venv)` when it worked).

```bash
# 1. get the code (all the work so far is on this branch)
git clone https://github.com/HunterParass/ClaudeBot.git
cd ClaudeBot
git checkout claude/eager-volta-xefnr7

# 2. create an isolated Python environment and install
python3 -m venv .venv              # Windows: python -m venv .venv (Python 3.11+)
source .venv/bin/activate          # Windows: .venv\Scripts\activate
# the exact libraries, each file checked against its hash (the Oct 26 security review), then the bot itself
pip install --require-hashes --only-binary :all: -r requirements.lock
pip install --no-deps --no-build-isolation -e .
pip install pytest pytest-asyncio respx   # only to run the tests

# 3. create your config.yaml and .env, tuned for your bankroll in SOL
memebot init --bankroll 0.8
```

**4. Get free API keys** and paste them into `.env`:
- **Jupiter** (required for good rate limits): <https://developers.jup.ag/portal> → `JUPITER_API_KEY`
- **Helius** (needed, free): <https://www.helius.dev> → `HELIUS_API_KEY`. The public Solana server
  rate-limits the holder lookups the safety checks depend on.
- **Email reports** (recommended): turn on 2-Step Verification on your Google account, create an app
  password at <https://myaccount.google.com/apppasswords>, and put `EMAIL_ADDRESS` and
  `EMAIL_APP_PASSWORD` in `.env`. Then run `memebot test-email` and check your inbox (and spam folder).
- Optional: Telegram alerts: create a bot with [@BotFather](https://t.me/BotFather), put the token and your chat id in `.env`, set `notify.telegram_enabled: true`

**5. Try it without the internet** (synthetic market, runs in seconds):
```bash
memebot simulate --hours 24 --runs 3
```

**6. Check a real token by hand** (no trading, prints the full safety and score report):
```bash
memebot check <TOKEN_MINT_ADDRESS>
```

**7. Paper trade on the live market** (fake money, real data). Leave it running for days:
```bash
memebot supervise --paper
```
Press `Ctrl+C` to stop. Open positions and risk state are saved and restored on the next start.
To have it start by itself and survive crashes and Wi-Fi drops, see "Running 24/7 on a home PC" below.

**8. Review how it's doing:**
```bash
memebot report
```

### A small bankroll (under 3 SOL)
`memebot init --bankroll 0.8` sets the bot up for about 0.8 SOL (~$100): at most 3 positions of
0.04–0.12 SOL, 2% of the account at risk per stop-loss, a 0.03 SOL fee reserve that is never traded,
a 10% daily loss limit and a 30% kill switch. It also prints what a typical trade costs. At this size
a round trip costs about 6% of the position (pool fees, Jupiter's fee, network fees, slippage), so the
bot only takes trades aiming for at least ~15%. The Claude review is switched off because it needs
paid API credit. As the account grows, run `memebot init --bankroll <new size>` again on a fresh
config, or raise `risk.max_position_sol` by hand.

`memebot wallet reclaim` lists token accounts the bot can close to get their deposits back (the bot
already does this after every exit). Add `--yes` to do it. `--burn <MINT>` also burns a dead token's
leftovers so its account can be closed.

### Running 24/7 on a cloud server (not recommended for now)

**Oct 26:** pump.fun's web APIs answer cloud servers with a Cloudflare challenge (since Oct 22), and the shadow book
still needs them, so on a server the shadow trades never close. Run it at home for now; research/HOSTING_OCT26.md says
when a server makes sense again. The steps below are kept for then.
A $5–7/month Linux server runs the bot around the clock, with no school filter, no VPN and no sleeping PC.
Step-by-step: [docs/VPS.md](docs/VPS.md) (includes a ready systemd service, `deploy/memebot.service`).

### Running 24/7 on a home PC
Use `memebot supervise` instead of `memebot run`. It starts the bot and:
- **restarts it** if it crashes (after 10 s, then 20 s, 40 s ... up to 5 min between tries)
- **restarts it if it freezes** (the bot writes a heartbeat every minute; none for 10 min = frozen)
- does **not** restart it when you stop it yourself, or when it refuses to start (bad config, the
  live-trading latch, or another copy already running)

Losing Wi-Fi does not need a restart: the bot pauses new trades by itself and carries on when the
connection is back. Open positions are checked again as soon as it reconnects.

**On a laptop.** While it runs, the bot asks Windows (or macOS) not to go to sleep by itself
(`resilience.keep_awake`; no admin rights, and it ends when the bot stops). Closing the lid still sleeps
it. When the computer wakes, the bot notices the gap, waits for fresh prices before any new trade, and
marks the trades that were open meanwhile as unwatched (they weren't sold on time): `memebot report`, the
paper-vs-shadow line and the nightly review leave them out, and say so. The same happens to open trades
when the bot was off. The daily email says how many hours it watched the market. The shadow book isn't
affected (it replays each trigger from price history), it just collects fewer triggers.

**Moving the journal to another computer** (the laptop to the PC, or back). Stop the bot (and `memebot
dashboard`) first. The journal is `data/memebot.db` and, while it is open or after a hard stop (a power cut,
a kill), `data/memebot.db-wal` next to it: SQLite's write-ahead log, where the newest writes sit until they
are folded into the main file (a copy of the `.db` alone would miss them). Copy both files, and
`data/certify_tests.json` (the certification's record of every test started, which the bot checks against
the journal). The nightly copies in `data/backups` are complete on their own (`memebot report --db
data/backups/<file>` reads one), and `memebot new-journal` moves the `-wal` file along with the old journal.
Onto a computer that has a journal of its own (the laptop's run while the PC was down): keep them apart, in another
folder, and never copy one computer's `certify_tests.json` over the other's (each records its own tests); `memebot
report --db <folder>/<file>.db` reads the other one without the bot.

A web filter (school Wi-Fi without its VPN, e.g. a VPN that dropped when the laptop slept) usually blocks
some sites and not others. The bot tracks blocked sites one by one: if a site it needs is blocked for 45 s
it pauses as if offline, even while other sites answer, asks the blocked sites directly every 30 s, and
carries on once they answer. On Windows it also shows a message box ("reconnect the VPN",
`resilience.popup_when_blocked`), since Telegram and email may be blocked too. Open trades during the
block are marked unwatched like a sleep.

**Windows: start automatically.** From the ClaudeBot folder, in PowerShell:
```powershell
powershell -ExecutionPolicy Bypass -File scripts\windows\install-autostart.ps1
```
This registers a scheduled task that starts the bot (in a console window) every time you log in,
and turns off sleep while the PC is plugged in (a sleeping PC can't sell). Windows Update sometimes
restarts the PC on its own. After that the bot waits until someone logs in. To start at boot with
nobody logged in, run the same command with `-AtStartup` from an **Administrator** PowerShell. To
start by hand, double-click `scripts\windows\start-memebot.bat`. To remove the task, run
`uninstall-autostart.ps1`. Linux (systemd) and macOS (launchd) files are in `scripts/`.

**Get told when the PC is off.** The bot can't message you if the power or internet is out: its own
Telegram and email go down with it, so on its own you only hear about an outage once it's over. A
free [healthchecks.io](https://healthchecks.io) check can tell you while it's happening: create one
(period 10 min, grace 20 min), put its ping URL in `.env` as `HEARTBEAT_URL`, and in the check's
Integrations add Telegram (or keep the default email) so the alert reaches your phone. If the pings
stop, it tells you; when they resume, it tells you again. Until `HEARTBEAT_URL` is set, the bot's
"started" message says no outside alarm is set up, and `memebot doctor` lists it.

If you're away and it stops, anyone can restart it by double-clicking `start-memebot.bat` (or
restarting the PC, if autostart is installed). Open positions and all state are restored.

**Away from the PC all week (boarding school, travel).** Set it up once while you're home:
1. Autostart with `-AtStartup` (above), so the bot comes back after a power cut or a Windows Update
   restart without anyone logging in. In the PC's BIOS, set "Restore on AC power loss" to "Power On" if
   it has that option, and in Windows Update set "active hours" to cover the night.
2. Telegram (`TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` in `.env`; `memebot telegram-setup` does it): `/research
   night|paceweek|paceconfirm|slots|levels|entities` runs a pre-registered test on the PC and sends you its output; `/switch`
   turns a tested trading switch on or off once its test has read (slowmarket, night; needs the update setting
   in step 3). If commands go unanswered, the daily email's "Telegram commands" line says why (a rejected token,
   another copy of the bot reading the same bot, a wrong chat id, no internet), the bot emails you once a problem has
   lasted 15 minutes, and `memebot doctor` checks the whole setup. From your phone, `/status`,
   `/positions`, `/report`, `/pause`, `/sellall yes`. This covers almost everything, and works on mobile
   data when a school network blocks crypto sites.
3. Updates from your phone: set `notify.telegram_allow_update: true` in `config.yaml`. Then `/update`
   lists what a new version would install (its commit hash, each commit's author and signature, the files it
   changes) and `/update <hash>` installs exactly that commit, nothing pushed after the listing, then restarts
   the bot on it (add `live` once a wallet key is set up on the PC, in paper too: the new code can read it). It
   refuses a version that would overwrite your own `.env` or `config.yaml`. An update that
   changes the libraries or the start-up scripts has to be installed at the PC. `/restart yes` restarts without
   updating. Both need the bot to run under `memebot supervise` (autostart does that). Commands only count from
   your private chat with the bot, and a command sent more than 5 minutes ago (while the PC was off) is ignored.
   Run `memebot totp-setup` once at the PC: then `/update`, `/sellall`, `/switch` and `/restart` also need the
   6-digit code of your phone's authenticator app (`/sellall yes 123456`), which someone who gets into your
   Telegram account doesn't have (the Oct 26 security review).
4. The heartbeat check (above) emails you if the PC goes off.
5. For anything else, a remote desktop: [Chrome Remote Desktop](https://remotedesktop.google.com/access)
   is free, needs no router changes, and works from a browser or the phone app. Never open Windows'
   own remote desktop port (3389) to the internet. Over remote desktop, double-click
   `scripts\windows\update-memebot.bat` to update, or run `memebot update`: either one shows the new version and
   installs exactly it once you type yes, then restarts. Check that its hash is the one Claude gave you; a plain
   `git pull` skips the checks (research/SECURITY_OCT26.md).

**"SSLV3_ALERT_HANDSHAKE_FAILURE" in the log** means a web filter is blocking crypto sites. School
networks do this, and so do school-managed laptops on *any* network. Run `memebot net-check` to see
which services are blocked. The fix is a personal computer, or a VPN.

**VPNs and pump.fun.** The BOOST strategy asks pump.fun for recently traded coins every 5 seconds.
pump.fun rate-limits shared IPs, and VPN servers are shared. If the log says `BOOST scanner: pump.fun
refused N scans in a row`, the strategy can't see any coins. Switch VPN servers, or run without the VPN
on a network that doesn't block crypto sites.

### Watching it trade: `memebot dashboard`

A web page that shows the bot as it trades, on the PC or a phone. It only reads the bot's journal: it has no
buttons, can't trade, and starting or stopping it does nothing to the bot.

```powershell
memebot dashboard            # opens http://127.0.0.1:8787 in your browser (Ctrl+C stops the page, not the bot)
memebot dashboard --lan      # also on your phone over home Wi-Fi: open the link it prints (it holds a new key)
memebot dashboard --demo     # made-up data, to see the page without the bot running
```

Five tabs, with a status line on top (paper or live, when the bot last checked in, equity, today's result, the
time in your own time zone):
- **Live**: one lane per open coin (its price as a multiple of the graduation price since our buy, a line where we
  bought, when it graduated, the 30 s check and the 300 s sale, with countdowns), today's numbers, and a feed of
  everything the bot did.
- **Trades**: every closed trade, filtered by won / lost / time stops and by period, with a small price line each.
  Hover a row (tap it on a phone) for its chart: where we bought, where we sold, when it graduated.
- **Results**: the numbers that decide (the result since the start, as a % of the money put in, and since the last
  paper top-up; the graduation share against break-even, the real-money check, the trade size our trades
  support), equity, and the result by day.
- **Insights**: patterns in our own trades (how each kind of exit did, the big losers' shape, results by hour of the
  day, the graduation share week by week) and the nightly Claude review when there is one (it needs an
  ANTHROPIC_API_KEY in .env).
- **Settings**: your time zone or UTC, 12- or 24-hour clock, dark or light, how often it updates, amounts in SOL or
  also US$, a sound on each buy and sale; and the bot's own settings, read-only (change them with `memebot set`).

The charts need the bot to save each held coin's price (from Oct 11): `git pull`, then `memebot restart`, once.
On a phone, "Add to Home Screen" makes it open like an app. Away from home, use [Tailscale](https://tailscale.com)
(free; it links your phone and PC privately) and `memebot dashboard --lan`; never open the port on your router.
With `--lan` the page lets in only a browser that opened the printed link (a cookie remembers it until the
dashboard restarts with a new key). The design notes are in `docs/DASHBOARD_DESIGN.md`.

### How fast does it sell?
From the moment the price really moves to a confirmed sell, for a graduated token:

| step | before | now |
|---|---|---|
| noticing the move | position check every 4 s, positions one after another, price from DexScreener (an indexer, a few seconds behind the chain) | pool reserves read straight from the chain every 2 s (1 s with a paid RPC); positions handled in parallel |
| deciding | instant | instant |
| selling | balance check + Jupiter quote + sign + Jupiter lands it: about 1.5–3 s | same |
| **typical total** | **about 5–8 s** (10–15 s worst case) | **about 2.5–4.5 s** (about 6 s worst case) |

`memebot report` shows the measured sell time (median and 90th percentile) once real sells have happened.

What speed can't do: a rug that pulls the liquidity or dumps the dev's supply lands in **one block**
(0.4 s). Nobody outside that block gets out at the old price, however fast. Speed saves you in the
cascades that follow a dump (they take seconds to minutes); the protection against instant rugs is not
buying them in the first place (the safety filters, the round-trip check and the linked-holder check).

### Getting the ML models going
1. Paper trade for a week or two. Check `memebot status`, which shows how many tokens have been labeled.
2. `memebot train`: once 300+ tokens are labeled, this trains the models and prints how good they are.
   Only models that clear the quality gate are used.
3. Optional: download the RED-PUMP-2026 dataset from Zenodo (DOI 10.5281/zenodo.20633486) and run
   `memebot import-redpump --launches launches.jsonl.gz --outcomes outcomes.csv.gz`. If the file uses
   field names the importer doesn't recognise, it prints the fields it found. Map them with
   `--map ts=<field>`.
4. Restart the bot to load new models. Re-train every week or two, since markets change.

### Going live (only after paper trading is profitable)
Read [research/LIVE_READINESS.md](research/LIVE_READINESS.md) first: the go/no-go checklist (today: stay in paper).

1. `memebot wallet new`: creates a **fresh** wallet file. Back it up offline.
2. Send it a small amount of SOL (only what you're willing to lose).
3. In `.env`: `MEMEBOT_WALLET_KEYPAIR_PATH=wallet.keypair.json` and `MEMEBOT_I_UNDERSTAND_THE_RISKS=yes`.
4. In `config.yaml`: `mode: live`, and consider lowering `risk.max_position_sol` for the first week.
5. `memebot run` and watch it closely.

Your private key never leaves your machine. Transactions are built by Jupiter or PumpPortal,
**signed locally**, and the bot refuses to sign any transaction that doesn't need its signature.

---

## Commands

| Command | What it does |
|---|---|
| `memebot init [--bankroll 0.8]` | Create `config.yaml` and `.env`, tuned for your bankroll in SOL |
| `memebot check <mint> [--size 0.25]` | Safety, score, strategy verdicts and round-trip cost for one token |
| `memebot run [--paper]` | Start the bot |
| `memebot supervise [--paper]` | Start the bot and restart it automatically if it crashes or freezes (use this 24/7) |
| `memebot test-email` | Send a test email with the Gmail settings from `.env` |
| `memebot simulate [--hours 24 --runs 3 --seed 7]` | Run the full bot on a synthetic market, offline |
| `memebot share` | Report, doctor, feature-report, graduation-model, size-check and live-check in one text file (`memebot_share_<date>.txt`) with emails, keys, tokens and addresses taken out: the thing to send Claude after a week (Ideas #225) |
| `memebot tax-export [--year 2026] [--method business\|capital] [--out file.csv]` | The year's real trades as a Canadian tax ledger: one row per acquisition and disposal (a buy disposes of SOL and acquires the coin, a sale the reverse, a profit sweep SOL for USDC, a failed order's fee SOL for a service), each valued in CAD at its time (Coinbase's hourly SOL/USD x the Bank of Canada's daily USD/CAD, cached in the journal; `--rates fill` uses the bot's own price), costed at the average cost of the identical units held, with each year end's holdings. `business` (default, the likely treatment): inventory, failed fees as expenses, year-end lower of cost and market; `capital`: half taxable, superficial losses denied. Also a Koinly-format CSV and a summary of every year's totals. `--sol-cost` sets the cost of SOL deposited into the wallet; `--tz` the tax year's time zone (default local); paper trades only with `--include-paper`. General information for an accountant, not tax advice: research/TAX_CANADA_OCT26.md (Ideas #260) |
| `memebot size-check` | Real-money trade size against the kill switch: our own shadow trades resampled into months at 1-10% of the balance a trade, with how often `risk.max_drawdown_pct` would stop a normal month (Ideas #228) |
| `memebot sandwich-check` | Real money only: looks up each real buy and sale in pump.fun's trades and says whether an MEV bot sandwiched it, and what it took (Ideas #235) |
| `memebot set key=value ...` | Change settings in config.yaml without editing YAML by hand (e.g. `memebot set execution.router=build`); the file must still load or nothing is written |
| `memebot live-check [--swap]` | research/LIVE_READINESS.md's checklist computed from the journal: GO or NOT YET with each reason; `--swap` also dry-runs the fee-free route on live coins (Ideas #227, #236) |
| `memebot telegram-setup [--allow-update]` | Connects Telegram: checks the BotFather token, reads your chat id from a message you send the bot, writes .env and config.yaml, sends a test (Ideas #224) |
| `memebot totp-setup [--disable]` | A second factor for Telegram: adds the bot to your authenticator app (QR code or key) and saves the secret in .env; after a restart `/update`, `/sellall`, `/switch` and `/restart` need the app's 6-digit code (the Oct 26 security review) |
| `memebot report` | Starts with the BOOST scorecard: the last 7 days' shadow trades (average, typical, without the best one), graduation after the buy, jackpots per 100, what the small-buy skip avoided and first sight vs look again on our own coins, each next to what the history says, with a plain verdict (also in the daily email and Telegram `/scorecard`). Then win rate, profit factor, PnL by strategy, exit reasons, top rejection reasons. Also the typical (median) win and loss, and the averages without outliers: a trade far outside the spread of the others (more than 3x their middle half's spread, e.g. one +1,000,000% among +10% trades) is listed and left out. For BOOST the outliers are where the profit comes from, so read both lines. `--since 2026-10-03` counts only paper trades opened from that UTC day on |
| `memebot status` | Equity, today's PnL, halts, paused strategies and open positions (works while the bot runs) |
| `memebot swap-check [--mint MINT]` | Dry-runs the fee-free swap route (`execution.router: build`, Jupiter's /build) on a coin on the curve and one on PumpSwap: builds a buy and a sell for a wallet that holds the coin and simulates both on the RPC. Nothing is signed or sent. Run it before going live |
| `memebot find-insiders [--coins 40]` | Scores the wallets trading coins' first minutes: who buys first, whose coins graduate, and whose followers lose (never copy those). Prints copy candidates to paper-test |
| `memebot feature-report` | Which recorded trigger features (holders, curve trades, creator history, socials, coin age) separate good BOOST shadow trades from bad; a feature is only called consistent when it holds in both halves of the data. Needs 60+ closed shadow trades |
| `memebot graduation-model` | A small model of which BOOST triggers graduate, from every recorded feature; trained on one half of the shadow trades and tested on the other, both ways. Only called useful if it ranks the other half well both times. Needs 100+ closed shadow trades and scikit-learn. The running bot also refits it weekly and scores every later trigger (`grad_rank`); the shadow variant "graduation model's top third" and the "live picks" line show how its picks do on triggers it never saw. It never gates real trades |
| `memebot doctor [--net]` | One screen of health checks: settings (and stale ones), which keys are set (names only), public or private RPC, journal size, last BOOST trigger, scoring backlog, switch state, the month's RPC credits and where they're heading, errors of the last day, and whether there's a newer version to pull |
| `memebot restart` | Restart a bot that runs under `memebot supervise` (it stops cleanly within a minute and comes straight back), e.g. after `git pull`. Telegram: `/restart yes`, or `/update` then `/update <hash>` to install the listed version first |
| `memebot capacity` | How much money BOOST can put to work: a trade's best size and the bankroll for it at each edge; the money manager's target (`money_manager.enabled`, Ideas #292) |
| `memebot cold-address set ADDRESS` | Pin the cold sweep's address (a public address only) in `~/.memebot`, at the PC's keyboard: you type its first and last 6 characters as your cold wallet's own screen shows them. The bot alerts you when it sees a new address and sends nothing to it for a day. `show` and `clear` too ([research/COLD_SWEEP_OCT26.md](research/COLD_SWEEP_OCT26.md)) |
| `memebot dashboard [--lan] [--demo]` | A read-only web page that shows the bot trading: each open coin's price since the buy with where we bought, when it graduated and when it sells; closed trades; the numbers that decide; equity; the activity feed. Opens in your browser; `--lan` for a phone on the same Wi-Fi; `--demo` shows made-up data. It can't trade |
| `memebot paper-topup [--to 0.8]` | Refill the paper bankroll when it is too small to buy (a running bot applies it within a minute); keeps the trades, the shadow book and the vault, unlike `new-journal`. Results count the top-up as money put in, not made |
| `memebot new-journal [--name before-fix]` | Start a fresh paper journal and keep the old one (stop the bot first); `memebot report --db <old file>` still reads the old one |
| `memebot net-check` | Tests every service the bot uses and says in plain words which ones are blocked (web filters, VPN rate limits) |
| `memebot chain-scan [--minutes 10]` | Finds BOOST's coins on-chain (the RPC node's curve feed) next to pump.fun's board, and says whether the feed works here; `memebot set strategies.boost.scan_source=fallback` then uses it whenever the board fails (research/ONCHAIN_DISCOVERY_OCT26.md) |
| `memebot backtest-boost [--stop 40] [--exit-after 240] [--confirm 97] [--min tape_buyers_5m=100] [--variant NAME] [--bar 5] [--fetch]` | Replays every BOOST trigger the bot recorded under other rules (stop, exit time, confirmation, filters on any recorded feature, switch bar) and compares them with the current rules on the same triggers, with and without the shadow switch, week by week, with a noise band |
| `memebot export-shadow [file.csv]` | Every BOOST shadow trade with what pump.fun showed at the trigger (age, replies, livestream, socials, creator), the curve's recent trades (`tape_*`: buyers, top-10 share, flippers, last-5-minute flow), the largest holders (`holders_*`, needs a private RPC), how it ended, and each rule variant's result |
| `memebot export-graduates [file.csv]` | Every graduation the bot saw (not just its own coins), with what it did in the next 24 h: its price at 5 min, 30 min, 1 h, 6 h and 24 h as a multiple of the graduation price, the day's high and when, the low, when it stopped trading, a 15-minute series, and whether the BOOST rule watched it |
| `memebot fetch-history [--source new_pools --pages 3]` | Download real 1-minute candles from GeckoTerminal |
| `memebot backtest [--dir data/history] [--rule momentum\|base\|migration\|flush]` | Replay real candles through an entry rule + the bot's exits, compared with random entries |
| `memebot backtest --compare [--front-run-walls]` | Every entry rule against random entries in one table |
| `memebot migration-curve` | Typical price path in the first 20 minutes after graduations (is the 7-minute wait right?) |
| `memebot resume-strategy <name>` | Un-pause a strategy that was auto-paused for losing money |
| `memebot train` | Train the rug/pump models on the bot's own labeled journal (needs ~300+ labeled tokens) |
| `memebot import-redpump --launches F [--outcomes F]` | Train the launch graduation model on the RED-PUMP-2026 dataset |
| `memebot review [--dry-run]` | Claude reviews recent trading and proposes config changes |
| `memebot simulate --models models` | Simulate with your trained models loaded |
| `memebot wallet new \| show` | Create a trading wallet / show its SOL balance |
| `memebot wallet reclaim [--yes] [--burn MINT]` | Close empty token accounts to get their ~0.002 SOL deposits back |
| `memebot reset-kill-switch` (or `resume-trading`) | Clear the kill switch, the daily-loss-limit pause and a live stage rule's pause (slow landings, execution drag, an unknown outcome: research/LIVE_READINESS.md) by hand; drawdown and today's loss count from then on. Works while the bot runs |
| `memebot reconcile [accept \| rebase]` | Live only: the books against the wallet (SOL drift, tokens, the vault's USDC), checked every 5 min and after each trade; `accept` a deposit, withdrawal or airdrop as yours (research/RECONCILIATION_OCT26.md) |

## Key settings (`config.yaml`)

| Setting | Default | Meaning |
|---|---|---|
| `mode` | `paper` | `paper` = fake money; `live` = real money |
| `api.rpc_monthly_credits` / `rpc_cycle_day` / `rpc_throttle` | 1000000 / 1 / true | Your RPC plan's credits a month (Helius free: 1M; Developer, $49: 10M) and the day they reset. The bot counts every request it sends and `memebot doctor` shows the month so far and where it's heading; one message when it's on course to pass the budget, and while it is, the record-only RPC features slow down (the buyback monitor's sample of other coins, the insider watch); prices and sales never do. At ~70 triggers a day the bot uses ~0.35M (research/RPC_BUDGET_OCT26.md) |
| `risk.starting_balance_sol` | 5 | Paper bankroll |
| `risk.risk_per_trade_pct` | 1.5 | % of account lost if a stop loss is hit |
| `risk.max_open_positions` | 5 | Concurrent positions |
| `risk.daily_loss_limit_pct` | 8 | Pause new trades for the day |
| `risk.max_drawdown_pct` | 25 | Kill switch |
| `risk.paper_ignores_pauses` | true | Paper mode keeps trading through the kill switch, the daily loss limit and the loss-streak cooldown, and says when real money would have stopped ("bought, real money paused"; `memebot status` too). BOOST's drawdowns are normal: at the paper size a 25-30% kill switch trips in almost every 300-trade replay, good months included. Real money always obeys them |
| `strategies.boost.buy_slippage_bps` | 800 | Most a BOOST buy may fill above the price the bot saw. Sandwich bots take up to a buy's tolerance; 8% refuses almost no buys (research/COSTS.md). `execution.curve_slippage_bps` (15%) still applies to other curve trades |
| `resilience.keep_awake` | true | Ask Windows/macOS not to idle-sleep while the bot runs (no admin; ends with the bot). A closed lid still sleeps the laptop |
| `resilience.sleep_gap_s` | 90 | A gap this long between the bot's 5-second checks means the computer slept: open trades are marked unwatched and the reports leave them out |
| `resilience.popup_when_blocked` | true | Windows: a message box on screen when a web filter blocks the bot's sites (usually a VPN that dropped when the laptop slept) |
| `risk.reserve_sol` | 0.05 | SOL that's never traded, so there's always enough to pay for sells |
| `notify.email_digest_minutes` | 60 | How often buys and sells are bundled into one email (0 = one per trade) |
| `resilience.offline_after_s` | 45 | Seconds with nothing getting through before the bot counts as offline |
| `scoring.narrative` | 0 | Score weight for tokens riding a hot narrative (0 = only record data) |
| `strategies.migration.min_minutes_after_migration` | 7 | Earliest entry after graduation (after the BOOST window) |
| `exits.front_run_walls` | false | Sell just below the crowd's take-profit walls |
| `strategies.copytrade.mode` | follow | `fade` = never enter right after tracked wallets buy |
| `strategies.copytrade.max_price_move_pct` / `mirror_sells` / `min_leader_hold_s` / `drop_after_copies` | 15 / true / 60 / 5 | Copy guards: skip if the price already ran past the leader's buy, sell when it sells, skip wallets that flip fast, drop wallets whose copies lose |
| `exits.stop_loss_pct` | 25 (momentum 15, migration 22) | Hard stop |
| `exits.take_profits` | 50% at 2×, 25% at 4× | Take-profit ladder (the rest rides a trailing stop) |
| `strategies.*.enabled` | boost on | Turn strategies on or off |
| `strategies.boost.buy_check_s` | 15 | Look again this many seconds after first seeing 85% and buy only if the price is still at 85–97%; if not, look again every minute (0 = buy at first sight). Many coins spike to 85% for a few seconds and crash. Replayed trade by trade, per coin in the three test periods: first sight −14.0 / +2.3 / −12.7%, a look at +15 s −0.9 / +5.4 / +6.7%. Better in every period, not proven (see research/POSTMORTEM.md) |
| `strategies.boost.buy_confirm_s` | 0 | The older wait (only with `buy_check_s: 0`): buy at the first scan in range N seconds after first sight, even after a fall and a bounce. Worse than the look |
| `strategies.boost.max_creator_fee_bps` | 100 | Skip coins whose creator set their own fee above this (1% a side; 5 of 100 coins charge 1.5–3%) |
| `strategies.boost.regime_sizing` | false | Scale BOOST buys by the market-regime multiplier (built for the older strategies, never tested on BOOST). Off, because on a small bankroll a "cold" regime pushed buys under the minimum size and silently skipped them |
| `strategies.boost.min_climb_avg_buy_sol` | 0 (off since Oct 13) | Skip a coin whose climb from 75% to 85% was made of small buys (average under this, SOL; one pump.fun request just before the buy, and it buys anyway if that fails). Such climbs graduated less often in Jul-Sep, but in October the skipped coins did better on every check (Ideas #203): off. The report keeps following them ("small-buy climbs") and says if turning it back on would help |
| `strategies.boost.skip_hours_utc` | [0, 1, 2, 3, 4, 5] (since Oct 14) | No BOOST buys, paper or real, in these UTC hours (00:00-06:00 by default). The night was worse in every set checked (Ideas #285: the home PC's week -21% a trade at night vs +2-3%, fewer coins graduating). The shadow book still follows every night coin: the report's "skipped hours" line says if the skip is paying or costing money. `[]` buys at any hour |
| `strategies.boost.paper_ignores_switch` | true | Paper mode buys every coin the rule picks even while the shadow switch is off (shown as "bought, switch off"), so a paper run measures the rule. Real money always obeys the switch |
| `strategies.boost.insider_alarm` | false | Sell on the curve once the coin's largest holders at the buy have sold 10% of their bag (needs a private RPC). Being tested |
| `strategies.boost.shadow_data_source` | pumpfun | Where the shadow book's results come from while pump.fun's swap-api refuses the bot (Oct 26; off until you decide whether its results count): `fallback` reads GeckoTerminal's candles of the curve and the pool once swap-api has failed for `shadow_fallback_after_s` (120 s), and each trade records which scored it (`candle_src` in `export-shadow`); `pumpfun` keeps shadow trades open until swap-api answers; `gecko` uses GeckoTerminal only (to compare the two). research/SHADOW_DATA_FALLBACK_OCT26.md |
| `strategies.boost.insider_alarm_watch` | true | With a private RPC, run the insider alarm on every coin that reaches the buy point, bought or not, without selling: `memebot report`, the daily summary and the weekly email say what selling at the alarm would have made next to holding. The data to decide whether to turn the alarm on |
| `strategies.boost.insider_watch_poll_s` | 10 | How often watch mode reads those holders (one RPC call a coin). The selling alarm keeps `insider_alarm_poll_s` (2 s); recording doesn't need it, and 2 s for every watched coin would use up Helius's free plan |
| `strategies.boost.feed_reads` / `quiet_pool_reads` / `feed_narrow` | true / true / false (Nov 8) | The RPC cut (research/RPC_CUT_NOV08.md): with coins found on-chain, a held coin's curve price, a quiet watched coin and the insider watch take the curve feed's last write where it is the chain's state (a backstop read every 10 s / 5 min); a graduated coin's pool is read every 10 s between the hybrid (g+60) and the buyback window (g+284), 2 s elsewhere; `feed_narrow` (off: the public node dropped the connection with its 125 subscriptions) would have the feed subscribe to writes from 45% up only. No decision moves |
| `exit_overrides.boost.boost_sell_on_agent_buy` | true (since Oct 13) | Time the BOOST sale to pump.fun's buyback agent: from 294 s after graduation, sell as soon as the bot's 2 s pool reads see the agent buy (its tokens are burned, so the coin's supply falls), at the latest at 306 s. Each agent buy lifts the price ~1.9% for ~3 s; measured on 55 coins it would add ~0.4-0.8 points a trade (research/margin_study.py, Ideas #263), and confirmed Oct 13 on a fresh day it was never tuned on: +1.06 points a graduate (Ideas #310). To turn it off: `memebot set exit_overrides.boost.boost_sell_on_agent_buy=false`, then `memebot restart` |
| `exit_overrides.boost.boost_hybrid_at_s` / `boost_hybrid_hold_x` | 30 (on since Oct 13) / 1.1 | The hybrid exit (Ideas #265): this many seconds after graduation, sell unless the coin is already at `boost_hybrid_hold_x` times its graduation price; if it is, hold to the normal 300 s sale. On October's replay it kept ~82% of a jackpot's value (most 3x+ coins were at 1.1x by 30 s) and got 25 of 32 wiped-out graduates out early, at about the same money as the 300 s sale (it doesn't make the strategy profitable, it makes it steadier). The report's "selling at other times" line measures it on our own coins. Off: `memebot set exit_overrides.boost.boost_hybrid_at_s=0`, then `memebot restart` |
| `exit_overrides.boost.dead_coin_pct` / `dead_coin_hold_s` | 0 (off) / 5 | Sell a coin still on the curve once it has stayed this % below our buy for this many seconds (Ideas #217, #266). The fast setting (30% / 5 s) made money in Jul-Sep but in October sold 8% of graduates, one of them a +394% coin: don't use it for money. The slow setting (50% / 300 s) is money-neutral on October's data (sold 2 of 288 graduates) and frees a never-graduate's BOOST slot ~110 minutes before the 120-minute time stop. The report's dead-coin lines measure both on our own coins |
| `strategies.boost.shadow_gate` | true | Real money only trades BOOST while the shadow trades say it still works (paper buys anyway: `paper_ignores_switch`). What it reads is `shadow_gate_mode` |
| `storage.backup_keep` | 7 | Nightly copies of the journal in `<journal folder>/backups` (SQLite's online backup, safe while running, and complete on its own: the journal's `-wal` file is included); this many newest are kept, 0 = off. `memebot doctor` shows the newest one's age |
| `strategies.boost.shadow_gate_mode` | graduation | `graduation`: off while the share of the last `shadow_grad_trades` (50) shadow trades that graduated is under the calibrated cut (~64%), i.e. when the BOOST looks broken. `average`: the older rule, off while the last `shadow_window_hours` (24) average under `shadow_min_avg_pct` (+5%). On today's rule the average is set by rare jackpots and flips with the window (Ideas #222) |
| `strategies.boost.shadow_variants` | 18 variants | Other BOOST rule sets (stops, exit timing, entry levels 60/70/80/87.5/90/92.5%, filters, the graduation model's top third) replayed on the same shadow trades and compared in `memebot report`, with a noise band. Report only; the 87.5% and 90% rows are hidden until research/entry_level_test.py reads them (Ideas #347) |
| `safety.*` | strict | Tune thresholds only after the journal shows a filter blocking winners |

Everything is documented in [`config.example.yaml`](config.example.yaml).

## Backtesting on real data

```bash
memebot fetch-history --source new_pools --pages 5   # save recent pools + their candles
memebot fetch-history --refresh                      # a few hours later: extend their history
memebot backtest                                     # entry rule vs random entries, same exits and costs
memebot backtest --compare                           # all rules side by side
```
Entries fill at the next candle's open, stops are checked before take-profits inside each candle,
and gaps fill at the open. If the entry rule doesn't beat random entries, it has no edge. Safety
filters can't be replayed on candles, so treat this as a test of entries and exits only.

**Results so far** ([research/REAL_DATA_RESULTS.md](research/REAL_DATA_RESULTS.md)): on 2,408 real 2026
graduations (unbiased sample), every entry rule was about as good as random and lost about 6–10% a trade
after pump.fun's real fees (about −1% even before any costs), whatever the timing or exits. Who does
make money and why: [research/PROFITABLE_BOTS.md](research/PROFITABLE_BOTS.md). An earlier 462-pool result that looked better was biased by
how the tokens were picked. The replay can't test the bot's safety, holder and creator checks or its
ML model; paper trading measures whether they pick better tokens.

**More real data:** `python research/fetch_pump_graduations.py --out data/pump --n 1000` downloads the
last day of pump.fun graduations (every one, from pump.fun's own API, in seconds);
`research/entry_features_study.py` and `research/curve_features_study.py` test entry ideas on it with a
time split.

## About the simulator

`memebot simulate` drives the **real engine** through a synthetic market where most tokens bleed
or rug, a few pump, and very few run. It is deliberately harsh, and the default config
**loses money in it**. That's intended: it shows the circuit breakers capping losses. Use it to
test mechanics and to compare config changes on the same seed. **It says nothing about real-world
profitability.** Only paper trading on live data can tell you that.

## Project layout

```
memebot/
  config.py            settings (YAML) + secrets (.env)
  models.py            core data types
  engine.py            orchestrator: discovery → safety → score → strategy → risk → execution → exits
  data/                API clients: dexscreener, jupiter, rugcheck, solana_rpc, pumpportal, provider
  discovery/sources.py turns feeds into candidates, works out lifecycle stage
  analysis/            safety filters, holders, trade flow, scoring, regime, outcome tracker, dev reputation,
                       narrative radar
  strategy/            migration, momentum, curve, copytrade
  risk/                position sizing + circuit breakers, round-trip cost model
  execution/           paper executor, live executor (Jupiter / PumpPortal), wallet signing, token-account cleanup
  portfolio/           positions, exit rules, profit vault, SQLite journal
  backtest/            synthetic market, real-candle backtester, simulation runner, performance report
  ml/                  feature extraction, model training/serving, RED-PUMP graduation model
  review.py            nightly Claude review
  supervisor.py        auto-restart for unattended running
  profiles.py          bankroll-size presets for `memebot init --bankroll`
  notify/              email reports, Telegram alerts + commands, healthchecks.io heartbeat
scripts/               Windows / Linux / macOS autostart
tests/                 166 tests with API-shaped fixtures and fake clients (run: pytest)
```

## Development

```bash
pytest -q            # run the tests
memebot simulate     # end-to-end smoke test
```

## Glossary for new traders
- **SOL**: Solana's currency. The bot's bankroll and PnL are in SOL.
- **Mint address**: a token's unique ID (the "contract address" / CA).
- **Bonding curve**: pump.fun's launch phase, where price is a formula. **Graduation / migration** is when it moves to a real DEX pool.
- **Liquidity**: how much money sits in the trading pool. Low liquidity means your own trade moves the price (**price impact**).
- **Slippage**: the difference between the price you expected and the price you got.
- **Rug pull**: the creator or insiders dump or drain the token and it collapses.
- **Honeypot**: a token you can buy but not sell.
- **Stop loss / take profit / trailing stop**: automatic sell rules. Sell if down X%, sell part if up Y%, sell if it falls Z% from its high.
- **Paper trading**: simulated trades on real market data. No money at risk.
