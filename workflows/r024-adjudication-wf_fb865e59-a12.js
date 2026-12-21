export const meta = {
  name: 'r024-adjudication',
  description: 'Adjudicate screening disagreements and maybes; first screen of 42 records from the earlier notes of the authors',
  phases: [ { title: 'Adjudicate', detail: '107 records in 2 batches' }, { title: 'Screen', detail: '42 earlier-note records' } ],
}
const ROOT = 'PROJECT_ROOT'
const VERD = { type: 'object', properties: { verdicts: { type: 'array', items: { type: 'object', properties: {
  rid: { type: 'string' },
  final_decision: { type: 'string', enum: ['core', 'fallback', 'mechanism', 'context_review', 'context_immersion', 'context_other', 'maybe', 'exclude'] },
  final_reason: { type: 'string', description: 'E1..E9 if exclude, else empty' },
  unsteady_type: { type: 'string', enum: ['periodic', 'reciprocating', 'scheduled', 'jet', 'other', ''] },
  app: { type: 'string', enum: ['battery', 'power_electronics', 'server_chip', 'channel', 'pv', 'other', ''] },
  evidence: { type: 'string', enum: ['abstract', 'web_abstract_new', 'author_evidence', 'title_only'] },
  new_abstract_url: { type: 'string', description: 'if you found an abstract on the web now, its URL; else empty' },
  note: { type: 'string', description: 'max 25 words: why this decision' } },
  required: ['rid', 'final_decision', 'final_reason', 'evidence', 'note'] } }, n_records_in_file: { type: 'integer' } }, required: ['verdicts', 'n_records_in_file'] }
const SCREEN = { type: 'object', properties: { decisions: { type: 'array', items: { type: 'object', properties: {
  rid: { type: 'string' }, decision: { type: 'string', enum: ['core', 'fallback', 'mechanism', 'context_review', 'context_immersion', 'context_other', 'maybe', 'exclude'] },
  reason: { type: 'string' }, unsteady_type: { type: 'string', enum: ['periodic', 'reciprocating', 'scheduled', 'jet', 'other', ''] },
  app: { type: 'string', enum: ['battery', 'power_electronics', 'server_chip', 'channel', 'pv', 'other', ''] },
  method: { type: 'string', enum: ['experiment', 'numerical', 'both', 'analytical', 'review', 'unknown'] },
  basis: { type: 'string', enum: ['abstract', 'web_abstract', 'title_only'] }, note: { type: 'string' } },
  required: ['rid', 'decision', 'reason', 'basis', 'note'] } }, n_records_in_file: { type: 'integer' } }, required: ['decisions', 'n_records_in_file'] }

phase('Adjudicate')
const adj = ['01', '02'].map(b => () => agent(
`You are the third reviewer (adjudicator) in a systematic-review screening. Read the protocol ${ROOT}/screening/criteria.md fully. Then read every line of ${ROOT}/screening/work/adj_${b}.jsonl (count lines with 'wc -l' first; read in parts). Each record has the title, abstract (or '(no abstract)'), abstract_source, the decisions and notes of screener_1 and screener_2 (screener_2 may be null when only one screener saw it), and sometimes 'author_evidence': the review author's own reading of the abstract, recorded in their earlier project notes. Treat author_evidence as reliable first-hand evidence.

For each record give the final title/abstract-stage decision under the protocol. Rules:
- Decide on the evidence, not by majority. 'core' needs a time-varying COOLANT FLOW and single-phase IMMERSION (direct liquid contact). 'Dynamic immersion' that only means forced circulation, or spatial zoning, is NOT time-varying (context_immersion). A heat-following or controller-scheduled flow rate IS time-varying (unsteady_type 'scheduled'). A pump that activates and pauses the flow is 'scheduled' (or 'periodic' if it has a set period).
- Indirect liquid cooling of batteries/electronics with time-varying flow = 'fallback'. PV-only applications: decide 'fallback' with app 'pv' (they are tagged later).
- For records with '(no abstract)', try to find the abstract now with WebSearch / WebFetch (load them with ToolSearch "select:WebSearch,WebFetch"; ScienceDirect returns 403, so use x-mol.com, colab.ws, ideas.repec.org, semanticscholar.org, researchgate, publisher pages other than ScienceDirect, SSRN listings). Put the URL in new_abstract_url and set evidence 'web_abstract_new'. Never invent content. If still unresolvable, keep 'maybe' only when the record plausibly is core/fallback; otherwise decide from the title.
- 'maybe' sends the record to full-text checking in the next session, so use it sparingly but honestly.
Return one verdict for every rid in the file.`, { label: `adjudicate:${b}`, phase: 'Adjudicate', schema: VERD }))

const scr = () => agent(`You are the FIRST screener for 42 records added from the review author's earlier literature notes (systematic review, title/abstract stage). Read the protocol ${ROOT}/screening/criteria.md fully and apply it. Records: ${ROOT}/screening/work/oth2_batch_01.jsonl (read every line). Key distinctions: 'core' needs BOTH a time-varying COOLANT FLOW and single-phase IMMERSION (direct liquid contact); an oscillating/synthetic liquid jet inside an immersion bath counts as time-varying coolant flow (unsteady_type 'jet'). Aeration (gas bubbling) or sloshing of an immersion bath is agitation, not coolant flow pulsation: 'context_immersion'. Steady immersion = context_immersion. Indirect liquid with time-varying flow = fallback. Pulsating air over cells = E4 unless it is a mechanism study of cylinder arrays (then 'mechanism'). Data/code records (Zenodo) = E6. Classic pulsating-flow or CFD-verification papers = mechanism or context_other. Notes in your own words, max 15 words. Return one decision per record.`, { label: 'screen:oth2_01', phase: 'Screen', schema: SCREEN })

const res = await parallel([...adj, scr])
return res.map(r => r ? (r.verdicts ? { kind: 'adj', n: r.verdicts.length, file: r.n_records_in_file } : { kind: 'screen', n: r.decisions.length, file: r.n_records_in_file }) : null)
