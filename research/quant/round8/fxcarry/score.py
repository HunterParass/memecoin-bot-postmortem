"""The scored run, once: decision months Jan 2017 - Nov 2026 (PLAN.md sections 7-10). Reads frozen.json; writes
results.json. `--smoke` runs every code path on made-up data instead and writes to the scratch folder only."""
import copy
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

RULES = ['V1', 'V2', 'V3', 'V4', 'V5']
ETF_SET = ['USD', 'EUR', 'JPY', 'GBP', 'CHF', 'CAD', 'AUD']
NAMED = ['2018-08', '2020-03', '2022-09', '2024-08']


# ------------------------------------------------------------------------------------------------ data

def real_data():
    p = C.build(C.G10, policy=True)
    pem = C.build(C.G10 + C.EM)
    pet = C.build(ETF_SET)
    me = p.me_dates
    etf = {}
    for t, c in C.ETF_CUR.items():
        px, div = C.etf_daily(t)
        etf[c] = C.monthly_total_return(px, div, me)
    spy_px, spy_div = C.etf_daily('SPY')
    comp = {'SPY': C.monthly_total_return(spy_px, spy_div, me),
            'BTC': C.monthly_total_return(C.load_btc_daily(), pd.Series(dtype=float, index=pd.DatetimeIndex([])), me)}
    return {'p': p, 'pem': pem, 'pet': pet, 'etf': etf, 'comp': comp}


def fake_panel(curs, rng, policy=False):
    idx = pd.period_range('1998-11', '2026-11', freq='M')
    n = len(idx)
    rates = np.clip(np.cumsum(rng.normal(0, 0.15, (n, len(curs))), axis=0) + rng.uniform(0, 6, len(curs)), -1, 15)
    sp = np.exp(np.cumsum(rng.normal(0, 0.025, (n, len(curs))), axis=0))
    sp[:, 0] = 1.0
    spot = pd.DataFrame(sp, index=idx, columns=curs)
    rate = pd.DataFrame(rates, index=idx, columns=curs)
    rf = pd.Series(np.clip(rates[:, 0] - 0.2, 0, None), index=idx)
    vix = pd.Series(np.abs(rng.normal(20, 8, n)), index=idx)
    pol = rate + rng.normal(0, 0.2, rate.shape) if policy else None
    p = C.Panel(curs, spot, rate, rf, vix, pol)
    p.me_dates = pd.Series([m.to_timestamp(how='end').normalize() for m in idx], index=idx)
    return p


def fake_data():
    rng = np.random.default_rng(7)
    p = fake_panel(C.G10, rng, policy=True)
    pem = fake_panel(C.G10 + C.EM, rng)
    pet = fake_panel(ETF_SET, rng)
    etf = {c: pd.Series(rng.normal(0, 0.02, len(pet.months)), index=pet.months) for c in ETF_SET[1:]}
    comp = {k: pd.Series(rng.normal(0.01, 0.05, len(p.months)), index=p.months) for k in ['SPY', 'BTC']}
    return {'p': p, 'pem': pem, 'pet': pet, 'etf': etf, 'comp': comp}


# ------------------------------------------------------------------------------------------------ pieces

def stats(p, res, months):
    rf = C.tbill(p, months).to_numpy()
    s = C.summarize(res['net'].to_numpy(), rf)
    s.update({'gross_cagr': C.cagr(res['gross'].to_numpy()), 'cost_pct_a_year': float(res['cost'].mean() * 1200),
              'trades_a_month': float(res['trades'].mean()),
              'share_months_with_a_trade': float((res['trades'] > 0).mean()),
              'turnover_a_month': float(res['turnover'].mean())})
    s['worst_5_months'] = [[str(k), round(float(v) * 100, 2)] for k, v in res['net'].sort_values().head(5).items()]
    s['named_months_pct'] = {m: round(float(res['net'].get(pd.Period(m, 'M'), np.nan)) * 100, 2) for m in NAMED}
    s['calendar_years_pct'] = years(res['net'])
    return s


def years(r):
    y = r.groupby(r.index.year).apply(lambda x: float(np.prod(1 + x) - 1))
    return {int(k): round(v * 100, 2) for k, v in y.items()}


def series_stats(r, rf):
    s = C.summarize(r.to_numpy(), rf.reindex(r.index).to_numpy())
    s['calendar_years_pct'] = years(r)
    s['worst_5_months'] = [[str(k), round(float(v) * 100, 2)] for k, v in r.sort_values().head(5).items()]
    return s


def relation(p, months, sigfun):
    by_rank = {k: [] for k in range(1, len(p.curs) + 1)}
    gaps = []
    for m in months:
        s = sigfun(m)
        if s is None:
            continue
        order = sorted(s.index, key=lambda c: (-s[c], c))
        rx = p.rx.loc[m]
        for k, c in enumerate(order, 1):
            by_rank[k].append(rx[c])
        gaps.append(np.mean([rx[c] for c in order[:3]]) - np.mean([rx[c] for c in order[-3:]]))
    g = np.array(gaps)
    return {'months': len(g), 'rx_by_rank_pct_a_year': {k: round(float(np.mean(v) * 1200), 2) for k, v in
                                                        by_rank.items()},
            'top3_minus_bottom3_pct_a_year': round(float(g.mean() * 1200), 2),
            't_stat': round(float(g.mean() / g.std(ddof=1) * np.sqrt(len(g))), 2)}


def holdings_summary(res):
    """How often each currency was held long / short (share of months)."""
    w = pd.DataFrame(list(res['w']), index=res.index)
    return {'long': {c: round(float((w[c] > 1e-9).mean()), 3) for c in w.columns},
            'short': {c: round(float((w[c] < -1e-9).mean()), 3) for c in w.columns}}


# ------------------------------------------------------------------------------------------------ main

def main(smoke=False):
    frozen = json.load(open(C.HERE + 'frozen.json'))
    T = frozen['V4']['T']
    D = fake_data() if smoke else real_data()
    nboot = 200 if smoke else C.NBOOT
    nrand = 200 if smoke else C.NRAND
    p = D['p']
    months = [m for m in p.months if C.SCORE_START <= m <= C.SCORE_END]
    assert len(months) == 119, len(months)
    rng = np.random.default_rng(C.SEED)
    tb = C.tbill(p, months)
    out = {'months': [str(months[0]), str(months[-1]), len(months)], 'frozen_T': T}

    ew = C.run(p, 'EW', months)
    out['EW'] = stats(p, ew, months)
    out['TBILL'] = series_stats(tb, tb)
    tests, res_all = {}, {}
    for rule in RULES:
        st = {'T': T} if rule == 'V4' else None
        res = C.run(p, rule, months, setting=st)
        res_all[rule] = res
        s = stats(p, res, months)
        lr = np.log1p(res['net'].to_numpy())
        d_tb = lr - np.log1p(tb.to_numpy())
        d_ew = lr - np.log1p(ew['net'].to_numpy())
        p_tb, u_tb = C.boot_p(d_tb, rng, nboot=nboot)
        p_ew, u_ew = C.boot_p(d_ew, rng, nboot=nboot)
        on = np.array([any(abs(v) > 1e-12 for v in w.values()) for w in res['w']])
        null = C.random_null(p, rule, months, res['cost'].to_numpy(), rng, nrand=nrand, on_mask=on)
        obs = float(lr.mean())
        p_r = float((1 + np.sum(null >= obs)) / (nrand + 1))
        passed = bool(p_tb < C.ALPHA and p_ew < C.ALPHA and p_r < C.ALPHA)
        s['test'] = {'gap_vs_tbill_pct_a_year': float(d_tb.mean() * 1200),
                     'gap_vs_ew_pct_a_year': float(d_ew.mean() * 1200),
                     'P_boot_vs_tbill': p_tb, 'uncentred_share_d_le_0_vs_tbill': u_tb,
                     'P_boot_vs_ew': p_ew, 'uncentred_share_d_le_0_vs_ew': u_ew,
                     'P_rand': p_r, 'random_null_median_cagr': float(np.exp(np.median(null) * 12) - 1),
                     'random_null_p95_cagr': float(np.exp(np.quantile(null, 0.95) * 12) - 1),
                     'months_on': int(on.sum()), 'verdict': 'pass' if passed else 'no evidence'}
        s['holdings'] = holdings_summary(res)
        s['overlay_only_cagr_if_cash_earns_nothing'] = (C.cagr((res['net'] - tb).to_numpy())
                                                        if rule != 'V1' else None)
        tests[rule] = s
    out['rules'] = tests

    # descriptive: the relation in the scored months
    out['relation_scored'] = {'carry': relation(p, months, lambda m: p.carry_signal(m)),
                              'momentum_12m': relation(p, months, lambda m: p.mom_signal(m, 12))}

    # sensitivities (shown, never tested)
    sens = {}

    def brief(res, pp=p, ms=months):
        s = C.summarize(res['net'].to_numpy(), C.tbill(pp, ms).to_numpy())
        return {k: s[k] for k in ['cagr', 'sharpe', 'max_dd', 'end_2000']} | {
            'cost_pct_a_year': float(res['cost'].mean() * 1200)}
    for rule in ['V1', 'V2', 'V4', 'V5']:
        st = {'T': T} if rule == 'V4' else None
        sens[f'S1_{rule}_signal_m_minus_1'] = brief(C.run(p, rule, months, setting=st, lag=1))
        sens[f'S2_{rule}_signal_policy_rate'] = brief(C.run(p, rule, months, setting=st, source='policy'))
    for rule in RULES:
        st = {'T': T} if rule == 'V4' else None
        for k in (0.0, 2.0):
            sens[f'S3_{rule}_costs_x{k:g}'] = brief(C.run(p, rule, months, setting=st, cost_mult=k))
    pem = D['pem']
    mem = [m for m in pem.months if C.SCORE_START <= m <= C.SCORE_END]
    for rule in ['V1', 'V2', 'V3']:
        sens[f'S4_{rule}_with_emerging'] = brief(C.run(pem, rule, mem, fin=C.FIN_EM), pem, mem)
        r = C.run(pem, rule, mem, fin=C.FIN_EM)
        sens[f'S4_{rule}_with_emerging']['holdings'] = holdings_summary(r)
    sens['S4_EW_with_emerging'] = brief(C.run(pem, 'EW', mem), pem, mem)
    for rule in ['V2', 'V3']:
        for n in (2, 4):
            sens[f'S6_{rule}_{n}_a_side'] = brief(C.run(p, rule, months, n=n))
    for t_ in (20, 25, 30):
        sens[f'S7_V4_T{t_}'] = brief(C.run(p, 'V4', months, setting={'T': t_}))
    out['sensitivities'] = sens

    # S5: ETF reality (6 ETF currencies + USD)
    pet = D['pet']
    met = [m for m in pet.months if C.SCORE_START <= m <= C.SCORE_END]
    act = copy.copy(pet)
    act.dep = pet.dep.copy()
    for c in ETF_SET[1:]:
        act.dep[c] = D['etf'][c].reindex(pet.dep.index)
    missing = int(act.dep.loc[met, ETF_SET[1:]].isna().sum().sum())
    s5 = {'missing_etf_months': missing}
    if missing == 0:
        s5['V1_computed'] = brief(C.run(pet, 'V1', met), pet, met)
        s5['V1_actual_etfs'] = brief(C.run(act, 'V1', met, expense=False), pet, met)
        s5['EW_computed'] = brief(C.run(pet, 'EW', met), pet, met)
        s5['EW_actual_etfs'] = brief(C.run(act, 'EW', met, expense=False), pet, met)
        per = {}
        for c in ETF_SET[1:]:
            comp_dep = pet.dep.loc[met, c]
            fx_only = pet.fx.loc[met, c]
            et = act.dep.loc[met, c]
            per[c] = {'etf_cagr': C.cagr(et.to_numpy()), 'computed_deposit_cagr': C.cagr(comp_dep.to_numpy()),
                      'fx_only_cagr': C.cagr(fx_only.to_numpy()),
                      'gap_etf_minus_computed_pct_a_year': (C.cagr(et.to_numpy()) - C.cagr(comp_dep.to_numpy())) * 100,
                      'avg_rate_pct': float(pet.rate.reindex([m - 1 for m in met])[c].mean()),
                      'monthly_corr': float(np.corrcoef(et, comp_dep)[0, 1])}
        s5['per_currency'] = per
    out['S5_etf_reality'] = s5

    # comparisons on the same month-ends
    comp = {}
    for k, r in D['comp'].items():
        r = r.reindex(months)
        comp[k] = series_stats(r.dropna(), tb) | {'months_available': int(r.notna().sum())}
    out['comparisons'] = comp
    out['monthly'] = {'months': [str(m) for m in months], 'tbill': tb.round(6).tolist(),
                      'EW': ew['net'].round(6).tolist()} | {r: res_all[r]['net'].round(6).tolist() for r in RULES}
    path = (C.S + '/smoke_results.json') if smoke else (C.HERE + 'results.json')
    with open(path, 'w') as f:
        json.dump(out, f, indent=1, default=str)
    print('wrote', path)
    if smoke:
        return
    for rule in RULES:
        s = tests[rule]
        t = s['test']
        print(f"{rule} cagr {s['cagr']*100:6.2f}% end ${s['end_2000']:,.0f} sharpe {s['sharpe']:.2f} "
              f"maxdd {s['max_dd']*100:5.1f}% | vs T-bills {t['gap_vs_tbill_pct_a_year']:+.2f}%/yr "
              f"P {t['P_boot_vs_tbill']:.4f} (unc {t['uncentred_share_d_le_0_vs_tbill']:.3f}) | vs EW "
              f"{t['gap_vs_ew_pct_a_year']:+.2f} P {t['P_boot_vs_ew']:.4f} | P_rand {t['P_rand']:.4f} "
              f"-> {t['verdict']}")
    for k in ['EW', 'TBILL']:
        s = out[k]
        print(f"{k} cagr {s['cagr']*100:6.2f}% end ${s['end_2000']:,.0f} maxdd {s['max_dd']*100:5.1f}%")


if __name__ == '__main__':
    main(smoke='--smoke' in sys.argv)
