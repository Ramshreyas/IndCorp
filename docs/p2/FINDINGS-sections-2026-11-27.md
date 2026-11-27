# Findings — P2 chapter segmentation (2026-11-27)

**Scope:** P2 requires "chapter segmentation against the Schedule VI section order"
(roadmap §5). The parser already gives per-page text with page provenance and recovered
tables; this step turns that into a **section map** — which pages belong to which
chapter — so P3 can chunk section-aware and attach `section` to every `evidence` span.
This note records how the segmenter works, the numbers it achieves on the corpus, and
what it gets wrong. Code: `src/indcorp/ingest/sections.py`, tests
`tests/test_sections.py` (17), CLI `scripts/12_segment.py`.

**Headline:** ToC-anchored, page-label-resolved segmentation reaches **98.1% of section
spans whose title actually appears on the start page**, with **99.2% median page
coverage** and **0 documents left starting deep in the body**, across a random 400-doc
sample spanning 2005–2025. The two failure modes are named and bounded (§5).

## 1. Why not a fixed page offset

The obvious method — "ToC says Risk Factors is page 27, so add the front-matter offset" —
works per document but the offset is **not constant**: Akums (2024) is **+5** (ToC 27 ↔
PDF 32, identical across five sections); a 2005 `3i Infotech` filing is **+0**; and
pre-2010 documents number front matter in **roman** (`i, ii, …`) then restart at arabic
`1`, so one offset cannot span the boundary.

## 2. The method (three independent signals)

1. **Printed page label from the page text.** The printed number is the page's last
   non-empty line (footer) or first (header), a bare arabic or roman token. Measured: it
   is present on **88.5% of pages** corpus-wide, and wherever two consecutive PDF pages
   carry labels the sequence is **monotonic** (`monotonicity()` = +449/−0 on Akums).
   This gives a direct `pdf_page → printed_label` map with no offset to fit.
2. **ToC anchors the order.** 62/63 stratified docs carry a parseable ToC (dot-leader
   rows). Only the trailing **page refs** are used — never the ToC *title*, which can be
   merged/garbled. A table qualifies as a ToC only if its rows *trail in a page token*
   (`_toc_row_ref_count` ≥ 4); this is what stops a definitions table (also full of dot
   leaders) being used instead.
3. **The label is read from the page.** For each anchored PDF page, its leading heading
   line names the chapter. A merged ToC row like `GENERAL INFORMATION … CAPITAL
   STRUCTURE | 65 72` maps its two refs to two PDF pages, and each page's own heading
   labels it — no attempt to split the row's text.

Fallback: a document with no usable ToC (or implausible ToC output) is segmented by
detecting standalone canonical chapter headings in the body, and is flagged
`fallback=True` so a guess is never mistaken for an anchored map.

## 3. Corpus measurements

Random sample of **400** in-corpus docs (seed 42); **396** had > 9 pages (265 addenda /
short docs excluded from scoring, not from the pipeline).

| metric | value |
|---|---|
| ToC found | 309 / 396 = **78%** |
| heading fallback | 106 / 396 = **27%** |
| page coverage (median / mean) | **99.2% / 98.2%** |
| docs with coverage < 80% | 5 / 396 (1.3%), all addenda or corrupt-text |
| sections per doc (median / mean / max) | 33 / 30.4 / 46 |
| **section title appears on its start page (+1)** | **11,780 / 12,003 = 98.1%** |

The title-on-start-page figure is the honest correctness proxy: a boundary is wrong if
the page you point at does not contain the chapter it claims. A separate stratified
83-doc sample (seed 11) scored **97.9%** on the same metric, so the number is stable
across sampling.

**Era behaviour** (matches the corpus split in the strategy note):
* **2013 → 2025 (most docs):** ToC carries `SECTION I..IX`; the segmenter emits both the
  roman section (`section_roman`) and its chapters, e.g. aadhar 2021 → `I GENERAL`,
  `II RISK FACTORS`, `III INTRODUCTION`, … `IX OTHER INFORMATION`, with chapters rolled
  up under their section.
* **2009 → 2012:** same, with more `-` separators and roman front matter.
* **2005 → 2008:** **no** `SECTION` labels in many docs (0 in the 3i 2005 sample); only
  chapter titles (`DEFINITIONS …`, `RISK FACTORS`, `SUMMARY`, `THE ISSUE`…). The
  segmenter finds them correctly (3i 2005: definitions p4, forward-looking p10, exchange
  p12, risk p13, summary p28 — exactly the ToC), but `section_roman` is `None`, which is
  the truth rather than an invented `I`.

Throughput: 300 docs in **5.6 s** (JSON-parse bound), so a full-corpus run is minutes.

## 4. Bugs found and fixed while building (the error pattern to inherit)

1. **`[ivxlcdm]+` reads "ICICI" as a roman numeral.** `ICICI` is all roman letters, so
   the naive class matched it and the 3i ToC emitted a page ref `icici`. Fixed with
   strict roman syntax (`_ROMAN_STRICT`, `is_roman()`), which rejected the word and the
   3i ToC then resolved correctly. *Lesson: a character-class test is not a numeral
   test.*
2. **A definitions table was mistaken for the ToC.** Both are full of dot leaders; only
   the definitions table's rows trail in prose. Scoring rows by "trails in a page token"
   fixed it. *Lesson: two tables can share a surface pattern and differ in what the last
   column means.*
3. **Coverage reported > 100%.** Summing span lengths double-counted a boundary page
   shared after clamping; the union of covered pages is the honest metric. *Lesson: a
   derived rate that can exceed its maximum is a bug, not a rounding artefact.*
4. **Three test expectations were the bug, not the code.** `"mix"` *is* a valid roman
   numeral (1009), `2021` *is* a legal page number (guarded 1–9999), and `9→5` is a
   second monotonicity disagreement. Reading the assertion before "fixing" the code is
   what kept the code right. *Lesson: verify the oracle before trusting a failing test.*

## 5. Known limitations (bounded, recorded, not hidden)

1. **~0.5% of docs have a corrupt text layer (mojibake).** 2 / 400 sampled docs — both
   2010 flagships (`gemini-engi-fab`, `bharatiya-global-infomedia`, the latter 264 pp with
   `;#23#23#23…` throughout) — have text that no segmenter can use (0% coverage for that
   one). This is a **data-quality issue for P3**, not a segmentation bug: extraction
   downstream would also fail. The P1 `probe_pdf` classified them `born_digital`/`partial`
   because *text exists*; a text-*quality* gate is not currently part of the probe. Flagged
   for a future decision; at 0.5% it does not threaten the corpus.
2. **Short addenda with a one-line merged ToC** can yield a single section (the addendum's
   ToC collapses many chapters into one dot-leader row with one surviving ref). These are
   ancillary filings, not offer documents; coverage for them is meaningless and is left as
   is rather than over-engineered.
3. **Merged ToC rows label the *boundary* correctly but may mis-split a title.** The page
   range is right; the human label comes from the page heading, which is occasionally a
   sub-heading rather than the chapter title. P3 keys off `key`/page ranges, so this does
   not affect chunking.
4. **Multi-page statements are not stitched.** Each page's table is its own grid (a known
   parser property); segmentation gives the chapter, not a stitched statement. Stitching
   is a P3 extraction concern (see the table-audit note §4).

## 6. Next

- After the re-parse finishes, run `scripts/12_segment.py` over `data/parsed` →
  `data/sections/` (the current output on `data/parsed.pre-header-fix` is for validation;
  text/tables are unchanged by the header fix, but the final run should read the fresh
  parse).
- P3 uses `section_for_page()` to chunk by chapter and fill `evidence[*].section`.
- Then boilerplate / near-dup detection (R5/R6).
