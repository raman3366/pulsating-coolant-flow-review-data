#!/usr/bin/env python3
"""manuscript/sections/00_counts.tex: every review-level count used in the text, as LaTeX macros, computed from the data
files (prisma_counts.csv, extraction_studies.csv, extraction/wo_st.csv, extraction/abstract_only.csv,
extraction/study_groups.csv, extraction/coding_*.csv when present). Text uses the macros, so the counts trace to data.
Also writes manuscript/counts.csv (macro, value, source). Run: python3 -I scripts/make_counts.py"""
import csv, collections, os, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
C = {r['item'].strip(): r['n'] for r in csv.DictReader(open(P('prisma_counts.csv')))}
out = []
def M(name, val, src):
    out.append((name, val, src))
def n(k):
    return int(C[k])
fmt = lambda x: f'{x:,}' if isinstance(x, int) else x
db = n('database records, total')
oth = sum(int(v) for k, v in C.items() if k.startswith('other method:') and v.strip().isdigit())
sb = sum(int(v) for k, v in C.items() if k.startswith('other method: citation') and v.strip().isdigit())
M('nIdentified', db + oth, 'prisma_counts.csv identification'); M('nDatabase', db, 'prisma'); M('nOtherLists', oth - sb, 'prisma')
M('nCitationSearch', sb, 'prisma'); M('nDuplicates', n('duplicates removed, total'), 'prisma')
M('nAutoExcluded', n('marked ineligible by automation (citation searching, no unsteady-flow term)'), 'prisma')
SCR = next(p for p in (P('screening', 'screening.csv'), P('screening', 'screening_decisions.csv')) if os.path.exists(p))   # the second name is used in Data S1
M('nTitleOnly', f"{sum(r['basis'] == 'title_only' for r in csv.DictReader(open(SCR))):,}", 'screening decisions, basis = title_only')
M('nScreened', n('records screened (title/abstract)'), 'prisma'); M('nExcludedTA', n('records excluded'), 'prisma')
M('nDualScreened', n('dual-screened records (blind second screener)'), 'prisma')
M('nCore', n('passed to full-text stage: core'), 'prisma'); M('nFallback', n('passed to full-text stage: fallback'), 'prisma')
M('nMaybe', n('undecided: maybe'), 'prisma')
for k, nm in (('mechanism', 'nMechanism'), ('context_review', 'nContextReview'), ('context_immersion', 'nContextImmersion'), ('context_other', 'nContextOther')):
    M(nm, n(f'passed to full-text stage: {k}'), 'prisma')
M('nSought', n('reports sought for retrieval'), 'prisma'); M('nNotRetrieved', n('reports not retrieved'), 'prisma')
M('nAssessed', n('reports assessed for eligibility (full text)'), 'prisma'); M('nExcludedFT', n('reports excluded'), 'prisma')
S = [s for s in csv.DictReader(open(P('extraction_studies.csv')))]
inc = [s for s in S if s['decision'].startswith('include')]
syn = [s for s in inc if s['decision'] == 'include_synthesis']; sch = [s for s in inc if s['decision'] == 'include_scheduled']
M('nIncluded', len(inc), 'extraction_studies.csv decision include_*'); M('nSynth', len(syn), 'extraction_studies.csv'); M('nSched', len(sch), 'extraction_studies.csv')
M('nImmersionIncl', sum(1 for s in inc if s['immersion'] == 'yes'), 'extraction_studies.csv immersion=yes')
M('nImmersionSynth', sum(1 for s in syn if s['immersion'] == 'yes'), 'extraction_studies.csv')
app = collections.Counter(s['application'] for s in syn)
for a, nm in (('battery', 'nAppBattery'), ('power_electronics', 'nAppPowerElec'), ('server_chip', 'nAppServer'), ('electronics_heat_sink', 'nAppHeatSink'), ('channel', 'nAppChannel')):
    M(nm, app.get(a, 0), 'extraction_studies.csv application (synthesis set)')
ty = collections.Counter()
for s in syn:
    ty[s['unsteady_type'].split(';')[0].strip()] += 1
for a, nm in (('periodic', 'nTypePeriodic'), ('reciprocating', 'nTypeRecip'), ('intermittent', 'nTypeIntermittent'), ('jet', 'nTypeJet')):
    M(nm, ty.get(a, 0), 'extraction_studies.csv unsteady_type, first listed (synthesis set)')
me = collections.Counter(s['method'] for s in inc)
M('nMethodNum', sum(v for k, v in me.items() if k.startswith('numerical')), 'extraction_studies.csv method (included)')
M('nMethodExp', sum(v for k, v in me.items() if k.startswith('experiment')), 'extraction_studies.csv method (included)')
M('nMethodBoth', sum(v for k, v in me.items() if k.startswith('both')), 'extraction_studies.csv method (included)')
X = list(csv.DictReader(open(P('extraction.csv'))))
M('nPoints', len(X), 'extraction.csv rows'); M('nValues', sum(1 for _ in csv.DictReader(open(P('extraction_values.csv')))), 'extraction_values.csv rows')
if os.path.exists(P('extraction', 'study_groups.csv')):
    G = list(csv.DictReader(open(P('extraction', 'study_groups.csv'))))
    gi = {g['rid']: g['group'] for g in G}
    M('nStudiesIncl', len({gi.get(s['rid'], s['rid']) for s in inc}), 'extraction/study_groups.csv')
    M('nStudiesSynth', len({gi.get(s['rid'], s['rid']) for s in syn}), 'extraction/study_groups.csv')
    M('nStudiesSched', len({gi.get(s['rid'], s['rid']) for s in sch}), 'extraction/study_groups.csv')
W = list(csv.DictReader(open(P('extraction', 'wo_st.csv'))))
base = lambda r: r['rid']
def cov(col):
    pts = [r for r in W if r.get(col, '').strip() not in ('', 'nan')]
    return len(pts), len({base(r) for r in pts})
for col, nm in (('Wo', 'Wo'), ('St', 'St'), ('A', 'A'), ('Re_mean', 'Re'), ('Wo_assumed', 'WoAssumed')):
    p, s = cov(col); M(f'nPts{nm}', p, f'extraction/wo_st.csv {col}'); M(f'nStudies{nm}', s, f'extraction/wo_st.csv {col}')
ab = list(csv.DictReader(open(P('extraction', 'abstract_only.csv'))))
held = {s['rid'] for s in S}
ab_live = [a for a in ab if a['rid'] not in held]
M('nAbstractOnly', len(ab_live), 'extraction/abstract_only.csv minus papers now held in full text')
VER = {}
for m in csv.DictReader(open(P('fulltext', 'manifest.csv'))):
    VER[m['rid']] = m['version']                      # last manifest row per report = the version read
incl = [s['rid'] for s in S if s['decision'].startswith('include')]
vc = collections.Counter(VER.get(r, 'missing') for r in incl)
assert vc['missing'] == 0, vc
M('nVerPublished', vc['publishedVersion'], 'fulltext/manifest.csv version of included reports')
M('nVerManuscript', vc['acceptedVersion'] + vc['submittedVersion'], 'accepted or submitted manuscripts')
M('nVerThesis', vc['thesis_or_report'], 'thesis or report on the same work')

# ---- tallies of the synthesis and of modelling practice (text macros, so no such number is typed by hand) ----
import statistics
SP = [p for p in csv.DictReader(open(P('extraction', 'synthesis_points.csv')))
      if p['decision'] == 'include_synthesis' and p['usable'] == 'yes' and p['check_status'] in ('confirmed', 'corrected')]
fl = lambda v: None if v in ('', 'None') else float(v)
M('sPts', len(SP), 'extraction/synthesis_points.csv (usable, checked synthesis points, any baseline)')
M('sPulsationPts', sum(p['baseline_code'] == 'other_pulsation' for p in SP), 'same, compared with another pulsation; not used below')
SP = [p for p in SP if p['baseline_code'] != 'other_pulsation']      # effects are read against steady flow only
TC = [p for p in SP if fl(p['thermal_change_pct']) is not None]
src = 'extraction/synthesis_points.csv (usable, checked synthesis points against steady flow)'
ng = lambda ps: len({p['group'] for p in ps})
M('sTcPts', len(TC), src + ' with a signed percentage thermal change'); M('sTcStudies', ng(TC), src)
wo = [p for p in TC if fl(p['Wo']) is not None]; st = [p for p in TC if fl(p['St']) is not None]
M('sWoPts', len(wo), src + ' and strict Wo'); M('sWoStudies', ng(wo), src + ' and strict Wo'); M('sStPts', len(st), src + ' and strict St')
M('sBothReports', len({p['rid'] for p in wo}), src + ': reports with both'); M('sTcReports', len({p['rid'] for p in TC}), src + ': reports')
M('sWoAssumedPts', sum(1 for p in TC if fl(p['Wo']) is None and fl(p['Wo_assumed']) is not None), src + ' with only the assumed-property Wo')
CD = [(fl(p['Wo']), p['improvement']) for p in SP if fl(p['Wo']) is not None and p['improvement'] in ('+1', '-1')]
for code, nm in (('+1', 'wGain'), ('-1', 'wLoss')):
    v = [a for a, b in CD if b == code]
    M(nm + 'Pts', len(v), src + ' with strict Wo, coded direction ' + code); M(nm + 'Min', f'{min(v):.2g}', 'same, lowest Wo'); M(nm + 'Max', f'{max(v):.3g}', 'same, highest Wo')
eqm = [fl(p['Wo']) for p in SP if fl(p['Wo']) is not None and p['improvement'] == '-1' and p['baseline_code'] == 'steady_equal_mean']
M('wLossEqPts', len(eqm), src + ' with strict Wo, coded loss, equal mean flow'); M('wLossEqMin', f'{min(eqm):.3g}', 'same, lowest Wo'); M('wLossEqMax', f'{max(eqm):.3g}', 'same, highest Wo')
M('mATcPts', sum(p['family'] == 'periodic' and fl(p['A']) is not None for p in TC), src + ': periodic percentage changes with an amplitude ratio A')
hyd = [p for p in SP if fl(p['dp_change_pct']) is not None or fl(p['pp_change_pct']) is not None]
M('sHydReports', len({p['rid'] for p in hyd}), src + ': reports with a percentage hydraulic change')
M('sPaired', sum(1 for p in hyd if fl(p['thermal_change_pct']) is not None), src + ': thermal and hydraulic change on one point')
bc = collections.Counter(p['baseline_code'] for p in TC)
for k, nm in (('steady_equal_mean', 'bEqualMean'), ('steady_equal_power', 'bEqualPower'), ('steady_equal_peak', 'bEqualPeak'), ('steady_other', 'bOther')):
    M(nm, bc.get(k, 0), src + ' baseline_code')
D = collections.defaultdict(collections.Counter)
for g in {p['group'] for p in SP}:
    ps = [p for p in SP if p['group'] == g]; imps = {p['improvement'] for p in ps}
    k = 'Both' if {'+1', '-1'} <= imps else 'Gain' if '+1' in imps else 'Loss' if '-1' in imps else 'None'
    for f_ in (ps[0]['family'], 'all'):
        D[f_][k] += 1; D[f_]['Total'] += 1
for k in ('Gain', 'Both', 'Loss', 'None', 'Total'):
    M('dir' + k, D['all'][k], 'direction of effect per study')
assert D['all']['None'] == 0      # the printed table has no column for studies without a sign
os.makedirs(P('manuscript', 'tables'), exist_ok=True)
with open(P('manuscript', 'tables', 'tab_direction_rows.tex'), 'w') as f:
    f.write('% Generated by scripts/make_counts.py from extraction/synthesis_points.csv; do not edit by hand.\n')
    for k, nm in (('periodic', 'Periodic'), ('reciprocating', 'Reciprocating'), ('intermittent', 'Intermittent'), ('jet', 'Pulsed jet'), ('all', 'All')):
        if k == 'all':
            f.write('\\midrule\n')
        f.write(' & '.join([nm] + [str(D[k][c]) for c in ('Gain', 'Both', 'Loss', 'Total')]) + ' \\\\\n')
cell = lambda fam_, met: [p for p in TC if p['family'] == fam_ and p['metric'] == met]
for fam_, met, nm in (('periodic', 'nu_or_h', 'mNu'), ('reciprocating', 'temperature_uniformity', 'mUni')):
    ps = cell(fam_, met); v = [fl(p['thermal_change_pct']) for p in ps]
    M(nm + 'Pts', len(ps), f'{src} {fam_} {met}'); M(nm + 'Studies', ng(ps), 'same')
    M(nm + 'Best', sum(bool(re.search(r'best|max|optim|peak', p['label'], re.I)) for p in ps), 'same, label names a best, maximum, optimum or peak case')
    for a, b in (('Med', statistics.median(v)), ('Min', min(v)), ('Max', max(v))):
        M(nm + a, f'{b + 0.0 if abs(b) > 1e-9 else 0.0:.3g}'.replace('-', '$-$'), 'same (per cent)')
PT = {(r['item'], r['code']): int(r['n']) for r in csv.DictReader(open(P('extraction', 'practice_tally.csv')))}
for it, cd, nm in (('solver_class', 'fluent', 'pFluent'), ('solver_class', 'comsol', 'pComsol'), ('solver_class', 'not_stated', 'pSolverNone'),
                   ('flow_model', 'laminar', 'pLaminar'), ('flow_model', 'rans_k_epsilon', 'pKeps'), ('flow_model', 'rans_k_omega_sst', 'pSst'),
                   ('property_code', 'constant', 'pPropConst'), ('property_code', 'not_stated', 'pPropNone'), ('property_code', 'temperature_dependent', 'pPropT'),
                   ('inlet_bc_code', 'velocity_waveform', 'pInVel'), ('inlet_bc_code', 'mass_flow_waveform', 'pInMass'), ('inlet_bc_code', 'pressure_waveform', 'pInPress'),
                   ('inlet_bc_code', 'moving_wall_or_piston', 'pInPiston'), ('inlet_bc_code', 'pump_control', 'pInPump'), ('inlet_bc_code', 'valve_or_switching', 'pInValve'),
                   ('validation_code', 'own_experiment', 'pValOwn'), ('validation_code', 'correlation_or_analytical', 'pValCorr'), ('validation_code', 'none', 'pValNone'),
                   ('hydraulic_reported (all)', 'none', 'hNone'), ('hydraulic_reported (all)', 'pec_only', 'hPec'), ('hydraulic_reported (all)', 'pumping_power', 'hPower'),
                   ('hydraulic_reported (all)', 'pressure_drop', 'hDp'), ('hydraulic_reported (all)', 'both', 'hBoth'), ('basis_code (all)', 'equal_pumping_power', 'hEqualPower')):
    M(nm, PT.get((it, cd), 0), f'extraction/practice_tally.csv {it} = {cd}')
M('pAll', sum(1 for s in inc if not s['method'].startswith('experiment')), 'included reports with a numerical part')
if os.path.exists(P('figures', 'fig_practice_data.csv')):
    for r in csv.DictReader(open(P('figures', 'fig_practice_data.csv'))):
        nm = {'Mesh independence reported': 'fMesh', 'Grid convergence index reported': 'fGci', 'Time-step independence reported': 'fStep',
              'Cycles to periodic state stated': 'fCyc', 'Conjugate heat transfer (solid modelled)': 'fCht', 'Validated against experiment': 'fVal',
              'Flow model stated (laminar or turbulent)': 'fFlow'}.get(r['item'])
        if nm:
            M(nm, int(r['yes']), 'figures/fig_practice_data.csv yes'); M(nm + 'Of', int(r['yes']) + int(r['no']), 'figures/fig_practice_data.csv yes + no')

# ---- energy comparisons of controller-scheduled flow (extraction/scheduled_savings.csv, in_figure = yes) ----
if os.path.exists(P('extraction', 'scheduled_savings.csv')):
    E = [r for r in csv.DictReader(open(P('extraction', 'scheduled_savings.csv'))) if r['in_figure'] == 'yes']
    src = 'extraction/scheduled_savings.csv in_figure = yes'
    M('eRows', len(E), src); M('eReports', len({r['rid'] for r in E}), src + ', reports')
    M('eNone', len(sch) - len({r['rid'] for r in E} & {s_['rid'] for s_ in sch}), 'controller-scheduled reports without a usable numeric energy comparison')
    sv = lambda r: -float(r['change_use'])                    # saving, per cent
    for bc_, nm in (('equal_mean', 'eMean'), ('smallest_constant', 'eSmall'), ('controller', 'eCtrl'), ('other_constant', 'eOther'), ('on_rate_constant', 'eOn')):
        q = [r for r in E if r['baseline_class'] == bc_]
        if not q:
            continue
        by_ = collections.defaultdict(list)
        for r in q:
            by_[r['rid']].append(sv(r))
        M(nm + 'Reports', len(by_), f'{src}, reference {bc_}: reports')
        M(nm + 'Med', f'{statistics.median(statistics.median(v) for v in by_.values()):.0f}', f'{src}, reference {bc_}: median over reports of each report\'s median saving, per cent')
        for a, b in (('Lo', min(map(sv, q))), ('Hi', max(map(sv, q)))):
            M(nm + a, f'{b + 0.0 if abs(b) > 1e-9 else 0.0:.3g}'.replace('-', '$-$'), f'{src}, reference {bc_}: {"smallest" if a == "Lo" else "largest"} saving, per cent')
    # like for like: the same medians with one kind of energy at a time (pump energy, power or proxy; whole cooling system)
    for nm, bc_, qs in (('eOnPump', 'on_rate_constant', ('pump_hydraulic', 'pump_proxy')), ('eCtrlPump', 'controller', ('pump_hydraulic', 'pump_proxy')),
                        ('eCtrlSys', 'controller', ('cooling_system',))):
        by_ = collections.defaultdict(list)
        for r in E:
            if r['baseline_class'] == bc_ and r['quantity'] in qs:
                by_[r['rid']].append(sv(r))
        what = 'pump energy, power or proxy only' if 'Pump' in nm else 'cooling-system energy only (compressor, chiller or fan; not always the pump)'
        M(nm + 'Reports', len(by_), f'{src}, reference {bc_}, {what}: reports')
        M(nm + 'Med', f'{statistics.median(statistics.median(v) for v in by_.values()):.0f}', f'{src}, reference {bc_}, {what}: median over reports of each report\'s median saving, per cent')
    on = [r for r in E if r['baseline_class'] in ('on_rate_constant', 'other_constant')]
    hot = {r['rid'] for r in on if r['thermal_effect'] == 'hotter'}; known = {r['rid'] for r in on if r['thermal_effect'] in ('hotter', 'cooler', 'same_limit', 'mixed')}
    M('eOnHot', len(hot), src + ', constant-flow reference at on rate or other: reports with a hotter scheduled case'); M('eOnKnown', len(known), 'same: reports that state the thermal effect')
    pumpq = {r['rid'] for r in E if r['quantity'] == 'cooling_system'}
    M('eSystem', len(pumpq), src + ': reports that count cooling-system energy')
os.makedirs(P('manuscript', 'sections'), exist_ok=True)
with open(P('manuscript', 'sections', '00_counts.tex'), 'w') as f:
    f.write('% Generated by scripts/make_counts.py from the data files; do not edit by hand.\n')
    for name, val, src in out:
        f.write(f'\\newcommand{{\\{name}}}{{{fmt(val)}\\xspace}}  % {src}\n')
with open(P('manuscript', 'counts.csv'), 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['macro', 'value', 'source']); w.writerows(out)
print(len(out), 'macros'); print(', '.join(f'{a}={b}' for a, b, _ in out))
