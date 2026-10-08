# Everything that changed, Oct 5 – Oct 8, 2026

About 80 commits on `claude/eager-volta-xefnr7`, from `872430d` (Oct 5, 13:26 UTC) to `755a560` (Oct 8, 01:25
UTC). The home PC runs whatever version it had before; none of this reaches it until `git pull` and
`memebot restart`. Our bot stays in paper mode throughout.

How to read this: section 1 is what changes how paper trades. Section 2 is real-money behaviour (inactive in
paper). Sections 3–5 are tools and report lines, section 6 the switchable exits, section 7 research: what we learned and the corrections to
earlier claims. Section 8 is Thursday's steps.

---

## 1. What changes how paper trades (read this first)

Only four changes affect which coins paper buys or how it sells:

| Change | Commit | Effect |
|---|---|---|
| **Fee-free route and 0.0001 SOL priority fees by default** (#218) | `a25a339` | New configs use Jupiter's fee-free `/build` route and 0.0001 SOL fees. Your config.yaml at home still has the old values until you run the `memebot set` line in section 8. Cuts the book's round trip from ~8% to ~6%. |
| **A coin turned away by full slots now waits for a slot** (#253) | `4077035` | Before, a coin that passed the look while both BOOST slots were busy was dropped for good. Now it waits for a slot while it still passes the look. More trades a day at the same rule. |
| **The look uses on-chain prices while pump.fun scans fail** (#259) | `21d03c6` | Watched coins aren't missed when pump.fun refuses scans. |
| **BOOST scans SOL-paired coins only** | `a6a1444` | Coins paired with another asset were mis-priced; they're skipped. |

Everything else is measurement, real-money safety, tools or research.

---

## 2. Real-money behaviour (inactive in paper; ready for when you go live)

### Safety

- **Fills come from the transaction's own record** (`2322e4b`). A sent order is never reported as failed unless
  the chain says so. If its outcome can't be settled it is "unknown", the coin is blacklisted and you're alerted:
  the tokens may be in the wallet.
- **Instruction allowlist for `/build` swaps** (`95b9289`). Every transaction Jupiter's route builds is checked:
  only known swap programs, our own accounts, no tips, no extra transfers. Anything else is refused before
  signing ("unsafe route" alert).
- **Wallet reconciliation sweep** (`95b9289`). Every 10 minutes the wallet's tokens are compared with open
  positions: a position whose tokens are gone is closed, and leftover tokens are reported (and optionally sold).
- **The minimum-out floor is held to our own slippage** (`5cb5a37`). A broken route can't pass with a near-zero
  floor.
- **Live start-up** (`20c9e0c`): refuses a paper journal, starts cash from the real wallet balance, and keeps the
  day's loss limit across restarts.
- **Engine fixes from the Oct 6 audits** (`7aa50c8`): BOOST sales on time from the pool's own graduation time,
  correct buyback status, and exits keep working during internet outages.

### Costs and speed (Oct 8, from the cost audit)

- **The BOOST sale's slippage limit is 10%** (`57369f6`, `strategies.boost.sell_slippage_bps: 1000`). At the old
  3%, about 1 sale in 5 failed and sold 10 s later, deeper into the dump: ~1 point a trade. 0 of 1,202 sales at
  our size were sandwiched.
- **Faster sales** (`57369f6`). A sale used to read the wallet three times before asking for a route; now it
  reuses one read and asks for the route at the same time. Each second of delay costs ~1 point.
- **Token-account rent booked as refundable** (`57369f6`). A live buy counted the token account's deposit
  (refunded when the bot closes the account after the sale) as a cost: every live trade would have read ~3% worse
  than it was. Fixed. Solana also cut the rent to 0.00151384 SOL; the constant is updated.
- **Priority fees sized for the compute units** of the build route (`5cb5a37`).

---

## 3. New commands

| Command | Commit | What it does |
|---|---|---|
| `memebot telegram-setup [--allow-update]` | `872430d` | Connects Telegram: checks the BotFather token, finds your chat id, writes .env and config.yaml, sends a test. Never prints the token. |
| `memebot share` | `307b004`, `188f061` | One text file with report, doctor, feature-report, graduation-model, size-check and live-check, with emails, keys and addresses removed. The thing to send Claude. |
| `memebot size-check` | `dc36f81` | Real-money trade sizes against the kill switch, resampled from our own shadow trades. |
| `memebot live-check [--swap]` | `35c70e0`, `a2b3b70` | The go-live checklist computed; `--swap` simulates a real buy and sale without sending. |
| `memebot sandwich-check` | `155d8c4` | Were our real fills sandwiched by MEV bots? |
| `memebot set key=value` | `a25a339`, `f2937ad` | Change config.yaml without editing YAML. Since Oct 8 it **refuses a setting the bot would ignore** and names the right path. |
| `memebot tax-export --year 2026` | `2d5c78f` | The year's real trades as transactions.csv, positions.csv and summary.txt, every leg valued in CAD (SOL/USD at the fill × the Bank of Canada's daily USD/CAD). For an accountant; not tax advice. |

**A correction:** the Oct 7 commands I gave for the agent-timed sale and the hybrid exit used `exits.boost.…`,
which saved fine and did nothing. BOOST's exits live under `exit_overrides.boost.…`. `memebot set` now catches
this, and an `exits.boost` section in config.yaml is flagged at start-up (`f2937ad`).

---

## 4. Running unattended (home PC)

- **Nightly journal backups** (`5377863`, `c4284d4`): a daily copy in `<journal folder>/backups`, 7 kept, made from a
  worker thread so the bot doesn't freeze.
- **Doctor checks** for an unattended PC (`5377863`).
- **Email when the graduation share falls under break-even** (`d7a3a16`), and again when it recovers.
- **Alert when pump.fun's BOOST changes size** in our coins' pools (`1df75ba`).
- **Code version on every trade** (`307b004`): you can tell which version made which trade.
- **Weekly research email fixed** (`e3cb58a`): it never sent before.
- **Insider watch polls every 10 s** (`56ba5f5`), so a 24/7 bot stays inside Helius's free plan.
- **Shadow resolver** (`d44078e`): closed trades keep getting settled even with many open ones.

---

## 5. New lines in `memebot report` (measurement only)

All of these measure on our own coins; none trades.

- **Per-day table** (`307b004`) and a **BOOST health line** (`a2b3b70`).
- **Jackpot ladder** and expected jackpots a month (`736fc42`); **10x+ coins per 100 trades** next to the ~0.36 that
  makes a month pay (`85dade4`).
- **Scanner capture** (`e622b8c`): how many catchable graduations the bot saw.
- **Let winners run** (`8df6bd5`): what a trailing stop on 2x+ coins would have done.
- **Selling at other times** (`afd5636`, `dd456b6`): 15 s, 30 s, the g+30 hybrid, and 240–360 s against our 300 s
  sale.
- **Steady vs choppy coins at the buy** (`92e2d54`): each side's average and graduation share.
- **Break-even graduation share measured from our own trades** (`85dade4`); since Oct 8 also **at audited costs**.
- **Paper vs shadow, split by exit** (`85dade4`): shows what each new exit adds.
- **Audited cost line** (`57369f6`): our trades re-scored at the costs the Oct 8 audit measured (~3% a round trip on the shadow book's 2-s-late prices),
  second-by-second results where replayed. The book itself stays as it was (conservative by ~4 points a trade).
- **Dead-coin lines** (`57369f6`): the fast rule (30% for 5 s) and the slot rule (50% for 5 minutes, with the
  slot-minutes it would free).
- **Climb reads that timed out** are recorded and counted (`be65e0d`); fills and sales record their price feed
  (`56ba5f5`).

---

## 6. Switchable exits (built, OFF by default)

Each can be tried in paper with one `memebot set` line (section 8). The shadow book keeps every coin's 300 s
result, so the report shows what an exit adds.

| Exit | Setting | Evidence |
|---|---|---|
| **Sale timed to the buyback agent's next buy** (#263) | `exit_overrides.boost.boost_sell_on_agent_buy: true` | Each agent buy lifts the price ~1.9% for ~3 s; ~+0.5 points a trade. |
| **Hybrid exit** (#265) | `exit_overrides.boost.boost_hybrid_at_s: 30` | Sell at g+30 unless already 1.1x the graduation price. Keeps ~82% of a jackpot's value; about the same money with less swing. |
| **Dead-coin exit** (#266) | `exit_overrides.boost.dead_coin_pct` / `dead_coin_hold_s` | The fast setting fails on October's data. The slow one (50% / 300 s) is money-neutral and only frees slots. |

---

## 7. Research: what we learned (and what we got wrong)

### The big correction (Oct 6, #251)

Our October replay had been too optimistic. It measured "85%" against the wrong price and skipped the look's
price check, so two 18–20x "jackpots" were impossible trades. Fixed in `0ea7518`. On the bot's real rule, October's
graduates made **+17.1% a trade before costs** (297 coins over four sets). The bot itself was never affected; only
our research replays were.

### The numbers that decide it

> **CORRECTED Oct 8, after an independent audit (section 7b).** The first version of this list was too optimistic.

- **Graduation share:** for the rule as the bot runs it (with the small-buy skip), the live watches show **12 of
  16 buys graduated (75%, 95% range 50–90%)**. Without the skip it was 18 of 22 (82%): the 6 skipped coins all
  graduated. Coins that never graduate lose ~70–80%.
- **Break-even:** about **86–90%** graduating (central ~88%); ~85% if 10x coins come at the historical rate.
- **Jackpots:** **0 coins at 10x+ in 319 October buys** (best 6.1x); the rate before October is ~0.33 per 100; ~0.36 per 100 makes a
  month pay.
- **Bet size if paper confirms:** about 1% a trade, a 30% kill switch, a 10% daily limit (#265).

### What doesn't work (tested, kept off)

- **Anything other than BOOST on pump.fun** (#243–#245): every other entry on October's 1,011 graduations loses once
  the luckiest 2% are left out.
- **Buying right after graduation** (#245), **trend following on SOL** (#240), **paid promotion as a signal** (#250),
  **group/creator pump markers** (#256), **niche strategies others use** (#257).
- **Exit rules**: 390 exit rules (#261) and 167 escape rules for the wipe-outs (#267): none beats the 300 s sale out
  of sample. The emergency exits are rightly off for BOOST.
- **The dead-coin exit** (#266): October's graduates dip 30%+ before graduating too often (8.7%); it would have sold
  a +394% coin.
- **The entry-level and let-winners-run leads** (#247, #249) failed on the next day's coins.

### What we learned about the coins

- **The buyback agent is a clock** (#246): 17.58 SOL, a buy every ~12 s, done by ~350 s. **The cliff** (the dump after
  its last buy) comes at ~340–420 s, after our 300 s sale on 98% of our coins (#244).
- **The wipe-outs** (#267, corrects #264): 1 graduate in 10 ends under 0.3x. They don't crash at graduation; they
  fall a median ~1.5 minutes later, while the coin's holders stampede during the buyback.
- **Sandwiches:** none of 4,326 buys or 1,202 sales at our size (#235).
- **The farm** that feeds us coins makes ~+75 SOL a coin, so the supply isn't going away (#255).
- **pump.fun change:** since Sep 30 a pool's virtual SOL can be negative; our price reader clamped it to 0 (fixed,
  `4eff075`).

### Costs (the Oct 8 audit, #268)

The bot's shadow book is ~4 points a trade too pessimistic: its prices are already 2 s late, and it charged price
drift again on top. On those 2-s-late prices the real cost is ~3% a round trip. **Correction:** the research
replays sell at the g+300 price itself, and selling 2 s later is 1.4 points worse on our coins, so on the replays'
+17.1% the real cost is **~4.5–5 points**, not 3. No hidden fees: no Token-2022 transfer fees, no cashback curves.

### 7b. The independent audit (Oct 8, evening)

A research audit re-ran every headline number. It confirmed the data (the +17.1%, the 10.8% wipe-outs, the cost
audit's -3.9) but found four things I had got wrong in the write-up:

- **The live graduation share quoted (82%) was the rule without the small-buy skip.** The bot runs with the skip:
  12 of 16 = 75%. The 6 coins the skip dropped all graduated, so in October the skip cost us; in Jul–Sep the same
  kind of coin graduated less often. The report's "small-buy climbs skipped" line measures it on our own coins.
- **The ~3% cost was applied to the wrong prices** (above): October's graduates make ~+12% after costs, not ~+14%.
- **+17.1% is the simplified replay.** The bot's full rule replayed second by second makes +12.6% to +17.3% before
  costs depending on how often it scans.
- **Never-graduates probably lose ~80%**, not 69% (4 live coins: -69%; 13 coins left on the curve: -81%; Jul–Sep
  -85 to -88%).

Its estimate for the rule as configured, at real costs: **about -5% a trade** (90% range -21% to +9%; about a 28%
chance it's positive); about -2% without the small-buy skip. So October puts us roughly 10 points of graduation
share short, not "close". It also found the dead-coin exit **inconclusive rather than disproven** (it's worth more if
the share really is ~75%), and that exit comparisons gave the 300 s sale a ~1.5-point timing edge on the coins sold
early. The code's fallback break-even was 80%, now 87% (`e47ba69`).

### Corrections to earlier claims

- "A 30 s sale is the same money with less gamble" (#261): wrong once never-graduates and jackpots are counted; the
  g+30 hybrid is the better compromise (#265).
- "The wipe-outs happen at graduation" (#264): a median ~1.5 minutes after (#267).
- The `exits.boost.…` commands (section 3).

### Still running (Oct 8)

- **The order-flow study** (#275, `3c1f737`, `9ad56f6`, `755a560`). Can the pool's first seconds of selling warn us
  of a wipe-out? The design was committed before any results. Pump.fun's rate limit makes the download take hours;
  early sign on 55 tapes: the share of SOL being sold moves almost in lockstep with the price (−0.82), so it may add
  little.
- **Six live graduation watches** resolving automatically, to tighten the 75% / 82%.
- **Fixed after the code audit** (`e47ba69`): an `exit_overrides.boost.…` setting used to *replace* BOOST's whole
  exit setup (a 25% stop and no 300 s sale): it now changes only its own key. A sale whose outcome was unknown is
  looked up on-chain instead of being written off; past-due sales no longer wait on each other; the hybrid exit's
  decision survives a restart; the journal upgrade no longer hides a locked database; the steady/choppy line uses a
  real 30-minute high.

---

## 7c. Oct 8 evening: four checks before Thursday

- **Code audit** (`e47ba69`): six real bugs fixed with tests. The worst: an `exit_overrides.boost.…` setting replaced
  BOOST's whole exit setup (a 25% stop, no 300 s sale). It now changes only its own key, and a mistyped value stops
  the bot at start-up instead of breaking every exit.
- **Research audit** (`1370ec9`): the corrections in 7b.
- **pump.fun's Oct 8 release** (`f5a9504`, Ideas #279): BOOST is still on and unchanged. Fees can now stay in a pool
  until someone sweeps them, and the buy that completes a curve can keep buying at the new pool's price ("synthetic
  migration"). Our prices were already right; the BOOST-size alert now counts the kept fees.
- **Paper smoke test** of this exact version (`aca62dd`): 45 minutes against the real APIs, a real BOOST sale 301 s
  after graduation, clean restarts, an old journal upgraded without loss. Fixed what it found: no traceback on
  Ctrl-C, one report row for all BOOST sales, an honest low end in live-check, `memebot set` catches `buy_frac=85`,
  tax CSVs open correctly in Excel.

## 8. Thursday at the home PC

1. First read what the running bot measured: `memebot report` (or `memebot share` and send the file).
2. Then:

```
git pull
memebot set execution.router=build execution.priority_fee_sol=0.0001 strategies.boost.priority_fee_sol=0.0001
memebot restart
```

3. Optional paper trials, one at a time (safe since `e47ba69`: before it, these replaced BOOST's other exits):

```
memebot set exit_overrides.boost.boost_sell_on_agent_buy=true
memebot set exit_overrides.boost.boost_hybrid_at_s=30
```

Real money stays off: see `research/LIVE_READINESS.md` (still NO-GO, a little closer).

**Where the details are:** `Ideas.txt` #223–#276, `research/ROUND3.md` sections 1–17, and the study scripts in
`research/` (each has its method and results in its docstring).
