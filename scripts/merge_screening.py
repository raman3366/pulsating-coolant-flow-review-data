#!/usr/bin/env python3
"""Merge screening decisions from a workflow journal into screening/screening.csv.

Pass 1 (first screener):  merge_screening.py first JOURNAL ROUND BATCHGLOB
    rows for every rid in the batch files; decision_1.. fields from agents labelled 'screen:*'.
Pass 2 (second, blind):   merge_screening.py second JOURNAL
    fills decision_2.. for rids returned by agents labelled 'verify:*'.
Pass 3 (adjudication):    merge_screening.py adjudicate JOURNAL
    fills final_decision/final_reason/adjudication_note from agents labelled 'adjudicate:*'.
final_decision = decision_1 when no second screen, or when both agree on the decision category.
"""
import csv, glob, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'screening', 'screening.csv')
COLS = ['rid', 'round', 'doi', 'year', 'title', 'decision_1', 'reason_1', 'unsteady_type', 'app', 'method', 'basis', 'note_1',
        'decision_2', 'reason_2', 'note_2', 'agree', 'final_decision', 'final_reason', 'adjudication_note']

def journal_results(path, prefix):
    lab, out = {}, []
    for l in open(path):
        e = json.loads(l)
        if e.get('type') == 'started': lab[e['agentId']] = e.get('label', '')
        if e.get('type') == 'result' and lab.get(e.get('agentId'), '').startswith(prefix) and e.get('result'):
            out.append((lab[e['agentId']], e['result']))
    return out

def load():
    return {r['rid']: r for r in csv.DictReader(open(OUT))} if os.path.exists(OUT) else {}

def save(rows):
    with open(OUT, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=COLS); w.writeheader()
        for r in sorted(rows.values(), key=lambda x: x['rid']): w.writerow({k: r.get(k, '') for k in COLS})

def settle(r):
    if r.get('decision_2'):
        r['agree'] = 'Y' if r['decision_2'] == r['decision_1'] else 'N'
        if r['agree'] == 'Y' and not r.get('adjudication_note'):
            r['final_decision'], r['final_reason'] = r['decision_1'], r['reason_1']
        elif r['agree'] == 'N' and not r.get('adjudication_note'):
            r['final_decision'], r['final_reason'] = 'pending', ''
    elif not r.get('final_decision') or r.get('final_decision') == 'pending':
        r['final_decision'], r['final_reason'] = r['decision_1'], r['reason_1']

def main():
    mode, journal = sys.argv[1], sys.argv[2]
    recs = {r['rid']: r for r in csv.DictReader(open(os.path.join(ROOT, 'screening', 'records.csv')))}
    rows = load()
    if mode == 'first':
        round_, bglob = sys.argv[3], sys.argv[4]
        want = [json.loads(l)['rid'] for f in sorted(glob.glob(bglob)) for l in open(f) if l.strip()]
        got = {}
        for lab, res in journal_results(journal, 'screen:'):
            for d in res.get('decisions') or []: got[d['rid']] = d
        missing = [x for x in want if x not in got]
        extra = [x for x in got if x not in set(want)]
        for rid in want:
            d = got.get(rid); rec = recs[rid]
            r = rows.get(rid, {'rid': rid}); r.update({'round': round_, 'doi': rec['doi'], 'year': rec['year'], 'title': rec['title']})
            if d:
                r.update({'decision_1': d['decision'], 'reason_1': d.get('reason', ''), 'unsteady_type': d.get('unsteady_type', ''),
                          'app': d.get('app', ''), 'method': d.get('method', ''), 'basis': d.get('basis', ''), 'note_1': d.get('note', '')})
            else:
                r.update({'decision_1': 'missing'})
            settle(r); rows[rid] = r
        print(f'want {len(want)}, got {len(got)}, missing {len(missing)}, extra rids {len(extra)}')
        if missing: print('missing:', ' '.join(missing))
    elif mode == 'second':
        n = 0
        for lab, res in journal_results(journal, 'verify:'):
            for d in res.get('decisions') or []:
                if d['rid'] not in rows: continue
                r = rows[d['rid']]; r.update({'decision_2': d['decision'], 'reason_2': d.get('reason', ''), 'note_2': d.get('note', '')}); settle(r); n += 1
        print('second-screen decisions merged:', n)
    elif mode == 'adjudicate':
        n = 0
        for lab, res in journal_results(journal, 'adjudicate:'):
            for d in res.get('verdicts') or []:
                if d['rid'] not in rows: continue
                r = rows[d['rid']]; r.update({'final_decision': d['final_decision'], 'final_reason': d.get('final_reason', ''),
                                              'adjudication_note': (d.get('note', '') or 'adjudicated') + (f" [evidence: {d.get('evidence')}{' ' + d['new_abstract_url'] if d.get('new_abstract_url') else ''}]")}); n += 1
                if d.get('unsteady_type'): r['unsteady_type'] = d['unsteady_type']
                if d.get('app'): r['app'] = d['app']
        print('adjudications merged:', n)
    save(rows)
    from collections import Counter
    print('final decisions:', dict(Counter(r['final_decision'] for r in rows.values())))

if __name__ == '__main__':
    main()
