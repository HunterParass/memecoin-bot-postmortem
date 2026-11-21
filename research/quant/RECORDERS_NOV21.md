# Report-only recorders from buy/sell round 2 (Nov 21 2026, Ideas #406): one bundle for the owner

Buy/sell round 2 (`research/quant/EXITS_ROUND2.md`) found nothing that beats today's buy and sale. The three agents
were x-stop, x-entry and x-hazard. Their red team, x-audit, agreed.

What the round couldn't settle, it could settle on live data the bot doesn't keep today. Each agent listed what the
bot should record (14 items). This file merges them into one bundle.

**What "report-only" means:**
- No trade changes.
- No test changes.
- The policy fingerprint stays 1eef0f8e.
- The bot writes the data to its journal. Nobody reads it until a later study is registered and read once, as with
  the decision paths. That follows the blinding rule.

## Part 1: free (no extra RPC credits)

| # | what | from | the question it settles later |
|---|---|---|---|
| 1 | The curve price at every 5-s scan for 2 min after each look, bought or not, and the second the curve completes | x-entry 1, 4; x-hazard 4 | Any entry timing, on the right universe (x-audit's X1). Also the momentum check's inputs. |
| 2 | Why the shadow book didn't trade a look-buy (the race cut, or no candle entry), as a flag | x-entry 2 | Stops every later study inheriting the post-look selection that made the wait look good. |
| 3 | The buyback agent's last buy on each graduate the bot bought: its time, total spend, and the pool price at it and 15, 30 and 60 s after | x-stop 2 | Where the ~-29% cliff sits now. The agent stops ~20 s sooner since Nov 4, so the g+294-306 sale may sit at its edge. |
| 4 | Fill quality: the decided price, the fill, and the dearest and cheapest trade inside the 2-s fill window, on every buy and sale | x-entry 5, x-stop 5 | Every study assumes fills match the model. |
| 5 | Watch-mode lines, computed but never acted on: the changepoint sale's would-be time and price, and the insider watch's whole balance series (not only its first alarm) | x-hazard 2, 3 | The changepoint sale's forward check (+0.66 on old data; between -0.29 and +1.19 at the look's entries), read once at ~300 closed buys. |

These come from data the bot already sees: the scanner, the feed, the trade stream, and the agent tape it reads for
its timed sale. Item 3's shadow sales (all at g+30, the agent-timed sale, and the hybrid; x-stop 4) are derived from
items 3 and 6, with no extra cost.

## Part 2: costs RPC credits (optional)

| # | what | from | cost a month |
|---|---|---|---|
| 6 | The pool price every 15 s from g to g+600 on every graduate the rule bought, also after the bot has sold | x-stop 1 | ~45k credits |
| 7 | For a bought coin at 2x the graduation price or more at the agent's last buy, the pool price every 60 s to g+3600 | x-stop 3 | ~1k (about 1 coin in 50) |
| 8 | Each buy's full curve tape from the buy to graduation or the 2-h stop, with wallets | x-hazard 1, x-entry 3 | 0 if the trade stream carries it; else ~10 credits a 100 trades, 100-1,500 trades a coin |

**The budget.** The month's committed use is ~0.91M of the free plan's 1M:
- the bot itself, ~0.63M;
- L99, ~0.1M;
- the decision paths, capped and self-pacing under 90%;
- SD300, ~0.05M.

Part 2 would run under the same budget guard. Whatever it spends comes out of the decision paths' daily allowance.

## Order of work

Build after SD300 is merged: both touch the look in `memebot/strategy/boost.py`. The bundle is about a day's build,
with a test per recorder and the fingerprint check. It needs the owner's yes, and the owner picks the parts: Part 1
alone, or Parts 1 and 2.

## How it's built (Part 1 only, Nov 21)

The owner chose Part 1. Part 2 (items 6-8, RPC credits) is not built.

**Where it lives.** `memebot/strategy/recorders.py` holds all five. The engine tells it what it already sees through
`Engine._rec` (memebot/engine.py), which swallows anything a recorder raises: the hooks only add to memory, never touch
the journal and never raise into a trade. The recorders' own loop (`Engine.recorders_once`, every 5 s) does the journal
writes, the joins and the pruning. Nothing in trading reads any of it: BOOST's decisions, exits, sizing, slots, paper
wallet, vault, the certification and the registered tests are unchanged; the fingerprint stays 1eef0f8e.

| # | what is kept | where it comes from (no new request) | row |
|---|---|---|---|
| 1 | the curve at every scan for 2 min after each look decision, bought or not; the second the curve completed | the scan's own coin row (`boost_once`) and the on-chain feed's state; completion from the feed, the board, the held coin's read or PumpPortal's migration event | `look` |
| 2 | why the shadow book didn't trade a look-buy: `traded`, `race cut`, `no candle entry` or `other` | the shadow book's own kept candles (`shadow_candles`) and its own entry rule, every 10 min | `shadow` |
| 3 | the agent's last buy: time, the agent's total spend, the pool price after it, and 15, 30 and 60 s after it | the decision paths' own reads, handed over after each path is kept (`ShadowBook.path_listener`); the path's record is unchanged | `agent` |
| 4 | each paper buy and sale: decided price, fill, and the dearest and cheapest price inside its 2 s | the fill itself; the feed's curve states in the window at once; the coin's own trades in it from its decision path's raw trades (`decision_raw`) hours later | `fill` |
| 5 | the changepoint sale on each held curve position (every 5 s and on each trade: P(run < 30 s), the regime mean, each alarm's time, price and price 2 s later), and the insider watch's whole balance series | the feed's writes and the engine's 2-s reads of held curve coins (net flow = the change in the curve's virtual SOL); the insider watch's own polls (`InsiderAlarm.check` now keeps the combined balance) | `bocpd`, `insider` |

The changepoint detector is x-hazard's code line for line (`Bocpd`; the test checks it against `xh_rules.bocpd` to
1e-9), with its settings frozen in the module: sd 3 SOL a 5-s step, prior N(0, 5^2), hazard 1/30, run lengths to 120
steps, alarm at P >= 0.5 and mean <= -4. The 5-s grid starts at the fill. "On each trade" is each observed change of
the curve's reserves, taking the step so far as the step. Prices are kept as shares of the graduation price.

**The journal.** One table, `recorder_rows` (item, key, ts, done, JSON data), pruned once a day after
`recorders.retain_days` (120). A synthetic busy day (80 looks, 80 shadow flags, 80 decision paths, 30 fills, 15 held
coins of which 3 sit the whole 2 h at a trade a second, 80 insider series of which 10 run 2 h) is 0.68 MB of data;
a typical day ~0.3 MB. So at most ~85 MB at 120 days. Rows are bounded (3,000 observations and 1,439 steps a watch,
1,500 polls a series).

**The switch.** `recorders.part1` (on), with `looks`, `shadow_flags`, `agent`, `fills`, `watch` under it and
`retain_days` (config.example.yaml). None of them is in the fingerprint.

**What it shows.** One `memebot doctor` line, counts only: rows in 24 h per item, the share of scans seen in the
looks' windows, shadow flags waiting, fills waiting for their decision path, the recorders' own errors, the table's
size. No price, flag split, alarm count or graduation count (each would be a result). Nothing goes to /today,
Telegram or the log but failure counts by hook name.

**What wasn't built, and why.**
- Item 3's prices 15, 30 and 60 s after the last buy are kept only where the decision path's pool read reaches (its
  sale window ends at g+322). The agent's last buy is usually at g+305-340, so most are `not_read`. Reading the pool to
  ~g+400 would cost ~80 more credits a graduate (~90k a month at ~38 graduates a day; my estimate). The time, the
  spend and the price at the last buy are free (the agent's vault read: its BoostBuyAndBurnEvent prices it exactly).
- Item 4's trades: a sale outside the decision path's raw windows (e.g. a sale between g+44 and g+292, or a stop off
  the time stop's window) has none (`outside the decision path's reads`); reading it would be new requests. The feed's
  part is per write (a slot's last state, not each trade), and needs the feed (scan_source fallback or chain). Block
  times are whole seconds, so the trade window is [floor(decided), decided + 2].
- Item 5's insider series ends where the watch already stops polling (graduation, 2 h, or in watch mode once its
  120-s moment is kept); polling on would cost credits. Without the feed, the curve watch has only the 2-s reads (10 s
  under 50% of the graduation price).
- Nothing is resumed after a restart: an open look window, curve watch or insider series is lost (the bot writes what
  it has at a clean stop). Item 3 starts with the paths read from now on (no backfill).
- The decision paths are read ~2 h 12 min or more after a decision, paced by the RPC budget, so items 3 and 4's
  second part follow that pace.

**Tests.** tests/test_recorders_nov21.py (synthetic data): each item, the detector's parity, the blinding (doctor,
/today, Telegram, the log), a recorder that raises or a journal that refuses (no trade changes), the pruning, the
size bound, the flag and the fingerprint.
