"""The scored years, run once (Jan 2017 - Nov 2026; PLAN.md sections 6-8) for the 5 frozen choices in frozen.json,
plus the planned context lines. Each portfolio runs continuously from Jan 2005; months are split afterwards.

Writes results.json."""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import core  # noqa: E402

ERAS = [(2005, 2010), (2011, 2016), (2017, 2021), (2022, 2026)]


def split(me_dates, a, b):
    y = me_dates.year
    return (y >= a) & (y <= b)


def yahoo_spy_total(P, t_from, t_to):
    """SPY's total return (Yahoo adjusted close) over two dates, for context; None if the file is missing."""
    p = common.S + 'yahoo/SPY.json'
    if not os.path.exists(p):
        return None
    r = json.load(open(p))['chart']['result'][0]
    idx = pd.to_datetime(r['timestamp'], unit='s', utc=True).tz_convert('America/New_York').normalize()
    idx = idx.tz_localize(None)
    adj = pd.Series(r['indicators']['adjclose'][0]['adjclose'], index=idx).dropna()
    adj = adj[~adj.index.duplicated(keep='last')]
    a, b = adj.asof(P['dates'][t_from]), adj.asof(P['dates'][t_to])
    return float(b / a - 1)


def block(P, r, s, rf, V, me, mask, idx):
    d = P['dates'][me]
    t_a = me[np.where(mask)[0][0] - 1] if np.where(mask)[0][0] > 0 else None
    t_b = me[np.where(mask)[0][-1]]
    Vd = V[t_a:t_b + 1] if t_a is not None else V[:t_b + 1]
    out = core.summary(r[mask], s[mask], rf[mask], Vd, idx)
    out['from'] = str(d[mask][0].date())[:7]
    out['to'] = str(d[mask][-1].date())[:7]
    return out


def main():
    frozen = json.load(open(common.HERE + 'frozen.json'))
    P = core.prepare(core.load_panel())
    res = {'span': [str(P['dates'][0].date()), str(P['dates'][-1].date())], 'variants': {}, 'context': {}}
    idx_s = idx_f = None
    for v, ch in frozen['chosen'].items():
        n, kind = ch['n'], ch['schedule']
        tr, repl = core.strategy_trades(P, v, n, kind)
        t0 = tr[0][0]
        s = core.spy_monthly(P, t0)
        rf = core.rf_monthly(P, t0)
        V, st = core.run(P, tr)
        Vg, _ = core.run(P, tr, cost_mult=0.0)
        V2, _ = core.run(P, tr, cost_mult=2.0)
        r, me = core.monthly(V, P, t0)
        rg, _ = core.monthly(Vg, P, t0)
        r2, _ = core.monthly(V2, P, t0)
        md = P['dates'][me]
        sc = split(md, 2017, 2026)
        fi = split(md, 2005, 2016)
        if idx_s is None:
            idx_s, idx_f = core.block_index(int(sc.sum())), core.block_index(int(fi.sum()))
        out = {'variant': core.VARIANTS[v], 'n': n, 'schedule': kind}
        out['scored'] = block(P, r[0], s, rf, V[0], me, sc, idx_s)
        out['fitting_check'] = block(P, r[0], s, rf, V[0], me, fi, idx_f)
        out['scored_gross'] = block(P, rg[0], s, rf, Vg[0], me, sc, idx_s)
        out['scored_cost_x2'] = block(P, r2[0], s, rf, V2[0], me, sc, idx_s)
        # Random null (1,000 paths), continuous from 2005, scored months.
        rt = core.random_trades(P, tr, repl, paths=frozen['random_paths'])
        Vr, str_ = core.run(P, rt)
        rr, _ = core.monthly(Vr, P, t0)
        g = np.log1p(rr[:, sc]).mean(1)
        sh = core.sharpe(rr[:, sc], rf[sc])
        g0 = np.log1p(r[0][sc]).mean()
        out['random'] = {'share_growth': float((g >= g0).mean()),
                         'share_sharpe': float((sh >= out['scored']['sharpe']).mean()),
                         'median_cagr': float(np.median(np.prod(1 + rr[:, sc], 1) ** (12 / sc.sum()) - 1)),
                         'p95_cagr': float(np.percentile(np.prod(1 + rr[:, sc], 1) ** (12 / sc.sum()) - 1, 95)),
                         'median_end_2000': float(np.median(2000 * np.prod(1 + rr[:, sc], 1))),
                         'median_sharpe': float(np.median(sh)),
                         'median_growth_gap_year': float(np.median(g - np.log1p(s[sc]).mean()) * 12)}
        fr_g = np.log1p(rr[:, fi]).mean(1)
        out['random_fitting'] = {'share_growth': float((fr_g >= np.log1p(r[0][fi]).mean()).mean())}
        sco = out['scored']
        out['passes'] = bool(sco['growth_gap_month'] > 0 and sco['p_growth'] < 0.01 and sco['sharpe_gap'] > 0
                             and sco['p_sharpe'] < 0.01 and out['random']['share_growth'] < 0.01
                             and out['random']['share_sharpe'] < 0.01)
        # Eras: the gap to SPY a year (log growth), before and after costs.
        er = []
        for a, b in ERAS:
            m = split(md, a, b)
            er.append({'era': f'{a}-{b}', 'months': int(m.sum()),
                       'gap_year_net': float((np.log1p(r[0][m]) - np.log1p(s[m])).mean() * 12),
                       'gap_year_gross': float((np.log1p(rg[0][m]) - np.log1p(s[m])).mean() * 12),
                       'cagr': float(np.prod(1 + r[0][m]) ** (12 / m.sum()) - 1),
                       'cagr_spy': float(np.prod(1 + s[m]) ** (12 / m.sum()) - 1),
                       'random_median_gap_year': float(np.median((np.log1p(rr[:, m]).mean(1)
                                                                  - np.log1p(s[m]).mean()) * 12))})
        out['eras'] = er
        # Turnover and costs on the scored years.
        tdates = P['dates'][[t for t, _ in tr]]
        ks = np.where(tdates.year >= 2017)[0]
        yrs = sc.sum() / 12
        out['turnover'] = {'trades_a_year': float(len(ks) / yrs), 'replaced_mean': float(np.mean(np.array(repl)[ks])),
                           'one_way_turnover_year': float(np.sum(np.array(st['turnover'])[ks]) / yrs),
                           'cost_year': float(np.sum(np.array(st['cost'])[ks]) / yrs),
                           'random_cost_year': float(np.sum(np.array(str_['cost'])[ks]) / yrs)}
        # A $2,000 account: the last trade's picks, their prices (Nasdaq's split-adjusted closes equal the actual
        # share prices at the end of the data) and the slot size on $2,000 grown by the strategy.
        t_last, cols = tr[-1]
        acct = 2000 * float(V[0, t_last] / V[0, me[np.where(sc)[0][0] - 1]])
        slot = acct / n
        prices = P['px'][t_last, cols]
        out['last_picks'] = {'date': str(P['dates'][t_last].date()), 'tickers': [str(P['ticks'][j]) for j in cols],
                             'prices': [round(float(x), 2) for x in prices], 'slot_usd': round(slot, 2),
                             'above_slot': int((prices > slot).sum()), 'slot_on_2000': round(2000 / n, 2),
                             'above_2000_slot': int((prices > 2000 / n).sum())}
        if v == 'V3':  # dividend sensitivity: +1.5% a year (0.125% a month) to the low-volatility portfolio
            r_div = r[0] + 0.015 / 12
            out['dividend_sensitivity'] = core.compare(r_div[sc], s[sc], rf[sc], idx_s)
        res['variants'][v] = out
        print(v, json.dumps({k: out[k] for k in ('n', 'schedule', 'passes')}), round(sco['growth_gap_year'], 4),
              round(sco['p_growth'], 4), round(sco['sharpe'], 3), round(sco['sharpe_spy'], 3), flush=True)

    # Context (no verdict): equal weight of all eligible members, monthly; reversal traded at the signal close.
    sig = core.schedule(P, 'monthly')
    tr = [(i + 1, np.where(P['elig'][i] & P['real'][i + 1])[0]) for i in sig]
    t0 = tr[0][0]
    s = core.spy_monthly(P, t0)
    rf = core.rf_monthly(P, t0)
    V, _ = core.run(P, tr)
    r, me = core.monthly(V, P, t0)
    md = P['dates'][me]
    sc = split(md, 2017, 2026)
    fi = split(md, 2005, 2016)
    res['context']['equal_weight_all'] = {'scored': block(P, r[0], s, rf, V[0], me, sc, idx_s),
                                          'fitting': block(P, r[0], s, rf, V[0], me, fi, idx_f),
                                          'stocks_mean': float(np.mean([len(c) for _, c in tr]))}
    ch = frozen['chosen']['V4']
    tr0, _ = core.strategy_trades(P, 'V4', ch['n'], ch['schedule'], lag=0)
    tr1, _ = core.strategy_trades(P, 'V4', ch['n'], ch['schedule'], lag=1)
    for name, trx in (('reversal_signal_close_gross', tr0), ('reversal_next_close_gross', tr1)):
        t0x = trx[0][0]
        Vx, _ = core.run(P, trx, cost_mult=0.0)
        rx, mex = core.monthly(Vx, P, t0x)
        sx = core.spy_monthly(P, t0x)
        mdx = P['dates'][mex]
        res['context'][name] = {}
        for a, b in ERAS + [(2005, 2016), (2017, 2026)]:
            m = split(mdx, a, b)
            res['context'][name][f'{a}-{b}'] = float((np.log1p(rx[0][m]) - np.log1p(sx[m])).mean() * 12)
    # SPY price vs total return over the scored years (the dividend gap), and BTC/SOL from the PEAD study.
    me_all = core.month_ends(P, t0)
    t_a = me_all[split(P['dates'][me_all], 2016, 2016)][-1]
    t_b = len(P['dates']) - 1
    spy_tot = yahoo_spy_total(P, t_a, t_b)
    spy_px = float(P['spy'][t_b] / P['spy'][t_a] - 1)
    yrs = (P['dates'][t_b] - P['dates'][t_a]).days / 365.25
    res['context']['spy'] = {'from': str(P['dates'][t_a].date()), 'to': str(P['dates'][t_b].date()),
                             'price_end_2000': 2000 * (1 + spy_px), 'price_cagr': (1 + spy_px) ** (1 / yrs) - 1}
    if spy_tot is not None:
        res['context']['spy'].update(total_end_2000=2000 * (1 + spy_tot), total_cagr=(1 + spy_tot) ** (1 / yrs) - 1)
    res['context']['pead_context'] = json.load(open(common.PEAD + 'context.json'))
    # Ties at the 52-week high on monthly signal days, scored years (data check).
    ties = [int((P['elig'][i] & (P['s52'][i] >= 1.0)).sum()) for i in sig if P['dates'][i].year >= 2017]
    res['context']['ties_at_52w_high_scored'] = {'median': float(np.median(ties)), 'max': int(np.max(ties)),
                                                 'share_over_10': float(np.mean(np.array(ties) > 10)),
                                                 'share_over_20': float(np.mean(np.array(ties) > 20))}
    res['context']['eligible_a_day_scored'] = float(np.mean([P['elig'][i].sum() for i in sig
                                                             if P['dates'][i].year >= 2017]))
    res['passed'] = [v for v, o in res['variants'].items() if o['passes']]
    json.dump(res, open(common.HERE + 'results.json', 'w'), indent=1,
              default=lambda x: float(x) if isinstance(x, (np.floating,)) else int(x))
    print('passed:', res['passed'])


if __name__ == '__main__':
    main()
