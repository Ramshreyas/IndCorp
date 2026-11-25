# Findings — corrupt page-tree crash (2026-11-25)

**Scope:** P1 corpus snapshot, the final crawl. This is the close-out note for the
corrupt-PDF failure that nearly left 2010 incomplete.

## What happened

The 2010 re-crawl died with `rc=1` on a single document:

- `prakash-steelage-limited_2010-03-25_drhp_v1` — a **290-page born-digital DRHP** whose
  page tree is corrupt. MuPDF reads pages 0–5 fine (7,689 chars of real text on page 0),
  then raises:

  ```
  FzErrorFormat: code=7: cycle in page tree
  ```

`probe_pdf` iterated `for page in doc` without catching the mid-walk error, so the whole
year's crawl aborted. Consequences, all OBSERVED:

- 2010 had **no `.done` marker** — Jan, Feb, and early March were never crawled.
- The PDF was **orphaned**: written to `data/archive/…` but no manifest record (the crash
  happened after `write_bytes`, before `manifest.add`).

## The fix (commit `4b79025`)

`probe_pdf` now wraps the page walk in its own try/except. On a mid-walk failure it
returns a verdict instead of raising:

- `text_layer = unknown` (no verdict claimed for pages it could not load);
- `page_count` keeps the PDF's declared count (290, not 0);
- `notes` records the evidence:

  ```
  pdf_corrupt:read 6/290 pages then FzErrorFormat: code=7: cycle in page tree
  text_layer:0/6 read-pages < 25 chars (0.00%) — unverified beyond page 5
  ```

Both `fetch` and `retry` now treat `text_layer == unknown` (with any page count) as
`ExclusionReason.UNREADABLE` — a corrupt structure, **not** a scan. The distinction
matters for D30: a corrupt born-digital PDF is a different failure class from a scanned
filing, and must not be counted in the `no_text_layer` (scan) bucket.

## Error pattern to inherit

> **An exception in the probe is a result, not a reason to stop.**

The crawl treats a network error as a recorded `fetch_failed` and moves on. It did not do
the same for a *parse* error — one malformed PDF silently killed an entire year, and the
symptom looked like "the run just stopped". Two tells that made it findable:

1. the missing `.done` marker (trust the markers, not "it looked finished");
2. the orphaned PDF on disk with no manifest record.

The same principle now applies to any future PDF-metadata or parse stage: catch, record
as excluded with a reason, move on.

## Where it leaves the corpus

- Final snapshot: **2,016 records / 1,947 in corpus / 69 excluded (3.4%)**, 11.6 GB,
  all 21 years (2005–2025) marked `.done`.
- Exclusions: 46 `not_an_offer_document` · 20 `no_text_layer` · 2 `fetch_failed` ·
  **1 `unreadable`** (Prakash Steelage).
- D30 holds at full-corpus scale: 20 `no_text_layer`, all 1-page ancillary filings, zero
  scanned offer documents.
