#!/usr/bin/env python3
"""Verify DOIs and build refs.bib (project brief §10 rule 1).

For each record (rid list from a file, or --all-included from screening/screening.csv):
  1. Crossref /works/{doi} (DataCite via doi.org for 10.48550 arXiv DOIs): title, authors, year, venue.
  2. Match against the screening record: title similarity >= 0.90, year within +/-1, first-author family name.
  3. Retraction: OpenAlex is_retracted (batched) and Crossref 'update-to'/'updated-by' retraction notices.
  4. BibTeX by content negotiation (https://doi.org/<doi>, Accept: application/x-bibtex), key = author+year+word.
Verified entries go to refs.bib; everything else to refs_unverified.md. Full log: refs_verification.csv.
Usage: python3 scripts/verify_dois.py rids.txt   |   python3 scripts/verify_dois.py --all-included
"""
import csv, difflib, json, os, re, sys, time, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from search_apis import S, get, ROOT, RAW

INCLUDED = {'core', 'fallback', 'maybe', 'mechanism', 'context_review', 'context_immersion', 'context_other'}

def nt(s):
    s = unicodedata.normalize('NFKD', re.sub(r'<[^>]+>', ' ', s or '')).encode('ascii', 'ignore').decode()
    return re.sub(r'[^a-z0-9]+', ' ', s.lower()).strip()

def family(name):
    name = unicodedata.normalize('NFKD', name or '').encode('ascii', 'ignore').decode().strip()
    return (name.split()[-1] if name else '').lower()

def crossref(doi):
    try:
        return get(f'https://api.crossref.org/works/{doi}', tries=4).json()['message']
    except Exception:
        return None

def bibtex(doi):
    for k in range(4):
        try:
            r = S.get(f'https://doi.org/{doi}', headers={'Accept': 'application/x-bibtex; charset=utf-8'}, timeout=60, allow_redirects=True)
            txt = r.content.decode('utf-8', errors='replace')  # doi.org sends no charset; requests would guess latin-1
            if r.status_code == 200 and txt.strip().startswith('@'): return txt.strip()
        except Exception:
            pass
        time.sleep(2 * (k + 1))
    return None

def csl(doi):
    try:
        r = S.get(f'https://doi.org/{doi}', headers={'Accept': 'application/vnd.citationstyles.csl+json'}, timeout=60)
        return r.json() if r.status_code == 200 else None
    except Exception:
        return None

def retracted_oa(dois):
    out = {}
    for i in range(0, len(dois), 50):
        js = get('https://api.openalex.org/works', {'filter': 'doi:' + '|'.join(dois[i:i + 50]), 'per-page': 200, 'select': 'doi,is_retracted'}).json()
        for w in js.get('results') or []:
            out[(w.get('doi') or '').lower().replace('https://doi.org/', '')] = w.get('is_retracted')
    return out

def make_key(meta_family, year, title, used):
    w = [x for x in nt(title).split() if len(x) > 3 and x not in {'with', 'from', 'using', 'under', 'study', 'novel', 'effect', 'effects', 'analysis', 'investigation', 'numerical', 'experimental'}]
    base = f"{re.sub(r'[^a-z]', '', meta_family) or 'anon'}{year or ''}{(w[0] if w else 'x')}"
    k, n = base, 1
    while k in used: n += 1; k = f'{base}{chr(96 + n)}'
    used.add(k); return k

def main():
    recs = {r['rid']: r for r in csv.DictReader(open(os.path.join(ROOT, 'screening', 'records.csv')))}
    if sys.argv[1] == '--all-included':
        sc = list(csv.DictReader(open(os.path.join(ROOT, 'screening', 'screening.csv'))))
        rids = [r['rid'] for r in sc if r['final_decision'] in INCLUDED]
    else:
        rids = [l.strip() for l in open(sys.argv[1]) if l.strip()]
    rows, used, bibs, unver = [], set(), [], []
    dois = [recs[r]['doi'] for r in rids if recs[r]['doi']]
    retr = retracted_oa(dois) if dois else {}
    for n, rid in enumerate(rids, 1):
        r = recs[rid]; doi = r['doi']
        row = {'rid': rid, 'doi': doi, 'title_record': r['title'], 'status': '', 'title_sim': '', 'year_record': r['year'],
               'year_doi': '', 'first_author_record': r['first_author'], 'first_author_doi': '', 'venue_doi': '', 'retracted': '', 'bibkey': '', 'notes': ''}
        if not doi:
            row['status'] = 'unverified: no DOI'; rows.append(row); unver.append(row); continue
        m = crossref(doi) if not doi.startswith('10.48550') else None
        if m:
            t = ' '.join(m.get('title') or []); au = m.get('author') or []
            fam = (au[0].get('family') or au[0].get('name') or '') if au else ''
            yr = None
            for k in ('published-print', 'published-online', 'issued'):
                dp = (m.get(k) or {}).get('date-parts')
                if dp and dp[0] and dp[0][0]: yr = dp[0][0]; break
            venue = ' '.join(m.get('container-title') or [])
            upd = [u.get('type') for u in (m.get('update-to') or []) + (m.get('updated-by') or [])]
        else:
            c = csl(doi)
            if not c:
                row['status'] = 'unverified: DOI does not resolve'; rows.append(row); unver.append(row); continue
            t = c.get('title') or ''; au = c.get('author') or []
            fam = (au[0].get('family') or au[0].get('literal') or '') if au else ''
            yr = ((c.get('issued') or {}).get('date-parts') or [[None]])[0][0]; venue = c.get('publisher') or c.get('container-title') or ''
            upd = []
        sim = difflib.SequenceMatcher(None, nt(r['title']), nt(t)).ratio()
        try: ydiff = abs(int(yr) - int(r['year']))
        except Exception: ydiff = 99
        fa_ok = family(r['first_author']) == nt(fam).split()[-1] if fam and r['first_author'] else False
        is_retr = bool(retr.get(doi)) or any('retract' in (u or '') for u in upd)
        row.update({'title_sim': round(sim, 3), 'year_doi': yr, 'first_author_doi': fam, 'venue_doi': venue, 'retracted': 'Y' if is_retr else ''})
        problems = []
        if sim < 0.90: problems.append(f'title sim {sim:.2f}')
        if ydiff > 1: problems.append(f'year {r["year"]} vs {yr}')
        if not fa_ok: problems.append(f'first author {r["first_author"]!r} vs {fam!r}')
        if is_retr: problems.append('RETRACTED or retraction notice')
        if any(u and ('correction' in u or 'erratum' in u) for u in upd): row['notes'] = 'has correction/erratum notice'
        if problems and (sim < 0.90 or is_retr or ydiff > 1):
            row['status'] = 'unverified: ' + '; '.join(problems); rows.append(row); unver.append(row); continue
        if problems: row['notes'] = (row['notes'] + '; ' if row['notes'] else '') + 'minor: ' + '; '.join(problems)
        bib = bibtex(doi)
        if not bib:
            row['status'] = 'verified metadata; BibTeX fetch failed'; rows.append(row); unver.append(row); continue
        key = make_key(nt(fam).split()[-1] if fam else 'anon', yr, t, used)
        bib = re.sub(r'^@(\w+)\{[^,]*,', lambda mm: f'@{mm.group(1)}{{{key},', bib, count=1)
        bibs.append(f'% {rid}\n{bib}'); row['bibkey'] = key; row['status'] = 'verified'; rows.append(row)
        if n % 25 == 0: print(f'{n}/{len(rids)} done')
        time.sleep(0.2)
    with open(os.path.join(ROOT, 'refs.bib'), 'w') as f:
        f.write('% R024 refs.bib: DOI-verified entries only (scripts/verify_dois.py). Do not add entries by hand.\n\n' + '\n\n'.join(bibs) + '\n')
    with open(os.path.join(ROOT, 'refs_verification.csv'), 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    with open(os.path.join(ROOT, 'refs_unverified.md'), 'w') as f:
        f.write('# Unverified references (never cite these until resolved)\n\n| rid | DOI | title | problem |\n|---|---|---|---|\n')
        for u in unver: f.write(f"| {u['rid']} | {u['doi']} | {u['title_record'][:100]} | {u['status']} |\n")
    print(f'verified {sum(1 for r in rows if r["status"] == "verified")} / {len(rows)}; unverified {len(unver)}')

if __name__ == '__main__':
    main()
