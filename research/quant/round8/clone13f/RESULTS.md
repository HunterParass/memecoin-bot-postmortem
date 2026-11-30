## The answer

(to be written from results.json)

---

## How it was done

- **The idea.** Big managers must publish their US stock holdings 45 days after each quarter (Form 13F). Studies say
  copying the top holdings, or each manager's "best ideas", beat the market even after the delay. This test copies
  them the way a person could: buy on the day the filings are public, hold until the next ones, pay costs.
- **Who is copied.** Not today's famous names (that would pick managers for their recent wins). The list comes from
  Wikipedia's "Value investing" article as it stood on **Dec 26, 2015** ("Well-known value investors"): every investor
  or firm it names that files its own 13F (19 filers), keeping the concentrated ones (top 10 positions at least half of
  the 13F) in their filing for Sep 30, 2015. **12 managers:** Berkshire Hathaway (Buffett), Ruane Cunniff (Sequoia),
  Kahn Brothers, Baupost (Klarman), the Gates Foundation Trust (Larson), International Value Advisers (de Vaulx),
  Tweedy Browne, Southeastern (Hawkins), T2 Partners (Tilson), Dalal Street (Pabrai), Himalaya (Li Lu, from 2017) and
  Aquamarine (Spier). A manager drops out when it stops filing (T2 in 2016, IVA in 2021, Aquamarine in 2022).
- **The five tests (fixed before any price was looked at):**
  1. **BRK10:** Berkshire's 10 largest holdings, bought at the first close at least 30 minutes after its filing.
  2. **TOP5:** each manager's 5 largest holdings, pooled (about 39 stocks).
  3. **BEST:** each manager's single "best idea": the holding most above its weight in the S&P 500 (about 8 stocks).
  4. **CONSENSUS:** the 10 stocks held by the most of these managers.
  5. **GURU:** the Global X Guru Index ETF, a real fund that copies hedge funds' 13F top holdings (since June 2012).
  Tests 2-4 are rebuilt 4 times a year, at the close of the first trading day after the 13F deadline. All baskets are
  equal weight.
- **Costs:** 0.05% fee a side plus 0.05% slippage for S&P 500 stocks (0.20% for others), on every trade.
- **The bar (k = 5 tests, so P < 0.01 each):** beat SPY on yearly return AND on Sharpe (block bootstrap over months),
  AND beat 2,000 random portfolios of the same number of S&P 500 stocks bought on the same days.
- **Scored once:** Jan 2016 - Nov 27, 2026 (tests 1-4); Jul 2012 - Nov 2026 (GURU). Feb 2014 - Dec 2015 is shown only:
  nothing was tuned on it, because every choice was fixed in advance.
