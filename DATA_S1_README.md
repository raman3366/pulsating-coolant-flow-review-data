# Data S1: data and code of the review

Data and code behind "Pulsating and intermittent coolant flow in liquid thermal management of batteries and
electronics: a systematic review with quantitative synthesis and a critique of modelling practice" (A.R. Lakshmipathi and D. Balakrishnan).

- `prisma_counts.csv`: counts at each PRISMA stage (Figure 1); `manuscript/counts.csv`: every count used in the text, with the
  file it comes from.
- `search/query_log.csv`: every query, date, filters and counts.
- `screening/`: criteria, title/abstract decisions with reasons (abstract text removed), full-text eligibility.
- `extraction_studies.csv`, `extraction.csv`, `extraction_values.csv`: study fields, operating points and every stated
  value with a page or table locator and the independent checker's verdict.
- `extraction/key_reviews.csv`: coding of the existing reviews compared in Table 1.
- `extraction/study_groups.csv`, `adjudication.csv`, `adjudication_rules.md`, `study_corrections.csv`, `late_point_checks.csv`:
  grouping of reports into studies, settled disagreements and logged corrections.
- `extraction/abstract_only*.csv`: papers known only from an abstract (not used in any table, plot or pooled number).
- `extraction/wo_st*.csv`: Womersley, Strouhal, amplitude ratio and Reynolds number inputs (as stated) and results
  (computed by `scripts/wo_st.py`); `wo_st_frequency_not_applied.csv` lists three reports whose stated
  frequency was not the one simulated.
- `extraction/coding_*.csv`, `synthesis_*`, `practice_tally.csv`: outcome and modelling-practice codes and the tallies
  used in the paper.
- `extraction/scheduled_savings.csv`, `scheduled_summary.md`: every stated energy comparison of controller-scheduled flow,
  coded by its reference, the energy counted and the thermal effect, with the independent checker's verdict.
- `scripts/`, `figures/scripts/`: the code behind every count, table and figure (Python 3; numpy, matplotlib, scipy,
  CoolProp). Run from this folder, in this order: scripts/wo_st.py, scripts/synthesis.py,
  figures/scripts/make_synthesis_figs.py, scripts/make_counts.py, figures/scripts/make_sched_fig.py,
  figures/scripts/make_prisma.py, figures/scripts/make_schematic.py. The `merge_*.py`,
  screening and search scripts are included as a record: they start from raw agent outputs, abstracts and search responses
  that are not in this package.
- `workflows/*.js`, `extraction/*_workflow.js`: the agent prompts and output schemas used for screening, retrieval checks,
  adjudication, extraction, checking and coding (Claude Code, Claude Opus 5.5); see `ai_use_log.md`. They are given as they were run, except that local paths,
  project labels and the description of the authors were edited. Where a prompt differs from Section 2 of the paper (for
  example on who set the criteria), the paper is correct.
- `extraction/method_decisions.md`: method decisions taken during the review.
- `refs_verification.csv`, `manuscript/cited_keys.csv`: DOI checks and the list of cited references.
- `fulltext/manifest.csv`: the version of each full text read (no files, no links).
Third-party abstracts and full texts are not included. Notes that spoke to the authors or to the processing steps were reworded for
publication; no value or decision was changed.
