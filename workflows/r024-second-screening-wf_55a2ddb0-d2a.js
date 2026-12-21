export const meta = {
  name: 'r024-second-screening',
  description: 'Abstract look-ups for title-only records, blind second screening (targeted + 10% sample), first screen of supplementary records',
  phases: [
    { title: 'Lookup', detail: 'find abstracts on the web for 135 title-only records' },
    { title: 'Screen', detail: 'blind second screen: 510 targeted, 160 sampled; first screen of 84 supplementary' },
  ],
}
const ROOT = 'PROJECT_ROOT'
const DEC = {
  type: 'object',
  properties: {
    rid: { type: 'string' },
    decision: { type: 'string', enum: ['core', 'fallback', 'mechanism', 'context_review', 'context_immersion', 'context_other', 'maybe', 'exclude'] },
    reason: { type: 'string' },
    unsteady_type: { type: 'string', enum: ['periodic', 'reciprocating', 'scheduled', 'jet', 'other', ''] },
    app: { type: 'string', enum: ['battery', 'power_electronics', 'server_chip', 'channel', 'pv', 'other', ''] },
    method: { type: 'string', enum: ['experiment', 'numerical', 'both', 'analytical', 'review', 'unknown'] },
    basis: { type: 'string', enum: ['abstract', 'web_abstract', 'title_only'] },
    note: { type: 'string' },
  },
  required: ['rid', 'decision', 'reason', 'basis', 'note'],
}
const SCREEN_SCHEMA = { type: 'object', properties: { decisions: { type: 'array', items: DEC }, n_records_in_file: { type: 'integer' } }, required: ['decisions', 'n_records_in_file'] }
const LOOK_SCHEMA = { type: 'object', properties: { items: { type: 'array', items: { type: 'object', properties: {
  rid: { type: 'string' }, found: { type: 'string', enum: ['full', 'partial', 'none'] },
  abstract_text: { type: 'string', description: 'abstract or snippet text exactly as found (max ~1800 chars); empty if none' },
  source_url: { type: 'string' },
  flow_time_varying: { type: 'string', enum: ['yes', 'no', 'unclear'] },
  coolant_contact: { type: 'string', enum: ['immersion_direct', 'indirect_liquid', 'air_gas', 'two_phase', 'unclear'] },
}, required: ['rid', 'found', 'abstract_text', 'source_url', 'flow_time_varying', 'coolant_contact'] } } }, required: ['items'] }

const SCREEN_RULES = `Read the screening protocol ${ROOT}/screening/criteria.md fully and apply it exactly. Return exactly one decision per record for every rid in the file (count lines first with 'wc -l'; read the file in parts of ~50 lines so that you see every line). n_records_in_file = the line count.
Key distinctions: 'core' needs BOTH a time-varying COOLANT FLOW (pulsed, intermittent, reciprocating/bidirectional, oscillating, or flow rate deliberately varied in time, e.g. 'dynamic immersion' driven by heat generation) AND single-phase IMMERSION (liquid in direct contact with cells/devices). Steady immersion primary studies are 'context_immersion'. Indirect liquid (cold plate, microchannel, jacket, liquid jet on chip) with time-varying flow is 'fallback'. Pulse charging/discharge current, pulsed heat load with steady flow, lasers, plasma = E3. Pulsating/oscillating heat pipes = E1. Two-phase only (boiling, two-phase immersion) = E2. 'Dynamic immersion' or 'dynamic cooling' may mean a time-varying flow or merely a flowing (forced) coolant: read the abstract to decide, and use 'maybe' if it stays unclear. Notes in your own words, max 15 words.`

const lookup = b => agent(
`Find the published abstract (or a reliable description) of each paper listed in ${ROOT}/screening/work/lookup_${b}.jsonl (about 45 records: rid, title, doi, year, venue, first_author). Our databases had no abstract for them (mostly Elsevier papers; ScienceDirect blocks automated fetches with HTTP 403, so do not retry it).
Use WebSearch (load it and WebFetch with ToolSearch "select:WebSearch,WebFetch" if needed) with the exact title in quotes, and WebFetch on pages that carry abstracts, e.g. x-mol.com, semanticscholar.org, researchgate.net, scilit.com, publisher pages other than ScienceDirect (MDPI, IEEE, Springer, ASME, Wiley, Taylor & Francis, Begell), Google Scholar result snippets, conference sites. If a fetch is denied by a permission check, do not try to get around it; use another source.
For each rid return: found = full (whole abstract), partial (part of it, highlights or a snippet), or none; abstract_text = the text exactly as you found it (never write or reconstruct abstract text yourself; empty if none); source_url; and from that text only: flow_time_varying (does the COOLANT FLOW vary in time: pulsed, intermittent, reciprocating, flow-rate scheduling?) and coolant_contact (immersion_direct / indirect_liquid / air_gas / two_phase / unclear). Use 'unclear' rather than guessing. Spend your effort evenly; about two searches per record is usually enough. Return every rid in the file.`,
  { label: `lookup:${b}`, phase: 'Lookup', schema: LOOK_SCHEMA })

phase('Lookup')
// independent screens start alongside the look-ups
const indep = parallel([
  () => agent(`You are the FIRST screener for supplementary search records (systematic review, title/abstract stage). Records: ${ROOT}/screening/work/sup1_batch_01.jsonl (84 lines). ${SCREEN_RULES}`, { label: 'screen:sup1_01', phase: 'Screen', schema: SCREEN_SCHEMA }),
  () => agent(`You are an independent SECOND screener (blind: you do not see the first screener's decisions) for a systematic review, title/abstract stage. Records: ${ROOT}/screening/work/v2_sample_01.jsonl (160 lines, a random sample). ${SCREEN_RULES}`, { label: 'verify:sample_01', phase: 'Screen', schema: SCREEN_SCHEMA }),
])
const looks = await parallel(['01', '02', '03'].map(b => () => lookup(b)))
const found = {}
for (const r of looks.filter(Boolean)) for (const it of r.items) if (it.found !== 'none' && it.abstract_text) found[it.rid] = it
log(`abstracts found for ${Object.keys(found).length} of 135 title-only records`)

const batches = ['01', '02', '03', '04', '05']
const targeted = await parallel(batches.map(b => () => {
  const extra = (args[b] || []).filter(rid => found[rid]).map(rid => `${rid} [${found[rid].found}, ${found[rid].source_url}]: ${found[rid].abstract_text.slice(0, 1800)}`)
  return agent(`You are an independent SECOND screener (blind: you do not see the first screener's decisions) for a systematic review, title/abstract stage. Records: ${ROOT}/screening/work/v2_targeted_${b}.jsonl (102 lines). ${SCREEN_RULES}
${extra.length ? `\nFor ${extra.length} records whose file entry says '(no abstract)', an abstract or snippet was found on the web. Use it and set basis = 'web_abstract' for those records:\n${extra.join('\n\n')}` : ''}`,
    { label: `verify:targeted_${b}`, phase: 'Screen', schema: SCREEN_SCHEMA })
}))
const ind = await indep
const all = [...ind, ...targeted]
return {
  lookups_found: Object.keys(found).length,
  screens: all.map(r => r ? { n_file: r.n_records_in_file, n_dec: r.decisions.length } : null),
}
