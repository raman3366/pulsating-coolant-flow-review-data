# Method decisions taken during the review (19-20 December 2026)

1. **Reports known only from an abstract** count as not retrieved in the PRISMA flow. They are cited in the narrative only
   where needed, marked as based on the abstract, and never enter tables, plots or pooled numbers.
2. **Reports from one rig or model** are grouped as one study in study-level counts; each report is still cited
   (`adjudication_rules.md` rule 3, `study_groups.csv`). Proposed by the AI agent.
3. **Minichannel and microchannel studies framed as electronics cooling** are included (`adjudication_rules.md` rule 1).
   Proposed by the AI agent.
4. **Versions of the full text.** 23 of the 115 included reports were read in a version other than the published article: 18
   accepted or submitted manuscripts and 5 theses on the same work (R0131, R0172, R0473, R0522, R2763). The published
   record is cited, values are taken as the version read states them, and Table S2 names the version of every report.
5. **Checked values only.** The synthesis uses only operating points whose extracted values the independent checker
   confirmed or corrected; unchecked and disputed points are excluded (`scripts/synthesis.py`).
6. **What counts as checked (corrected 20 December 2026).** An operating point that the checker confirmed as a whole, but
   whose numbers sit in free text and not in a value field, was first labelled "unchecked" by the merge script. It now
   takes the checker's verdict (`scripts/merge_extraction.py`). This changed 74 points, 43 of them in reports read
   earlier, and brought a few of them into the synthesis.
7. **Consistent baseline code for flow reversal.** One report compares a near-square flow reversal with one-way flow at the
   same peak rate; its mean absolute velocity is 0.996 of the peak. It is coded as an equal-mean-flow comparison, as are the
   other reports that compare reversal at constant speed with steady flow of the same speed (one more, R0131, was aligned on
   20 December). The change and the coder's original value are kept (`coding_corrections.csv`).
8. **No velocity from an unclear Reynolds number.** For one report the length scale behind the stated Reynolds number is not
   given, so no velocity and no Strouhal number were derived from it (`wo_st_no_re_velocity.csv`).
9. **Energy comparisons of controller-scheduled flow.** Every stated comparison was coded by the kind of reference, the energy
   counted, the thermal effect and what else changed, then checked by a second agent that re-opened the paper
   (`scheduled_workflow.js`, `scheduled_savings.csv`). Percentages that a paper leaves as two energies, or expresses
   relative to the schedule instead of the reference, were computed by script from the two stated energies
   (`scripts/merge_scheduled.py`). Averages of listed rows and two heating cases stay in the file but not in the figure.
10. **A claimed check is not a reported check.** A mesh or time-step study is coded as reported only if the paper gives its
   result (a change in a result, a table or a figure). A sentence that only says independence was examined is coded
   as not reported (for example R0508, R0579, R0707 and R3642).
11. **Late checks (20 December 2026).** The 26 operating points that the main checking rounds had not covered one by one were
   checked against the papers (`late_point_checks.csv`): the main thermal outcome of all 26 was confirmed. One report's
   pulse-only comparison (R0048) was coded in place of a confounded one, and three pump-energy values (R0462) were
   recomputed against the same plate (`coding_corrections.csv`).
12. **A stated frequency that was not simulated (20 December 2026).** Three battery simulations of one model (R0095, R0096,
   R0097) state 2-4 Hz forcing, but the inlet velocities plotted in two of them vary over 8 to 16 minutes. For R0095 the
   stated 1 s time step explains it: an integer-frequency sine with pi = 3.14 sampled every second gives the same slow waves
   and almost exactly the stated energy changes (with exact pi it would give steady flow). The 13 pumping energies of R0096,
   which gives neither a step nor a velocity plot, fit the same waves within 0.1 %. No Womersley or Strouhal number is
   computed for the three reports (`wo_st_frequency_not_applied.csv`), the three pumping-energy changes of R0095 leave the
   synthesis, and the three reports count as one study (`study_groups.csv`). Of the other included reports that state both a
   time step and a frequency, only R0857 has a step above a fifth of the period (0.01, unit not given, at 25 Hz: a quarter).
13. **Steady flow as the only yardstick.** Points that compare one pulsation with another stay in the data but are left out
   of the direction tally, the medians and the plots (`scripts/synthesis.py`, `scripts/make_counts.py`).
14. **One flow family changed.** R0140 switches its inlets on and off or between two levels, so it is counted as
   intermittent, like its companion report R0050 (`study_corrections.csv`).
15. **Null results.** A difference no larger than the paper's own grid deviation is coded as no change, not as a loss
   (R0568-p4, 0.03 %).
