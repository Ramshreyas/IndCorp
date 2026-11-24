# P1 findings — SEBI crawl, 2026-11-21

Evidence for D29 (BSE dropped) and D30 (born-digital-only v1), from the first real
crawls. Every number below comes from `data/manifest.jsonl` (gitignored) and is
reproducible with `make` / the commands recorded in §5.

Tiers: **OBSERVED** = measured in this session · **DERIVED** = follows from an
observation but was not itself measured · **JUDGEMENT** = my call, arguable.

---

## 1. What ran

| Run | Window | Limit | Outcome |
|---|---|---|---|
| smoke | none (newest) | 3 | plumbing check |
| 2012–2013 | | 3 | 0 → **3 after fix** | found the pre-2016 bug (§3) |
| 2010–2023 | | 12 | 12 | all 2023 |
| 2010–2018 | | 8 | 8 | all 2018 |
| 2010–2012 | | 6 | 6 | all 2012 |
| 2005–2009 | | 5 | 5 | all 2009 |
| 2005–2008 | | 4 | 4 | all 2008 |
| 2005–2007 | | 8 | 6 | 2007 rows |
| 2010–2011 | | 8 | 8 | 2011 (+1 corrigendum skipped) |
| 2013 | | 8 | 8 | |
| 2014–2015 | | 8 | 8 | 2015 (+1 public announcement skipped) |
| 2016–2017 | | 8 | 8 | 2017 (+1 corrigendum skipped) |
| 2019–2020 | | 8 | 8 | 2020 |
| 2021–2022 | | 8 | 8 | 2022 (+1 corrigendum skipped) |
| 2024–2025 | | 8 | 7 | 2025 |
| 2018 (retry) | | 8 | 8 | Polycab fetched on retry |

Final state: **98 records, 93 in corpus, 5 excluded (5.1%), 35,792 pages, 581 MB.**

By filing year: 2007 ×8 · 2008 ×4 · 2009 ×5 · 2011 ×8 · 2012 ×6 · 2013 ×8 ·
2015 ×8 · 2017 ×8 · 2018 ×8 · 2020 ×8 · 2022 ×8 · 2023 ×12 · 2025 ×7.
By type: 89 `drhp`, 5 `addendum`, 4 `unknown` (out-of-scope rows, not downloaded).

**Unsampled:** 2005–2006 (the 2005–2007 window returned only 2007 rows — newest-first),
2010, 2014, 2016, 2019, 2021, 2024. Year coverage is *not* complete; it is enough to
compare eras, not enough to claim completeness.

*Note on the year distribution:* each window returns newest-first, so a `--limit` inside
a multi-year window samples only its most recent end. Narrow windows are required for era
coverage — this is why the first 2010–2018 run produced eight 2018 documents and none from
the early 2010s.

---

## 2. D30 verification — no scanned DRHP found, back to 2007

| Text layer | Documents |
|---|---|
| `born_digital` (≤2% sparse pages) | 91 |
| `partial` (>2%, <90% sparse) | 2 |
| `absent` (≥90% sparse — D30 excludes) | **0** |

**OBSERVED:** none of the 93 downloaded documents was excluded for `no_text_layer`. Every
DRHP crawled, back to 2007-12-26, has a usable text layer. Total: **0 scanned offer
documents in 2007–2025 at n=93.**

The two `partial` documents, with the evidence recorded in their manifest notes:

| Document | Pages | Sparse pages |
|---|---|---|
| `wog-technologies-limited` (2025) | 504 | 18 (3.57%) |
| `aarvee-engineering-consultants` addendum | 3 | 1 (33.33%) |

**JUDGEMENT:** `wog-technologies` is the interesting one — 18 text-free pages inside an
otherwise digital 504-page DRHP is what a scanned annexure or certificate looks like. That
is the case the `partial` label exists for, and P2 should treat those 18 pages as known
holes rather than discovering them later. The Aarvee case is a threshold artefact of a
3-page document, not a finding.

### Scanned material *does* exist in SEBI's archive — as notices

This is the finding that a naive "0% excluded" would have hidden. Four rows in the DRHP
sub-listing are **single-page scans**: two corrigenda, a public announcement, and a notice.
They were initially typed `drhp`, downloaded, and excluded as `no_text_layer` — which both
mistyped them and made the exclusion rate look like a scanning problem in the offer
documents. They are now recognised by title and **recorded as `not_an_offer_document`
without being downloaded at all** (§4.5).

So the accurate statement is: *SEBI hosts scanned filings, but every one found so far is a
one-page notice; no multi-hundred-page DRHP has been found without a text layer.* D30's
feared failure mode — a corpus survivorship-biased toward recent filings — has not
materialised at n=93.

**Still true:** the OCR fallback path remains unbenchmarked. D30 descoped it; it was not
measured and then dropped, it was dropped as unjustifiable. Nothing here is evidence that
a VLM *would* handle a scan well — the 18 sparse pages of `wog-technologies` would be the
obvious first test if the fallback is ever revisited.

---

## 3. The bug that the historical crawl caught (the point of running small first)

The first 2012–2013 crawl returned **0 documents with no error**:

```
manifest: 0 records, 0 in corpus, 0 excluded (0.0%) -> data/manifest-hist.jsonl
```

Cause — **OBSERVED**, from a real 2013 detail page:

```html
<iframe src='../../../web/?file=/sebi_data/attachdocs/1379395353546.pdf' ...>
```

`parse_detail` required `file=(https?://...)`. Older pages embed a **bare path**, so the
regex matched nothing, `_entry_candidates` dropped the main filing silently, and the
crawl "succeeded" with zero documents. Recent pages use an absolute URL, which is why the
session-3 smoke test passed.

This was a silent, total data loss confined to the training-era end of the corpus —
`train ≤ 2023-12-31` — which is exactly the split we need most. Fixed by resolving the
relative path; real 2013 pages saved as fixtures
(`tests/fixtures/sebi/detail_2013_relative.html`, `listing_2012_2013.html`).

**Lesson for the next session:** a crawl that returns zero is a bug report, not a result.
Print and assert on the count. Nothing in the pipeline noticed that 25 listing rows
produced 0 candidates.

---

## 4. Other defects found by running it

1. **Politeness inverted** — the listing loop posted 90+ pages back-to-back with no
   delay, while *detail* pages were throttled. Fixed (`delay_s` now applies to paging).
2. **No crash safety** — one DNS blip aborted discovery and discarded the whole manifest,
   because it was written only after the loop. Now saved per document; a mid-crawl
   failure stops with a message and the run resumes via the fetch cache + sha256 dedupe.
3. **`result.ok()` vs `result.ok`** — `FetchResult.ok` is a property; calling it raised
   `TypeError: 'bool' object is not callable` on the first exclusion path. Found
   immediately by the first real error.
4. **Ratio vs existence** — "any sparse page ⇒ `partial`" flagged every real filing as
   mixed: 0–2 pages out of 386–434 (≤0.6%) are cover/divider pages. Verdict is now
   ratio-based (`ABSENT_PAGE_RATIO=0.90`, `PARTIAL_PAGE_RATIO=0.02`), thresholds labelled
   JUDGEMENT.
5. **A silent run is not an empty window.** The first 2024–2025 crawl printed nothing and
   I nearly recorded it as "no filings in that window". Re-running printed four documents.
   The output had been swallowed; the run had in fact succeeded. Same lesson as §3 from
   the other direction: assert on what a run *produced*, never on what it printed.
6. **Out-of-scope rows were typed as DRHPs** (`_infer_doc_type` fell through to the
   sub-listing's base type). Corrigenda and public announcements were downloaded, counted
   as DRHPs, and excluded as scans. Fixed by `_out_of_scope_reason()`: matched by title,
   recorded as `not_an_offer_document`, and **never downloaded**. Three such records were
   pruned from the manifest and the affected windows re-crawled (2010–2011, 2014–2015,
   2016–2017) — the prune list is in the session log.

---

## 5. Reproducibility

```bash
# One narrow window at a time; a --limit inside a multi-year window only samples its
# newest end, which is why era coverage needs narrow ranges.
.venv/bin/python scripts/01_snapshot.py fetch --adapter sebi --limit 8 --delay 1.2 \
  --from-date 2005-01-01 --to-date 2007-12-31 --out data/manifest.jsonl
.venv/bin/python scripts/01_snapshot.py stats --manifest data/manifest.jsonl
.venv/bin/python -m pytest tests/ -q          # 56 tests
```

Windows crawled for the numbers above: 2005–2007, 2010–2011, 2013, 2014–2015, 2016–2017,
2018, 2019–2020, 2021–2022, 2024–2025, plus the earlier 2005–2009 / 2010–2012 /
2010–2018 / 2010–2023 runs. Re-running any of them is idempotent (fetch cache + sha256
dedupe).

Manifest fields populated at snapshot time: `page_count`, `text_layer`,
`excluded_reason`, plus per-document `notes` carrying the raw probe evidence
(`text_layer:<sparse>/<pages> pages < 25 chars (<pct>)`).

---

## 6. D29 verification — still open

D29 rested on a **DERIVED** claim that SEBI's 2,290 DRHP records are the complete
historical set. Partly supported: the date-range filter works server-side (format
`dd-mm-yyyy`; confirmed by direct probe), and listings reach back to at least 2007-12.
Not established: the true count (98 records is a sample, not the archive), whether
2005–2006 has DRHPs at all, and whether withdrawn or lapsed filings are included. A full
crawl with no `--limit` is the only real answer, and it is a multi-hour job.

---

## 7. Next

1. Full SEBI crawl 2005–2025 with no `--limit` (~2,290 rows, multi-hour, resumable).
   Fills the unsampled years and answers D29's completeness question.
2. Retry the remaining `fetch_failed` record (`mtar-technologies-limited`, 2020).
3. P2: parse with Docling. Treat `wog-technologies`' 18 sparse pages as the known-hole
   test case, and `aarvee`'s 3-page addendum as a short-document edge case.
4. Dev/test windows are now *downloaded* (2025 ×7) but deliberately **unevaluated** —
   AGENTS.md rule 3, evaluate test once per release candidate.
