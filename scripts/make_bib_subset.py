#!/usr/bin/env python3
"""Build manuscript/refs_used.bib from the keys cited in manuscript/sections/*.tex and manuscript/tables/*.tex.
Every cited key must exist in refs.bib (DOI-verified entries only; a project rule); a missing key stops the build.
Cleans Crossref artefacts (HTML tags and entities) and maps non-Latin characters to LaTeX so pdflatex can set them; marks
preprints ("Preprint") as RSER asks. Also writes manuscript/cited_keys.csv (key, doi, first cited in) for the checks.
Run: python3 -I scripts/make_bib_subset.py"""
import csv, glob, html, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MS = os.path.join(ROOT, 'manuscript')
order, where = [], {}
for f in sorted(glob.glob(os.path.join(MS, 'sections', '*.tex'))) + sorted(glob.glob(os.path.join(MS, 'tables', '*.tex'))):
    for m in re.finditer(r'\\cite[tp]?\*?(?:\[[^\]]*\])?\{([^}]*)\}', open(f).read()):
        for k in m.group(1).split(','):
            k = k.strip()
            if k and k not in where:
                order.append(k); where[k] = os.path.basename(f)
bib = open(os.path.join(ROOT, 'refs.bib')).read()
entries = {}
for m in re.finditer(r'@(\w+)\{([^,\s]+),', bib):
    start = m.start()
    depth, i = 0, bib.index('{', start)
    for j in range(i, len(bib)):
        if bib[j] == '{':
            depth += 1
        elif bib[j] == '}':
            depth -= 1
            if depth == 0:
                break
    entries.setdefault(m.group(2), bib[start:j + 1])
missing = [k for k in order if k not in entries]
if missing:
    print('MISSING KEYS (not in refs.bib):', missing); sys.exit(1)
MAP = {'–': '--', '—': '---', '‐': '-', '‑': '-', '−': '-', '’': "'", '‘': "'", '“': '``', '”': "''", '×': '$\\times$',
       '±': '$\\pm$', '≤': '$\\leq$', '≥': '$\\geq$', '°': '\\textdegree{}', '℃': '\\textdegree{}C', '→': '$\\rightarrow$',
       '∼': '$\\sim$', '≈': '$\\approx$', '·': '$\\cdot$', '…': '\\ldots{}', '\u00a0': ' ', '\u2009': ' ', '\u200b': '',
       '²': '$^{2}$', '³': '$^{3}$', '₂': '$_{2}$', '₃': '$_{3}$', '₄': '$_{4}$', 'µ': '$\\mu$', 'μ': '$\\mu$'}
GREEK = {'α': 'alpha', 'β': 'beta', 'γ': 'gamma', 'δ': 'delta', 'ε': 'epsilon', 'θ': 'theta', 'λ': 'lambda', 'ν': 'nu',
         'π': 'pi', 'ρ': 'rho', 'σ': 'sigma', 'τ': 'tau', 'φ': 'phi', 'ω': 'omega', 'Δ': 'Delta', 'Ω': 'Omega'}


def clean(e):
    e = re.sub(r'</?(?:i|b|sub|sup|scp|mml:[a-z]+|mrow|mi|mn|mo|msub)[^>]*>', '', e)
    e = html.unescape(html.unescape(e))           # some records are double-encoded (&amp;amp;)
    for a, b in MAP.items():
        e = e.replace(a, b)
    for a, b in GREEK.items():
        e = e.replace(a, '$\\' + b + '$')
    e = re.sub(r'(?<!\\)([%&#])', r'\\\1', e)
    e = re.sub(r'url=\{[^}]*\},\s*', '', e)          # DOI is enough; RSER style shows the DOI
    e = re.sub(r',\s*month\s*=\s*(\{[^}]*\}|[A-Za-z]+)', '', e)   # months are not shown in the numbered style
    e = e.replace('©', '\\textcopyright{}').replace('¡', '!')
    return protect(e)


# The bibliography style sets titles in lower case: acronyms, formulas and proper names are braced. Author names recorded in
# capitals (or in lower case) are set in normal case.
KEEP = (r'CFD|HPC|BPNN|RVEA|RSM|NSGA-II|ERG|Al2O3|CPU|2D|3D|PCM|CNT|COB|LED|MHD|EPS|LiFePO4|TPMS|MPC|PRISMA|Womersley|Reynolds|'
        r'Nusselt|Strouhal|Prandtl|Tesla|Boltzmann|Schwartz-D|New European Driving Cycle|Li(?=-[Ii]on)|[LSUVTZ](?=-[Ss]haped)|'
        r'(?<=\d )W|(?<=\d)W')


def protect(e):
    m = re.search(r'\btitle\s*=\s*\{', e)
    if not m:
        return e
    i, d = m.end(), 1
    while d:
        d += {'{': 1, '}': -1}.get(e[i], 0); i += 1
    title = re.sub(r'(?<![A-Za-z{])(' + KEEP + r')(?![A-Za-z}])', r'{\1}', e[m.end():i - 1])
    e = e[:m.end()] + title + e[i - 1:]
    def name(a):
        return ' and '.join(', '.join('-'.join(w[:1].upper() + w[1:].lower() if (w.isupper() and len(w) > 2) or w.islower() else w
                                              for w in part.split('-')) for part in x.split(', '))
                            if re.search(r'^[A-Z-]{3,},|^[a-z]+, [a-z]+$', x) else x for x in a.split(' and '))
    return re.sub(r'\bauthor\s*=\s*\{([^}]*)\}', lambda m: 'author={' + name(m.group(1)) + '}', e, count=1)


# RSER guide (live, 20 Dec 2026): Vancouver style with journal names abbreviated by the List of Title Word Abbreviations
# and the shortened form of the last page (51-9). Words the list does not carry keep their usual form (Front, Electrif).
ABBR = {
    'ACS Omega': 'ACS Omega', 'AIChE Journal': 'AIChE J', 'ASME Journal of Heat and Mass Transfer': 'ASME J Heat Mass Transf',
    'Acta Innovations': 'Acta Innov', 'Annual Review of Heat Transfer': 'Annu Rev Heat Transf', 'Applied Energy': 'Appl Energy',
    'Applied Mathematical Modelling': 'Appl Math Model', 'Applied Thermal Engineering': 'Appl Therm Eng',
    'Applied and Computational Engineering': 'Appl Comput Eng', 'BMJ': 'BMJ', 'Batteries': 'Batteries',
    'Case Studies in Thermal Engineering': 'Case Stud Therm Eng', 'Energies': 'Energies', 'Energy': 'Energy',
    'Energy Conversion and Management': 'Energy Convers Manag', 'Energy Procedia': 'Energy Procedia',
    'Energy Sources, Part A: Recovery, Utilization, and Environmental Effects': 'Energy Sources Part A Recovery Util Environ Eff',
    'Engineering Applications of Computational Fluid Mechanics': 'Eng Appl Comput Fluid Mech',
    'Experimental Thermal and Fluid Science': 'Exp Therm Fluid Sci', 'Fluids': 'Fluids',
    'Frontiers in Heat and Mass Transfer': 'Front Heat Mass Transf', 'Frontiers in Mechanical Engineering': 'Front Mech Eng',
    'Heat Transfer Engineering': 'Heat Transf Eng', 'Heat Transfer---Asian Research': 'Heat Transf Asian Res',
    'IEEE Transactions on Components, Packaging and Manufacturing Technology': 'IEEE Trans Compon Packag Manuf Technol',
    'IEEE Transactions on Control Systems Technology': 'IEEE Trans Control Syst Technol',
    'IEEE Transactions on Transportation Electrification': 'IEEE Trans Transp Electrif',
    'Indian Journal of Science and Technology': 'Indian J Sci Technol',
    'International Communications in Heat and Mass Transfer': 'Int Commun Heat Mass Transf',
    'International Journal of Energy Research': 'Int J Energy Res',
    'International Journal of Heat and Mass Transfer': 'Int J Heat Mass Transf',
    'International Journal of Heat and Technology': 'Int J Heat Technol',
    'International Journal of Thermal Sciences': 'Int J Therm Sci',
    'JOURNAL OF TECHNOLOGY \\& INNOVATION': 'J Technol Innov', 'JSME International Journal Series B': 'JSME Int J Ser B',
    'Journal of Electronic Packaging': 'J Electron Packag', 'Journal of Energy Storage': 'J Energy Storage',
    'Journal of Fluid Mechanics': 'J Fluid Mech', 'Journal of Fluids Engineering': 'J Fluids Eng',
    'Journal of Heat Transfer': 'J Heat Transf', 'Journal of Heat and Mass Transfer Research': 'J Heat Mass Transf Res',
    'Journal of Physics: Conference Series': 'J Phys Conf Ser', 'Journal of Power Sources': 'J Power Sources',
    'Journal of The Electrochemical Society': 'J Electrochem Soc', 'Journal of Thermal Engineering': 'J Therm Eng',
    'Numerical Heat Transfer': 'Numer Heat Transf',
    'Numerical Heat Transfer, Part A: Applications': 'Numer Heat Transf Part A Appl', 'Physics of Fluids': 'Phys Fluids',
    'Physics of Fluids A: Fluid Dynamics': 'Phys Fluids A Fluid Dyn', 'Proceedings of the Physical Society': 'Proc Phys Soc',
    'Recent Progress in Science and Engineering': 'Recent Prog Sci Eng', 'Renewable Energy': 'Renew Energy',
    'Renewable and Sustainable Energy Reviews': 'Renew Sustain Energy Rev',
    'Sensors and Actuators A: Physical': 'Sens Actuators A Phys',
    'The Canadian Journal of Chemical Engineering': 'Can J Chem Eng', 'The Journal of Physiology': 'J Physiol',
    'The Physics of Fluids': 'Phys Fluids',
    'The Proceedings of Mechanical Engineering Congress, Japan': 'Proc Mech Eng Congr Jpn',
    'The Proceedings of the Thermal Engineering Conference': 'Proc Therm Eng Conf',
    'Thermal Science and Engineering Progress': 'Therm Sci Eng Prog'}


def vancouver(e, k):
    def journal(m):
        if m.group(1) not in ABBR:
            print('NO ABBREVIATION for journal', repr(m.group(1)), 'in', k); sys.exit(1)
        return 'journal={' + ABBR[m.group(1)] + '}'
    e = re.sub(r'\bjournal\s*=\s*\{([^}]*)\}', journal, e)
    year = int(re.search(r'\byear\s*=\s*\{?(\d{4})', e).group(1))
    if year < 2023:                                   # the journal took its present name in 2023
        e = e.replace('{ASME J Heat Mass Transf}', '{J Heat Transf}')
    e = re.sub(r'\bvolume=\{0+(\d+)\}', r'volume={\1}', e)
    def pages(m):
        a, b = m.group(1), m.group(2)
        if len(a) == len(b) and a != b:
            i = next(i for i in range(len(a)) if a[i] != b[i]); b = b[i:]
        return 'pages={' + a + '--' + b + '}'
    e = re.sub(r'\bpages\s*=\s*\{(\d+)--(\d+)\}', pages, e)
    e = e.replace('publisher={ASMEDC}', 'publisher={American Society of Mechanical Engineers}').replace('publisher={Begellhouse}', 'publisher={Begell House}')
    m = re.search(r'booktitle=\{SAE Technical Paper Series\}', e)
    if m:                                             # SAE papers are cited by paper number
        n = re.search(r'pages=\{([^}]*)\}', e).group(1)
        e = re.sub(r'^@inproceedings\{', '@misc{', e).replace(m.group(0), 'howpublished={SAE Technical Paper ' + n + '. SAE International}')
    return e


out, rows = [], []
for k in order:
    e = vancouver(clean(entries[k]), k)
    doi = (re.search(r'DOI=\{([^}]*)\}', e, re.I) or [None, ''])[1]
    if re.match(r'10\.(2139/ssrn|48550/arxiv|21203/rs|36227/techrxiv|20944/preprints)', doi, re.I) and 'note=' not in e:
        src = 'SSRN' if 'ssrn' in doi.lower() else 'arXiv' if 'arxiv' in doi.lower() else 'Research Square' if '21203' in doi else 'preprint server'
        e = re.sub(r'^@article\{', '@misc{', e)
        e = e.rstrip().rstrip('}').rstrip().rstrip(',') + ', howpublished={Preprint (not peer reviewed), ' + src + '} }'
    out.append(e); rows.append((k, doi, where[k]))
open(os.path.join(MS, 'refs_used.bib'), 'w').write('\n\n'.join(out) + '\n')
with open(os.path.join(MS, 'cited_keys.csv'), 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['key', 'doi', 'first_cited_in']); w.writerows(rows)
print(f'{len(order)} cited keys -> refs_used.bib')
