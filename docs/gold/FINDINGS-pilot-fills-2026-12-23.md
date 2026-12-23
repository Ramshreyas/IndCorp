# FINDINGS — first 2 O25 pilot fills (waaree, le-travenues)

Date: 2026-12-23. Scope: the first two `.fill.json` files returned by the O25 vendor
(`shivakumar-ca`), downloaded from the shared Drive `fills-shivakumar-ca/` folder:
`shivakumar-ca__waaree-energies-limited_2024-01-02_drhp_v1.fill.json` and
`shivakumar-ca__le-travenues-technology-limited_2024-02-15_drhp_v1.fill.json`.
This is an agent check of the submitted artefacts, not a binding human spot-check.

## 1. Both fills are the right artefact and pass the save gate — after tooling fixes

**OBSERVED.** Both files name the right `doc_id`, `annotator: shivakumar-ca`, schema `0.11.0`,
and cover the 78-row pilot form. After the fixes in §4,
`python scripts/24_submit_gold.py --dry-run --fill <both>` reports both valid:

- le-travenues: 41 rows, 37 gaps, 10 placeholders → 78/78 pilot rows accounted.
- waaree: 42 rows, 36 gaps, 9 placeholders → 78/78 pilot rows accounted.

Every filled row carries a page + quote. **OBSERVED:** 35/35 (le-travenues) and 37/37
(waaree) quotes are present in the parsed page text/tables after whitespace normalisation,
except:
- `capital_structure.shareholding[2].holder_category` (waaree): quote `"Non PromoterNon Public"`
  vs source `"(C) Non Promoter- Non Public"` (p105 printed / page_no 109) — missing hyphen/space.
- `financials[0].years[3].net_worth_crore` (waaree): quote pasted twice back-to-back.
- `offer.expense_allocation.basis` (le-travenues): 401 chars; schema limit is 400, so the
  gate truncates to 400 (UI now enforces `maxlength=400`).

**DERIVED.** The dossier interface held up: a CA produced complete, evidenced fills in the
blind form. The extraction is broadly right, with the teacher-vs-human differences listed in §3.

## 2. Findings to fix in the instrument before the +25

1. **Page number convention.** **OBSERVED.** Every internal page number in the fills is the
   printed folio (footer), not the PDF page index shown in the dossier (`p.N`). The two agree
   on the cover (page 1) but differ by a constant: le-travenues printed = page_no − 5 (528/528
   pages with a numeric footer), waaree printed = page_no − 4 (572/572). The teacher reference
   uses page_no. **JUDGEMENT:** fix the dossier to display/accept the PDF page index (`p.N`,
   matching the `source.pdf#page=N` link), or normalise printed → page_no at import. The 2
   fills need that mapping before the gold labels are comparable to the teacher on `page`.
2. **`value_crore` left blank.** **OBSERVED.** 33 of 36 non-empty money values carry
   `source_value` + `source_unit` + `source_repr` but no `value_crore` (le-travenues 18/18,
   waaree 15/18). The schema allows `None`, but the field is named `*_crore` and canonical INR
   crore is the product contract. **DERIVED:** either auto-derive `value_crore` deterministically
   from `source_value` × `source_unit` (INR only) in the dossier/importer, or make the UI
   require it. Do not invent a rate.
3. **`[●]` vs gap double-marking — caused by a dossier tally bug, not the annotator.**
   **OBSERVED (annotator feedback 2026-12-23):** Nikitha recorded the `[●]` fields in the
   placeholders box first. The dossier's top tally only counts per-row filled/gap state and
   ignored placeholder lines, so it showed `untouched 4`; she then ticked the gap box to make
   the counter clear. **OBSERVED (fills):** in le-travenues,
   `offer.total_issue_shares`, `offer.price_band_low_rupees` and `offer.price_band_high_rupees`
   are both gap-marked and placeholder-listed; `offer.offer_for_sale_shares` has a real value
   `66677674` *and* a placeholder entry (stray). In waaree, `offer.total_issue_shares`,
   `offer.fresh_issue_shares`, `offer.price_band_low_rupees` and
   `offer.price_band_high_rupees` are both gap-marked and placeholder-listed. **FIXED
   2026-12-23:** the dossier tally now counts placeholder-box pointers as accounted (`p`
   counter) so those rows no longer show as untouched. **JUDGEMENT:** tell the CA that
   leaving those rows untouched while listing placeholders is fine; no need to also tick gap.
   The placeholder textarea also needs one pointer per line (the CA pasted wrapped lines,
   producing 31/26 raw entries → 10/9 real placeholders after continuation-line merging).
4. **No time-per-doc note.** **OBSERVED.** Neither fill nor the upload zip contains a
   hrs/doc note, which the SHARE-NOTE asked for. **DERIVED:** ask Shivakumar CA (or Nikitha)
   for rough minutes per document before computing hrs/doc.

## 3. Teacher-vs-human differences worth noting

- **le-travenues `financials`:** teacher emitted 0 rows because the Summary of Financial
  Information pages are blank; the human extracted 4 periods from the **Annexure I/II
  Restated Consolidated Summary Statements** (printed pp292–293, page_no 297–298), skipping
  the Dec-2022 nine-month column. **OBSERVED:** values match the annexure tables
  (`4,910.21 | 5,012.50 | 3,795.80 | 1,355.66`; `657.12 | 233.96 | (210.94) | 75.33`;
  `4,371.27 | 3,737.64 | 3,426.86 | 299.38` million), except one typo: revenue FY2021 entered
  `1,355.6` vs source `1,355.66`. **Correction agreed 2026-12-23:** Nikitha confirmed the typo
  by WhatsApp; she does not need to re-export, we will correct `1,355.6 → 1,355.66` on our end
  when importing and record the correction in the label notes (keep the original fill intact).
  **JUDGEMENT:** human recall is better than teacher here; record the difference, do not call
  it teacher error against a blank summary.
- **le-travenues authorised capital:** human entered ₹501,700,000 (total authorised incl.
  10,000 preference shares) from printed p258; teacher entered ₹501,600,000 (equity only) from
  the Capital Structure table. **OBSERVED:** p258 says authorised capital was "increased ... to
  ₹501,700,000 divided into 501,600,000 Equity Shares ... and 10,000 preference shares";
  the table lists equity 501,600,000 + preference 100,000. **JUDGEMENT:** definition ambiguity
  (equity-only vs aggregate authorised capital) to lock in the guideline; human value is
  defensible.
- **le-travenues shareholding:** human added `Public` 100% with 2,716 shareholders; teacher
  had none. **OBSERVED** the source table (printed p112 / page_no 117) has a Public row with
  2,716 shareholders and 100%. Human recall again.
- **waaree shareholding[2]:** human added a `Non PromoterNon Public` row whose
  `pre_issue_pct` is gap-marked; source shows `-` in those cells (zero holding). **JUDGEMENT:**
  omit zero categories or record placeholders, not an extra row with a gap.

## 4. Tooling fixes made to get here

- `scripts/23_gold_entry.py` `_parse_value`: normalise printed numbers (thousands separators,
  accounting `(210.94)` negatives, currency prefixes, unicode minus) instead of handing them
  raw to `Decimal`/`int`. Before this, both fills died with `decimal.ConversionSyntax`.
- Dossier JS `moneyVal`: ignore the default `currency=INR` when no amount field is set, so
  untouched money rows are no longer counted as "filled" (was making the form claim completeness).
- `reconstruct_gold_label`: treat empty money rows as absent; merge wrapped placeholder lines;
  accept dotted paths; ignore non-schema placeholder words (e.g. `each`).
- `src/indcorp/eval/gold.py` `missing_evidence`: compare a filled optional sub-model against a
  fresh default instance, not `None`, so defaulted leaves inside a partially filled model are
  not flagged missing-evidence.
- Dossier JS/html: enforce `maxlength=400` on quotes; placeholder textarea validates against
  known row pointers and folds continuation lines into the preceding quote.
- Tests: 85 pass in `tests/test_gold.py tests/test_gold_entry.py tests/test_schema.py`.
  (`tests/test_parse.py` / `test_probe.py` need PyMuPDF, absent from the laptop `.venv`.)
