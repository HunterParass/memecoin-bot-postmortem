"""Money on $2,000 over the scored years (PLAN.md section 8.3-8.4): the rules' portfolios, a 10-slot small account,
and the comparisons (T-bills, SPY, BTC, SOL, staked SOL at ~5% a year).

Usage: money.py  -> money.json. Reads the scored trades saved by analysis.py (scratch work/score_V*.npz), the panel,
the Treasury bill CSVs and Coinbase candles.
"""
import csv
import glob
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
import analysis  # noqa: E402
import common  # noqa: E402
import core  # noqa: E402

START = 20170103


def tbill_daily(P):
    """Daily T-bill return on each panel day (13-week coupon equivalent / 360 x calendar days since the last day)."""
    rate = {}
    for p in sorted(glob.glob(common.raw('treasury', '*.csv'))):
        for r in csv.DictReader(open(p)):
            m, d, y = (int(x) for x in r['Date'].split('/'))
            v = r.get('13 WEEKS COUPON EQUIVALENT') or ''
            if v.strip():
                rate[y * 10000 + m * 100 + d] = float(v) / 100
    out = np.zeros(P.nd)
    last = 0.0
    import datetime as dt
    days = [dt.date(c // 10000, c // 100 % 100, c % 100) for c in P.cal]
    for i, c in enumerate(P.cal):
        last = rate.get(int(c), last)
        if i:
            out[i] = last * (days[i] - days[i - 1]).days / 365
    return out


def worst_fall(v):
    v = np.asarray(v, dtype=float)
    return float(np.min(v / np.maximum.accumulate(v) - 1))


def small_account(P, t0, t1, j, tb, start_idx, end_idx, slots=10, cost_mult=1.0):
    """$2,000 in `slots` slots: each signal takes 1/slots of the account's value if a slot is free; idle cash in
    T-bills; costs as in the plan. Returns daily account values from start_idx to end_idx."""
    order = np.lexsort((np.arange(len(t0)), t0))
    t0, t1, j = t0[order], t1[order], j[order]
    cash, pos = 2000.0, []  # pos: (exit index, column, shares-value multiplier at entry)
    vals, taken, skipped = [], 0, 0
    k = 0
    while k < len(t0) and t0[k] < start_idx:
        k += 1
    for t in range(start_idx, end_idx + 1):
        if t > start_idx:
            cash *= 1 + tb[t]
        # exits at today's close
        keep = []
        for (ex, col, units, cexit) in pos:
            if ex == t:
                cash += units * P.C[t, col] * (1 - cexit(t))
            else:
                keep.append((ex, col, units, cexit))
        pos = keep
        total = cash + sum(u * P.C[t, c] for (_, c, u, _) in pos)
        while k < len(t0) and t0[k] == t:
            if len(pos) < slots:
                amt = min(cash, total / slots)
                col = j[k]
                dv = P.DV[t, col]
                c = float(core.side_cost(dv)) * cost_mult
                cin = c * (2 if abs(P.move(t, col)) > 0.04 else 1)

                def cexit(tt, col=col, c=c):
                    return c * (2 if abs(P.move(tt, col)) > 0.04 else 1)
                units = amt * (1 - cin) / P.C[t, col]
                cash -= amt
                pos.append((min(t1[k], end_idx), col, units, cexit))
                taken += 1
            else:
                skipped += 1
            k += 1
        vals.append(cash + sum(u * P.C[t, c] for (_, c, u, _) in pos))
    return np.array(vals), taken, skipped


def coin(pair, P, start_idx, end_idx):
    rows = {}
    for p in glob.glob(common.raw('coinbase', f'{pair}_*.json')):
        for r in json.load(open(p)):
            import datetime as dt
            d = dt.datetime.utcfromtimestamp(r[0]).date()
            rows[d.year * 10000 + d.month * 100 + d.day] = r[4]
    keys = sorted(rows)
    if not keys:
        return None
    first = [k for k in keys if k >= P.cal[start_idx]]
    a, b = rows[first[0]], rows[keys[-1]]
    return {'from': first[0], 'to': keys[-1], 'end_value': 2000 * b / a}


def main():
    P, spy_tr, _ = analysis.load()
    tb = tbill_daily(P)
    s = int(np.searchsorted(P.cal, START))
    e = P.nd - 1
    yrs = (e - s) / 252
    out = {'start': int(P.cal[s]), 'end': int(P.cal[e])}
    spy = 2000 * P.spy[s:e + 1] / P.spy[s]
    spyt = 2000 * spy_tr[s:e + 1] / spy_tr[s]
    tbv = 2000 * np.cumprod(1 + tb[s:e + 1])
    out['SPY_price_only'] = {'end': float(spy[-1]), 'a_year': float((spy[-1] / 2000) ** (1 / yrs) - 1),
                             'worst_fall': worst_fall(spy)}
    out['SPY_with_dividends'] = {'end': float(spyt[-1]), 'a_year': float((spyt[-1] / 2000) ** (1 / yrs) - 1),
                                 'worst_fall': worst_fall(spyt)}
    out['T_bills'] = {'end': float(tbv[-1]), 'a_year': float((tbv[-1] / 2000) ** (1 / yrs) - 1)}
    for pair in ('BTC-USD', 'SOL-USD'):
        out[pair] = coin(pair, P, s, e)
    if out.get('SOL-USD'):
        o = out['SOL-USD']
        import datetime as dt
        d0 = dt.date(o['from'] // 10000, o['from'] // 100 % 100, o['from'] % 100)
        d1 = dt.date(o['to'] // 10000, o['to'] // 100 % 100, o['to'] % 100)
        o['staked_5pct_end_value'] = o['end_value'] * 1.05 ** ((d1 - d0).days / 365.25)
    for name in analysis.VARIANTS:
        p = common.raw('work', f'score_{name}.npz')
        if not os.path.exists(p):
            continue
        z = np.load(p)
        g = np.cumprod(1 + z['m_port'])
        acct, taken, skipped = small_account(P, z['t0'], z['t1'], z['j'], tb, s, e)
        out[name] = {'all_signals_growth_a_year': float(g[-1] ** (12 / len(g)) - 1),
                     'all_signals_worst_month_fall': worst_fall(np.concatenate([[1], g])),
                     'small_account_end': float(acct[-1]),
                     'small_account_a_year': float((acct[-1] / 2000) ** (1 / yrs) - 1),
                     'small_account_worst_fall': worst_fall(acct), 'signals_taken': taken,
                     'signals_skipped_slots_full': skipped}
        print(name, out[name], flush=True)
    json.dump(out, open(common.HERE + 'money.json', 'w'), indent=1)
    print({k: v for k, v in out.items() if not k.startswith('V')})


if __name__ == '__main__':
    main()
