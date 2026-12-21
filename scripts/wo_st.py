#!/usr/bin/env python3
"""(13/29) E03: compute Womersley number, Strouhal number, amplitude ratio and mean Reynolds number for each operating
point, from inputs copied from the papers with their units and locators (extraction/wo_st_inputs.csv). Every unit
conversion and every calculation is done here, in code; nothing is estimated. A quantity is computed only when all of
its inputs are present; otherwise it is left empty and the missing input is named.

Definitions (one convention for every study; a paper's own Wo/St, which may use another length scale or omega in place
of f, stays in Wo_reported / St_reported):
    omega = 2*pi*f
    Wo    = (L/2) * sqrt(omega / nu)          L = hydraulic diameter D_h (or as given in L_def: channel height, jet
                                              orifice/nozzle diameter, ...; the definition is carried to the output)
    St    = f * L / u_mean
    A     = u_amp / u_mean  (or the paper's own amplitude ratio, with its definition)   A > 1 means flow reversal
    Re    = u_mean * L / nu
Inputs per point (columns of extraction/wo_st_inputs.csv, values exactly as the paper gives them):
    point_id, rid, L_value, L_unit, L_def, L_src,
    f_value, f_unit (Hz | rad/s | s^-1 | period_s | period_ms | period_min | reversal_interval_s | rpm), f_src,
    u_value, u_unit (m/s | mm/s | cm/s), u_src,
    Q_value, Q_unit (m3/s | L/min | mL/min | mL/s | L/h | GPM | kg/s | g/s), area_value, area_unit (m2 | mm2 | cm2 | um2),
    n_channels (flow split over n identical channels of that area; empty = 1), Q_src,
    Re_stated, Re_src, amp_value, amp_def (ratio_u | ratio_Q | ratio_other | u_amp_m/s | u_amp_mm/s | text), amp_src,
    nu_value, nu_unit (m2/s | mm2/s | cSt), mu_value, mu_unit (Pa s | mPa s | cP | kg/(m s)), rho_value, rho_unit (kg/m3 | g/cm3),
    fluid, T_C, prop_src, note
  Velocity: u_value if given; else Q / (area * n_channels) (mass flow divided by rho first); else Re_stated * nu / L,
  except for the reports listed with a reason in extraction/wo_st_no_re_velocity.csv.
- Reports whose plotted inlet flow does not have the stated frequency get no Wo or St (extraction/wo_st_frequency_not_applied.csv).
  Viscosity: nu_value; else mu / rho; else CoolProp for pure water at a temperature the paper states (T_C).
  When a water row has no T_C, the study-level inlet temperature stated in the paper (extraction/wo_st_property_temps.csv,
  checker-confirmed, with locator) is used.
ASSUMED variant (separate columns Wo_assumed, St_assumed, Re_assumed, A_assumed; basis_assumed): for water rows whose
  paper states neither properties nor a temperature, nu is taken for water at 25 C and the spread for 20-40 C is given
  (Wo_assumed_range). These are NOT stated values; they are for orientation only and are flagged everywhere.
Output: extraction/wo_st.csv, with the paper's own Wo_reported / St_reported (extraction.csv) alongside.
Run: .venv/bin/python -I scripts/wo_st.py [inputs.csv output.csv]
"""
import csv, math, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INP = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'extraction', 'wo_st_inputs.csv')
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, 'extraction', 'wo_st.csv')

LEN = {'m': 1, 'mm': 1e-3, 'cm': 1e-2, 'um': 1e-6, 'µm': 1e-6, 'μm': 1e-6, 'in': 0.0254}
VEL = {'m/s': 1, 'mm/s': 1e-3, 'cm/s': 1e-2}
VOLQ = {'m3/s': 1, 'l/min': 1e-3 / 60, 'ml/min': 1e-6 / 60, 'ml/s': 1e-6, 'l/h': 1e-3 / 3600, 'l/s': 1e-3,
        'gpm': 3.785411784e-3 / 60, 'm3/h': 1 / 3600, 'cm3/min': 1e-6 / 60, 'ul/min': 1e-9 / 60, 'μl/min': 1e-9 / 60}
MASSQ = {'kg/s': 1, 'g/s': 1e-3, 'kg/h': 1 / 3600, 'g/min': 1e-3 / 60}
AREA = {'m2': 1, 'mm2': 1e-6, 'cm2': 1e-4, 'um2': 1e-12, 'μm2': 1e-12}
NU = {'m2/s': 1, 'mm2/s': 1e-6, 'cst': 1e-6}
MU = {'pa s': 1, 'pa·s': 1, 'kg/(m s)': 1, 'kg/m s': 1, 'kg/(m·s)': 1, 'mpa s': 1e-3, 'mpa·s': 1e-3, 'cp': 1e-3}
RHO = {'kg/m3': 1, 'g/cm3': 1000, 'g/ml': 1000}
WATER = {'water', 'deionized water', 'deionised water', 'di water', 'distilled water', 'de-ionized water',
         'de-ionised water', 'pure water'}


def fnum(x):
    """A single number; '1.2e-3', '1.2 x 10^-3', '1.2×10−3' accepted. Ranges or text give None."""
    s = str(x or '').strip().replace('−', '-').replace('–', '-').replace(',', '')
    m = re.fullmatch(r'([-+]?\d*\.?\d+)\s*(?:[x×*]\s*10\s*\^?\s*([-+]?\d+))?', s)
    if m:
        return float(m.group(1)) * (10 ** int(m.group(2)) if m.group(2) else 1)
    try:
        return float(s)
    except ValueError:
        return None


def unit(table, u):
    k = (u or '').strip().lower().replace('³', '3').replace('²', '2').replace('^', '').replace('·', ' ').replace('  ', ' ')
    return table.get(k) if k in table else table.get(k.replace(' ', ''))


def nu_water(T_C):
    from CoolProp.CoolProp import PropsSI
    T = T_C + 273.15
    return PropsSI('V', 'T', T, 'P', 101325, 'Water') / PropsSI('D', 'T', T, 'P', 101325, 'Water')


def freq(v, u):
    u = (u or '').strip().lower()
    if v is None or v <= 0:
        return None, ''
    if u in ('hz', 's^-1', 's-1', '1/s'):
        return v, ''
    if u == 'rad/s':
        return v / (2 * math.pi), 'f = omega/(2 pi)'
    if u == 'rpm':
        return v / 60, 'f = rpm/60'
    if u in ('period_s', 'period_ms', 'period_min'):
        T = v * {'period_s': 1, 'period_ms': 1e-3, 'period_min': 60}[u]
        return 1 / T, 'f = 1/period'
    if u == 'reversal_interval_s':
        return 1 / (2 * v), 'f = 1/(2 x interval between reversals)'
    return None, f'unknown f unit {u}'


TEMPS = {}
_tp = os.path.join(ROOT, 'extraction', 'wo_st_property_temps.csv')
if len(sys.argv) <= 1 and os.path.exists(_tp):
    TEMPS = {t['rid']: t for t in csv.DictReader(open(_tp))}
DH = {}
_dh = os.path.join(ROOT, 'extraction', 'wo_st_dh.csv')
if len(sys.argv) <= 1 and os.path.exists(_dh):
    DH = {d['rid']: d for d in csv.DictReader(open(_dh))}
NO_RE_U = set()      # reports whose stated Re must not be turned into a velocity (reason in the file)
_nr = os.path.join(ROOT, 'extraction', 'wo_st_no_re_velocity.csv')
if len(sys.argv) <= 1 and os.path.exists(_nr):
    NO_RE_U = {d['rid'] for d in csv.DictReader(open(_nr))}
NO_F = set()         # reports whose plotted inlet flow does not have the stated frequency (reason in the file)
_nf = os.path.join(ROOT, 'extraction', 'wo_st_frequency_not_applied.csv')
if len(sys.argv) <= 1 and os.path.exists(_nf):
    NO_F = {d['rid'] for d in csv.DictReader(open(_nf))}
REP = {}
_ex = os.path.join(ROOT, 'extraction.csv')
if len(sys.argv) <= 1 and os.path.exists(_ex):
    REP = {x['id']: x for x in csv.DictReader(open(_ex))}


def base_id(pid):
    m = re.match(r'^(R\d+-p\d+)', pid)
    return m.group(1) if m else pid


def compute(L, f, nu, r, rho):
    """velocity, Wo, St, A, Re and their flags for one set of inputs"""
    flags = []
    u, u_how = None, ''
    if fnum(r['u_value']) and unit(VEL, r['u_unit']):
        u, u_how = fnum(r['u_value']) * unit(VEL, r['u_unit']), 'stated u'
    elif fnum(r['Q_value']) and fnum(r['area_value']) and unit(AREA, r['area_unit']):
        n = fnum(r.get('n_channels')) or 1
        A_m2 = fnum(r['area_value']) * unit(AREA, r['area_unit']) * n
        if unit(VOLQ, r['Q_unit']):
            u, u_how = fnum(r['Q_value']) * unit(VOLQ, r['Q_unit']) / A_m2, 'u = Q/A'
        elif unit(MASSQ, r['Q_unit']) and rho:
            u, u_how = fnum(r['Q_value']) * unit(MASSQ, r['Q_unit']) / rho / A_m2, 'u = mdot/(rho A)'
        else:
            flags.append(f"Q unit? {r['Q_unit']}")
    Re_st = fnum(r['Re_stated'])
    if u is None and Re_st and L and nu and r['rid'] in NO_RE_U:
        flags.append('velocity not derived from Re (basis unclear; wo_st_no_re_velocity.csv)')
    elif u is None and Re_st and L and nu:
        u, u_how = Re_st * nu / L, 'u = Re*nu/L'
    if u_how and u_how != 'stated u':
        flags.append(u_how)
    A = None
    amp_v, amp_d = fnum(r['amp_value']), (r['amp_def'] or '').strip()
    if amp_v is not None and amp_d.startswith('ratio'):
        A = amp_v
    elif amp_v is not None and amp_d in ('u_amp_m/s', 'u_amp_mm/s') and u:
        A = amp_v * (1 if amp_d == 'u_amp_m/s' else 1e-3) / u; flags.append('A = u_amp/u_mean')
    Wo = (L / 2) * math.sqrt(2 * math.pi * f / nu) if (L and f and nu) else None
    St = f * L / u if (L and f and u) else None
    Re = u * L / nu if (u and L and nu) else Re_st
    if Re_st and u and L and nu and u_how != 'u = Re*nu/L':
        rc = u * L / nu
        if abs(rc - Re_st) / Re_st > 0.15:
            flags.append(f'Re check: computed {rc:.3g} vs stated {Re_st:g}')
    return u, Wo, St, A, Re, flags


out = []
for r in csv.DictReader(open(INP)):
    flags = []
    L = (fnum(r['L_value']) or 0) * (unit(LEN, r['L_unit']) or 0) or None
    if r['L_value'] and L is None:
        flags.append(f"L unit? {r['L_unit']}")
    d = DH.get(r['rid'])
    if d and L and abs(L - float(d['applies_to_L_mm']) * 1e-3) < 1e-9:
        H = float(d['H_mm']) * 1e-3
        if d['formula'] == 'rect':
            Wd = float(d['W_mm']) * 1e-3
            L = 2 * Wd * H / (Wd + H)
            flags.append(f"L = D_h = 2WH/(W+H) from stated W {d['W_mm']} mm, H {d['H_mm']} mm")
        elif d['formula'] == 'twice':
            L = 2 * H
            flags.append(f"L = D_h = 2H (paper's definition), H {d['H_mm']} mm")
    f, how = freq(fnum(r['f_value']), r['f_unit'])
    if how:
        flags.append(how)
    if r['rid'] in NO_F:
        f = None; flags.append('stated frequency not used (the plotted inlet flow is far slower; wo_st_frequency_not_applied.csv)')
    nu, nu_how = None, ''
    if fnum(r['nu_value']) and unit(NU, r['nu_unit']):
        nu, nu_how = fnum(r['nu_value']) * unit(NU, r['nu_unit']), 'stated nu'
    elif fnum(r['mu_value']) and fnum(r['rho_value']) and unit(MU, r['mu_unit']) and unit(RHO, r['rho_unit']):
        nu = fnum(r['mu_value']) * unit(MU, r['mu_unit']) / (fnum(r['rho_value']) * unit(RHO, r['rho_unit']))
        nu_how = 'stated mu / rho'
    elif fnum(r['T_C']) is not None and r['fluid'].strip().lower() in WATER:
        nu, nu_how = nu_water(fnum(r['T_C'])), f"CoolProp water at {fnum(r['T_C']):g} C"
    elif r['rid'] in TEMPS and r['fluid'].strip().lower() in WATER:
        t = TEMPS[r['rid']]
        nu, nu_how = nu_water(float(t['T_C'])), f"CoolProp water at {t['T_C']} C (stated: {t['T_stated']}; {t['src']})"
    rho = (fnum(r['rho_value']) or 0) * (unit(RHO, r['rho_unit']) or 0) or None
    u, Wo, St, A, Re, fl = compute(L, f, nu, r, rho)
    flags += fl
    g = lambda x, p=3: '' if x is None else f'{x:.{p}g}'
    extra = {}
    if nu is None and r['fluid'].strip().lower() in WATER:
        nu25 = nu_water(25)
        ua, Woa, Sta, Aa, Rea, _ = compute(L, f, nu25, r, rho)
        rng = ''
        if Woa:
            w20, w40 = ((L / 2) * math.sqrt(2 * math.pi * f / nu_water(T)) for T in (20, 40))
            rng = f'{w20:.3g}-{w40:.3g}'
        extra = dict(Wo_assumed=g(Woa), Wo_assumed_range=rng, St_assumed=g(Sta), Re_assumed=g(Rea, 4), A_assumed=g(Aa),
                     basis_assumed='ASSUMED water nu at 25 C (not stated by the paper); Wo range for 20-40 C')
    rep = REP.get(base_id(r['point_id']), {})
    missing = [n for n, ok in (('L', L), ('f', f), ('nu', nu), ('u_mean', u)) if not ok]
    out.append(dict(r, L_m=g(L, 4), f_Hz=g(f, 4), nu_m2_s=g(nu, 4), nu_how=nu_how, u_mean_m_s=g(u, 4),
                    Wo=g(Wo), St=g(St), A=g(A), Re_mean=g(Re, 4), missing=' '.join(missing), flags='; '.join(flags),
                    Wo_reported=rep.get('Wo_reported', ''), St_reported=rep.get('St_reported', ''),
                    Wo_assumed=extra.get('Wo_assumed', ''), Wo_assumed_range=extra.get('Wo_assumed_range', ''),
                    St_assumed=extra.get('St_assumed', ''), Re_assumed=extra.get('Re_assumed', ''),
                    A_assumed=extra.get('A_assumed', ''), basis_assumed=extra.get('basis_assumed', '')))
cols = list(out[0].keys()) if out else []
with open(OUT, 'w', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=cols); w.writeheader(); w.writerows(out)
print(f'{len(out)} points: Wo {sum(1 for o in out if o["Wo"])}, St {sum(1 for o in out if o["St"])}, '
      f'A {sum(1 for o in out if o["A"])}, Re {sum(1 for o in out if o["Re_mean"])}')
