export const meta = {
  name: 'r024-ta-screening',
  description: 'Title/abstract screening of 2,114 deduplicated records in 10 batches against the R024 criteria',
  phases: [ { title: 'Screen', detail: 'one screener per batch of ~211 records' } ],
}

const DEC = {
  type: 'object',
  properties: {
    rid: { type: 'string' },
    decision: { type: 'string', enum: ['core', 'fallback', 'mechanism', 'context_review', 'context_immersion', 'context_other', 'maybe', 'exclude'] },
    reason: { type: 'string', description: 'E1..E9 for exclude, else empty' },
    unsteady_type: { type: 'string', enum: ['periodic', 'reciprocating', 'scheduled', 'jet', 'other', ''] },
    app: { type: 'string', enum: ['battery', 'power_electronics', 'server_chip', 'channel', 'pv', 'other', ''] },
    method: { type: 'string', enum: ['experiment', 'numerical', 'both', 'analytical', 'review', 'unknown'] },
    basis: { type: 'string', enum: ['abstract', 'title_only'] },
    note: { type: 'string' },
  },
  required: ['rid', 'decision', 'reason', 'basis', 'note'],
}
const SCHEMA = { type: 'object', properties: { decisions: { type: 'array', items: DEC }, n_records_in_file: { type: 'integer' } }, required: ['decisions', 'n_records_in_file'] }

const ROOT = 'PROJECT_ROOT'
const batches = Array.from({ length: 10 }, (_, i) => String(i + 1).padStart(2, '0'))

phase('Screen')
const results = await pipeline(batches, b => agent(
`You are screening records for a systematic literature review (PRISMA title/abstract stage).

1. Read the screening protocol: ${ROOT}/screening/criteria.md (read it fully and apply it exactly).
2. Read every line of ${ROOT}/screening/work/batch_${b}.jsonl. It holds about 211 JSON records (rid, title, year, venue, type, abstract). The file is ~180 KB, so read it in parts (e.g. Read with offset/limit of 50 lines at a time, or 'sed -n' ranges with Bash) until you have seen every line; first count lines with 'wc -l'.
3. Return exactly one decision per record, for every rid in the file, using the protocol's decisions, reason codes and fields. n_records_in_file = the line count.

Be careful with the distinctions that matter most:
- 'core' needs BOTH a time-varying COOLANT FLOW and IMMERSION (liquid in direct contact with cells/devices). Flow-rate strategies that vary in time (pulse, intermittent, reciprocating, 'dynamic immersion' driven by heat generation) count; set unsteady_type accordingly.
- Pulse charging, pulsed discharge current, HPPC tests, pulsed lasers, pulsed heat loads with steady coolant flow are NOT unsteady flow (E3), unless the record is useful context.
- Pulsating/oscillating heat pipes are E1 even if for batteries or CPUs.
- Steady immersion cooling primary studies are 'context_immersion' (not exclude), because they feed the CFD-practice critique.
- Two-phase immersion only is E2.
- For records with '(no abstract)', decide from the title and venue; use 'maybe' when a title plausibly fits core or fallback but is ambiguous.
Notes must be your own words, at most 15 words. Do not invent details that the record does not state.`,
  { label: `screen:batch_${b}`, phase: 'Screen', schema: SCHEMA }))

return results.map((r, i) => ({ batch: batches[i], n_file: r && r.n_records_in_file, decisions: r ? r.decisions : null }))
