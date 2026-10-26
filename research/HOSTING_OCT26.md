# Where to run the bot: the home PC, the laptop or a rented server (Oct 26, 2026)

V = VERIFIED: measured here on Oct 26 (13:54-14:07 UTC), or read from a primary source.
R = REPORTED: a secondary source or a search summary, not checked first-hand.
E = my estimate, with the arithmetic shown.

## The answer

**Now, in paper: repair the home PC and run the bot there. Until it's fixed, run it on the laptop at home. Don't rent a server yet.**

1. **pump.fun's web APIs are the deciding factor.** The shadow book still needs pump.fun's candles (swap-api) to close its trades, and the go-live gate reads the shadow book. pump.fun's web hosts answer every cloud server we've tried with Cloudflare's "Just a moment..." check (this one since Oct 22). A home connection is the only place they might still answer, and nobody knows yet whether yours does.
   - On a rented server today, the bot finds coins on-chain and paper-trades, but its shadow trades never close.
   - That stops the 14-day / 200-trade readiness clock.
   - Switching `scan_source` to `chain` or `fallback`, which a server needs, also starts a new certification test.
2. **In paper, the machine's speed doesn't change the results.** Paper fills don't include sale latency, and the shadow book replays prices with a fixed 2 s delay (research/cost_audit_study.py). So the server's latency advantage is worth nothing until real money runs.
3. **The home PC's uptime is enough for the registered tests,** which count a day when the scanner was up for 12 h or more. Short power cuts, ISP drops and Windows Update restarts don't lose days. Long failures with nobody home do, like this power supply failure. A UPS, BIOS power-on and the healthchecks alarm cover most of them.
4. **Keep no wallet key on any machine during paper.** Paper doesn't need one. With a key in `.env`, any code on the machine can read it, in paper too (research/SECURITY_OCT26.md).

**The first thing to run on the repaired PC (or on the laptop at home today):** `memebot net-check`, then `memebot chain-scan --minutes 10`.
- **If pump.fun's board answers at home:** stay home for the paper phase.
- **If home is blocked too:** home has no pump.fun advantage left, and the bot depends on the on-chain path wherever it runs.
  - Move to a server once the on-chain candle fallback (another agent's work) is built and checked against the board's candles.
  - Until then, paper profit and loss keeps running anywhere.
- Change `scan_source` and the machine together, so the certification restarts only once.

**Live (real money): a small rented server, once nothing the bot needs comes from pump.fun's web APIs.** That means once the on-chain discovery and candles have replaced the board and swap-api.
- **Size and cost:** 1-2 vCPU, 2 GB of memory, about **C$10-17 a month** plus tax.
- **Region:** Frankfurt or Amsterdam is slightly better, because about 55% of Solana's stake sits in Germany and the Netherlands. US-East (New York, New Jersey, Ashburn) is nearly as good. Toronto is fine if you want the data in Canada.
- **Why:** it runs 24/7 with nobody home, and it's an estimated 0.05-0.15 points a trade faster at the 300 s sale than a Toronto home (§2). At 70-90 trades a day, that's about the server's monthly price at today's 0.053 SOL stake, and it grows with the stake.
- **Conditions:** only with the separate trading wallet holding just the stake, SSH keys only, two-factor sign-in at the provider, and updates from the protected release branch (§4).
- **If, at go-live, the shadow book still needs pump.fun and only home gets through:** go live at home, wired and on the UPS. That costs about 0.05-0.15 points a trade against a server (E), which is less than staying blind.

**Never use residential proxies, VPNs or browser automation to get past pump.fun's check** (§1). The lasting fix is the chain, which also frees the hosting choice.

## What to buy and set up

**Home PC (now):**

| Item | Why | Cost (CAD) |
|---|---|---|
| A replacement power supply (80+ Gold, a known brand) | The PC is down | ~$90-150 (E) |
| A **pure-sine-wave** UPS, ~1000-1500 VA (e.g. CyberPower CP1500PFCLCD), with the PC, the modem and the router plugged in | It rides through flickers and short cuts (in Toronto the average cut is ~45 min, below). It shuts the PC down cleanly over USB when the battery runs low. Pure sine because new power supplies use active PFC, and some shut off on a cheap "simulated sine" UPS at the switch-over (R) | ~$290-330 (R: Dell Canada lists the CP1500PFCLCD at C$322). A 600 VA simulated-sine unit is ~$100-180 (R) and fine for the laptop and router only |
| BIOS: "Restore on AC power loss" / "After power loss" = **Power On** | The PC comes back by itself after the UPS runs out and the power returns | free |
| `scripts\windows\install-autostart.ps1 -AtStartup` from an Administrator PowerShell | The bot starts after a reboot with nobody logged in (README) | free |
| Windows Update **active hours** set to cover the hours you check on it (18 h at most); restarts land outside them | Updates restart Windows about monthly; autostart brings the bot back in minutes | free |
| healthchecks.io (`HEARTBEAT_URL`, Telegram alert) | It tells you while the PC is down, not after | free |
| Ethernet, not Wi-Fi | Less jitter and fewer drops | ~$10 cable |
| Windows sign-in password and **Device encryption / BitLocker** (Settings > Privacy & security > Device encryption) | A stolen or discarded drive doesn't give up `.env` | free |
| Optional: a smart plug between the UPS and the PC, one that comes back ON after a power loss | Turning it off and on from the phone hard-restarts a frozen PC (with BIOS Power On) | ~$15-30 (E) |

**The laptop (as a stand-in, at home only):**
- Keep it plugged in, on the home network, not on the school VPN or school Wi-Fi.
  - VPN exits are data-centre addresses, so pump.fun probably challenges them too (inference).
  - School filters block crypto sites.
- Set the lid action while plugged in to **Do nothing**: Control Panel > Power Options > "Choose what closing the lid does". The bot stops idle sleep but not a closed lid.
- Keep it ventilated: lid open or on a stand.
- Set the maker's battery charge limit to ~80% (Lenovo Vantage, MyASUS, Dell Power Manager and others; R). A battery held at 100% around the clock wears faster.
- Its battery carries it through a power cut, but the modem and router don't have one. Put them on the small UPS.
- Run one copy of the bot at a time. Two copies would send every email twice and fight over the Telegram bot, and their journals must stay apart (README, "Moving the journal").
- A school-managed laptop: never put a wallet key on it (§4).

**The server (later, for live):**
- 2 GB of memory, Ubuntu 24.04, with `deploy/memebot.service` from docs/VPS.md.
- A firewall that allows SSH only, with key login only.
- Two-factor sign-in at the provider.
- Pull the nightly backups (`data/backups`) home every week.

## Comparison

| | **Home PC** (wired, UPS) | **Laptop** (at home) | **Server, today** (pump.fun blocked) | **Server + all on-chain** (after the candle fallback) |
|---|---|---|---|---|
| Finds BOOST coins | The board if home answers (unknown), else the chain feed | Same as the PC | Chain feed only (`scan_source` chain/fallback: a new certification test) | Chain feed |
| Shadow trades close (the go-live evidence) | Only if home answers | Same | **No**: the scorecard, certification and readiness stall | Yes, once built and checked |
| Research tools that use pump.fun (backtests, tapes) | Only if home answers | Same | No | No (they'd run at home) |
| Uptime risks | Power cuts (Toronto ~1.3 a year, ~0.9 h in all; rural Hydro One ~2.7, ~7.7 h; V), ISP outages, Windows restarts, hardware failure with nobody home | The same, plus a closed lid, carrying it to school, heat, battery wear | Host maintenance (minutes), rare provider outages | Same as the server |
| Round trip to the RPC node | ~22-32 ms (Toronto, fibre to cable; R/E) | +5-10 ms and jitter on Wi-Fi (E) | 1-5 ms in the same region (E) | Same as the server |
| Distance cost at the 300 s sale, against the best server | ~0.05-0.15 points a trade (E). Paper: none | A little more | n/a (live waits for the shadow book) | Baseline |
| Monthly cost | Electricity ~C$6-12 (60-100 W around the clock; E) | ~C$2-4 (E) | ~C$8-17 plus tax | Same |
| One-off cost | Power supply ~C$90-150, UPS ~C$100-330 | Small UPS for the router ~C$100-180 | None | None |
| Who can reach the key (§4) | Code on the PC (updates, malware), people in the house, a burglar if the disk isn't encrypted | The same, plus theft or loss when carried, plus school admins on a managed laptop | Code on the server, the provider (its staff, the host machine, legal requests), anyone in your provider account | Same as the server |
| Best for | **Paper now**, and live if only home reaches pump.fun | A stand-in while the PC is down | Nothing yet | **Live** |

## 1. pump.fun and Cloudflare: what is blocked, and what is allowed

**Measured here (V, Oct 26, 13:55 UTC).** One plain GET per host, default client headers, no retries and no changed headers. This server's address belongs to **Google Cloud (AS396982)**, located in Columbus, Ohio; Cloudflare served it from its Ashburn edge (IAD). The connection goes through this environment's own proxy, which re-encrypts TLS. So Cloudflare sees the proxy's TLS fingerprint, not the bot's.

| Host | Answer | Cloudflare headers |
|---|---|---|
| pump.fun (the web app) | 403, "Just a moment..." | `cf-mitigated: challenge`, `__cf_bm` cookie |
| frontend-api-v3.pump.fun (board, coin records) | 403, "Just a moment..." | `cf-mitigated: challenge`, `__cf_bm` |
| swap-api.pump.fun (pools, candles, trades) | 403, "Just a moment..." | `cf-mitigated: challenge` |
| advanced-api-v2.pump.fun | 403, "Just a moment..." | `cf-mitigated: challenge` |
| **api.pump.fun** (the official Developer API) | **404 JSON from the app** (not challenged) | Cloudflare, `__cf_bm`, `_cfuvid` |
| docs.pump.fun | 200 (Vercel) | none |

**What that shows:**
- `cf-mitigated: challenge` is Cloudflare's marker for a challenge page (R: Cloudflare's challenge-page docs). A script can't pass it: it's built to check for a browser.
- The `__cf_bm` cookie is set by Cloudflare's bot scoring, which uses it to "smooth out the bot score" (V: Cloudflare bot-score docs, updated Aug 26, 2026).
- **The same address reaches api.pump.fun unchallenged.** So this isn't Cloudflare banning the address everywhere. It's a rule on the web-app and undocumented API hosts that leaves the official API open.

**What feeds the decision (V, Cloudflare docs):**
- known bad fingerprints (heuristics);
- a machine-learning model over "headers, session characteristics, and browser signals";
- JavaScript checks;
- the `__cf_bm` session.

Bot Fight Mode "may challenge API or mobile app traffic" (V, updated Aug 3, 2026). The docs I read don't list the address's network (ASN) as a signal, although data-centre addresses are widely reported to score worse (R). **I can't separate "data-centre address" from "client fingerprint" from here,** because the proxy changes the fingerprint.

**History (V, from this repository's records):**
- **Oct 16:** the legacy `/coins` list started answering with the same check. The **home PC's** scanner saw no coins for 16 h (Ideas #319), so a home connection was challenged at least once, on that endpoint.
- **Oct 16 to the morning of Oct 22:** the "graduating" board answered Claude's cloud sessions. A research watch read it 1,407 times on Oct 21 (research/board_capture_study.py), and it "worked from there that morning" on Oct 22 (Ideas #346).
- **From Oct 22:** every pump.fun web host challenges this environment (research/PUMPFUN_WATCH_OCT26.md, and today).

**So the rule has widened over 10 days, and a home connection is no guarantee.** It may be challenged at any time, so plan for the chain either way.

**Other networks (R only, nothing tested):**
- A third-party pump.fun MCP project says the website API "sits behind a bot challenge that blocks servers" (Cloudflare Workers get 403; [pump-mcp README](https://github.com/ex0th3rmic/pump-mcp), undated, written after Oct 22).
- An Oct 19 pull request reports pump.fun API calls returning Cloudflare's 403 and falls back to DexScreener and CoinGecko ([PR #130](https://github.com/vyborovamaria3-maker/claude-project/pull/130)). It doesn't say from which network.
- **I found no report of any rented-server network that gets through.** Don't plan on one.

**The terms:**
- **The official Developer API's terms (V, updated Oct 22, 2026):**
  - The API is free, needs approval and a key, and allows 2 requests/s and 50,000 a day.
  - It serves social data only: "Market data (coin prices, trades, candles) is not part of this API today."
  - The terms bar "systematically enumerat[ing], crawl[ing] or bulk-retriev[ing]" API data.
- **pump.fun's Terms and Conditions (R: search summaries; the page itself is behind the same challenge, so I couldn't read it).**
  - Section 6.1 allows automated access, bots included, only "as the company expressly permits".
  - Section 21(h) bars bots, crawlers and scrapers that access or monitor the platform otherwise.
  - The Go.fun terms on the same site also bar circumventing "access controls, rate limits ... or security mechanisms".
- **What that means, plainly:**
  - Getting past the challenge is not a compliant option on any machine: residential proxy services, VPN hopping, solving the challenge with a headless browser, or copying a browser's cookies or fingerprint into the bot. Residential proxy pools also route your traffic through strangers' devices, often recruited with unclear consent.
  - The **compliant routes to pump.fun's data** are:
    - (a) a plain request that pump.fun's own setup lets through, possibly from home. Even that is automated use the terms reportedly allow only "as expressly permitted", so it's a grey area, not a right.
    - (b) the official API, which has no market data.
  - **Everything else has to come from the chain itself** (public data; the curve feed already built: research/ONCHAIN_DISCOVERY_OCT26.md) or from data providers under their own terms (PumpPortal, GeckoTerminal, Helius).
  - That is also what makes a rented server workable.

## 2. Latency

**Measured from here (V).** These are request times on an open connection, as the median of 4-8 requests. The first row is the proxy's own overhead: about 43 ms to Cloudflare's nearby edge.

| Endpoint | Warm request, median (range) | Minus the 43 ms baseline | New connection (TLS) |
|---|---|---|---|
| Cloudflare edge (baseline) | 43 ms (41-46) | 0 | 234 ms |
| api.mainnet-beta.solana.com, `getSlot` | 64 ms (55-78) | ~21 ms | 503 ms |
| solana-rpc.publicnode.com, `getSlot` | 50 ms (47-73) | ~7 ms | 340 ms |
| mainnet.helius-rpc.com (no key: an error answer, served by Cloudflare IAD) | 57 ms (48-81) | ~14 ms | 358 ms |
| api.jup.ag `/price/v3`, no key (served by CloudFront) | 81 ms (54-93) | ~38 ms (including Jupiter's work) | 328 ms |
| Jito block engine, New York | 47 ms (46-51) | ~4 ms | 206 ms |
| Jito, Amsterdam / London | 117 / ~113 ms | ~74 / ~70 ms | 594 ms |
| Jito, Frankfurt | 126 ms (122-133) | ~83 ms | 758 ms |
| Jito, Salt Lake City / Tokyo | ~108 / ~175 ms | ~65 / ~130 ms | |

- Helius Sender's regional hosts (ewr, fra, ams and others) are plain-HTTP endpoints (R, Helius docs). Over HTTPS through this proxy they reset, so they're not measured.
- **Reading the table:** from the US East coast, Europe adds ~75-85 ms a round trip, the same as Azure's published US East-to-Europe figures below.
- A **new** connection costs 200-750 ms here (with the proxy). At home it costs 3-4 round trips, ~100-150 ms (E).
- So keeping connections warm before the 300 s sale matters as much as geography.

**Published round trips (V: Microsoft Azure, median between regions, page updated Aug 20, 2026):**

| From | US East (Virginia) | Chicago | Frankfurt | Amsterdam | London |
|---|---|---|---|---|---|
| Canada Central (Toronto) | 18 ms | 19 ms | 97 ms | 90 ms | 81 ms |
| Canada East (Quebec City) | 26 ms | 29 ms | 94 ms | 86 ms | |
| West US 2 (Washington state; standing in for Vancouver) | 71 ms | 51 ms | 154 ms | 143 ms | |
| US East | | 19 ms | 94 ms | 85 ms | |

**The home line itself:** the CRTC's Measuring Broadband Canada (2019 data) found average peak-hour latency of ~4 ms on fibre, 12 ms on DSL and 14 ms on cable, with no real difference between peak and off-peak (R: secondary coverage; the CRTC page refused my fetch). Wi-Fi adds a few ms and occasional spikes (E).

**Where the leaders are.** A sale has to reach the current leader, and leaders are picked in proportion to stake.
- Stake by country: Germany 34.7%, the Netherlands 20.5%, the US 14.3%, the UK 8.2%, Japan 5.2%, Canada 0.7% (V: validators.solutions, updated Oct 26, 2026 10:21 UTC).
- Europe holds 72.8% of delegated stake and North America 16.2% (R: Bitwise via crypto.news, Oct 23, 2026).

**What distance costs the sale (E).** The machine's location moves the sale's landing through two round trips:
- the bot seeing the graduation, which starts the 300 s clock;
- the bot asking Jupiter for the swap, sending it to the RPC node and the node passing it to the leader.

So the delay that depends on the machine ≈ 2 × (machine-to-RPC round trip) + 2 × (RPC node to leader, one way, weighted by stake).

| Machine | Round trip to the RPC node | RPC node to leader (weighted) | Delay from distance | vs the best server | Points a trade at ~1.2 points a second |
|---|---|---|---|---|---|
| Server in Frankfurt or Amsterdam (an RPC node there) | ~2 ms | ~24 ms | ~50 ms (~140 if Jupiter answers from the US) | best | 0 |
| Server in US East | ~2 ms | ~43 ms | ~90 ms | +0-40 ms | ~0-0.05 |
| Server in Toronto | ~18 ms | ~43 ms | ~120 ms | +30-70 ms | ~0.04-0.08 |
| **Toronto home, wired** (fibre to cable) | ~22-32 ms | ~43 ms | ~130-150 ms | +40-100 ms | **~0.05-0.12** |
| Laptop on Wi-Fi in Toronto | ~30-45 ms, with spikes | ~43 ms | ~150-180 ms | +60-130 ms | ~0.07-0.15 |
| Vancouver home | ~85 ms | ~43 ms | ~250 ms | +160-200 ms | ~0.2-0.24 |

- Read these as ±50%. The 1.2 points a second is the mean slope between 1 and 2 s of latency at the 300 s sale. It comes mostly from a few coins that dump, and the median one-second cost is ~0 (research/cost_audit_study.py).
- **In context:**
  - The bot's sales already land 1-2 s after their target.
  - Waiting for the next 2-second pool read alone adds ~1 s on average, ~1.2 points.
  - The 3% slippage limit's failed sales and retries cost ~1.2 points a trade (cost audit).
  - Those are code questions, and each is worth about ten times the hosting choice.
- **In money:** at 70-90 trades a day, 0.1 point a trade is 2-2.7 stakes a month. At the 0.053 SOL stake that's ~0.11-0.14 SOL, about **C$15-20 a month** (SOL US$100.90 at 14:07 UTC, USD/CAD 1.3993). That is roughly a server's price, and it grows with the stake.
- **In paper the cost is zero:** paper fills and the shadow book don't depend on the machine's speed.

## 3. Reliability and cost

**Power (V: Ontario Energy Board 2024 scorecards, published Sept 2025).** These are the standard measures; major-event days are typically left out.

| Utility | Hours without power per customer | Cuts per customer |
|---|---|---|
| Toronto Hydro, 2024 | 0.94 h | 1.29 (~44 min each) |
| Hydro One (mostly rural), 2024 | 7.66 h | 2.68 |

- Storms add days now and then.
- **A UPS's value:** a 1000-1500 VA unit runs a desktop and router for roughly 20-60 min (E, depending on the draw). That covers most single cuts in a city. Through a longer one, it shuts the PC down cleanly, and BIOS Power On brings it back.
- In a wide blackout the ISP's own street equipment may go down too, and then the UPS only buys a clean stop.
- A cut under 12 h doesn't lose a test day by itself.

**ISP outages.**
- They are usually short. The worst case is the Rogers outage of July 8, 2022: 15+ hours for ~12 million customers, with some out for days (R: CRTC's review summary via BNN Bloomberg, Jul 5, 2024; Wikipedia).
- A phone hotspot is a manual fallback. Automatic failover needs a dual-WAN router with LTE (~C$150-300 plus a data plan, E). That's not worth it in paper.

**Windows Update.**
- Active hours can span at most 18 h, and Windows restarts outside them (R: Microsoft Q&A, Windows Central). Users report occasional restarts anyway.
- With autostart `-AtStartup`, the bot is back within minutes of a restart.

**The real risk at home is a long failure with nobody there:** a dead power supply, a frozen PC, or a storm while you're away for the week. The heartbeat alarm tells you, and the smart plug can fix a freeze. Hardware needs a person.

**Electricity (E).**
- Ontario's regulated prices from Nov 1, 2025 were 9.8 / 15.7 / 20.3 ¢/kWh (off-peak, mid-peak, on-peak), or 12.0 / 14.2 ¢ tiered (R: OEB; new prices apply from Nov 1, 2026). Delivery charges come on top.
- A desktop at 60-100 W around the clock uses 44-73 kWh a month: **~C$6-12**.
- A laptop at 15-30 W uses 11-22 kWh: **~C$2-4**.

**Rented servers (V, read Oct 26; converted at Bank of Canada Oct 23: USD 1.3993, EUR 1.5667):**

| Provider | Plan | Price | CAD a month (before tax) | Regions of interest |
|---|---|---|---|---|
| DigitalOcean | 1 GiB / 1 vCPU / 25 GiB, 1,000 GiB transfer | US$6 | ~$8.40 | Toronto (TOR1), New York, Frankfurt, Amsterdam (regions page verified Oct 9, 2026) |
| DigitalOcean | 2 GiB / 1 vCPU / 50 GiB | US$12 | ~$16.80 | same |
| Hetzner Cloud | shared vCPU "from" €5.99 (cost-optimized: "Currently not available") / €6.49 (regular), excl. VAT | | ~$9.40 / ~$10.20 | Germany (near Frankfurt), Finland, Ashburn, Hillsboro. Its June 15, 2026 price rise hit US plans hardest (R) |
| OVHcloud (Canadian site) | VPS-1: 2 vCores / 4 GB / 40 GB | "From $6.20 /month" (currency not labelled) | ~$6-9 | Beauharnois, Quebec (R, from a benchmark site; the page names no locations) |

- **Sales tax:** foreign providers registered for GST/HST add it (13% in Ontario, E).
- **Size:**
  - 2 GB is comfortable. The bot is Python with numpy and scikit-learn; 1 GB works with swap (E).
  - The curve feed uses ~0.25-0.45 GB a day, ~10-15 GB a month (V, ONCHAIN_DISCOVERY_OCT26.md), far under any plan's transfer.
  - A dedicated server (OVH Canada from ~US$107 a month, R) buys nothing for this bot.
- **Uptime:** providers advertise 99.9-99.99% (R; not checked per provider), meaning a few minutes of maintenance reboots a year. systemd restarts the bot.
- **Every rented server, Canadian ones included, has a data-centre address.** A Toronto server is no better with pump.fun.

**Data residency.**
- No rule I found requires an individual's trading-bot data to stay in Canada. PIPEDA covers organizations handling other people's personal information, which this journal doesn't hold (E).
- **Tax records:** the CRA treats records kept outside Canada and reached from Canada as *not* kept in Canada. It may accept a copy kept in Canada in a readable format (R: CRA IC05-1R1).
- **Simple fix:** keep the nightly journal backups on the home PC or laptop too (they are what `memebot tax-export` reads). A Toronto or Beauharnois server avoids the question for ~20 ms more latency.

**The hybrid** is a server plus discovery and candles from the chain or official sources.
- Discovery is already on-chain (`scan_source: chain`).
- The official API can't supply candles: it has no market data. So candles must come from the curve feed's writes and the pool's reserves (plan 6.1 in ONCHAIN_DISCOVERY_OCT26.md), with GeckoTerminal's pool OHLCV as a second source after graduation.
- Once that is built, and checked against the board's candles on the same triggers, the server is the better live machine.
- What stays pump.fun-only:
  - the buyback-status early sale (off by default: `sell_when_boost_done: false`);
  - the research tapes;
  - the offline research tools. Those can run at home, if home answers.

## 4. Security: who can reach the key

| | Home PC | Laptop | Server |
|---|---|---|---|
| Code on the machine (the update path, malware, libraries) | Yes: the main route (SECURITY_OCT26 finding 1) | Yes | Yes, but a single-purpose server has no browser, email or games to bring malware in |
| People with physical access | Household; a burglar if the disk isn't encrypted | **Theft or loss when carried**; the school's IT admins on a school-managed laptop | The provider's staff and its host machine. It can copy the disk and memory, so encrypting a server's disk doesn't protect against the provider (E) |
| Remote access | Chrome Remote Desktop account; Telegram | Same | SSH: keys only, no passwords; anyone who gets into your provider account (use two-factor sign-in); legal requests to the provider |
| Disk encryption | Device Encryption or BitLocker. It protects a stolen, switched-off drive, not a running PC | **Essential** | Little value against the provider; fine against a discarded disk |

**What protects you on any machine:**
1. **The separate trading wallet** holding only the stake, with profits swept out to a wallet that's never on the bot's machine. This caps every row above (SECURITY.md item 1).
2. **The protected `release` branch** (SECURITY_OCT26, "What you should do" item 2).
3. **No other wallets, seed phrases or exchange logins** on the bot's machine.
4. **No key at all during paper.**

A provider is one more party with physical access. With only the stake on the wallet, that's an acceptable trade for live. A family PC used for everything else is arguably the bigger risk.

## 5. What would change the answer

- **`memebot net-check` at home.** If home is blocked too, the home PC's only advantage is gone: plan the server for as soon as the candle fallback is validated. If home answers, stay home for paper.
- **The on-chain candle fallback ships and matches the board's candles.** Then a server is the better machine for everything, paper included. Move, and change `scan_source` at the same time (one certification restart).
- **pump.fun adds market data to its official API, or grants express bot access.** That allows any machine, with a key.
- **pump.fun's challenge reaches residential lines** (it did once, on `/coins`). Then home and server are equal for pump.fun, and the server wins on uptime.
- **The home PC can't be repaired soon,** and the laptop can't stay home. Then a server for paper now: paper profit and loss runs, the shadow book stalls, and you accept a new certification test. That is better than nothing only if the stand-in can't run.
- **Bigger stakes.** The distance cost scales with the stake (§2), and so does the case for a server near the leaders.
- **A strategy that needs sub-second speed** (Ideas #219's "1 s line"). Then a Frankfurt or Amsterdam server and a staked sender (Helius Sender or Jito), not a home line.
- **You live in Western Canada.** The home line's distance cost roughly doubles (~0.2 points a trade), which strengthens the server for live.
- **Living in Quebec or wanting Canadian data residency:** pick a Toronto or Beauharnois server; latency is fine.

## Notes

- README "Running 24/7 on a cloud server (recommended)" and docs/VPS.md (Sept 26) predate the Oct 22 block. On a server today the board and candles are refused. They need a line saying so, and `scan_source: chain` or `fallback` for any server. Not changed here.
- **What was run:**
  - One plain request each to six pump.fun hosts. No retries, no changed headers, nothing aimed at the challenge.
  - About 60 small requests to public RPC nodes, Helius (no key), Jupiter (keyless), PumpPortal and Jito.
  - Scripts and raw output: the scratchpad files cf_probe.py, lat.sh, warm.py, lat1.txt and warm1.txt (not committed).
  - No secrets read, no code changed.

## Sources (accessed Oct 26, 2026)

- Cloudflare, Bot scores (updated Aug 26, 2026), V: https://developers.cloudflare.com/bots/concepts/bot-score/
- Cloudflare, Bot Fight Mode (updated Aug 3, 2026), V: https://developers.cloudflare.com/bots/get-started/bot-fight-mode/
- Cloudflare, detecting a challenge page (`cf-mitigated`), R: https://developers.cloudflare.com/cloudflare-challenges/challenge-types/challenge-pages/detect-response
- pump.fun Developer API docs and terms (updated Oct 22, 2026), V: https://docs.pump.fun/llms-full.txt
- pump.fun Terms and Conditions, Sections 6.1 and 21(h), R (challenged when fetched): https://pump.fun/docs/terms-and-conditions ; Go.fun terms, R: https://pump.fun/docs/go-fun-terms
- pump-mcp README (undated, after Oct 22), R: https://github.com/ex0th3rmic/pump-mcp
- PR #130, "Fix Pump.fun 403" (Oct 19, 2026), R: https://github.com/vyborovamaria3-maker/claude-project/pull/130
- Microsoft, Azure network round-trip latency statistics (updated Aug 20, 2026), V: https://learn.microsoft.com/en-us/azure/networking/azure-network-latency
- CRTC, Measuring Broadband Canada (2020 report, 2019 data), R: https://crtc.gc.ca/eng/publications/reports/rp200601/rp200601.htm
- validators.solutions, data centres and stake by country (updated Oct 26, 2026 10:21 UTC), V: https://validators.solutions/en/validators/data-centers/
- crypto.news on Bitwise's stake report (Oct 23, 2026), R: https://crypto.news/solana-validator-stake-europe-72-8-percent-bitwise/
- Helius Sender regional endpoints, R: https://www.helius.dev/docs/api-reference/sender/ping.md
- Ontario Energy Board 2024 scorecards, Toronto Hydro and Hydro One (published Sept 2025), V: https://www.oeb.ca/documents/scorecard/2024/
- OEB, RPP prices from Nov 1, 2025, R: https://oeb.ca/node/5346
- 2022 Rogers outage, R: https://en.wikipedia.org/wiki/2022_Rogers_Communications_outage ; BNN Bloomberg (Jul 5, 2024): https://www.bnnbloomberg.ca/business/company-news/2024/07/05/crtc-posts-independent-report-on-rogers-outage-says-company-made-necessary-changes/
- Windows active hours (18 h at most), R: https://www.windowscentral.com/how-configure-active-hours-windows-11
- DigitalOcean Droplet pricing, V: https://www.digitalocean.com/pricing/droplets ; regions (verified Oct 9, 2026), V: https://docs.digitalocean.com/platform/regional-availability/
- Hetzner Cloud, V: https://www.hetzner.com/cloud/ ; June 2026 price rise, R: https://northflank.com/blog/hetzner-cloud-server-price-increases
- OVHcloud Canada VPS, V: https://www.ovhcloud.com/en-ca/vps/
- Bank of Canada exchange rates (Oct 23, 2026), V: https://www.bankofcanada.ca/valet/observations/FXUSDCAD,FXEURCAD/json
- CRA IC05-1R1, Electronic record keeping, R: https://www.canada.ca/en/revenue-agency/services/forms-publications/publications/ic05-1/electronic-record-keeping.html
- UPS prices, R: Dell Canada CP1500PFCLCD (C$322): https://dell.com/en-ca/shop/cyberpower-pfc-sinewave-series-cp1500pfclcd/apd/a5883029/power-cooling-data-center-infrastructure ; APC BE600M1 (~US$95-140): https://www.compsource.com/buy/BE600M1/Apc-Schneider-37/APC-BackUPS-600VA-120V-1-USB-charging-port-7-NEMA-outlets-2-surge--Tower--10-Hour-Recharge-/
- SOL price: Jupiter Price V3, US$100.90 at 14:07 UTC, V.
