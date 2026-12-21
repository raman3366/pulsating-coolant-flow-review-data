export const meta = {
  name: 'r024-snowball1-screening',
  description: 'Screen 924 snowball round-1 records; blind second screen of their core/fallback/maybe candidates with abstract look-ups',
  phases: [ { title: 'Screen', detail: '5 batches of ~185' }, { title: 'Verify', detail: 'blind second screen of candidates per batch' } ],
}
const ROOT = 'PROJECT_ROOT'
const DEC = { type: 'object', properties: {
  rid: { type: 'string' }, decision: { type: 'string', enum: ['core', 'fallback', 'mechanism', 'context_review', 'context_immersion', 'context_other', 'maybe', 'exclude'] },
  reason: { type: 'string' }, unsteady_type: { type: 'string', enum: ['periodic', 'reciprocating', 'scheduled', 'jet', 'other', ''] },
  app: { type: 'string', enum: ['battery', 'power_electronics', 'server_chip', 'channel', 'pv', 'other', ''] },
  method: { type: 'string', enum: ['experiment', 'numerical', 'both', 'analytical', 'review', 'unknown'] },
  basis: { type: 'string', enum: ['abstract', 'web_abstract', 'title_only'] }, note: { type: 'string' },
  web_abstract_url: { type: 'string' } }, required: ['rid', 'decision', 'reason', 'basis', 'note'] }
const SCHEMA = { type: 'object', properties: { decisions: { type: 'array', items: DEC }, n_records_in_file: { type: 'integer' } }, required: ['decisions', 'n_records_in_file'] }
const RULES = `Read the screening protocol ${ROOT}/screening/criteria.md fully and apply it exactly. Key distinctions: 'core' needs BOTH a time-varying COOLANT FLOW (pulsed, intermittent, reciprocating/bidirectional, oscillating, oscillating/synthetic liquid jet, or flow rate deliberately varied in time by a schedule or controller) AND single-phase IMMERSION (liquid in direct contact with cells/devices). 'Dynamic immersion' meaning only forced circulation, or spatial zoning, is not time-varying (context_immersion). Indirect liquid (cold plate, micro/minichannel, jacket, liquid jet on chip) with time-varying flow = 'fallback'. Classic pulsating/oscillating-flow heat-transfer studies not tied to batteries/electronics = 'mechanism'. Pulse charging/discharge, pulsed heat load with steady flow, lasers, plasma = E3. Pulsating/oscillating heat pipes = E1. Two-phase only = E2. Air/gas-only battery/electronics cooling = E4. Notes in your own words, max 15 words; never invent details.`
const batches = ['01', '02', '03', '04', '05']

const out = await pipeline(batches,
  b => agent(`You are the FIRST screener (systematic review, title/abstract stage) for records found by citation snowballing. Records: ${ROOT}/screening/work/sb1_batch_${b}.jsonl (about 185 lines; count with 'wc -l', read in parts of ~50 lines so you see every line). Many have '(no abstract)': decide from title and venue; use 'maybe' when a title plausibly fits core or fallback but is ambiguous. ${RULES} Return one decision per record; n_records_in_file = line count.`,
    { label: `screen:sb1_${b}`, phase: 'Screen', schema: SCHEMA }),
  (first, b) => {
    if (!first) return null
    const cand = first.decisions.filter(d => ['core', 'fallback', 'maybe'].includes(d.decision)).map(d => d.rid)
    if (!cand.length) return { decisions: [], n_records_in_file: 0 }
    return agent(`You are an independent SECOND screener (blind: you do not see the first screener's decisions) for a systematic review, title/abstract stage. Screen ONLY these ${cand.length} records from ${ROOT}/screening/work/sb1_batch_${b}.jsonl: ${cand.join(', ')}. Get each record's line with grep (e.g. grep -F '"rid": "R2301"' FILE).
For records with '(no abstract)', first try to find the abstract on the web: WebSearch with the exact title in quotes and WebFetch on x-mol.com, colab.ws, ideas.repec.org, semanticscholar.org, MDPI/IEEE/Springer/ASME/Wiley/T&F/Begell pages (ScienceDirect returns 403; do not retry it; load the tools with ToolSearch "select:WebSearch,WebFetch"). If found, decide from it, set basis 'web_abstract' and give web_abstract_url. Never invent abstract content.
${RULES} Return one decision for each of the ${cand.length} rids; n_records_in_file = ${cand.length}.`,
      { label: `verify:sb1_${b}`, phase: 'Verify', schema: SCHEMA })
  })
return out.map((r, i) => ({ batch: batches[i], second: r ? r.decisions.length : null }))
