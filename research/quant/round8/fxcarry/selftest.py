"""Engine checks on made-up data (no real rate or price is read)."""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

CURS = C.G10
fails = []


def check(name, ok):
    print(('ok   ' if ok else 'FAIL ') + name)
    if not ok:
        fails.append(name)


def panel(spot, rate, rf, vix=None):
    idx = pd.period_range('1998-11', periods=len(spot), freq='M')
    sp = pd.DataFrame(spot, index=idx, columns=CURS)
    rt = pd.DataFrame(rate, index=idx, columns=CURS)
    r = pd.Series(rf, index=idx)
    v = pd.Series(vix if vix is not None else 15.0, index=idx)
    return C.Panel(CURS, sp, rt, r, v)


def main():
    T = 40
    # 1. constant spot, fixed rates: carry ranks and returns are exact
    rates = np.array([3.0, 1.0, 0.0, 4.0, -0.5, 2.0, 5.0, 6.0, 1.5, 2.5])     # USD EUR JPY GBP CHF CAD AUD NZD SEK NOK
    p = panel(np.ones((T, 10)), np.tile(rates, (T, 1)), np.full(T, 2.0))
    m = p.months[5]
    w = C.weights(p, 'V2', m)
    check('V2 longs NZD AUD GBP', set(w[w > 0].index) == {'NZD', 'AUD', 'GBP'})
    check('V2 shorts CHF JPY EUR', set(w[w < 0].index) == {'CHF', 'JPY', 'EUR'})
    w1 = C.weights(p, 'V1', m)
    check('V1 holds NZD AUD GBP 1/3 each', abs(w1[['NZD', 'AUD', 'GBP']].sum() - 1) < 1e-12)
    months = p.months[3:15]
    r = C.run(p, 'V2', months)
    rx = lambda c: (1 + rates[CURS.index(c)] / 1200) / (1 + 3.0 / 1200) - 1  # noqa: E731
    exp_gross = 2.0 / 1200 + (rx('NZD') + rx('AUD') + rx('GBP') - rx('CHF') - rx('JPY') - rx('EUR')) / 3
    check('V2 gross exact', np.allclose(r['gross'].iloc[1:], exp_gross))
    entry = (5 * 0.0001 + 0.00025) / 3 + 0.01 / 12     # 6 legs of 1/3 (NZD 0.025%, others 0.01%) + financing
    check('V2 entry cost', abs(r['cost'].iloc[0] - entry) < 1e-9)
    check('V2 trades: 6 then 0', r['trades'].iloc[0] == 6 and r['trades'].iloc[1:].sum() == 0)
    r1 = C.run(p, 'V1', months)
    exp1 = (rates[CURS.index('NZD')] + rates[CURS.index('AUD')] + rates[CURS.index('GBP')]) / 3 / 1200
    check('V1 gross = average deposit rate', np.allclose(r1['gross'], exp1))
    check('V1 expense 0.40%/12 a month after entry', np.allclose(r1['cost'].iloc[2:], 0.004 / 12, atol=1e-6))
    check('V1 entry cost = 0.05% + expense', abs(r1['cost'].iloc[0] - (0.0005 + 0.004 / 12)) < 1e-9)
    # 2. signal timing: the carry signal uses month m-2 only
    rt = np.tile(rates, (T, 1))
    rt2 = rt.copy()
    rt2[list(p.spot.index).index(m - 1), :] = rates[::-1]     # scramble month m-1's rates
    p2 = panel(np.ones((T, 10)), rt2, np.full(T, 2.0))
    check('signal ignores month m-1', C.weights(p2, 'V2', m).equals(w))
    # 3. the cut drops everything after it
    pc = C.Panel(CURS, p.spot, p.rate, p.rf, p.vix, cut=p.months[10])
    check('cut', pc.months[-1] == p.months[10] and pc.rate.index[-1] == p.months[9])
    # 4. V4 off when VIX is high: T-bills only, positions closed
    vix = np.full(T, 15.0)
    vix[list(p.spot.index).index(m - 1)] = 40.0
    p4 = panel(np.ones((T, 10)), np.tile(rates, (T, 1)), np.full(T, 2.0), vix)
    w4 = C.weights(p4, 'V4', m, {'T': 25})
    check('V4 off when VIX > T', (w4 == 0).all())
    # 5. momentum: the 12 previous months' excess returns
    rng = np.random.default_rng(1)
    sp = np.exp(np.cumsum(rng.normal(0, 0.02, (T, 10)), axis=0))
    sp[:, 0] = 1.0
    p5 = panel(sp, np.tile(rates, (T, 1)), np.full(T, 2.0))
    m5 = p5.months[14]
    sig = p5.mom_signal(m5)
    manual = (1 + p5.rx.loc[[m5 - j for j in range(1, 13)]]).prod() - 1
    check('momentum signal', np.allclose(sig, manual))
    check('momentum needs 12 months', p5.mom_signal(p5.months[5]) is None)
    # 6. false alarms: random walks with no carry or momentum: P_rand and P_boot near uniform
    hits_r, hits_b, n = 0, 0, 200
    for s in range(n):
        rng = np.random.default_rng(100 + s)
        TT = 150
        rr = np.tile(rng.normal(2, 2, 10), (TT, 1)) + rng.normal(0, 0.1, (TT, 10))
        rr[:, 0] = 2.0
        # uncovered interest parity holds on average: high-rate currencies fall by their rate gap (no premium)
        drift = np.log((1 + rr[:, :1] / 1200) / (1 + rr / 1200))
        sp = np.exp(np.cumsum(drift + rng.normal(0, 0.025, (TT, 10)) * (np.arange(10) > 0), axis=0))
        pp = panel(sp, rr, np.full(TT, 2.0))
        months = pp.months[2:]
        res = C.run(pp, 'V2', months)
        null = C.random_null(pp, 'V2', months, res['cost'].to_numpy(), rng, nrand=300)
        obs = C.mean_log(res['net'])
        pr = (1 + np.sum(null >= obs)) / 301
        hits_r += pr < 0.05
        # bootstrap on the overlay before costs, whose true mean is about zero here
        d = np.log1p(res['gross'].to_numpy()) - np.log1p(C.tbill(pp, months).to_numpy())
        pb, _ = C.boot_p(d, rng, nboot=300)
        hits_b += pb < 0.05
    print(f'  false alarms at 5%: random-pick null {hits_r}/{n}, bootstrap {hits_b}/{n}')
    check('random-pick null false alarms <= 9%', hits_r / n <= 0.09)
    check('bootstrap false alarms <= 10%', hits_b / n <= 0.10)
    print('FAILURES:', fails if fails else 'none')
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
