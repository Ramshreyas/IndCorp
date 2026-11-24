# P1 findings — SEBI crawl, 2026-11-21

Evidence for D29 (BSE dropped) and D30 (born-digital-only v1), from the first real
crawls. Every number below comes from `data/manifest.jsonl` (gitignored) and is
reproducible with `make` / the commands recorded in §5.

Tiers: **OBSERVED** = measured in this session · **DERIVED** = follows from an
observation but was not itself measured · **JUDGEMENT** = my call, arguable.

---

## 1. What ran

| Run | Window | Limit | Records | Result |
|---|---|---|---|---|
| smoke | none (newest) | 3 | 3 | plumbing check |
| 2012–2013 | `--from-date 2012-01-01 --to-date 2013-12-31` | 3 | 0 → **3 after fix** | found the pre-2016 bug (§3) |
| 2010–2023 | same range, wider | 12 | 12 | all 2023 |
| 2010–2018 | | 8 | 8 | all 2018 |
| 2010–2012 | | 6 | 6 | all 2012 |
| 2005–2009 | | 5 | 5 | all 2009 |
| 2005–2008 | | 4 | 4 | all 2008 |

Totals: **35 records, 34 in corpus, 1 excluded (2.9%), 13,176 pages, 221 MB.**

By filing year: 2008 ×4 · 2009 ×5 · 2012 ×6 · 2018 ×8 · 2023 ×12.
By type: 34 `drhp`, 1 `addendum`.

*Note on the year distribution:* each window returns newest-first, so a `--limit` inside
a multi-year window samples only the most recent end of it. Narrow windows are required
for era coverage — this is why the first 2010–2018 run produced eight 2018 documents and
zero from the 2010s' early half.

---

## 2. D30 verification — the born-digital claim holds so far

| Era | Documents | `born_digital` | `partial` | `absent` |
|---|---|---|---|---|
| 2008–2009 | 9 | 9 | 0 | 0 |
| 2012 | 6 | 6 | 0 | 0 |
| 2018 | 8 | 8 | 0 | 0 |
| 2023 | 12 | 12 | 0 | 0 |

**OBSERVED:** every document crawled back to 2008 has a full text layer. 0 of 34 in-corpus
documents were excluded for `no_text_layer`.

**DERIVED:** D30's feared failure mode — a corpus survivorship-biased toward recent
filings — has not materialised in the 2005–2023 sample. SEBI's archive appears to be
electronically filed rather than scanned from paper, at least from 2008.

**JUDGEMENT:** n=35, all from one source, and the pre-2008 era is unsampled (the oldest
document obtained is 2008-10-29). 2005–2007 returned nothing in the windows tried so far.
D30 stays falsifiable: the check to repeat at n≈200 is whether the exclusion rate is
still ~0 and whether any pre-2008 DRHPs exist at all.

**Still true:** the OCR fallback path remains unbenchmarked. D30 descoped it; it was not
measured and then dropped, it was dropped as unjustifiable. Nothing above should be read
as evidence that a VLM *would* handle a scan well.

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

---

## 5. Reproducibility

```bash
.venv/bin/python scripts/01_snapshot.py fetch --adapter sebi --limit 12 --delay 1.5 \
  --from-date 2010-01-01 --to-date 2023-12-31 --out data/manifest.jsonl
.venv/bin/python scripts/01_snapshot.py stats --manifest data/manifest.jsonl
.venv/bin/python -m pytest tests/ -q          # 53 tests
```

Manifest fields now populated at snapshot time: `page_count`, `text_layer`,
`excluded_reason`, plus per-document `notes` carrying the raw probe evidence
(`text_layer:<sparse>/<pages> pages < 25 chars (<pct>)`).

---

## 6. D29 verification — open

D29 rested on a **DERIVED** claim that SEBI's 2,290 DRHP records are the complete
historical set. Partly supported: the date-range filter works server-side (format
`dd-mm-yyyy`, confirmed by probe), and listings reach back to at least 2005. Not yet
established: the true count, whether 2005–2007 has DRHPs at all, and whether withdrawn or
lapsed filings are included. A full crawl (no `--limit`) is the only real answer.

---

## 7. Next

1. Full SEBI crawl over 2005–2023 with the date filter, reporting the exclusion rate —
   the D30 falsification check at scale, and the D29 completeness check.
2. Retry `polycab-india-limited_2018-11-02` (recorded `fetch_failed`, transport error).
3. Dev/test windows (2024 H1, 2024-07 → 2025-12-31) are untouched — deliberately, since
   the test set is evaluated once per release candidate (AGENTS.md rule 3).
