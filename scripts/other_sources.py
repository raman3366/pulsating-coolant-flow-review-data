#!/usr/bin/env python3
"""Records from other sources (PRISMA 'other methods'): the earlier bibliography of the authors and the list of known papers.

earlier work of the authors DOIs and project brief DOIs are looked up in OpenAlex in batches (filter=doi:a|b|..., 1 credit per request).
Known-paper items without a DOI are resolved by Crossref title search and accepted only at title similarity >= 0.90.
Writes search/records_other.jsonl and appends to search/query_log.csv.
"""
import difflib, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from search_apis import get, oa_norm, OA_SELECT, norm_doi, log_row, now, cr_norm, ROOT, RAW

AUTH_BIB = 'earlier reference list of the authors (BibTeX)'

KNOWN = [  # (label, doi or '', title for lookup)
    ('Ye2021 review', '', 'A comprehensive review of pulsating flow on heat transfer enhancement'),
    ('Li&Li2021 PHP CPU', '10.3389/fenrg.2021.755019', ''),
    ('Abd2026 immersion review', '10.21926/rpse.2604024', ''),
    ('Nisar&Banerjee immersion DC review', '', 'Immersion Cooling in Data Centers: A Comprehensive Review of Benefits, Challenges, and Future Directions'),
    ('Multiscale LIB thermal safety 2026', '10.1007/s41918-026-00291-2', ''),
    ('Zhang2026 RSC Adv hybrid', '', 'Thermal management of lithium-ion batteries: from single cooling to hybrid cooling'),
    ('Choudhari oscillating review', '10.1080/15567036.2022.2113932', ''),
    ('Suresh2025 RSER', '', 'Advances in battery thermal management for electric vehicles: hybrid PCM-metal foam and immersion cooling'),
    ('Roe2022 JPS review', '10.1016/j.jpowsour.2022.231094', ''),
    ('Balazadeh Koucheh 2026', '', 'Comprehensive evaluation of battery cooling mechanisms including two-phase immersion with 3M Novec 7000 and 7100'),
    ('arXiv 2404.14428', '10.48550/arxiv.2404.14428', ''),
    ('Akcay&Akdag 2023 JEHT', '10.1615/jenhheattransf.2023047227', ''),
    ('Ibrahim2023 CPV pulsating', '', 'Cooling of concentrated photovoltaic cells - a review and the perspective of pulsating flow cooling'),
    ('IJHT 2025 wavy pulsating', '10.18280/ijht.430635', ''),
    ('Liu2023 ApEn equalization', '', 'The electro-thermal equalization behaviors of battery modules with immersion cooling'),
]

def norm(s):
    return re.sub(r'[^a-z0-9]+', ' ', (s or '').lower()).strip()

def bib_dois(path):
    txt = open(path).read()
    return sorted({norm_doi(d) for d in re.findall(r'\bdoi\s*=\s*[{"]([^}"]+)[}"]', txt, re.I)})

def oa_by_dois(dois, tag, page_tag):
    out, files = [], []
    for i in range(0, len(dois), 50):
        chunk = dois[i:i + 50]
        r = get('https://api.openalex.org/works', {'filter': 'doi:' + '|'.join(chunk), 'per-page': 200, 'select': OA_SELECT})
        js = r.json(); fn = os.path.join(RAW, f'{page_tag}_p{i // 50 + 1:03d}.json'); json.dump(js, open(fn, 'w')); files.append(os.path.basename(fn))
        out += [oa_norm(w, tag, 'other') for w in js.get('results') or []]
        print(f"{page_tag}: batch {i // 50 + 1}, got {len(out)}, credits left {r.headers.get('X-RateLimit-Remaining')}")
    return out, files

def main():
    recs = []
    # the earlier bibliography of the authors
    d = bib_dois(AUTH_BIB)
    got, files = oa_by_dois(d, 'OT-AUTHBIB', 'OT-AUTHBIB')
    found = {x['doi'] for x in got}
    miss = [x for x in d if x not in found]
    log_row({'date_utc': now(), 'source': 'Other: the earlier bibliography of the authors', 'qid': 'OT-AUTHBIB', 'scope': 'other',
             'query': AUTH_BIB, 'filters': 'OpenAlex doi lookup', 'hits_reported': len(d), 'retrieved': len(got), 'kept': len(got),
             'raw_files': ' '.join(files), 'notes': f'not in OpenAlex: {"; ".join(miss)}'})
    for m in miss:  # fall back to Crossref for DOIs OpenAlex lacks
        try:
            it = get(f'https://api.crossref.org/works/{m}').json()['message']; got.append(cr_norm(it, 'OT-AUTHBIB', 'other'))
        except Exception as e:
            print('  crossref miss', m, e)
    recs += got
    # project brief list
    hv, notes = [], []
    with_doi = [x[1] for x in KNOWN if x[1]]
    g2, files2 = oa_by_dois(with_doi, 'OT-KNOWN', 'OT-KNOWN')
    hv += g2; found = {x['doi'] for x in g2}
    for lab, doi, title in KNOWN:
        if doi and doi in found: continue
        if doi:
            try:
                it = get(f'https://api.crossref.org/works/{doi}').json()['message']; hv.append(cr_norm(it, 'OT-KNOWN', 'other')); continue
            except Exception as e:
                notes.append(f'{lab}: DOI {doi} not found ({e})'); continue
        js = get('https://api.crossref.org/works', {'query.bibliographic': title, 'rows': 5,
                 'select': 'DOI,title,abstract,issued,published-print,published-online,container-title,author,type,is-referenced-by-count'}).json()
        best, bs = None, 0
        for it in js['message']['items']:
            sim = difflib.SequenceMatcher(None, norm(title), norm(' '.join(it.get('title') or []))).ratio()
            if sim > bs: best, bs = it, sim
        if best and bs >= 0.90:
            hv.append(cr_norm(best, 'OT-KNOWN', 'other')); notes.append(f'{lab}: title match {bs:.2f} -> {best.get("DOI")}')
        else:
            notes.append(f'{lab}: UNRESOLVED (best sim {bs:.2f}: {(best or {}).get("DOI")})')
    log_row({'date_utc': now(), 'source': 'Other: list of known papers', 'qid': 'OT-KNOWN', 'scope': 'other',
             'query': 'list of known papers', 'filters': 'OpenAlex doi lookup; Crossref title search (sim>=0.90)', 'hits_reported': len(KNOWN),
             'retrieved': len(hv), 'kept': len(hv), 'raw_files': ' '.join(files2), 'notes': ' | '.join(notes)})
    print('\n'.join(notes))
    recs += hv
    with open(os.path.join(ROOT, 'search', 'records_other.jsonl'), 'w') as fh:
        for x in recs: fh.write(json.dumps(x, ensure_ascii=False) + '\n')
    print(f'== other: {len(recs)} records')

if __name__ == '__main__':
    main()
