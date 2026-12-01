"""The named activist list's public source: English Wikipedia articles as they stood on Dec 31, 2016 (PLAN.md 3b).

Usage: fetch_wiki.py  -> raw revisions in the scratch folder (wikipedia/), and wiki_check.csv: for each article, the
revision used, its time, whether it existed then and whether its text uses the word "activist"/"activism".
One request every 30 s (Wikipedia answers 429 to quicker scripts). Reads no price.
"""
import csv
import json
import os
import re
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
import common  # noqa: E402

ASOF = '2016-12-31T23:59:59Z'
# (role, article title). "list": the source list itself; "person": named in its "Notable activist investors" list;
# "firm": a firm named in the list article or a firm commonly described as an activist hedge fund, kept only if its
# own article (as of ASOF) calls it an activist.
ARTICLES = [('list', 'Shareholder activism')] + [('person', t) for t in [
    'Carl Icahn', 'Nelson Peltz', 'Bill Ackman', 'Daniel Loeb', 'Ralph V. Whitworth',
    'Kirk Kerkorian', 'Warren Lichtenstein', 'T. Boone Pickens', 'Phillip Goldstein', 'Guy Wyser-Pratte',
    'D. Kyle Cerminara']] + [('firm', t) for t in [
        'Icahn Enterprises', 'Trian Fund Management', 'Pershing Square Capital Management', 'Third Point Management',
        'Jana Partners', 'Relational Investors', 'Steel Partners', 'Elliott Management Corporation', 'Starboard Value',
        'ValueAct Capital', 'Corvex Management', 'Sachem Head Capital Management', 'Engaged Capital',
        'Land & Buildings', 'Marcato Capital Management', 'Barington Capital Group',
        "The Children's Investment Fund Management", 'Cevian Capital', 'Biglari Holdings', 'GAMCO Investors',
        'Harbinger Capital', 'Pirate Capital', 'Clinton Group', 'Sandell Asset Management', 'Legion Partners',
        'Blue Harbour Group', 'Greenlight Capital', 'Glenview Capital Management', 'Lone Star Value']]


def main():
    out = []
    for role, title in ARTICLES:
        fn = common.raw('wikipedia', ASOF[:10] + '_' + re.sub(r'[^A-Za-z0-9]+', '_', title) + '.json.gz')
        if not os.path.exists(fn):
            url = ('https://en.wikipedia.org/w/api.php?action=query&prop=revisions&redirects=1&rvlimit=1&rvdir=older'
                   '&rvprop=ids|timestamp|content&rvslots=main&format=json&rvstart=' + ASOF +
                   '&titles=' + urllib.parse.quote(title))
            code, body = common.get(url, 'wiki', 30.0, tries=1)
            if code != 200 or not body.startswith(b'{'):
                print('FAIL', title, code, flush=True)
                out.append({'role': role, 'title': title, 'resolved_title': '', 'revid': '', 'timestamp': '',
                            'existed': 'not fetched (HTTP %s)' % code, 'says_activist': ''})
                continue
            common.save_gz(fn, body)
        d = common.load_gz_json(fn)['query']
        page = list(d['pages'].values())[0]
        revs = page.get('revisions') or []
        text = revs[0]['slots']['main']['*'] if revs else ''
        redirect = text.lower().startswith('#redirect')
        out.append({'role': role, 'title': title, 'resolved_title': page.get('title', ''),
                    'revid': revs[0]['revid'] if revs else '', 'timestamp': revs[0]['timestamp'] if revs else '',
                    'existed': int(bool(revs) and not redirect),
                    'says_activist': int(bool(re.search(r'activis[tm]', text, re.I)) and not redirect)})
        print(out[-1], flush=True)
    with open(common.HERE + 'wiki_check.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
        w.writeheader()
        w.writerows(out)
    # The source list itself: the names under "Notable activist investors"
    d = common.load_gz_json(common.raw('wikipedia', ASOF[:10] + '_Shareholder_activism.json.gz'))['query']
    text = list(d['pages'].values())[0]['revisions'][0]['slots']['main']['*']
    seg = text[text.find('Notable activist investors'):]
    seg = seg[:seg.find('\n\n', seg.find('* '))]
    names = re.findall(r'^\* \[\[([^\]|]+)(?:\|[^\]]*)?\]\]', seg, re.M)
    json.dump({'revision_list': names}, open(common.raw('wikipedia', 'list_names.json'), 'w'))
    print('list names', names)


if __name__ == '__main__':
    main()
