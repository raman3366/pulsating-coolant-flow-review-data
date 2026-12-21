#!/usr/bin/env python3
"""Rewrite the retrieval, eligibility and included rows of prisma_counts.csv from the data (fulltext_needed.csv,
extraction_studies.csv, screening/fulltext_eligibility.csv, extraction/abstract_only.csv, extraction/study_groups.csv).
Database/citation route and other sources (author-supplied papers not in the search records) are kept apart, as
PRISMA 2020 asks. R2098 is a duplicate record of R0625 assessed in S2 and excluded as FT5 (not a row of
extraction_studies.csv). Run: python3 -I scripts/prisma_fulltext.py"""
import csv, os, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
rows = [r for r in csv.DictReader(open(P('prisma_counts.csv'))) if r['stage'] not in ('retrieval', 'eligibility', 'included', 'other sources')]
N = list(csv.DictReader(open(P('fulltext_needed.csv'))))
S = {s['rid']: s for s in csv.DictReader(open(P('extraction_studies.csv')))}
E = {e['rid']: e for e in csv.DictReader(open(P('screening', 'fulltext_eligibility.csv')))}
for r in S:
    S[r]['exclusion_code'] = E.get(r, {}).get('final_code', '')
sought = [n['rid'] for n in N if n['category'] not in ('key_review', 'other_source')]
other = [n['rid'] for n in N if n['category'] == 'other_source']
DUP_EXTRA = ['R2098']                                   # assessed, excluded FT5, not a row of extraction_studies.csv
assessed = [r for r in sought if r in S] + [r for r in DUP_EXTRA if r in sought]
not_ret = [r for r in sought if r not in assessed]
ab = {a['rid'] for a in csv.DictReader(open(P('extraction', 'abstract_only.csv')))}
codes = collections.Counter(S[r]['exclusion_code'] for r in assessed if r in S and S[r]['decision'] == 'exclude')
codes['FT5'] += len([r for r in DUP_EXTRA if r in sought])
LAB = {'FT1': 'coolant is air/gas only', 'FT2': 'coolant flow not time-varying', 'FT3': 'no battery/electronics framing',
       'FT4': 'no thermal outcome', 'FT5': 'same study as another report', 'FT6': 'not primary research',
       'FT7': 'two-phase or heat pipe only', 'FT9': 'other (pump side effect, method paper, no coolant model, fault study)'}
inc = [r for r in assessed if r in S and S[r]['decision'].startswith('include')]
G = {g['rid']: g['group'] for g in csv.DictReader(open(P('extraction', 'study_groups.csv')))}
add = lambda st, it, n, no='': rows.append({'stage': st, 'item': it, 'n': n, 'notes': no})
add('retrieval', 'reports sought for retrieval', len(sought), 'in scope after the scope decision (core, fallback, maybe); fulltext_needed.csv; key reviews tracked separately')
add('retrieval', 'reports not retrieved', len(not_ret), f'{sum(1 for r in not_ret if r in ab)} have an abstract (narrative use only, flagged); {sum(1 for r in not_ret if r not in ab)} have none')
add('eligibility', 'reports assessed for eligibility (full text)', len(assessed), 'extractor + independent checker per paper (screening/fulltext_eligibility.csv)')
add('eligibility', 'reports excluded', sum(codes.values()))
for k in sorted(codes):
    add('eligibility', f'  excluded, {k}: {LAB.get(k, k)}', codes[k], 'R2098 counted under FT5 (duplicate record of R0625)' if k == 'FT5' else '')
for r in other:
    s = S.get(r)
    add('other sources', f'report from another source ({r}, author-supplied, not in the search records): assessed', 1 if s else 0)
    if s and s['decision'] == 'exclude':
        add('other sources', f'  excluded, {s["exclusion_code"]}: {LAB.get(s["exclusion_code"], "")}', 1)
add('included', 'reports included', len(inc), 'extraction_studies.csv')
add('included', '  quantitative synthesis set (periodic, reciprocating, intermittent, jet)', sum(1 for r in inc if S[r]['decision'] == 'include_synthesis'))
add('included', '  controller-scheduled flow (separate section)', sum(1 for r in inc if S[r]['decision'] == 'include_scheduled'))
add('included', 'studies included (same-rig reports grouped; extraction/study_groups.csv)', len({G.get(r, r) for r in inc}))
with open(P('prisma_counts.csv'), 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=['stage', 'item', 'n', 'notes']); w.writeheader(); w.writerows(rows)
for r in rows[-14:]:
    print(r['stage'], '|', r['item'], '|', r['n'], '|', r['notes'][:80])
