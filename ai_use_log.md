# AI-use record — review method

Elsevier's AI policy asks that AI used in the **research method**
be described reproducibly in Methods, and that AI used in **manuscript preparation** be declared before the references.
This file records the method use. Tool: Claude Code (Anthropic), model Claude Opus 5.5, run on the first author's server;
sub-agents launched as scripted workflows (one prompt and one output schema per stage; every stage's raw output is kept).
Raw outputs of every stage are kept by the authors.

## Principles applied throughout

- Every AI step that produces data is followed by an **independent check** by a second agent that re-reads the source
  (record, abstract or PDF) and confirms or corrects each item; disagreements are adjudicated by explicit, written rules
  (`screening/criteria.md`, `extraction/adjudication_rules.md`) and logged.
- Agents copy numbers verbatim with page/table locators; **all unit conversions and calculations are done in code**
  (`scripts/wo_st.py`, tested against hand-worked cases), never by an agent.
- Values read only from abstracts are labelled `access = abstract only`; every value carries `verified_by_author = N`
  until an author checks it against the full text.
- Search, deduplication and DOI verification are deterministic scripts (`scripts/`), not AI judgements.
- The authors set the question, scope, title, data policy and declarations. The AI agent drafted the eligibility criteria
  from the authors' scope and proposed some inclusion and grouping rules (`extraction/method_decisions.md`).

## Runs

Only the runs of the review method are listed.

| Session | Run | Purpose | Agents | Output |
|---|---|---|---|---|
| S1 | wf_f6ea5eb5-fcb, wf_2e9834be-d4a, wf_55a2ddb0-d2a, wf_3395f168-0c4, wf_fb865e59-a12 | Title/abstract screening against `screening/criteria.md`: screener, blind second screener (772 records; raw agreement 657/772), adjudicator | 43 | `screening/screening.csv` |
| S1 | wf_f5d116e5-752 | Web search for legal free copies (138 papers) and verification | 10 | `fulltext/web_found.csv` |
| S1 | wf_b6c38914-67e, wf_5e9bb35a-a76, wf_383540f5-0ef | Check that each PDF supplied by the authors is the right paper, complete, and its version | 5 | `fulltext/verify_journal*.jsonl` |
| S2 | wf_7783b93d-342 (pilot, 20 papers), wf_f310c856-cae (70 papers) | Full-text eligibility and data extraction (extractor), then an independent checker per batch re-reading every PDF | 46 | `extraction/raw/run1_pilot.jsonl`, `run2_main.jsonl` → `scripts/merge_extraction.py` |
| S2 | wf_d30fffcb-48c | Provisional abstract-only extraction (31 papers not retrieved) with an independent check | 4 | `extraction/raw_abstract_only.jsonl` → `scripts/merge_abstract_only.py` |
| S2 | wf_9c02102c-d01 | Inputs for Womersley/Strouhal (503 points, verbatim with locators), independent check | 12 | `extraction/raw/wo_st_inputs_journal.jsonl` → `scripts/merge_wo_st.py`, `scripts/wo_st.py` |
| S3 | wf_a3402c0a-051, wf_79264c47-6a0 | Full-text eligibility and extraction of the 25 author-supplied papers, independent checker per batch | 14 | `extraction/raw/run3_s3_b1357.jsonl`, `run3_s3_b246.jsonl` |
| S3 | wf_5ea9dfbf-748 | Map of the 11 key reviews (scope, flow modes, Wo use, CFD appraisal), independent check | 2 | `extraction/raw_key_reviews.jsonl` → `extraction/key_reviews.csv` |
| S3 | wf_b6ab3af7-163 | Wo/St inputs for the 13 new synthesis reports (134 rows), independent check | 6 | `extraction/raw/wo_st_inputs_journal_s3.jsonl` |
| S3 | wf_54253272-00d, wf_735519dc-6cc | Outcome and modelling-practice coding of all 99 included reports (coder, independent checker) | 20 | `extraction/raw/coding_main.jsonl`, `coding_s3.jsonl` → `scripts/merge_coding.py` |
| S3 (20 Dec) | wf_6a603183-134, wf_450e2044-f8e | Full-text eligibility and extraction of the 22 further papers supplied on 20 December, independent checker per batch | 16 | `extraction/raw/run4_s4_b1357.jsonl`, `run4_s4_b2468.jsonl` |
| S3 (20 Dec) | wf_797a8c3c-e78 | Wo/St inputs for the 2 new synthesis reports (18 rows), independent check | 2 | `extraction/raw/wo_st_inputs_journal_s4.jsonl` |
| S3 (20 Dec) | wf_a5cbddda-ac7, wf_d9ec8f3b-b14 | Outcome and modelling-practice coding of the 16 new included reports (coder, independent checker) | 8 | `extraction/raw/coding_s4_b12.jsonl`, `coding_s4_b34.jsonl` |
| S3 (20 Dec) | wf_032055cb-143 | Energy comparisons of all controller-scheduled reports coded by reference, energy counted and thermal effect (146 rows), then every row checked against the paper by a second agent (102 confirmed, 40 corrected, 4 dropped) | 8 | `extraction/raw/scheduled_s4.jsonl` -> `scripts/merge_scheduled.py` |
| S3 (20 Dec) | one agent (late point check) | Check of the 26 operating points not covered one by one in the main rounds, against the PDFs | 1 | `extraction/late_point_checks.csv`; prompt `workflows/r024-late-point-check-prompt.js` |

Workflow scripts with the exact prompts: `extraction/*_workflow.js` and `workflows/*.js` (also in Data S1).

## Check outcomes (S2)

- Full-text decisions: 91 reports; the checker disputed 3 decisions, settled by rule (adjudication.csv).
- Values: 2,904 confirmed, 6 corrected, 21 disputed or rejected (read from figures or not found), 86 study-level
  values not explicitly checked (flagged).
- Wo/St inputs: 503 rows, 328 confirmed, 172 corrected by the checker, 3 added by the checker.

## Check outcomes (S3, 20 December 2026)

- Full-text decisions on the 22 further papers: 16 included, 6 excluded; the checker agreed with all 22.
- Merge rule corrected: 74 operating points that the checker had confirmed as a whole were labelled "unchecked" because
  their numbers sit in free text; they now carry the checker's verdict (`extraction/method_decisions.md`, item 6).
- The 26 operating points not covered one by one in the main rounds were checked by one more independent agent: the main
  outcome of all 26 was confirmed, with corrections to one period, three energy baselines and two notes
  (`extraction/late_point_checks.csv`).
- All reports together: 4,782 stated values, of which 4,728 confirmed, 10 corrected, 22 disputed or rejected and 22
  study-level values not explicitly checked (flagged).
