#!/usr/bin/env python3
"""S2: fill missing abstracts of the full-text list (fulltext_needed.csv) from OpenAlex (abstract_inverted_index)
and Crossref (JATS abstract). Updates screening/records.csv (abstract, abstract_source = openalex | crossref).
Raw responses: search/raw/ABS2-OPENALEX_*.json, ABS2-CROSSREF.json. The OpenAlex key is read from its file and
never printed. Run: python3 -I scripts/fill_abstracts2.py
"""
import csv, html, json, os, re, time, urllib.parse
import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, 'search', 'raw')
UA = {'User-Agent': 'R024-review-scoping/0.1 (python-requests; literature review)'}
REC = os.path.join(ROOT, 'screening', 'records.csv')
rows = list(csv.DictReader(open(REC)))
byrid = {r['rid']: r for r in rows}
need = [r for r in csv.DictReader(open(os.path.join(ROOT, 'fulltext_needed.csv')))]
todo = [byrid[r['rid']] for r in need if r['rid'] in byrid and len(byrid[r['rid']].get('abstract') or '') < 100
        and byrid[r['rid']].get('doi')]
print('missing abstracts with a DOI:', len(todo))
nd = lambda d: re.sub(r'^https?://(dx\.)?doi\.org/', '', (d or '').lower())

key = open('openalex_api_key.txt').read().strip()
got = {}
dois = [nd(r['doi']) for r in todo]
for i in range(0, len(dois), 40):
    q = requests.get('https://api.openalex.org/works', headers=UA, timeout=60,
                     params={'filter': 'doi:' + '|'.join(dois[i:i + 40]), 'per-page': 50, 'api_key': key,
                             'select': 'doi,abstract_inverted_index'})
    if q.status_code != 200:
        print('OpenAlex HTTP', q.status_code); continue
    d = q.json(); json.dump(d, open(os.path.join(RAW, f'ABS2-OPENALEX_{i // 40 + 1:03d}.json'), 'w'))
    for w in d['results']:
        inv = w.get('abstract_inverted_index')
        if inv:
            pos = sorted((p, t) for t, ps in inv.items() for p in ps)
            got[nd(w['doi'])] = (' '.join(t for _, t in pos), 'openalex')
    time.sleep(0.3)
raw = {}
for r in todo:
    d = nd(r['doi'])
    if d in got:
        continue
    q = requests.get('https://api.crossref.org/works/' + urllib.parse.quote(d), headers=UA, timeout=60)
    if q.status_code == 200:
        a = q.json()['message'].get('abstract')
        raw[d] = a
        if a:
            txt = ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', a)).split())
            txt = re.sub(r'^(Abstract|ABSTRACT)\s*', '', txt)
            if len(txt) > 80:
                got[d] = (txt, 'crossref')
    time.sleep(0.25)
json.dump(raw, open(os.path.join(RAW, 'ABS2-CROSSREF.json'), 'w'))
n = 0
for r in todo:
    d = nd(r['doi'])
    if d in got:
        r['abstract'], r['abstract_source'] = got[d]; n += 1
with open(REC, 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
print('filled:', n, {s: sum(1 for v in got.values() if v[1] == s) for s in ('openalex', 'crossref')},
      '| still missing:', len(todo) - n)
