#!/usr/bin/env python3
"""Quantitative synthesis tables for R024 (no agent arithmetic: everything here is computed from the checked files).

Inputs: extraction_studies.csv, extraction.csv, extraction/wo_st.csv, extraction/coding_studies.csv,
extraction/coding_points.csv, extraction/study_groups.csv (optional).
Outputs:
  extraction/synthesis_points.csv   one row per coded operating point with numeric thermal change, hydraulic change and
                                    Wo/St/A/Re (strict, and the assumed-property variant kept separately)
  extraction/synthesis_summary.md   tallies used in Section 5 and 6 (direction of effect by family and application,
                                    ranges, coverage, modelling-practice counts), each with the rule that produced it
  extraction/practice_tally.csv     modelling-practice counts (numerical and combined studies)
Run: python3 -I scripts/synthesis.py"""
import csv, os, re, statistics, collections

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
rd = lambda *a: list(csv.DictReader(open(P(*a))))
S = {s['rid']: s for s in rd('extraction_studies.csv') if s['decision'].startswith('include')}
X = {x['id']: x for x in rd('extraction.csv')}
W = rd('extraction', 'wo_st.csv')
CS = {c['rid']: c for c in rd('extraction', 'coding_studies.csv')}
CP = rd('extraction', 'coding_points.csv')
G = {g['rid']: g['group'] for g in rd('extraction', 'study_groups.csv')} if os.path.exists(P('extraction', 'study_groups.csv')) else {}
grp = lambda r: G.get(r, r)


def num(v):
    """A single number from text ('17', '-2.1', '+8.7 %', '1.2 x 10^-3'); None for ranges, lists or words."""
    if v is None:
        return None
    t = str(v).strip().replace('−', '-').replace('–', '-').replace(',', '').replace('%', '').replace('+', '').strip()
    m = re.fullmatch(r'(-?\d+(?:\.\d+)?)\s*(?:[x×]\s*10\^?\s*(-?\d+))?', t)
    if not m:
        return None
    x = float(m.group(1))
    return x * 10 ** int(m.group(2)) if m.group(2) else x


def fam(s):
    t = s['unsteady_type'].split(';')[0].strip()
    return t


def wo_for(pid):
    rows = [w for w in W if w['point_id'] == pid or re.fullmatch(re.escape(pid) + r'[a-z]', w['point_id'])]
    out = {}
    for col in ('Wo', 'St', 'A', 'Re_mean', 'Wo_assumed', 'St_assumed', 'A_assumed', 'Re_assumed', 'Wo_reported', 'St_reported'):
        vals = sorted({round(num(w[col]), 6) for w in rows if num(w.get(col, '')) is not None})
        if len(vals) == 1 or (vals and max(vals) <= 1.01 * min(vals)):
            out[col] = vals[0]
        else:
            out[col] = None
    out['wo_rows'] = len(rows)
    return out


pts = []
for c in CP:
    rid = c['rid']
    if rid not in S:
        continue
    s = S[rid]; x = X.get(c['point_id'], {})
    v = num(c['value']); imp = c['improvement'].strip()
    signed = None
    if v is not None and c['value_unit'].strip().lower() in ('percent', '%') and imp in ('+1', '-1', '0'):
        signed = abs(v) * int(imp) if imp != '0' else 0.0
    dp = num(c.get('dp_value')) if c.get('dp_unit', '').strip().lower() in ('percent', '%') else None
    pp = num(c.get('pp_value')) if c.get('pp_unit', '').strip().lower() in ('percent', '%') else None
    w = wo_for(c['point_id'])
    pts.append({'rid': rid, 'group': grp(rid), 'point_id': c['point_id'], 'first_author': s['first_author'], 'year': s['year'],
                'decision': s['decision'], 'family': fam(s), 'application': s['application'], 'immersion': s['immersion'],
                'method': s['method'], 'usable': c['usable'], 'metric': c['metric'], 'value': c['value'], 'value_unit': c['value_unit'],
                'improvement': imp, 'thermal_change_pct': signed, 'baseline_code': c['baseline_code'],
                'dp_change_pct': dp, 'pp_change_pct': pp, 'Wo': w['Wo'], 'St': w['St'], 'A': w['A'], 'Re': w['Re_mean'],
                'Wo_assumed': w['Wo_assumed'], 'St_assumed': w['St_assumed'], 'Wo_reported': w['Wo_reported'],
                'label': x.get('label', ''), 'loc': x.get('loc', ''), 'check_status': x.get('check_status', ''), 'coding_check': c['check']})
with open(P('extraction', 'synthesis_points.csv'), 'w', newline='') as f:
    wr = csv.DictWriter(f, fieldnames=list(pts[0])); wr.writeheader(); wr.writerows(pts)

L = []
def h(t):
    L.append('\n## ' + t + '\n')
def line(t):
    L.append(t)

use = [p for p in pts if p['usable'] == 'yes' and p['check_status'] in ('confirmed', 'corrected')]   # STYLE rule 2: checked values only
syn_all = [p for p in use if p['decision'] == 'include_synthesis']
syn = [p for p in syn_all if p['baseline_code'] != 'other_pulsation']     # effects are read against steady flow only
h('Coverage')
line(f'- coded points: {len(pts)}; usable (coder/checker usable=yes, extraction confirmed or corrected by the checker): {len(use)}; synthesis set: {len(syn_all)}; '
     f'of these against steady flow (used below): {len(syn)}')
line(f'- synthesis points with a signed thermal change in percent: {sum(1 for p in syn if p["thermal_change_pct"] is not None)} '
     f'from {len({p["group"] for p in syn if p["thermal_change_pct"] is not None})} studies (same-rig groups)')
line(f'- ... of which with strict Wo: {sum(1 for p in syn if p["thermal_change_pct"] is not None and p["Wo"] is not None)} points / '
     f'{len({p["group"] for p in syn if p["thermal_change_pct"] is not None and p["Wo"] is not None})} studies; with strict St: '
     f'{sum(1 for p in syn if p["thermal_change_pct"] is not None and p["St"] is not None)} points')

h('Direction of effect per study (synthesis set; a study counts once per family; rule: any usable point with improvement +1 = '
  '"some gain"; any with -1 = "some loss"; all 0 = "no change")')
by = collections.defaultdict(lambda: collections.Counter())
for g in sorted({p['group'] for p in syn}):
    ps = [p for p in syn if p['group'] == g]
    f_ = ps[0]['family']; imps = {p['improvement'] for p in ps}
    k = 'gain and loss' if {'+1', '-1'} <= imps else 'gain only' if '+1' in imps else 'loss only' if '-1' in imps else 'no change/unsigned'
    by[f_][k] += 1; by['ALL'][k] += 1
line('| family | gain only | gain and loss | loss only | no change/unsigned | studies |')
line('|---|---|---|---|---|---|')
for f_, c in sorted(by.items()):
    line(f'| {f_} | {c["gain only"]} | {c["gain and loss"]} | {c["loss only"]} | {c["no change/unsigned"]} | {sum(c.values())} |')

h('Signed thermal change (percent; synthesis set) by family and metric: n points / studies, median, min, max')
line('| family | metric | points | studies | median | min | max |')
line('|---|---|---|---|---|---|---|')
for (f_, m), ps in sorted(collections.defaultdict(list, {k: [] for k in []}).items()):
    pass
cell = collections.defaultdict(list)
for p in syn:
    if p['thermal_change_pct'] is not None:
        cell[(p['family'], p['metric'])].append(p)
for (f_, m), ps in sorted(cell.items()):
    vals = [p['thermal_change_pct'] for p in ps]
    line(f'| {f_} | {m} | {len(ps)} | {len({p["group"] for p in ps})} | {statistics.median(vals):.3g} | {min(vals):.3g} | {max(vals):.3g} |')

h('Baselines used (synthesis points with a thermal change)')
for k, v in collections.Counter(p['baseline_code'] for p in syn if p['thermal_change_pct'] is not None).most_common():
    line(f'- {k}: {v}')

h('Hydraulic cost (synthesis points that state both a thermal change and a pressure-drop or pumping-power change, percent)')
both = [p for p in syn if p['thermal_change_pct'] is not None and (p['dp_change_pct'] is not None or p['pp_change_pct'] is not None)]
line(f'- points: {len(both)}; studies: {len({p["group"] for p in both})}')
dpp = [p['dp_change_pct'] for p in syn if p['dp_change_pct'] is not None]
ppp = [p['pp_change_pct'] for p in syn if p['pp_change_pct'] is not None]
if dpp:
    line(f'- pressure-drop change, all synthesis points stating it: n={len(dpp)}, median {statistics.median(dpp):.3g}, range {min(dpp):.3g} to {max(dpp):.3g}')
if ppp:
    line(f'- pumping-power change: n={len(ppp)}, median {statistics.median(ppp):.3g}, range {min(ppp):.3g} to {max(ppp):.3g}')

h('Wo and St ranges (strict) over synthesis points with a thermal change, by family')
for f_ in sorted({p['family'] for p in syn}):
    for col in ('Wo', 'St', 'A', 'Re'):
        vs = [p[col] for p in syn if p['family'] == f_ and p[col] is not None and p['thermal_change_pct'] is not None]
        if vs:
            line(f'- {f_} {col}: n={len(vs)}, min {min(vs):.3g}, median {statistics.median(vs):.3g}, max {max(vs):.3g}')

h('Strict Wo bands vs sign of thermal change (synthesis points; rule: band by strict Wo)')
bands = [(0, 1), (1, 3), (3, 10), (10, 1e9)]
line('| Wo band | points | gain | loss | zero | median change % | studies |')
line('|---|---|---|---|---|---|---|')
for lo, hi in bands:
    ps = [p for p in syn if p['Wo'] is not None and lo <= p['Wo'] < hi and p['thermal_change_pct'] is not None]
    if ps:
        vals = [p['thermal_change_pct'] for p in ps]
        line(f'| {lo}-{hi if hi < 1e8 else "inf"} | {len(ps)} | {sum(v > 0 for v in vals)} | {sum(v < 0 for v in vals)} | {sum(v == 0 for v in vals)} | {statistics.median(vals):.3g} | {len({p["group"] for p in ps})} |')

h('Strict Wo bands vs coded direction (all usable synthesis points with a strict Wo and an improvement code, any metric or unit; '
  'improvement +1 gain, -1 loss, 0 no change)')
line('| Wo band | points | gain | loss | no change | studies | studies with a loss |')
line('|---|---|---|---|---|---|---|')
for lo, hi in bands:
    ps = [p for p in syn if p['Wo'] is not None and lo <= p['Wo'] < hi and str(p['improvement']).strip() in ('1', '-1', '0', '+1')]
    if ps:
        iv = [int(str(p['improvement']).replace('+', '')) for p in ps]
        line(f'| {lo}-{hi if hi < 1e8 else "inf"} | {len(ps)} | {iv.count(1)} | {iv.count(-1)} | {iv.count(0)} | '
             f'{len({p["group"] for p in ps})} | {len({p["group"] for p, v in zip(ps, iv) if v == -1})} |')
allp = [p for p in syn if p['Wo'] is not None and str(p['improvement']).strip() in ('1', '-1', '0', '+1')]
if allp:
    lw = [p['Wo'] for p in allp if str(p['improvement']).strip() == '-1']
    gw = [p['Wo'] for p in allp if str(p['improvement']).strip() in ('1', '+1')]
    line(f'- strict-Wo range of coded losses: {min(lw):.3g}-{max(lw):.3g} ({len(lw)} points); of coded gains: {min(gw):.3g}-{max(gw):.3g} ({len(gw)} points)' if lw and gw else '- no coded losses with strict Wo')

# modelling practice
num_ = [r for r, s in S.items() if not s['method'].startswith('experiment')]
h(f'Modelling practice (reports with a numerical part: {len(num_)}; codes after the independent check)')
keys = ['solver_class', 'flow_model', 'cht_code', 'property_code', 'inlet_bc_code', 'periodic_code', 'mesh_code', 'timestep_code', 'validation_code']
tally = []
for k in keys:
    c = collections.Counter(CS[r][k] for r in num_ if r in CS)
    line(f'- {k}: ' + ', '.join(f'{a} {b}' for a, b in c.most_common()))
    for a, b in c.items():
        tally.append({'item': k, 'code': a, 'n': b, 'of': len([r for r in num_ if r in CS])})
for k in ('hydraulic_reported', 'basis_code'):
    c = collections.Counter(CS[r][k] for r in S if r in CS)
    line(f'- {k} (all included reports): ' + ', '.join(f'{a} {b}' for a, b in c.most_common()))
    for a, b in c.items():
        tally.append({'item': k + ' (all)', 'code': a, 'n': b, 'of': len([r for r in S if r in CS])})
with open(P('extraction', 'practice_tally.csv'), 'w', newline='') as f:
    wr = csv.DictWriter(f, fieldnames=['item', 'code', 'n', 'of']); wr.writeheader(); wr.writerows(tally)
open(P('extraction', 'synthesis_summary.md'), 'w').write('# Synthesis summary (generated by scripts/synthesis.py; do not edit)\n' + '\n'.join(L) + '\n')
print('\n'.join(L))
