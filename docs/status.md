# Status — read this first

Last updated: **2026-11-21**, session 4.

This is the resumption point. `AGENTS.md` holds the rules, `docs/roadmap.md` holds the
*why* (decisions D1–D30), this file holds *where we are and what is next*.

**Read order:** this file → `AGENTS.md` → `docs/roadmap.md` §3–§4 → the findings notes.
Reading only this file risks repeating settled decisions; reading only the roadmap risks
redoing finished work.

## How to use this file

- **Top half is rewritten every session.** If it goes stale, the handover fails.
- **Bottom half is append-only.** Never edit a past log entry — add a correction instead.
- At the end of a session: rewrite "Where we are" / "Next actions", append a log entry,
  and update `Last updated`.

---

# Where we are

**P0 done. P1 in progress — SEBI adapter verified, 35 documents crawled (2008–2023), 34 in corpus, 1 fetch failure. P2 unblocked (D27: Docling), born-digital only (D30) and D30's exclusion rate is 0%. P3 schema still v0.3.0, not v1 (gate: D28).**

Nothing was blocked on the human as of 2026-11-21 — the three open calls (v1 test size,
BSE, OCR scope) are now D28/D29/D30. The next blocker is the full crawl, not a decision.

Everything is planning and scaffolding — no model training has started, and nothing has
been published. There is no corpus yet, only three sample documents.

| Phase | State |
|---|---|
| P0 Planning | **done** — D1–D26 |
| P1 Corpus snapshot | **in progress.** SEBI adapter implemented + 11 parser tests; **35 documents crawled** (2008 ×4, 2009 ×5, 2012 ×6, 2018 ×8, 2023 ×12), 13,176 pages, 221 MB, 34 in corpus. Date-range filter verified server-side (`dd-mm-yyyy`). Full crawl not yet run |
| P2 Parsing | **unblocked.** Ingestion tool chosen (D27). **Born-digital only, no OCR fallback (D30).** Parser not yet built |
| P3 Schema | v0.0.0 → v0.1.0 → v0.2.0 → **v0.3.0** written, 26 tests passing. Not v1 — the gate is now **20 hand-checked documents + zero forced schema changes** (D28) |
| P3 Gold set / baselines | not started |
| P4–P7 | not started |

## What exists

```
docs/status.md                          <- you are here
docs/roadmap.md                         D1–D30, open items, risks, kill criteria
docs/schema/README.md                   versioning rules
docs/schema/v0/drhp.py                  superseded draft + the 6 REVIEW questions
docs/schema/v0/FINDINGS-jsw-cement.md   W1–W11 decisions, page-by-page walkthrough
docs/schema/v0.1/drhp.py                superseded draft, 13 checks
docs/schema/v0.1/FINDINGS-batch2.md     C1–C5 corrections, N1–N4 findings, claims ledger
docs/schema/v0.2/drhp.py                superseded draft, 13 checks
docs/schema/v0.2/FINDINGS-v02.md        six changes, OFS_EXCLUDED decision, open items
docs/schema/v0.3/drhp.py                current contract (v0.3.0), 13 checks
docs/schema/v0.3/FINDINGS-v03.md        Offer share-count fields, deferred share check
docs/schema/claims.jsonl                machine-readable claims ledger (14 rows)
docs/schema/CROSSCHECK-2026-11-19.md    D25 done: 8/8 unanimous supported, 0 contradicted
docs/p2/FINDINGS-vlm-bench-2026-11-20.md  O22 → D27: Docling primary, VLM fallback
docs/p1/FINDINGS-sources-2026-11-20.md  SEBI shape verified; BSE blocked, NSE pending
docs/p1/FINDINGS-crawl-2026-11-21.md    35 docs crawled; D30 verified at n=35; the
                                        pre-2016 detail-page bug; D29 still open
src/indcorp/ingest/{fetch,manifest,sources}.py  sources.py: SEBI adapter implemented
tests/fixtures/sebi/                    saved SEBI HTML fixtures (listing + detail,
                                        incl. real 2013 pages with relative iframes)
tests/test_sources.py                    11 parser tests
tests/test_probe.py                     6 text-layer probe tests (synthesized PDFs)
scripts/{01_snapshot,02_verify,03_probe,04_crosscheck}.py
scripts/{05_vlm_bench,06_vlm_eval}.py   VLM benchmark runner + evaluator (O22)
runs/2026-11-20-vlm-bench/              transcriptions, manifest, eval.json (gitignored)
tests/                                  33 passing
data/samples/                           3 RHPs + extracted text (gitignored)
```

## Next actions, in order

1. **Full SEBI crawl over 2005–2023** (no `--limit`), reporting the exclusion rate. This
   is simultaneously the D30 falsification check at scale and the D29 completeness check.
   Narrow windows are required for era coverage — a `--limit` inside a multi-year window
   only samples its newest end.
2. **Retry `polycab-india-limited_2018-11-02`** — recorded `fetch_failed` (transport
   error, 3 attempts). Re-running is free and idempotent.
3. Then P2 parsing with Docling. Watch the `no_text_layer` exclusion count as the corpus
   grows past n≈200: near-zero means D30 was right.
4. **Leave the dev/test windows (2024 H1, 2024-07 → 2025-12-31) alone** until a release
   candidate exists — AGENTS.md rule 3.

## Needs the human

**Nothing right now.** All three open calls were closed on 2026-11-21:

- **v1 test size → D28: 20 hand-checked, stratified documents, last ~4 unseen.**
- **BSE → D29: dropped.** Sources are SEBI + issuer + lead-manager only. NSE is
  unverified and subject to the same conduct rule — do not defeat an anti-bot control.
- **OCR → D30: fallback descoped, v1 is born-digital-only.** Documents without a text
  layer are excluded and *recorded as excluded*.

Re-escalate if the D30 exclusion rate turns out material (it would mean a corpus
survivorship-biased toward recent filings, and D30 would be the wrong call), or if the
D29 crawl exposes a real gap against the ~2,000 target.

## Do not treat as settled

- **D27 is amended by D30 and the roadmap is the record of that.** v1 has no OCR path.
  Nothing in v1 may claim scanned-page handling.
- **D30's exclusion rate is 0% at n=35 (2008–2023), which is evidence, not proof.** All
  34 in-corpus documents have a full text layer; nothing was excluded as a scan. n=35,
  one source, and **pre-2008 is unsampled** — the oldest document obtained is 2008-10-29.
  Re-check at n≈200 before D30 is treated as settled.
- **The OCR fallback is still unbenchmarked.** D30 descoped it on the grounds that it was
  unjustifiable, not that a VLM was measured on a scan. Nothing above is evidence that a
  VLM would handle a scanned page well.
- **C1 (risk taxonomy) is judged from n=3.** The claim that risk-factor grouping is
  issuer-specific could be wrong; three documents cannot establish a corpus-wide fact.
  Same applies to every "ALWAYS/computable" claim in `CHECK_SPEC`. D28 now says the
  string that closes this is 20 documents with the last ~4 unseen.
- **D29's "2,290 is enough" is DERIVED, not observed** — it assumes those records are the
  complete historical set. The date-range crawl either confirms it or reopens D29.
- `docs/roadmap.md` §2 token estimate (~545k/document) comes from three documents.

---

# Session log (newest first)

## Session 4 — 2026-11-21 (part 2: SEBI crawl)

**Goal:** make the manifest express D28/D29/D30, then run the first real historical crawl.

**Done**
- `DocumentRecord` gained `text_layer` (`born_digital` / `partial` / `absent` / `unknown`)
  and `excluded_reason` (+ `ExclusionReason` enum). A model validator makes D30 a
  contract: `absent` without `no_text_layer` raises, and so does the inverse. `corpus()`
  filters exclusions; `stats()` reports `in_corpus`, `excluded`, `exclusion_rate`,
  `by_exclusion_reason`, `by_text_layer`. `BSEAdapter` retired (`SourceSite.BSE` kept for
  historical records with a comment saying it is not a source).
- `probe_pdf()` fills `page_count` and the text-layer verdict at snapshot time, with the
  raw evidence in `notes`. Verdicts are ratio-based — see the error list below for why.
- `--from-date` / `--to-date` on `fetch`; the window is applied **server-side and again
  locally**, with a `row_outside_range` counter so a silently ignored server filter is
  detectable instead of believed.
- **35 documents crawled** (2008 ×4, 2009 ×5, 2012 ×6, 2018 ×8, 2023 ×12): 13,176 pages,
  221 MB, 34 in corpus, 1 `fetch_failed`. **Every document has a full text layer**, back to
  2008 — D30's exclusion rate is **0%** at n=35. Recorded in
  `docs/p1/FINDINGS-crawl-2026-11-21.md`, with the derived/judgement split.
- 53 tests (was 33).

**Got wrong / flagged (the error pattern to inherit)**
1. **The historical crawl returned 0 documents and reported success.** `parse_detail`
   required an absolute URL, but pre-2016 SEBI pages embed a bare path
   (`file=/sebi_data/attachdocs/<id>.pdf`), so every old filing was dropped silently and
   the run printed `0 records` as if that were a result. A zero is a bug report. Fix +
   real 2013 fixtures in `b4da469`; written up in `docs/p1/FINDINGS-crawl-2026-11-21.md`.
2. **A "crawl worked" smoke test on 3 recent documents hidden a total failure on old
   ones.** The shape I verified in session 3 was the *recent* shape. Verifying against
   the era you need (training data ≤2023) is a different exercise from verifying the
   site responds at all.
3. **`result.ok` is a property; I called it** — `TypeError: 'bool' object is not
   callable`, caught only because the first real exclusion path ran.
4. **One DNS blip discarded the whole manifest** because it was written after the loop.
   Now saved per document. Any pipeline step longer than seconds should be resumable.
5. **A missing politeness delay on the listing loop**: 90+ back-to-back POSTs while
   detail pages were throttled. The rate-limit contract was applied to the wrong half.

**Open / next**
- Full 2005–2023 crawl; D29 completeness and D30 exclusion rate both come out of it.
- Retry the one `fetch_failed` record (Polycab, 2018).

## Session 4 — 2026-11-21 (part 1: decisions)

**Goal:** resolve the three human-blocked items left open by session 3.

**Done — three decisions, all human-owned, now locked**
- **D28 — schema v1 gate: 20 hand-checked documents**, stratified (≥2 financial
  services, ≥2 OFS-heavy, ≥2 pre-2019 with ≥1 pre-2013, spread across manufacturing /
  services / infra / pharma) with the **final ~4 unseen before parsing**. The count was
  previously *my* number; it is now the human's and is binding. The unseen clause is the
  part that makes convergence a test rather than a ritual.
- **D29 — BSE dropped.** Akamai-403'd on page and API; the only routes past it defeat an
  anti-bot control, which `AGENTS.md` and D4 do not license. Coverage cost ≈ 0 because
  SEBI hosts the DRHP and its listing paginated to 2,290 records. **Precedent recorded:**
  the same conduct rule binds NSE. This narrows D4's source list — D4's table row was
  edited to say so rather than leaving a contradiction behind.
- **D30 — v1 is born-digital-only; the OCR fallback is descoped.** Rasterising our own
  PDFs would have produced a number evidencing nothing (no skew/noise/degradation).
  Binding consequence: documents with no usable text layer are **excluded and recorded
  as excluded with a reason**, never best-effort OCR'd. D27 was amended in place with a
  pointer to D30 instead of being silently rewritten.

**Consequent edits**
- `docs/roadmap.md`: D28 strata closed; D29/D30 added; D4 source list narrowed; P1/P2
  phase rows and exit criteria updated (P2 exit now "born-digital, stratified, last ~4
  unseen, zero schema changes"); §5 P1 bullet list gains the exclusion record and the
  born-digital field; §9 checklist marks the VLM choice done and the OCR threshold moot.

**Got wrong / flagged (the error pattern to inherit)**
1. **"Reserved for later" in a decision table reads as a capability.** D27 said the VLM
   fallback was "reserved" for pages without a text layer; three sessions later it had
   never been benchmarked, yet the roadmap implied the capability existed. Lesson: a
   decision row must state whether the thing is *built*, *planned*, or *unmeasured*, or
   it will be read as done. This is exactly what D30 now fixes.
2. **A blocking question sat in `status.md` unsimplified for three sessions.** "How many
   documents?" was phrased as an open musing rather than a numbered ask, so it never got
   answered and gated P3 the whole time. Lesson: escalate decisions as explicit
   yes/no-with-a-number, not as observations about what is unsettled.
3. **D29's "2,290 is enough" is DERIVED, not OBSERVED.** It assumes SEBI's listing is the
   complete historical set. I have not verified that; the date-range crawl must.

**Open / next**
- Implement D30 in the manifest (`born_digital` + `excluded_reason` on `DocumentRecord`)
  and retire the `BSEAdapter` stub **before** the crawl, so the snapshot cannot quietly
  produce a manifest that fails to express the decision.
- Then the SEBI date-range crawl — which doubles as the D29 verification.

## Session 3 (cont.) — 2026-11-20

**Goal:** start P1 — verify the source adapters against the live sites.

**Done**
- Verified SEBI end-to-end: `public-issues.html` → 4 sub-listings (`smid` 10/11/12/78);
  listing via POST `sebiweb/ajax/home/getnewslistinfo.jsp` (`doDirect` paging, 25/page,
  2,290 records for DRHP); WAF needs a `Referer` (else 530); detail page embeds the
  real PDF in an iframe; many rows also embed the abridged-prospectus PDF inline.
- Implemented `SEBIAdapter.parse_listing/parse_detail/discover` (lazy, polite) +
  `implemented` flag. Saved 5 fixtures under `tests/fixtures/sebi/`; 7 parser tests.
- `01_snapshot.py` updated to lazy discovery; smoke-tested `fetch` (2 PDFs → manifest
  → `02_verify` OK). `adapters` now reports sebi=ready, bse/nse=stub.
- BSE recon: **403 Access Denied** (Akamai) on page and API, even with browser UA.
  NSE: public-issues URL not yet confirmed (guessed paths 404). Recorded in
  `docs/p1/FINDINGS-sources-2026-11-20.md`.

**Got wrong / flagged**
1. First SEBI POST attempt redirected to the homepage — the Struts `TOKEN` field is a
   red herring; the AJAX endpoint ignores it. The real requirement was the `Referer`
   header (WAF 530 without it).
2. `_adapter_ready` first checked "is the method overridden", which marked BSE/NSE
   ready even though they raise `NotImplementedError`. Fixed with an explicit
   `implemented` class flag.

**Open / next**
- Run the real SEBI snapshot (small slice first, then date-range for pre-2024 filings).
- Fill `page_count` in the manifest at snapshot time.
- **End-of-session cleanup:** removed `.venv-olmocr` (11 GB) + the olmOCR model/vLLM
  caches (~20 GB) — the benchmark is done and the setup recipe is recorded in
  `docs/p2/FINDINGS-vlm-bench-2026-11-20.md` §Setup recipes for when the OCR
  fallback benchmark needs it. Main `.venv` (docling/bs4/pymupdf) kept.

## Session 3 — 2026-11-20

**Goal:** resolve O22 — pick the ingestion VLM by benchmarking Docling / Qwen2.5-VL /
olmOCR on 10 table-heavy RHP pages.

**Done**
- Committed session 2's uncommitted work (`0580616`).
- Built `scripts/05_vlm_bench.py` (runner) + `scripts/06_vlm_eval.py` (evaluator);
  rendered 10 stratified table-heavy pages (manifest in `runs/2026-11-20-vlm-bench/`),
  including the rotated-header table at `JSW_Cement_RHP.pdf` p350.
- Ran all three tools. **Docling** (local) and **Qwen2.5-VL-72B** (HF Inference
  Providers) tied at **0 hallucinated digits** across all 10 pages and both recovered
  the rotated-header table. **olmOCR-2-7B** (local vLLM) emitted 6 numbers absent from
  the text layer (incl. financial values `0.58` on Laxmi p325 and `0.92` on Studds
  p269) and returned **empty output** on the widest table (JSW p441).
- **O22 → D27: Docling primary for born-digital PDFs; VLM fallback only for OCR.**
  Recorded in `docs/p2/FINDINGS-vlm-bench-2026-11-20.md`; roadmap phase table, D27,
  resolved-table and §12 changelog updated.

**Got wrong / flagged (the error pattern to inherit)**
1. `uv pip install docling` silently downgraded `typer` 0.29.2 → 0.27.3 (docling-core
   pins `<0.28`) in the live `.venv` only — `uv.lock` is unchanged. The existing
   scripts still work (both use `Annotated` + `Argument`/`Option`), but when docling is
   promoted to a real P2 dependency the typer conflict must be resolved (lock still
   pins 0.29.2).
2. The first `--spurious` count for olmOCR was inflated by `colspan="3"`/`rowspan="2"`
   HTML attributes matching the number regex. Fixed by stripping `<...>` tags before
   counting. Lesson: HTML output needs tag-stripping before any text metric.
3. olmOCR's `olmocr.pipeline` auto-launched vLLM failed silently (polled "wait for
   vllm server" forever, no child process, empty GPU). Worked around by serving vLLM
   manually and passing `--server`. The internal-server path is unreliable — prefer
   explicit `--server`.

**Open / next**
- Start P1 for real (adapters → manifest → snapshot).
- The D27 OCR-fallback path is **untested** — needs scanned pages to benchmark a local
  Qwen-VL/olmOCR before the fallback is built.

## Session 2 — 2026-11-19

**Goal:** write schema v0.2 (the six mechanical corrections from `FINDINGS-batch2.md`).

**Done**
- Wrote `docs/schema/v0.2/drhp.py` implementing all six changes: `RiskCategory` enum
  removed in favour of verbatim `RiskFactor.group_heading`; three checks demoted
  `ALWAYS → CONDITIONAL`; `UseOfProceeds.proceeds_received` + nullable money fields +
  `GapReason.NOT_APPLICABLE_TO_OFFER`; `SellingShareholder` gains `promoter_group`;
  `BlankToken` enum + `Placeholder.token`; `ShareholdingLine.shares` note fixed.
- Added 7 contract tests (25 total passing) and updated `docs/schema/README.md`.
- Wrote `docs/schema/v0.2/FINDINGS-v02.md` recording decisions and open items.
- Kept `OFS_EXCLUDED_FROM_NET_PROCEEDS` as `ALWAYS` — it is assertional (W4) and its
  prose statement is present in all three documents. Locked by test so it stays
  reviewable.
- Scaffolded `scripts/04_crosscheck.py` (D25): HF Inference Providers via the
  OpenRouter-routed OpenAI-compatible endpoint, `supported/contradicted/insufficient`
  verdicts, per-request JSONL + agreement summary + config hash/git SHA logging,
  `--dry-run` and `--list-models`. Converted the 14-row claims ledger to
  `docs/schema/claims.jsonl` (8 checkable, 6 human-verified). Updated `.env.example`
  to HF-first and added Make targets (`crosscheck`, `crosscheck-dry`, `models`).
- Ran the first cross-check (run `20261119T111233Z`): 24 calls, 0 errors. Fixed a
  harness bug first — reasoning models returned `content: null` at `max_tokens=256`;
  raised to 2048 + `reasoning_effort=low` + a `message.reasoning` fallback. Result:
  5/8 claims unanimous, 3 disagreements, **0 contradicted** — disagreements are all
  "supported vs insufficient" from claims asserting more than their quote. Tightened
  claims 2/3/7/10 to match their quotes and re-ran (`20261119T131509Z`): **8/8
  unanimous `supported`, 0 errors, 0 contradicted** (recorded in
  `docs/schema/CROSSCHECK-2026-11-19.md`).
- Wrote schema v0.3.0 (`docs/schema/v0.3/drhp.py`): `Offer` gains `total_issue_shares`,
  `fresh_issue_shares`, `offer_for_sale_shares` (C3 counts-vs-amounts asymmetry). One
  new contract test (26 total). Deferred the share-count reconciliation check —
  `ReconciliationCheck` only carries `value_a_crore`/`value_b_crore`, so a share check
  needs that model generalised during P3 pass-2 work. Recorded in
  `docs/schema/v0.3/FINDINGS-v03.md`.

**Got wrong / flagged (the error pattern to inherit)**
1. The old `anyOf` assertion in `test_schema.py` was a no-op: it compared `str(schema)`
   against `"anyOf"`, but `str(dict)` renders keys with single quotes, so the count was
   always 0. Removed rather than "fixed" — a real grammar check belongs in the
   grammar tooling.
2. `ruff` 0.17.5 raises UP042 on every `str, Enum` class (13 in v0.1, 12 in v0.2 after
   `RiskCategory` was removed). Pre-existing, deliberately NOT migrated to `StrEnum` in
   a mechanical revision — it changes `str(member)` behaviour. Flagged as its own
   decision.

**Open / next**
- Share-count reconciliation check (`total = fresh + OFS`, computable on D2) deferred
  until pass-2 reconciliation is built — needs `ReconciliationCheck` generalised beyond
  `value_a_crore`/`value_b_crore`.
- Schema still not v1: the convergence bar (a new stratified document forces zero
  changes) is unmet at n=3.

**Next session starts at:** pick the ingestion VLM (O22) — benchmark Docling /
Qwen2.5-VL / olmOCR on 10 table-heavy pages, incl. the rotated-header table at
`JSW_Cement_RHP.pdf` p350.

## Session 1 — 2026-11-05

**Goal:** plan the project, then pressure-test the plan against real documents.

**Done**
- Full planning pass: 24 decisions (D1–D24) in `docs/roadmap.md`, kill criteria §10,
  risk register §7.
- Read three RHPs end to end: JSW Cement (manufacturing), Laxmi India Finance (NBFC),
  Studds Accessories (100% OFS). ~1.3M words, 1,874 pages.
- Walked the human through 8 pages of one document, interactively, to build schema
  intuition (W1–W11).
- Schema v0 → v0.1 with 10 evidence-backed changes; 18 contract tests.
- Scaffolded the repo: `AGENTS.md`, README, package layout, polite fetcher,
  hash-pinned manifest, verify script, probe script.
- Established the verification protocol: claims ledger with `OBSERVED` / `DERIVED` /
  `JUDGEMENT` tiers, reproducible `make probe`, random spot-checks.

**Got wrong and corrected (keep these in mind — they are the error pattern)**
1. Claimed parsed text "sidesteps copyright" — it does not; it is a derivative work.
2. Claimed DPDP was the main legal exposure — s.3(c)(ii)(B) exempts it entirely.
3. Claimed share counts are unavailable in an RHP — only *fresh-issue* counts are.
4. Estimated a DRHP at 150–250k tokens — it is ~545k (2.2× off).
5. **Invented a risk taxonomy** (`severity`, `subcategory`, then a 3-value `category`)
   from one document. Twice. The lesson: read more documents before generalising.
6. Said "56 placeholders" from a `grep -c`, which counts lines, not occurrences: 474.
7. Marked three reconciliation checks `ALWAYS` when they are conditional on the issuer.

**Interrupted / unfinished**
- The `03_probe.py` `max_ordinal` metric is unreliable (counts page numbers). Documented
  as a known limitation rather than fixed — do not trust it.
- No v0.2 yet.

**Next session starts at:** "Write schema v0.2" (action 1 above).
