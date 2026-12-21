#!/usr/bin/env python3
"""Run the R024 literature searches (OpenAlex, Semantic Scholar, Crossref, arXiv).

Reads search/queries.json, saves every raw API response under search/raw/, appends one line per query to
search/query_log.csv, and writes normalised records to search/records_<source>.jsonl.

A query whose raw files already exist is not re-run (OpenAlex charges 10 credits per search request on the
free tier); pass --force QID to redo one. No e-mail or personal detail is sent: the User-Agent is generic.

Usage: python3 scripts/search_apis.py [--only openalex,semanticscholar,crossref,arxiv] [--force QID ...]
"""
import argparse, csv, datetime as dt, json, os, re, sys, time
import xml.etree.ElementTree as ET
import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, 'search', 'raw')
LOG = os.path.join(ROOT, 'search', 'query_log.csv')
UA = {'User-Agent': 'R024-review-scoping/0.1 (python-requests; literature review)'}
S = requests.Session(); S.headers.update(UA)

def now():
    return dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')

OA_KEY_FILE = 'openalex_api_key.txt'   # mode 0600; never print or commit the key
OA_KEY = open(OA_KEY_FILE).read().strip() if os.path.exists(OA_KEY_FILE) else ''
_oa_key_ok = bool(OA_KEY)

def get(url, params=None, tries=8, base_wait=3.0):
    global _oa_key_ok
    for k in range(tries):
        p = dict(params or {})
        if _oa_key_ok and 'api.openalex.org' in url: p['api_key'] = OA_KEY
        try:
            r = S.get(url, params=p, timeout=60)
        except requests.RequestException as e:
            wait = base_wait * (2 ** k); print(f'   net error {e}; retry in {wait:.0f}s', file=sys.stderr); time.sleep(wait); continue
        if r.status_code == 200:
            return r
        if r.status_code in (401, 403) and 'api_key' in p:   # key not activated yet: fall back to keyless
            print('   OpenAlex key refused (not activated?); continuing without key', file=sys.stderr); _oa_key_ok = False; continue
        if r.status_code in (429, 500, 502, 503, 504):
            wait = float(r.headers.get('Retry-After') or base_wait * (2 ** k))
            print(f'   HTTP {r.status_code}; retry in {wait:.0f}s', file=sys.stderr); time.sleep(min(wait, 120)); continue
        raise RuntimeError(f'HTTP {r.status_code} for {r.url}: {r.text[:300]}')
    raise RuntimeError(f'gave up after {tries} tries: {url}')

def log_row(row):
    new = not os.path.exists(LOG)
    with open(LOG, 'a', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['date_utc', 'source', 'qid', 'scope', 'query', 'filters', 'hits_reported',
                                          'retrieved', 'kept', 'raw_files', 'notes'])
        if new: w.writeheader()
        w.writerow(row)

def norm_doi(d):
    if not d: return ''
    d = d.strip().lower()
    d = re.sub(r'^https?://(dx\.)?doi\.org/', '', d)
    return d

def inv_to_text(inv):
    if not inv: return ''
    pos = {}
    for w, idx in inv.items():
        for i in idx: pos[i] = w
    return ' '.join(pos[i] for i in sorted(pos))

def raw_path(qid, page):
    return os.path.join(RAW, f'{qid}_p{page:03d}.json')

def done_before(qid):
    return os.path.exists(raw_path(qid, 1)) or os.path.exists(raw_path(qid, 1).replace('.json', '.xml'))

# ---------------------------------------------------------------- OpenAlex
OA_SELECT = 'id,doi,title,publication_year,type,primary_location,authorships,abstract_inverted_index,cited_by_count,open_access,referenced_works_count'

def oa_norm(w, qid, scope):
    loc = w.get('primary_location') or {}
    src = (loc.get('source') or {})
    au = [a.get('author', {}).get('display_name', '') for a in (w.get('authorships') or [])]
    return {'source': 'openalex', 'qid': qid, 'scope': scope, 'openalex_id': (w.get('id') or '').rsplit('/', 1)[-1],
            'doi': norm_doi(w.get('doi')), 'title': w.get('title') or '', 'abstract': inv_to_text(w.get('abstract_inverted_index')),
            'year': w.get('publication_year'), 'venue': src.get('display_name') or '', 'pub_type': w.get('type') or '',
            'first_author': au[0] if au else '', 'authors': '; '.join(au[:12]), 'cited_by': w.get('cited_by_count'),
            'is_oa': (w.get('open_access') or {}).get('is_oa'), 'oa_url': (w.get('open_access') or {}).get('oa_url') or ''}

def run_openalex(q, force):
    qid, scope = q['qid'], q['scope']
    flt = f"title_and_abstract.search:{q['string']},publication_year:{q['years']}"
    out, page, hits, files = [], 1, None, []
    if done_before(qid) and not force:
        print(f'{qid}: cached'); return load_cached(qid, 'openalex', scope)
    while True:
        # page= paging (cursor paging needs an API key since 2026; page= works to 10,000 results)
        r = get('https://api.openalex.org/works', {'filter': flt, 'per-page': 200, 'page': page, 'select': OA_SELECT})
        js = r.json(); p = raw_path(qid, page); json.dump(js, open(p, 'w')); files.append(os.path.basename(p))
        hits = js['meta']['count']; res = js.get('results') or []
        out += [oa_norm(w, qid, scope) for w in res]
        print(f"{qid}: page {page}, {len(out)}/{hits}, credits left {r.headers.get('X-RateLimit-Remaining')}")
        page += 1
        if not res or len(out) >= hits: break
        if page > 15: print(f'{qid}: stopped at 3000 records (cap)'); break
    log_row({'date_utc': now(), 'source': 'OpenAlex', 'qid': qid, 'scope': scope, 'query': q['string'],
             'filters': f"title_and_abstract.search; publication_year:{q['years']}", 'hits_reported': hits,
             'retrieved': len(out), 'kept': len(out), 'raw_files': ' '.join(files), 'notes': ''})
    return out

# ---------------------------------------------------------- Semantic Scholar
S2_FIELDS = 'title,abstract,year,externalIds,venue,publicationTypes,citationCount,authors,openAccessPdf'

def s2_norm(p, qid, scope):
    ex = p.get('externalIds') or {}
    au = [a.get('name', '') for a in (p.get('authors') or [])]
    return {'source': 'semanticscholar', 'qid': qid, 'scope': scope, 's2_id': p.get('paperId'), 'doi': norm_doi(ex.get('DOI')),
            'arxiv_id': ex.get('ArXiv') or '', 'title': p.get('title') or '', 'abstract': p.get('abstract') or '', 'year': p.get('year'),
            'venue': p.get('venue') or '', 'pub_type': ','.join(p.get('publicationTypes') or []), 'first_author': au[0] if au else '',
            'authors': '; '.join(au[:12]), 'cited_by': p.get('citationCount'),
            'oa_url': ((p.get('openAccessPdf') or {}).get('url') or '')}

def run_s2(q, force):
    qid, scope = q['qid'], q['scope']
    if done_before(qid) and not force:
        print(f'{qid}: cached'); return load_cached(qid, 'semanticscholar', scope)
    out, page, token, total, files = [], 1, None, None, []
    while True:
        params = {'query': q['string'], 'fields': S2_FIELDS, 'year': q['years']}
        if token: params['token'] = token
        r = get('https://api.semanticscholar.org/graph/v1/paper/search/bulk', params, tries=12, base_wait=5)
        js = r.json(); p = raw_path(qid, page); json.dump(js, open(p, 'w')); files.append(os.path.basename(p))
        total = js.get('total'); data = js.get('data') or []
        out += [s2_norm(x, qid, scope) for x in data]
        print(f'{qid}: page {page}, {len(out)}/{total}')
        token = js.get('token'); page += 1
        if not token or not data or page > 6: break
        time.sleep(1.5)
    log_row({'date_utc': now(), 'source': 'SemanticScholar', 'qid': qid, 'scope': scope, 'query': q['string'],
             'filters': f"/paper/search/bulk; year:{q['years']}", 'hits_reported': total, 'retrieved': len(out),
             'kept': len(out), 'raw_files': ' '.join(files), 'notes': ''})
    return out

# ------------------------------------------------------------------ Crossref
def strip_tags(s):
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', s or '')).strip()

def cr_norm(it, qid, scope):
    au = [' '.join(x for x in (a.get('given'), a.get('family')) if x) for a in (it.get('author') or [])]
    yr = None
    for k in ('published-print', 'published-online', 'issued'):
        dp = (it.get(k) or {}).get('date-parts')
        if dp and dp[0] and dp[0][0]: yr = dp[0][0]; break
    return {'source': 'crossref', 'qid': qid, 'scope': scope, 'doi': norm_doi(it.get('DOI')), 'title': strip_tags(' '.join(it.get('title') or [])),
            'abstract': strip_tags(it.get('abstract')), 'year': yr, 'venue': ' '.join(it.get('container-title') or []),
            'pub_type': it.get('type') or '', 'first_author': au[0] if au else '', 'authors': '; '.join(au[:12]),
            'cited_by': it.get('is-referenced-by-count')}

def run_crossref(q, filt, force):
    qid, scope = q['qid'], q['scope']
    if done_before(qid) and not force:
        print(f'{qid}: cached'); return load_cached(qid, 'crossref', scope, filt)
    out, files, offset, page, total = [], [], 0, 1, None
    while offset < q['top']:
        r = get('https://api.crossref.org/works', {'query.bibliographic': q['query'], 'rows': 100, 'offset': offset,
                'filter': 'from-pub-date:2010-01-01,type:journal-article,type:proceedings-article,type:posted-content',
                'select': 'DOI,title,abstract,issued,published-print,published-online,container-title,author,type,is-referenced-by-count'})
        js = r.json(); p = raw_path(qid, page); json.dump(js, open(p, 'w')); files.append(os.path.basename(p))
        items = js['message']['items']; total = js['message']['total-results']
        out += [cr_norm(it, qid, scope) for it in items]
        offset += 100; page += 1
        if not items: break
        time.sleep(0.5)
    rx = re.compile(filt[scope], re.I | re.S)
    kept = [x for x in out if rx.search(x['title'] + ' ' + x['abstract'])]
    print(f'{qid}: retrieved {len(out)} (of {total}), kept {len(kept)} after local filter')
    log_row({'date_utc': now(), 'source': 'Crossref', 'qid': qid, 'scope': scope, 'query': q['query'],
             'filters': f"query.bibliographic, top {q['top']} by relevance, from 2010, journal/proceedings/posted; local regex filter ({scope})",
             'hits_reported': total, 'retrieved': len(out), 'kept': len(kept), 'raw_files': ' '.join(files), 'notes': 'Crossref has no boolean search; relevance top-N then local filter'})
    return kept

# --------------------------------------------------------------------- arXiv
def run_arxiv(q, force):
    qid, scope = q['qid'], q['scope']
    p = raw_path(qid, 1).replace('.json', '.xml')
    if os.path.exists(p) and not force:
        print(f'{qid}: cached'); txt = open(p).read()
    else:
        r = get('https://export.arxiv.org/api/query', {'search_query': q['string'], 'start': 0, 'max_results': 500})
        txt = r.text; open(p, 'w').write(txt)
    ns = {'a': 'http://www.w3.org/2005/Atom', 'arxiv': 'http://arxiv.org/schemas/atom', 'os': 'http://a9.com/-/spec/opensearch/1.1/'}
    root = ET.fromstring(txt); out = []
    total = root.findtext('os:totalResults', default='', namespaces=ns)
    for e in root.findall('a:entry', ns):
        aid = (e.findtext('a:id', default='', namespaces=ns) or '').rsplit('/abs/', 1)[-1]
        au = [a.findtext('a:name', default='', namespaces=ns) for a in e.findall('a:author', ns)]
        out.append({'source': 'arxiv', 'qid': qid, 'scope': scope, 'arxiv_id': re.sub(r'v\d+$', '', aid),
                    'doi': norm_doi(e.findtext('arxiv:doi', default='', namespaces=ns)),
                    'title': re.sub(r'\s+', ' ', e.findtext('a:title', default='', namespaces=ns)).strip(),
                    'abstract': re.sub(r'\s+', ' ', e.findtext('a:summary', default='', namespaces=ns)).strip(),
                    'year': int((e.findtext('a:published', default='0000', namespaces=ns))[:4]), 'venue': 'arXiv',
                    'pub_type': 'preprint', 'first_author': au[0] if au else '', 'authors': '; '.join(au[:12])})
    if not (os.path.exists(p) and not force) or True:
        pass
    print(f'{qid}: {len(out)} records (total {total})')
    return out, total, os.path.basename(p)

# ------------------------------------------------------------------- helpers
def load_cached(qid, source, scope, filt=None):
    out, page = [], 1
    while os.path.exists(raw_path(qid, page)):
        js = json.load(open(raw_path(qid, page)))
        if source == 'openalex': out += [oa_norm(w, qid, scope) for w in js.get('results') or []]
        elif source == 'semanticscholar': out += [s2_norm(x, qid, scope) for x in js.get('data') or []]
        elif source == 'crossref': out += [cr_norm(it, qid, scope) for it in js['message']['items']]
        page += 1
    if filt:
        rx = re.compile(filt[scope], re.I | re.S); out = [x for x in out if rx.search(x['title'] + ' ' + x['abstract'])]
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', default='openalex,semanticscholar,crossref,arxiv')
    ap.add_argument('--force', nargs='*', default=[])
    a = ap.parse_args()
    Q = json.load(open(os.path.join(ROOT, 'search', 'queries.json')))
    os.makedirs(RAW, exist_ok=True)
    for src in a.only.split(','):
        recs = []
        for q in Q[src]:
            f = q['qid'] in a.force
            if src == 'openalex': recs += run_openalex(q, f)
            elif src == 'semanticscholar': recs += run_s2(q, f)
            elif src == 'crossref': recs += run_crossref(q, Q['crossref_local_filter'], f)
            elif src == 'arxiv':
                cached = os.path.exists(raw_path(q['qid'], 1).replace('.json', '.xml'))
                r, total, fn = run_arxiv(q, f); recs += r
                if not cached or f:
                    log_row({'date_utc': now(), 'source': 'arXiv', 'qid': q['qid'], 'scope': q['scope'], 'query': q['string'],
                             'filters': 'export API, max 500', 'hits_reported': total, 'retrieved': len(r), 'kept': len(r),
                             'raw_files': fn, 'notes': ''})
        with open(os.path.join(ROOT, 'search', f'records_{src}.jsonl'), 'w') as fh:
            for x in recs: fh.write(json.dumps(x, ensure_ascii=False) + '\n')
        print(f'== {src}: {len(recs)} records written')

if __name__ == '__main__':
    main()
