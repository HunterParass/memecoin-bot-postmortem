"""Loaders, monthly panels, the five rules, the engine and the tests (PLAN.md). Raw files: R8FX_SCRATCH."""
import csv
import glob
import json
import os
import xml.etree.ElementTree as ET
import zipfile

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)) + '/'
S = os.environ.get('R8FX_SCRATCH',
                   '/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8fxcarry')
SEED = 20261201
NBOOT = 10_000
NRAND = 10_000
BLOCK = 6
ALPHA = 0.05 / 5

G10 = ['USD', 'EUR', 'JPY', 'GBP', 'CHF', 'CAD', 'AUD', 'NZD', 'SEK', 'NOK']
EM = ['MXN', 'ZAR', 'PLN', 'HUF', 'CZK']
ETF_CUR = {'FXA': 'AUD', 'FXB': 'GBP', 'FXC': 'CAD', 'FXE': 'EUR', 'FXF': 'CHF', 'FXY': 'JPY'}
OECD = {'USD': 'USA', 'EUR': 'EA20', 'JPY': 'JPN', 'GBP': 'GBR', 'CHF': 'CHE', 'CAD': 'CAN', 'AUD': 'AUS',
        'NZD': 'NZL', 'SEK': 'SWE', 'NOK': 'NOR', 'MXN': 'MEX', 'ZAR': 'ZAF', 'PLN': 'POL', 'HUF': 'HUN',
        'CZK': 'CZE'}
BIS = {'USD': 'US', 'EUR': 'XM', 'JPY': 'JP', 'GBP': 'GB', 'CHF': 'CH', 'CAD': 'CA', 'AUD': 'AU', 'NZD': 'NZ',
       'SEK': 'SE', 'NOK': 'NO', 'MXN': 'MX', 'ZAR': 'ZA', 'PLN': 'PL', 'HUF': 'HU', 'CZK': 'CZ'}

# Costs (PLAN.md section 6), as fractions
ETF_EXP = 0.0040          # a year, on the foreign-currency share
ETF_SIDE = 0.0005         # per side, currency ETF
TBILL_SIDE = 0.0001       # per side, the T-bill slot
FX_SIDE = {'EUR': 0.0001, 'JPY': 0.0001, 'GBP': 0.0001, 'CHF': 0.0001, 'CAD': 0.0001, 'AUD': 0.0001,
           'NZD': 0.00025, 'SEK': 0.0005, 'NOK': 0.0010, 'MXN': 0.0010, 'ZAR': 0.0010, 'PLN': 0.0010,
           'HUF': 0.0010, 'CZK': 0.0010}
FIN_G10 = 0.010           # a year, x max(long, short) foreign notional
FIN_EM = 0.015

FIT_END = pd.Period('2016-12', 'M')
SCORE_START = pd.Period('2017-01', 'M')
SCORE_END = pd.Period('2026-11', 'M')
FIRST_DM = pd.Period('1999-02', 'M')


# ------------------------------------------------------------------------------------------------ loaders

def load_ecb(curs):
    """Daily X per EUR for each currency (ECB reference rates)."""
    out = {}
    for c in curs:
        vals = {}
        with open(f'{S}/ecb/{c}.csv', newline='') as f:
            for r in csv.DictReader(f):
                if r['OBS_VALUE'] not in ('', 'NaN'):
                    vals[pd.Timestamp(r['TIME_PERIOD'])] = float(r['OBS_VALUE'])
        out[c] = pd.Series(vals).sort_index()
    return pd.DataFrame(out)


def usd_per_unit_daily(curs):
    """Daily US dollars per unit of each currency (EUR included, USD = 1), from the ECB euro rates."""
    e = load_ecb(['USD'] + [c for c in curs if c not in ('USD', 'EUR')])
    usd = e['USD'].dropna()
    out = {'USD': pd.Series(1.0, index=usd.index), 'EUR': usd}
    for c in curs:
        if c not in ('USD', 'EUR'):
            out[c] = usd / e[c].reindex(usd.index)
    return pd.DataFrame(out)[[c for c in curs]]


def month_end_spot(daily):
    """Month-end = the last ECB day of the month with a USD rate; a missing currency takes its latest rate within the
    previous 5 days. Returns (spot DataFrame indexed by Period M, the month-end dates, fills used)."""
    usd_days = daily.index[daily['USD'].notna()]
    me = pd.Series(usd_days, index=usd_days.to_period('M')).groupby(level=0).max()
    rows, fills = {}, []
    for m, day in me.items():
        row = {}
        for c in daily.columns:
            s = daily[c].loc[day - pd.Timedelta(days=5):day].dropna()
            if len(s) and s.index[-1] == day:
                row[c] = s.iloc[-1]
            elif len(s):
                row[c] = s.iloc[-1]
                fills.append((str(m), c, str(s.index[-1].date())))
            else:
                row[c] = np.nan
        rows[m] = row
    return pd.DataFrame(rows).T[daily.columns], me, fills


def load_oecd(measure):
    """Monthly OECD rates (% a year) by currency."""
    inv = {v: k for k, v in OECD.items() if k in G10 + EM}
    vals = {}
    with open(f'{S}/oecd/{measure}.csv', newline='') as f:
        for r in csv.DictReader(f):
            if r['FREQ'] != 'M' or r['OBS_VALUE'] == '' or r['REF_AREA'] not in inv:
                continue
            vals.setdefault(inv[r['REF_AREA']], {})[pd.Period(r['TIME_PERIOD'], 'M')] = float(r['OBS_VALUE'])
    return pd.DataFrame({c: pd.Series(v) for c, v in vals.items()}).sort_index()


def rates_panel(curs, last=SCORE_END):
    """OECD 3-month rate with the fill order of PLAN.md section 2: IR3TIB, then IRSTCI the same month, then the last
    value carried forward for at most 2 months. Months Dec 1998 .. last. Returns (panel, fills, gaps)."""
    a, b = load_oecd('IR3TIB'), load_oecd('IRSTCI')
    idx = pd.period_range('1998-11', last, freq='M')
    out, fills, gaps = {}, [], []
    for c in curs:
        s = a[c].reindex(idx) if c in a else pd.Series(np.nan, index=idx)
        alt = b[c].reindex(idx) if c in b else pd.Series(np.nan, index=idx)
        first = s.first_valid_index()
        v = s.copy()
        run = 0
        for m in idx:
            if first is not None and m < first and c in EM:
                continue
            if np.isnan(v[m]) and not np.isnan(alt[m]):
                v[m] = alt[m]
                fills.append((c, str(m), 'IRSTCI'))
                run = 0
            elif np.isnan(v[m]):
                prev = v[:m].dropna()
                if len(prev) and run < 2:
                    v[m] = prev.iloc[-1]
                    run += 1
                    fills.append((c, str(m), 'carried'))
                else:
                    gaps.append((c, str(m)))
            else:
                run = 0
        out[c] = v
    return pd.DataFrame(out), fills, gaps


def load_bis_daily(curs):
    inv = {BIS[c]: c for c in curs}
    vals = {}
    with open(f'{S}/bis/cbpol_daily.csv', newline='') as f:
        for r in csv.DictReader(f):
            if r['REF_AREA'] in inv and r['OBS_VALUE'] not in ('', 'NaN'):
                vals.setdefault(inv[r['REF_AREA']], {})[pd.Timestamp(r['TIME_PERIOD'])] = float(r['OBS_VALUE'])
    return pd.DataFrame({c: pd.Series(v) for c, v in vals.items()}).sort_index()


def _fed_series(pkg, names):
    out = {}
    with zipfile.ZipFile(f'{S}/{pkg.lower()}/{pkg}.zip') as z, z.open(f'{pkg}_data.xml') as f:
        for _, el in ET.iterparse(f, events=('end',)):
            if el.tag.endswith('}Series'):
                name = el.attrib.get('SERIES_NAME')
                if name in names:
                    vals = {}
                    for ob in el:
                        if ob.tag.endswith('}Obs') and ob.attrib.get('OBS_STATUS') == 'A':
                            vals[ob.attrib['TIME_PERIOD']] = float(ob.attrib['OBS_VALUE'])
                    out[name] = vals
                el.clear()
    return out


def load_h10():
    """Daily US dollars per unit (noon buying rates, New York), G10."""
    per_usd = {'CAD': 'RXI_N.B.CA', 'JPY': 'RXI_N.B.JA', 'NOK': 'RXI_N.B.NO', 'SEK': 'RXI_N.B.SD',
               'CHF': 'RXI_N.B.SZ', 'MXN': 'RXI_N.B.MX', 'ZAR': 'RXI_N.B.SF'}
    usd_per = {'AUD': 'RXI$US_N.B.AL', 'EUR': 'RXI$US_N.B.EU', 'NZD': 'RXI$US_N.B.NZ', 'GBP': 'RXI$US_N.B.UK'}
    raw = _fed_series('H10', set(per_usd.values()) | set(usd_per.values()))
    out = {}
    for c, n in per_usd.items():
        out[c] = 1.0 / pd.Series({pd.Timestamp(k): v for k, v in raw[n].items()})
    for c, n in usd_per.items():
        out[c] = pd.Series({pd.Timestamp(k): v for k, v in raw[n].items()})
    return pd.DataFrame(out).sort_index()


def bond_equivalent(discount_pct):
    d = np.asarray(discount_pct, dtype=float) / 100
    return 100 * 365 * d / (360 - 91 * d)


def load_tbill_daily_treasury():
    vals = {}
    for p in sorted(glob.glob(f'{S}/treasury/bills_*.csv')):
        with open(p, newline='') as f:
            for r in csv.DictReader(f):
                v = r.get('13 WEEKS COUPON EQUIVALENT', '')
                if v not in ('', 'N/A'):
                    vals[pd.Timestamp(r['Date'])] = float(v)
    return pd.Series(vals).sort_index()


def tbill_monthly():
    """Monthly average 13-week T-bill yield (% a year, bond-equivalent): Treasury from Jan 2002, H.15 (converted)
    before. Returns (monthly series, H.15 monthly converted series, Treasury monthly series)."""
    h = _fed_series('H15', {'RIFSGFSM03_N.M'})['RIFSGFSM03_N.M']
    h15 = pd.Series({pd.Period(k[:7], 'M'): v for k, v in h.items()}).sort_index()
    h15 = pd.Series(bond_equivalent(h15.values), index=h15.index)
    t = load_tbill_daily_treasury()
    tm = t.groupby(t.index.to_period('M')).mean()
    rf = pd.concat([h15[h15.index < pd.Period('2002-01', 'M')], tm[tm.index >= pd.Period('2002-01', 'M')]])
    return rf.sort_index(), h15, tm


def load_vix():
    vals = {}
    with open(f'{S}/vix/VIX_History.csv', newline='') as f:
        for r in csv.DictReader(f):
            vals[pd.Timestamp(r['DATE'])] = float(r['CLOSE'])
    s = pd.Series(vals).sort_index()
    return s


def vix_month_end():
    s = load_vix()
    return s.groupby(s.index.to_period('M')).last()


def _nasdaq_rows(path, key):
    j = json.load(open(path))
    d = j.get('data') or {}
    t = d.get(key) or {}
    return t.get('rows') or []


def _num(x):
    x = str(x).replace('$', '').replace(',', '').strip()
    return float(x) if x not in ('', 'N/A', '--') else np.nan


def load_nasdaq_prices(t):
    """Daily closes and cash distributions (by ex-date) for a Nasdaq-listed fund."""
    rows = _nasdaq_rows(f'{S}/nasdaq/{t}_hist.json', 'tradesTable')
    px = pd.Series({pd.Timestamp(r['date']): _num(r['close']) for r in rows}).sort_index()
    div = {}
    for r in _nasdaq_rows(f'{S}/nasdaq/{t}_div.json', 'dividends'):
        try:
            day = pd.Timestamp(r['exOrEffDate'])
        except (ValueError, TypeError):
            continue
        div[day] = div.get(day, 0.0) + _num(r['amount'])
    return px, pd.Series(div, dtype=float).sort_index()


def load_yahoo(t):
    """Yahoo chart API: daily close, adjusted close and cash distributions (by ex-date). Amendment 3."""
    j = json.load(open(f'{S}/yahoo/{t}.json'))['chart']['result'][0]
    ts = pd.to_datetime(j['timestamp'], unit='s').normalize()
    q = j['indicators']['quote'][0]
    close = pd.Series(q['close'], index=ts, dtype=float)
    adj = pd.Series(j['indicators']['adjclose'][0]['adjclose'], index=ts, dtype=float)
    dv = (j.get('events') or {}).get('dividends') or {}
    div = pd.Series({pd.to_datetime(v['date'], unit='s').normalize(): float(v['amount']) for v in dv.values()},
                    index=pd.DatetimeIndex([]) if not dv else None, dtype=float).sort_index()
    keep = ~close.index.duplicated(keep='last')
    return close[keep].dropna(), adj[keep].dropna(), div.groupby(level=0).sum()


def etf_daily(t):
    """Nasdaq closes (the plan's source) with Yahoo's distributions (amendment 3)."""
    px, _ = load_nasdaq_prices(t)
    _, _, div = load_yahoo(t)
    return px, div


def monthly_total_return(px, div, month_end_dates):
    """Monthly total return from the last close on or before each month-end date (distributions reinvested at the
    ex-date close, i.e. added to the month's return)."""
    px = px.dropna()
    tr = (px + div.reindex(px.index).fillna(0.0)) / px.shift(1)
    level = tr.fillna(1.0).cumprod()
    out = {}
    for m, day in month_end_dates.items():
        s = level.loc[:day]
        if len(s) and (day - s.index[-1]).days <= 5 and s.index[0] < day:
            out[m] = s.iloc[-1]
    lv = pd.Series(out).sort_index()
    return lv.pct_change().dropna()


def load_btc_daily():
    vals = {}
    for p in sorted(glob.glob(f'{S}/coinbase/btc_*.json')):
        for row in json.load(open(p)):
            vals[pd.Timestamp(row[0], unit='s')] = float(row[4])
    return pd.Series(vals).sort_index()


# ------------------------------------------------------------------------------------------------ panels

class Panel:
    """Monthly inputs. Decision month m: from the month-end fixing of m-1 to that of m.
    spot[m]: USD per unit at the end of m; rate[m]: the OECD 3-month rate for calendar month m (%);
    rf[m]: the T-bill monthly average for calendar month m (%); vix[m]: VIX's last close of m."""

    def __init__(self, curs, spot, rate, rf, vix=None, policy=None, cut=None):
        self.curs = list(curs)
        if cut is not None:   # nothing after the end of decision month `cut`
            spot = spot[spot.index <= cut]
            rate = rate[rate.index <= cut - 1]
            rf = rf[rf.index <= cut - 1]
            vix = None if vix is None else vix[vix.index <= cut - 1]
            policy = None if policy is None else policy[policy.index <= cut - 1]
        self.spot, self.rate, self.rf, self.vix, self.policy = spot, rate, rf, vix, policy
        months = [m for m in spot.index if m - 1 in spot.index and m - 1 in rate.index and m - 1 in rf.index]
        self.months = pd.PeriodIndex([m for m in months if m >= FIRST_DM], freq='M')
        fx = spot / spot.shift(1)
        i_prev = rate.reindex(self.months - 1).set_axis(self.months)
        self.fx = (fx.reindex(self.months) - 1.0)[self.curs]
        acc = 1.0 + i_prev[self.curs] / 1200.0
        us = 1.0 + i_prev['USD'] / 1200.0
        self.rx = (1.0 + self.fx).mul(acc).div(us, axis=0) - 1.0
        self.rx['USD'] = 0.0
        self.rf_m = rf.reindex(self.months - 1).set_axis(self.months) / 1200.0
        self.dep = (1.0 + self.fx).mul(acc) - 1.0      # deposit return in USD
        self.dep['USD'] = self.rf_m

    def carry_signal(self, m, lag=2, source='oecd'):
        """Rate known at the decision for month m: OECD month m-lag; or the policy rate at the end of m-1."""
        if source == 'policy':
            s = self.policy.loc[m - 1] if (self.policy is not None and m - 1 in self.policy.index) else None
        else:
            s = self.rate.loc[m - lag] if m - lag in self.rate.index else None
        if s is None:
            return None
        s = s.reindex(self.curs)
        return None if s.isna().any() else s

    def mom_signal(self, m, n=12):
        prev = [m - k for k in range(1, n + 1)]
        if any(p not in self.rx.index for p in prev):
            return None
        r = self.rx.loc[prev]
        if r.isna().any().any():
            return None
        return (1.0 + r).prod() - 1.0


def build(curs, cut=None, policy=False):
    daily = usd_per_unit_daily(curs)
    spot, me_dates, _ = month_end_spot(daily)
    rate, _, _ = rates_panel(curs)
    rf, _, _ = tbill_monthly()
    vix = vix_month_end()
    pol = None
    if policy:
        b = load_bis_daily(curs)
        pol = b.ffill().groupby(b.index.to_period('M')).last()
    p = Panel(curs, spot, rate, rf, vix, pol, cut=cut)
    p.me_dates = me_dates
    return p


# ------------------------------------------------------------------------------------------------ rules

def rank_top_bottom(sig, n):
    """Top n and bottom n names by signal (ties by ISO code A-Z)."""
    order = sorted(sig.index, key=lambda c: (-sig[c], c))
    return order[:n], order[-n:]


def weights(p, rule, m, setting=None, n=3, lag=2, source='oecd'):
    """Target weights for decision month m (a Series over p.curs; USD's is the T-bill slot for long-only and zero
    for long-short). None = the rule cannot run yet."""
    w = pd.Series(0.0, index=p.curs)
    if rule in ('V1', 'V2', 'V4'):
        sig = p.carry_signal(m, lag=lag, source=source)
        if sig is None:
            return None
        top, bot = rank_top_bottom(sig, n)
        if rule == 'V1':
            w[top] = 1.0 / n
            return w
        if rule == 'V4':
            T = (setting or {}).get('T', 25)
            if m - 1 not in p.vix.index:
                return None
            if p.vix.loc[m - 1] > T:
                return w
        w[top] += 1.0 / n
        w[bot] -= 1.0 / n
        w['USD'] = 0.0
        return w
    if rule == 'V3':
        sig = p.mom_signal(m)
        if sig is None:
            return None
        top, bot = rank_top_bottom(sig, n)
        w[top] += 1.0 / n
        w[bot] -= 1.0 / n
        w['USD'] = 0.0
        return w
    if rule == 'V5':
        a = weights(p, 'V2', m, n=n, lag=lag, source=source)
        b = weights(p, 'V3', m, n=n)
        if a is None or b is None:
            return None
        return 0.5 * a + 0.5 * b
    if rule == 'EW':
        w[[c for c in p.curs if c != 'USD']] = 1.0 / (len(p.curs) - 1)
        return w
    raise ValueError(rule)


def is_long_only(rule):
    return rule in ('V1', 'EW')


def run(p, rule, months, setting=None, cost_mult=1.0, n=3, lag=2, source='oecd', fin=FIN_G10, wfun=None,
        expense=True):
    """Monthly net returns over `months` (all must be runnable). Starts from no position (the entry is charged).
    Returns a DataFrame: gross, cost, net, turnover (sum |trade|), trades (count of currencies changed), w (dict)."""
    prev = pd.Series(0.0, index=p.curs)
    prev_target = prev.copy()
    rows = []
    for m in months:
        w = wfun(m) if wfun else weights(p, rule, m, setting, n=n, lag=lag, source=source)
        if w is None:
            raise ValueError(f'{rule} cannot run in {m}')
        fx = p.fx.loc[m]
        if is_long_only(rule):
            dep = p.dep.loc[m]
            trade = (w - prev).abs()
            tc = sum(trade[c] * (TBILL_SIDE if c == 'USD' else ETF_SIDE) for c in p.curs)
            # expense=False: the deposit returns are real ETF total returns, already net of the fund's fee
            exp = ETF_EXP / 12.0 * w.drop('USD').sum() if expense else 0.0
            gross = float((w * dep).sum())
            cost = cost_mult * (tc + exp)
            net = gross - cost
            post = w * (1.0 + dep) / (1.0 + gross) if (1.0 + gross) != 0 else w
        else:
            rx = p.rx.loc[m]
            rf = float(p.rf_m.loc[m])
            trade = (w - prev).abs().drop('USD')
            tc = sum(trade[c] * FX_SIDE[c] for c in trade.index)
            lo = w.drop('USD').clip(lower=0).sum()
            sh = (-w.drop('USD')).clip(lower=0).sum()
            financing = fin / 12.0 * max(lo, sh)
            gross = rf + float((w.drop('USD') * rx.drop('USD')).sum())
            cost = cost_mult * (tc + financing)
            net = gross - cost
            post = w * (1.0 + fx) / (1.0 + gross)
            post['USD'] = 0.0
        # trades in plain words: currencies whose target holding changed (opened, closed, resized or flipped)
        ntr = int(((w - prev_target).abs() > 1e-9).drop('USD').sum())
        prev_target = w
        rows.append({'month': m, 'gross': gross, 'cost': cost, 'net': net, 'turnover': float(trade.sum()),
                     'trades': ntr, 'w': w.round(6).to_dict()})
        prev = post
    df = pd.DataFrame(rows).set_index('month')
    return df


def runnable(p, rule, months, **kw):
    return [m for m in months if weights(p, rule, m, kw.get('setting'), n=kw.get('n', 3), lag=kw.get('lag', 2),
                                         source=kw.get('source', 'oecd')) is not None]


def tbill(p, months):
    return p.rf_m.reindex(months).astype(float)


# ------------------------------------------------------------------------------------------------ statistics

def mean_log(r):
    return float(np.mean(np.log1p(np.asarray(r, dtype=float))))


def cagr(r):
    r = np.asarray(r, dtype=float)
    return float(np.exp(np.sum(np.log1p(r)) * 12.0 / len(r)) - 1.0)


def max_drawdown(r):
    lv = np.cumprod(1.0 + np.asarray(r, dtype=float))
    peak = np.maximum.accumulate(np.concatenate([[1.0], lv]))[1:]
    return float(np.min(lv / peak - 1.0))


def sharpe(r, rf):
    e = np.asarray(r, dtype=float) - np.asarray(rf, dtype=float)
    sd = e.std(ddof=1)
    return float(e.mean() / sd * np.sqrt(12)) if sd > 0 else float('nan')


def block_indices(T, nboot, block, rng):
    nb = int(np.ceil(T / block))
    starts = rng.integers(0, T, size=(nboot, nb))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]) % T
    return idx.reshape(nboot, -1)[:, :T]


def boot_p(d, rng, nboot=NBOOT, block=BLOCK):
    """Paired circular block bootstrap of the monthly log-return differences d (one-sided, centred), and the
    uncentred share of resamples with a mean <= 0."""
    d = np.asarray(d, dtype=float)
    idx = block_indices(len(d), nboot, block, rng)
    means = d[idx].mean(axis=1)
    obs = d.mean()
    p = (1 + np.sum(means - obs >= obs)) / (nboot + 1)
    unc = float(np.mean(means <= 0))
    return float(p), unc


def random_null(p, rule, months, costs, rng, nrand=NRAND, n=3, on_mask=None):
    """Mean monthly log return of `nrand` random-pick histories with the rule's counts, each charged the rule's own
    monthly costs (PLAN.md section 7)."""
    curs = p.curs
    k = len(curs)
    T = len(months)
    gross = np.zeros((nrand, T))
    if rule in ('V1',):
        dep = p.dep.loc[months, curs].to_numpy()
        for t in range(T):
            perm = np.argsort(rng.random((nrand, k)), axis=1)
            gross[:, t] = dep[t][perm[:, :n]].mean(axis=1)
    else:
        rx = p.rx.loc[months, curs].to_numpy()
        rf = p.rf_m.loc[months].to_numpy(dtype=float)

        def ls():
            g = np.zeros((nrand, T))
            for t in range(T):
                perm = np.argsort(rng.random((nrand, k)), axis=1)
                g[:, t] = rx[t][perm[:, :n]].mean(axis=1) - rx[t][perm[:, n:2 * n]].mean(axis=1)
            return g
        if rule in ('V2', 'V3'):
            gross = rf[None, :] + ls()
        elif rule == 'V5':
            gross = rf[None, :] + 0.5 * ls() + 0.5 * ls()
        elif rule == 'V4':
            n_on = int(np.sum(on_mask))
            g = ls()
            on = np.zeros((nrand, T), dtype=bool)
            for i in range(nrand):
                on[i, rng.choice(T, size=n_on, replace=False)] = True
            gross = rf[None, :] + np.where(on, g, 0.0)
        else:
            raise ValueError(rule)
    net = gross - np.asarray(costs, dtype=float)[None, :]
    return np.mean(np.log1p(net), axis=1)


def summarize(r, rf):
    r = np.asarray(r, dtype=float)
    return {'months': int(len(r)), 'cagr': cagr(r), 'mean_log_m': mean_log(r),
            'vol': float(np.std(r, ddof=1) * np.sqrt(12)), 'sharpe': sharpe(r, rf), 'max_dd': max_drawdown(r),
            'end_2000': float(2000 * np.prod(1.0 + r)), 'worst_month': float(np.min(r)),
            'best_month': float(np.max(r))}
