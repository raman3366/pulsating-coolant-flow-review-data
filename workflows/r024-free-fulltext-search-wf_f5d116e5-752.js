export const meta = {
  name: 'r024-free-fulltext-search',
  description: 'Web-search legal free copies (preprints, repositories, theses) of 138 paywalled papers; verify the finds',
  phases: [
    { title: 'Search', detail: '8 agents, ~17 papers each' },
    { title: 'Verify', detail: 'independent check that each find is the same work and legally free' },
  ],
}

const FILE = 'PROJECT_ROOT/fulltext/web_search_input.json'
const N = 138, K = 8
const SIZE = Math.ceil(N / K)
const batches = Array.from({ length: K }, (_, i) => ({ i, from: i * SIZE, to: Math.min(N, (i + 1) * SIZE) }))

const FIND = {
  type: 'object',
  properties: {
    results: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          rid: { type: 'string' },
          found: { type: 'boolean' },
          url: { type: 'string', description: 'URL of the PDF itself if possible, else the landing page that offers the PDF' },
          direct_pdf: { type: 'boolean' },
          kind: { type: 'string', enum: ['preprint', 'institutional_repository', 'thesis', 'author_page', 'publisher_free', 'conference_open', 'other', 'none'] },
          version: { type: 'string', enum: ['submittedVersion', 'acceptedVersion', 'publishedVersion', 'thesis_or_report', 'unknown', 'none'] },
          host: { type: 'string' },
          same_work: { type: 'string', enum: ['high', 'medium', 'low', 'none'] },
          note: { type: 'string' },
        },
        required: ['rid', 'found', 'url', 'direct_pdf', 'kind', 'version', 'same_work', 'note'],
      },
    },
  },
  required: ['results'],
}
const CHECK = {
  type: 'object',
  properties: {
    checks: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          rid: { type: 'string' }, url: { type: 'string' },
          verdict: { type: 'string', enum: ['confirmed', 'wrong_work', 'not_free', 'dead_link', 'not_legal_source', 'could_not_check'] },
          corrected_url: { type: 'string' },
          version: { type: 'string' },
          note: { type: 'string' },
        },
        required: ['rid', 'url', 'verdict', 'note'],
      },
    },
  },
  required: ['checks'],
}

const RULES = `Legal sources only. Never use, link or mention shadow libraries (Sci-Hub, LibGen, Anna's Archive, Z-Library, Nexus/STC,
or any mirror of them). Do not use ResearchGate or Academia.edu (login walls). Good legal places: preprint servers (SSRN, Research
Square, arXiv, TechRxiv, Preprints.org, engrXiv, ChemRxiv, OSF), university and national repositories (eprints, DSpace, Pure, HAL,
CORE, Zenodo, figshare, institutional theses), author or lab home pages, publisher pages that are free to read (open archive, bronze,
free conference proceedings), and open theses that contain the same study (mark kind=thesis). A paywalled publisher page is NOT a
find. Do not download files to disk.`

const found = await pipeline(
  batches,
  b => agent(`You help with a systematic review (pulsating/unsteady coolant flow in liquid and immersion cooling of batteries and
electronics). Read the JSON array in ${FILE} (fields: rid, p=priority, t=title, a=first author, y=year, v=venue, doi) and take the
entries with array index ${b.from} to ${b.to - 1} inclusive (${b.to - b.from} papers). These papers are paywalled at the publisher.

For EACH paper, search the web for a legally free full text of the same study: search the exact title in quotes, the title plus
"pdf", and the title plus the first author's surname; check preprint servers and repositories. Open a promising page (WebFetch) to
confirm the title and authors match before you report it, and give the PDF URL itself when the page shows one.
${RULES}
Return exactly one result per paper (all ${b.to - b.from}), with found=false, url="", kind="none", version="none", same_work="none"
when nothing legal and free exists. In note, say in a few words what you checked or why it is the same work.`,
    { label: `search:${b.from}-${b.to - 1}`, phase: 'Search', schema: FIND }),
)

const hits = found.filter(Boolean).flatMap(r => r.results).filter(x => x.found && x.url)
log(`${hits.length} candidate free copies found for ${new Set(hits.map(h => h.rid)).size} papers`)
let checks = []
if (hits.length) {
  const half = Math.ceil(hits.length / 2)
  const groups = [hits.slice(0, half), hits.slice(half)].filter(g => g.length)
  const out = await parallel(groups.map((g, gi) => () => agent(`You are an independent, skeptical checker for a systematic review.
Another agent claims each URL below is a legally free full text of the paper with that rid. The papers' titles, authors, years and
DOIs are in ${FILE} (match by rid). For EACH item, open the URL yourself (WebFetch; follow to the PDF if it is a landing page) and
decide: confirmed (same study, free to read, legal host), wrong_work, not_free (paywall or login), dead_link, not_legal_source (a
shadow library or a pirated mirror), or could_not_check (blocked to automated fetch; then say what the search result or the page
title showed). If you find a better direct PDF link on the same legal host, put it in corrected_url. Do not default to agreeing.
${RULES}

Items:
${JSON.stringify(g.map(h => ({ rid: h.rid, url: h.url, kind: h.kind, version: h.version, note: h.note })))}`,
    { label: `verify:${gi + 1}`, phase: 'Verify', schema: CHECK })))
  checks = out.filter(Boolean).flatMap(o => o.checks)
}
return { n_results: found.filter(Boolean).reduce((s, r) => s + r.results.length, 0), n_hits: hits.length, n_checks: checks.length,
  verdicts: checks.reduce((m, c) => (m[c.verdict] = (m[c.verdict] || 0) + 1, m), {}) }
