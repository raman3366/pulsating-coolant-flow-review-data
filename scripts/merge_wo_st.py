#!/usr/bin/env python3
"""E03: merge collected Wo/St inputs and the checker's field corrections (extraction/raw/wo_st_inputs_journal*.jsonl)
into extraction/wo_st_inputs.csv (one row per point; check = confirmed | corrected | cannot_check | unchecked) and
log unmatched checker entries to extraction/wo_st_check_unmatched.csv. Run: python3 -I scripts/merge_wo_st.py"""
import csv, json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
COLS = ['point_id', 'rid', 'L_value', 'L_unit', 'L_def', 'L_src', 'f_value', 'f_unit', 'f_src', 'u_value', 'u_unit', 'u_src',
        'Q_value', 'Q_unit', 'area_value', 'area_unit', 'n_channels', 'Q_src', 'Re_stated', 'Re_src', 'amp_value', 'amp_def',
        'amp_src', 'nu_value', 'nu_unit', 'mu_value', 'mu_unit', 'rho_value', 'rho_unit', 'fluid', 'T_C', 'prop_src', 'note']
import glob
rows, checks = [], []
for jf in sorted(glob.glob(P('extraction', 'raw', 'wo_st_inputs_journal*.jsonl'))):   # S2 run, then S3 run(s)
    for line in open(jf):
        d = json.loads(line)
        if d.get('type') != 'result' or not isinstance(d.get('result'), dict):
            continue
        rows += d['result'].get('rows', [])
        checks += d['result'].get('checks', [])
import collections
grp = collections.defaultdict(list)
for r in rows:
    grp[r['point_id']].append(r)
cgrp = collections.defaultdict(list)
for c in checks:
    cgrp[c['point_id']].append(c)
by, unmatched = {}, []
for pid, rs in grp.items():
    cs = cgrp.pop(pid, [])
    for i, r in enumerate(rs):
        if len(rs) > 1:
            r['point_id'] = f"{pid}{'abcdefghij'[i]}"
        by[r['point_id']] = r
        c = cs[i] if i < len(cs) else None
        if c is None:
            continue
        r['check'] = c['verdict']
        r['check_note'] = (c.get('note') or '')[:600]
        for k in c.get('corrections') or []:
            f = k['field']
            if f in COLS and f not in ('point_id', 'rid'):
                r['orig_' + f] = r.get(f, '')
                r[f] = k['value']
                if k.get('src') and f.split('_')[0] + '_src' in COLS:
                    r[f.split('_')[0] + '_src'] = k['src']
            else:
                unmatched.append(dict(c, bad_field=f))
    unmatched += cs[len(rs):]
for pid, cs in cgrp.items():       # checker-only rows (points the checker added): kept as single-source rows
    for c in cs:
        r = {'point_id': pid, 'rid': pid.split('-')[0], 'check': 'checker-added (single source)',
             'check_note': (c.get('note') or '')[:600]}
        for k in c.get('corrections') or []:
            if k['field'] in COLS:
                r[k['field']] = k['value']
        by[pid] = r
out = []
for r in by.values():
    out.append({**{k: r.get(k, '') for k in COLS}, 'check': r.get('check', 'unchecked'), 'check_note': r.get('check_note', ''),
                'corrected_fields': ' '.join(k[5:] for k in r if k.startswith('orig_'))})
with open(P('extraction', 'wo_st_inputs.csv'), 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=COLS + ['check', 'check_note', 'corrected_fields']); w.writeheader(); w.writerows(out)
with open(P('extraction', 'wo_st_check_unmatched.csv'), 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['point_id', 'verdict', 'detail'])
    for c in unmatched:
        w.writerow([c['point_id'], c['verdict'], json.dumps(c)[:800]])
from collections import Counter
print(len(out), 'rows', dict(Counter(o['check'] for o in out)), '| unmatched checker entries:', len(unmatched))
