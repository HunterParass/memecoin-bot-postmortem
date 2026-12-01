"""Hand check of 40 random events (PLAN.md section 8.5): the verdicts below were written by reading each event's
filing date, items and exhibit name against public knowledge of the company's announcements (the filing text cannot
be read here). Adds a 'verdict' column to hand_check_sample.csv. No price is used."""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

V = {
    ('UNP', '2008-05-01'): 'right: 2-for-1 announced May 1, 2008',
    ('FCX', '2010-12-09'): 'right: 2-for-1 announced Dec 2010',
    ('GILD', '2007-05-11'): 'right: 2-for-1 approved at the May 2007 meeting',
    ('MPC', '2015-04-30'): 'right: 2-for-1 with Q1 2015 results',
    ('ITT', '2005-12-16'): 'right: 2-for-1 announced Dec 2005',
    ('PPL', '2005-08-02'): 'right: 2-for-1 with Q2 2005 results',
    ('CVX', '2004-07-29'): 'right: 2-for-1 announced Jul 28, 2004 (8-K next morning)',
    ('CTSH', '2007-06-08'): 'unclear: split approved for later; the first word may have been earlier or later',
    ('GILD', '2012-12-10'): 'right: 2-for-1 announced Dec 2012',
    ('MCHP', '2021-08-26'): 'right: 2-for-1 after the Aug 2021 meeting',
    ('NOV', '2007-08-23'): 'right: 2-for-1 announced Aug 2007',
    ('TXT', '2007-07-19'): 'right: 2-for-1 with Q2 2007 results',
    ('BALL', '2011-01-27'): 'right: 2-for-1 with Q4 2010 results',
    ('DXCM', '2022-05-20'): 'late: dated at the shareholder vote; the plan was first disclosed in March 2022',
    ('NUE', '2004-09-09'): 'right: 2-for-1 announced Sep 2004',
    ('LRCX', '2024-05-21'): 'right: 10-for-1 announced at the May 2024 investor day',
    ('FLS', '2013-05-24'): 'right: 3-for-1 approved at the May 2013 meeting',
    ('DGX', '2005-05-16'): 'right: 2-for-1 announced May 2005',
    ('ROST', '2015-05-21'): 'right: 2-for-1 with Q1 2015 results',
    ('CRM', '2013-03-21'): 'right: 4-for-1 announced Mar 2013',
    ('FLR', '2008-05-09'): 'right: 2-for-1 approved at the May 2008 meeting',
    ('CF', '2015-05-15'): 'right: 5-for-1 approved at the May 2015 meeting (first proposed earlier in the year)',
    ('CMI', '2007-07-12'): 'doubtful: a July 2007 8-K (item 3.03, a change to shareholder rights) 175 days before '
                           'the January 2008 split; may be an early mention, not the announcement',
    ('ANET', '2021-11-01'): 'right: 4-for-1 with Q3 2021 results',
    ('DE', '2007-08-29'): 'right: 2-for-1 announced Aug 29, 2007',
    ('NFLX', '2015-06-23'): 'right: 7-for-1 announced Jun 23, 2015',
    ('CE', '2020-07-20'): 'right: buyback increase announced with the Polyplastics sale',
    ('DPZ', '2021-07-22'): 'plausible: new authorisation with Q2 2021 results',
    ('DHI', '2017-07-26'): 'right: the yearly $100 million renewal (size 0.7%)',
    ('COF', '2025-10-21'): 'right: $16 billion authorisation with Q3 2025 results',
    ('TDC', '2014-12-19'): 'plausible: standalone 8-K in Dec 2014',
    ('STZ', '2012-04-05'): 'plausible: new authorisation with fiscal-year results',
    ('SLB', '2013-07-19'): 'right: $10 billion programme with Q2 2013 results',
    ('TAP', '2022-02-23'): 'right: $200 million programme with Q4 2021 results',
    ('AMT', '2026-10-27'): 'unclear: Q3 2026 release; cannot confirm',
    ('GEN', '2015-02-05'): 'plausible: added authorisation with fiscal Q3 results',
    ('PWR', '2013-12-09'): 'right: $500 million programme, Dec 2013',
    ('WU', '2015-02-10'): 'plausible: new authorisation with Q4 2014 results',
    ('SYF', '2021-01-29'): 'plausible: new programme with Q4 2020 results',
    ('TRGP', '2023-05-04'): 'plausible: new programme with Q1 2023 results',
    ('CL', '2008-01-31'): 'plausible: new programme with Q4 2007 results',
    ('GM', '2023-11-29'): 'right: $10 billion buyback (with an accelerated repurchase), Nov 29, 2023',
    ('AAPL', '2020-04-30'): 'right: +$50 billion with Q2 FY2020 results',
    ('APD', '2017-06-05'): 'unclear: an 8-K with items 2.02/8.01 in June; cannot confirm',
    ('APTV', '2016-04-13'): 'plausible: new programme, April 2016',
    ('FITB', '2018-02-27'): 'unclear: may be an accelerated repurchase under an existing programme',
}


def main():
    p = common.HERE + 'hand_check_sample.csv'
    h = pd.read_csv(p, dtype=str)
    h['verdict'] = [V.get((t, d), '') for t, d in zip(h['ticker'], h['file_date'])]
    h.to_csv(p, index=False)
    for t in ('S', 'B'):
        v = h.loc[h['type'] == t, 'verdict'].str.split(':').str[0]
        print(t, v.value_counts().to_dict())


if __name__ == '__main__':
    main()
