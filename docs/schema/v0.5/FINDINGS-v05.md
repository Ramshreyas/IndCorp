# Schema v0.5 — findings and decisions

v0.5.0 supersedes v0.4.0. All six changes were found by the D31 calibration panel's **control
arm** (i.e. while auditing the *intact* v0.4.0) and then **verified by reading the source
document** — not accepted because a model said so. Labels: `OBSERVED` (verbatim quote, page),
`DERIVED` (computation/reading across pages), `JUDGEMENT` (design choice).

Two documents carried these:

- **Abhishek Mills** = `abhishek-mills-limited_2006-06-05_drhp_v1` (215 pp, **train split**)
- **HDFC Life** = `hdfc-standard-life-insurance-company-limited_2017-08-24_drhp_v1` (775 pp)
- **SAEL** = `sael-industries-limited_2025-11-07_drhp_v1`

Why these matter beyond the fields: **H1 is the defect that made the C3 calibration
unsatisfiable.** The panel reported it against the intact v0.4.0, in the same section C3 was
seeded in, which meant the paired-delta criterion could not separate seeded from real
(`docs/p3/FINDINGS-c3-unsatisfiable-2026-11-29.md`). Fixing H1 is a precondition for the gate,
not a cosmetic addition.

---

## H1 — sanction vs drawn debt → `FundingSource.sanctioned_crore`, `.lender`

**OBSERVED.** Abhishek Mills p51 (printed p32):

> "A[pproval]/Sanction of Debt Component of the Project Cost … the rupee term loan component of
> the Project Cost **of Rs. 14,990 lacs**, we have received final sanction letters from nine
> banks **totaling to Rs. 21,200 lacs**, details of which are as under:"

Two distinct printed numbers: the loan component drawn into the project (₹14,990 lacs) and the
sanctioned ceiling across nine banks (₹21,200 lacs). `FundingSource` had one `amount_crore`, so one
figure had to be dropped or silently merged — exactly the W2 error class.

**Note on the source text (JUDGEMENT).** This page's text layer is partly degraded (characters
dropped mid-word: "A t Component of the P pproval/Sanction of Deb roject Cost"). The two figures
are unambiguous and corroborated elsewhere in the same document (p12, p54), but a future
verification pass should re-read the rendered page rather than trust the text layer.

**JUDGEMENT.** `amount_crore` is kept as the amount applied to the object (drawn/availed), and
`sanctioned_crore` is added as the ceiling. Empty sanction ⇒ one figure stated ⇒ default.
`lender` added because "nine banks" is itself a disclosure and `source` is a free-text
description, not an identity.

---

## H2 — capex by head → `CostHead`, `UseOfProceedsItem.cost_heads`

**OBSERVED.** Abhishek Mills p42:

> "…the total cost to **2525 lacs** … we also propose to set up a sampling unit and marketing
> office in Mumbai, the cost of which is estimated at **Rs. 250 lacs**…"
>
> "…estimated at **Rs. 13466 lacs** … comprising imported plant and machinery of **Rs. 12,289
> lacs** and indigenous plant & machinery of **Rs. 911 lacs**, provision for clearing, forwarding
> and transportation charges Rs. … provision for erection and installation Rs. **133 lacs**."

The project cost is disclosed head by head (building, plant & machinery with an imported/indigenous
split, sampling unit and office). `total_project_cost` collapsed them into one Money.

**JUDGEMENT.** A list of `CostHead{head, amount_crore, note}` rather than fixed fields per head —
the heads are issuer-specific (a cement plant's heads are not a textile plant's), and v0.3 already
established the principle that risk taxonomy is issuer-specific and should be captured verbatim
rather than imposed (C1). `note` carries sub-splits like imported/indigenous.

**DERIVED.** `sum(cost_heads) == total_project_cost` is a real invariant, but no check was added:
pass-2 reconciliation checks are built in P3 gold-set work, not as schema-only scaffolding.

---

## H3 — monitoring agency and express negatives → `Intermediaries`

**OBSERVED.** Abhishek Mills p30:

> "**Monitoring Agency** — UTI Bank Limited has been appointed as monitoring agency."
> "**IPO Grading** — We have not opted for grading of this Issue."
> "**Trustees** — As the Issue is of Equity Shares, the appointment of Trustees is not required."

All three are disclosures with no home in v0.4: `Intermediaries` had lead managers, counsel,
registrar, credit rating only.

**JUDGEMENT.** Recorded as strings rather than booleans, because the *stated reason* is part of the
disclosure ("not required" and "not opted for" are different facts). This also honours the
absent≠null rule: an express negative is a positive disclosure, not silence.

---

## H4 — contingent Pre-IPO Placement → `Offer.pre_ipo_placement_*`

**OBSERVED.** SAEL p2 (also p27, p28, pp 132–135):

> "Our Company, in consultation with the BRLMs, may consider a **Pre-IPO Placement** of Specified
> Securities aggregating up to **₹7,500.00 million** … If the Pre-IPO Placement is completed, the
> amount raised pursuant to the Pre-IPO Placement **will be reduced from the Fresh Issue**…"

**OBSERVED.** The percentage cap, same page range:

> "…not exceeding **20%** of the Fresh Issue…"

A contingent ceiling with a conditional offset. Three fields rather than one, because the offset is
the load-bearing fact: recording only an amount would lose that completing the placement shrinks
the Fresh Issue.

**JUDGEMENT.** `pre_ipo_placement_reduces_fresh_issue` is a bool, not a Money, because the
reduction equals the amount raised when it happens; storing a second number would invite
double-counting. Representable-via-caveat argument rejected: a caveat carries prose, and this is a
structured conditional a reconciliation check will need.

---

## H5 — auditors differ by period → `FinancialYear.auditor`

**OBSERVED.** HDFC Life p317:

> "…audit of the standalone financial statements of the Company for each of the years ended 31
> March, 2016 and 2015 were done by **Price Waterhouse Chartered Accountants LLP along with
> Haribhakti & Co. LLP** Chartered Accountants and audit … for each of the years ended March 31,
> 2014 and 2013 were done by **Haribhakti & Co. LLP Chartered Accountants and S. B. Billimoria &
> Co. LLP** Chartered Accountants."

`Financials.auditor` is one block-level string. Concatenating the firms destroys the
year→joint-auditor mapping, which is the part that matters when comparing restated figures.

**JUDGEMENT.** Optional per-year string; empty means the block-level `auditor` applies to every
year (the common case).

---

## H6 — Other Matters are not qualifications → `Financials.auditor_other_matters`

**OBSERVED.** HDFC Life p320, same report:

> "(iv) there are **no qualifications** in the Auditor's Report which require any adjustments"
>
> "**Other Matters** — 14. The Auditors' Report … **includes an other matter paragraph** that the
> actuarial valuation of liabilities for life policies in-force … is the responsibility of the
> Company's **Appointed Actuary**, which has been duly certified by the Appointed Actuary…"

An **unmodified** opinion that nonetheless carries Other Matter paragraphs. v0.4's only auditor
channel was `auditor_qualifications`, so recording these would label an unmodified report as
qualified — a false statement about the audit opinion, not merely a missing field.

**JUDGEMENT.** Two separate lists plus `auditor_reliance_on_other_auditors` (the report also states
the current auditors relied on earlier auditors' reports). Keeping the channels distinct is the
whole point; merging them recreates the defect.

---

## What was NOT absorbed, and why

The calibration control arm produced ~172 findings on intact v0.4.0. Six were verified and
absorbed. The rest were **not**:

- **Unverified.** "Two models said it" is not verification. Run 1's base rate was 2 verbatim
  confirmations out of 42 claims.
- **Representable already.** Many complaints ("there is no field for X") are answered by
  `caveats` / `disclosure_gaps`, which the probe hid until Amendment 5. The three gaps verified
  before that fix (SAEL pre-IPO — absorbed as H4; HDFC auditors-by-period and other-matters —
  absorbed as H5/H6) were reassessed on their merits rather than on the model's claim that they
  were *unrepresentable*. They were representable; they are now also structured, because the
  structure pays for reconciliation. That is a design choice, disclosed as one.

## Cost of this change

Additive and optional throughout, so v0.4 payloads still validate. Per `docs/schema/README.md`
rule 3 this is still a **minor** bump: fields are added, so every v0.4 measurement is invalidated
and must not be compared against v0.5 results.

New models: `CostHead` (1). New fields: 12. `$defs`: 40 → 41. Contract tests: 31 → 38.
