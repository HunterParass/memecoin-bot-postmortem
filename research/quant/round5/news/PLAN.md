# Following Elon Musk's posts about coins: the plan, fixed before any return was computed (Nov 29, 2026)

The owner: "compare our chances to day trading on live news, like whenever Elon Musk posts, coins fly", then "test it,
but we would also run our own filters". The question: when Elon Musk posts about a coin, how much of the price move
happens before a person or a slow bot can act, and does a follower who buys 30 s, 60 s or 5 min after the post make
money after costs? Then: do a few filters stated here, in advance, pick the posts worth following?

Written after counting posts and events (below) and before any price was read for any event. Nothing below changes
once scoring starts; anything added later is marked as added, with the reason.

## Data (public, keyless)

- **Posts:** the Hugging Face dataset `fdaudens/musk-tweets`
  (https://huggingface.co/datasets/fdaudens/musk-tweets), one CSV (`elonmusk_data_fixed - Sheet1.csv`, 41.8 MB,
  78,616 rows): a social-listening export of 76,866 posts by @elonmusk from 2013-03-08 to 2025-05-08, with each
  post's link. The time comes from the post id (X's ids carry the creation time to the millisecond; the file's own
  `CreatedTime` agrees to within 1 s on every row). 68,221 are his own posts and replies (reposts left out).
  - **Missing:** posts deleted before the export (early 2025) and anything after 2025-05-08. The file marks a photo
    but not what it shows, so an image-only post (no words) can't be read: e.g. a photo post at 2021-01-28 22:47 UTC
    with no text is left out whatever it showed.
  - **Cross-check:** Zenodo record 14836471 (https://zenodo.org/records/14836471; 60,567 posts 2010-06 to 2025-01,
    times to the minute in mixed time zones, 76% of its ids broken by a spreadsheet). 97.7-99.7% of its 2014-2024 posts
    are in the main file at the same minute; 11-13% of the main file's 2017-2020 posts are not in it. Both were
    collected late, so a post deleted early is missing from both.
  - **Not used:** Kaggle (needs a login), X itself (no scraping, no API key). Polymarket's tweet-count archive
    (`dizpers/polymarket-elon-musk-tweet-markets`) covers 2026 but has counts, no text, so it can't say which posts
    are about a coin. **No dataset with post text covers Aug - Oct 2026, so the optional pump.fun part is skipped.**
- **Prices:** Binance spot 1-second candles from https://data.binance.vision (`data/spot/monthly/klines/<PAIR>/1s/`):
  DOGEUSDT (from 2019-07), BTCUSDT and ETHUSDT (from 2017-08), SHIBUSDT (from 2021-05). Every second has a row (a
  second without trades repeats the last close). USDT taken as US$. Only the months an event or its null needs are
  downloaded, one at a time, into a new empty folder, read into a compact array, then deleted.

## Which posts count (events.py)

- Text cleaned of links and @handles first (Elon replies to accounts such as `@cb_doge` constantly; a handle is not
  a post about the coin).
- **DOGE:** any word containing "doge" (Doge, Dogecoin, Dogefather, underdoge...). From 2024-08-19, "DOGE" is the
  US government department, so only "dogecoin", "$doge" or "doge coin" count; the other posts with the word go to
  a separate **placebo** class, GOVDOGE, priced on DOGEUSDT (does the word alone move the coin?).
- **BTC:** "bitcoin(s)", "BTC". **ETH:** "ethereum", "ETH". **SHIB:** "shib", "shiba" (Shiba Inu).
- Named but not priceable on Binance spot at the time (counted, not priced): FLOKI (his dog; FLOKIUSDT listed
  2023-05, his posts were 2021-22), "Kekius" (never on Binance), DOGE in April 2019 (DOGEUSDT listed July 2019).
- A post naming two coins is an event for each. A post within 60 minutes after an earlier post about the same coin
  is folded into that event (the follower trades the first post only).
- Posts, replies and "mention" posts count; reposts don't. A photo counts only through its words.

Counts (events, priceable):

| Coin | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | All |
|---|---|---|---|---|---|---|---|---|---|---|
| DOGE | 0 | 0 | 0 | 5 | 46 | 12 | 11 | 3 | 0 | 77 |
| BTC | 1 | 2 | 1 | 6 | 18 | 3 | 0 | 0 | 1 | 32 |
| ETH | 0 | 2 | 2 | 1 | 3 | 1 | 0 | 0 | 0 | 9 |
| SHIB | 0 | 0 | 0 | 0 | 2 | 0 | 1 | 0 | 0 | 3 |
| GOVDOGE (placebo) | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 6 | 21 | 27 |

121 coin events in all: 89 before 2022, 32 from 2022 on.

## Prices and the clock

- T = the post's creation time (from its id, to the ms).
- p(t) = the close of the last complete 1-second candle before t (the candle opening at floor(t) - 1 s).
- A price is stale if the last trade before t is more than 120 s older than t. An event or null draw with any stale
  price it needs is dropped and counted.

## What is measured

1. **The path:** p(T + x) / p(T) - 1 (gross %) at x = -10 min, -5 min, -1 min, -10 s, +5 s, +10 s, +30 s, +60 s,
   +2 min, +5 min, +15 min, +60 min: mean, median, 90% interval; and the same minus the null A path (below).
2. **How fast the move goes:** the share of the 5-minute move done by +5 s, +30 s and +60 s = mean r(+x) / mean
   r(+5 min), with a 90% interval; on all events and on the "clear jumps" (5-minute move above the 90th percentile
   of that coin-month's random 5-minute moves).
3. **The follower:** buys at T + 30 s, + 60 s or + 5 min; sells 5, 15 or 60 minutes after the buy (9 cells). Net =
   p(sell)(1 - c) / (p(buy)(1 + c)) - 1 with **c = 0.15% a side: Binance spot taker fee 0.10% + slippage 0.05%**
   (0.30% a round trip). Stress line (reported, not tested): c = 0.35% a side. Reference lines (reported, not
   tested): a bot buying at T + 5 s; an "insider" buying at T - 60 s and selling at T + 5 min.
   For each: n, mean, median, mean without the top 1% (the top ceil(1% of n) dropped), 90% interval, share of losing
   trades, P(mean <= 0).
4. **Over the years:** per year (all coins, and DOGE alone): events, mean 5-minute move, the share done by +30 s,
   the follower's 30 s -> 5 min net and its lift over null A.
5. **Placebo:** GOVDOGE posts on DOGEUSDT, the same tables (descriptive).

Intervals and P(mean <= 0) come from resampling whole UTC days of posts (10,000 draws, seed 7).

## The nulls

- **A, random times like the post's:** the same coin at the same time of week 1, 2, 3 and 4 weeks before and after
  (T +/- 7k days, k = 1..4), dropping a draw within 3 h of any post about the coin (DOGE and GOVDOGE both count for
  DOGEUSDT) or with a stale price. An event's null = the mean of its valid draws. **Lift = the event's net minus its
  null's.** P(lift) by randomization: 10,000 times, each event's return is replaced by one of its own null draws at
  random; P = the share of those means at or above the events' mean.
- **B, the move already under way:** per coin and month, 2,000 random times (seed 7; valid prices; 3 h or more from
  any post about the coin). Each event is matched to the random times of its coin-month whose move over the 10
  minutes before falls in the same decile as the event's. Lift and P as for A. Also reported: the events' moves over
  the 10 and 60 minutes before the post against null A's.

## The filters (at most 5; on the pooled coin events, GOVDOGE excluded)

| | Filter | Kept side | Other side |
|---|---|---|---|
| F1 | First post about the coin in 7 days | no post about the coin in the 7 days before | a repeat |
| F2 | Flat hour before | the move over the 60 min before, in absolute value, below the median of the coin-month's random times (null B) | moving |
| F3 | The first 20 s (momentum vs fade) | jump: r(T -> T + 20 s) above the 90th percentile of the coin-month's random 20-s moves | no jump |
| F4 | US daytime | posted 08:00-19:59 New York time | night |
| F5 | A post, not a reply | a stand-alone post (or mention post) | a reply |

"Name versus hint" from the brief is replaced by F5: the file can't show a hint (an image, a dog emoji) reliably.
F3 decides at T + 20 s, so all three buy delays (30 s, 60 s, 5 min) can act on it. F3's fade: a short on the jump
side at the same delays and sales (net = (p(buy)(1 - c) - p(sell)(1 + c)) / p(buy)); the owner can't short on
spot, so this only says whether the jump reverses.

## The bar

- **Variants, k = 126:** the follower on 3 sets (pooled, DOGE, BTC) x 9 cells = 27; the filters, 5 x 2 sides x 9
  cells = 90, plus F3's fade, 9. **Bar: P < 0.05 / 126 = 0.0004.**
- **The follower makes money** (a cell, on all years) only if P(mean <= 0) < 0.0004, P(lift over null A) < 0.0004,
  the mean without the top 1% > 0, and 30+ events.
- **The split:** discovery = posts before 2022-01-01 (89 coin events); holdout = 2022-01-01 to 2025-05-08 (32).
  The brief's "latest year or two" would hold ~15 coin events (his coin posts cluster in 2021), so the holdout is the
  last 3.4 years, fixed here from counts alone.
- **A filter holds** only if: on discovery, a side and cell has P(lift over null A) < 0.05 / 99, kept mean net > 0,
  mean without the top 1% > 0, and 20+ kept events (a qualifier); then, scored once on the holdout, P(lift) <
  0.05 / m (m = the number of qualifiers) and a holdout mean net > 0. If nothing qualifies, every filter's holdout
  is reported, descriptive only.
- ETH, SHIB and GOVDOGE are shown per coin, descriptive only (too few events to test).

## What the answer compares against

The bot's memecoin rule: about -5% a trade in today's market (ideas.md). A paper test is sketched only if
something holds; building one is the owner's call.

## Blinding and rules

No memecoin data, no BOOST-rule result, nothing from the bot's journal is read (the pump.fun part is skipped). No
account, login, key or payment; public files only, a request a second or slower. Downloads in the scratch folder,
read with `python -I`, deleted when done. The repo gets post ids, times, coin tags and returns; no post text.
