"""x-entry: the scan table on the LOOK universe (x-audit's finding, Nov 21): every daytime coin the bot's look bought
that passes the scanner's checks, eligible or not (xdata.look_universe). Eligible coins reuse their cached data;
the others are built (xdata which='lookx'). Writes cache/coin_table_lu.parquet and cache/scans_lu.parquet, with
`elig` marking the eligible part."""

from __future__ import annotations

import sys

import xdata
import xscan
import xsim


def look_coins(verbose=False):
    cdf = xdata.coins_all()
    u = xdata.look_universe(cdf)
    el = {c["mint"]: c for c in xdata.load()}
    extra = {c["mint"]: c for c in xdata.load(which="lookx", verbose=verbose)}
    coins, miss = [], 0
    for r in u.itertuples(index=False):
        c = el.get(r.mint) if r.elig else extra.get(r.mint)
        if c is None:
            miss += 1
            continue
        c = dict(c)
        c["elig"] = bool(r.elig)
        coins.append(xsim.prep(c))
    print(f"look universe {len(u)} coins (eligible {int(u['elig'].sum())}); built {len(coins)}, without data {miss}",
          file=sys.stderr)
    return coins


if __name__ == "__main__":
    coins = look_coins(verbose=True)
    ct = xscan.coin_table(coins)
    ct["elig"] = [c["elig"] for c in coins]
    ct.to_parquet(xdata.CACHE / "coin_table_lu.parquet")
    st = xscan.build(coins)
    st.to_parquet(xdata.CACHE / "scans_lu.parquet")
    print(len(ct), "coins,", len(st), "scan rows", file=sys.stderr)
