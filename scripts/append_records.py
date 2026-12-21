#!/usr/bin/env python3
"""Append new (already deduplicated) snowball records to screening/records.csv with new rids, and write
screening batch files for them.  Usage: python3 scripts/append_records.py search/records_snowball1.jsonl ROUND NBATCH"""
import csv, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def main():
    src, round_, nb = sys.argv[1], sys.argv[2], int(sys.argv[3])
    p = os.path.join(ROOT, 'screening', 'records.csv')
    rows = list(csv.DictReader(open(p))); cols = list(rows[0].keys())
    have = {r['openalex_id'] for r in rows if r['openalex_id']} | {r['doi'] for r in rows if r['doi']} | {d for r in rows for d in r['doi_alt'].split()}
    nt = lambda t: re.sub(r'[^a-z0-9]+', ' ', (t or '').lower()).strip()[:150]
    by_key = {}
    for r in rows:
        for k in [r['openalex_id'], r['doi'], nt(r['title'])] + r['doi_alt'].split():
            if k: by_key.setdefault(k, r)
    nxt = max(int(r['rid'][1:]) for r in rows) + 1
    new = []
    for l in open(src):
        x = json.loads(l)
        old = next((by_key[k] for k in (x.get('openalex_id'), x.get('doi'), nt(x.get('title'))) if k and k in by_key), None)
        if old is not None:   # already known: record the extra source only
            if x['qid'] not in old['sources'].split(';'): old['sources'] = ';'.join(sorted(set(old['sources'].split(';')) | {x['qid']}))
            if x.get('scope') and x['scope'] not in old['scopes'].split(';'): old['scopes'] = ';'.join(sorted(set(old['scopes'].split(';')) | {x['scope']}))
            continue
        r = {c: '' for c in cols}
        r.update({'rid': f'R{nxt:04d}', 'doi': x.get('doi', ''), 'openalex_id': x.get('openalex_id', ''), 'title': re.sub(r'\s+', ' ', x.get('title') or '').strip(),
                  'year': x.get('year') or '', 'venue': x.get('venue', ''), 'pub_type': x.get('pub_type', ''), 'first_author': x.get('first_author', ''),
                  'authors': x.get('authors', ''), 'cited_by': x.get('cited_by') or 0, 'oa_url': x.get('oa_url', ''), 'sources': x['qid'],
                  'scopes': x.get('scope') or 'snowball', 'abstract': re.sub(r'\s+', ' ', x.get('abstract') or '').strip(),
                  'abstract_source': 'search' if x.get('abstract') else 'none'})
        new.append(r); nxt += 1
        for k in (r['openalex_id'], r['doi'], nt(r['title'])):
            if k: by_key[k] = r
    with open(p, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rows + new)
    os.makedirs(os.path.join(ROOT, 'screening', 'work'), exist_ok=True)
    for b in range(nb):
        with open(os.path.join(ROOT, 'screening', 'work', f'sb{round_}_batch_{b + 1:02d}.jsonl'), 'w') as f:
            for r in new[b::nb]:
                ab = r['abstract']; ab = ab[:900] + ' […]' if len(ab) > 900 else ab
                f.write(json.dumps({'rid': r['rid'], 'title': r['title'], 'year': r['year'], 'venue': r['venue'], 'type': r['pub_type'],
                                    'abstract': ab or '(no abstract)'}, ensure_ascii=False) + '\n')
    print(f'appended {len(new)} records ({new[0]["rid"] if new else "-"}..{new[-1]["rid"] if new else "-"}) in {nb} batches')

if __name__ == '__main__':
    main()
