# Batch-2 findings — two more issuers, and five corrections to v0.1

Read: 2026-11-05. Method: `scripts/03_probe.py` for every structural number (reproducible),
plus direct reading of the cited pages. Nothing here is a paraphrase — the `quote`
column is literal text from the source.

## Document register

| # | Issuer | Type | Doc | Pages | Words | ~Tokens | SHA-256 | Source |
|---|---|---|---|---|---|---|---|---|
| D1 | JSW Cement Ltd | Manufacturing / capex | RHP, 1 Aug 2025 | 775 | 403,347 | 544k | `50844b88…34ca4a` | issuer site |
| D2 | Laxmi India Finance Ltd | **NBFC** | RHP, 21 Jul 2025 | 528 | 294,151 | 397k | `1686db7d…ec30b` | lead manager (IIFL/PL) |
| D3 | Studds Accessories Ltd | **100% OFS** | RHP, 25 Oct 2025 | 571 | 274,272 | 370k | `d0d88641…2e466` | issuer site |

All three reached via SEBI's public-issues index, then fetched first-hand per D4.

## Probe output (reproducible: `make probe DOC=...`)

| Metric | D1 JSW | D2 Laxmi | D3 Studds |
|---|---|---|---|
| placeholders `[●]` | 388 | 591 | 594 |
| placeholders `[•]` | 86 | 0 | 0 |
| **placeholder total** | **474** | **591** | **594** |
| ₹-million mentions | 642 | 389 | 303 |
| ₹-crore mentions | **0** | **0** | 1 |
| `(1,234.56)` negative-parentheticals | 871 | 514 | 558 |
| risk-chapter pages | 60 | 39 | 44 |
| risk-group headings | 3 | 2 | **0** |

### Known probe limitations (do not trust these blindly)

- Numbered-item detection catches **page numbers** in the text layer, inflating
  `max_ordinal` (Laxmi reported 389, Studds 355 — both wrong).
- Chapter detection matches **running headers** and table-of-contents references, not
  only chapter openers (Studds "OBJECTS OF THE OFFER @ p21" is a summary reference; the
  chapter is at p138).
- Both are why the probe reports raw counts and this note quotes page numbers directly.

---

## Corrections to v0.1

### C1 — The three-value `RiskCategory` enum is wrong. It was JSW-specific.

`v0.1` encodes `RiskCategory = {INTERNAL, EXTERNAL, OFFER_RELATED}` from reading D1.
That is **not** the standard. Evidence:

| Doc | Group headings found | Pages |
|---|---|---|
| D1 JSW | `INTERNAL RISKS` · `EXTERNAL RISKS` · `RISKS IN RELATION TO THE OFFER` | 46 · 94 · 100 |
| D2 Laxmi | *(no internal heading)* · `EXTERNAL RISK FACTORS` · `RISKS RELATING TO THE EQUITY SHARES AND THIS OFFER` | – · 71 · 74 |
| D3 Studds | **none** — flat numbered list under `SECTION II – RISK FACTORS` | 31 |

Three issuers, three different structures, and the heading names differ even where they
exist. A required enum would force the model to invent a grouping on D3 and mislabel it
on D2. **Replace the enum with a verbatim `group_heading: str | None`.** Capture what
the document says; do not impose a taxonomy. (This is the same error as `subcategory`,
one level up — I corrected that one and then reintroduced its cousin.)

### C2 — "56 placeholders" was wrong. It is ~474–594.

The earlier figure came from `grep -c '\[●\] Equity Shares'`, which counts **lines**,
not occurrences. Probe: 474 (D1), 591 (D2), 594 (D3). Placeholder density is roughly
one per page across all three documents.

### C3 — Rupee ceilings are not universal. D1 was the outlier.

D1 states fixed ceilings: *"aggregating up to ₹16,000.00 million"* (p155). D2 and D3
state **share counts** and leave the money blank:

> D2 p111: "The Offer comprises a Fresh Issue of up to **10,453,575 Equity Shares**,
> aggregating up to **₹ [●] million**"
>
> D3 p1: "Up to **7,786,120** Equity Shares ... aggregating up to **₹[●] million**"

So the "amounts known, counts unknown" pattern in D1 **reverses** in D2/D3. Neither
field can be assumed present. Both need placeholder support — which v0.1 has — but the
note in `ShareholdingLine.shares` claiming counts "ARE disclosed" is only true pre-issue.

### C4 — Two checks marked `ALWAYS` must be `CONDITIONAL`.

- `ISSUE_SIZE_FRESH_PLUS_OFS`: in D3 even *total offer size* is `₹[●] million`. Nothing
  to add. In D2 gross proceeds are `[●]`.
- `OFS_TOTAL_EQUALS_SUM_OF_SELLING_SHAREHOLDERS`: D3 has **11 selling shareholders**,
  every amount `₹[●] million`. Uncomputable.

`GCP_WITHIN_REGULATORY_CAP` is also affected: D2 and D3 contain **zero** occurrences of
"general corporate purposes", so the check is conditional on GCP existing at all.

Net: only `SHAREHOLDING_PCTS_SUM_TO_100`, `DEMAT_NOT_EXCEEDING_TOTAL` and the two CIN
checks survive as genuinely `ALWAYS` across all three.

### C5 — `UseOfProceedsItem`'s project-cost structure is capex-specific.

D1 needed `total_project_cost` / `already_deployed` / `amount_from_other_sources`. D2 is
a one-sentence NBFC objects statement with **no** project cost, **no** funding split and
**no** amounts:

> D2 p111: "Our Company proposes to utilize the Net Proceeds from the Fresh Issue
> towards **augmenting our capital base to meet future business requirements** of our
> Company towards onward lending."

D3 has **no use of proceeds at all**:

> D3 p21: "The objects of the Offer are to (i) achieve the benefits of listing ... and
> (ii) carry out the Offer for Sale ... **Our Company will not receive any proceeds from
> the Offer.**"

So `UseOfProceeds` needs an explicit *no-proceeds* state, and every sub-field must be
optional without being reported as a gap. "There is nothing to disclose" is not the same
as "the document didn't disclose it."

---

## New findings

### N1 — The blank-token inventory is bigger than modelled

Observed across three documents: `[●]`, `[•]`, `-`, `Nil`, `Not applicable`, `0.00`,
`₹[●] million`, `[●]%`. D3's WACA column carries `Nil` and `0.00` for different
shareholders. Regex on one codepoint will not work; this is an argument for D12 as much
as a schema problem.

### N2 — Issuer-commissioned industry data is universal, not a JSW quirk

> D3 p157: industry data derived from a CARE report "**exclusively commissioned and paid
> for by us** in connection with the Offer"

Same pattern as D1's CRISIL report (p45). `CaveatKind.SPONSORED_INDUSTRY_DATA` is
correct and should be expected on essentially every document.

### N3 — `is_quantified` for risk factors varies meaningfully by sector

D1's preamble disclaims quantification entirely (p45). D2's risk chapter instead carries
**quantitative tables** — borrowings by source, rate and share of total, FY2023–FY2025
(p39–p40). For an NBFC the risk *is* the loan book, so it is quantified. Keeping
`is_quantified` as a per-risk boolean is justified by this contrast.

### N4 — `SellingShareholder.shareholder_type` needs `promoter_group`

> D3 p1: "Chand Khurana | **Promoter Group Selling Shareholder** | Up to 2,100,000"

Distinct from `promoter` (the individuals) and `other`. 11 sellers in D3, 3 in D1.

---

## Claims ledger

| # | Claim | Type | Where | Quote / derivation |
|---|---|---|---|---|
| 1 | D1 risk chapter is 60 pages | DERIVED | probe + p45/p105 | chapter opens p45, `SECTION III` opens p105 |
| 2 | D1 risk groups are 3, at p46/94/100 | OBSERVED | p46, p94, p100 | `INTERNAL RISKS`, `EXTERNAL RISKS`, `RISKS IN RELATION TO THE OFFER` |
| 3 | D2 risk groups differ and are at p71/p74 | OBSERVED | p71, p74 | `EXTERNAL RISK FACTORS`, `RISKS RELATING TO THE EQUITY SHARES AND THIS OFFER` |
| 4 | D3 has no risk groups | OBSERVED | p31–p75 | probe `groups: []`; chapter is a flat numbered list |
| 5 | Placeholders ≈ one per page | DERIVED | probe | 474 / 775, 591 / 528, 594 / 571 |
| 6 | All three quote amounts in ₹ million | DERIVED | probe | crore mentions: 0 / 0 / 1 |
| 7 | D1 states a ₹16,000m ceiling | OBSERVED | p155 | "aggregating up to ₹ 16,000.00 million" |
| 8 | D2/D3 state counts, not amounts | OBSERVED | D2 p111, D3 p1 | "10,453,575 Equity Shares ... ₹ [●] million" |
| 9 | D3 is 100% OFS with no proceeds | OBSERVED | D3 p1, p21 | "Fresh Issue size: **Not applicable**"; "Our Company will not receive any proceeds" |
| 10 | D2 objects are capital augmentation, no amounts | OBSERVED | D2 p111 | "augmenting our capital base to meet future business requirements" |
| 11 | "general corporate purposes" absent in D2/D3 | DERIVED | probe | 0 occurrences in both |
| 12 | Industry data is issuer-commissioned in D3 | OBSERVED | D3 p157 | "exclusively commissioned and paid for by us" |
| 13 | D2 quantifies risks, D1 disclaims | OBSERVED | D2 p39–40, D1 p45 | borrowings tables vs "we are not in a position to quantify" |
| 14 | Taxonomies are issuer-specific | **JUDGEMENT** | — | my read of 3 documents; a 4th or 5th could still show a de-facto standard |

Rows 1–13 are checkable by opening the cited page. Row 14 is my opinion and is the one
you should push back on if you disagree.

## Required for v0.2

1. `RiskCategory` enum → `group_heading: str | None` (verbatim), C1.
2. `Computability.CONDITIONAL` on `ISSUE_SIZE_FRESH_PLUS_OFS`,
   `OFS_TOTAL_EQUALS_SUM_OF_SELLING_SHAREHOLDERS`, `GCP_WITHIN_REGULATORY_CAP`, C4.
3. `UseOfProceeds.proceeds_received: bool` + all sub-fields optional, and a new
   `GapReason.NOT_APPLICABLE_TO_OFFER` so a 100%-OFS document isn't recorded as gappy, C5.
4. `SellingShareholder.shareholder_type` gains `promoter_group`, N4.
5. `BlankToken` enum documenting the observed inventory, N1.
6. Fix the misleading note on `ShareholdingLine.shares` (pre-issue only), C3.
