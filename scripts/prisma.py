#!/usr/bin/env python3
"""PRISMA 2020 counts from search/query_log.csv, screening/records.csv and screening/screening.csv -> prisma_counts.csv."""
import csv, os
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def main():
    log = list(csv.DictReader(open(os.path.join(ROOT, 'search', 'query_log.csv'))))
    recs = list(csv.DictReader(open(os.path.join(ROOT, 'screening', 'records.csv'))))
    scr = list(csv.DictReader(open(os.path.join(ROOT, 'screening', 'screening.csv'))))
    out = []
    def add(stage, item, n, notes=''): out.append({'stage': stage, 'item': item, 'n': n, 'notes': notes})
    db = Counter(); other = Counter(); sb_total = Counter(); sb_auto = 0; sb_dup = 0
    for r in log:
        s = r['source']
        if s.startswith('OpenAlex snowball'):
            tot = int(r['retrieved']); sb_total[s] += tot
            note = r['notes']
            dup = int(note.split('duplicates of known records: ')[1].split(';')[0]); auto = int(note.split('(no unsteady-flow term): ')[1].split(';')[0])
            sb_dup += dup; sb_auto += auto
        elif s.startswith('Other'):
            other[s] += int(r['kept'])
        else:
            db[s] += int(r['kept'])
    n_db, n_other = sum(db.values()), sum(other.values())
    for s, n in sorted(db.items()): add('identification', f'database: {s}', n)
    add('identification', 'database records, total', n_db)
    for s, n in sorted(other.items()): add('identification', f'other method: {s.replace("Other: ", "")}', n)
    for s, n in sorted(sb_total.items()): add('identification', f'other method: citation searching ({s.replace("OpenAlex snowball ", "")})', n)
    n_search_unique = sum(1 for r in recs if 'snowball' not in r['scopes'])
    add('removed before screening', 'duplicates (database + other lists)', n_db + n_other - n_search_unique)
    add('removed before screening', 'duplicates (citation searching vs. known records)', sb_dup)
    add('removed before screening', 'marked ineligible by automation (citation searching, no unsteady-flow term)', sb_auto, 'listed in search/snowball*_auto_excluded.csv')
    add('screening', 'records screened (title/abstract)', len(scr))
    fd = Counter(r['final_decision'] for r in scr)
    add('screening', 'records excluded', fd.get('exclude', 0))
    for k, n in sorted(Counter(r['final_reason'] for r in scr if r['final_decision'] == 'exclude').items()):
        add('screening', f'  excluded, reason {k or "unspecified"}', n)
    for k in ['core', 'fallback', 'mechanism', 'context_review', 'context_immersion', 'context_other', 'maybe', 'pending']:
        add('screening', f'passed to full-text stage: {k}' if k not in ('maybe', 'pending') else f'undecided: {k}', fd.get(k, 0))
    dual = [r for r in scr if r.get('decision_2')]
    if dual:
        agree = sum(1 for r in dual if r['decision_2'] == r['decision_1'])
        add('screening', 'dual-screened records (blind second screener)', len(dual), f'raw agreement {agree}/{len(dual)}')
    add('retrieval', 'reports sought for retrieval', '', 'session S2')
    add('eligibility', 'reports assessed for eligibility (full text)', '', 'session S2')
    add('included', 'studies included', '', 'session S2')
    with open(os.path.join(ROOT, 'prisma_counts.csv'), 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['stage', 'item', 'n', 'notes']); w.writeheader(); w.writerows(out)
    for r in out: print(f"{r['stage']:<26} {r['item']:<78} {r['n']!s:>6}  {r['notes']}")

if __name__ == '__main__':
    main()
