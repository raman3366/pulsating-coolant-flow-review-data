#!/usr/bin/env python3
"""manuscript/ref_lookup.csv: one row per DOI-verified refs.bib key, used to resolve reference numbers and DOIs
(record id, list number, year, first author, title, venue, screening decision, full-text status, abstract).
Only keys in this file may be cited. Run: python3 -I scripts/make_ref_lookup.py"""
import csv, os, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
v = [x for x in csv.DictReader(open(P('refs_verification.csv'))) if x['status'] == 'verified' and x['bibkey']]
rec = {x['rid']: x for x in csv.DictReader(open(P('screening', 'records.csv')))}
scr = {x['rid']: x for x in csv.DictReader(open(P('screening', 'screening.csv')))}
man = {x['rid']: x['no'] for x in csv.DictReader(open(P('fulltext_manual.csv')))}
ft = {x['rid']: x for x in csv.DictReader(open(P('extraction_studies.csv')))}
ab = {x['rid']: x for x in csv.DictReader(open(P('extraction', 'abstract_only.csv')))}
NEED = {x['rid']: x for x in csv.DictReader(open(P('fulltext_needed.csv')))}
need = set(NEED)
mf = {x['rid'] for x in csv.DictReader(open(P('fulltext', 'manifest.csv')))}
bib = open(P('refs.bib')).read()
bibkeys = set(re.findall(r'^@\w+\{([^,]+),', bib, re.M))
rows = []
for x in v:
    r, k = x['rid'], x['bibkey']
    if k not in bibkeys:
        continue
    R = rec.get(r, {})
    if r in ft:
        st = ft[r]['decision'] + (('; ' + ft[r]['exclusion_code']) if ft[r].get('exclusion_code') else '')
    elif r in ab:
        st = 'not retrieved; abstract only (' + ab[r]['extractor_decision'] + ')'
    elif r in need and NEED[r]['category'] == 'key_review':
        st = 'key review (full text held)' if r in mf else 'key review (not retrieved)'
    elif r in need and r not in mf:
        st = 'not retrieved'
    elif r in need:
        st = 'full text held, not yet assessed'
    else:
        st = 'background (not a primary study of this review)'
    rows.append({'bibkey': k, 'rid': r, 'list_no': man.get(r, ''), 'doi': x['doi'], 'year': x['year_doi'] or x['year_record'],
                 'first_author': x['first_author_doi'] or x['first_author_record'], 'title': x['title_record'],
                 'venue': x['venue_doi'] or R.get('venue', ''), 'screening': scr.get(r, {}).get('final_decision', 'other source'),
                 'fulltext_status': st, 'abstract': (R.get('abstract') or '')[:1500]})
for k, t, y, a in [('page2021prisma', 'The PRISMA 2020 statement: an updated guideline for reporting systematic reviews', 2021, 'Page'),
                   ('roache1994perspective', 'Perspective: A Method for Uniform Reporting of Grid Refinement Studies', 1994, 'Roache'),
                   ('weller1998tensorial', 'A tensorial approach to computational continuum mechanics using object-oriented techniques', 1998, 'Weller')]:
    if k in bibkeys and k not in {r['bibkey'] for r in rows}:
        doi = re.search(r'@\w+\{' + k + r',.*?DOI=\{([^}]*)\}', bib, re.S | re.I).group(1)
        rows.append({'bibkey': k, 'rid': '', 'list_no': '', 'doi': doi, 'year': y, 'first_author': a, 'title': t, 'venue': '',
                     'screening': 'method reference', 'fulltext_status': 'method reference', 'abstract': ''})
with open(P('manuscript', 'ref_lookup.csv'), 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print(len(rows), 'keys ->', P('manuscript', 'ref_lookup.csv'))
