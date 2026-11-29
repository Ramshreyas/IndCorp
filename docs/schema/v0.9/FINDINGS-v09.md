# Schema v0.9 — the 3-document rule, and two corrections

v0.9.0 supersedes v0.8.0. This version is less about new fields than about **a process change and the
mistake that forced it**.

Labels: `OBSERVED` (verbatim, page) · `DERIVED` · `JUDGEMENT`.

---

## 1. The mistake v0.8.0 shipped

v0.8.0 added:

```python
litigation_materiality_threshold_pct_of_revenue: Decimal | None
```

from **IRCON 2018 p693 alone**, where the threshold is 1% of total revenue. Verification across five
documents showed the basis is *not* revenue in most filings:

| doc | page | stated basis |
|---|---|---|
| IRCON 2018 | p693 | "Rs.330.10 million … material pending litigation" = **1% of total revenue** |
| Metropolis 2018 | p515 | "in excess of **two per cent. of the consolidated profit after tax**" |
| SAEL 2025 | p646 | "5% of the average of the absolute value of the **profit/loss after tax**" (₹103.19m) |
| Tata Capital 2025 | p632 | "5% of the average of the absolute value of **profit or loss after tax**, as per the last three restated consolidated financial statements" (₹1,654.6m) |
| Tolins Tyres 2024 | p413 | "5% of the average of the absolute value of **profit or loss after tax**" |

**Four of five use PAT.** The field name asserted `_of_revenue`, so writing Metropolis's `2` or
SAEL's `5` into it would label a PAT-based threshold as revenue-based — silently, and with a
plausible-looking number. That is exactly the information-destruction class the schema exists to
prevent, introduced while fixing an information-destruction bug.

The panel found it independently, four times, in nearly these words: *"The only percentage field is
`litigation_materiality_threshold_pct_of_revenue`. Recording 2 there would mislabel the base as
revenue; there is no field for the threshold basis (PAT)."*

**A second, quieter error:** creditor materiality is a *different policy* with a different basis —
SAEL p659: "creditors … to whom an amount exceeding **5% of the total trade payables**". v0.8.0 had a
revenue-denominated litigation field plus a bare `material_creditor_threshold_crore`, i.e. one
concept's basis imported onto another concept.

## 2. The rule adopted

Three separate times in this session a field was generalised from a single document and a later
document contradicted it:

| # | field | built from | contradicted by |
|---|---|---|---|
| 1 | `pre_ipo_placement_*` | SAEL (a ceiling) | TVS names three tranched allottees → v0.6 had to add a list |
| 2 | `…_pct_of_revenue` | IRCON (1% of revenue) | 4 of 5 documents use PAT → **wrong now** |
| 3 | CWIP + intangibles as two fields | split assumption | GMR prints **one combined** balance |

After #1 I wrote *"one document is not enough to generalise a field"* into `v0.7/FINDINGS-v07.md`, and
then committed #2 and #3 in the next version. The lesson was recorded and not applied, which is why
it is now a mechanical rule rather than a note:

> **No field may be encoded from fewer than three documents. No field name may assert a basis the
> documents do not share.**

Concretely, before encoding: grep the corpus across eras and sectors; record ≥3 page-and-quote
instances **including disagreeing ones**; model the variation explicitly (`basis` as a field, or a
list); and keep any varying part out of the field name.

## 3. What that rule kept out

Five candidates from gate 3 cleared 4-5/5 model convergence and are **not encoded**, because they
have **one** verified instance each:

| candidate | instance | why not encoded |
|---|---|---|
| `LitigationCase.affects` as multiple parties | GMR 2014 (a case jointly against issuer + director) | `parties: str` already carries the joint description |
| shareholder count split equity vs preference | Brainbees 2024 | one document; `shareholder_count` holds the total |
| pre-Issue **rights issue** that does not reduce the Fresh Issue | Tata Capital 2025 | one document — **and see §4** |
| loan-level secured-borrowing detail (lender, facility, security package) | none verified | the disclosures live in **tables**; page-text search found prose only. Needs a table-aware check before a field is proposed |
| RPTs eliminated on consolidation as a separate set | TVS 2023 | one document |

Recorded rather than encoded. A field built on one document is a guess with a citation attached.

## 4. A correction to v0.8's claim

`v0.8/FINDINGS-v08.md` states *"All 28 re-gate candidates are now adjudicated."* **That is wrong.**
Gate-2's register listed **theme G** — the Tata Capital pre-RHP rights issue — and it was **neither
encoded nor explicitly rejected**. Gate 3 resurfaced it at **5/5**. It is now recorded in §3 above as
below the 3-document bar. The v0.8 document is left unedited and this note supersedes the claim.

## 5. The three encodings

**H24 — `ConvertibleDebentureClass` + `CapitalStructure.convertible_debentures`.** Three verified:
Coffee Day 2015 p100 ("27,160,000 and 35,998,232 compulsorily convertible debentures of ₹100 each
("CCD") to KKR Mauritius PE Investments II Limited and Arduino Holdings Limited"); SAEL 2025 p1
("Terms of conversion of Preference Shares and Compulsorily Convertible Debentures"); Emaar 2010 p21
("loans (excluding compulsorily convertible debentures)"). **Kept separate from
`PreferenceShareClass`**: a CCD is a debenture that converts, with its own face value and holder —
folding them together would conflate two instruments (the W2 error class inside the very model
v0.7.0 added to avoid it).

**H25 — `SegmentRevenue` + `FinancialYear.revenue_by_segment`.** Three verified: Aster DM 2017 p456
(segment revenue); Brainbees 2024 p185 ("Our International Segment represented 8.65% of our Revenue
from Operations"); Metropolis 2018 p145 (revenue from operations by geographical segment, FY2018–
FY2016). A single `revenue_crore` cannot hold a split, and the split is the input to any mix-shift
analysis.

**H26 — `LockIn.period_days`.** Three verified: Aster DM 2017 p102 (anchor shares "locked in for a
period of 30 days"); Sahara 2009 p84 (30 days); Tata Capital 2025 p133 (50% at 90 days, remainder at
30). `period_months` cannot express a 30-day anchor lock-in — it would round to zero or one, and
neither is what the document says.

## 6. The two corrections

**H23 — `Financials.materiality_policies: list[MaterialityPolicy]`** replaces
`litigation_materiality_threshold_pct_of_revenue`, `litigation_materiality_threshold_crore` and
`material_creditor_threshold_crore`. `MaterialityPolicy{scope, basis, pct, amount_crore, lookback}`
— the basis is data. This is a **breaking change to a one-day-old field**, made because the field was
*wrong* rather than merely incomplete; the additive-only convention is not worth preserving a wrong
name.

**H18b — `capital_work_in_progress_and_intangibles_combined_crore`.** GMR 2014 p65 prints one
combined figure. The two split fields stay for filings that print them apart; a combined filing now
fills one field instead of forcing an invented allocation.

## 7. State

New models: 3 (`ConvertibleDebentureClass`, `SegmentRevenue`, `MaterialityPolicy`). Fields added: 8;
fields removed: 3. `$defs`: 48 → 51. Contract tests: 51 → 56 (suite 161 → 166).

Both removals and additions land in the same minor bump: per README rule 3 this invalidates v0.8
measurements, which is correct — v0.8's materiality field must not appear in any comparison.

**Two tests pin the boundary**: `test_materiality_basis_is_a_field_not_a_field_name` fails if the
basis moves back into a name, and `test_below_the_bar_candidates_stay_out` fails if any of the five
single-instance candidates quietly grows a field.

## 8. What is left, and the honest read

The gate has now surfaced candidates three times (5, 28, 18) and the schema has absorbed them in three
versions (0.6, 0.7/0.8, 0.9). **But the count is not falling**, and §2 explains why: my encoding step,
not the panel, was the weak link.

Applying the 3-document rule for the first time cut this batch from 18 candidates to **3 encodings, 2
corrections, 5 recorded non-encodings**. That ratio is the most useful number in this document. If the
next gate produces another double-digit candidate list while every field is 3-document backed, then
the finding is genuine schema breadth and the loop continues. If it produces one, the process fix
worked.

**v1.0.0 is not frozen.** Gold set remains 0/100, and this session has spent entirely on the schema and
its instrument.
