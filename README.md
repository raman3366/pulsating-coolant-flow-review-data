# Pulsating and intermittent coolant flow in liquid thermal management: systematic-review data and code

Data and code behind the review article

> A.R. Lakshmipathi and D. Balakrishnan, "Pulsating and intermittent coolant flow in liquid thermal management of batteries and
> electronics: a systematic review with quantitative synthesis and a critique of modelling practice"
> (submitted to *Renewable and Sustainable Energy Reviews*).

Authors:

- Anantha Raman Lakshmipathi (corresponding author), Centre of Excellence in Computational Discovery, Department of Mechanical
  Engineering, Rajalakshmi Institute of Technology, Chennai, Tamil Nadu, India - 600124
  (ORCID [0000-0003-3465-286X](https://orcid.org/0000-0003-3465-286X))
- Deepanraj Balakrishnan, Department of Mechanical Engineering, Prince Mohammad Bin Fahd University, Al-Khobar 31952,
  Saudi Arabia (ORCID [0000-0001-8986-6692](https://orcid.org/0000-0001-8986-6692))

The same files are supplied with the article as Data S1. Archived at Zenodo: https://doi.org/10.5281/zenodo.25469826
(version 1.0.0; all versions: https://doi.org/10.5281/zenodo.25469825).

## How to cite

Lakshmipathi AR, Balakrishnan D. Pulsating and intermittent coolant flow in liquid thermal management of batteries and
electronics: systematic-review data and code [dataset]. Version 1.0.0. Zenodo; 2026. https://doi.org/10.5281/zenodo.25469826

## Contents

| Path | What it holds |
|---|---|
| `search/query_log.csv` | Every query: source, string, date, filters, hits |
| `screening/` | Eligibility criteria, title/abstract decisions with reasons (third-party abstract text removed), full-text eligibility with exclusion codes |
| `prisma_counts.csv` | Counts at each PRISMA 2020 stage |
| `extraction_studies.csv` | One row per assessed report: design, fluid, geometry, waveform, comparison basis, modelling practice, findings, critical notes, the version of the full text read |
| `extraction.csv` | One row per operating point: conditions and outcomes, each with a page or table locator and the independent checker's verdict |
| `extraction_values.csv` | Every stated value with its locator and checker verdict |
| `extraction/wo_st*.csv` | Inputs for the Womersley and Strouhal numbers, amplitude ratio and Reynolds number as each paper states them, and the computed values |
| `extraction/coding_*.csv` | Outcome codes per point and modelling-practice codes per report, after the independent check |
| `extraction/synthesis_*`, `extraction/practice_tally.csv` | The tallies used in the article |
| `extraction/scheduled_savings.csv`, `extraction/scheduled_summary.md` | Every stated energy comparison of controller-scheduled flow, by reference, energy counted and thermal effect |
| `extraction/wo_st_frequency_not_applied.csv` | Three reports whose stated frequency was not the one simulated |
| `extraction/study_groups.csv` | Reports from one rig or model grouped into studies |
| `scripts/`, `figures/scripts/` | Python code that regenerates every count, table and figure of the article |
| `workflows/`, `extraction/*_workflow.js` | The prompts and output schemas of the AI-agent steps (screening support, retrieval checks, extraction, checking, coding) |
| `ai_use_log.md`, `extraction/method_decisions.md` | Record of generative-AI use and of the method decisions |

Full texts and abstracts of the reviewed papers are not redistributed.

## Regenerating the numbers

Python 3 with numpy, scipy, matplotlib and CoolProp. From the repository root:

```sh
python3 scripts/wo_st.py                     # Womersley, Strouhal, amplitude ratio, Reynolds number
python3 scripts/synthesis.py                 # direction-of-effect, magnitude and practice tallies
python3 figures/scripts/make_synthesis_figs.py   # must run before make_counts.py
python3 scripts/make_counts.py               # counts used in the text
python3 figures/scripts/make_sched_fig.py
python3 figures/scripts/make_prisma.py
python3 figures/scripts/make_schematic.py
```

## Use of generative AI

Claude Code (Anthropic) was used to support the screening, data extraction and coding, and to write the analysis scripts.
The values it extracted or coded were checked against the sources by a second, independent AI agent; only confirmed or
corrected values are used, and each extracted value carries a page or table locator to its source. The authors take full
responsibility for the data and code. Details: `ai_use_log.md`.

## Licences

Code (`scripts/`, `figures/scripts/`, `workflows/`, `*.js`): MIT (`LICENSE`). Data and documentation: CC BY 4.0
(`LICENSE-DATA`).
