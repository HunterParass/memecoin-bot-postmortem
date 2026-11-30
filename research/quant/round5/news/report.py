"""results.json -> the markdown tables in RESULTS.md (printed).

    python -I report.py results.json
"""
import json
import sys

PATH = [-600, -300, -60, -10, 5, 10, 30, 60, 120, 300, 900, 3600]
CELLS = [(d, h) for d in (30, 60, 300) for h in (300, 900, 3600)]


def pc(x, nd=2):
    return '-' if x is None or x != x else f'{100 * x:+.{nd}f}'


def pv(p):
    if p is None or p != p:
        return '-'
    return f'{p:.4f}' if p >= 0.0001 else '<0.0001'


def lab_offset(x):
    if abs(x) >= 60:
        return f'{x // 60:+d} min'
    return f'{x:+d} s'


def cell_name(d, h):
    return f'buy{d}s_sell{h // 60}m'


def cell_label(d, h):
    dl = f'{d} s' if d < 60 else (f'{d // 60} min' if d % 60 == 0 and d > 60 else f'{d} s')
    return f'{dl} -> {h // 60} min'


def main():
    r = json.load(open(sys.argv[1]))
    S = r['sets']
    print('## Meta\n')
    print('```')
    print(json.dumps(r['meta'], indent=1)[:3000])
    print('```\n')

    print('### The path: price vs the price at the post (gross %, all years)\n')
    hdr = '| Time from post | ' + ' | '.join(f'{k} mean (90%) | median | null A' for k in
                                             ['Pooled', 'DOGE', 'BTC', 'GOVDOGE']) + ' |'
    print(hdr)
    print('|' + '---|' * (1 + 12))
    for x in PATH:
        row = [lab_offset(x)]
        for k in ['pooled', 'DOGE', 'BTC', 'GOVDOGE']:
            b = S[k]['all']
            s = b['path'][str(x)]
            row += [f"{pc(s['mean'])} ({pc(s['lo'])} to {pc(s['hi'])})", pc(s['median']), pc(b['path_nullA'][str(x)])]
        print('| ' + ' | '.join(row) + ' |')
    print('\nn: ' + ', '.join(f"{k} {S[k]['all']['n']} events on {S[k]['all']['days']} days"
                              for k in ['pooled', 'DOGE', 'BTC', 'GOVDOGE']) + '\n')

    print('### How fast: share of the 5-minute move done by +5 s, +30 s, +60 s (ratio of means, 90%)\n')
    print('| Set | Events | n | 5-min move (mean) | by +5 s | by +30 s | by +60 s |')
    print('|---|---|---|---|---|---|---|')
    for k in ['pooled', 'DOGE', 'BTC']:
        for lab, name in [('all', 'all'), ('up5m', '5-min move up'), ('clear', 'clear jumps')]:
            sp = S[k]['all']['speed'].get(lab)
            if not sp:
                continue
            cells = [f"{sp[x]['ratio'] * 100:.0f}% ({sp[x]['lo'] * 100:.0f} to {sp[x]['hi'] * 100:.0f})"
                     for x in ['5', '30', '60']]
            print(f"| {k} | {name} | {sp['5']['n']} | {pc(sp['5']['mean_b'])} | " + ' | '.join(cells) + ' |')
    print('\nBy period (all events): share of the 5-minute move done by +5 s / +30 s / +60 s\n')
    print('| Set | Period | n | +5 s move | +30 s move | 5-min move | by +5 s | by +30 s | by +60 s |')
    print('|---|---|---|---|---|---|---|---|---|')
    for k in ['pooled', 'DOGE', 'BTC']:
        for per in ['discovery', 'holdout']:
            sp = S[k][per].get('speed', {}).get('all')
            if not sp:
                continue
            print(f"| {k} | {per} | {sp['5']['n']} | {pc(sp['5']['mean_a'])} | {pc(sp['30']['mean_a'])} | "
                  f"{pc(sp['5']['mean_b'])} | " + ' | '.join(
                      f"{sp[x]['ratio'] * 100:.0f}% ({sp[x]['lo'] * 100:.0f} to {sp[x]['hi'] * 100:.0f})"
                      for x in ['5', '30', '60']) + ' |')
    h = r['half_time_clear']
    print(f"\nClear jumps (all events, the placebo included): median seconds to reach half the 5-minute move "
          f"{h['median']:.0f}; reached by 5 s on {100 * h['share_by5']:.0f}%, by 30 s on {100 * h['share_by30']:.0f}% "
          f"(n {h['n']})\n")

    for k in ['pooled', 'DOGE', 'BTC', 'GOVDOGE', 'ETH', 'SHIB']:
        b = S[k]['all']
        if b.get('n', 0) == 0:
            continue
        print(f"### The follower, {k} (all years; net %, costs 0.30% a round trip)\n")
        print('| Buy -> sale | n | Mean (90%) | Median | W/o top 1% | Lost | P(mean<=0) | Null A | Lift A (90%) | '
              'P(A) | Lift B | P(B) | Stress mean |')
        print('|---|---|---|---|---|---|---|---|---|---|---|---|---|')
        for d, hh in [(5, 300), (5, 900), (5, 3600)] + CELLS:
            f = b['follower'][cell_name(d, hh)]
            n, la, lb, st = f['net'], f['liftA'], f['liftB'], f['stress']
            ref = ' (ref)' if d == 5 else ''
            print(f"| {cell_label(d, hh)}{ref} | {n['n']} | {pc(n['mean'])} ({pc(n['lo'])} to {pc(n['hi'])}) | "
                  f"{pc(n['median'])} | {pc(n['trim'])} | {n['lose'] * 100:.0f}% | {n['p_le0']:.3f} | "
                  f"{pc(la.get('null_mean'))} | {pc(la.get('lift'))} ({pc(la.get('lo'))} to {pc(la.get('hi'))}) | "
                  f"{pv(la.get('p'))} | {pc(lb.get('lift'))} | {pv(lb.get('p'))} | {pc(st['mean'])} |")
        ins = b['insider']
        print(f"\nInsider (buy 1 min before, sell 5 min after): mean {pc(ins['net']['mean'])} "
              f"({pc(ins['net']['lo'])} to {pc(ins['net']['hi'])}), median {pc(ins['net']['median'])}, "
              f"lift A {pc(ins['liftA'].get('lift'))}, P(A) {pv(ins['liftA'].get('p'))}\n")
        for per in ['discovery', 'holdout']:
            bb = S[k][per]
            if bb.get('n', 0) == 0:
                continue
            f = bb['follower'][cell_name(30, 300)]
            f2 = bb['follower'][cell_name(5, 300)]
            print(f"- {per}: {bb['n']} events; 5 s -> 5 min {pc(f2['net']['mean'])}; 30 s -> 5 min mean "
                  f"{pc(f['net']['mean'])} ({pc(f['net']['lo'])} to {pc(f['net']['hi'])}), lift A "
                  f"{pc(f['liftA'].get('lift'))}, P(A) {pv(f['liftA'].get('p'))}; 5-min move from the post "
                  f"{pc(bb['path']['300']['mean'])}, +30 s {pc(bb['path']['30']['mean'])}")
        print()

    print('### The follower by period (net %): discovery 2017-2021 vs holdout 2022 - May 2025\n')
    print('| Set | Buy -> sale | Disc. n | Disc. mean (90%) | median | w/o top 1% | lost | P(mean<=0) | '
          'Hold. n | Hold. mean (90%) | median | w/o top 1% | lost | P(mean<=0) |')
    print('|---|---|---|---|---|---|---|---|---|---|---|---|---|---|')
    for k in ['pooled', 'DOGE']:
        for d, hh in [(5, 300)] + CELLS:
            row = [k, cell_label(d, hh) + (' (ref)' if d == 5 else '')]
            for per in ['discovery', 'holdout']:
                n = S[k][per]['follower'][cell_name(d, hh)]['net']
                row += [str(n['n']), f"{pc(n['mean'])} ({pc(n['lo'])} to {pc(n['hi'])})", pc(n['median']),
                        pc(n['trim']), f"{n['lose'] * 100:.0f}%", f"{n['p_le0']:.3f}"]
            print('| ' + ' | '.join(row) + ' |')
    print()
    print('Before the post, by period (gross %, mean (median); null A mean):\n')
    print('| Set | Period | 10 min before | null A | 60 min before | null A | insider 1 min before -> 5 min after (net) |')
    print('|---|---|---|---|---|---|---|')
    for k in ['pooled', 'DOGE']:
        for per in ['discovery', 'holdout']:
            p_ = S[k][per]['pre']
            ins = S[k][per]['insider']['net']
            print(f"| {k} | {per} | {pc(p_['pre10']['event']['mean'])} ({pc(p_['pre10']['event']['median'])}) | "
                  f"{pc(p_['pre10']['nullA'])} | {pc(p_['pre60']['event']['mean'])} "
                  f"({pc(p_['pre60']['event']['median'])}) | {pc(p_['pre60']['nullA'])} | {pc(ins['mean'])} "
                  f"({pc(ins['median'])}) |")
    print()
    fade = r['filters']['F3_jump']['kept']
    print('F3 fade (a short on the jump side), net % by period:\n')
    print('| Buy -> sale | Disc. n | mean | Hold. n | mean (90%) | median | P(mean<=0) |')
    print('|---|---|---|---|---|---|---|')
    for d, hh in CELLS:
        a_ = fade['discovery']['cells'][cell_name(d, hh)]['fade']['net']
        b_ = fade['holdout']['cells'][cell_name(d, hh)]['fade']['net']
        print(f"| {cell_label(d, hh)} | {a_['n']} | {pc(a_['mean'])} | {b_['n']} | {pc(b_['mean'])} ({pc(b_['lo'])} "
              f"to {pc(b_['hi'])}) | {pc(b_['median'])} | {b_['p_le0']:.3f} |")
    print()

    print('### The move already under way (gross %)\n')
    print('| Set | 10 min before: events mean (median) | null A | null B | 60 min before: events mean (median) | '
          'null A |')
    print('|---|---|---|---|---|---|')
    for k in ['pooled', 'DOGE', 'BTC', 'GOVDOGE']:
        p = S[k]['all']['pre']
        print(f"| {k} | {pc(p['pre10']['event']['mean'])} ({pc(p['pre10']['event']['median'])}) | "
              f"{pc(p['pre10']['nullA'])} | {pc(p['pre10']['nullB'])} | {pc(p['pre60']['event']['mean'])} "
              f"({pc(p['pre60']['event']['median'])}) | {pc(p['pre60']['nullA'])} |")
    print()

    print('### Verdict on the follower (bar P < %.4f)\n' % r['verdict_follower']['bar'])
    print('| Set | Cell | n | Mean | P(mean<=0) | Lift A | P(A) | W/o top 1% | Passes |')
    print('|---|---|---|---|---|---|---|---|---|')
    for v in r['verdict_follower']['rows']:
        print(f"| {v['set']} | {v['cell']} | {v['n']} | {pc(v['mean'])} | {v['p_le0']:.3f} | {pc(v['liftA'])} | "
              f"{pv(v['pA'])} | {pc(v['trim'])} | {'yes' if v['passes'] else 'no'} |")
    print()

    print('### Filters (pooled coin events): buy 30 s -> sell 5 min\n')
    print('| Filter | Side | Discovery n | mean | lift A | P(A) | Holdout n | mean | '
          'lift A | P(A) | All n | mean | lift A |')
    print('|---|---|---|---|---|---|---|---|---|---|---|---|---|')
    for fname, sides in r['filters'].items():
        for side in ['kept', 'other']:
            per = sides[side]
            c = cell_name(30, 300)
            dd, ho, al = per['discovery']['cells'][c], per['holdout']['cells'][c], per['all']['cells'][c]
            print(f"| {fname} | {side} | {per['discovery']['n']} | {pc(dd['net'].get('mean'))} | "
                  f"{pc(dd['liftA'].get('lift'))} | {pv(dd['liftA'].get('p'))} | "
                  f"{per['holdout']['n']} | {pc(ho['net'].get('mean'))} | {pc(ho['liftA'].get('lift'))} | "
                  f"{pv(ho['liftA'].get('p'))} | {per['all']['n']} | {pc(al['net'].get('mean'))} | "
                  f"{pc(al['liftA'].get('lift'))} |")
    fade = r['filters']['F3_jump']['kept']
    print('\nF3 fade (short the jump), discovery / holdout / all, 30 s -> 5 min: ' + ' / '.join(
        f"{pc(fade[p]['cells'][cell_name(30, 300)]['fade']['net'].get('mean'))} "
        f"(P(A) {pv(fade[p]['cells'][cell_name(30, 300)]['fade']['liftA'].get('p'))})"
        for p in ['discovery', 'holdout', 'all'] if 'fade' in fade[p]['cells'][cell_name(30, 300)]))
    qs = r['qualifiers']
    print(f"\nQualifiers on discovery (P(A) < {0.05 / 99:.5f}, mean > 0, w/o top 1% > 0, 20+ events): {len(qs)}; "
          f"holdout mean > 0: {sum(1 for q in qs if (q['holdout']['mean'] or 0) > 0)}; "
          f"holds (holdout P(A) < {0.05 / max(len(qs), 1):.5f} and mean > 0): {sum(q['holds'] for q in qs)}\n")
    print('| Filter | Side | Cell | Holdout n | Mean (90%) | Median | W/o top 1% | P(mean<=0) | Lift A (90%) | P(A) | '
          'Holds |')
    print('|---|---|---|---|---|---|---|---|---|---|---|')
    for q in qs:
        if not ((q['holdout']['mean'] or 0) > 0 or q['holds']):
            continue
        c = r['filters'][q['filter']][q['side']]['holdout']['cells'][q['cell']]
        if q['kind'] == 'fade':
            c = c['fade']
        n, la = c['net'], c['liftA']
        print(f"| {q['filter']} | {q['side']} | {q['cell']} | {n['n']} | {pc(n['mean'])} ({pc(n['lo'])} to "
              f"{pc(n['hi'])}) | {pc(n['median'])} | {pc(n['trim'])} | {n['p_le0']:.3f} | {pc(la['lift'])} "
              f"({pc(la['lo'])} to {pc(la['hi'])}) | {pv(la['p'])} | {'yes' if q['holds'] else 'no'} |")
    print()

    print('### Over the years (buy 30 s -> sell 5 min)\n')
    print('| Set | Year | Events | 5-min move mean (median) | mean abs 5-min move | null A abs | +5 s move | '
          'share by +5 s | share by +30 s | Bot 5 s -> 5 min | Follower 30 s -> 5 min (90%) | Lift A | P(A) |')
    print('|---|---|---|---|---|---|---|---|---|---|---|---|---|')
    for k in ['pooled', 'DOGE']:
        for y, row in r['years'][k].items():
            sh, s5 = row.get('share30'), row.get('share5')
            print(f"| {k} | {y} | {row['n']} | {pc(row['r300']['mean'])} ({pc(row['r300']['median'])}) | "
                  f"{pc(row['absr300'])} | {pc(row['nullA_abs300'])} | {pc(row['r5'])} | "
                  f"{(str(round(s5['ratio'] * 100)) + '%') if s5 else '-'} | "
                  f"{(str(round(sh['ratio'] * 100)) + '%') if sh else '-'} | {pc(row['net5']['mean'])} | "
                  f"{pc(row['net']['mean'])} ({pc(row['net']['lo'])} to {pc(row['net']['hi'])}) | "
                  f"{pc(row['liftA'].get('lift'))} | {pv(row['liftA'].get('p'))} |")


if __name__ == '__main__':
    main()
