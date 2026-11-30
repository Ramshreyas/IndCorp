# Schema versioning

The extraction contract is versioned and **never mutated in place** once anything has
been measured against it (AGENTS.md rule 4). Any metric recorded anywhere must name the
schema version it was produced under.

| Version | File | Status |
|---|---|---|
| `0.0.0` | `v0/drhp.py` | **Draft, superseded.** Written before any real document was read. Its internal `SCHEMA_VERSION` string said `0.1.0` as a placeholder — ignore it; the directory is the truth. Kept unmodified as the record of what we assumed. |
| `0.1.0` | `v0.1/drhp.py` | **Superseded by `0.2.0`.** Reviewed page-by-page against JSW Cement RHP (774pp). See `v0/FINDINGS-jsw-cement.md`. Its 3-value `RiskCategory` was later found to be issuer-specific (C1). |
| `0.2.0` | `v0.2/drhp.py` | **Superseded by `0.3.0`.** Six mechanical corrections from a two-issuer batch review (NBFC + 100% OFS): see `v0.1/FINDINGS-batch2.md` and `v0.2/FINDINGS-v02.md`. |
| `0.3.0` | `v0.3/drhp.py` | **Superseded by `0.4.0`.** Adds share-count fields to `Offer` (C3's counts-vs-amounts asymmetry): see `v0.3/FINDINGS-v03.md`. Still not v1 — the field set has not met the convergence criterion. |
| `0.4.0` | `v0.4/drhp.py` | **Superseded by `0.5.0`.** Absorbs the ten gaps found by the D31 calibration run's intact-v0.3.0 control, all verified against the corpus before encoding: see `v0.4/FINDINGS-v04.md`. |
| `0.5.0` | `v0.5/drhp.py` | **Superseded by `0.6.0`.** Six gaps found by the calibration panel's *control* arm on intact v0.4.0, each then verified by reading the document: sanction-vs-drawn debt, capex by head, monitoring agency/grading/trustees, pre-IPO placement, per-period auditors, Other Matters vs qualifications. See `v0.5/FINDINGS-v05.md`. Still not v1. |
| `0.6.0` | `v0.6/drhp.py` | **Superseded by `0.7.0`.** Five changes forced by the D28 gate and verified by reading: Green Shoe Option, `already_deployed` breakdown+funding, per-allottee pre-IPO placement, stated percentage ceilings, promoter cost of acquisition. One gate candidate rejected as caveat-sufficient and recorded. See `v0.6/FINDINGS-v06.md`. |
| `0.7.0` | `v0.7/drhp.py` | **Superseded by `0.8.0`.** One coherent pass on the pre-issue capital account, forced by the D28 re-gate: preference share classes, lock-in terms, authorised-capital history, share premium, shareholder count, ESOP pool, pledges as data, offer allocation. Themes G–L still unverified. See `v0.7/FINDINGS-v07.md`. |
| `0.8.0` | `v0.8/drhp.py` | **Superseded by `0.9.0` — it shipped a wrong field.** Re-gate themes G–L: CWIP/intangibles/depreciation, `SourceUnit.BILLION`, three litigation amounts, share-count qualifiers, materiality and creditor thresholds. Four candidates rejected and pinned by test. See `v0.8/FINDINGS-v08.md`. |
| `0.9.0` | `v0.9/drhp.py` | **Superseded by `0.10.0`.** Corrects v0.8.0's materiality field (`basis` is now data, not part of a name) and the CWIP split; adds convertible debentures, segment revenue, lock-in days. First version built under the **3-document rule**. Five candidates recorded as below the bar. See `v0.9/FINDINGS-v09.md`. |
| `0.10.0` | `v0.10/drhp.py` | **Superseded by `0.11.0`.** Encodes the offer-expenses allocation rule (`Offer.expense_allocation`), reversing a gate-1 rejection on new grounds (8 documents, 2009–2025). See `docs/p3/FINDINGS-offer-expenses-adjudication-2026-11-30.md`. |
| `0.11.0` | `v0.11/drhp.py` | **Current draft.** Encodes the issued/paid-up share capital history (`CapitalStructure.issued_capital_history`, 4 docs) and the debt-repayment loan detail (`UseOfProceedsItem.debt_repayment_loans`, 3 docs) from the gate-4 unanimous tier. See `docs/p3/FINDINGS-gate4-unanimous-2026-11-30.md`. |

## Rules

1. **Version = `SCHEMA_VERSION` constant in the file.** Directory name matches it.
2. **Patch** (`0.1.0` → `0.1.1`): additive, optional-only, no change to existing field
   semantics. Old labels remain valid.
3. **Minor** (`0.1.x` → `0.2.0`): a field is added, removed, or its semantics change.
   **Invalidates comparisons** — re-run every baseline.
4. **Major** (`0.x` → `1.0`): a change that breaks the constrained-decoding grammar or
   the JSON Pointer layout of `evidence`.
5. **`1.0.0` is frozen at first public release** of `munim-bench`. After that, new
   versions are additive only, and the benchmark pins its version explicitly.

## Evidence pointers are part of the contract

`evidence` is keyed by JSON Pointer into the payload. Renaming a field **silently
renames every pointer that cited it**, so old `evidence` records stop validating. Treat
a field rename as at least a minor bump and migrate pointer keys with it.
