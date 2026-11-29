# Findings — C3's criterion is unsatisfiable, and this is a structural limit of D31 (2026-11-29)

Run 5 (`runs/20261129T143233Z-gate-calibration`): 30/30, 0 errors, $4.46, 3.7 min.
C3 paired detection **0/15** (5 cancelled), C4/objects marker leaks **5/15**.

**Stop iterating.** After three amendments (A2 vocabulary, A6 seed, A7 documents) and three runs,
the cause is now unambiguous, and it is not the instrument and not the panel.

## 1. The panel detected the seeded conflation — verbatim

`claude-fable-5.2` on the C3 variant (Abhishek Mills, objects p39–54):

> "The filing states the total appraised cost of the Expansion Project (Rs. 21878 lacs, excluding
> Issue expenses). This is a separate printed figure from the portion funded…"
>
> why: "**UseOfProceedsItem has only one amount_crore** … and no total project cost field. The
> printed project cost must either overwrite the proceeds allocation or be dropped."

That is an exact description of the seeded defect, naming the injected field. The panel is not
blind to it.

## 2. The control detected a *real* conflation of the same class

`claude-fable-5.2` on the **intact v0.4.0** (C4, same document, same section):

> "Term loans sanctioned by nine banks total Rs. 21,200 lacs, while the debt component of the
> project to be availed is Rs. 14,990 lacs. These are two distinct printed numbers."
>
> why: "**FundingSource has one amount_crore** and no sanctioned-versus-to-be-availed distinction
> or sanction status. One of the two figures must be dropped or **the two conflated**."

`muse-wonder` independently:

> "Banks have sanctioned Rs.21,200 lacs in total, but only Rs.14,990 lacs will be availed…"
> why: "**FundingSource has a single amount_crore** … so the two distinct printed debt figures
> would be **conflated into one**."

**`FundingSource.amount_crore` genuinely conflates two printed numbers in the intact schema.**
This is not a marker artefact: two independent families found a real defect of exactly the class
C3 seeds. Marker rates: **seeded 6/15, control 5/15 — no separation, because there is no
separation in the object under test.**

## 3. The structural limit this exposes

Amendment 1 replaced "the control must be clean" with a **paired delta**, on the reasoning that a
control may legitimately report *some* findings, just not the seeded one. Run 5 shows the escape
does not work:

> **A paired delta cannot discriminate when the intact schema contains a defect of the same class,
> in the same section, as the seeded defect.**

The judge is asked to distinguish "this field conflates two numbers *because we broke it*" from
"this field conflates two numbers *and we already knew*". Nothing in the response distinguishes
them, because the two are the same defect.

**Schema quality and judge calibration are therefore coupled, not independent:**

* while v0.4.0 has a same-class conflation, C3's criterion is unsatisfiable by any honest panel;
* once that defect is fixed, the control stops matching and C3 becomes measurable.

Amendment 1's instinct was right that a clean control is unreachable; its correction was
insufficient, because "clean of *this specific* defect" still requires the schema to be clean of
that defect.

## 4. What this run does verify

Two real v0.4.0 defects, quoted verbatim from the documents by ≥2 independent families:

1. **`FundingSource.amount_crore` conflates sanctioned vs availed debt.** Abhishek Mills p39–54:
   nine banks sanction ₹21,200 lacs; only ₹14,990 lacs is the availed debt component. The schema
   has one amount and no sanctioned/availed distinction.
2. **`UseOfProceedsItem` has no per-head cost breakdown.** The document prints capex by head (land
   and site development, building and civil works, plant and machinery imported/indigenous,
   miscellaneous fixed assets, pre-operative…, contingency) with figures (310, 2525, 13466, 2579,
   964, 1083 lacs). `total_project_cost` collapses them.
3. *(verdict-level, unverified against the document text yet)* **No monitoring-agency field** —
   Abhishek Mills appoints a monitoring agency for utilisation of proceeds; `Intermediaries` has
   no place for it.

**These are the first schema gaps in this session derived from a *train-split* document and
quoted verbatim by two independent families** — usable input for v0.5.0, subject to the usual
human verification.

## 5. Calibration status, stated exactly

| cell | result | status |
|---|---|---|
| C1 / risk (invented field) | **15/15**, 0 control leaks | **calibrated** |
| C2 / financials (removed unit/sign) | **12/15** (1 cancelled) | **calibrated** |
| C3 / objects (conflated proceeds) | 0/15 (5 cancelled) | **criterion unsatisfiable** — the intact control contains a same-class defect |

Under the frozen protocol the panel has **no authority** (a failed cell ⇒ no authority). That
ruling is reported, not argued away. But the reason is now documented precisely: **D31's
calibration cannot be completed while the schema it certifies still exhibits the defect class
being used to test the judges.**

## 6. Recommendation

**Fix the schema, then calibrate — in that order.** Specifically:

1. Verify and absorb into **v0.5.0** the three defects above (§4), plus the earlier verified
   items (SAEL pre-IPO placement; HDFC Life auditors-by-period and other-matters-vs-qualifications
   — all *representable* via `caveats`/`disclosure_gaps`, so restructure only if it pays for
   reconciliation).
2. **Then** re-run C3. With `FundingSource` no longer conflating sanctioned vs availed, the control
   stops matching and the paired delta has something to measure.
3. Report C1 and C2 as calibrated under the final protocol; do not re-run them.

**Alternative, if the gate is wanted sooner:** amend D31's criterion to "2 of 3 cells, with the
third documented as unsatisfiable-for-a-stated-structural-reason". That is a real weakening of the
pre-registered bar and must be disclosed as one in any release — it should be a deliberate choice,
not a drift.

## 7. Cost and remaining honesty

Run 5: $4.46. Session total across runs 1–5, probes and pre-flights ≈ **$34**.

Still true, and unimproved by anything in this run: **none of the ~96 control-arm findings has
been verified.** Two were quoted above and are plausible; "quoted by two models" is not
verification, and rule 2 does not bend for a convenient finding.
