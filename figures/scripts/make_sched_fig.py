#!/usr/bin/env python3
"""fig_sched: stated energy change of controller-scheduled flow against its reference. One line per report (first author and
year as in the reference list), grouped by the kind of reference; one mark per stated comparison, joined by the report's range.
Data: extraction/scheduled_savings.csv, in_figure = yes (scripts/merge_scheduled.py). Colour and shape = which energy was
counted; hollow = something besides the flow schedule also changed.
Run: .venv/bin/python -I figures/scripts/make_sched_fig.py"""
import csv, os, statistics, collections
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
P = lambda *a: os.path.join(ROOT, *a)
INK, MUTED, GRID, SURF = '#191919', '#666666', '#e3e3e3', '#ffffff'
COL = {'pump_hydraulic': ('#257de0', 'o', 'Pump energy or power'), 'pump_proxy': ('#f47230', 's', 'Pump proxy (run time, flow volume, cubed flow)'),
       'cooling_system': ('#00b894', 'D', 'Cooling system (compressor, chiller or fan; not always the pump)')}
GROUPS = [('equal_mean', 'Constant flow of equal mean rate'), ('smallest_constant', 'Smallest constant flow meeting the same limits'),
          ('controller', 'Another controller'), ('other_constant', 'Constant flow, relation to the schedule different or unstated'),
          ('on_rate_constant', "Constant flow at or above the schedule's on or peak rate")]
plt.rcParams.update({'pdf.fonttype': 42, 'font.family': 'DejaVu Sans', 'font.size': 7.2, 'axes.edgecolor': MUTED, 'axes.labelcolor': INK,
                     'xtick.color': MUTED, 'ytick.color': INK, 'axes.linewidth': 0.6, 'legend.frameon': False})
import re
R = [r for r in csv.DictReader(open(P('extraction', 'scheduled_savings.csv'))) if r['in_figure'] == 'yes']
names = collections.defaultdict(set)
for r in R:
    m = re.match(r'([a-z]+)(\d{4})', r['bibkey']); names[f'{m.group(1).capitalize()} {m.group(2)}'].add(r['rid'])     # as in the reference list
label = {}
for n, rids in names.items():
    for j, rid in enumerate(sorted(rids)):
        label[rid] = n + (' abcdef'[j + 1] if len(rids) > 1 else '')
XMAX, y, ys, labs, heads = 12, 0.0, [], [], []
rows = []
for k, head in GROUPS:
    g = collections.defaultdict(list)
    for r in R:
        if r['baseline_class'] == k:
            g[r['rid']].append(r)
    if not g:
        continue
    heads.append((y, head)); y -= 1.0
    for rid in sorted(g, key=lambda q: -statistics.median(float(r['change_use']) for r in g[q])):
        rows.append((y, rid, g[rid])); y -= 1.0
    y -= 0.35
H = 0.168 * -y + 0.7
fig, ax = plt.subplots(figsize=(7.2, H))
for y_, rid, rs in rows:
    x = [float(r['change_use']) for r in rs]; xin = [v for v in x if v <= XMAX]
    ax.plot([min(x), min(max(x), XMAX)], [y_, y_], color='#c9c9c9', lw=1.1, zorder=2, solid_capstyle='round')
    for r in sorted(rs, key=lambda r: not r['also_changed'].strip()):
        v = float(r['change_use']); c, mk, _ = COL[r['quantity']]; hollow = bool(r['also_changed'].strip())
        if v > XMAX:
            ax.annotate(f'+{v:.0f}% \u2192', (XMAX, y_), ha='right', va='center', fontsize=6.4, color=INK, zorder=4)
            continue
        ax.scatter(v, y_, s=21, marker=mk, facecolor=SURF if hollow else c, edgecolor=c if hollow else SURF, linewidth=1.0 if hollow else 0.6, zorder=3)
    ys.append(y_); labs.append(label[rid])
for y_, head in heads:
    ax.text(-104, y_, head, fontsize=7.2, color=INK, fontweight='bold', va='center', ha='left',
            bbox=dict(facecolor=SURF, edgecolor='none', pad=1.0), zorder=5)
ax.axvline(0, color=MUTED, lw=0.8, zorder=2)
ax.set_yticks(ys); ax.set_yticklabels(labs); ax.tick_params(axis='y', length=0)
ax.set_xlim(-104, XMAX); ax.set_ylim(y + 0.9, 0.7); ax.set_xticks(range(-100, XMAX, 20))
ax.set_xlabel('energy change of the scheduled flow against its reference (%)')
ax.grid(axis='x', color=GRID, lw=0.6); ax.set_axisbelow(True)
for sp in ('top', 'right', 'left'):
    ax.spines[sp].set_visible(False)
h = [Line2D([], [], marker=m, ls='', markerfacecolor=c, markeredgecolor=SURF, markersize=5.5, label=l) for c, m, l in COL.values()]
h += [Line2D([], [], marker='o', ls='', markerfacecolor=SURF, markeredgecolor='#8c8c8c', markersize=5, label='Hollow: more than the flow schedule changed')]
fig.legend(handles=h, loc='upper center', ncol=2, fontsize=6.6, bbox_to_anchor=(0.5, 0.045), handletextpad=0.3, columnspacing=1.5)
for ext in ('pdf', 'png'):
    fig.savefig(P('figures', f'fig_sched.{ext}'), dpi=600 if ext == 'png' else None, bbox_inches='tight')
print(len(R), 'rows', len({r['rid'] for r in R}), 'reports; off scale:', [(r['rid'], r['change_use']) for r in R if float(r['change_use']) > XMAX], 'height', round(H, 2))
