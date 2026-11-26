# Findings — auditing the 20 `no_text_layer` exclusions (2026-11-26)

**Scope:** `docs/status.md` "Next actions" #2 — re-classify the `no_text_layer` records
post-hoc so the exclusion taxonomy is clean. The trigger was a note that the title filter
missed "Public Notice", "ad", "Abridged Prospectus", and bare 1-page "DRHP" labels, so
"~18 of the 20 `no_text_layer` records were downloaded and then excluded instead of being
skipped as `not_an_offer_document`."

**Verdict:** the "~18" was **wrong**, and I nearly executed it anyway. The measured number
is **5**. The other 15 are legitimate offer-family documents (addenda, abridged
prospectuses) that happen to be 1-page scans, and `no_text_layer` is the correct reason for
them.

## Method

1. Rendered all 20 `no_text_layer` PDFs to a contact sheet and **looked at them** — not at
   their labels. (Every one has 0 extractable words and >0 embedded images: all are
   image-only single-page scans. OBSERVED.)
2. Ran the *current* classifier (`_out_of_scope_reason`) over each record's listing title to
   find what the fixed code would actually decide. (OBSERVED.)
3. Compared each scanned 1-page "addendum" against the **14 born-digital 1-page addenda
   already in the corpus** to decide whether a 1-page addendum is a real document or a
   notice. (OBSERVED.)

## What the 20 actually are (D30 / R5)

All 20 are single-page image-only scans. By content they are ancillary filings, none a full
offer document:

| kind | n | examples |
|---|---|---|
| addendum notices ("Addendum to DRHP/RHP") | 10 | Akums, ArisInfra, Bazaar Style, Innovision, Mukka, Nova, Pipavav, Vikram Solar, WeWork, Zinka |
| public notices | 3 | Cairn ×2, Spice |
| issue advertisement | 1 | Emaar MGF "Revised Issue Ad" |
| objects-of-the-issue update notice | 1 | Montecarlo |
| abridged-prospectus / application-form scans | 3 | CJ Darcl, Crystal Crop, Niva Bupa (all **labelled "DRHP" by SEBI**) |
| addendum scans on a bare-label row | 2 | Newgen, Corrtech |

None is a DRHP/prospectus. D30's claim — **no scanned offer document** — holds, and holds
more cleanly after the reclassification below.

## Why 15 stay `no_text_layer` (this is the bit the status note got wrong)

`addendum` is a **first-class corpus doc_type**: 90 addenda are in the corpus, and 87 of
them are multi-page produced documents (18–364 pages). Fourteen are born-digital *1-page*
addenda (e.g. `aeroflex-industries-limited_2023-07-10_addendum_v1`, 1 page, **14,706
characters** of substantive addendum text).

So a 1-page addendum is not a "notice that should never have been downloaded" — it is a
real corpus document that happens to fit on one page. Its scanned sibling is therefore
correctly excluded as `no_text_layer`: the doc-type is wanted, the text layer is what is
missing. Re-labelling those as `not_an_offer_document` would have said "an addendum is not
an offer document" while 90 addenda sit in the corpus — exactly the kind of
self-contradiction the taxonomy is supposed to prevent.

The same applies to the 3 SEBI-labelled-"DRHP" 1-page scans: they are almost certainly
abridged-prospectus application forms, but the title cannot prove that, and the honest
bucket for "1-page scan listed as a DRHP" is `no_text_layer`, not a guess.

## What did move, and why (5 records)

Only five records are **title-provable** non-offer-documents. Three (Cairn ×2, Spice) were
crawled *before* `_NOT_OFFER_MARKERS` learned "public notice" (committed 2026-11-24 17:48;
they were retrieved 10:29–12:00 that morning) and so were downloaded; two (Emaar "Revised
Issue Ad", Montecarlo "Update in the objects of the issue") still slip past the filter
because "advertisement" ≠ "Ad" and "update in the objects" was not a marker.

Changes made:

- **`src/indcorp/ingest/sources.py`** — added `"issue ad"` and `"update in the objects"` to
  `_NOT_OFFER_MARKERS`. Each matched exactly one title in the frozen corpus; zero matches
  against genuine addenda/DRHP titles (tested). "public notice" was already present.
- **`src/indcorp/ingest/manifest.py`** — relaxed the D30 contract. It used to require
  `absent ⟺ no_text_layer`. A newspaper public notice is *both* image-only *and* not an
  offer document, so it now allows `text_layer=absent` with `not_an_offer_document`. The
  invariant that matters is preserved: **an absent layer must be excluded** (it can never
  enter the corpus), and `no_text_layer` still requires `absent`.
- **`scripts/10_reclassify_exclusions.py`** — idempotent, dry-run-by-default one-off that
  re-applies the current filter to the manifest and moves title-proven non-offer scans out
  of `no_text_layer`. Ran with `--apply` (backup at `data/manifest.jsonl.bak-*`).

## Result (measured, not narrated)

| stat | before | after |
|---|---|---|
| excluded | 69 | 69 (unchanged) |
| `no_text_layer` | 20 | **15** |
| `not_an_offer_document` | 46 | **51** |
| `by_text_layer: absent` | 20 | 20 (unchanged — they are still scans) |
| in_corpus | 1,947 | 1,947 (unchanged) |

The exclusion rate (69/2016 = 3.4%) does not move; only the *reason split* sharpens.
`by_text_layer: absent = 20` is left honest — reclassifying a document's reason does not
stop it being a scan.

## Got wrong / flagged (the error pattern to inherit)

1. **I almost executed the status note's "~18" without measuring it.** A "next action" in
   `status.md` is a *hypothesis written by a previous session*, not a fact. The cost of
   checking was one `_out_of_scope_reason` call per record; the cost of not checking was
   relabelling 15 real doc-types as non-documents and quietly corrupting the taxonomy.
   **Run the classifier before you trust the plan to reclassify by the classifier.**
2. **My first read of the 87 "public announcement" addenda was too fast.** Their page 1
   carries `THIS IS A PUBLIC ANNOUNCEMENT … NOT A PROSPECTUS ANNOUNCEMENT`, and I briefly
   concluded the whole `addendum` doc_type was contaminated with newspaper ads. It is not:
   the boilerplate is a page-1 disclaimer, and the documents are substantive multi-page
   filings (18–364pp). Quote the *whole* document's shape, not one disclaimer line.
3. **A count of 20 was being narrated as "20 no_text_layer" in three documents** while 5 of
   them had nothing to do with a text layer being the *reason* for exclusion. Numbers that
   appear in three docs must be recomputed when the rule under them changes.

**Open thread (not fixed here):** SEBI labels some 1-page abridged-prospectus application
forms simply "DRHP". Fixing that would need reading the page (OCR, which D30 excludes) or a
content heuristic we do not have. Left as `no_text_layer`; recorded, not guessed.
