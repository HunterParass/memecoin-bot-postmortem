"""Step 7 (context, no verdict): the Yahoo sample (NYSE members' drop gap back to 2001, their V1/V2 results for
2017 - Nov 2026, five other income ETFs captured vs held). Writes context.json.

Usage: nice -n 10 python -I context.py
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import score  # noqa: E402


def main():
    P = score.Panel()
    i_score = P.di[score.SCORE_FROM]
    months = sorted({P.days[i][:7] for i in range(i_score, P.n)})
    out = score.yahoo_sample(P, {m: i for i, m in enumerate(months)})
    json.dump(out, open(score.common.HERE + 'context.json', 'w'), indent=1, default=float)
    print(json.dumps(out, indent=1, default=float)[:3000])


if __name__ == '__main__':
    main()
