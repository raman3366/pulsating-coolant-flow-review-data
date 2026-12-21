#!/usr/bin/env python3
"""Merge the coding workflow (extraction/coding_workflow.js) journals in extraction/raw/coding_*.jsonl into
extraction/coding_studies.csv (practice codes per included report) and extraction/coding_points.csv (outcome codes per
operating point), applying the independent checker's field corrections. Every corrected field keeps the coder's value
in <field>_coder and the reason in check_note. A later journal overrides an earlier one for the same rid.
extraction/coding_corrections.csv then applies documented corrections that keep the codes consistent between reports
(rid, point_id or empty for a study field, field, value, reason); the replaced value stays in <field>_coder.
Values are kept as text exactly as coded; numeric parsing happens in the analysis scripts.
Run: python3 -I scripts/merge_coding.py"""
import csv, glob, json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
code, chk = {}, {}
for f in sorted(glob.glob(P('extraction', 'raw', 'coding_*.jsonl'))):
    for line in open(f):
        d = json.loads(line)
        if d.get('type') != 'result' or not isinstance(d.get('result'), dict):
            continue
        r = d['result']
        for s in r.get('studies') or []:
            if isinstance(s, dict) and 'rid' in s:
                code[s['rid']] = s
        for c in r.get('checks') or []:
            if isinstance(c, dict) and 'rid' in c:
                chk[c['rid']] = c
SF = ['solver_class', 'flow_model', 'cht_code', 'property_code', 'inlet_bc_code', 'periodic_code', 'periodic_detail',
      'mesh_code', 'timestep_code', 'validation_code', 'hydraulic_reported', 'basis_code', 'energy_relevance']
PF = ['usable', 'metric', 'value', 'value_unit', 'improvement', 'baseline_code', 'dp_value', 'dp_unit', 'pp_value', 'pp_unit', 'note']
studies, points, stats = [], [], {'study_fields_corrected': 0, 'point_fields_corrected': 0, 'unchecked_studies': 0, 'unmatched_point_corrections': 0}
for rid in sorted(code):
    s = code[rid]; c = chk.get(rid)
    row = {'rid': rid, **{k: s.get(k, '') for k in SF}, 'check': 'checked' if c else 'unchecked', 'check_note': ''}
    if not c:
        stats['unchecked_studies'] += 1
    notes = []
    for corr in (c or {}).get('study_corrections', []):
        fld = corr['field'].strip()
        if fld in SF:
            row[fld + '_coder'] = row[fld]; row[fld] = corr['value']; notes.append(f"{fld}: {corr['why']}")
            stats['study_fields_corrected'] += 1
    row['check_note'] = ' | '.join(notes)
    studies.append(row)
    pts = {p['point_id']: dict(p) for p in s.get('points', [])}
    pnotes = {k: [] for k in pts}
    for corr in (c or {}).get('point_corrections', []):
        pid, fld = corr['point_id'].strip(), corr['field'].strip()
        if pid not in pts or fld not in PF:
            stats['unmatched_point_corrections'] += 1
            continue
        pts[pid][fld + '_coder'] = pts[pid].get(fld, ''); pts[pid][fld] = corr['value']; pnotes[pid].append(f"{fld}: {corr['why']}")
        stats['point_fields_corrected'] += 1
    for pid, p in pts.items():
        points.append({'rid': rid, 'point_id': pid, **{k: p.get(k, '') for k in PF},
                       **{k + '_coder': p[k + '_coder'] for k in PF if k + '_coder' in p},
                       'check': 'checked' if c else 'unchecked', 'check_note': ' | '.join(pnotes[pid])})

fixes = P('extraction', 'coding_corrections.csv')
if os.path.exists(fixes):
    for c in csv.DictReader(open(fixes)):
        hit = [r for r in (points if c['point_id'] else studies) if r['rid'] == c['rid'] and (not c['point_id'] or r['point_id'] == c['point_id'])]
        assert len(hit) == 1 and c['field'] in (PF if c['point_id'] else SF), c
        r = hit[0]
        r.setdefault(c['field'] + '_coder', r[c['field']]); r[c['field']] = c['value']
        r['check_note'] = ' | '.join(x for x in (r['check_note'], f"{c['field']} (consistency): {c['reason']}") if x)
    stats['consistency_corrections'] = sum(1 for _ in csv.DictReader(open(fixes)))


def write(path, rows):
    keys = []
    for r in rows:
        for k in r:
            if k not in keys:
                keys.append(k)
    with open(path, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)


write(P('extraction', 'coding_studies.csv'), studies)
write(P('extraction', 'coding_points.csv'), points)
print(f'{len(studies)} studies, {len(points)} points;', stats)
