# Findings — P2 table-fidelity audit (2026-11-26)

**Scope:** P2 exit gate — *"table recovery accuracy measured, not assumed"* (roadmap §5,
R2). The batch parse finished (1,947 docs, 740,472 pages, 0 errors) but the raw
`610,923 tables` count says nothing about whether the target tables (restated financials,
use of proceeds, shareholding) are correct. This is the Stage-A probe: find real target
tables, render the page, and compare the parsed grid to the PDF.

**Headline:** one **systematic, fixable extractor bug** was found and fixed (headers were
being silently dropped from *every* table). Beyond that, Docling's table model still makes
real cell/row errors on dense financial statements — this is a genuine R2 limitation, and
the right response is to keep page text as the cross-check and route the choice of table
model through a proper cell-level accuracy protocol before the re-parse.

## 1. The header-drop bug (FIXED)

`TableItem.export_to_dataframe()` uses the table's header cells as the pandas **column
index**, so `df.values` (what `parse.py` stored) drops the header row. OBSERVED directly:

```
df = t.export_to_dataframe(doc=doc)
df.columns == ['Particulars','Notes','Six months period ended 30 September 2023', …]
df.values.tolist()[0] == ['Revenue from operations','29','21,511.38', …]   # header gone
```

Consequence: **every** table grid in the corpus lost its header — even tables Docling
parsed perfectly. On a restated statement that is fatal: without the header you cannot
tell which column is which period.

**Fix (`src/indcorp/ingest/parse.py`):** `_grid_from_table()` rebuilds the grid from the
raw `data.table_cells` (sorted by row/col offset), keeping the header row and placing
spanned cells in their anchor. Verified: Akums p258 now emits the full 7-column header as
row 0. Three unit tests lock the contract. **The existing 1,947 parsed docs predate this
fix and must be re-parsed to get headers.**

## 2. Model-level failures that remain (R2 — genuinely hard)

Measured on Akums `2024-02-13` p257 (Restated Consolidated Statement of Assets and
Liabilities), rendered and compared to the PDF:

| variant | shape | header | body |
|---|---|---|---|
| V1 default (`do_cell_matching=True`) | 58×**6** | `Particulars | Notes As at 30 | As at As at …` — **Notes column merged away**, dates truncated | bottom two total rows **merged**, values concatenated: `Total current liabilities Total equity and liabilities` / `15,062.52 36,046.13` |
| V1 `do_cell_matching=False` | 58×**7** | `Particulars | Notes | As at | As at …` (dates on a missing 2nd row) | columns fixed, but **values scatter into wrong columns** (e.g. `263.67` in the last column) |
| **TableFormer V2** | 56×7 | **correct**: `Particulars | Notes | As at 30 September 2023 | … ` | bottom total rows **still merge** |

Cross-doc V2 check (headers only):

| doc | page | V2 header |
|---|---|---|
| aadhar-housing-finance 2021 | 199 | good: `Particulars | As at September 30, 2020 | As at March 31, 2020 | …` (74×7) |
| 20-microns 2008 | 136/137 | partial: `Sr. No. | Particulars` — period labels **missing** |
| a-one-steels 2025 | 325 | no table ≥4 cols detected (likely a ToC page) |

So: **V2 fixes headers on modern docs but is inconsistent on older ones, and no variant
fixes the bottom-row merge.** The 1024-step decode limit also flattens some complex tables
to a single text cell (Docling logs *"predicted structure hit the 1024-step decode limit;
its text is kept as a single cell"*).

## 3. Table count is inflated by non-financial "tables"

`610,923` tables ≈ 314/doc. A 25-doc sample: 89.7% are ≥2×2, median 5×4 — but that shape
also matches **tables of contents, definitions/abbreviations lists, and signature blocks**,
all of which Docling emits as tables. Examples: Akums signature blocks as 8×3 / 12×2
tables; a 1×1 table holding the auditor block as one markdown blob. The count must not be
reported as "financial tables".

## 4. Multi-page statements

Each page is emitted as its **own** table (`prov` is a single page), and the column header
appears only on the page where the statement starts. Long statements (A&L / cash-flow run
to 74+ rows) therefore lose column semantics on continuation pages unless the header is
carried forward. Not fixed here — a downstream/stitching concern, to be handled when P3
extraction is built.

## Recommendation (in order)

**Updated after the accuracy probe (§5): the re-parse should keep V1-default (the current
table model) and add only the header fix. Do not switch to V2.**

1. **Keep the header fix** — it is a strict improvement over a data-loss bug.
2. **Re-parse once with V1-default + header fix** — no model change. V1-default is the
   current setting (TableFormer ACCURATE + do_cell_matching=True), so this is the minimal
   change and the lowest risk.
3. **Handle the ~0.2% flattened statements in P3, not the parser.** V1 flattens a small
   number of very large statements to a single text cell (aadhar p199, a 74-row A&L).
   The numbers survive in the page text (provenance is preserved), so P3 extraction must
   fall back to page text when a table is degenerate. A per-page V2 fallback is a possible
   refinement but is not required for the re-parse.
4. **P3 must treat the grid as a hint, not ground truth** — cross-check numeric cells
   against the page text and lean on reconciliation. A dense restated statement will
   sometimes be wrong at the cell level; the design must survive that.

## 5. Accuracy probe result (2026-11-26) — V1-default wins

7 target tables across 4 docs (2008→2025; manufacturing / NBFC / pharma / steel). Each
page parsed with both models; grids read from **raw cells** (header kept) for both, so the
comparison is apples-to-apples. Score = bag-level precision/recall of financial-value
tokens vs the page's own text layer (an independent source). `scripts/11_table_accuracy.py`,
raw output `runs/2026-11-26-table-audit/accuracy.json`.

| table | V1-default (recall / prec / merged) | V2 (recall / prec / merged) | header |
|---|---|---|---|
| 20-microns A&L 2008 | **1.00 / 1.00 / 0** | 0.96 / 0.78 / 26 | V1 full dates |
| 20-microns P&L 2008 | **1.00 / 1.00 / 0** | 0.97 / 0.90 / 15 | V1 full dates |
| aadhar A&L 2021 | **1×1 — FLATTENED** | 1.00 / 0.12 / 211 | V2 detects, messy |
| aadhar P&L 2021 | **0.98 / 1.00 / 0** | 0.98 / 0.65 / 44 | both good |
| akums A&L 2024 | **1.00 / 1.00 / 20** | 1.00 / 0.49 / 166 | V2 header, V1 precision |
| akums P&L 2024 | **1.00 / 1.00 / 0** | 0.97 / 0.57 / 90 | V1 full |
| a-one-steels Results 2025 | **1.00 / 1.00 / 0** | 0.98 / 0.85 / 31 | V1 ok |

**V1-default is clean on 6/7 tables** (precision 1.0, zero merges) and only loses where it
*flattens* a very large table to 1×1 (aadhar p199, a 74-row A&L statement). V2 avoids the
flattening but produces many merged/duplicated cells on every table (precision 0.12–0.90,
merges 15–211), trading a rare total failure for a common partial one. On this evidence V1
is the better base; the flattened-table rate is ~0.2% of tables (≈1.2% are 1×1, of which
~0.19% carry ≥5 financial tokens = flattened statements) and their numbers survive in the
page text.

## Correction to §2's framing

The §2 table above read V2 from raw cells but V1 from the **pre-fix export** (which dropped
the header), so it made V2 look like the header fix. It is not: **the header loss was the
export bug (§1), not the model.** Read from raw cells, V1-default's headers are good on
5/7 tables ('Sr. No. | Particulars | As at 31.03.2003 …'), and V2 is *not* better overall.
The only place V2's header clearly wins is the akums p257 column-merge, and there V2 buys
it with a large precision/merge cost. §2's raw per-cell observations stand; its
*recommendation* was superseded by this probe.

## Got wrong / flagged

1. **I reported "610,923 tables" as if it meant 610,923 financial tables.** It does not —
   ToC/definition/signature blocks are ~all of the non-financial share. Report table counts
   by *target type*, never as a single total.
2. **`export_to_dataframe().values` looked reasonable for two sessions** because the first
   tables I eyeballed (20-microns) started with a plausible data row. A header row that is
   *absent* is invisible unless you compare against the rendered page. Render before
   trusting a grid.
3. **The default is already `TableFormerMode.ACCURATE`** — I assumed a "fast" default was to
   blame for the column merge; it is not. Check the actual default before proposing to
   change it.

## Follow-up 2026-11-28 — header fix verified at corpus scale

The re-parse finished (1,947 docs, 0 errors) and the header fix was spot-checked by hand
on 6 documents across eras (2006–2024). This section replaces the *n=7 tables* evidence
with a corpus-scale measurement over a random 200-doc sample (seed 11, all 200 had
tables), **61,723 recovered tables**.

| check | count | share |
|---|---|---|
| tables | 61,723 | — |
| flattened to 1×1 | 479 | **0.78%** |
| degenerate (≤1 row or ≤1 col) | 1,884 | 3.05% |
| fewer than 4 cells | 1,553 | 2.52% |
| **completely empty row 0** | **0** | **0.00%** |

The 0.78% 1×1 flatten rate is higher than the 0.2% previously estimated from 7 tables —
measure more than you sampled. Large financial statements that exceed the 1024-step table
decode limit are the main contributor; their numbers survive in page text, so P3 has a
text fallback.

### Was the header-drop bug really fixed everywhere?

An empty-row-0 check is a weak test: the original bug replaced the header with a *data*
row, which is non-empty. Stronger proxy — row 0 looks like data (≥60% numeric cells) while
row 1 looks like a header (<30% numeric) — over the 49,563 tables with ≥2 rows and ≥3
columns:

* row 0 mostly numeric: 2,152 (4.34%)
* **both conditions (suspicious): 434 (0.88%)**

Reading a random 3 of the 434 showed **all three are false positives**:

* `niraj-cement-structurals` p69 — a continuation of a table across a page break, so page 2
  legitimately has no header row;
* `tubeknit-fashions` p80 — row 0 *is* the header (`Client | 2004-2005 | 2003-2004 …`); it
  reads numeric because the headers are years;
* `allcargo-global-logistics` p216 — header is `| 31/3/2005 | 30/9/2005`; numeric because
  they are dates.

So the 0.88% bucket is dominated by (a) headers that are dates/years and (b) multi-page
continuation tables. **No observed survivor of the header-drop bug.** Stated precisely:
0/61,723 empty headers, and 0 confirmed header drops in a 3-of-434 audit of the suspicious
bucket — a bounded claim, not a proof that none exists.

**Known limitation this measurement does not cover:** multi-page financial statements are
not stitched (each page's table is its own grid), so a continuation page's table correctly
has no header. Stitching is a P3 extraction concern.
