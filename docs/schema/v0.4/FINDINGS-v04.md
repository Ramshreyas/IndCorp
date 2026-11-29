# Schema v0.4 — findings and decisions

This is the record of how v0.4.0 came to be. The D31 calibration run
(`docs/p3/FINDINGS-gate-calibration-2026-11-28.md` §3) listed eight candidate gaps in
the intact v0.3.0 control. Its own §5 instruction was: **verify the gaps before encoding
them** — only two were verified verbatim at that point. This session did that
verification against the parsed corpus (`data/parsed/`), and the result is below.

Every claim is labelled `OBSERVED` (a verbatim quote from a document, page-cited),
`DERIVED` (a computation or reading across pages), or `JUDGEMENT` (a design choice).
The change record in `v0.4/drhp.py` tags each change G1–G10; that is the canonical
trace. This file is the evidence.

The documents read:

- **HDFC Life** = `hdfc-standard-life-insurance-company-limited_2017-08-24_drhp_v1` (775 pp)
- **Metropolis** = `metropolis-healthcare-limited_2018-09-28_drhp_v1` (682 pp)
- **Emaar** = `draft-prospectus-emaar-mgf-land-limited_2007-09-27_drhp_v1` (749 pp); the
  gate's 2010 refiling (`emaar-mgf-land-limited_2010-10-04_drhp_v1`) was spot-checked and
  shows the same structure.

---

## G1 — nested risk-group headings → `subgroup_heading`

**OBSERVED.** HDFC Life p25:

> `INTERNAL RISKS`
> `Risks Related to Our Business`
> `1. We may be unable to implement our growth strategies …`

`group_heading` (v0.3) is one string; the document prints **two** levels above the
numbered item. Storing one string either drops `Risks Related to Our Business` or
concatenates `INTERNAL RISKS` with it. `subgroup_heading` closes the gap without forcing
a structure on flat documents (JSW, Metropolis): it stays `None` there.

**JUDGEMENT.** `group_heading` is the top level, `subgroup_heading` the second, `heading`
the numbered item. This three-way split matches the only two-level document observed.
If a third level ever appears, this becomes a list — not now.

---

## G2 — foreign currency → `Money.currency` + currency-agnostic `SourceUnit`

**OBSERVED.** Metropolis p17 (definitions):

> `"AED"` are to Arab Emirates Dirham … `"KES"` are to Kenyan Shilling … `"MUR"` are to
> Mauritian Rupee … `"GHS"` are to Ghanaian Cedi

**OBSERVED.** Metropolis p21:

> Our Company also filed a suit before the Bombay High Court in July 2015 to recover an
> amount of **AED 5.97 million**, together with interest at the rate of 18% per annum.

**OBSERVED.** Metropolis p27:

> (II) Amount involved in relation to litigation involving Metropolis Bramser Lab
> Services (Mtius) Limited is **MUR 0.79 million**.

v0.3's `SourceUnit` is `inr_crore | inr_million | inr_lakh | inr_rupees | unknown`.
Recording AED as `unknown` destroys the currency; converting to crore invents an
exchange rate. Both violate the corpus rule that `source_unit`/`source_value` are
preserved verbatim. The fix decomposes the two dimensions v0.3 conflated: `currency`
(ISO 4217) + `source_unit` (currency-agnostic scale: whole/lakh/million/crore). A
validator forbids `value_crore` when `currency != "INR"`.

**DERIVED.** A cross-currency converter is the specific error the finding calls out
("converting to crore silently invents an exchange rate"); the validator makes that
error structurally impossible rather than a matter of discipline.

**JUDGEMENT.** `value_crore` became `Decimal | None` (was `Decimal(0)`). `None` now
means "not a convertible INR amount" — including the empty-`Money` placeholder state.
This is more honest than `Decimal(0)`, which is itself a real value.

---

## G3 — insurer two primary statements → `FinancialYear.statement_kind`

**OBSERVED.** HDFC Life p347:

> …the Restated Standalone **Statement of Revenue Account (Policyholders' Account/
> Technical Account)**, Restated Standalone **Statement of Profit and Loss Account
> (Shareholders' Account/Non-Technical Account)** …

An insurer files two primaries per period. v0.3's `FinancialYear` has one
`revenue_crore`/`pat_crore`. `statement_kind` (`profit_and_loss` | `revenue_account` |
`other`) lets `Financials.years` carry two entries per fiscal year, distinguished by
kind.

**JUDGEMENT.** Only the *structural* gap is closed. Insurer line items (gross/net
premium, benefits paid, surplus) are not modelled — that waits for a financial-services
issuer in the gold set, and is recorded as "deliberately not changed".

---

## G4 — consolidated/standalone → `Financials.consolidation_basis` + `list[Financials]`

**OBSERVED.** Emaar p501:

> **UNCONSOLIDATED** SUMMARY STATEMENTS OF ASSETS AND LIABILITIES … FOR EMAAR MGF LAND LIMITED
> **AND**
> **CONSOLIDATED** SUMMARY STATEMENT OF ASSETS AND LIABILITIES … FOR EMAAR MGF LAND LIMITED

**OBSERVED.** Emaar p597:

> Prior to April 1, 2006, the Company was a standalone entity without subsidiaries …
> the Company's standalone (unconsolidated) financial statements …

v0.3's `DRHPExtraction.financials` is a single object; the pair cannot be stored. The
root is now `list[Financials]`, each block carrying `consolidation_basis`.

**JUDGEMENT.** The older filing prints "unconsolidated"; later ones print "standalone".
One enum value `standalone` covers both; the docstring says so.

**DERIVED.** Pointer-layout implication: evidence keyed under `/financials/…` in v0.3
moves to `/financials/0/…` in v0.4. Any v0.3 evidence record must be re-keyed. Pre-1.0
this is still a minor bump (README rule 3), not major.

---

## G5 — capital commitments → `Financials.capital_commitments_crore` + note

**OBSERVED.** Emaar p468 (and p514 standalone, p570 consolidated, p598 JV):

> **Capital Commitments** (Rupees million) … the amount payable … is not being
> separately disclosed in the financial statements

**OBSERVED.** Emaar p598:

> There are no capital commitments for the Joint Venture – Leighton Construction (India)
> Private Limited.

Capital commitments are disclosed as a note **separate from** contingent liabilities
(v0.3 had only `contingent_liabilities_crore`). The field is `Money`; when the amount is
"not separately disclosed" it goes to `disclosure_gaps` with `reason=not_disclosed`,
never a fabricated number. `capital_commitments_note` holds the "cannot be ascertained"
prose.

**JUDGEMENT.** A single `Money` + note, not a list. The two observed disclosures are a
single note; a list is speculative and additive later.

---

## G6 — secured/unsecured borrowings → two fields

**OBSERVED.** Emaar p525:

> Cash Credit … **secured** against pledge of fixed deposit … Rupee Term Loan …
> **secured** by way of equitable mortgage … Non convertible debentures … **secured**
> by equitable mortgage …

**OBSERVED.** Emaar p526:

> Short Term loans include redeemable, non-convertible, **unsecured** debentures …
> **Unsecured** fully convertible debentures of Rs.17,919.5 million …

v0.3 had only `total_borrowings_crore`. `secured_borrowings_crore` and
`unsecured_borrowings_crore` are added alongside it.

**JUDGEMENT.** `total_borrowings_crore` is kept: some filings disclose only a total.
No reconciliation check (secured + unsecured == total) is added — pass-2 checks are
built in P3 gold-set work, not as schema scaffolding.

---

## G7 — litigation against subsidiaries → `LitigationAffects.subsidiary`

**OBSERVED.** Metropolis p27:

> **Litigation against our Subsidiaries** …
> (II) Amount involved in relation to litigation involving Metropolis Bramser Lab
> Services (Mtius) Limited is MUR 0.79 million.

**OBSERVED.** Metropolis p21:

> Our Company also filed a suit … to recover an amount of AED 5.97 million … [against]
> Star Metropolis

v0.3's `affects` is a free string with a four-value description (`issuer | promoter |
director | group_company`). It is now a closed enum `LitigationAffects` adding
`subsidiary`.

**JUDGEMENT.** Converting `affects` from `str` to a closed enum is the AGENTS.md rule
("closed enums for every categorical") applied to the field the finding touched — not a
side quest. `group_company` is kept for non-subsidiary group entities.

---

## G8 — quantified risks → `RiskQuantification` (replaces `is_quantified`)

**OBSERVED.** HDFC Life p32, risk #9:

> Following the listing of the Equity Shares in the Offer, our Promoters will
> collectively control, directly or indirectly, **approximately 81.30%** of our
> outstanding Equity Shares (assuming full subscription to the Offer) …

v0.3's `is_quantified: bool` says *that* a risk is quantified; the number itself had
nowhere to go. `quantification: list[RiskQuantification]` holds
`subject`/`value`/`range_low`/`range_high`/`unit`/`qualifier`.

**JUDGEMENT.** A list: a risk can attach more than one number. "approximately" maps to
`Qualifier.APPROXIMATE`. `is_quantified` is removed (a non-empty list *is* the signal).

---

## G9 — heading length → `max_length` 400 → 1000

**OBSERVED.** HDFC Life p41, risk #21 — the printed heading is **430 characters**:

> 21. Our Company is currently not in possession of certain of its secretarial records
> and filings for the period since its incorporation until 2010. There have also been
> inadvertent discrepancies in relation to certain secretarial records and filings by
> our Company. Accordingly, we cannot assure you that our Company will not be subject to
> any action, including monetary penalties, by the relevant regulatory authority in this
> regard.

**DERIVED.** 430 > 400, so v0.3 would truncate or reject a real heading. Cap raised to
1000 for headroom.

---

## G10 — risk-factor body → `RiskFactor.body`

**OBSERVED.** HDFC Life p32, risk #9 body (after the numbered heading):

> Our Promoters and Promoter Group will continue to control a significant number of
> Equity Shares … each of HDFC and Standard Life Mauritius shall have the right to:
> (i) nominate one Director … (ii) nominate up to two Directors …

Risk factors carry multi-paragraph enumerated detail beyond the heading. v0.3's
`summary` (800 chars) is not the place for it. `body` (max 5000) is added; `summary`
stays as the short form.

**JUDGEMENT.** `heading` = the numbered statement; `summary` = optional short form;
`body` = full detail. Three fields, distinct roles.

---

## Summary of verification

| # | Gap | Verdict | Evidence |
|---|---|---|---|
| G1 | nested group headings | **verified** | HDFC Life p25 |
| G2 | foreign currency | **verified** | Metropolis p17/p21/p27 |
| G3 | two primary statements | **verified** | HDFC Life p347 |
| G4 | consolidated/standalone | **verified** | Emaar p501/p597 |
| G5 | capital commitments | **verified** | Emaar p468/p514/p570/p598 |
| G6 | secured/unsecured borrowings | **verified** | Emaar p525/p526 |
| G7 | subsidiary litigation | **verified** | Metropolis p21/p27 |
| G8 | quantified risk data | **verified** | HDFC Life p32 |
| G9 | heading length | **verified** | HDFC Life p41 (430 chars) |
| G10 | risk body | **verified** | HDFC Life p32 |

All ten were verified verbatim this session; none is carried forward as an unverified
model candidate.
