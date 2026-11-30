"""Step 7: returns, the random-portfolio null, the block bootstrap and the verdict (PLAN sections 3-5).

Reads baskets.csv.gz, frozen.json and scratch work/panel.npz; writes results.json.
Usage: score.py            everything (the scored windows are read once, here)
"""
import csv
import datetime as dt
import gzip
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build  # noqa: E402
import common  # noqa: E402

W = common.S + 'work/'
FEE, SLIP_MEM, SLIP_OTHER = 0.0005, 0.0005, 0.0020
K = 5
ALPHA = 0.05 / K
NBOOT, NRAND, SEED = 10000, 2000, 20261130

P = np.load(W + 'panel.npz')
V, ACT, MEMB, MEMT = P['V'], P['ACT'], P['memb'], P['memt']
META = json.load(open(W + 'meta.json'))
CAL = [dt.date.fromisoformat(d) for d in META['cal']]
T = len(CAL)
IX = {d: i for i, d in enumerate(CAL)}
COL = {s: j for j, s in enumerate(META['syms'])}
SPY = COL['SPY']
END_I = T - 1
MONTH_END = [i for i in range(T) if i == T - 1 or CAL[i + 1].month != CAL[i].month]
IRX = ACT[:, COL['^IRX']]


def cal_index(d, after=True):
    """Index of d in the calendar, or the next (after=True) / previous trading day in the data."""
    import bisect
    k = bisect.bisect_left(CAL, d)
    if k < T and CAL[k] == d:
        return k
    return k if after else k - 1


def rate(j, i):
    if j is None or j == SPY:
        return FEE + SLIP_MEM
    return FEE + (SLIP_MEM if MEMT[i, j] else SLIP_OTHER)


# ---------- baskets ----------
def load_baskets():
    out = {}
    with gzip.open(common.HERE + 'baskets.csv.gz', 'rt') as f:
        for r in csv.DictReader(f):
            out.setdefault(r['test'], {}).setdefault(r['formed'], []).append(r)
    return out


def priced(r, fi):
    """(column, reason): the Yahoo column of the first ticker (13f.info's, then the CUSIP's other 13f.info tickers,
    Amendment 6) that passes the price check (PLAN section 3), else None and the first ticker's failure."""
    ticks = [t for t in [r['ticker']] + r['alt_tickers'].split('|') if t]
    ticks += [common.RENAME[t] for t in ticks if t in common.RENAME]
    if not ticks:
        return None, 'no_ticker'
    qi = cal_index(build.prev_trading(dt.date.fromisoformat(r['period'])), after=False)
    ip = float(r['implied_price']) if r['implied_price'] else np.nan
    first = None
    for k, t in enumerate(ticks):
        j = COL.get(t)
        if j is None:
            why = 'no_yahoo'
        elif np.isnan(V[fi, j]):
            why = 'no_close_on_formation'
        elif np.isnan(ACT[qi, j]) or np.isnan(ip) or ip <= 0 or abs(ACT[qi, j] / ip - 1) > 0.20:
            why = 'price_check'
        else:
            return j, 'ok' if k == 0 else 'ok_alt_ticker'
        first = first or why
    return None, first


def formations(test_rows, weights='equal'):
    """[(fi, [(key, column or None, weight)])], plus mapping counts."""
    forms, counts, unm = [], {}, {}
    for formed, rows in sorted(test_rows.items()):
        fi = cal_index(dt.date.fromisoformat(formed))
        if fi > END_I:
            continue
        items = []
        tot = sum(float(r['filing_weight']) for r in rows)
        for r in rows:
            j, why = priced(r, fi)
            counts[why] = counts.get(why, 0) + 1
            if j is None:
                unm[r['name']] = unm.get(r['name'], 0) + 1
            w = 1 / len(rows) if weights == 'equal' else float(r['filing_weight']) / tot
            items.append((r['ticker'] if j is not None else 'SPY', j, w))
        forms.append((fi, items))
    return forms, counts, unm


# ---------- simulation ----------
def simulate(forms, end_i=END_I):
    """Daily value (NaN before the first formation) of a basket rebuilt on each formation day (PLAN section 3)."""
    val = np.full(T, np.nan)
    hold = {}  # key -> [column, units]
    cur = 1.0
    turn, costs, died = [], [], 0
    spy = V[:, SPY]
    for k, (fi, items) in enumerate(forms):
        nxt = forms[k + 1][0] if k + 1 < len(forms) else end_i
        if hold:
            cur = sum(u * (V[fi, j] if j is not None else spy[fi]) for j, u in hold.values())
        w_old = {key: u * (V[fi, j] if j is not None else spy[fi]) / cur for key, (j, u) in hold.items()}
        w_new, cols = {}, {}
        for key, j, w in items:
            w_new[key] = w_new.get(key, 0.0) + w
            cols[key] = j
        keys = set(w_old) | set(w_new)
        cost = sum(abs(w_new.get(x, 0) - w_old.get(x, 0)) * rate(cols.get(x, hold.get(x, [None])[0]), fi)
                   for x in keys)
        turn.append(0.5 * sum(abs(w_new.get(x, 0) - w_old.get(x, 0)) for x in keys) if hold else 1.0)
        costs.append(cost)
        cur *= 1 - cost
        hold = {}
        seg = np.zeros(nxt - fi + 1)
        for key, w in w_new.items():
            j = cols[key]
            if j is None:
                u = cur * w / spy[fi]
                seg += u * spy[fi:nxt + 1]
                hold.setdefault('SPY', [None, 0.0])[1] += u
                continue
            p = V[fi:nxt + 1, j]
            u = cur * w / p[0]
            bad = np.where(np.isnan(p))[0]
            if len(bad):  # stopped trading: sold at the last close, the money sits in SPY until the rebuild
                e = bad[0] - 1
                died += 1
                su = u * p[e] * (1 - rate(j, fi + e)) / spy[fi + e]
                path = np.concatenate([u * p[:e + 1], su * spy[fi + e + 1:nxt + 1]])
                hold.setdefault('SPY', [None, 0.0])[1] += su
            else:
                path = u * p
                hold[key] = [j, u]
            seg += path
        val[fi:nxt + 1] = seg
        if k + 1 < len(forms):
            val[nxt] = seg[-1]
    return val, {'turnover': turn, 'costs': costs, 'died': died}


def monthly(val, ws, we=END_I):
    pts = [ws] + [i for i in MONTH_END if ws < i <= we]
    v = val[pts]
    r = v[1:] / v[:-1] - 1
    rf = IRX[pts[:-1]] / 100 / 12
    return r, rf, pts


def cagr(r):
    return float(np.prod(1 + r) ** (12 / len(r)) - 1)


def sharpe(r, rf):
    x = r - rf
    return float(x.mean() / x.std(ddof=1) * np.sqrt(12))


def stats(val, ws, we=END_I):
    r, rf, pts = monthly(val, ws, we)
    v = val[ws:we + 1] / val[ws]
    dd = float(np.min(v / np.maximum.accumulate(v) - 1))
    years = {}
    for y in range(CAL[ws].year, CAL[we].year + 1):
        idx = [i for i in pts if CAL[i].year == y]
        prev = [i for i in pts if CAL[i].year < y]
        if idx:
            a = prev[-1] if prev else pts[0]
            years[y] = float(val[idx[-1]] / val[a] - 1)
    ydd = {}
    for y in (2020, 2022):
        idx = [i for i in range(ws, we + 1) if CAL[i].year == y]
        if idx:
            a = [i for i in range(ws, we + 1) if CAL[i].year < y]
            seg = val[(a[-1:] or idx[:1])[0]:idx[-1] + 1]
            ydd[y] = float(np.min(seg / np.maximum.accumulate(seg) - 1))
    return {'start': str(CAL[ws]), 'end': str(CAL[we]), 'months': len(r), 'cagr': cagr(r),
            'vol': float(r.std(ddof=1) * np.sqrt(12)), 'sharpe': sharpe(r, rf),
            'end_2000': 2000 * float(np.prod(1 + r)),
            'max_dd': dd, 'dd_2020': ydd.get(2020), 'dd_2022': ydd.get(2022), 'years': years}


def buy_hold(sym, ws):
    p = V[:, COL[sym]]
    val = np.full(T, np.nan)
    val[ws:] = p[ws:] / p[ws] * (1 - FEE - SLIP_MEM)
    val[ws] = 1.0
    return val


# ---------- tests ----------
def boot(r_a, r_b, rf, block=6, n=NBOOT, seed=SEED):
    """Paired circular block bootstrap, centred: P for CAGR and Sharpe differences (PLAN section 4)."""
    M = len(r_a)
    rng = np.random.default_rng(seed)
    nb = -(-M // block)
    starts = rng.integers(0, M, size=(n, nb))
    idx = ((starts[:, :, None] + np.arange(block)) % M).reshape(n, -1)[:, :M]
    a, b, f = r_a[idx], r_b[idx], rf[idx]
    ca = np.prod(1 + a, axis=1) ** (12 / M) - 1
    cb = np.prod(1 + b, axis=1) ** (12 / M) - 1
    xa, xb = a - f, b - f
    sa = xa.mean(1) / xa.std(1, ddof=1) * np.sqrt(12)
    sb = xb.mean(1) / xb.std(1, ddof=1) * np.sqrt(12)
    d_c = cagr(r_a) - cagr(r_b)
    d_s = sharpe(r_a, rf) - sharpe(r_b, rf)
    p_c = (1 + np.sum((ca - cb) - d_c >= d_c)) / (n + 1)
    p_s = (1 + np.sum((sa - sb) - d_s >= d_s)) / (n + 1)
    return {'d_cagr': d_c, 'p_cagr': float(p_c), 'd_sharpe': d_s, 'p_sharpe': float(p_s)}


def growth_matrix(fi, nxt, cols, pts):
    """Growth of each column from fi to each point in pts (dead stocks switch to SPY, member cost)."""
    spy = V[:, SPY]
    p = V[fi:nxt + 1][:, cols]
    g = p / p[0]
    bad = np.isnan(g)
    if bad.any():
        for c in np.where(bad.any(0))[0]:
            e = np.argmax(bad[:, c]) - 1
            g[e + 1:, c] = g[e, c] * (1 - FEE - SLIP_MEM) * spy[fi + e + 1:nxt + 1] / spy[fi + e]
    return g[[q - fi for q in pts]]


def random_null(fis, ns, ws, we=END_I, n_paths=NRAND, seed=SEED):
    """CAGR over [ws, we] of n_paths random equal-weight S&P 500 portfolios on the same days and sizes."""
    rng = np.random.default_rng(seed)
    comp_cols = np.array(sorted({COL[t] for _, t in META['company']}))
    vals = {}
    cur = np.ones(n_paths)
    prev = None  # (chosen cols [paths x n], end weights)
    v_ws = None
    for k, fi in enumerate(fis):
        nxt = fis[k + 1] if k + 1 < len(fis) else we
        if fi >= we:
            break
        elig = comp_cols[MEMB[fi, comp_cols] & ~np.isnan(V[fi, comp_cols])]
        n = min(ns[k], len(elig))
        pts = sorted({i for i in MONTH_END if fi < i <= nxt} | {nxt} | ({ws} if fi < ws <= nxt else set()))
        G = growth_matrix(fi, nxt, elig, pts)
        ch = np.array([rng.choice(len(elig), n, replace=False) for _ in range(n_paths)])
        cols = elig[ch]
        c_rate = FEE + SLIP_MEM
        if prev is None:
            cost = np.full(n_paths, c_rate)
        else:
            pc, pw = prev
            cost = np.empty(n_paths)
            for p_ in range(n_paths):
                old = dict(zip(pc[p_], pw[p_]))
                new = dict.fromkeys(cols[p_], 1 / n)
                cost[p_] = c_rate * sum(abs(new.get(x, 0) - old.get(x, 0)) for x in set(old) | set(new))
        if fi == ws:
            v_ws = cur.copy()
        cur = cur * (1 - cost)
        gm = G[:, ch].mean(axis=2) if G.ndim == 2 else None  # [pts x paths]
        for q, row in zip(pts, gm):
            vals[q] = cur * row
        end_g = G[-1][ch]
        prev = (cols, end_g / end_g.sum(1, keepdims=True))
        cur = cur * gm[-1]
    if v_ws is None:
        v_ws = vals[ws]
    return (vals[we] / v_ws) ** (12 / sum(1 for i in MONTH_END if ws < i <= we)) - 1


def main():
    fz = json.load(open(common.HERE + 'frozen.json'))
    B = load_baskets()
    ws16 = cal_index(dt.date(2015, 12, 31))
    ws_fit = None
    res = {'windows': {}, 'tests': {}, 'sens': {}, 'context': {}, 'counts': {}}
    spy16 = buy_hold('SPY', ws16)
    res['context']['SPY_2016'] = stats(spy16, ws16)
    out = {}
    for test in ('BRK10', 'TOP5', 'BEST', 'CONSENSUS'):
        forms, counts, unm = formations(B[test])
        val, info = simulate(forms)
        out[test] = (forms, val, info)
        s = stats(val, ws16)
        r, rf, _ = monthly(val, ws16)
        rs, _, _ = monthly(spy16, ws16)
        bt = boot(r, rs, rf)
        fis = [fi for fi, _ in forms]
        ns = [len(items) for _, items in forms]
        rnd = random_null(fis, ns, ws16)
        p_rand = float((1 + np.sum(rnd >= s['cagr'])) / (NRAND + 1))
        passed = bt['d_cagr'] > 0 and bt['p_cagr'] < ALPHA and bt['d_sharpe'] > 0 and bt['p_sharpe'] < ALPHA \
            and p_rand < ALPHA
        ws_fit = forms[0][0]
        res['tests'][test] = dict(s, **bt, p_rand=p_rand, rand_cagr_median=float(np.median(rnd)),
                                  rand_cagr_p5=float(np.percentile(rnd, 5)),
                                  rand_cagr_p95=float(np.percentile(rnd, 95)),
                                  rand_cagr_p99=float(np.percentile(rnd, 99)), passed=bool(passed),
                                  stocks_median=int(np.median(ns)), formations=len(forms),
                                  turnover_mean=float(np.mean(info['turnover'][1:])),
                                  cost_per_year=float(np.sum(info['costs'][1:]) / ((END_I - forms[1][0]) / 252)),
                                  died=info['died'])
        res['counts'][test] = {'mapping': counts, 'unmapped_top': sorted(unm.items(), key=lambda x: -x[1])[:15]}
        # fit years, shown only
        res['sens'].setdefault('fit_years', {})[test] = stats(val, ws_fit, ws16)
        # sensitivities
        fw, _, _ = formations(B[test], weights='filing')
        vfw, _ = simulate(fw)
        res['sens'].setdefault('filing_weights', {})[test] = stats(vfw, ws16)
        for blk in (3, 12):
            res['sens'].setdefault(f'block_{blk}', {})[test] = boot(r, rs, rf, block=blk)
        ws21 = cal_index(dt.date(2021, 11, 30))
        s5 = stats(val, ws21)
        r5, rf5, _ = monthly(val, ws21)
        rs5, _, _ = monthly(buy_hold('SPY', ws21), ws21)
        res['sens'].setdefault('last5y', {})[test] = dict(s5, **boot(r5, rs5, rf5))
        print(test, {k: (round(v, 4) if isinstance(v, float) else v) for k, v in res['tests'][test].items()
                     if k != 'years'}, flush=True)
    res['context']['SPY_fit'] = stats(buy_hold('SPY', ws_fit), ws_fit, ws16)
    # no-delay sensitivity (TOP5 bought at the quarter-end close)
    fq, _, _ = formations(B['TOP5_QEND'])
    vq, _ = simulate(fq)
    res['sens']['top5_quarter_end'] = stats(vq, ws16)
    # test 5: GURU
    g0 = cal_index(dt.date(2012, 6, 29))
    vg = buy_hold('GURU', g0)
    sg = stats(vg, g0)
    spyg = buy_hold('SPY', g0)
    rg, rfg, _ = monthly(vg, g0)
    rsg, _, _ = monthly(spyg, g0)
    btg = boot(rg, rsg, rfg)
    fis = [g0] + [cal_index(build.fday(q)) for q in build.quarter_ends(dt.date(2012, 6, 30), dt.date(2026, 9, 30))]
    rnd = random_null(fis, [60] * len(fis), g0)
    p_rand = float((1 + np.sum(rnd >= sg['cagr'])) / (NRAND + 1))
    res['tests']['GURU'] = dict(sg, **btg, p_rand=p_rand, rand_cagr_median=float(np.median(rnd)),
                                rand_cagr_p95=float(np.percentile(rnd, 95)),
                                passed=bool(btg['d_cagr'] > 0 and btg['p_cagr'] < ALPHA and btg['d_sharpe'] > 0
                                            and btg['p_sharpe'] < ALPHA and p_rand < ALPHA))
    res['context']['SPY_GURU'] = stats(spyg, g0)
    for blk in (3, 12):
        res['sens'].setdefault(f'block_{blk}', {})['GURU'] = boot(rg, rsg, rfg, block=blk)
    ws21 = cal_index(dt.date(2021, 11, 30))
    r5, rf5, _ = monthly(vg, ws21)
    rs5, _, _ = monthly(buy_hold('SPY', ws21), ws21)
    res['sens']['last5y']['GURU'] = dict(stats(vg, ws21), **boot(r5, rs5, rf5))
    res['context']['SPY_last5y'] = stats(buy_hold('SPY', ws21), ws21)
    print('GURU', {k: (round(v, 4) if isinstance(v, float) else v) for k, v in res['tests']['GURU'].items()
                   if k != 'years'}, flush=True)
    # context (no verdict)
    for sym in ('RSP', 'BRK-B', 'BTC-USD'):
        res['context'][sym + '_2016'] = stats(buy_hold(sym, ws16), ws16)
    gv = cal_index(dt.date(2016, 11, 30))
    res['context']['GVIP'] = stats(buy_hold('GVIP', gv), gv)
    res['context']['SPY_GVIP'] = stats(buy_hold('SPY', gv), gv)
    so = cal_index(dt.date(2020, 4, 30))
    res['context']['SOL-USD'] = stats(buy_hold('SOL-USD', so), so)
    res['context']['SPY_SOL'] = stats(buy_hold('SPY', so), so)
    # practical: share prices at formation and per-quarter numbers
    prac = {}
    for test, (forms, val, info) in out.items():
        rows = []
        for fi, items in forms:
            n = len(items)
            pr = [ACT[fi, j] for _, j, _ in items if j is not None]
            rows.append((CAL[fi].isoformat(), n, sum(p > 2000 / n for p in pr), sum(p > 700 / n for p in pr),
                         round(float(np.median(pr)), 2) if pr else None))
        prac[test] = {'per_formation': rows, 'turnover': [round(x, 3) for x in info['turnover']],
                      'over_2000_slot_median': float(np.median([r[2] for r in rows])),
                      'over_700_slot_median': float(np.median([r[3] for r in rows]))}
    res['practical'] = prac
    res['exits_top5'] = fz['baskets']['exits_top5']
    res['k'] = K
    res['alpha'] = ALPHA
    json.dump(res, open(common.HERE + 'results.json', 'w'), indent=1, default=float)
    print('written results.json')


if __name__ == '__main__':
    main()
