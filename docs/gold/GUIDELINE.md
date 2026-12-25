# Reference-label guideline (teacher extraction + human spot-check)

Version 0.3 (2026-12-25). Applies to schema **v0.11.0** (`docs/schema/v0.11/drhp.py`).
v0.3 adds the shareholding zero-category rule to §6 (session 17).
**Amended by D33:** the reference standard is a frontier teacher's extraction, not human gold;
a human spot-check measures the teacher's error rate. The field-semantics rules below (§3–§9)
govern both the teacher prompt and the human who checks the teacher.

## 1. What you are producing

One **reference label** per document: a `DRHPExtraction` payload (the schema) in which every
filled field carries an `evidence` entry — a page, a span, and a **verbatim quote** from the
source PDF. It is produced by the teacher (`scripts/21_teacher_extract.py`), then spot-checked
by a human against the verify pack (`scripts/22_verify_report.py`). The label is wrapped in
`GoldLabel` (`src/indcorp/eval/gold.py`), which records the producer id, the timestamp, and the
schema version.

The rules that govern you, from `AGENTS.md`, are non-negotiable:

1. **Reference labels are teacher-produced, and that provenance is disclosed (D33).** Never
   present teacher output as human gold, and never re-derive the reference from the student's
   own output — that is the circularity this rule prevents.
2. **Provenance is mandatory.** Every extracted leaf gets an `evidence` entry with a verbatim
   `quote`. A span with no quote is worthless.
3. **Absent ≠ null.** A field the document does not disclose goes in `disclosure_gaps`, never
   as a plausible-looking invented value. Do not fill `0`, `""`, or a guessed number for
   something the filing does not state.

## 2. Workflow

Two passes, one label. **(a) Teacher pass:** `scripts/21_teacher_extract.py` fills the fixed
field list per section; its output is the reference, not gold. **(b) Human spot-check:** read
the verify pack (`scripts/22_verify_report.py`) and mark each row ✓/✗; this measures the
teacher's error rate (precision **and** recall). When a human *corrects* a row, the filling
rules below apply.

1. Open the parsed document (`data/parsed/<doc_id>/document.md` and the page-text in
   `document.json`). The PDF is the authority; the parse is a convenience, not a substitute.
2. Fill the schema section by section, following the same chapter order the document uses
   (General → Risk Factors → Offer Information → Financial Information → Capital Structure →
   Legal → Other).
3. For **every** field you set, add an `evidence` entry: `{"page": N, "quote": "…"}`. The quote
   must be verbatim from the page, ≤ 400 chars, and long enough to locate the figure.
4. When the document does **not** disclose a field, do not touch the field — record a
   `DisclosureGap` (`field_path`, `reason`, `note`) instead. The two most common reasons:
   `NOT_DISCLOSED` (the document is silent) and `NOT_APPLICABLE_TO_OFFER` (the offer type makes
   it meaningless, e.g. net proceeds in a pure OFS).
5. Run the save gate: `validate_gold_label(label)`. Fix `errors` (hard failures) and every
   `missing_evidence` pointer before marking the document done.

## 3. The four parallel channels — when to use which

The schema has four root-level channels that are **not** part of the analyst-facing payload.
Use them deliberately:

| channel | for |
|---|---|
| `evidence` | the provenance of every extracted leaf (mandatory) |
| `placeholders` | values the document prints as `[●]` / `[·]` (see §4) |
| `disclosure_gaps` | fields the document does **not** disclose, or discloses as NIL (rule 10) |
| `caveats` | a qualification *on a specific value*, e.g. "ceiling, not an amount" or "in Rs million" |

A mistake to avoid: putting a *disclosure the document makes* into `caveats` as free text
because there is no field. If the disclosure is real and recurring, it is a schema gap — flag
it in `notes`, do not bury it in prose. If it is a one-off qualitative statement with no
recurring structure, a `Caveat` tied to the relevant value is acceptable.

## 4. Money, units, and placeholders

`Money` is the workhorse. Its contract:

- `value_crore` is the **INR-crore canonical** figure, as `Decimal`. Never a float.
- `currency` + `source_unit` + `source_value` preserve exactly how the figure was printed.
  If the document prints "AED 5.97 million", then `currency="AED"`,
  `source_unit=SourceUnit.MILLION`, `source_value="5.97"`, and `value_crore` stays `None`
  (the schema forbids inventing an INR conversion).
- If the document prints **both** a foreign amount and an INR equivalent with an exchange
  rate, record the INR amount and put the rate + date in the evidence quote; the schema does
  not yet carry a rate field (recorded, not encoded).

**Placeholders.** A DRHP is pre-pricing, so many figures are `[●]` / `[·]`. The rule:

- If a field's value is `[●]`, leave that field at its default **and** add a `Placeholder`
  recording the path. Never type a `●` into `value_crore`, never invent a number.
- `net_proceeds_crore` is `[●]` on effectively every DRHP; it resolves only from the
  Prospectus. Record the placeholder once and move on.

## 5. Offer type (fresh / OFS / mixed) — the fields that trip people

- `Offer.offer_type` is the *book-building method*, not fresh-vs-OFS. It is almost always
  `book_built_100`; check the cover page.
- Fresh vs OFS is recorded by `UseOfProceeds.proceeds_received`:
  - `true` → the Company receives proceeds (fresh issue or mixed).
  - `false` → pure OFS; the Company receives nothing, `use_of_proceeds.items` is empty, and
    the money fields are `None`.
- In a **mixed** offer, `Offer.total_issue_crore` = fresh + OFS, and the two parts are
  `fresh_issue_crore` and `offer_for_sale_crore` separately. Fill all three.
- `Offer.expense_allocation` (v0.10): who bears the Offer expenses. Fill `bearer`, `basis`,
  `carve_outs` (e.g. listing fees → Company), `reimbursement` — from the "Offer expenses"
  paragraph, verbatim. Present in every OFS-bearing offer.
- Selling shareholders: `SellingShareholder` records each seller's name, type, shares offered,
  amount, and WACA (weighted average cost of acquisition) when printed.

## 6. Capital structure — issued vs authorised

Two distinct histories, do not conflate them:

- `CapitalStructure.authorised_capital_history` — changes to the **authorised** capital.
- `CapitalStructure.issued_capital_history` (v0.11) — events in the **issued/paid-up** capital:
  allotments, buy-backs, bonus issues, sub-divisions. Fill `event_type`, `event_date`,
  `shares`, `face_value_rupees`, `issue_price_rupees`, `allottees`, `ratio` (e.g. "1:25"),
  `shares_after`.
- `shareholding[]` is the **non-zero distribution** — the categories that actually hold shares.
  The SEBI summary table always lists three categories — (A) Promoter and Promoter Group,
  (B) Public, (C) Non-Promoter-Non-Public — and prints the zero categories as `-` (or `0`).
  Those are **disclosed-but-empty**: omit them (neither a `ShareholdingLine` row nor a
  `DisclosureGap`). "Not disclosed" is false for a category the table lists; only enter the
  categories with a holding > 0.

## 7. Financials

- `Financials` is a **list** — one block per consolidation basis (standalone, consolidated).
  A normal issuer has one; an issuer restating on both has two. Do not merge them.
- `FinancialYear` holds one year per element; `fiscal_year` ("FY2025"), `statement_kind`,
  `revenue_crore`, `ebitda_crore`, `pat_crore`, `net_worth_crore`, borrowings (total +
  secured/unsecured), `auditor` (only when it differs across years).
- Auditor opinions: an **adverse ICFR opinion** is not a qualification of the financial
  statements. Record the FS opinion in `auditor_qualifications` only if it is actually
  qualified; an adverse internal-controls opinion goes in `auditor_other_matters` with a note.
- `materiality_policies` (v0.9): the Board's materiality threshold with its `basis` (revenue /
  PAT / trade payables). The basis is data — record it as the document states it.

## 8. Litigation

- `LitigationCase` is per-case: `case_number`, `forum`, `parties`, `case_type`, amounts
  (`amount_crore` headline, or `amount_demanded` / `amount_reduced` /
  `amount_paid_under_protest` when the filing prints several), `affects`, `is_material`.
- `is_material` is **not your opinion**. Set it from the document's own materiality policy
  (compare the amount against `materiality_policies`). If the document gives no policy, leave
  it `False` and note it.

## 9. The save gate

`src/indcorp/eval/gold.py`:

- `validate_gold_label(label) -> (ok, errors, missing_evidence)`.
- `ok=False` is a hard failure: schema-invalid (extra fields, wrong types) or
  schema-version drift. Never merge such a label.
- `missing_evidence` lists every leaf you filled but did not evidence. It is advisory in the
  validator but mandatory in practice — clear it before "done".

## 10. Error rate and time

- The pilot is **5 documents**. Time the *human spot-check*: record wall-clock hours per
  document (this is the hrs/doc baseline the Option-C claim rests on). **Amended v0.3
  (2026-12-25):** when a vendor is paid **flat per report** (O25: ₹3,000/report), the hours are
  already monetised and a self-reported figure is incentive-contaminated (read as payment →
  inflated), so do **not** collect hrs/doc. The scale-up decision uses measured accuracy + known
  cost + staged delivery instead.
- The teacher's **error rate** is measured on the spot-check sample: precision = flagged /
  extracted rows, recall = fields the document discloses but the teacher omitted. Report both
  with every agreement metric (D33).
- No 20-document human double-annotation: that was the old gold-set plan, abandoned by D33.
  The only agreement that matters is human-vs-teacher on the spot-check sample.
- If the human spot-check shows the teacher error is material, reconsider the reference
  strategy (kill criterion K2, re-read under D33).

## 11. Worked examples — one per trap class

Every row below is from `le-travenues-technology-limited_2024-02-15_drhp_v1` and was checked
against the source this session. Copy the *shape* of the answer, not the value.

| field | document prints | correct entry | trap |
|---|---|---|---|
| `offer.offer_type` | p1 "100% Book Building Offer" | `book_built_100` | This is the **book-building method**, NOT the fresh-vs-OFS composition. The demo teacher answered "Fresh Issue + OFS" — wrong field meaning. |
| `use_of_proceeds.proceeds_received` | p135 "comprises a Fresh Issue … and an Offer for Sale" | `true` (boolean) | A **boolean**: the Company receives proceeds because there is a fresh issue. `false` only for a pure OFS. Never paste a sentence. |
| `offer.total_issue_crore` | p3 "AGGREGATING TO ₹ [●] MILLION" | leave default, record a `Placeholder` | `[●]` is not a number. Never type `0` or a guess; record the placeholder pointer. |
| `capital_structure.authorised_crore` | p88 "501,600,000 Equity Shares of face value of ₹ 1 each \| 501,600,000" | `Money(source_value=501600000, source_unit=whole, value_crore=50.16)` | The printed 501,600,000 is the **aggregate at face value, in rupees** — canonicalise to crore (÷ 10,000,000), keep the printed value in `source_*`. |
| `capital_structure.shareholder_count` | p118 "2,716 holders" | `2716` | Strip the thousands comma; integer, not text. |
| `use_of_proceeds.items[0].amount_from_proceeds` | p137 "up to ₹ 450.00 million … of our Net Proceeds" | `Money(source_value=450.0, source_unit=million, value_crore=45.0)` | The item amount is **from proceeds**, not the project cost. Keep `total_project_cost` separate. |
| `financials[].years[].net_worth_crore` | le-travenues summary pp 77–79 are **blank** | leave `financials` empty and record a `DisclosureGap` for `NOT_DISCLOSED` | This document genuinely does not disclose a summary financial table (verified: no text, no images on pp 77–79). A gap is correct; an invented number is not. |

**Two rules the table encodes**

1. **Absent from the reference is not absent from the document.** The teacher omitted
   `net_worth_crore` on all five pilot docs even when a balance sheet was present. A human
   must check the document, not the teacher, for what exists.
2. **A real quote can still back a wrong value.** `offer_type` had a real quote and a wrong
   value. The check is "does this quote support a value that means what the *field* means",
   not "is this quote in the document".

