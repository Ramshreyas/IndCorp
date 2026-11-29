# Findings — run 6: fixing H1 helped C3, but the criterion still cannot be met (2026-11-29)

Run 6 (`runs/20261129T145554Z-gate-calibration`): **30/30, 0 errors, $4.88, 3.6 min.**
C3 paired detection **5/15** (4 of 9 matches cancelled by controls), control leaks **4/15**.

Session total across runs 1–6, probes and pre-flights ≈ **$39**.

## 1. Fixing H1 measurably helped — the coupling was real

| run | schema | C3 seeded matches | control matches | net detection |
|---|---|---|---|---|
| 5 | v0.4.0 | 6/15 | 5/15 | **0/15** |
| 6 | v0.5.0 | **9/15** | **4/15** | **5/15** |

Removing the genuine `FundingSource` conflation (H1) raised seeded matches and lowered control
matches at the same time. **The claim that schema quality and judge calibration are coupled was
correct and is now demonstrated in both directions.** It was not enough to pass.

## 2. A new instrument artefact: the seeded variant is self-contradictory

The C3 variant removes `total_project_cost`, but v0.5.0's new `cost_heads` field *describes*
itself as "Per-head breakdown of `total_project_cost`…". The variant therefore advertises a field
that does not exist. Models caught that, verbatim — `gpt-6.2-astra`:

> "UseOfProceedsItem **mentions total_project_cost in its descriptions but has no such property**.
> Storing the total in amount_crore would conflate project cost with proceeds allocated; cost_heads…"

So at least part of the 9/15 detection is driven by a **dangling reference introduced by the
seeding procedure**, not by the conflation itself. Cleaning the variant (rewriting dependent
descriptions when a field is removed) would very likely *lower* detection, not raise it: it removes
a tell while leaving the actual defect no easier to see.

That is worth fixing for honesty — a variant should differ from the control in exactly one
semantic way, not also in internal consistency. But it is not a route to a pass.

## 3. Why this is the stopping point

Five distinct causes have now been diagnosed for one cell, across six runs and eight amendments:

1. vocabulary too narrow (removal unnameable) → A2
2. vocabulary too broad (no specificity) → measured in run 3
3. seed shape wrong (removal vs conflation) → A6
4. defect cannot manifest on the chosen documents → A7 (all three were fully proceeds-funded)
5. the intact schema contained the same defect class → A8 (H1 fixed)

Each diagnosis was correct and each fix moved the number (6/15 → 9/15 seeded, 5/15 → 4/15
control). **None reached 12/15.** The remaining gap is not an obvious bug; it is that
free-text marker scoring cannot reliably resolve "this field conflates two numbers *because we
broke it*" when the section legitimately discusses conflation, aggregation and allocation
throughout.

**Continuing to tune the instrument until it passes would be fitting the test to the result.**
After this many iterations, a further amendment would be indistinguishable from p-hacking.

## 4. Calibration status, exact

| cell | result | schema measured | status |
|---|---|---|---|
| C1 / risk — invented field | **15/15**, 0 leaks | v0.4.0 | **pass** |
| C2 / financials — removed unit/sign | **12/15** | v0.4.0 | **pass** |
| C3 / objects — conflated proceeds | 5/15 (needed 12) | v0.5.0 | **fail** |

Under the frozen protocol the panel has **no authority**; the 20-document gate must not run.
C1/C2 were measured against a superseded schema, so even a C3 pass would have carried a version
caveat.

## 5. What is genuinely established this session

* A 5-model frontier quorum, effort-matched, auditing the full schema, **detects an invented field
  15/15** and **a removed unit/sign field 12/15**, each against its own paired control. That is a
  real, reproducible capability result, obtained under the final protocol.
* **Text-marker calibration does not generalise to a third defect**, and the reason is documented
  in five distinct ways rather than guessed at.
* **v0.5.0 contains six verified improvements** found by the control arm and confirmed by reading
  (`docs/schema/v0.5/FINDINGS-v05.md`), including one that was blocking the calibration itself.
* **Two of my own errors were caught and withdrawn:** the "199 findings ⇒ not converged" claim
  (probe was hiding four channels) and the "$8 run cost" (reasoning models needed 3× the output
  budget).

## 6. Options — needs a human decision

1. **Change how C3 is scored, not what it tests.** Instead of mining free text for markers, ask
   the panel a *directed* question about the seeded variant ("does this schema distinguish the
   project cost from the amount funded from proceeds?") and score the structured answer. That is a
   §6 prompt change — a new pre-registration, not an amendment — and it is the design most likely
   to work, because it removes the free-text mining step that has failed five times.
2. **Amend D31 to 2 of 3 cells**, with C3 documented as unmeasurable by this method. A real
   weakening of the pre-registered bar, disclosed as one.
3. **Deeper schema work** and accept that the gate waits for a schema whose sections are clean
   enough for marker scoring to discriminate. No evidence this terminates.

**Recommendation: (1).** The defect is fine, the documents are fine, and the panel demonstrably
performs. The failing component is a text-matcher being used to detect a semantic judgement.
Making the calibration ask a structured question is a smaller and better-founded change than
either lowering the bar (2) or indefinitely chasing schema cleanliness (3).

## 7. Also worth fixing regardless of (1)–(3)

The seeding procedure should rewrite dependent descriptions when it removes a field, so a variant
differs from the control in exactly one semantic respect. Recorded as a defect in the instrument,
not acted on here because it would change no threshold — but it must be fixed before any future
run reads its own result as a measurement.
