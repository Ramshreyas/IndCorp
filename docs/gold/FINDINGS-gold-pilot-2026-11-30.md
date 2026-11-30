# Gold set — pilot scaffolding (2026-11-30)

The gold set has been **0/100** all session. This starts it with the O4 five-document pilot:
guideline first (D20), the save-gate contract, and a pinned selection. No labels have been
produced — gold is human-produced (AGENTS.md 2); this is the machinery the human annotates into.

## 1. The split landscape (OBSERVED)

Manifest: 2,016 records, 1,947 in corpus. Temporal split (D15):

| split | docs |
|---|---|
| train (≤ 2023-12-31) | 1,506 |
| dev (2024 H1) | 61 |
| test (2024-07-01 → 2025-12-31) | 380 |

Two facts that shape the gold set:

1. **Dev has only 61 docs, 47 of them DRHPs** (the rest are addenda). So a 100-doc gold set drawn
   from dev + test is **mostly test** — which is fine, but it means the *dev* gold labels are a
   scarce resource and the *test* labels must stay frozen (rule 3: test is evaluated once).
2. **The 2024-H1 (dev) window is ~all mixed offers.** Of the 47 dev DRHPs, 46 detect both a fresh
   issue and an offer for sale; one (diffusion-engineers 2024-01-01) is fresh-issue only. There is
   **no pure-OFS document in dev**. Any claim that the gold set covers OFS-heavy offers must come
   from the test split.

## 2. The pilot: 5 dev-split DRHPs, pinned

Selected once for sector diversity (offer-type diversity is unavailable in dev — §1). All are
dev-split, DRHP, parsed + sectioned, and off the D28 gate list.

| doc | sector | pp |
|---|---|---|
| bajaj-housing-finance-limited_2024-06-14 | housing finance (financial services) | 474 |
| belstar-microfinance-limited_2024-05-06 | NBFC-MFI (financial services) | 574 |
| waaree-energies-limited_2024-01-02 | solar manufacturing (industrial, capex) | 577 |
| bazaar-style-retail-limited_2024-03-18 | value retail (consumer) | 511 |
| le-travenues-technology-limited_2024-02-15 | travel technology (OFS-heavy) | 533 |

`scripts/20_select_gold.py --write` re-verifies the pinned list against the manifest and emits
`data/gold/pilot.json`. Selection is pinned, not generated, so the pilot cannot drift.

## 3. What was built

- **`src/indcorp/eval/gold.py`** — the gold-label contract and save gate (D20):
  - `GoldLabel` = `doc_id`, `annotator`, `annotated_at`, `schema_version`, `extraction`
    (the full `DRHPExtraction`), `notes`.
  - `validate_gold_label` → `(ok, errors, missing_evidence)`. `ok` hard-fails on schema
    invalidity (extra fields / wrong types) or version drift.
  - `missing_evidence` reports every leaf the annotator filled but did not evidence, by
    diffing against an all-defaults reference (so defaults and empty fields are never flagged).
  - `evidence_quote_check` flags evidence entries with an empty `quote` (rule 9).
- **`docs/gold/GUIDELINE.md`** — the annotation guideline (D20: "written first"): the four
  channels, Money/units/placeholders, offer-type fields, issued-vs-authorised capital, the save
  gate, IAA and time measurement.
- **`tests/test_gold.py`** — 7 contract tests.

## 4. Recorded, not yet decided

- **Full 100-doc composition.** How many dev vs test? Dev is capped at 47 DRHPs; a defensible
  default is "all 47 dev DRHPs + 53 test DRHPs", but test selection and the OFS-coverage question
  are open.
- **Schema stability.** Gold labels pin `schema_version = 0.11.0`, but the schema is not yet
  1.0.0. The 5-doc pilot is cheap to re-do if the schema moves; the full 100 should start only
  once the schema is close to frozen, or the migration cost is accepted and budgeted.
- **Argilla wiring (D20).** Argilla is not yet a dependency. The contract is the save gate; the
  Argilla dataset definition (fields + the JSON question) is the next mechanical step.
- **hrs/doc baseline.** The pilot's whole point — measure before committing to 100.
