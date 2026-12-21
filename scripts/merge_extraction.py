#!/usr/bin/env python3
"""S2: merge extractor + checker results (workflow journals in extraction/raw/*.jsonl) into the project files.

Per paper the extractor gives the full-text decision, study fields, study-level values and operating points; the checker
re-reads the PDF and confirms or corrects every value and the decision. Rules:
- a value marked wrong with a correct value is replaced (status corrected); confirmed -> confirmed; not_found or
  from_figure -> kept only in the long file (status rejected), never in extraction.csv; a value the checker did not
  mention -> unchecked (kept, flagged).
- a decision the checker disputes goes to adjudication: final_decision = 'adjudicate' until settled in
  extraction/adjudication.csv (rid,final_decision,exclusion_code,reason).
- points left unchecked in the main rounds were checked later one by one: extraction/late_point_checks.csv.
Outputs: screening/fulltext_eligibility.csv, extraction_studies.csv, extraction.csv (one row per operating point),
extraction_values.csv (every number with locator and check status).
Run: python3 -I scripts/merge_extraction.py
"""
import csv, glob, json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
need = {r['rid']: r for r in csv.DictReader(open(P('fulltext_needed.csv')))}
man = {m['rid']: m for m in csv.DictReader(open(P('fulltext', 'manifest.csv')))}
num = {r['rid']: r['no'] for r in csv.DictReader(open(P('fulltext_manual.csv')))}
adj = {a['rid']: a for a in csv.DictReader(open(P('extraction', 'adjudication.csv')))} \
    if os.path.exists(P('extraction', 'adjudication.csv')) else {}

ext, chk = {}, {}
for f in sorted(glob.glob(P('extraction', 'raw', '*.jsonl'))):
    for line in open(f):
        d = json.loads(line)
        if d.get('type') != 'result' or not isinstance(d.get('result'), dict):
            continue
        ps = d['result'].get('papers') or []
        for p in ps:
            if 'value_checks' in p:
                chk[p['rid']] = p          # a later run overrides an earlier one
            elif 'decision' in p:
                ext[p['rid']] = p

PT_FIELDS = ['waveform', 'frequency_Hz', 'period_s', 'amplitude', 'amplitude_definition', 'duty_cycle', 'Re_mean',
             'u_mean', 'flow_rate_mean', 'Wo_reported', 'St_reported', 'enhancement_pct', 'enhancement_metric',
             'baseline', 'dP_penalty_pct', 'pumping_power_change_pct', 'PEC', 'Tmax_change', 'dT_uniformity_change',
             'other_outcome']
NUMERIC_PT = {'frequency_Hz', 'period_s', 'amplitude', 'duty_cycle', 'Re_mean', 'u_mean', 'flow_rate_mean',
              'Wo_reported', 'St_reported', 'enhancement_pct', 'dP_penalty_pct', 'pumping_power_change_pct', 'PEC',
              'Tmax_change', 'dT_uniformity_change'}


def norm(x):
    return re.sub(r'[^a-z0-9]+', ' ', (x or '').lower()).strip()


def parse_where(w, fields):
    """Checker locations look like 'values <field name>', 'values[3] ...', 'points[2] <label or field>'.
    Returns ('value', index) or ('point', index, field or '' for a whole-point check)."""
    w = w or ''
    m = re.match(r'\s*points?\s*\[\s*(\d+)\s*\]\s*[.:\- ]*\s*(.*)$', w, re.S)
    if m:
        rest = norm(m.group(2))
        f = next((f for f in PT_FIELDS if rest == f.lower() or rest.startswith(f.lower() + ' ')), '')
        return ('point', int(m.group(1)), f)
    m = re.match(r'\s*values?\s*(?:\[\s*(\d+)\s*\])?\s*[.:\- ]*\s*(.*)$', w, re.S)
    if m:
        if m.group(1):
            return ('value', int(m.group(1)))
        rest = norm(m.group(2))
        nf = [norm(f) for f in fields]
        for j, f in enumerate(nf):          # exact, then prefix either way
            if rest == f:
                return ('value', j)
        for j, f in enumerate(nf):
            if f and (rest.startswith(f) or f.startswith(rest)):
                return ('value', j)
        UNITS = {'c', 'k', 'w', 'mm', 'm', 's', 'hz', 'kpa', 'pa', 'l', 'min', 'ml', 'ah', 'v', 'kwh', 'gr', 'x', 'and'}
        rt = {t for t in rest.split() if not re.search(r'\d', t) and t not in UNITS}
        if rt:
            for j, f in enumerate(nf):          # all name words of the check appear in the field name
                if rt <= set(f.split()):
                    return ('value', j)
            best = max(range(len(nf)), key=lambda j: len(rt & set(nf[j].split())) / len(rt | set(nf[j].split())), default=None)
            if best is not None and len(rt & set(nf[best].split())) / len(rt | set(nf[best].split())) >= 0.4:
                return ('value', best)
    return ('?', None)


STAT = {'confirmed': 'confirmed', 'wrong': 'corrected', 'not_found': 'rejected', 'from_figure': 'rejected'}
long_rows, studies, points, elig = [], [], [], []
for rid, e in ext.items():
    c = chk.get(rid, {})
    vstat, pstat, unmapped = {}, {}, []      # value index -> check; (point index, field|'') -> [checks]
    fields = [v['field'] for v in e.get('values', [])]
    for vc in c.get('value_checks', []) or []:
        k = parse_where(vc.get('where'), fields)
        if k[0] == 'value' and k[1] is not None and k[1] < len(fields):
            vstat[('value', k[1])] = vc
        elif k[0] == 'point':
            pstat.setdefault((k[1], k[2]), []).append(vc)
        else:
            unmapped.append(vc)
    for vc in unmapped:
        long_rows.append(dict(rid=rid, no=num.get(rid, ''), where='checker', field='(unmapped)', value=vc.get('correct_value', ''),
                              unit='', loc=vc.get('correct_loc', ''), status='check ' + vc['verdict'],
                              check_note=(vc.get('where', '') + ' | ' + (vc.get('note') or ''))[:500]))
    # study-level values
    vals = []
    for j, v in enumerate(e.get('values', [])):
        vc = vstat.get(('value', j))
        st, val, loc, note = 'unchecked', v['value'], v['loc'], ''
        if vc:
            st = STAT[vc['verdict']]
            note = vc.get('note', '') or ''
            if vc['verdict'] == 'wrong':
                if vc.get('correct_value'):
                    val, loc = vc['correct_value'], vc.get('correct_loc') or loc
                else:
                    st = 'rejected'
        vals.append(dict(v, value=val, loc=loc, status=st))
        long_rows.append(dict(rid=rid, no=num.get(rid, ''), where='study', field=v['field'], value=val,
                              unit=v.get('unit', ''), loc=loc, status=st, check_note=note))
    # points
    for i, pt in enumerate(e.get('points', [])):
        row, stats, notes = {}, [], []
        whole = pstat.get((i, ''), [])           # whole-point checks
        wv = [x['verdict'] for x in whole]
        wstat = ('disputed' if any(v != 'confirmed' for v in wv) else 'confirmed') if wv else None
        notes += [f"{x['verdict']}: {x.get('note') or ''} {x.get('correct_value') or ''} {x.get('correct_loc') or ''}".strip()
                  for x in whole if x['verdict'] != 'confirmed']
        for f in PT_FIELDS:
            x = pt.get(f, '') or ''
            fc = pstat.get((i, f), [])
            st = wstat or 'unchecked'
            if fc:
                vc = fc[-1]; st = STAT[vc['verdict']]
                if vc['verdict'] == 'wrong':
                    if vc.get('correct_value'):
                        x = vc['correct_value']
                    else:
                        st = 'rejected'
                notes.append(f"{f} {vc['verdict']}: {vc.get('note') or ''}".strip())
            if x and f in NUMERIC_PT:
                long_rows.append(dict(rid=rid, no=num.get(rid, ''), where=f'point{i + 1}', field=f, value=x, unit='',
                                      loc=pt.get('loc', ''), status=st, check_note='; '.join(notes)[:500]))
                stats.append(st)
            row[f] = '' if st == 'rejected' else x
        cs = ('disputed' if 'disputed' in stats or wstat == 'disputed'
              else 'confirmed' if not stats and wstat == 'confirmed'      # whole point confirmed; numbers only in other_outcome
              else 'confirmed' if stats and all(s in ('confirmed', 'corrected') for s in stats)
              else 'partly checked' if any(s in ('confirmed', 'corrected') for s in stats) else 'unchecked')
        row.update(point_id=f'{rid}-p{i + 1}', label=pt.get('label', ''), loc=pt.get('loc', ''), check_status=cs,
                   check_note='; '.join(notes)[:500])
        points.append((rid, row))
    # decision
    d_ok = c.get('decision_ok', None)
    final = e['decision'] if d_ok is not False else 'adjudicate'
    code = e.get('exclusion_code', '')
    if rid in adj:
        final, code = adj[rid]['final_decision'], adj[rid].get('exclusion_code', '')
    elig.append(dict(rid=rid, no=num.get(rid, ''), screening_category=need[rid]['category'],
                     screening_unsteady_type=need[rid]['unsteady_type'], fulltext='yes',
                     version=man.get(rid, {}).get('version', ''), extractor_decision=e['decision'],
                     extractor_code=e.get('exclusion_code', ''), extractor_reason=e.get('decision_reason', ''),
                     checker_ok='' if d_ok is None else ('yes' if d_ok else 'no'),
                     checker_correction=c.get('decision_correction', '') or '', final_decision=final,
                     final_code=code, adjudication_note=(adj.get(rid) or {}).get('reason', ''),
                     immersion=e.get('immersion', ''), application=e.get('application', ''),
                     unsteady_type=e.get('unsteady_type', '')))
    studies.append(dict(
        rid=rid, no=num.get(rid, ''), first_author=need[rid]['first_author'], year=need[rid]['year'],
        doi=need[rid]['doi'], journal=need[rid]['venue'], decision=final,
        **{k: e.get(k, '') for k in ['immersion', 'application', 'unsteady_type', 'method', 'solver', 'turbulence_model',
                                     'cht', 'fluid', 'geometry', 'heat_source', 'waveforms_studied',
                                     'pumping_comparison_basis', 'property_model', 'inlet_bc', 'mesh_study',
                                     'timestep_study', 'gci', 'cycles_to_periodic', 'validation_source',
                                     'main_findings', 'degradation_or_no_benefit', 'critical_notes', 'notes']},
        categorical_corrections=c.get('categorical_corrections', '') or '',
        findings_ok='' if not c else ('yes' if c.get('findings_ok') else 'no'),
        findings_correction=c.get('findings_correction', '') or '', missed=c.get('missed', '') or '',
        version=man.get(rid, {}).get('version', ''), access='full text', checked='yes' if c else 'no',
        corrections_applied=''))


# Points left unchecked in the main rounds, checked later one by one (extraction/late_point_checks.csv): a row with an empty
# field gives the verdict on the point, a row with a field corrects or removes that field.
LATE = P('extraction', 'late_point_checks.csv')
if os.path.exists(LATE):
    bypt = {row['point_id']: row for _, row in points}
    rows_ = list(csv.DictReader(open(LATE)))
    for c in rows_:
        row, f = bypt[c['point_id']], c['field'].strip()
        if not f or f.startswith('coding:'):          # codes are corrected through coding_corrections.csv
            continue
        assert f in row, c
        row[f] = c['correct_value'] if c['verdict'] == 'wrong' else ''
    bad = {(c['point_id'], c['field'].strip()): c['verdict'] for c in rows_ if c['field'].strip()}
    for c in rows_:
        if c['field'].strip():
            continue
        row = bypt[c['point_id']]; ok = c['verdict'] in ('confirmed', 'confirmed_except')
        row['check_status'] = 'confirmed' if ok else 'disputed'
        row['check_note'] = '; '.join(x for x in (row['check_note'], f"late check {c['verdict']}: {c['note']} ({c['loc']})") if x)[:500]
        rid_, n_ = c['point_id'].split('-p')
        for lr in long_rows:
            if lr['rid'] == rid_ and lr['where'] == f'point{n_}' and lr['status'] == 'unchecked':
                v = bad.get((c['point_id'], lr['field']))
                lr['status'] = ('corrected' if v == 'wrong' and row[lr['field']] else 'rejected' if v else 'confirmed') if ok else 'disputed'
                lr['value'] = row[lr['field']] or lr['value']; lr['check_note'] = (lr['check_note'] + '; late check').strip('; ')


CORR = P('extraction', 'study_corrections.csv')
if os.path.exists(CORR):
    byrid = {s['rid']: s for s in studies}
    elig_by = {r['rid']: r for r in elig}
    for c in csv.DictReader(open(CORR)):
        s = byrid.get(c['rid'])
        if not s:
            continue
        s[c['field']] = c['new_value']
        s['corrections_applied'] = (s.get('corrections_applied', '') + f"{c['field']}; ").strip()
        if c['field'] in ('immersion', 'application', 'unsteady_type') and c['rid'] in elig_by:
            elig_by[c['rid']][c['field']] = c['new_value']


def write(path, rows, cols=None):
    cols = cols or (list(rows[0].keys()) if rows else [])
    with open(path, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction='ignore'); w.writeheader(); w.writerows(rows)


write(P('screening', 'fulltext_eligibility.csv'), sorted(elig, key=lambda r: r['rid']))
write(P('extraction_studies.csv'), sorted(studies, key=lambda r: r['rid']))
write(P('extraction_values.csv'), long_rows,
      ['rid', 'no', 'where', 'field', 'value', 'unit', 'loc', 'status', 'check_note'])
S = {s['rid']: s for s in studies}
cols = ['id', 'rid', 'no', 'first_author', 'year', 'doi', 'journal', 'application', 'immersion', 'method', 'solver',
        'turbulence_model', 'cht', 'fluid', 'geometry', 'label'] + PT_FIELDS + \
       ['mesh_study', 'timestep_study', 'gci', 'cycles_to_periodic', 'validation_source', 'access', 'version',
        'verified_by_author', 'check_status', 'check_note', 'loc']
out = []
for rid, pt in points:
    s = S[rid]
    if s['decision'] not in ('include_synthesis', 'include_scheduled'):
        continue
    out.append(dict({k: s.get(k, '') for k in cols}, **pt, id=pt['point_id'], verified_by_author='N'))
write(P('extraction.csv'), out, cols)
from collections import Counter
print(f'papers merged: {len(ext)} (checked {len(chk)}); decisions:',
      dict(Counter(r['final_decision'] for r in elig)))
print('values:', dict(Counter(r['status'] for r in long_rows)), '| point rows in extraction.csv:', len(out))
