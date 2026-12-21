#!/usr/bin/env python3
"""Citation snowballing (OpenAlex): backward (references) and forward (citing works) from seed records.

Seeds: rids given in a file (one per line) that refer to screening/records.csv. Their OpenAlex ids are taken from
records.csv or looked up by DOI. Filter-only OpenAlex requests (no search) cost 1 credit each.
New records (not already in records.csv by DOI/OpenAlex id/title) pass an automated relevance gate:
  keep if the title/abstract has an unsteady-flow term, or (no abstract and the title has an immersion/dielectric
  or battery/electronics cooling term). The rest are logged as 'excluded by automation (no unsteady-flow term)'.
Writes search/records_snowball<round>.jsonl (kept) and search/snowball<round>_auto_excluded.csv, logs to
query_log.csv.  Usage: python3 scripts/snowball.py ROUND seeds.txt
"""
import csv, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from search_apis import get, oa_norm, OA_SELECT, norm_doi, log_row, now, ROOT, RAW

P_TERMS = re.compile(r'puls|oscillat|reciprocat|intermittent|unsteady|periodic(ally)? (flow|revers)|flow revers|revers(ed|ing) flow|'
                     r'bidirectional|bi-directional|alternating flow|dynamic (immersion|cooling|flow)|time-varying|variable flow|flow modulation|womersley', re.I)
T_TERMS = re.compile(r'immers|dielectric|submerged|novec|hydrofluoroether|fluorinated liquid|(batter|lithium|li-ion|electronic|chip|server|cpu|gpu|igbt|power module).*(cool|thermal manag)', re.I)

def nt(s):
    return re.sub(r'[^a-z0-9]+', ' ', (s or '').lower()).strip()[:150]

def oa_batch(ids, field, select, tag, round_):
    out, files = [], []
    for i in range(0, len(ids), 50):
        chunk = ids[i:i + 50]
        page = 1
        while True:
            r = get('https://api.openalex.org/works', {'filter': f'{field}:' + '|'.join(chunk), 'per-page': 200, 'page': page, 'select': select})
            js = r.json(); fn = os.path.join(RAW, f'SB{round_}-{tag}_c{i // 50 + 1:03d}_p{page:03d}.json'); json.dump(js, open(fn, 'w')); files.append(os.path.basename(fn))
            res = js.get('results') or []; out += res
            if len(res) < 200 or page * 200 >= js['meta']['count']: break
            page += 1
        print(f"{tag}: chunk {i // 50 + 1}, total {len(out)}, credits left {r.headers.get('X-RateLimit-Remaining')}")
    return out, files

def main():
    round_, seedfile = sys.argv[1], sys.argv[2]
    recs = {r['rid']: r for r in csv.DictReader(open(os.path.join(ROOT, 'screening', 'records.csv')))}
    seeds = [l.strip() for l in open(seedfile) if l.strip()]
    known_doi = {r['doi'] for r in recs.values() if r['doi']} | {d for r in recs.values() for d in r['doi_alt'].split()}
    known_oa = {r['openalex_id'] for r in recs.values() if r['openalex_id']}
    known_t = {nt(r['title']) for r in recs.values()}
    for f in os.listdir(os.path.join(ROOT, 'search')):   # earlier snowball rounds
        if f.startswith('records_snowball') and f.endswith('.jsonl') and f != f'records_snowball{round_}.jsonl':
            for l in open(os.path.join(ROOT, 'search', f)):
                x = json.loads(l); known_doi.add(x.get('doi', '')); known_oa.add(x.get('openalex_id', '')); known_t.add(nt(x.get('title')))
    seed_oa = [recs[s]['openalex_id'] for s in seeds if recs[s]['openalex_id']]
    need = [recs[s]['doi'] for s in seeds if not recs[s]['openalex_id'] and recs[s]['doi']]
    if need:
        got, _ = oa_batch(need, 'doi', 'id,doi', 'seedlookup', round_)
        seed_oa += [w['id'].rsplit('/', 1)[-1] for w in got]
    seed_oa = sorted(set(seed_oa))
    print('seeds:', len(seeds), '| with OpenAlex id:', len(seed_oa))
    # backward
    sw, f1 = oa_batch(seed_oa, 'openalex_id', 'id,referenced_works', 'seedrefs', round_)
    all_refs = {u.rsplit('/', 1)[-1] for w in sw for u in (w.get('referenced_works') or [])}
    refs = sorted(all_refs - known_oa)
    totals = {'backward': len(all_refs)}
    bw, f2 = oa_batch(refs, 'openalex_id', OA_SELECT, 'backward', round_)
    # forward
    fw, f3 = oa_batch(seed_oa, 'cites', OA_SELECT, 'forward', round_)
    totals['forward'] = len({w['id'] for w in fw})
    cand, seen = [], set()
    for direction, ws in (('backward', bw), ('forward', fw)):
        for w in ws:
            x = oa_norm(w, f'SB{round_}-{direction}', 'snowball')
            if x['openalex_id'] in known_oa or (x['doi'] and x['doi'] in known_doi) or nt(x['title']) in known_t: continue
            if x['openalex_id'] in seen: continue
            seen.add(x['openalex_id']); x['direction'] = direction; cand.append(x)
    kept, auto = [], []
    for x in cand:
        txt = (x['title'] or '') + ' ' + (x['abstract'] or '')
        ok = bool(P_TERMS.search(txt)) or (not x['abstract'] and bool(T_TERMS.search(x['title'] or '')))
        (kept if ok else auto).append(x)
    with open(os.path.join(ROOT, 'search', f'records_snowball{round_}.jsonl'), 'w') as fh:
        for x in kept: fh.write(json.dumps(x, ensure_ascii=False) + '\n')
    with open(os.path.join(ROOT, 'search', f'snowball{round_}_auto_excluded.csv'), 'w', newline='') as fh:
        w = csv.writer(fh); w.writerow(['openalex_id', 'doi', 'year', 'direction', 'title'])
        for x in auto: w.writerow([x['openalex_id'], x['doi'], x['year'], x['direction'], x['title']])
    for direction, files, n in (('backward', f1 + f2, sum(1 for x in cand if x['direction'] == 'backward')),
                                ('forward', f3, sum(1 for x in cand if x['direction'] == 'forward'))):
        k = sum(1 for x in kept if x['direction'] == direction)
        log_row({'date_utc': now(), 'source': f'OpenAlex snowball round {round_}', 'qid': f'SB{round_}-{direction}', 'scope': 'snowball',
                 'query': f'{direction} citations of {len(seed_oa)} seeds ({seedfile})', 'filters': 'openalex_id / cites filters',
                 'hits_reported': totals[direction], 'retrieved': totals[direction], 'kept': k, 'raw_files': f'{len(files)} files SB{round_}-*',
                 'notes': f'duplicates of known records: {totals[direction] - n}; new: {n}; excluded by automation (no unsteady-flow term): {n - k}; to screening: {k}'})
    print(f'candidates new: {len(cand)} | kept for screening: {len(kept)} | auto-excluded: {len(auto)}')

if __name__ == '__main__':
    main()
