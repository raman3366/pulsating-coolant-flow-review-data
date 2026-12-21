#!/usr/bin/env python3
"""Intake of the authors' PDFs from fulltext/incoming/ (S2 task 1, run batch by batch as the authors add them).

For each new regular file (symlinks and non-PDFs are refused): read the first pages with pdftotext, find DOIs in the
text, and score the title words of every paper in fulltext_needed.csv. A file is matched when its DOI is found and
the title words agree (>= 0.6), or, with no DOI, when the title words agree strongly (>= 0.8) with one paper only.
Matched files are copied (never moved) to fulltext/author/<rid>.pdf and added to fulltext/manifest.csv
(source=author). Every file gets a line in fulltext/intake_log.csv. The list numbers (A1, B3, ...) come from
fulltext_manual.csv and do not change.
Downloads are untrusted data: only pdftotext/pdfinfo read them. Run: python3 -I scripts/intake_pdfs.py
"""
import csv, hashlib, os, re, shutil, subprocess, sys, unicodedata
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
INC, OUT = P('fulltext', 'incoming'), P('fulltext', 'author')
MAN, LOG = P('fulltext', 'manifest.csv'), P('fulltext', 'intake_log.csv')
MAN_COLS = ['rid', 'priority', 'doi', 'title', 'file', 'md5', 'bytes', 'pages', 'source', 'url', 'version', 'license',
            'title_match', 'fetched_utc']
LOG_COLS = ['utc', 'file', 'md5', 'result', 'no', 'rid', 'doi_found', 'title_match', 'detail']
STOP = set('with from that this into their under over between using based study analysis effect effects through '
           'during toward towards about novel investigation numerical experimental performance'.split())


def fold(s):
    s = unicodedata.normalize('NFKD', s or '')
    return re.sub(r'[^a-z0-9]+', ' ', ''.join(c for c in s if not unicodedata.combining(c)).lower())


def toks(t):
    return [w for w in fold(t).split() if len(w) >= 4 and w not in STOP]


def ndoi(d):
    return re.sub(r'^https?://(dx\.)?doi\.org/', '', (d or '').strip().lower()).rstrip('.,;)')


COMMON = {'the', 'and', 'of', 'heat', 'flow', 'transfer', 'in', 'with', 'for', 'is', 'to', 'a'}


def readable(txt):
    """Some IEEE conference PDFs have fonts whose text comes out shifted by 29 code points: undo that."""
    def common(t):
        w = re.findall(r'[a-z]+', t.lower())
        return sum(x in COMMON for x in w) / max(1, len(w))
    shifted = ''.join(chr(ord(c) + 29) if 0x20 < ord(c) < 0x62 else c for c in txt)
    return shifted if common(shifted) > 2 * common(txt) + 0.02 else txt


def detect_version(path, found_doi):
    """submittedVersion (SSRN or other preprint), acceptedVersion (accepted manuscript), publishedVersion, unknown."""
    try:
        t = subprocess.run(['pdftotext', '-q', path, '-'], capture_output=True, timeout=180).stdout.decode('utf-8', 'replace')
    except subprocess.TimeoutExpired:
        return 'unknown'
    t = re.sub(r'\s+', ' ', readable(t)).lower()
    t = t.replace('self-archiving of the accepted manuscript', '')   # Springer's standard copyright line
    if 'has not been peer reviewed' in t or 'ssrn.com/abstract' in t or re.search(r'\bpreprint\b.{0,60}(not|un)', t):
        return 'submittedVersion'
    if re.search(r"accepted manuscript|journal pre-proof|author'?s (accepted )?version|accepted for publication|"
                 r"author accepted|this is the accepted", t):
        return 'acceptedVersion'
    if found_doi or re.search(r'journal homepage|contents lists available at|asme\.org|by asme|ieee xplore|'
                              r'\u65e5\u672c\u6a5f\u68b0\u5b66\u4f1a|japan society of mechanical engineers', t):
        return 'publishedVersion'
    return 'unknown'


def rd(p):
    return list(csv.DictReader(open(p))) if os.path.exists(p) else []


def append(p, cols, row):
    new = not os.path.exists(p)
    with open(p, 'a', newline='') as f:
        w = csv.DictWriter(f, fieldnames=cols)
        if new:
            w.writeheader()
        w.writerow({k: row.get(k, '') for k in cols})


def main():
    now = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    os.makedirs(OUT, exist_ok=True)
    need = rd(P('fulltext_needed.csv'))
    num = {r['rid']: r['no'] for r in rd(P('fulltext_manual.csv'))}
    man = rd(MAN)
    have_md5 = {m['md5'] for m in man}
    have_rid = {m['rid']: m for m in man}
    seen_log = {l['md5'] for l in rd(LOG) if l['result'] in ('matched', 'duplicate', 'already have', 'wrong file')}
    bydoi = {ndoi(r['doi']): r for r in need if r['doi']}
    byrid = {r['rid']: r for r in need}
    # manual matches decided after reading the file: file,rid,version,reason
    over = {o['file']: o for o in rd(P('fulltext', 'intake_overrides.csv'))}
    out = []
    for name in sorted(os.listdir(INC)):
        path = os.path.join(INC, name)
        if name.startswith('.') or os.path.islink(path) or not os.path.isfile(path):
            continue
        data = open(path, 'rb').read()
        md5 = hashlib.md5(data).hexdigest()
        if md5 in seen_log:
            continue                                   # handled in an earlier batch
        rec = dict(utc=now, file=name, md5=md5)
        if not data[:1024].lstrip().startswith(b'%PDF'):
            rec.update(result='not a pdf'); append(LOG, LOG_COLS, rec); out.append(rec); continue
        try:
            txt = subprocess.run(['pdftotext', '-l', '4', '-q', path, '-'], capture_output=True, timeout=120).stdout
            info = subprocess.run(['pdfinfo', path], capture_output=True, timeout=60).stdout.decode('utf-8', 'replace')
        except subprocess.TimeoutExpired:
            rec.update(result='unreadable', detail='pdftotext timeout'); append(LOG, LOG_COLS, rec); out.append(rec)
            continue
        txt = readable(txt.decode('utf-8', 'replace'))
        meta_title = (re.search(r'^Title:\s+(.+)$', info, re.M) or [None, ''])[1]
        if meta_title and meta_title.lower() not in ('untitled', 'title'):
            txt = meta_title + '\n' + txt
        pages = (re.search(r'Pages:\s+(\d+)', info) or [None, ''])[1]
        if 'lorem ipsum' in txt.lower():            # publisher preview: real first page, placeholder text after it
            rec.update(result='wrong file', detail='incomplete: preview file, placeholder (lorem ipsum) text after page 1')
            append(LOG, LOG_COLS, rec); out.append(rec); continue
        words = set(fold(re.sub(r'-\s*\n\s*', '', txt)).split())
        dois = {ndoi(d) for d in re.findall(r'10\.\d{4,9}/[^\s"<>]+', txt, re.I)}
        dois |= {d.rstrip('.') for d in dois}

        def score(r):
            t = toks(r['title'])
            return sum(1 for w in t if w in words) / len(t) if t else 0

        cand = None
        if name in over:
            cand, how = byrid[over[name]['rid']], 'manual: ' + over[name]['reason']
        for d in (dois if cand is None else ()):
            if d in bydoi:
                cand, how = bydoi[d], 'doi'
                break
        if cand is not None and not how.startswith('manual') and score(cand) < 0.6:
            rec.update(detail=f"DOI {ndoi(cand['doi'])} found but title words only {score(cand):.2f}")
            cand = None
        if cand is None:
            sc = sorted(((score(r), r) for r in need), key=lambda x: -x[0])
            flat = ' '.join(fold(re.sub(r'-\s*\n\s*', '', txt)).split())
            exact = sorted(((flat.find(' '.join(fold(r['title']).split())), r) for s, r in sc if s >= 0.8
                            and ' '.join(fold(r['title']).split()) in flat), key=lambda x: x[0])
            # a cited title can also appear in the first pages: take the one that comes first, if it is near the top
            if len(exact) > 1 and exact[0][0] < 3000 and exact[1][0] > exact[0][0]:
                exact = exact[:1]
            exact = [r for _, r in exact]
            if sc and sc[0][0] >= 0.8 and (len(sc) < 2 or sc[1][0] < 0.8):
                cand, how = sc[0][1], 'title'
            elif len(exact) == 1:                      # several share the common words; one full title is in the text
                cand, how = exact[0], 'exact title'
            elif not rec.get('detail'):
                rec['detail'] = 'best title match %.2f (%s %s)' % (sc[0][0], num.get(sc[0][1]['rid'], sc[0][1]['rid']),
                                                                  sc[0][1]['first_author'])
        if cand is None:
            rec.update(result='unmatched', doi_found=';'.join(sorted(dois))[:200])
            append(LOG, LOG_COLS, rec); out.append(rec); continue
        rid = cand['rid']
        m = score(cand)
        rec.update(rid=rid, no=num.get(rid, ''), doi_found=ndoi(cand['doi']) if how == 'doi' else '',
                   title_match=f'{m:.2f}')
        if md5 in have_md5:
            rec.update(result='duplicate', detail='same file already in the manifest')
            append(LOG, LOG_COLS, rec); out.append(rec); continue
        old = have_rid.get(rid)
        if old and old['source'] == 'author':
            rec.update(result='already have', detail='another copy of this paper was supplied earlier')
            append(LOG, LOG_COLS, rec); out.append(rec); continue
        dest = os.path.join(OUT, rid + '.pdf')
        shutil.copyfile(path, dest)
        version = (over[name].get('version') if name in over and over[name].get('version')
                   else detect_version(path, how == 'doi'))
        append(MAN, MAN_COLS, dict(rid=rid, priority=cand['priority'], doi=cand['doi'], title=cand['title'],
                                   file=os.path.relpath(dest, ROOT), md5=md5, bytes=len(data), pages=pages,
                                   source='author', url='incoming/' + name, version=version, license='',
                                   title_match=f'{m:.2f}', fetched_utc=now))
        have_md5.add(md5); have_rid[rid] = {'source': 'author'}
        rec.update(result='matched', detail=f'by {how}; {version}' + (f"; replaces the free {old['version']} copy as the main"
                                                          ' text' if old else ''))
        append(LOG, LOG_COLS, rec); out.append(rec)
    for r in out:
        print(f"{r.get('no') or '-':<5} {r['result']:<12} {r.get('rid', ''):<6} {r.get('title_match', ''):<5} "
              f"{r['file'][:60]} | {r.get('detail', '')}")
    print(f'{len(out)} new file(s); manifest now {len(rd(MAN))} entries')


if __name__ == '__main__':
    main()
