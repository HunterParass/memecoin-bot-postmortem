"""Build the price and short-volume panel and run the data checks (PLAN.md section 2). No return of any portfolio or
signal is computed here.

Reads the PEAD study's committed lists, the scratch Nasdaq chart, Treasury and FINRA files. Writes:
  scratch panel/panel.npz   dates, ticks, ciks, px (split-adjusted close, filled <= 5 days, cleaned), real, member,
                            med63 (median dollar volume of the 63 days before), spy, tbill, sv and tv (FINRA short and
                            total volume of the company's ticker that day; NaN = no row)
  repo checks.json          coverage, FINRA coverage and levels, FINRA's share of volume, missing prices by fifth...
"""
import csv
import gzip
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import finra  # noqa: E402

S, HERE, PEAD = common.S, common.HERE, common.PEAD
START, END = '2009-01-02', '2026-11-30'
FINRA_START, SEAM = pd.Timestamp('2009-08-03'), pd.Timestamp('2018-08-01')
FFILL = 5
VOL_MIN = 0.3  # Amendment 2: least Spearman correlation of daily volume changes in a company-year
# The earnings-premium study's fixes to Nasdaq's closes (its Amendment 5), reused by the anomalies study.
ZERO_DAYS = {'JCI': ['2007-06-29'], 'WY': ['2010-07-20'], 'EXPE': ['2011-12-21'], 'ABT': ['2013-01-02'],
             'HON': ['2026-06-29']}
BAD_PRINTS = {'GIS': ['2010-06-08']}


def load_nasdaq(sym):
    """Nasdaq chart: split-adjusted close and volume (price only: no dividends)."""
    p = S + f'nasdaq_chart/{sym}.json.gz'
    if not os.path.exists(p):
        return None
    try:
        rows = json.load(gzip.open(p))['data']['chart']
    except Exception:
        return None
    if not rows:
        return None
    d, c, v = [], [], []
    for r in rows:
        z = r.get('z', {})
        try:
            c.append(float(str(z['close']).replace(',', '').replace('$', '')))
        except (KeyError, ValueError):
            continue
        try:
            v.append(float(str(z.get('volume', '')).replace(',', '')))
        except ValueError:
            v.append(np.nan)
        d.append(pd.Timestamp(z['dateTime']))
    df = pd.DataFrame({'close': c, 'volume': v}, index=pd.DatetimeIndex(d))
    df = df[~df.index.duplicated(keep='last')].sort_index()
    df.loc[df['close'] <= 0, 'close'] = np.nan
    return df.dropna(subset=['close'])


def clean(df, t, log):
    """Bad prints -> the close before; zero days -> earlier closes rescaled so that day's return is 0."""
    x = df['close'].to_numpy(copy=True)
    idx = df.index
    for d in BAD_PRINTS.get(t, []):
        k = idx.searchsorted(pd.Timestamp(d))
        if 0 < k < len(x) and idx[k] == pd.Timestamp(d):
            log.append(('bad_print', t, d, round(float(x[k] / x[k - 1] - 1), 3)))
            x[k] = x[k - 1]
    for d in ZERO_DAYS.get(t, []):
        k = idx.searchsorted(pd.Timestamp(d))
        if 0 < k < len(x) and idx[k] == pd.Timestamp(d):
            log.append(('zero', t, d, round(float(x[k] / x[k - 1] - 1), 3)))
            x[:k] *= x[k] / x[k - 1]
    df = df.copy()
    df['close'] = x
    return df


def treasury_13w():
    parts = []
    for y in range(2009, 2027):
        t = pd.read_csv(S + f'treasury/{y}.csv')
        col = [c for c in t.columns if c.strip().upper().startswith('13 WEEKS BANK DISCOUNT')][0]
        parts.append(pd.Series(pd.to_numeric(t[col], errors='coerce').values, index=pd.to_datetime(t['Date'])))
    s = pd.concat(parts).sort_index()
    return s[~s.index.duplicated(keep='last')].dropna()


def finra_day(day):
    """One day's {symbol: (short, total)}: the consolidated file from Aug 1, 2018, the facility sum before."""
    if day >= SEAM:
        return finra.consolidated(day)
    return finra.facility_sum(day, ('FNSQshvol', 'FNYXshvol', 'FNRAshvol'))


def spearman_changes(a, b):
    """Spearman correlation of day-to-day changes in log volume (a split day cannot move it much)."""
    return float(pd.Series(np.diff(np.log(a))).corr(pd.Series(np.diff(np.log(b))), method='spearman'))


def volume_check(cal, member, nvol, sv, tv, ticks):
    """Amendment 2: per company and calendar year (at least 120 days), the FINRA rows used must move with the
    company's Nasdaq volume (Spearman correlation of daily changes in log volume >= VOL_MIN); a year that fails gets
    no FINRA data (sv, tv set to NaN in place). Returns the log."""
    T, N = tv.shape
    flagged, year_stats = [], []
    for j in range(N):
        for y in range(2009, 2027):
            m = cal.year == y
            ok = m & (tv[:, j] > 0) & (nvol[:, j] > 0)
            if ok.sum() < 120:
                continue
            sc = spearman_changes(tv[ok, j].astype(float), nvol[ok, j])
            year_stats.append(sc)
            if sc < VOL_MIN:
                flagged.append([ticks[j], y, round(sc, 3), int((m & member[:, j]).sum()),
                                round(float(np.median(tv[ok, j] / nvol[ok, j])), 3)])
                sv[m, j] = np.nan
                tv[m, j] = np.nan
    ys = np.array(year_stats)
    return {'threshold': VOL_MIN, 'company_years': int(len(ys)),
            'spearman_quantiles_0.5_1_2_5_50pct': [round(float(x), 3) for x in
                                                   np.quantile(ys, [.005, .01, .02, .05, .5])],
            'histogram_from_-0.4_step_0.1': np.histogram(ys, bins=np.arange(-0.4, 1.01, 0.1))[0].tolist(),
            'flagged': {'cols': ['ticker', 'year', 'Spearman of changes', 'member days',
                                 'median FINRA / Nasdaq volume'], 'rows': flagged}}


def search_symbols(cal, member, have_file, nvol, sv, tv, px, ticks, sample=40, min_sc=0.5, margin=0.15):
    """Amendment 1, step 3: days a company needs (member days and the 80 trading days before them) that still have
    no FINRA row, in blocks of at least 20 days, are matched against every FINRA symbol by volume: the symbol whose
    daily volume changes move with the company's (Spearman >= 0.5, 0.15 ahead of the runner-up) fills the block.
    The 30 candidates per block are the symbols listed on at least 75% of up to 40 sample days with the steadiest
    ratio of FINRA volume to the company's Nasdaq volume. Fills sv and tv in place; returns the log."""
    T, N = tv.shape
    need = pd.DataFrame(member[::-1].astype(np.int8)).rolling(81, min_periods=1).max().values[::-1].astype(bool)
    miss = need & have_file[:, None] & ~(tv > 0) & np.isfinite(px) & (nvol > 0)
    blocks = []
    for j in range(N):
        idx = np.where(miss[:, j])[0]
        if len(idx) < 20:
            continue
        # blocks: runs of missing days, cut at gaps of more than 10 days and at each new year (a company may have
        # used two old tickers in one run, e.g. MHP then MHFI for S&P Global)
        yr = cal.year.values[idx]
        cut = np.where((np.diff(idx) > 10) | (np.diff(yr) != 0))[0] + 1
        for b in np.split(idx, cut):
            if len(b) >= 20:
                blocks.append((j, b))
    samples = [b[np.linspace(0, len(b) - 1, min(sample, len(b))).astype(int)] for _, b in blocks]
    by_day = {}
    for n, s in enumerate(samples):
        for i in s:
            by_day.setdefault(int(i), []).append(n)
    # sample days: the log of each symbol's FINRA volume over the company's Nasdaq volume (a split-adjusted Nasdaq
    # history only shifts its level); the same security keeps it steady, another one does not
    sid, cap = {}, 30000
    lr = [np.full((len(s), cap), np.nan, np.float32) for s in samples]
    pos_in = [{int(i): r for r, i in enumerate(s)} for s in samples]
    for i in sorted(by_day):
        d = finra_day(cal[i]) or {}
        v = np.full(cap, np.nan, np.float32)
        for u, (_, t) in d.items():
            k = sid.setdefault(u, len(sid))
            if k < cap and t > 0:
                v[k] = t
        for n in by_day[i]:
            lr[n][pos_in[n][i]] = np.log(v / nvol[i, blocks[n][0]])
    names = np.array(sorted(sid, key=sid.get) + [''] * (cap - len(sid)))[:cap]
    keep = []
    for n, s in enumerate(samples):
        x = lr[n]
        present = np.isfinite(x).mean(0)
        sd = np.where(present >= 0.75, np.nanstd(np.where(np.isfinite(x), x, np.nan), 0), np.inf)
        order = np.argsort(sd)[:30]
        keep.append({names[k] for k in order if np.isfinite(sd[k])})
    del lr
    by_day = {}
    for n, (j, b) in enumerate(blocks):
        for i in b:
            by_day.setdefault(int(i), []).append(n)
    rows = [{u: {} for u in keep[n]} for n in range(len(blocks))]
    for i in sorted(by_day):
        d = finra_day(cal[i]) or {}
        for n in by_day[i]:
            for u in keep[n]:
                if u in d:
                    rows[n][u][i] = d[u]
    log = []
    for n, (j, b) in enumerate(blocks):
        res = []
        for u, r in rows[n].items():
            days = np.array(sorted(i for i in r if r[i][1] > 0))
            if len(days) < 0.8 * len(b):
                continue
            a = np.array([r[i][1] for i in days])
            res.append((spearman_changes(a, nvol[days, j]), u, days))
        res.sort(key=lambda x: -x[0])
        ok = bool(res and res[0][0] >= min_sc and (len(res) == 1 or res[0][0] - res[1][0] >= margin))
        log.append([ticks[j], str(cal[b[0]].date()), str(cal[b[-1]].date()), int(len(b)),
                    [[u, round(sc, 3)] for sc, u, _ in res[:3]], ok])
        if ok:
            u, days = res[0][1], res[0][2]
            for i in days:
                sv[i, j], tv[i, j] = rows[n][u][i]
    print('symbol search', log, flush=True)
    return {'cols': ['ticker', 'block from', 'to', 'days', 'best candidates (Spearman of changes)', 'filled'],
            'rows': log}


def main():
    checks = {}
    spy = load_nasdaq('SPY')
    cal = spy.index[(spy.index >= START) & (spy.index <= END)]
    T = len(cal)
    checks['calendar'] = [str(cal[0].date()), str(cal[-1].date()), T]

    uni = {r['ticker']: r for r in csv.DictReader(open(PEAD + 'universe_tickers.csv'))}
    snaps = [(pd.Timestamp(d), set(t.split(','))) for d, t in csv.reader(gzip.open(PEAD + 'members.csv.gz', 'rt'))
             if d != 'date']
    pos = pd.DatetimeIndex([d for d, _ in snaps]).searchsorted(cal, side='right') - 1
    tick_rows = {}
    for k, (d, s) in enumerate(snaps):
        rows = np.where(pos == k)[0]
        for t in s:
            tick_rows.setdefault(t, []).append(rows)
    tick_rows = {t: np.concatenate(v) for t, v in tick_rows.items()}

    usable = common.usable_tickers()
    tick2cik = {r['ticker']: r['cik'] for r in usable}
    by_cik = {}
    for r in usable:
        by_cik.setdefault(r['cik'], []).append(r['ticker'])

    ciks, ticks, pxs, reals, mems, meds, vols, tls = [], [], [], [], [], [], [], []
    no_price, cuts, fixes = [], [], []
    for cik, tl in sorted(by_cik.items()):
        mem = np.zeros(T, bool)
        for t in tl:
            if t in tick_rows:
                mem[tick_rows[t]] = True
            u = uni.get(t, {})
            if u.get('is_current') == '1' and u.get('wiki_added'):
                mem[cal >= pd.Timestamp(u['wiki_added'])] = True
        if not mem.any():
            continue
        best = None
        for t in sorted(tl, key=lambda t: (-len(tick_rows.get(t, [])), t)):
            nz = load_nasdaq(t.replace('/', '.'))
            if nz is not None and len(nz) > 20:
                best = (t, nz)
                break
        if best is None:
            no_price.append((cik, '/'.join(tl), int(mem.sum())))
            continue
        t, df = best
        df = clean(df, t, fixes)
        df = df[(df.index >= START) & (df.index <= END)]
        df = df[df.index.isin(cal)]
        c = df['close'].reindex(cal)
        a = c.values
        prev = pd.Series(a).ffill().shift(1).values
        ratio = a / prev
        bad = np.where((ratio > 10) | (ratio < 0.1))[0]
        if len(bad):  # data rule: a 10x one-day move ends the earlier part of the series
            cuts.append((t, str(cal[bad[-1]].date()), round(float(ratio[bad[-1]]), 3)))
            c.iloc[:bad[-1]] = np.nan
        real = c.notna().values
        px = c.ffill(limit=FFILL).values
        vol = df['volume'].reindex(cal).values
        dv = c.values * vol
        med = pd.Series(dv).rolling(63, min_periods=40).median().shift(1).values
        ciks.append(cik)
        ticks.append(t)
        pxs.append(px)
        reals.append(real)
        mems.append(mem)
        meds.append(med)
        vols.append(vol)
        tls.append(sorted(tl, key=lambda x: x != t))  # the priced ticker first
    N = len(ciks)
    px = np.array(pxs).T
    real = np.array(reals).T
    member = np.array(mems).T
    med63 = np.array(meds).T.astype(np.float32)
    nvol = np.array(vols).T
    checks['companies'] = {'usable_ciks_member_since_2009': N + len(no_price), 'priced': N,
                           'no_nasdaq_history': len(no_price)}
    checks['no_price'] = no_price
    checks['ten_x_cuts'] = cuts
    checks['fixes'] = fixes

    # FINRA rows of every ticker that may be needed: the priced companies' own tickers, and member tickers that
    # belong to no priced company (old tickers of renamed companies, e.g. FB, ANTM, FLT, are among them, because the
    # member list has no SEC match for them: Amendment 1).
    own_ticks = sorted({u for tl in tls for u in tl})
    unmatched = sorted({t for _, s_ in snaps for t in s_} - set(own_ticks))
    allt = own_ticks + unmatched
    kidx = {u: k for k, u in enumerate(allt)}
    K = len(allt)
    Ssv = np.full((T, K), np.nan, np.float32)
    Stv = np.full((T, K), np.nan, np.float32)
    have_file = np.zeros(T, bool)
    month_end_rows = []
    for i, day in enumerate(cal):
        if day < FINRA_START:
            continue
        d = finra_day(day)
        if d is None:
            continue
        have_file[i] = True
        for u, k in kidx.items():
            x = d.get(u)
            if x is not None:
                Ssv[i, k], Stv[i, k] = x
        if i + 1 < T and cal[i + 1].month != day.month and pos[i] >= 0:
            month_end_rows.append((i, [(d[u][0] / d[u][1], u) for u in snaps[pos[i]][1] if u in d and d[u][1] > 0]))
        if i % 500 == 0:
            print('finra', day.date(), flush=True)

    def vol_match(k, j, mask):
        """Is FINRA symbol k the same security as company j's Nasdaq history on these days? Spearman correlation of
        daily changes in log volume (one split day cannot move it: FINRA's volumes are not split-adjusted), the
        correlation of log volumes, the overlap and the median FINRA / Nasdaq volume."""
        ok = mask & (Stv[:, k] > 0) & (nvol[:, j] > 0)
        if ok.sum() < 20:
            return None
        la, lb = np.log(Stv[ok, k].astype(float)), np.log(nvol[ok, j])
        sc = float(pd.Series(np.diff(la)).corr(pd.Series(np.diff(lb)), method='spearman'))
        return sc, float(np.corrcoef(la, lb)[0, 1]), int(ok.sum()), float(np.median(np.exp(la - lb)))

    # FINRA symbol by company and day (Amendment 1): (1) the company's own ticker on days it is in the member list
    # (the priced one first); (2) member days that come only from Wikipedia's "Date added" (a renamed company whose
    # old ticker has no SEC match): the unmatched member ticker whose FINRA volume moves with the company's Nasdaq
    # volume (Spearman of daily changes >= 0.5, at least 0.15 ahead of any rival on the same days); (3)
    # other member days: the priced ticker; (4) days outside membership: the nearest member day's symbol. Every
    # company-year is then checked by volume (Amendment 2) and dropped if it fails.
    sym = np.full((T, N), -1, np.int64)
    links, tried = [], []
    priced_ticks = set(own_ticks)
    for j in range(N):
        for u in tls[j]:
            if u in tick_rows:
                rr = tick_rows[u]
                sym[rr[sym[rr, j] == -1], j] = kidx[u]
        for _ in range(3):  # a company renamed twice (HCP -> PEAK -> DOC) gets two links
            wiki = member[:, j] & (sym[:, j] == -1) & have_file
            if wiki.sum() < 20:
                break
            cands = []
            for u in unmatched:
                rows = tick_rows.get(u)
                if rows is None:
                    continue
                ov = np.zeros(T, bool)
                ov[rows] = True
                ov &= wiki
                st = vol_match(kidx[u], j, ov)
                if st and np.isfinite(st[0]):
                    cands.append(st + (u, ov))
            cands.sort(key=lambda c: -c[0])
            tried.append([ticks[j], int(wiki.sum())] + [[c[4]] + [round(x, 3) for x in c[:2]] + [c[2]]
                                                        for c in cands[:3]])
            if not cands or cands[0][0] < 0.5:
                break
            # the runner-up that covers the same days must trail by at least 0.15
            rival = [c for c in cands[1:] if (c[5] & cands[0][5]).sum() >= 20]
            if rival and cands[0][0] - rival[0][0] < 0.15:
                break
            sc, pc, n_ov, med, u, _ = cands[0]
            m = np.zeros(T, bool)
            m[tick_rows[u]] = True
            m &= member[:, j] & (sym[:, j] == -1)
            sym[m, j] = kidx[u]
            priced_ticks.add(u)
            links.append([ticks[j], u, round(sc, 3), round(pc, 3), n_ov, round(med, 3), int(m.sum())])
        sym[member[:, j] & (sym[:, j] == -1), j] = kidx[tls[j][0]]
        s_ = pd.Series(np.where(sym[:, j] >= 0, sym[:, j], np.nan)).ffill().bfill()
        sym[:, j] = s_.fillna(kidx[tls[j][0]]).astype(np.int64).values
    rows_t = np.arange(T)[:, None]
    sv = Ssv[rows_t, sym]
    tv = Stv[rows_t, sym]
    checks['ticker_links'] = {'cols': ['priced ticker', 'linked old ticker', 'Spearman of changes',
                                       'correlation of levels', 'overlap days', 'median FINRA / Nasdaq volume',
                                       'days linked'], 'rows': links}
    checks['ticker_link_candidates'] = tried
    print('links', links, flush=True)
    # The volume check (Amendment 2) runs first, so that rows of another security are dropped and then searched for
    # like missing ones (Amendment 3), and once more on the final data.
    checks['volume_check_first'] = volume_check(cal, member, nvol, sv, tv, ticks)
    checks['symbol_search'] = search_symbols(cal, member, have_file, nvol, sv, tv, px, ticks)
    checks['volume_check'] = volume_check(cal, member, nvol, sv, tv, ticks)
    print('volume check', checks['volume_check'], flush=True)

    # Missing prices by fifth (month-ends): members ranked by that day's FINRA ratio (any member ticker listed),
    # and the share of each fifth with no price in the panel. Volumes only, no return.
    fifth_rows = []
    for i, x in month_end_rows:
        if len(x) >= 100:
            x = sorted((r, u in priced_ticks) for r, u in x)
            q = np.array_split(np.array([0 if p else 1 for _, p in x]), 5)
            fifth_rows.append([cal[i].year] + [float(a.mean()) for a in q])

    # ---------------------------------------------------------------------------------------------- data checks
    yrs = cal.year
    priced_mem = member & ~np.isnan(px)
    tot = np.zeros(T)
    for k, (d, s) in enumerate(snaps):
        rows = np.where(pos == k)[0]
        if len(rows):
            tot[rows] = len({tick2cik.get(t, t) for t in s})
    cov, fcov, lev, share = [], [], [], []
    ratio = np.where(tv > 0, sv / np.where(tv > 0, tv, 1), np.nan)
    for y in range(2009, 2027):
        m = (yrs == y) & (tot > 0)
        cov.append([y, round(float(priced_mem[m].sum(1).mean()), 1), round(float(tot[m].mean()), 1),
                    round(float(priced_mem[m].sum() / tot[m].sum()), 3)])
        mf = (yrs == y) & have_file
        pm = priced_mem[mf]
        fcov.append([y, int(((yrs == y)).sum()), int(mf.sum()),
                     round(float((np.isfinite(tv[mf]) & (tv[mf] > 0) & pm).sum() / max(pm.sum(), 1)), 4)])
        rr = ratio[mf][pm & np.isfinite(ratio[mf])]
        if len(rr) == 0:
            continue
        lev.append([y, round(float(np.median(rr)), 4), round(float(np.mean(rr)), 4),
                    round(float(np.quantile(rr, 0.1)), 4), round(float(np.quantile(rr, 0.9)), 4)])
        f_over_n = tv[mf] / nvol[mf]
        f_over_n = f_over_n[pm & np.isfinite(f_over_n) & (nvol[mf] > 0)]
        share.append([y, round(float(np.median(f_over_n)), 3)])
    checks['coverage_by_year'] = {'cols': ['year', 'priced members a day', 'members a day', 'share'], 'rows': cov}
    checks['finra_coverage_by_year'] = {'cols': ['year', 'trading days', 'days with a FINRA file',
                                                 'priced member-days with a FINRA row'], 'rows': fcov}
    checks['finra_missing_days'] = [str(cal[i].date()) for i in range(T) if cal[i] >= FINRA_START and not have_file[i]]
    checks['ratio_by_year'] = {'cols': ['year', 'median daily ratio', 'mean', '10th pct', '90th pct'], 'rows': lev}
    checks['finra_share_of_volume'] = {'cols': ['year', 'median FINRA total / Nasdaq volume'], 'rows': share}
    # the seam: mean member ratio in the 20 days before and after Aug 1, 2018
    k = cal.searchsorted(SEAM)
    pre, post = ratio[k - 20:k][priced_mem[k - 20:k]], ratio[k:k + 20][priced_mem[k:k + 20]]
    checks['seam_ratio_20d_before_after'] = [round(float(np.nanmean(pre)), 4), round(float(np.nanmean(post)), 4)]
    # symbols FINRA did not list on member-days with a price (a ticker-format check)
    miss = {}
    for j in range(N):
        m = priced_mem[:, j] & have_file & ~np.isfinite(tv[:, j])
        if m.sum() > 20:
            miss[ticks[j]] = int(m.sum())
    checks['priced_members_missing_in_finra_over_20_days'] = dict(sorted(miss.items(), key=lambda x: -x[1])[:40])

    fr = np.array(fifth_rows, float)
    out = []
    for a, b in [(2009, 2014), (2015, 2020), (2021, 2026)]:
        m = (fr[:, 0] >= a) & (fr[:, 0] <= b)
        out.append([f'{a}-{b}'] + [round(float(v), 4) for v in fr[m, 1:].mean(0)])
    checks['missing_price_share_by_ratio_fifth'] = {
        'cols': ['years', 'fifth 1 (lowest ratio)', '2', '3', '4', 'fifth 5 (highest)'], 'rows': out,
        'note': 'month-end daily ratio of member tickers listed by FINRA; share of each fifth with no Nasdaq price'}

    # Member-day moves beyond +-50% (price only, for the planned look).
    r = px[1:] / px[:-1] - 1
    big = np.argwhere((np.abs(r) > 0.5) & member[1:] & real[1:])
    checks['moves_beyond_50pct'] = sorted([[ticks[j], str(cal[i + 1].date()), round(float(r[i, j]), 3)]
                                           for i, j in big], key=lambda x: x[1])

    tb = treasury_13w()
    tbill = tb.reindex(cal.union(tb.index)).ffill().reindex(cal).bfill().values
    spy_px = spy['close'].reindex(cal).ffill().values

    os.makedirs(S + 'panel', exist_ok=True)
    np.savez_compressed(S + 'panel/panel.npz', dates=cal.values.astype('datetime64[D]'), ticks=np.array(ticks),
                        ciks=np.array(ciks), px=px, real=real, member=member, med63=med63, spy=spy_px, tbill=tbill,
                        sv=sv, tv=tv, nvol=nvol.astype(np.float32))
    json.dump(checks, open(HERE + 'checks.json', 'w'), indent=1)
    short = {k: v for k, v in checks.items() if k not in ('moves_beyond_50pct', 'no_price', 'finra_missing_days')}
    print(json.dumps(short, indent=0)[:6000])
    print('moves beyond 50%:', len(checks['moves_beyond_50pct']), ' FINRA days missing:',
          len(checks['finra_missing_days']))


if __name__ == '__main__':
    main()
