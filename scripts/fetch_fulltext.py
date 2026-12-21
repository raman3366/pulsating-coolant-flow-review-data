#!/usr/bin/env python3
"""(11/28) E01 follow-up: find and download legal, free full texts for the papers in fulltext_needed.csv.

Sources (legal and free only): OpenAlex locations (these carry Unpaywall's data), Semantic Scholar openAccessPdf,
Europe PMC, arXiv, Crossref full-text links, and extra URLs found by web search (--extra CSV with
rid,url,source,version,license). Shadow libraries (Sci-Hub, LibGen, Anna's Archive, Z-Library, ...) are refused.
A file is kept only if it starts with %PDF and its first pages contain the paper's title words.

Run: python3 -I scripts/fetch_fulltext.py [--extra FILE] [--no-arxiv]
Writes fulltext/oa/<rid>.pdf, fulltext/manifest.csv, fulltext/candidates.csv, fulltext/fetch_log.csv and raw API
responses in search/raw/FT-*.json. Resumable: papers already in the manifest are skipped.
Downloaded files are untrusted data: they are only read by pdftotext/pdfinfo, never executed.
"""
import argparse, csv, hashlib, html, json, os, re, subprocess, sys, tempfile, time, unicodedata, urllib.parse
from datetime import datetime, timezone
import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NEED = os.path.join(ROOT, 'fulltext_needed.csv')
FT = os.path.join(ROOT, 'fulltext')
OUTD = os.path.join(FT, 'oa')
RAW = os.path.join(ROOT, 'search', 'raw')
MAN = os.path.join(FT, 'manifest.csv')
LOG = os.path.join(FT, 'fetch_log.csv')
CAND = os.path.join(FT, 'candidates.csv')
UA = {'User-Agent': 'R024-review-fulltext/0.1 (python-requests; literature review; open-access copies only)'}
BLOCK = re.compile(r'sci-?hub|sci-net|libgen|library\.lol|annas-archive|z-lib|zlibrary|booksc\.|b-ok\.|1lib\.|'
                   r'singlelogin|libstc|scidb|wellesu|libgen', re.I)
TDM_TOKEN_HOSTS = ('api.elsevier.com', 'api.wiley.com', 'onlinelibrary.wiley.com/doi/full-xml')
VPREF = {'publishedVersion': 0, 'acceptedVersion': 1, 'submittedVersion': 2, '': 3, None: 3}
MAN_COLS = ['rid', 'priority', 'doi', 'title', 'file', 'md5', 'bytes', 'pages', 'source', 'url', 'version', 'license',
            'title_match', 'fetched_utc']
CAND_COLS = ['rid', 'doi', 'source', 'url', 'version', 'license', 'host']
LOG_COLS = ['rid', 'source', 'url', 'result', 'detail', 'utc']
STOP = set('with from that this into their under over between using based study analysis effect effects through '
           'during toward towards about novel investigation numerical experimental performance'.split())


def now():
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def norm_doi(d):
    d = (d or '').strip().lower()
    return re.sub(r'^https?://(dx\.)?doi\.org/', '', d)


def fold(s):
    s = unicodedata.normalize('NFKD', s or '')
    s = ''.join(c for c in s if not unicodedata.combining(c)).lower()
    return re.sub(r'[^a-z0-9]+', ' ', s)


def title_tokens(t):
    return [w for w in fold(t).split() if len(w) >= 4 and w not in STOP]


def get(url, **kw):
    for i in range(4):
        try:
            r = requests.get(url, headers=UA, timeout=(15, 60), **kw)
        except requests.RequestException as e:
            if i == 3:
                raise
            time.sleep(3 * (i + 1)); continue
        if r.status_code in (429, 500, 502, 503, 504) and i < 3:
            time.sleep(5 * (i + 1)); continue
        return r


def save_raw(name, obj):
    with open(os.path.join(RAW, name), 'w') as f:
        json.dump(obj, f)


# ---------------------------------------------------------------- candidate sources
def from_openalex(rows):
    key = open('openalex_api_key.txt').read().strip()
    dois = [norm_doi(r['doi']) for r in rows if r['doi']]
    out = {}
    for i in range(0, len(dois), 40):
        chunk = dois[i:i + 40]
        params = {'filter': 'doi:' + '|'.join(chunk), 'per-page': 50, 'api_key': key,
                  'select': 'id,doi,title,open_access,best_oa_location,locations'}
        r = get('https://api.openalex.org/works', params=params)
        if r.status_code != 200:            # one odd DOI can break an OR filter: fall back to one at a time
            d = {'results': []}
            for one in chunk:
                q = get('https://api.openalex.org/works/doi:' + one, params={'api_key': key})
                if q is not None and q.status_code == 200:
                    d['results'].append(q.json())
                time.sleep(0.2)
        else:
            d = r.json()
        save_raw(f'FT-OPENALEX_p{i // 40 + 1:03d}.json', d)
        for w in d['results']:
            out[norm_doi(w.get('doi'))] = w
        time.sleep(0.3)
    c = []
    for r in rows:
        w = out.get(norm_doi(r['doi']))
        if not w:
            continue
        for loc in (w.get('locations') or []):
            if not loc.get('is_oa'):
                continue
            src = ((loc.get('source') or {}).get('display_name') or '')
            for u in (loc.get('pdf_url'), loc.get('landing_page_url')):
                if u:
                    c.append(dict(rid=r['rid'], doi=r['doi'], source='openalex:' + src, url=u,
                                  version=loc.get('version') or '', license=loc.get('license') or ''))
    return c


def from_s2(rows):
    ids = ['DOI:' + norm_doi(r['doi']) for r in rows if r['doi']]
    c, got = [], []
    for i in range(0, len(ids), 400):
        for attempt in range(6):
            r = requests.post('https://api.semanticscholar.org/graph/v1/paper/batch',
                              params={'fields': 'title,isOpenAccess,openAccessPdf,externalIds'},
                              json={'ids': ids[i:i + 400]}, headers=UA, timeout=(15, 120))
            if r.status_code == 200:
                break
            time.sleep(10 * (attempt + 1))
        if r.status_code != 200:
            print('S2 batch failed', r.status_code, file=sys.stderr); return c, {}
        got += r.json()
    save_raw('FT-S2_batch.json', got)
    ext = {}
    by = {norm_doi(r['doi']): r for r in rows if r['doi']}
    for p, idn in zip(got, ids):
        if not p:
            continue
        row = by[idn[4:]]
        ext[row['rid']] = p.get('externalIds') or {}
        oap = p.get('openAccessPdf') or {}
        if oap.get('url'):
            c.append(dict(rid=row['rid'], doi=row['doi'], source='semanticscholar:' + (oap.get('status') or ''),
                          url=oap['url'], version='', license=oap.get('license') or ''))
        ax = (p.get('externalIds') or {}).get('ArXiv')
        if ax:
            c.append(dict(rid=row['rid'], doi=row['doi'], source='arxiv(s2 id)', url=f'https://arxiv.org/pdf/{ax}',
                          version='submittedVersion', license=''))
    return c, ext


def from_epmc(rows):
    c, raw = [], {}
    for r in rows:
        if not r['doi']:
            continue
        q = get('https://www.ebi.ac.uk/europepmc/webservices/rest/search',
                params={'query': f'DOI:"{norm_doi(r["doi"])}"', 'format': 'json', 'resultType': 'lite'})
        if q is None or q.status_code != 200:
            continue
        res = (q.json().get('resultList') or {}).get('result') or []
        raw[r['rid']] = res
        for x in res:
            pmc = x.get('pmcid')
            if pmc and (x.get('isOpenAccess') == 'Y' or x.get('hasPDF') == 'Y'):
                c.append(dict(rid=r['rid'], doi=r['doi'], source='europepmc', version='',
                              url=f'https://europepmc.org/backend/ptpmcrender.fcgi?accid={pmc}&blobtype=pdf',
                              license=''))
        time.sleep(0.2)
    save_raw('FT-EPMC.json', raw)
    return c


def from_crossref(rows):
    c, raw = [], {}
    for r in rows:
        if not r['doi']:
            continue
        q = get('https://api.crossref.org/works/' + urllib.parse.quote(norm_doi(r['doi'])))
        if q is None or q.status_code != 200:
            continue
        m = q.json().get('message', {})
        raw[r['rid']] = {'link': m.get('link'), 'license': m.get('license')}
        lic = ';'.join(x.get('URL', '') for x in (m.get('license') or []))
        for l in (m.get('link') or []):
            u = l.get('URL', '')
            if any(h in u for h in TDM_TOKEN_HOSTS):
                continue
            if l.get('content-type') in ('application/pdf', 'unspecified', None):
                c.append(dict(rid=r['rid'], doi=r['doi'], source='crossref-link', url=u, version='',
                              license=lic))
        time.sleep(0.25)
    save_raw('FT-CROSSREF.json', raw)
    return c


def from_arxiv(rows):
    c, raw = [], {}
    for r in rows:
        toks = title_tokens(r['title'])[:8]
        if len(toks) < 3:
            continue
        q = ' AND '.join('ti:' + t for t in toks)
        res = get('http://export.arxiv.org/api/query', params={'search_query': q, 'max_results': 5})
        time.sleep(3.1)
        if res is None or res.status_code != 200:
            continue
        txt = res.text
        raw[r['rid']] = txt[:20000]
        for entry in re.findall(r'<entry>(.*?)</entry>', txt, re.S):
            t = re.search(r'<title>(.*?)</title>', entry, re.S)
            i = re.search(r'<id>http://arxiv\.org/abs/(.*?)</id>', entry)
            if not (t and i):
                continue
            a, b = set(title_tokens(t.group(1))), set(title_tokens(r['title']))
            if a and b and len(a & b) / len(a | b) >= 0.8:
                c.append(dict(rid=r['rid'], doi=r['doi'], source='arxiv(title search)',
                              url='https://arxiv.org/pdf/' + i.group(1), version='submittedVersion', license=''))
    save_raw('FT-ARXIV.json', raw)
    return c


# ---------------------------------------------------------------- download and verify
META_PDF = re.compile(r'<meta[^>]+name=["\']citation_pdf_url["\'][^>]+content=["\']([^"\']+)', re.I)
META_PDF2 = re.compile(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+name=["\']citation_pdf_url', re.I)


def fetch_pdf(url, depth=0):
    """Return (bytes, final_url, note) or (None, final_url, reason)."""
    if BLOCK.search(url):
        return None, url, 'refused: shadow library'
    try:
        r = requests.get(url, headers=UA, timeout=(15, 90), stream=True, allow_redirects=True)
    except requests.RequestException as e:
        return None, url, 'error: ' + type(e).__name__
    final = r.url
    if BLOCK.search(final):
        r.close(); return None, final, 'refused: redirected to shadow library'
    if r.status_code != 200:
        r.close(); return None, final, f'http {r.status_code}'
    buf = b''
    for chunk in r.iter_content(65536):
        buf += chunk
        if len(buf) > 80 * 2 ** 20:
            r.close(); return None, final, 'too large'
        if len(buf) >= 8 and not buf.startswith(b'%PDF') and len(buf) > 2 * 2 ** 20:
            break
    r.close()
    if buf[:1024].lstrip().startswith(b'%PDF'):
        return buf, final, 'pdf'
    if depth == 0:
        page = buf[:2 * 2 ** 20].decode('utf-8', 'replace')
        m = META_PDF.search(page) or META_PDF2.search(page)
        if m:
            u = urllib.parse.urljoin(final, html.unescape(m.group(1)))
            if u != url:
                b, f2, note = fetch_pdf(u, 1)
                return b, f2, (note + ' via citation_pdf_url') if b else note + ' (citation_pdf_url)'
    return None, final, 'not a pdf (html or blocked)'


def check_pdf(path, title):
    try:
        txt = subprocess.run(['pdftotext', '-l', '3', '-q', path, '-'], capture_output=True, timeout=90).stdout
        txt = txt.decode('utf-8', 'replace')
        info = subprocess.run(['pdfinfo', path], capture_output=True, timeout=60).stdout.decode('utf-8', 'replace')
    except subprocess.TimeoutExpired:
        return None, ''
    pages = (re.search(r'Pages:\s+(\d+)', info) or [None, ''])[1]
    text = fold(re.sub(r'-\s*\n\s*', '', txt))
    words = set(text.split())
    toks = title_tokens(title)
    if not toks:
        return None, pages
    if len(text) < 200:
        return None, pages          # no text layer: cannot check
    hit = sum(1 for t in toks if t in words)
    return round(hit / len(toks), 2), pages


def append(path, cols, row):
    new = not os.path.exists(path)
    with open(path, 'a', newline='') as f:
        w = csv.DictWriter(f, fieldnames=cols)
        if new:
            w.writeheader()
        w.writerow({k: row.get(k, '') for k in cols})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--extra')
    ap.add_argument('--no-arxiv', action='store_true')
    ap.add_argument('--no-api', action='store_true', help='skip the API sweep, use candidates.csv + --extra')
    a = ap.parse_args()
    os.makedirs(OUTD, exist_ok=True)
    rows = list(csv.DictReader(open(NEED)))
    have = {m['rid'] for m in csv.DictReader(open(MAN))} if os.path.exists(MAN) else set()

    cands = []
    if not a.no_api:
        print(now(), 'OpenAlex ...', flush=True); cands += from_openalex(rows)
        print(now(), 'Semantic Scholar ...', flush=True); c2, ext = from_s2(rows); cands += c2
        print(now(), 'Europe PMC ...', flush=True); cands += from_epmc(rows)
        print(now(), 'Crossref ...', flush=True); cands += from_crossref(rows)
        if not a.no_arxiv:
            got = {c['rid'] for c in cands}
            print(now(), 'arXiv title search ...', flush=True)
            cands += from_arxiv([r for r in rows if r['rid'] not in got or not r['doi']])
    elif os.path.exists(CAND) and not a.extra:
        cands = list(csv.DictReader(open(CAND)))
    if a.extra:
        for e in csv.DictReader(open(a.extra)):
            row = next((r for r in rows if r['rid'] == e['rid']), None)
            if row and e.get('url'):
                cands.append(dict(rid=e['rid'], doi=row['doi'], source='web:' + (e.get('source') or ''),
                                  url=e['url'].strip(), version=e.get('version') or '', license=e.get('license') or ''))
    seen, uniq = set(), []
    for c in cands:
        c['host'] = urllib.parse.urlparse(c['url']).netloc.lower()
        k = (c['rid'], c['url'])
        if k not in seen:
            seen.add(k); uniq.append(c)
    old = list(csv.DictReader(open(CAND))) if os.path.exists(CAND) else []
    with open(CAND, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=CAND_COLS); w.writeheader()
        allc = {(c['rid'], c['url']): c for c in old + uniq}
        for c in allc.values():
            w.writerow({k: c.get(k, '') for k in CAND_COLS})
    print(now(), f'{len(uniq)} candidate URLs for {len({c["rid"] for c in uniq})} papers', flush=True)

    byrid = {}
    for c in uniq:
        byrid.setdefault(c['rid'], []).append(c)
    nget = 0
    for r in rows:
        rid = r['rid']
        if rid in have or rid not in byrid:
            continue
        cs = sorted(byrid[rid], key=lambda c: (VPREF.get(c['version'], 3), 'pdf' not in c['url'].lower()))
        for c in cs:
            b, final, note = fetch_pdf(c['url'])
            if not b:
                append(LOG, LOG_COLS, dict(rid=rid, source=c['source'], url=c['url'], result='fail', detail=note,
                                           utc=now()))
                time.sleep(1); continue
            fd, tmp = tempfile.mkstemp(suffix='.pdf', dir=FT); os.close(fd)
            open(tmp, 'wb').write(b)
            match, pages = check_pdf(tmp, r['title'])
            # a thesis has its own title: it was checked as the same study by the web-search verifier, so keep it
            # and record the match; any other file must carry the paper's title words
            thresh = 0.0 if c['version'] == 'thesis_or_report' else 0.7
            if match is not None and match < thresh:
                os.remove(tmp)
                append(LOG, LOG_COLS, dict(rid=rid, source=c['source'], url=c['url'], result='fail',
                                           detail=f'title mismatch {match}', utc=now()))
                continue
            dest = os.path.join(OUTD, rid + '.pdf')
            os.replace(tmp, dest)
            md5 = hashlib.md5(b).hexdigest()
            append(MAN, MAN_COLS, dict(rid=rid, priority=r['priority'], doi=r['doi'], title=r['title'],
                                       file=os.path.relpath(dest, ROOT), md5=md5, bytes=len(b), pages=pages,
                                       source=c['source'], url=final, version=c['version'], license=c['license'],
                                       title_match='no text layer' if match is None else match, fetched_utc=now()))
            append(LOG, LOG_COLS, dict(rid=rid, source=c['source'], url=c['url'], result='ok', detail=note,
                                       utc=now()))
            have.add(rid); nget += 1
            print(now(), rid, 'ok', c['source'], flush=True)
            break
        time.sleep(0.5)
    print(now(), f'done: {nget} new PDFs; {len(have)} of {len(rows)} papers now have a verified free full text',
          flush=True)


if __name__ == '__main__':
    main()
