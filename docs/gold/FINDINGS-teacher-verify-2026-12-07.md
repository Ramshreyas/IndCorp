# FINDINGS — teacher-pack verification, 5-doc pilot (agent pass)

Date: 2026-12-07. Scope: the four-section teacher extraction on the 5 pinned pilot docs
(`scripts/20_select_gold.py`), teacher **`anthropic/claude-fable-5.2`**. This is the
**agent's** verification pass over the 173 extracted rows — the *preliminary* error rate the
Option-C claim (D33) rests on. It is **not** the binding human spot-check; that remains open
and is the step that turns "preliminary" into the disclosed number.

## 1. What exists and where

The extraction was run on 2026-12-01 (unlogged session) and the verify packs are in
`data/gold/*.form.html`. Row counts per doc:

| doc | offer | objects | capital | financials | total |
|---|---|---|---|---|---|
| bajaj-housing-finance | 8 | 8 | 7 | 9 | 32 |
| belstar-microfinance | 8 | 12 | 6 | 13 | 39 |
| waaree-energies | 8 | 11 | 8 | 13 | 40 |
| bazaar-style-retail | 8 | 10 | 4 | 17 | 39 |
| le-travenues-technology | 8 | 11 | 4 | **0** | 23 |

Total **173 rows**. Source JSONL: `runs/20261201T11*Z-teacher/<doc_id>/extractions.jsonl`.

## 2. Method

For every row I checked two things against the parsed source (`data/parsed/<doc>/document.json`
page text + `tables`, which is what the teacher was shown, plus the source PDF via PyMuPDF where
the parse looked thin):

1. **Verbatim quote** — is the teacher's `quote` present in the page text or a table on the
   claimed page?
2. **Value vs source** — does `value` match what the source states, and does it carry the
   right type/semantics (per `FIELD_HINTS` in `scripts/21_teacher_extract.py`)?

## 3. Result — precision: 0 hard errors in 173 rows

**OBSERVED.** All 173 quotes are verbatim in the source (0 paraphrases). No extracted value is
wrong against the source. The two systematic teacher failures seen in the 17-extraction demo on
`le-travenues` did **not** recur on the typed field list:

- `offer.offer_type` = `book_built_100` in **5/5** docs (the demo returned the fresh/OFS
  *composition*; the typed enum hint fixed it).
- `use_of_proceeds.proceeds_received` = `True` in **5/5** docs (the demo returned a sentence;
  it is now a boolean). All 5 are mixed offers, so `true` is the correct value.

**DERIVED.** Teacher precision on this narrow, well-specified field list is effectively 100%.

### 3.1 Minor nits (not counted as errors)

- `proceeds_received` = `"True"` (capital T) ×5 — the hint says lowercase `true`/`false`.
- belstar `financials[0].consolidation_basis` = `"unknown"` — enum-valid and honest (the
  summary does not label its basis), but low-information. **JUDGEMENT:** an NBFC-MFI with no
  consolidated group is standalone in substance; the teacher declined to assert it.
- Share counts without separators (`66677674`, `3200000`, `16880968`) — the hint asks for the
  bare number, so this is compliant.
- waaree `total_issue_crore` = `"₹[●] million"` vs `offer_for_sale_crore` = `"₹ [●] million"`
  — inconsistent whitespace only.

## 4. Result — recall: systematic gaps, not random noise

This is the important half. The teacher's *precision* is excellent; its *coverage* is not.

1. **`financials[].years[].net_worth_crore` — omitted in 0/5 docs** even though the financial
   summary of every doc with a non-blank summary carries a balance sheet (net worth = share
   capital + reserves). **OBSERVED:** bajaj p76 balance sheet ("ASSETS / … Reserves …");
   belstar p80 ("Share capital 488.44 … Reserves and surplus 12,748.43"); waaree p86;
   bazaar p69. The field was in `FIELD_SPECS` and was simply never emitted.
2. **`capital_structure.shareholding[]` — incomplete or absent in 3/5 docs.** bajaj (2
   categories) and waaree (2 categories) are complete and correct (bajaj "Promoters … 100.00";
   waaree "Promoter and Promoter Group 72.32 / Public 27.68"). belstar emitted only Promoters
   ("73.3", = 73.30% per p20 "Total (A) 40,197,753 … 73.30%") and dropped the non-promoter
   holders. bazaar and le-travenues have **no** shareholding rows at all.
3. **`financials[].consolidation_basis` — omitted for bajaj** (emitted for the other four).

**JUDGEMENT.** These are the concrete reason the teacher is a *reference with a measured error
bound*, not a complete extractor. The Option-C claim must report recall alongside precision.

## 5. A near-false-positive worth recording

bazaar's financials looked like a teacher error: one `financials[0]` (consolidated) with a
single period and `financials[1]` (standalone) with four. **OBSERVED** it is correct — the
balance-sheet column headers read "As at **December 31, 2023 (Consolidated)**" then "As at
December 31, 2022 (**Standalone**)" … "March 31, 2021 (Standalone)" (bazaar p69 table). The
issuer changed its year-end to December; only the latest period is presented consolidated.
Values all match (revenue 7,493.62 / 6,280.57 / 7,879.03 / 5,511.18 / 4,267.62; PAT 283.76 /
204.16 / 51.02 / (80.07) / (182.71)). **Lesson:** check the column headers, not just the
cells — a quote-vs-value check would have flagged a correct extraction.

## 6. le-travenues `financials` = 0 rows is *correct*

**OBSERVED** the source PDF (via PyMuPDF) has **no text and no images on pp 77–79** — the
"Summary of Financial Information" pages are blank except page numbers (p76 says "…read in
conjunction with Financial Statements … on pages 288 and 383 … [remainder of this page has been
intentionally left blank]"). The parsed tables on pp 77–79 are empty. The teacher correctly
returned 0 extractions rather than hallucinating a financial summary. **DERIVED:** this is a
document quirk (the issuer left the summary blank in the DRHP), not a teacher or parse failure.
Recorded so a future reader does not chase it.

## 7. Error rate for the Option-C claim (preliminary)

- **Precision:** 0 / 173 wrong (0%), with ~6 minor format nits (~3%).
- **Recall:** not clean — `net_worth_crore` 0/5, `shareholding[]` partial/absent in 3/5,
  `consolidation_basis` 4/5.
- Teacher: `claude-fable-5.2`, temperature 0, typed field list, 4 sections.

The number the release will disclose is the **human** spot-check's, not this pass. This pass
says: expect precision near-ceiling and expect recall to be the weak side, and check the
omission classes named in §4 specifically.

## 8. Open

- Human spot-check over the packs (`data/gold/*.form.html`) to fix the disclosed error rate and
  the hrs/doc baseline.
- Decide whether the recall gaps in §4 are teacher error to report, or field-list gaps to patch
  in `21_teacher_extract.py` before the real reference pass.
