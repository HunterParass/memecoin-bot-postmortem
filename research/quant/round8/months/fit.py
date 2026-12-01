"""F1, the "best 6 months" rule (PLAN section 1): picked on early years only. The data are cut at the fit window's end
BEFORE anything is computed. Writes fit_results.json. Run: python -I fit.py"""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I leaves the script folder off the path
import common as c  # noqa: E402

CRYPTO_FIT = ("2010-08", "2021-11")  # Coin Metrics BTC, month returns Aug 2010 .. Nov 2021
STOCK_FIT = ("1926-07", "2002-10")  # Ken French market, Jul 1926 .. Oct 2002


def best6(r):
    tab = c.calendar_table(r)
    ranked = sorted(tab, key=lambda mo: tab[mo]["mean_log"], reverse=True)
    return sorted(ranked[:6]), ranked, tab


def main():
    btc = c.load_cm("btc")
    btc = btc[btc.index <= pd.Timestamp("2021-11-30")]  # the cut, before any return is computed
    r = c.month_end_returns(btc)
    r = r[(r.index >= pd.Period(CRYPTO_FIT[0])) & (r.index <= pd.Period(CRYPTO_FIT[1]))]
    cm6, cm_rank, cm_tab = best6(r)

    fm = c.load_french_monthly()
    fm = fm[fm.index <= pd.Period(STOCK_FIT[1])]  # the cut
    kf6, kf_rank, kf_tab = best6(fm["mkt"])

    out = {"crypto": {"source": "Coin Metrics BTC PriceUSD month-ends", "window": CRYPTO_FIT,
                      "months_used": int(len(r)), "best6": cm6, "ranking": cm_rank, "table": cm_tab},
           "stocks": {"source": "Ken French Mkt-RF + RF", "window": STOCK_FIT, "months_used": int(len(fm)),
                      "best6": kf6, "ranking": kf_rank, "table": kf_tab}}
    c.dump(out, "fit_results.json")
    names = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
    for k in ("crypto", "stocks"):
        print(k, "best 6:", [names[m - 1] for m in out[k]["best6"]], "from", out[k]["months_used"], "months")


if __name__ == "__main__":
    main()
