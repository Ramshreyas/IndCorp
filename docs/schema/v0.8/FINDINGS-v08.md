# Schema v0.8 — re-gate themes G–L

v0.8.0 supersedes v0.7.0. Seven changes, all from the D28 re-gate's candidate register
(`docs/p3/GATE-verdict-2-2026-11-29.md`) after v0.7.0 took the capital-account cluster (A–F). Every
quote was checked against the page. **Four candidates were rejected** and are recorded here so they
are not re-litigated at the next gate.

Labels: `OBSERVED` · `DERIVED` · `JUDGEMENT`.

---

## H18 — financial-statement measurement detail

**OBSERVED.** GMR Energy 2014 p65:

> "Our **combined capital work-in-progress and intangible assets under development**, which
> represents our cumulative capital expenditure to construct/develop power projects…"

Hathway 2009 p372:

> "Our **depreciation/amortization expenses were Rs. 392.61 million in Fiscal 2007, Rs. 588.80
> million in Fiscal 2008 and Rs. 956.21 million in Fiscal 2009.**"

**DERIVED.** `FinancialYear` had revenue, EBITDA, PAT, equity, net worth, borrowings, cash and
operating cash flow — but no balance-sheet construction item and no depreciation line. A capex-heavy
issuer's capital intensity is unrecoverable from EBITDA alone, and GMR's disclosure is the single
clearest statement of how its money has been spent.

**JUDGEMENT.** CWIP and intangibles-under-development are **separate fields** even though GMR prints
them combined, because other filings print them apart. Recording the combined figure in one field
would make the other documents unrepresentable; two fields represent both (fill one, or both).

---

## H19 — `SourceUnit.BILLION` — a `preserves_printed_unit` failure the axis missed

**OBSERVED.** HDFC Life 2017 p574:

> "The Present Value of New Business Premium ("PVNBP") at the point of sale of the new business is
> **INR 162 billion**."

**DERIVED.** `SourceUnit` was `whole | lakh | million | crore | unknown`. There is no `billion`, so
this figure's printed scale had to be recorded as `unknown` — **the exact information destruction the
`preserves_printed_unit` axis exists to detect.**

**JUDGEMENT — and a real limitation, recorded.** The gate's axis answer was **0/490 broken** on
`preserves_printed_unit`, twice. Yet here is a document whose printed unit the schema cannot
represent. Two readings, and both matter:

1. The axis question asks a *general* question ("can the schema record the printed unit?"); a model
   answering it about `Money` sees `source_unit` and says yes, without walking every enum member
   against every amount in the section.
2. The candidate surfaced only because the panel *also* wrote open-ended findings, and the
   frequency "INR billion" appeared in a candidate is what made it visible.

**So the axis questions are a weaker instrument than 0/490 suggests.** They detect *structural*
absences (a missing field) reliably; they do not enumerate enum coverage. This is a limitation of
the calibration, not of the panel, and it belongs in the release disclosure alongside "answered
directed questions".

---

## H20 — three printed amounts in one litigation case

**OBSERVED.** Sahara Prime City 2009 p668:

> "…the tax demand has been reduced and stood at **Rs.1,29,19,798**. Against the demand
> **Rs.30,00,000 was paid under protest** on March 24, 2009…"

with the original demand at **Rs.54,23,41,644**.

**DERIVED.** `LitigationCase.amount_crore` is one `Money`. A tax case prints the *demand*, the
*demand as reduced on rectification*, and the amount *paid under protest* — three numbers that mean
three different things, and whose difference *is* the live exposure. One field forces the extractor
to pick one and drop two.

**JUDGEMENT.** `amount_crore` stays as the headline figure (most filings state only that) and the
three specific amounts are additive. This mirrors `UseOfProceedsItem`, where v0.1 learned the same
lesson for project cost vs proceeds.

---

## H21 — a ceiling is not a point value, on share counts

**OBSERVED.** Nuziveedu Seeds 2015 p138:

> "an Offer for Sale of **up to 11,869,466 Equity Shares** by the Selling Shareholders aggregating
> up to `[●]` million"

**DERIVED.** `Offer.total_issue_shares` / `fresh_issue_shares` / `offer_for_sale_shares` are bare
`int | None`. **`Qualifier` was introduced in v0.0.0 precisely because "up to ₹16,000 million" is not
₹16,000 million — and was never propagated to counts.** The same defect, five schema versions later,
on a different type.

**JUDGEMENT.** Three `*_qualifier` fields defaulting to `EXACT`, so existing payloads keep their
meaning. A `StatedCount{n, qualifier}` model would be cleaner but breaks the wire format for three
existing fields; that is a v1.0.0 decision, not a patch.

---

## H22 — thresholds that make a boolean decidable

**OBSERVED.** IRCON 2018 p693:

> "**Rs.330.10 million**, are to be considered as material pending litigation."

(the Board's Materiality Policy: 1% of total revenue)

Pine Labs 2025 p508:

> "The total amounts due derived as of December 31, 2024, was **Rs.5,078.18 million**"
> (material-creditor threshold **Rs.253.91 million**)

**DERIVED.** `LitigationCase.is_material` is a **boolean with no threshold anywhere in the schema.**
An annotator sets it from intuition. IRCON prints the rule: 1% of total revenue = ₹330.10 million.
Giving the schema the threshold turns `is_material` from an opinion into a computation — the same
argument W4 made for checks needing their inputs present.

**JUDGEMENT.** The threshold lives on `Financials`, not on each `LitigationCase`, because it is one
policy applied to every case. Both the percentage *and* the amount are stored: filings print one,
the other, or both, and deriving one from the other requires `revenue`, which is itself an extraction.

---

## The four rejections — recorded, deliberately

| # | doc | candidate | why rejected |
|---|---|---|---|
| a | House of Pearl 2009 p439 | "None of the companies or persons … are on the list of willful defaulters of the RBI" | Express **negative** declaration, no data. A `Caveat`, or a `disclosure_gaps` entry with `NIL_IN_CATEGORY`. |
| b | Emaar MGF 2010 p453 | "no dividends have been declared … during the years ended …" | Qualitative negative, no amounts. Caveat. |
| c | Hathway 2009 p75 | pending-deployment instrument policy ("invest the funds in high quality interest/dividend bearing liquid instruments") | Standard boilerplate prose. Caveat. |
| d | House of Pearl 2009 p451 | Board statement that nothing material has arisen since the last financial statements | Boilerplate. Caveat. |

Plus **HDFC Life 2017 p147** (offer expenses borne by the Selling Shareholders) — the **carried-forward
known rejection** from pre-registration v4 §4.4. It is the Hathway expense theme: qualitative,
no amounts, caveat-representable.

**Why write rejections down.** A rejection that survives only in a session's memory is re-discovered
at the next gate and accepted by a different reader, because it looks new. The next gate *will*
surface all five again — the panel reports them every time. `test_the_four_rejected_candidates_stay_rejected`
in `tests/test_schema.py` fails if any of them quietly grows a field.

---

## State

Additive, plus one enum member. Per README rule 3 this is a **minor** bump: v0.7 measurements are
invalidated. New fields: 12. `$defs`: 48 (unchanged — no new models). Contract tests: 51 → 57
(suite 155 → 161).

**All 28 re-gate candidates are now adjudicated**: 16 encoded in v0.7.0 (themes A–F), 7 encoded here
(themes G–L), 5 rejected as caveat-representable or carried-forward. Nothing is left unverified.

**Next:** re-gate on v0.8.0. The candidate register is exhausted, so the question is now whether
*v0.8.0* draws new candidates — and whether the panel's five known rejections return (they will;
they are excluded by §4.4).
