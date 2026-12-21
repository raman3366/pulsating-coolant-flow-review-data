export const meta = {
  name: 'r024-snowball2-screening-adj',
  description: 'Screen 662 snowball round-2 records (first + blind second on candidates) and adjudicate 57 round-1 disagreements/maybes',
  phases: [ { title: 'Screen' }, { title: 'Verify' }, { title: 'Adjudicate' } ],
}
const ROOT = 'PROJECT_ROOT'
const DEC = { type: 'object', properties: {
  rid: { type: 'string' }, decision: { type: 'string', enum: ['core', 'fallback', 'mechanism', 'context_review', 'context_immersion', 'context_other', 'maybe', 'exclude'] },
  reason: { type: 'string' }, unsteady_type: { type: 'string', enum: ['periodic', 'reciprocating', 'scheduled', 'jet', 'other', ''] },
  app: { type: 'string', enum: ['battery', 'power_electronics', 'server_chip', 'channel', 'pv', 'other', ''] },
  method: { type: 'string', enum: ['experiment', 'numerical', 'both', 'analytical', 'review', 'unknown'] },
  basis: { type: 'string', enum: ['abstract', 'web_abstract', 'title_only'] }, note: { type: 'string' }, web_abstract_url: { type: 'string' } },
  required: ['rid', 'decision', 'reason', 'basis', 'note'] }
const SCHEMA = { type: 'object', properties: { decisions: { type: 'array', items: DEC }, n_records_in_file: { type: 'integer' } }, required: ['decisions', 'n_records_in_file'] }
const VERD = { type: 'object', properties: { verdicts: { type: 'array', items: { type: 'object', properties: {
  rid: { type: 'string' }, final_decision: { type: 'string', enum: ['core', 'fallback', 'mechanism', 'context_review', 'context_immersion', 'context_other', 'maybe', 'exclude'] },
  final_reason: { type: 'string' }, unsteady_type: { type: 'string', enum: ['periodic', 'reciprocating', 'scheduled', 'jet', 'other', ''] },
  app: { type: 'string', enum: ['battery', 'power_electronics', 'server_chip', 'channel', 'pv', 'other', ''] },
  evidence: { type: 'string', enum: ['abstract', 'web_abstract_new', 'author_evidence', 'title_only'] }, new_abstract_url: { type: 'string' },
  note: { type: 'string' } }, required: ['rid', 'final_decision', 'final_reason', 'evidence', 'note'] } }, n_records_in_file: { type: 'integer' } }, required: ['verdicts', 'n_records_in_file'] }
const RULES = `Read the screening protocol ${ROOT}/screening/criteria.md fully, INCLUDING Amendment 1.1 at the end, and apply it exactly. Key distinctions: 'core' needs BOTH a time-varying COOLANT FLOW (pulsed, intermittent, reciprocating/bidirectional, oscillating or synthetic liquid jet, or a flow rate deliberately varied in time by a schedule or controller) AND single-phase IMMERSION (liquid in direct contact with cells/devices). Indirect liquid (cold plate, micro/minichannel, jacket, tubes in PCM, liquid jet/spray on a device) with time-varying flow = 'fallback'. For battery thermal-management CONTROL-STRATEGY papers: 'fallback' with unsteady_type 'scheduled' only if the record states that the LIQUID coolant flow rate or pump operation is varied in time; if the controlled variable is only coolant temperature, compressor power, heating or vehicle-level energy, it is not unsteady coolant flow (E9 or context_other). Pre-2010 liquid electronics/battery pulsation studies = 'mechanism' (note 'pre-2010 application (seminal)'). Classic pulsating-flow heat-transfer studies = 'mechanism'. Pulse charging, pulsed heat load with steady flow = E3. Pulsating heat pipes = E1. Two-phase only = E2. Air-only battery/electronics = E4. Notes in your own words, max 15 words; never invent details.`
const LOOK = `For records with '(no abstract)', try to find the abstract on the web first: WebSearch with the exact title in quotes; WebFetch on x-mol.com, colab.ws, ideas.repec.org, semanticscholar.org, MDPI/IEEE/Springer/ASME/Wiley/T&F/Begell pages (ScienceDirect returns 403: do not retry it; load the tools with ToolSearch "select:WebSearch,WebFetch"). Never invent abstract content.`
const batches = ['01', '02', '03', '04']

const scr = pipeline(batches,
  b => agent(`You are the FIRST screener (systematic review, title/abstract stage) for records found by citation snowballing (round 2). Records: ${ROOT}/screening/work/sb2_batch_${b}.jsonl (about 165 lines; count with 'wc -l', read in parts of ~50 lines so you see every line). For '(no abstract)' records decide from title and venue; use 'maybe' only when a title plausibly fits core or fallback. ${RULES} Return one decision per record; n_records_in_file = line count.`,
    { label: `screen:sb2_${b}`, phase: 'Screen', schema: SCHEMA }),
  (first, b) => {
    if (!first) return null
    const cand = first.decisions.filter(d => ['core', 'fallback', 'maybe'].includes(d.decision)).map(d => d.rid)
    if (!cand.length) return { decisions: [], n_records_in_file: 0 }
    return agent(`You are an independent SECOND screener (blind: you do not see the first screener's decisions). Screen ONLY these ${cand.length} records from ${ROOT}/screening/work/sb2_batch_${b}.jsonl: ${cand.join(', ')} (get each line with grep -F '"rid": "Rxxxx"' FILE). ${LOOK} If found, set basis 'web_abstract' and give web_abstract_url. ${RULES} Return one decision for each of the ${cand.length} rids; n_records_in_file = ${cand.length}.`,
      { label: `verify:sb2_${b}`, phase: 'Verify', schema: SCHEMA })
  })
const adj = parallel(['01', '02'].map(b => () => agent(
`You are the third reviewer (adjudicator) in a systematic-review screening. Records with the two screeners' decisions and notes are in ${ROOT}/screening/work/adj2_${b}.jsonl (read every line). ${RULES}
Decide on the evidence, not by majority. ${LOOK} Put any URL found in new_abstract_url and set evidence 'web_abstract_new'. Keep 'maybe' only when the record plausibly is core/fallback and the evidence cannot settle it (it then goes to full-text checking). Note: max 25 words. Return one verdict per rid.`,
  { label: `adjudicate:adj2_${b}`, phase: 'Adjudicate', schema: VERD })))
const [s, a] = await Promise.all([scr, adj])
return { screen: s.map(r => r ? r.decisions.length : null), adj: a.map(r => r ? r.verdicts.length : null) }
