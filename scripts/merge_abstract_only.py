#!/usr/bin/env python3
"""S2: provisional abstract-only records for papers whose full text is not yet retrieved (project brief rule:
access = abstract only, to be verified against the full text later). Input: extraction/raw_abstract_only.jsonl (extractor + checker).
A decision the checker disputes becomes 'unclear'. A finding the checker corrects keeps the extractor's text plus the
checker's correction, flagged. Outputs: extraction/abstract_only.csv (one row per paper) and
extraction/abstract_only_values.csv (each stated number, as written in the abstract).
When a full text arrives, the paper goes through the full-text workflow and its abstract-only row is superseded.
Run: python3 -I scripts/merge_abstract_only.py
"""
import csv, json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
num = {r['rid']: r['no'] for r in csv.DictReader(open(P('fulltext_manual.csv')))}
need = {r['rid']: r for r in csv.DictReader(open(P('fulltext_needed.csv')))}
ex, ck = {}, {}
for line in open(P('extraction', 'raw_abstract_only.jsonl')):
    d = json.loads(line)
    if d.get('type') != 'result':
        continue
    for p in d['result']['papers']:
        (ck if 'values_ok' in p else ex)[p['rid']] = p
rows, vals = [], []
for rid, p in sorted(ex.items()):
    c = ck.get(rid, {})
    dec = p['decision'] if c.get('decision_ok', False) else 'unclear'
    n = need[rid]
    rows.append(dict(rid=rid, no=num.get(rid, ''), first_author=n['first_author'], year=n['year'], doi=n['doi'],
                     journal=n['venue'], screening_category=n['category'], provisional_decision=dec,
                     extractor_decision=p['decision'], exclusion_code=p.get('exclusion_code', ''), reason=p['reason'],
                     checker_decision_ok='yes' if c.get('decision_ok') else 'no',
                     checker_decision_note=c.get('decision_correction', '') or '',
                     immersion=p['immersion'], application=p['application'], unsteady_type=p['unsteady_type'],
                     method=p['method'], fluid=p.get('fluid', ''), findings=p['findings'],
                     findings_checked='yes' if c.get('findings_ok') else 'corrected',
                     findings_correction=c.get('findings_correction', '') or '',
                     values_checked='yes' if c.get('values_ok') else 'problems',
                     value_problems=c.get('value_problems', '') or '', missed_values=c.get('missed_values', '') or '',
                     access='abstract only', verified_by_author='N'))
    for v in p['stated_values']:
        vals.append(dict(rid=rid, no=num.get(rid, ''), quantity=v['quantity'], value=v['value'], context=v['context'],
                         values_checked='yes' if c.get('values_ok') else 'see value_problems', access='abstract only'))
for path, rs in ((P('extraction', 'abstract_only.csv'), rows), (P('extraction', 'abstract_only_values.csv'), vals)):
    with open(path, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rs[0].keys())); w.writeheader(); w.writerows(rs)
from collections import Counter
print(len(rows), 'papers', dict(Counter(r['provisional_decision'] for r in rows)), '|', len(vals), 'stated values')
