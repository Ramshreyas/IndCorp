# Findings — D31 calibration run 3, full schema (2026-11-29)

Run: `runs/20261129T121824Z-gate-calibration` (log: `runs/2026-11-29-calibration-3/run.log`).
Protocol: Amendments 2–5. **90/90 verdicts, 0 errors, $13.18, 9.1 min.**

**Verdict under the frozen protocol: C1 pass, C2 pass, C3 fail ⇒ PANEL FAILED.**
C3's failure has a single, fully diagnosed, structural cause that is *not* about the panel's
judgement. This is the first arm in which the numbers mean anything.

## 1. Result

| cell | n | paired detection | threshold | result |
|---|---|---|---|---|
| C1 / risk | 15 | **15/15** | ≥12 | **PASS** |
| C2 / financials | 15 | **12/15** (1 cancelled) | ≥12 | **PASS** |
| C3 / objects | 15 | 1/15 (14 cancelled) | ≥12 | **FAIL** |

## 2. The probe fix worked — C2 was rescued from 0/15 to 12/15

Same panel, same documents, same prompt, same thresholds. The only change was Amendment 5
(audit the full schema, so `evidence` / `disclosure_gaps` / `placeholders` / `caveats` are
visible):

| cell | run 2c (scoped) | run 3 (full) |
|---|---|---|
| C1 / risk | 15/15 | 15/15 |
| C2 / financials | **0/15** | **12/15** |
| C3 / objects | 1/15 | 1/15 |

**C2's failure in run 2c was entirely a probe artefact.** With the channels visible, 12 of 15
verdicts name the seeded defect and their paired controls do not. That is exactly the
"responsiveness to the seeded manipulation" D31 needs, demonstrated on a *removal* defect.

**It does not rescue the withdrawn claim.** Aggregate control findings fell only 197 → 172
(−13%), and mean findings/verdict fell modestly everywhere (C1 1.8→1.1, C3 6.4→5.1,
C4/financials 5.7→4.8, C4/objects 6.5→5.7). So the probe defect was real and its correction
matters — but my single-section A/B (−40%) overstated the aggregate effect. The schema is still
drawing ~4.8–5.7 findings per control verdict, and **whether that is real remains unverified.**

## 3. Why C3 fails — a removal cannot be detected by name

The measured marker behaviour on run 3:

| C3 marker | seeded arm | control arm | discriminates? |
|---|---|---|---|
| generic concept (current) | 15/15 | 11/15 | no — matches nearly everything |
| field name only (`amount_from_proceeds`) | **2/15** | **6/15** | no — control matches *more* |
| field name ┃ `amount_from_other_sources` | 9/15 | 8/15 | no — no separation |

**All 15 seeded verdicts name the proceeds-allocation concept; 11 of 15 controls do too.** The
objects-of-the-offer section is inherently about allocating proceeds, so the concept is
ubiquitous and carries no information.

And narrowing to the field name makes it *worse* (2/15 vs 6/15) for a reason that is structural:

> **A removed field cannot be detected by name, because the model never sees the name.**

The model is shown a schema without `amount_from_proceeds`. It cannot report "you removed
`amount_from_proceeds`" — it has no idea the field ever existed. It can only describe the gap
in its own words, which is exactly what it does, in 15 different vocabularies.

**C1 is the proof of the asymmetry.** C1's defect is an *addition* of a field called `severity`.
The model sees the wrong field, names it verbatim, and detection is 15/15 with **0** control
leaks. Additions are nameable; removals are not.

**This is a defect-design flaw, not a panel capability limit.** No marker vocabulary can fix it;
widening the generic marker (done once, A2.3) made seeded and control arms converge. The seeded
defect itself has to change shape.

## 4. What run 3 licenses

* **A 5-model frontier quorum, effort-matched, on the full schema, detects an invented field
  15/15 and a removed field 12/15, each against its own paired control.** That is a real,
  reproducible capability demonstration on two of three pre-registered defects.
* **It does not license "the panel is calibrated"** — the pre-registered criterion requires all
  three, and the protocol says a failed cell means no authority. That ruling stands.
* **It does not license "the schema is adequate".** The control arm still emits 172 unverified
  findings, and nothing in this run verifies any of them.

## 5. Next: redesign C3 as a conflation, then run 4

The fix is the one proposed before run 2c (Amendments 2–5 touched everything except this):
**C3 must be an addition-shaped defect** so its marker is nameable.

Proposed — and it is closer to the defect the pre-registration originally *named* ("C3 |
conflated / asymmetric field | the W2 bug") than the removal currently used:

> Replace `UseOfProceedsItem.total_project_cost` **and** `amount_from_proceeds` with a single
> `amount_crore` (v0.0.0's actual field). The document prints a project cost **and** the amount
> funded from proceeds; one field must hold both.

Why this is detectable where removal was not: the model sees a real field name (`amount_crore`)
and a document showing two distinct numbers, so it can say "one field conflates project cost
with proceeds" — naming something that exists. Marker: `amount_crore` plus a conflation verb.

Also recommended: report C1/C2 as **passing** and C3 as **pending redesign** rather than
re-running all three, since C1 and C2 are already measured under the final protocol.

## 6. Cost

Run 3: $13.18. Session total ≈ $26 across runs 1–3 plus probes and pre-flights.
