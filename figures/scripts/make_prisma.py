#!/usr/bin/env python3
"""PRISMA 2020 flow diagram from prisma_counts.csv -> figures/fig_prisma.pdf/.png (scripted; no external template)."""
import csv, os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
C = {}
for r in csv.DictReader(open(os.path.join(ROOT, 'prisma_counts.csv'))):
    k = r['item'].strip()
    if r['stage'] == 'other sources':
        k = 'OTHER: ' + k                      # keep the other-source rows apart from the database-route rows
    C[k] = r['n']
g = lambda k: f"{int(C[k]):,}" if C.get(k, '').strip().isdigit() else '?'
db = int(C['database records, total']); oth = sum(int(v) for k, v in C.items() if k.startswith('other method:') and v.isdigit())
sb = sum(int(v) for k, v in C.items() if k.startswith('other method: citation') and v.isdigit())
lists = oth - sb
LAB = {'FT1': 'coolant is air only', 'FT2': 'coolant flow not time-varying', 'FT3': 'no battery or electronics framing',
       'FT4': 'no thermal outcome', 'FT5': 'duplicate report of an included study', 'FT6': 'not primary research',
       'FT7': 'two-phase or heat pipe only', 'FT9': 'other reasons'}
exc = {k.split(',', 1)[1].strip().split(':')[0]: v for k, v in C.items() if k.startswith('excluded, FT')}
ex_lines = '\n'.join(f"{LAB.get(k, k)}: {v}" for k, v in sorted(exc.items()))
bg = sum(int(C[f'passed to full-text stage: {k}']) for k in ('mechanism', 'context_review', 'context_immersion', 'context_other'))

plt.rcParams.update({'pdf.fonttype': 42, 'font.family': 'DejaVu Sans', 'font.size': 7.5})
fig, ax = plt.subplots(figsize=(7.2, 8.4)); ax.set_xlim(0, 100); ax.set_ylim(0, 100); ax.axis('off')
INK, EDGE, FILL, SIDE = '#191919', '#666666', '#ffffff', '#f4f4f4'

def box(x, y, w, h, text, fill=FILL, bold=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0.4,rounding_size=1.2', fc=fill, ec=EDGE, lw=0.8))
    ax.text(x + w / 2, y + h / 2, text, ha='center', va='center', color=INK, fontsize=7.2, wrap=True,
            fontweight='bold' if bold else 'normal', linespacing=1.25)

def arrow(x1, y1, x2, y2):
    ax.annotate('', xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle='-|>', color=EDGE, lw=0.8, shrinkA=0, shrinkB=0))

for y, lab in ((92, 'Identification'), (66, 'Screening'), (33, 'Retrieval and\neligibility'), (6, 'Included')):
    ax.text(1, y, lab, rotation=90, ha='left', va='center', fontsize=8, fontweight='bold', color=EDGE)
L, W = 8, 46; R, RW = 60, 39
box(L, 86, W, 12, f"Records identified (n = {db + oth:,})\nDatabases (OpenAlex, Semantic Scholar,\nCrossref, arXiv): {db:,}\nOther lists: {lists:,}; citation searching: {sb:,}")
box(R, 86, RW, 12, f"Removed before screening:\nduplicates (n = {g('duplicates removed, total')})\nmarked ineligible by automation\n(citation records without an unsteady-flow\nterm; n = {g('marked ineligible by automation (citation searching, no unsteady-flow term)')})", SIDE)
arrow(L + W, 92, R, 92)
box(L, 70, W, 9, f"Records screened (title and abstract)\n(n = {g('records screened (title/abstract)')}; dual-screened sample\nn = {g('dual-screened records (blind second screener)')})")
arrow(L + W / 2, 86, L + W / 2, 79)
box(R, 70, RW, 9, f"Records excluded (n = {g('records excluded')})", SIDE)
arrow(L + W, 74.5, R, 74.5)
box(L, 53, W, 10, f"Records in the review's scope:\ncore immersion {C['passed to full-text stage: core']}, other liquid cooling {C['passed to full-text stage: fallback']},\nundecided {C['undecided: maybe']}")
arrow(L + W / 2, 70, L + W / 2, 63)
box(R, 52, RW, 12, f"Background literature, not assessed as\nprimary studies (n = {bg:,}): mechanism\nstudies {C['passed to full-text stage: mechanism']}, reviews {C['passed to full-text stage: context_review']},\nsteady immersion {C['passed to full-text stage: context_immersion']}, other {C['passed to full-text stage: context_other']}", SIDE)
arrow(L + W, 61, R, 61)
box(L, 38, W, 9, f"Reports sought for retrieval (n = {g('reports sought for retrieval')})\n(photovoltaic and other applications\nremoved by the scope decision: 11)")
arrow(L + W / 2, 53, L + W / 2, 47)
box(R, 38, RW, 9, f"Reports not retrieved (n = {g('reports not retrieved')})", SIDE)
arrow(L + W, 42.5, R, 42.5)
box(L, 22, W, 9, f"Reports assessed for eligibility\n(full text; n = {g('reports assessed for eligibility (full text)')})")
arrow(L + W / 2, 38, L + W / 2, 31)
box(R, 17, RW, 17, f"Reports excluded (n = {g('reports excluded')}):\n{ex_lines}", SIDE)
arrow(L + W, 26.5, R, 26.5)
inc_key = [k for k in C if k.startswith('reports included')][0]
stud_key = [k for k in C if k.startswith('studies included')][0]
box(L, 1, W, 12, f"Reports included (n = {g(inc_key)}) in {g(stud_key)} studies\n(same-rig reports grouped)\nquantitative synthesis set: {g('quantitative synthesis set (periodic, reciprocating, intermittent, jet)')}\ncontroller-scheduled flow: {g('controller-scheduled flow (separate section)')}", bold=False)
oth_key = [k for k in C if k.startswith('OTHER: report from another source')]
if oth_key:
    box(R, 2, RW, 9, "Other source: 1 author-supplied\nreport outside the search records,\nassessed and excluded (air cooling only)", SIDE)
arrow(L + W / 2, 22, L + W / 2, 13)
os.makedirs(os.path.join(ROOT, 'figures'), exist_ok=True)
for ext in ('pdf', 'png'):
    fig.savefig(os.path.join(ROOT, 'figures', f'fig_prisma.{ext}'), dpi=600 if ext == 'png' else None, bbox_inches='tight')
print('PRISMA figure written')
