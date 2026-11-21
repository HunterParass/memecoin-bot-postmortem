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
