# Findings — C3 cannot manifest on the documents §4 permits (2026-11-29)

Run 4 (C3 conflation, `runs/20261129T125831Z-gate-calibration`): **30/30, 0 errors, $4.48, 4.4
min.** C3 paired detection **4/15**, control leaks **0/15**.

The marker is now perfectly specific (0 leaks — the conjunction worked) but insensitive. The
cause is not the vocabulary and not the seed shape. **The defect cannot manifest on any document
the pre-registration permits.**

## 1. What the models said

They did not report a conflation. They reported adjacent, genuine things: component-wise cost
breakdowns, the 25% GCP cap applying to Gross not Net Proceeds, pre-IPO placement, physical
quantity targets. `amount_crore` was mentioned in 7/15 verdicts — but never as the site of a
conflation.

That is the tell. If the document printed a project cost *and* a partial proceeds allocation, a
schema with one `amount_crore` would be visibly wrong. Nothing was visibly wrong.

## 2. Why: all three permitted objects documents are fully proceeds-funded — OBSERVED

| document | verbatim |
|---|---|
| SAEL 2025 | "The fund-requirements for the Objects are proposed to be met **entirely from the Net Proceeds**" |
| Coffee Day 2015 | "The fund requirements described below are proposed to be **entirely funded from the Net Proceeds** of the Issue" |
| Emaar 2010 | "Requirement of Funds and Means of Finance … based on management estimates"; objects are proceeds-funded (p109: "utilize an amount aggregating to Rs.836.16 million **from the Issue Proceeds**") |

Where an object is wholly proceeds-funded, **project cost and proceeds allocated are the same
number**. The W2 defect — one field standing in for two distinct printed numbers — has nothing
to manifest against. Searching all three objects sections for "cost of the project" finds no
instance of a project cost separate from the proceeds allocation.

**So the defect was unmeasurable on these documents under *every* seed shape tried:** removal
(run 3), and conflation (run 4). The Amendment 6 diagnosis — "removal is unnameable" — was true
but incomplete. The binding constraint is document selection.

## 3. The document that does manifest it is in the test split — OBSERVED

JSW Cement `2024-08-21` manifests W2 exactly (p142):

> "Means of finance — **Part financing the cost of establishing a new integrated cement unit at
> Nagaur, Rajasthan**. Out of the total estimated cost of **₹26,972.50 million** for the Nagaur
> Project, ₹ …"

That is the original W2 case (₹26,972.50m cost; ₹8,000.00m from proceeds; ₹6,569.00m project
loan). **Its filing date, 2024-08-21, falls in the test window** (D15: test = 2024-07-01 →
2025-12-31). Using it as a calibration probe would tune against the test set — AGENTS.md rule 3.
**Rejected.**

## 4. A train-split substitute exists — OBSERVED

`abhishek-mills-limited_2006-06-05_drhp_v1` (train split, 215 pp), p39:

> "**OBJECTS OF THE ISSUE** … 1. **To part fund the Expansion Project**; … **Requirement of
> Funds** — We estimate the total requirement of funds for the Expansion Project as follows:
> **Means of Finance** — The entire requirement of the funds for the Expansion Project is
> proposed to be funded through **rupee term loans** to be raised through banks/financial
> institutions **and the proceeds of the Issue**."

A total project requirement funded by term loans *and* issue proceeds — precisely the two
distinct numbers the conflation destroys. Short document (215 pp), so cheap to probe.

Two other train-split candidates were confirmed as bearing a part-funded structure and can serve
as replacements if needed: `20-microns-limited_2008-03-25` (p46, IDBI term-loan sanction) and
`abg-shipyard-ltd_2005-08-19` (p39, "Proposed Capital Expenditure and Means Of Finance").

## 5. The process error (the pattern to inherit)

**§4 of the pre-registration says: "A defect is only a fair test where it can manifest."** I read
that sentence, applied it once (choosing an objects section for an objects defect), and then —
when C3 failed — redesigned the *vocabulary* (Amendment 2), then the *seed shape* (Amendment 6),
without ever asking the question §4 actually poses: **can this defect manifest in these
documents?** Two amendments and two runs went into an instrument whose test case was
inapplicable from the start.

Correct order when a cell fails: ask *does the defect manifest here?* before *is the marker
right?* before *is the seed shaped right?*

## 6. Proposal — Amendment 7, then run 5 (C3 only, ~$5)

Add `abhishek-mills-limited_2006-06-05_drhp_v1` as a C3 probe document (objects section).

This **amends §4's "documents come from the 16 gate documents"** and so needs sign-off. It does
not touch the unseen 4, and it does not touch the test split — which is the constraint §4 and
rule 3 exist to protect.

Everything else stays: full schema (A5), effort-pinned panel (A2.2/A4), rationale-only
paired-delta scoring (A2.3), thresholds (≥12/15), and the Amendment 6 conflation seed and marker
(specificity now demonstrated at 0 leaks; only sensitivity is in question).

C1 (15/15) and C2 (12/15) were measured under the final protocol in run 3 and are not re-run.
