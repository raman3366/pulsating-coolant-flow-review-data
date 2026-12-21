#!/usr/bin/env python3
"""Fig. 2 (explanatory, drawn from scratch; no third-party figure is reproduced):
(a) the four unsteady-flow families of the review, as normalised inlet velocity u/u_m over two periods;
(b) the four liquid-cooling configurations covered, as generic sketches;
(c) the analytical oscillating velocity profile in a rigid circular duct (Womersley, J. Physiol. 1955) at three
    Womersley numbers, showing the near-wall velocity overshoot (Richardson annular effect) at high Wo.
Output: figures/fig_schematic.pdf/.png"""
import os
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyBboxPatch, Circle, FancyArrowPatch
from scipy.special import jv

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
INK, MUTED, GRID = '#191919', '#666666', '#d9d9d9'
S1, S2, S3 = '#257de0', '#f47230', '#00b894'          # validated categorical slots 1-3 (light surface)
plt.rcParams.update({'pdf.fonttype': 42, 'font.family': 'DejaVu Sans', 'font.size': 7.5, 'axes.edgecolor': MUTED, 'axes.labelcolor': INK,
                     'xtick.color': MUTED, 'ytick.color': MUTED, 'axes.linewidth': 0.6})
fig = plt.figure(figsize=(7.2, 7.6))
gs = fig.add_gridspec(3, 4, height_ratios=[1.0, 1.05, 1.15], hspace=0.62, wspace=0.42)

# (a) waveforms
t = np.linspace(0, 2, 2000)
waves = [
    ('Periodic (sinusoidal)', 1 + 0.6 * np.sin(2 * np.pi * t), 'A = 0.6 about the mean'),
    ('Intermittent (on-off)', np.where((t % 1) < 0.5, 2.0, 0.0), 'duty cycle 50 %'),
    ('Reciprocating', np.where((t % 1) < 0.5, 1.0, -1.0), 'direction reverses'),
    ('Pulsed jet', 1 + 1.2 * np.sin(2 * np.pi * t).clip(0) ** 3, 'pulses on a mean jet'),
]
for i, (name, u, note) in enumerate(waves):
    ax = fig.add_subplot(gs[0, i])
    ax.axhline(0, color=GRID, lw=0.6); ax.axhline(1, color=GRID, lw=0.6, ls=(0, (2, 2)))
    ax.plot(t, u, color=S1, lw=1.6)
    ax.set_title(name + '\n', fontsize=7.5, color=INK, pad=3)
    ax.text(0.5, 1.04, note, transform=ax.transAxes, fontsize=6, color=MUTED, ha='center', va='bottom')
    ax.set_xlim(0, 2); ax.set_ylim(-1.4, 2.5); ax.set_xticks([0, 1, 2]); ax.set_yticks([-1, 0, 1, 2])
    ax.set_xlabel('t / period', fontsize=7)
    if i == 0:
        ax.set_ylabel('u / u$_m$', fontsize=7)
    for s in ('top', 'right'):
        ax.spines[s].set_visible(False)
fig.text(0.07, 0.915, '(a)', fontsize=9, fontweight='bold', color=INK)

# (b) configurations
titles = ['Cold plate under cells', 'Mini/microchannel heat sink', 'Liquid jet on a chip', 'Single-phase immersion']
for i, ttl in enumerate(titles):
    ax = fig.add_subplot(gs[1, i]); ax.set_xlim(0, 10); ax.set_ylim(0, 10); ax.axis('off')
    ax.set_title(ttl, fontsize=7.5, color=INK, pad=3)
    if i == 0:
        for k in range(3):
            ax.add_patch(Rectangle((1 + k * 2.8, 4.2), 2.2, 4.6, fc='#e9e9e9', ec=MUTED, lw=0.6))
        ax.text(5, 6.5, 'cells', ha='center', fontsize=6, color=MUTED)
        ax.add_patch(Rectangle((0.6, 2.2), 8.8, 1.8, fc='#cce3fd', ec=MUTED, lw=0.6))
        ax.add_patch(FancyArrowPatch((1.0, 3.1), (9.0, 3.1), arrowstyle='-|>', mutation_scale=7, color=S1, lw=1.0))
        ax.text(5, 1.0, 'coolant in channels of the plate', ha='center', fontsize=5.6, color=MUTED)
    elif i == 1:
        ax.add_patch(Rectangle((1, 2.0), 8, 1.0, fc='#e9e9e9', ec=MUTED, lw=0.6)); ax.text(5, 1.1, 'heated base (device)', ha='center', fontsize=5.6, color=MUTED)
        for k in range(6):
            ax.add_patch(Rectangle((1.2 + k * 1.3, 3.0), 0.5, 4.5, fc='#bfbfbf', ec=MUTED, lw=0.5))
            if k < 5:
                ax.add_patch(Rectangle((1.7 + k * 1.3, 3.0), 0.8, 4.5, fc='#cce3fd', ec='none'))
                ax.add_patch(Circle((2.1 + k * 1.3, 5.25), 0.22, fc=S1, ec='none'))
        ax.add_patch(Rectangle((1, 7.5), 8, 0.7, fc='#e9e9e9', ec=MUTED, lw=0.6))
        ax.text(5, 8.9, 'flow into the page', ha='center', fontsize=5.6, color=MUTED)
    elif i == 2:
        ax.add_patch(Rectangle((3.6, 6.0), 2.8, 2.8, fc='#e9e9e9', ec=MUTED, lw=0.6)); ax.text(5, 9.2, 'nozzle', ha='center', fontsize=5.6, color=MUTED)
        ax.add_patch(FancyArrowPatch((5, 6.0), (5, 3.4), arrowstyle='-|>', mutation_scale=8, color=S1, lw=1.2))
        for dx in (-1, 1):
            ax.add_patch(FancyArrowPatch((5 + dx * 0.4, 3.1), (5 + dx * 3.6, 3.1), arrowstyle='-|>', mutation_scale=6, color=S1, lw=0.8))
        ax.add_patch(Rectangle((2.5, 1.8), 5, 1.0, fc='#bfbfbf', ec=MUTED, lw=0.6)); ax.text(5, 0.8, 'chip', ha='center', fontsize=5.6, color=MUTED)
    else:
        ax.add_patch(FancyBboxPatch((0.8, 1.2), 8.4, 7.6, boxstyle='round,pad=0,rounding_size=0.4', fc='#cce3fd', ec=MUTED, lw=0.6))
        for k in range(4):
            ax.add_patch(Rectangle((1.6 + k * 1.9, 2.4), 1.2, 4.6, fc='#e9e9e9', ec=MUTED, lw=0.6))
        ax.add_patch(FancyArrowPatch((0.2, 1.8), (1.6, 1.8), arrowstyle='-|>', mutation_scale=6, color=S1, lw=0.9))
        ax.add_patch(FancyArrowPatch((8.5, 8.0), (9.9, 8.0), arrowstyle='-|>', mutation_scale=6, color=S1, lw=0.9))
        ax.text(5, 7.7, 'dielectric liquid', ha='center', fontsize=5.8, color=INK)
        ax.text(5, 0.2, 'cells or boards in the liquid', ha='center', fontsize=5.6, color=MUTED)
fig.text(0.07, 0.605, '(b)', fontsize=9, fontweight='bold', color=INK)

# (c) Womersley oscillating profiles: u(r,t) ~ Re{ [1 - J0(i^{3/2} Wo r/R) / J0(i^{3/2} Wo)] e^{i w t} }
r = np.linspace(-1, 1, 401)
for i, (wo, col) in enumerate(((1.0, S1), (5.0, S2), (15.0, S3))):
    ax = fig.add_subplot(gs[2, i])
    a = (1j ** 1.5) * wo
    prof = 1 - jv(0, a * np.abs(r)) / jv(0, a)
    for ph, alpha in zip(np.linspace(0, np.pi, 5, endpoint=False), (1.0, 0.75, 0.55, 0.4, 0.3)):
        u = np.real(prof * np.exp(1j * ph))
        ax.plot(u / np.max(np.abs(prof)), r, color=col, lw=1.0, alpha=alpha)
    ax.axvline(0, color=GRID, lw=0.6)
    ax.set_title(f'$\\it{{Wo}}$ = {wo:g}', fontsize=7.5, color=INK, pad=3)
    ax.set_xlim(-1.25, 1.25); ax.set_ylim(-1, 1); ax.set_xticks([-1, 0, 1]); ax.set_yticks([-1, 0, 1])
    ax.set_xlabel('oscillating velocity (scaled)', fontsize=6.5)
    if i == 0:
        ax.set_ylabel(r'$\it{r}$ / $\it{R}$', fontsize=7)
    for s in ('top', 'right'):
        ax.spines[s].set_visible(False)
ax = fig.add_subplot(gs[2, 3]); ax.axis('off')
ax.text(0.0, 0.95, 'Analytical oscillating component\nin a rigid circular duct (five\nphases over half a cycle).\n\nLow $\\it{Wo}$: quasi-steady, parabolic.\nHigh $\\it{Wo}$: flat core and velocity\nmaxima near the wall (annular\neffect) within a Stokes layer of\nthickness ~ $\\it{R}$/$\\it{Wo}$.\n\n$\\it{Wo}$ = ($\\it{L}$/2)(2$\\pi\\it{f}$/$\\nu$)$^{1/2}$,\n$\\it{St}$ = $\\it{fL}$/$\\it{u}_m$, $\\it{A}$ = $\\it{u}_a$/$\\it{u}_m$.',
        fontsize=6.3, color=INK, va='top', linespacing=1.3)
fig.text(0.07, 0.30, '(c)', fontsize=9, fontweight='bold', color=INK)
for ext in ('pdf', 'png'):
    fig.savefig(os.path.join(ROOT, 'figures', f'fig_schematic.{ext}'), dpi=600 if ext == 'png' else None, bbox_inches='tight')
print('schematic written')
