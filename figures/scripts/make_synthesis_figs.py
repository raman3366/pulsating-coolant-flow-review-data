#!/usr/bin/env python3
"""Synthesis figures, plotted only from the checked, coded data (no figure is copied from any paper):
  fig_map       (a) included reports by application and flow family; (b) by publication year and method
  fig_wo_st     signed thermal change (percent, relative to each study's own baseline) against strict Wo and strict St;
                assumed-property Wo shown hollow in its own panel; one mark per operating point
  fig_cost      (not saved) only the counts of points that state both a thermal change and a hydraulic cost go to the log
  fig_practice  modelling-practice tallies for reports with a numerical part
Inputs: extraction/synthesis_points.csv, extraction_studies.csv, extraction/coding_studies.csv (run scripts/synthesis.py
first). Palette: validated categorical slots 1-3 (light surface) for at most three series per scatter; grays for 'not
reported'. Run: .venv/bin/python -I figures/scripts/make_synthesis_figs.py"""
import csv, os, collections
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
P = lambda *a: os.path.join(ROOT, *a)
rd = lambda *a: list(csv.DictReader(open(P(*a))))
INK, MUTED, GRID, SURF = '#191919', '#666666', '#e3e3e3', '#ffffff'
C1, C2, C3, C4 = '#257de0', '#f47230', '#00b894', '#f2a600'   # validated slots 1-4 (adjacent use only for 4)
NR = '#bdbdbd'
plt.rcParams.update({'pdf.fonttype': 42, 'font.family': 'DejaVu Sans', 'font.size': 7.5, 'axes.edgecolor': MUTED, 'axes.labelcolor': INK,
                     'xtick.color': MUTED, 'ytick.color': MUTED, 'axes.linewidth': 0.6, 'legend.frameon': False})


def clean(ax, grid_axis='y'):
    for s in ('top', 'right'):
        ax.spines[s].set_visible(False)
    ax.grid(axis=grid_axis, color=GRID, lw=0.6); ax.set_axisbelow(True)


def save(fig, name):
    for ext in ('pdf', 'png'):
        fig.savefig(P('figures', f'{name}.{ext}'), dpi=600 if ext == 'png' else None, bbox_inches='tight')
    plt.close(fig)


S = [s for s in rd('extraction_studies.csv') if s['decision'].startswith('include')]
F = lambda v: None if v in ('', 'None', 'nan') else float(v)
pts = rd('extraction', 'synthesis_points.csv')
for p in pts:
    for k in ('thermal_change_pct', 'dp_change_pct', 'pp_change_pct', 'Wo', 'St', 'A', 'Re', 'Wo_assumed', 'St_assumed'):
        p[k] = F(p[k])
syn = [p for p in pts if p['decision'] == 'include_synthesis' and p['usable'] == 'yes' and p['check_status'] not in ('disputed', 'rejected')
       and p['baseline_code'] != 'other_pulsation']      # against steady flow only
APPGRP = {'battery': 'Batteries', 'power_electronics': 'Electronics', 'server_chip': 'Electronics', 'electronics_heat_sink': 'Electronics',
          'channel': 'Electronics-framed channels', 'other': 'Electronics'}
GCOL = {'Batteries': C1, 'Electronics': C2, 'Electronics-framed channels': C3}
FAM_MARK = {'periodic': 'o', 'reciprocating': 's', 'intermittent': '^', 'jet': 'D'}
log = []

# ---------- fig_map ----------
fams = ['periodic', 'reciprocating', 'intermittent', 'jet', 'scheduled']
FCOL = {'periodic': C1, 'reciprocating': C2, 'intermittent': C3, 'jet': C4, 'scheduled': '#8c8c8c'}
apps = [('battery', 'Batteries'), ('power_electronics', 'Power electronics'), ('server_chip', 'Servers and chips'),
        ('electronics_heat_sink', 'Electronics heat sinks'), ('channel', 'Electronics-framed channels')]
fam_of = lambda s: 'scheduled' if s['decision'] == 'include_scheduled' else s['unsteady_type'].split(';')[0].strip()
fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.2, 2.9), gridspec_kw={'width_ratios': [1.15, 1], 'wspace': 0.55})
y = np.arange(len(apps))[::-1]
left = np.zeros(len(apps))
for f in fams:
    v = np.array([sum(1 for s in S if s['application'] == a and fam_of(s) == f) for a, _ in apps], float)
    a1.barh(y, v, left=left, height=0.55, color=FCOL[f], edgecolor=SURF, linewidth=1.0, label=f.capitalize() if f != 'scheduled' else 'Controller-scheduled')
    left += v
for yi, tot in zip(y, left):
    a1.text(tot + 0.4, yi, f'{int(tot)}', va='center', fontsize=7, color=INK)
a1.set_yticks(y); a1.set_yticklabels([n for _, n in apps]); a1.set_xlabel('included reports'); clean(a1, 'x')
oth = sum(1 for s in S if s['application'] not in dict(apps))
a1.set_title('(a) Application and flow family' + (f' ({oth} other)' if oth else ''), fontsize=8, color=INK, loc='left')
a1.legend(loc='upper center', bbox_to_anchor=(0.45, -0.2), ncol=3, fontsize=6.3, handlelength=1.0, columnspacing=0.8)
yrs = sorted({int(s['year']) for s in S})
yr = np.arange(min(yrs), max(yrs) + 1)
mcat = lambda m: 'Experiment' if m.startswith('experiment') else 'Both' if m.startswith('both') else 'Numerical'
bottom = np.zeros(len(yr))
for m, col in (('Numerical', C1), ('Experiment', C2), ('Both', C3)):
    v = np.array([sum(1 for s in S if int(s['year']) == t and mcat(s['method']) == m) for t in yr], float)
    a2.bar(yr, v, bottom=bottom, width=0.7, color=col, edgecolor=SURF, linewidth=1.0, label=m)
    bottom += v
a2.set_xlabel('publication year'); a2.set_ylabel('included reports'); clean(a2)
a2.set_title('(b) Year and method', fontsize=8, color=INK, loc='left'); a2.legend(fontsize=6.5, loc='upper left')
a2.set_xticks([t for t in yr if t % 4 == 2]); a2.tick_params(axis='x', labelsize=6.5)
from matplotlib.ticker import MaxNLocator
a2.yaxis.set_major_locator(MaxNLocator(integer=True)); a1.xaxis.set_major_locator(MaxNLocator(integer=True))
save(fig, 'fig_map')

# ---------- fig_wo_st ----------
def scatter(ax, xs, key, hollow=False):
    n = 0
    for g, col in GCOL.items():
        for f, mk in FAM_MARK.items():
            q = [p for p in xs if APPGRP.get(p['application'], 'Electronics') == g and p['family'] == f and p[key] is not None and p['thermal_change_pct'] is not None and p[key] > 0]
            if not q:
                continue
            n += len(q)
            ax.scatter([p[key] for p in q], [p['thermal_change_pct'] for p in q], s=26, marker=mk,
                       facecolor='none' if hollow else col, edgecolor=col if hollow else SURF, linewidth=1.0 if hollow else 0.8, zorder=3)
    ax.axhline(0, color=MUTED, lw=0.8, zorder=2)
    ax.set_xscale('log'); clean(ax, 'both')
    from matplotlib.ticker import FuncFormatter, NullFormatter, LogLocator
    ax.xaxis.set_major_locator(LogLocator(base=10, subs=(1.0, 3.0)))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f'{v:g}')); ax.xaxis.set_minor_formatter(NullFormatter())
    return n

fig = plt.figure(figsize=(7.2, 5.6))
gs = fig.add_gridspec(2, 2, hspace=0.42, wspace=0.12)
axs = [fig.add_subplot(gs[0, 0])]
axs.append(fig.add_subplot(gs[0, 1], sharey=axs[0])); axs.append(fig.add_subplot(gs[1, 0], sharey=axs[0]))
n1 = scatter(axs[0], syn, 'Wo'); axs[0].set_xlabel(r'$\it{Wo}$ (stated properties)'); axs[0].set_ylabel('thermal change vs own baseline (%)')
n2 = scatter(axs[1], [p for p in syn if p['Wo'] is None], 'Wo_assumed', hollow=True); axs[1].set_xlabel(r'$\it{Wo}$ (water at 25 °C assumed)')
plt.setp(axs[1].get_yticklabels(), visible=False)
n3 = scatter(axs[2], syn, 'St'); axs[2].set_xlabel(r'$\it{St}$ (stated properties)'); axs[2].set_ylabel('thermal change vs own baseline (%)')
from matplotlib.ticker import FuncFormatter, NullFormatter, LogLocator
axs[2].xaxis.set_major_locator(LogLocator(base=10, subs=(1.0,)))
axs[2].xaxis.set_major_formatter(FuncFormatter(lambda v, _: f'{v:g}'))
for ax, t, n in zip(axs, ('(a)', '(b)', '(c)'), (n1, n2, n3)):
    ax.set_title(f'{t}  n = {n} points', fontsize=7.5, color=INK, loc='left')
# (d) coverage: how many synthesis reports can be placed at each step (per report, rid level)
SYN_R = [s for s in S if s['decision'] == 'include_synthesis']
Wrows = rd('extraction', 'wo_st.csv')
has = lambda col: {w['rid'] for w in Wrows if (w.get(col) or '').strip() not in ('', 'nan')}
tc_r = {p['rid'] for p in syn if p['thermal_change_pct'] is not None}
both_r = {p['rid'] for p in syn if p['thermal_change_pct'] is not None and p['Wo'] is not None}
hyd_r = {p['rid'] for p in syn if p['dp_change_pct'] is not None or p['pp_change_pct'] is not None}
bars = [('Synthesis reports', len(SYN_R)), (r'Strict $\it{Wo}$ for any point', len(has('Wo') & {s['rid'] for s in SYN_R})),
        ('Signed thermal change (%)', len(tc_r)), ('Both on the same point', len(both_r)),
        ('Hydraulic change (%) stated', len(hyd_r))]
ad = fig.add_subplot(gs[1, 1]); yy = np.arange(len(bars))[::-1]
ad.barh(yy, [b[1] for b in bars], height=0.55, color=[C1] + [NR] * 4, edgecolor=SURF)
for yi, (lab, v) in zip(yy, bars):
    ad.text(v + 1, yi, str(v), va='center', fontsize=7, color=INK)
ad.set_yticks(yy); ad.set_yticklabels([b[0] for b in bars], fontsize=6.8); ad.yaxis.tick_right()
ad.set_xlim(0, len(SYN_R) * 1.15); ad.set_xlabel('reports'); clean(ad, 'x')
ad.spines['left'].set_visible(False); ad.spines['right'].set_visible(False)
ad.set_title('(d)  what can be placed', fontsize=7.5, color=INK, loc='left')
from matplotlib.lines import Line2D
h1 = [Line2D([], [], marker='o', ls='', markerfacecolor=c, markeredgecolor=SURF, markersize=6, label=g) for g, c in GCOL.items()]
h2 = [Line2D([], [], marker=m, ls='', markerfacecolor='#8c8c8c', markeredgecolor=SURF, markersize=6, label=f.capitalize()) for f, m in FAM_MARK.items()]
h3 = [Line2D([], [], marker='o', ls='', markerfacecolor='none', markeredgecolor='#8c8c8c', markersize=6, label=r'$\it{Wo}$ with water assumed')]
fig.legend(handles=h1 + h2 + h3, loc='lower center', ncol=4, fontsize=6.3, bbox_to_anchor=(0.5, -0.06), handletextpad=0.2, columnspacing=0.9)
save(fig, 'fig_wo_st')
log.append(f'fig_wo_st: strict Wo {n1} points, assumed-only Wo {n2}, strict St {n3}; coverage (reports): ' + '; '.join(f'{a} {b}' for a, b in bars))

# ---------- fig_cost ----------
fig, axs = plt.subplots(1, 2, figsize=(7.2, 2.8), sharey=True, gridspec_kw={'wspace': 0.12})
for ax, key, lab in ((axs[0], 'dp_change_pct', 'pressure-drop change (%)'), (axs[1], 'pp_change_pct', 'pumping-power or pumping-energy change (%)')):
    n = 0
    for g, col in GCOL.items():
        for f, mk in FAM_MARK.items():
            q = [p for p in syn if APPGRP.get(p['application'], 'Electronics') == g and p['family'] == f and p[key] is not None and p['thermal_change_pct'] is not None]
            if q:
                n += len(q)
                ax.scatter([p[key] for p in q], [p['thermal_change_pct'] for p in q], s=26, marker=mk, facecolor=col, edgecolor=SURF, linewidth=0.8, zorder=3)
    ax.axhline(0, color=MUTED, lw=0.8); ax.axvline(0, color=MUTED, lw=0.8)
    ax.set_xlabel(lab); clean(ax, 'both'); ax.set_title(f'n = {n} points', fontsize=7.5, color=INK, loc='left')
    log.append(f'fig_cost {key}: {n} points')
axs[0].set_ylabel('thermal change vs own baseline (%)')
fig.legend(handles=h1 + h2, loc='lower center', ncol=7, fontsize=6.3, bbox_to_anchor=(0.5, -0.1), handletextpad=0.2, columnspacing=0.9)
plt.close(fig)   # not used in the paper (only three points pair a thermal and a hydraulic change in percent); counts kept in the log

# ---------- fig_practice ----------
CS = {c['rid']: c for c in rd('extraction', 'coding_studies.csv')}
numr = [s['rid'] for s in S if not s['method'].startswith('experiment') and s['rid'] in CS]
items = [
    ('Mesh independence reported', 'mesh_code', {'study_reported', 'gci_reported'}),
    ('Grid convergence index reported', 'mesh_code', {'gci_reported'}),
    ('Time-step independence reported', 'timestep_code', {'study_reported'}),
    ('Cycles to periodic state stated', 'periodic_code', {'cycles_or_criterion_stated'}),
    ('Conjugate heat transfer (solid modelled)', 'cht_code', {'yes'}),
    ('Temperature-dependent properties', 'property_code', {'temperature_dependent'}),
    ('Validated against experiment', 'validation_code', {'own_experiment', 'literature_experiment'}),
    ('Flow model stated (laminar or turbulent)', 'flow_model', None),
]
rows = []
for name, k, yes in items:
    vals = [CS[r][k] for r in numr]
    if yes is None:
        y_ = sum(1 for v in vals if v not in ('not_stated', 'not_applicable', ''))
        na = sum(1 for v in vals if v == 'not_applicable')
    else:
        y_ = sum(1 for v in vals if v in yes)
        na = sum(1 for v in vals if v == 'not_applicable')
    rows.append((name, y_, len(vals) - na - y_, na))
fig, ax = plt.subplots(figsize=(7.2, 2.9))
yy = np.arange(len(rows))[::-1]
for yi, (name, a, b, na) in zip(yy, rows):
    tot = a + b
    ax.barh(yi, a, height=0.55, color=C1, edgecolor=SURF, linewidth=1.0)
    ax.barh(yi, b, left=a, height=0.55, color=NR, edgecolor=SURF, linewidth=1.0)
    ax.text(tot + 0.6, yi, f'{a} of {tot}', va='center', fontsize=6.8, color=INK)
ax.set_yticks(yy); ax.set_yticklabels([r[0] for r in rows]); ax.set_xlabel('reports with a numerical part (not applicable excluded)')
clean(ax, 'x')
ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=C1, label='reported or done'), plt.Rectangle((0, 0), 1, 1, color=NR, label='not reported or not done')],
          loc='lower center', bbox_to_anchor=(0.4, 1.0), ncol=2, fontsize=6.5)
from matplotlib.ticker import MaxNLocator
ax.xaxis.set_major_locator(MaxNLocator(integer=True))
save(fig, 'fig_practice')
with open(P('figures', 'fig_practice_data.csv'), 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['item', 'yes', 'no', 'not_applicable']); w.writerows(rows)
log.append(f'fig_practice: {len(numr)} numerical reports; ' + '; '.join(f'{r[0]} {r[1]}/{r[1] + r[2]}' for r in rows))
open(P('figures', 'figures_log.txt'), 'w').write('\n'.join(log) + '\n')
print('\n'.join(log))
