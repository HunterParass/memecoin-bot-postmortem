# Beyond BOOST: is there anything else worth trading? (Oct 5 2026, Ideas #243-#245)

The question: our bot only trades the BOOST window (buy on the curve at 85%+, sell 300 s after graduation). Is
there value anywhere else on pump.fun, or on other launchpads?

## Short answer

**No. On October's coins, the BOOST window is the only place a trade made money.**

- Every other way into a graduated coin lost, for every coin type and every entry from 5 minutes to 6 hours
  after graduation. With the luckiest 2% of trades left out, it was 0% to −82% a trade after costs.
- The reason is mechanical. The BOOST buyback holds the price up for about 6 minutes. Seconds after it
  ends, the farmers dump, and the coin falls off a cliff (often 95% in 2 seconds).
- Our 300 s sale comes before that cliff on 98% of the coins our rule buys.
- Other launchpads have nothing like the BOOST. Their buybacks buy the platform's own token (BONK, RAY,
  PUMP), not the coins launched on them.

Everything tested before (summer 2026) said the same:
- buying at graduation (2,344 coins), copy trading, Telegram calls, creator history and chart signals;
- daily rules on established memecoins (POSTMORTEM.md, DEEP_RESEARCH.md, PROFITABLE_BOTS.md);
- trend following on SOL (#240).

## 1. Other launchpads and new pump.fun features (web, Oct 2026)

| what | the mechanism | a flow a slow bot could trade? |
|---|---|---|
| pump.fun BOOST | ~17.6 SOL (or ~$2,516 USDC) of each graduated coin's liquidity buys the coin back for ~5-6 min ([KuCoin](https://www.kucoin.com/blog/pump-fun-boost-mode-explained)) | **Yes: what our bot trades** |
| pump.fun's PUMP buyback | 50% of net revenue buys PUMP back, ~$1M+ a day in late Sept, $466M+ in total ([Bitcoin.com](https://news.bitcoin.com/pump-fun-burns-370-million-pump-tokens-revenue-buyback/), [Blockonomi](https://blockonomi.com/pump-fun-pump-surges-20-as-platforms-buyback-program-exceeds-466m)) | No. It's a $1B+ token, the buyback is public and priced in, and it's not a memecoin edge |
| Mayhem Mode | pump.fun's AI agent trades an extra 1B tokens for 24 h; no BOOST; didn't lift launches or revenue ([The Block](https://www.theblock.co/post/379285/pump-funs-new-mayhem-mode-fails-boost-token-launches-revenue)) | No (below: they crash at graduation) |
| New quote assets | coins priced in USDC, tokenized stocks and ~90 other pairs ([The Defiant](https://thedefiant.io/news/defi/pump-fun-lets-creators-launch-coins-priced-in-tokenized-stocks)) | No. The USDC pairs did worse than SOL pairs (below), and our scanner trades SOL pairs only |
| Bonk.fun, Raydium LaunchLab, Bags, Believe | fees fund BONK or RAY buybacks, or go to creators; pump.fun has ~85% of launches ([madeonsol](https://madeonsol.com/compare-launchpads)) | No. No buyback of the launched coins |

## 2. Every graduated coin type over 24 hours (research/market_map_study.py)

This covers all 1,049 coins that graduated on Oct 4-5, from 1-minute prices for 24 hours after graduation. A round trip costs 3.5%. Average return a trade after costs, with the average
excluding the best 2% in brackets:

| coin type | +5 min | +30 min | +1 h | +6 h | buy at +10 min, hold 1 h | buy at +1 h, hold 6 h |
|---|---|---|---|---|---|---|
| BOOST coins (our kind, 342) | 0.86x | 0.11x | 0.08x | 0.07x | −23% (−32%) | −13% (−18%) |
| one-buy launches (487) | 1.05x | 0.05x | 0.04x | 0.01x | −31% (−39%) | −9% (−11%) |
| Mayhem (no buyback, 154) | 0.36x | 0.18x | 0.13x | 0.06x | −23% (−44%) | −13% (−33%) |
| USDC and other quotes (66) | 0.74x | 0.33x | 0.23x | 0.11x | −6% (−21%) | −25% (−27%) |

The first four columns are the median price as a multiple of the graduation price. The study has 30 entry/hold
combinations per type, plus filters: only coins still above the graduation price, or only coins under 0.3x
of it. With the best 2% left out, 100 of the 101 combinations are negative. The one exception is one-buy
launches still above their graduation price 6 h after graduating, held 6 h: +3.1% a trade on 42 trades.
By chance alone about 5 of 101 would look that good. The positive averages (Mayhem bought at +5 min: +29%;
USDC pairs at +6 h for 6 h: +12%) each come from one or two outlier coins, with medians of −51% and −3%.
(Corrected Oct 5: the first download missed the early hours of the 17 busiest coins; re-fetched, nothing
changed.) After 1 hour most coins barely trade: the median moves 0%, and the 3.5%
cost is the whole result.

## 3. The BOOST cliff, second by second (research/boost_cliff_study.py)

BULLISH, Oct 5:
- One wallet bought every ~12 s from 264 s to 347 s after graduation: the buyback agent.
- At 351 s one wallet sold 20.7 SOL, and about 200 more wallets sold within 2 seconds.
- The price went from 1.01x the graduation price to 0.05x.

Across all 342 coins that climbed and got the buyback (1-second prices to 900 s):

- **When the cliff comes** (first under 0.3x after holding 0.6x+, 55 coins): 10% by 247 s, median 361 s,
  90% by 674 s. On the coins that faded instead, the median price was 0.95x at 300 s, 0.62x at 420 s and
  0.18x at 900 s.
- **Our rule's coins (226): the cliff came before 300 s on 5 (2.2%).** On those, our sale lands after the
  crash. The bot already sells at once when pump.fun reports the buyback COMPLETED (#78).
- **Sale time** (our rule's coins, before costs):

  | sell at | 240 s | 270 s | 285 s | 300 s | 330 s | 360 s |
  |---|---|---|---|---|---|---|
  | average | +28.4% | +34.3% | +34.1% | +32.8% | +34.7% | +28.9% |
  | under 0.3x | 10% | 11% | 12% | 13% | 13% | 24% |

  240-330 s are the same within noise. By 360 s the farmers' dump has started on a quarter of the coins.
  **300 s stays.**
- **Mayhem coins** dump at graduation itself (median cliff 4 s after): 0.09x by 300 s. The scanner skips
  them all.

### The buyback agent is a clock (research/boost_agent_study.py, 9 coins, every trade to +420 s)

| | the 5 coins with complete trade lists |
|---|---|
| total bought | **17.58 SOL** on every one |
| buys | 29-30, one every **12.0 s** (11-13 s; now and then a missed slot, 27-32 s) |
| first buy | 1-7 s after graduation |
| last buy | **334-356 s** after graduation |
| buy size | varies, 0.33-0.92 SOL |
| wallet | a fresh wallet for each coin (9 coins, 9 wallets) |

On the other 4 coins the download hit its page limit before graduation. Their partial counts fit the same
schedule (every 12 s, last buy 329-349 s).

So the BOOST is a fixed ~6-minute schedule: about 30 buys of ~0.59 SOL, 12 s apart. Our 300 s sale comes
35-55 s before the agent's last buy, while it is still buying. The cliff follows the end of the buyback, but
not instantly: 35, 42, 92 and 486 s after the last buy on the coins here. Some coins never get a clean
cliff and fade instead. Ash fell off a cliff at 40 s, long before the buyback ended: a dump bigger than the
buyback (the ~2% case). Nothing to change; this explains why 300 s works.

## 4. Buying right after graduation instead of before (DEEP_RESEARCH #13, now second by second)

If the buyback holds the price for ~6 minutes, why not buy just after graduation and sell at 300 s? This
also catches the fast graduators our +15 s look misses (#219). On 342 coins that climbed, buying at +5 s
(as fast as our bot could react) and selling at 300 s:

| half of the day | average after costs | median | without the best 2% |
|---|---|---|---|
| earlier half (171 coins) | +1.4% | −6.7% | −5.6% |
| later half (171 coins) | −7.1% | −16.9% | −13.5% |

One-buy launches did worse (−10% and −16%). The bots that buy in the graduation block take the pop.
**The BOOST trade's profit comes from holding through graduation, which only a buy on the curve does.**
Same answer as September.

## 5. Sandwich bots (#235, research/sandwich_study.py)

Across 74 BOOST coins, none of 4,326 curve buys and none of 1,202 sales at our size (0.01-0.1 SOL) were
sandwiched (COSTS.md).

## What it means for us

1. **Stay with BOOST.** Nothing else on pump.fun or the other launchpads is worth a strategy now. The other
   strategies in the bot stay off.
2. **Don't hold past the BOOST.** The sale at 300 s and the early sale on COMPLETED (#78) are right. Any
   "let it run" idea fails on the cliff.
3. **What could change this:** pump.fun changing the BOOST (#194 and #241 watch for that), or a new
   launchpad mechanism that buys back its own coins. Re-run research/market_map_study.py and
   boost_cliff_study.py about monthly; each takes ~1 hour. pump.fun's list only reaches back about one day,
   so each run is one day of coins.

Caveat: one day of coins (Oct 4-5). The summer studies covered three months and said the same.
