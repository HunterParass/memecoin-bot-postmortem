# New "hot theme" ETFs against SPY: results (Dec 1, 2026)

## The answer

(filled after scoring)

## How it was done

- **The plan came first.** PLAN.md (question, data, the name rule, costs, the 4 tests, the nulls, the time split and
  the bar) was committed with the ETF list (commit 08c0849) before any price was downloaded. Amendments are logged
  in PLAN.md with their time and whether they came before any of their data was read.
- **Which funds.** Every ETF listed in the US on Nov 30, 2026 (Nasdaq Trader's symbol directory, 5,830 ETFs), plus
  ETF tickers from older listings (Jan 2015 all US listings, Aug 2018 and Oct 2024 - Nov 2026 Nasdaq listings, from
  the public datasets/nasdaq-listings history) to find closed funds. A fixed name rule (classify.py) kept US-equity
  ETFs and split them as Ben-David, Franzoni, Kim and Moussawi (2023) do: **specialized** = one sector (tech,
  energy, banks...) or several industries tied by a theme (AI, robotics, clean energy, cannabis, blockchain, cyber,
  space, gaming...); **broad** = broad indexes and smart beta (size, value, growth, dividend, factor, broad ESG).
  Dropped: bonds, commodities, crypto coin funds, leveraged/inverse, option and buffer funds, foreign/global funds.
  Actively managed funds were kept (the paper drops them; names rarely say so), so ARK's funds are in.
- **Launch** = the fund's first trading day in Nasdaq's price data (from 2007); launches 2008 - Nov 2025.
- **Prices.** Nasdaq's daily closes (split-adjusted); dividends from stockanalysis.com's adjusted monthly closes
  (Jan 2017 on; before 2017 no fund gets dividends, SPY included, which slightly flatters low-yield funds); Yahoo for
  closed funds. ETF prices are already after the fund's fee. Trading costs: 0.25% a side for the new fund, 0.02% for
  SPY. A closed fund pays out its last price; the money then earns T-bills.
- **The 4 tests (k = 4, bar P < 0.05/4 = 0.0125).** T1 all specialized launches held 12 months; T2 held 36 months;
  T3 the "hottest themes" (the 12 months before launch, ETFs of the same theme beat SPY by at least X, X = the top
  third of fit-period launches, frozen before scoring); T4 the tradable rule: each month short every specialized ETF
  in its first 36 months after launch (equal weights), long SPY, 3% a year borrow cost. T1-T3 pass only if the gap vs
  SPY is positive with P < 0.0125 per launch (block bootstrap over launch months) AND month by month (calendar-time
  portfolio, block bootstrap) AND they lost more than random broad ETFs launched in the same months (uncentred
  position < 0.0125). T4 passes only if its monthly return is above 0 with P < 0.0125 and beats the same short
  built from broad launches.
- **Time split.** Fit launches 2008-2019 (only X was set there); scored launches Jan 2020 - Nov 2025 (after the
  paper's sample), scored once.
