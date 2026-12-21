#!/usr/bin/env python3
"""Merge search/records_*.jsonl and remove duplicates -> screening/records.csv.

Duplicate keys, in order: DOI; arXiv id; normalised title (+/- 1 year). Records of the same title with different
DOIs (preprint and journal versions, conference and journal) are merged into one record with doi_alt listed, and
flagged 'multi_doi' so screening can check they are the same study. Prints the PRISMA identification numbers.
Usage: python3 scripts/dedup.py [extra.jsonl ...]
"""
import csv, glob, json, os, re, sys
from collections import OrderedDict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def nt(s):
    s = re.sub(r'<[^>]+>', ' ', s or '').lower()
    return re.sub(r'[^a-z0-9]+', ' ', s).strip()

def main():
    files = sorted(glob.glob(os.path.join(ROOT, 'search', 'records_*.jsonl'))) + sys.argv[1:]
    raw = []
    for f in files:
        raw += [json.loads(l) for l in open(f) if l.strip()]
    by_src = {}
    for r in raw: by_src[r['source'] if r['qid'][:2] != 'OT' else r['qid']] = by_src.get(r['source'] if r['qid'][:2] != 'OT' else r['qid'], 0) + 1
    groups, key2g = [], {}
    def find(r):
        ks = []
        if r.get('doi'): ks.append('doi:' + r['doi'])
        if r.get('arxiv_id'): ks.append('ax:' + r['arxiv_id'].lower())
        t = nt(r.get('title'))
        if len(t) > 25:
            y = r.get('year') or 0
            ks += [f't:{t[:150]}:{yy}' for yy in (y - 1, y, y + 1)] if y else [f't:{t[:150]}:0']
        return ks
    for r in raw:
        if not (r.get('title') or '').strip(): continue
        ks = find(r)
        g = next((key2g[k] for k in ks if k in key2g), None)
        if g is None:
            g = len(groups); groups.append([])
        groups[g].append(r)
        for k in ks: key2g.setdefault(k, g)
    rows = []
    for i, g in enumerate(groups, 1):
        def pick(field, longest=False):
            vals = [x.get(field) for x in g if x.get(field) not in (None, '')]
            if not vals: return ''
            return max(vals, key=lambda v: len(str(v))) if longest else vals[0]
        dois = list(OrderedDict.fromkeys(x['doi'] for x in g if x.get('doi')))
        # prefer an OpenAlex record for bibliographic fields
        g.sort(key=lambda x: {'openalex': 0, 'crossref': 1, 'semanticscholar': 2, 'arxiv': 3}.get(x['source'], 4))
        jour = [d for d in dois if not d.startswith('10.48550')]
        rows.append({
            'rid': f'R{i:04d}', 'doi': (jour or dois or [''])[0], 'doi_alt': ' '.join(d for d in dois if d != (jour or dois or [''])[0]),
            'multi_doi': 'Y' if len(set(re.sub(r'\.v\d+$', '', d) for d in dois)) > 1 else '',
            'openalex_id': pick('openalex_id'), 's2_id': pick('s2_id'), 'arxiv_id': pick('arxiv_id'),
            'title': re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', g[0]['title'])).strip(), 'year': pick('year'),
            'venue': pick('venue'), 'pub_type': pick('pub_type'), 'first_author': pick('first_author'), 'authors': pick('authors'),
            'cited_by': max([x.get('cited_by') or 0 for x in g]), 'oa_url': pick('oa_url'),
            'sources': ';'.join(sorted({x['qid'] for x in g})), 'scopes': ';'.join(sorted({x['scope'] for x in g})),
            'abstract': re.sub(r'\s+', ' ', pick('abstract', longest=True)).strip(),
        })
    out = os.path.join(ROOT, 'screening', 'records.csv')
    with open(out, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    n_raw = sum(1 for r in raw if (r.get('title') or '').strip())
    print('identified by source:', json.dumps(by_src))
    print(f'identified total {len(raw)} (with title {n_raw}); after dedup {len(rows)}; duplicates removed {n_raw - len(rows)}')
    print('no abstract:', sum(1 for r in rows if not r['abstract']), '| multi_doi:', sum(1 for r in rows if r['multi_doi']))
    sc = {}
    for r in rows:
        for s in r['scopes'].split(';'): sc[s] = sc.get(s, 0) + 1
    print('records touching each scope:', sc)

if __name__ == '__main__':
    main()
