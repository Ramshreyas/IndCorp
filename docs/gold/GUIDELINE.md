# Gold-set annotation guideline

Version 0.1 (2026-11-30). Applies to schema **v0.11.0** (`docs/schema/v0.11/drhp.py`).

## 1. What you are producing

One **gold label** per document: a `DRHPExtraction` payload (the schema) in which every field
you fill carries an `evidence` entry — a page, a span, and a **verbatim quote** from the source
PDF. The label is wrapped in `GoldLabel` (`src/indcorp/eval/gold.py`), which records the
annotator id, the timestamp, and the schema version.

The rules that govern you, from `AGENTS.md`, are non-negotiable:

1. **Gold labels are human-produced.** You never copy a teacher model's output into the gold
   set. The gold set is the thing models are graded against; it must be independent of them.
2. **Provenance is mandatory.** Every extracted leaf gets an `evidence` entry with a verbatim
   `quote`. A span with no quote is worthless.
3. **Absent ≠ null.** A field the document does not disclose goes in `disclosure_gaps`, never
   as a plausible-looking invented value. Do not fill `0`, `""`, or a guessed number for
   something the filing does not state.

## 2. Workflow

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

## 10. IAA and time

- The pilot is **5 documents**. Time yourself: record wall-clock hours per document, split
  into reading, filling, and evidence-checking.
- IAA: a **20-document overlap** subset is double-annotated by a second human. Disagreement is
  adjudicated; the measure is field-level agreement (exact match on amounts, span IoU on
  evidence). This validates both the guideline and the gold set before the full 100.
- If the pilot shows >~2× the roadmap's estimate, stop and reconsider scope (kill criterion K2).
