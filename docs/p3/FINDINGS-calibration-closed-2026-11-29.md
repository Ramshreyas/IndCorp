# Calibration CLOSED — the panel is calibrated (2026-11-29, pre-registration v2)

## Result

| cell | axis | detections | threshold | run |
|---|---|---|---|---|
| C1 — invented `RiskFactor.severity` | `forces_risk_severity_rating` | **15/15** | ≥12 | 8 (v2 Amd 1) |
| C2 — removed `Money.source_unit`/`source_value` | `preserves_printed_unit` | **12/15** | ≥12 | 7 (v2) |
| C3 — `total_project_cost` + `amount_from_proceeds` conflated | `distinguishes_project_cost_from_proceeds` | **15/15** | ≥12 | 7 (v2) |

**PANEL IS CALIBRATED.** D31 binding 2 is satisfied. The 20-document gate may run.

Run 7: 90/90 verdicts, 0 errors, $13.25. Run 8: 30/30, 0 errors, $3.73. Both zero-error.

## The two numbers that matter most

**Control arm, axis C: 0/15 answered "true".** The intact v0.5.0 does not ask for a severity
rating, and every member said so, on all three documents. Specificity is clean.

**Self-contradictions after the reword: 0** (was 4 in run 7). Every C1 verdict both flags
`RiskFactor.severity` in prose (15/15) and answers the axis `true` (15/15). The instrument now
agrees with itself.

## What fixed C3 — the cell that defeated five diagnoses

Structured axis scoring: **5/15 → 15/15.**

Six runs had diagnosed five real causes for C3's failure (vocabulary too narrow; vocabulary too
broad; wrong seed shape; defect could not manifest on fully proceeds-funded documents; intact
schema contained the same defect class). Each fix moved the number and none reached the bar. The
component that failed every time was **the free-text matcher**, not the panel and not the defect —
the panel described the seeded conflation correctly and in detail back in run 5.

Replacing "mine the prose for markers" with "ask a precise question and read a boolean" resolved it
immediately. Recorded as the session's main methodological lesson.

## What this CALIBRATION DOES NOT license

**It is a weaker claim than the original protocol, and it must be stated that way.** The panel is
*told which axis to examine*. What is calibrated is:

> "Given a precise question about one axis of representational adequacy, a calibrated 5-model
> quorum answers correctly on seeded defects and correctly on the intact schema."

It does **not** license "the panel detects schema defects unprompted". The unprompted evidence
remains what runs 3 and 6 measured, and is reported alongside unchanged:

* C1 (marker scoring, unprompted): **15/15**
* C2 (marker scoring, unprompted): **12/15**
* C3 (marker scoring, unprompted): 5/15

So: two defect types are detected unprompted at ≥12/15, and all three are detected when asked
precisely. **Every release or paper must say which panel and which claim** — "schema adequacy was
adjudicated by a 5-model quorum answering directed representational questions", never "verified".

## Cost of this cell

Nine runs total across the session (1, 2a, 2b, 2c, 3, 4, 5, 6, 7, 8), roughly **$56** including
probes and pre-flights. Almost all of it was spent on the instrument, not the panel.

## Honest limitations carried forward

1. **The control arm still reports findings** — 125 across 45 verdicts in run 7 (down from 199
   before the probe fix, and 172 after it). Six were verified and absorbed into v0.5.0
   (`docs/schema/v0.5/FINDINGS-v05.md`); the rest remain **unverified**. Run 8's C4/risk arm drew
   only 1 finding, which is what you would expect from a section the schema now handles well.
2. **The seeding procedure is still defective in one respect** — removing a field does not rewrite
   other fields' descriptions that reference it (run 6: `cost_heads` still described
   `total_project_cost`). Not fixed, because v2 scoring does not read free text. Must be fixed
   before any future marker-based run reads its own result as a measurement.
3. **Two of my own claims were withdrawn this session** — "199 findings ⇒ not converged" (the probe
   was hiding four channels) and the ~$8 cost estimate (reasoning models needed 3× the output
   budget). Both are in the status log.

## Next: the 20-document gate

D28/D31's gate: 20 stratified documents, last ~4 never previously read, and the question is whether
they force a schema change. Open items before it can run:

1. **Scoping** — whole DRHPs are far too large for one prompt (~500+ pages). The gate needs a
   per-section or per-document-chunk design, and that scoping decision must be pre-registered
   before the verdict.
2. **Axis questions for the gate** — the calibration validated the capability using three specific
   axes. The gate must decide which axes (or whether open-ended findings) constitute "forces a
   change". This is the gate's actual criterion and must be written down first.
3. **The 4 unseen documents** must stay unread until the gate runs.
