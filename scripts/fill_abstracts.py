#!/usr/bin/env python3
"""Fill missing abstracts in screening/records.csv from Semantic Scholar /paper/batch (by DOI, then arXiv id).
Raw responses go to search/raw/ABS-S2_*.json. Adds column abstract_source (search | s2-batch | none)."""
import csv, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from search_apis import S, RAW, ROOT
p = os.path.join(ROOT, 'screening', 'records.csv')
rows = list(csv.DictReader(open(p)))
for r in rows: r.setdefault('abstract_source', 'search' if r['abstract'] else 'none')
need = [r for r in rows if not r['abstract'] and (r['doi'] or r['arxiv_id'])]
ids = [('DOI:' + r['doi']) if r['doi'] else ('ARXIV:' + r['arxiv_id']) for r in need]
print('missing abstracts with an id:', len(need))
got = 0
for i in range(0, len(ids), 400):
    chunk = ids[i:i + 400]
    for k in range(10):
        resp = S.post('https://api.semanticscholar.org/graph/v1/paper/batch', params={'fields': 'title,abstract,externalIds'}, json={'ids': chunk}, timeout=120)
        if resp.status_code == 200: break
        print('  HTTP', resp.status_code, 'retry'); time.sleep(5 * (k + 1))
    data = resp.json(); json.dump(data, open(os.path.join(RAW, f'ABS-S2_{i // 400 + 1:03d}.json'), 'w'))
    for r, d in zip(need[i:i + 400], data):
        if d and d.get('abstract'):
            r['abstract'] = ' '.join(d['abstract'].split()); r['abstract_source'] = 's2-batch'; got += 1
    time.sleep(2)
print('filled:', got, '| still missing:', sum(1 for r in rows if not r['abstract']))
cols = list(rows[0].keys())
with open(p, 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rows)
