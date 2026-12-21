# Full-text adjudication rules (R024, S2)

Decisions where the extractor and the independent checker disagree are settled here; each settled paper gets a row in
`extraction/adjudication.csv` (rid, final_decision, exclusion_code, reason).

1. **Electronics-framed minichannels (19 Dec 2026).** The authors' scope (decision of 18 Dec 2026)
   names mini/microchannels. A heated mini/microchannel or duct that the paper itself presents as electronics or
   battery cooling (its stated application, not only a passing mention) is `include_synthesis` with
   `application = channel`; it is plotted with its own marker in the synthesis. A channel with no battery/electronics
   framing is `exclude FT3` and serves as mechanism background in §3. First applied to A19 (R0568), A16 (R0558),
   A13/A14 (Fukue ribbed minichannels) and A10 (R0755).
2. Values the checker marks `not_found` or `from_figure` are dropped from `extraction.csv` (kept in
   `extraction_values.csv` with that status). A `wrong` value with a correct value and locator is replaced.

## Rule 3 (19 Dec 2026): grouping reports into studies
Reports by the same group on the same test section, or on the same computational model (same geometry and boundary
conditions), count as one study in study counts (`extraction/study_groups.csv`); each report is still cited and keeps its
own rows. Different devices or geometries from the same group stay separate (e.g. R0127 vs R0693, R0100 vs R0104,
R0523 vs R2926). Applied on the AI agent's own recommendation.
