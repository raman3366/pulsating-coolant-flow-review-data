#!/usr/bin/env python3
"""Merge the coded energy comparisons of controller-scheduled flow (extraction/scheduled_workflow.js; journal copied to
extraction/raw/scheduled_*.jsonl) into extraction/scheduled_savings.csv, apply the independent checker's corrections and
drops, and compute every percentage that a paper leaves as two energies (no agent arithmetic).
  change_use   the change used: the stated one, else 100*(e_sched - e_ref)/e_ref from the two stated values in one unit
  change_src   stated | computed from two stated values
  dT_use       schedule minus reference peak temperature in K: stated, else from the two stated peak temperatures
  in_figure    yes, unless no change is available, the quantity is unclear, or the row repeats other rows (SUMMARY below)
Also writes extraction/scheduled_summary.md (ranges by baseline class, with the rule). Run: python3 -I scripts/merge_scheduled.py"""
import csv, glob, json, os, re, statistics, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
FILE = P('extraction', 'scheduled_batches.json')
batch_of = {s['rid']: b['batch'] for b in json.load(open(FILE)) for s in b['studies']}
code, chk = {}, {}
for f in sorted(glob.glob(P('extraction', 'raw', 'scheduled_*.jsonl'))):
    for line in open(f):
        d = json.loads(line); r = d.get('result')
        if d.get('type') != 'result' or not isinstance(r, dict):
            continue
        if 'rows' in r:
            b = {batch_of[x['rid']] for x in r['rows'] + r['none']}; assert len(b) == 1, b
            code[b.pop()] = r
        elif 'checks' in r:
            ids = [x['rid'] for x in r['checks']] + [x['rid'] for x in r['none_ok']]
            b = {batch_of[x] for x in ids}; assert len(b) == 1, b
            chk[b.pop()] = r


def num(v):
    t = str(v or '').strip().replace('−', '-').replace('–', '-').replace('+', '').replace('%', '').replace(',', '')
    m = re.fullmatch(r'(?:about|ca\.?|~|>|<)?\s*(-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)', t)
    return float(m.group(1)) if m else None


# kept in the file but not in the figure or the medians: averages of rows that are listed one by one, and heating cases
SUMMARY = (('R3464', 'Average over'), ('R3527', 'mean of all 34'), ('R1981', 'Heating, ambient'))
rows, st = [], collections.Counter()
for b in sorted(code):
    c, k = code[b], chk.get(b)
    by = {x['index']: x for x in (k or {}).get('checks', [])}
    for i, r in enumerate(c['rows']):
        v = by.get(i)
        r = dict(r, batch=b, check=v['verdict'] if v else 'unchecked', check_note='')
        if v:
            assert v['rid'] == r['rid'], (b, i)
            notes = []
            for q in v['corrections']:
                if q['field'] in r:
                    notes.append(f"{q['field']}: was '{r[q['field']]}': {q['why']}"); r[q['field']] = q['value']; st['fields corrected'] += 1
                else:
                    notes.append(f"{q['field']} (not a field): {q['why']}")
            r['check_note'] = ' | '.join(notes)
        rows.append(r)
    for r in (k or {}).get('missed_rows', []):
        rows.append(dict(r, batch=b, check='added by checker (single source)', check_note=''))
out = []
for r in rows:
    st[r['check']] += 1
    if r['check'] == 'drop':
        continue
    a, es, er = num(r['change_pct']), num(r['e_sched']), num(r['e_ref'])
    if a is not None:
        use, src = a, 'stated'
    elif es is not None and er:
        use, src = round(100 * (es - er) / er, 1), 'computed from two stated values'
    else:
        use, src = None, ''
    d, t1, t2 = num(r['dTmax_K']), num(r['tmax_sched']), num(r['tmax_ref'])
    if d is None and t1 is not None and t2 is not None:
        d = round(t1 - t2, 3)
    summ = any(r['rid'] == s and t.lower() in r['label'].lower() for s, t in SUMMARY)
    if r['rid'] == 'R0462' and r['label'].startswith('US06'):       # late check, 20 Dec 2026 (late_point_checks.csv R0462-p1)
        r['note'] = (r.get('note') or '') + ' Later check: Fig. 15(a) prints 1.18 J (continuous) and 1.01 J (intermittent) for the same plate, so the paper reports less, not more, pump energy; the two energies imply a pump power only 1.5 times higher at 1.5 times the velocity, which laminar flow does not support.'
    r['change_use'] = '' if use is None else f'{use:g}'; r['change_src'] = src; r['dT_use'] = '' if d is None else f'{d:g}'
    r['in_figure'] = 'yes' if use is not None and r['quantity'] != 'unclear' and not summ else 'no'
    out.append(r)
out.sort(key=lambda r: (r['rid'], -(num(r['change_use']) or 0)))
key = {r['rid']: r['bibkey'] for r in csv.DictReader(open(P('refs_verification.csv')))}
cols = ['rid', 'bibkey', 'label', 'loc', 'change_use', 'change_src', 'bound', 'change_pct', 'e_sched', 'e_ref', 'e_unit', 'quantity', 'baseline_class',
        'baseline_text', 'thermal_effect', 'dT_use', 'tmax_sched', 'tmax_ref', 't_unit', 'also_changed', 'evidence', 'in_figure', 'note', 'check', 'check_note']
with open(P('extraction', 'scheduled_savings.csv'), 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=cols, extrasaction='ignore'); w.writeheader()
    for r in out:
        w.writerow(dict(r, bibkey=key.get(r['rid'], '')))
L = ['# Energy change of controller-scheduled flow by reference (generated by scripts/merge_scheduled.py; do not edit)', '',
     f'- rows: {len(out)} kept from {len({r["rid"] for r in out})} reports; {dict(st)}',
     f'- in the figure: {sum(r["in_figure"] == "yes" for r in out)} rows from {len({r["rid"] for r in out if r["in_figure"] == "yes"})} reports',
     '- "clean" rows: nothing but the flow schedule differs (also_changed empty)', '',
     '| reference | quantity | rows | reports | least | median | most | hotter | cooler | same limit | mixed or not stated |', '|---|---|---|---|---|---|---|---|---|---|---|']
fig = [r for r in out if r['in_figure'] == 'yes']
ORDER = ['equal_mean', 'smallest_constant', 'controller', 'other_constant', 'on_rate_constant']
for sel, nm in ((fig, 'all'), ([r for r in fig if not r['also_changed'].strip()], 'clean')):
    L.append(f'| **{nm}** | | | | | | | | | | |')
    for bc in ORDER:
        for q in ('pump_hydraulic', 'pump_proxy', 'cooling_system', 'any'):
            s = [r for r in sel if r['baseline_class'] == bc and (q == 'any' or r['quantity'] == q)]
            if s:
                v = [float(r['change_use']) for r in s]; te = collections.Counter(r['thermal_effect'] for r in s)
                L.append(f'| {bc} | {q} | {len(s)} | {len({r["rid"] for r in s})} | {max(v):g} | {statistics.median(v):g} | {min(v):g} | {te["hotter"]} | {te["cooler"]} | {te["same_limit"]} | {te["mixed"] + te["not_stated"]} |')
none = [(n['rid'], n['reason']) for c in code.values() for n in c['none']]
bad = {n['rid']: n['why'] for k in chk.values() for n in k['none_ok'] if not n['ok']}
L += ['', f'Reports with no numeric energy comparison ({len(none)}): ' + '; '.join(f'{r} {t}' for r, t in sorted(none))]
if bad:
    L += ['', 'Checker disagrees with "none" for: ' + '; '.join(f'{r}: {t}' for r, t in bad.items())]
open(P('extraction', 'scheduled_summary.md'), 'w').write('\n'.join(L) + '\n')
print('\n'.join(L[:4])); print(dict(st))
