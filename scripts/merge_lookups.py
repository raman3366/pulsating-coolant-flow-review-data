#!/usr/bin/env python3
"""Store abstracts found on the web (agents labelled 'lookup:*' in a workflow journal) in screening/records.csv,
only where the record has no abstract. abstract_source becomes 'web-full:<url>' or 'web-partial:<url>'.
Also writes screening/work/lookup_results.csv (rid, found, url, flow_time_varying, coolant_contact).
Usage: python3 scripts/merge_lookups.py JOURNAL"""
import csv, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def main():
    lab, items = {}, []
    for l in open(sys.argv[1]):
        e = json.loads(l)
        if e.get('type') == 'started': lab[e['agentId']] = e.get('label', '')
        if e.get('type') == 'result' and lab.get(e['agentId'], '').startswith('lookup:') and e.get('result'):
            items += e['result'].get('items') or []
    p = os.path.join(ROOT, 'screening', 'records.csv')
    rows = list(csv.DictReader(open(p))); cols = list(rows[0].keys()); by = {r['rid']: r for r in rows}
    n = 0
    for it in items:
        r = by.get(it['rid'])
        if r and not r['abstract'] and it['found'] != 'none' and it.get('abstract_text'):
            r['abstract'] = re.sub(r'\s+', ' ', it['abstract_text']).strip(); r['abstract_source'] = f"web-{it['found']}:{it.get('source_url', '')}"; n += 1
    with open(p, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rows)
    with open(os.path.join(ROOT, 'screening', 'work', 'lookup_results.csv'), 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['rid', 'found', 'source_url', 'flow_time_varying', 'coolant_contact'])
        for it in items: w.writerow([it['rid'], it['found'], it.get('source_url', ''), it.get('flow_time_varying', ''), it.get('coolant_contact', '')])
    from collections import Counter
    print('lookup items:', len(items), Counter(i['found'] for i in items), '| abstracts stored:', n)

if __name__ == '__main__':
    main()
