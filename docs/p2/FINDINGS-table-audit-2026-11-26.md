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

1. **Keep the header fix** — it is a strict improvement over a data-loss bug.
2. **Run a bounded cell-level accuracy protocol before the re-parse**: ~12 target tables
   across 4 stratified docs, scoring cell-exact %, header-correct %, and row-count fidelity
   for **V1 default vs V2**. This is the measurement the P2 gate actually asks for, and it
   decides the model for the single re-parse. (The one doc above is a signal, not a result.)
3. **Then re-parse once** with the chosen model + header fix (~19 h at 4 workers; GPU free
   now that the batch finished). Do not re-parse twice.
4. **P3 must treat the grid as a hint, not ground truth** — cross-check numeric cells
   against the page text (already stored) and lean on the reconciliation checks. A dense
   restated statement will sometimes be wrong at the cell level; the design must survive
   that rather than assume it away.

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
