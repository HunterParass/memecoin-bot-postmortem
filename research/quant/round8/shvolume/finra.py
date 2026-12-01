"""Reading FINRA's daily short-sale volume files (pipe-separated, a header, a trailing record count)."""
import gzip
import os

import common

S = common.S


def read(path):
    """{symbol: (short volume, total volume)} from one gzipped file; None if the file is missing."""
    if not os.path.exists(path):
        return None
    out = {}
    with gzip.open(path, 'rt', errors='replace') as f:
        head = f.readline().strip().split('|')
        try:
            i_sym, i_sv, i_tv = head.index('Symbol'), head.index('ShortVolume'), head.index('TotalVolume')
        except ValueError:
            return {}
        for line in f:
            p = line.rstrip('\n').split('|')
            if len(p) <= max(i_sym, i_sv, i_tv):
                continue  # the trailing record count
            try:
                sv, tv = float(p[i_sv]), float(p[i_tv])
            except ValueError:
                continue
            a = out.get(p[i_sym])
            out[p[i_sym]] = (sv, tv) if a is None else (a[0] + sv, a[1] + tv)
    return out


def facility_sum(day, prefixes=('FNSQshvol', 'FNYXshvol', 'FNQCshvol', 'FNRAshvol')):
    """The per-facility files of one day added up per symbol; None if neither main TRF file exists."""
    tot, found = {}, False
    for p in prefixes:
        d = read(S + f'finra_fac/{p}{day:%Y%m%d}.txt.gz')
        if d is None:
            continue
        if p in ('FNSQshvol', 'FNYXshvol'):
            found = True
        for k, (a, b) in d.items():
            x = tot.get(k, (0.0, 0.0))
            tot[k] = (x[0] + a, x[1] + b)
    return tot if found else None


def consolidated(day):
    return read(S + f'finra_cnms/CNMSshvol{day:%Y%m%d}.txt.gz')
