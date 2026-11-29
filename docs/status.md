# Status — read this first

Last updated: **2026-11-29**, session 9 (closed). Next session: **run gate 4** (pre-registration v6
is frozen and ready).

This is the resumption point. `AGENTS.md` holds the rules, `docs/roadmap.md` holds the *why*
(D1–D32), this file holds *where we are and what is next*.

**Read order:** this file → `AGENTS.md` → `docs/p3/GATE-preregistration-v6-gate4-2026-11-29.md` →
`docs/p3/FINDINGS-gate-measurement-2026-11-29.md` → the schema findings notes.

## How to use this file

- **Top half is rewritten every session.** If it goes stale, the handover fails.
- **Bottom half is append-only.** Never edit a past log entry — add a correction instead.

---

# Where we are

**One line:** the schema is at **v0.9.0**, the judging panel is **calibrated**, three gates have run
(**FAIL / FAIL / VOID**), and the gate's own **measurement rule was just found to be biased by
phrasing**. Gold labels are still at **0 of 100** — that is the thing that has not moved.

## The state of each piece

| piece | state |
|---|---|
| Corpus (P1) | **done.** 2,016 records, 1,947 in corpus, 11.6 GB, 2005–2025, 69 excluded with reasons |
| Parsing (P2) | **engineering done.** 1,947 docs, 58,222 sections, 61,723 tables, reuse measured |
| Schema (P3) | **v0.9.0**, 166 tests. Not converged; not frozen |
| Panel calibration (O23) | **CALIBRATED** — C1 15/15, C2 12/15, C3 15/15, directed questions |
| D28 gate | **run 3×: FAIL (5 changes) → FAIL (28 candidates) → VOID (spend cap)** |
| Gate measurement | **just fixed** — text similarity → concept Jaccard; see below |
| Gold set (P3) | **0 of 100 documents. Untouched all session** |
| Baselines (P3) | 0 of 4. Not started |
| P4–P7 | 0% |

## What the session produced

**Schema: v0.5.0 → v0.9.0**, every change traceable to a page and a verbatim quote.

| version | what | source |
|---|---|---|
| v0.5.0 | 6 gaps (sanction-vs-drawn debt, capex by head, monitoring agency, pre-IPO placement, per-period auditors, Other Matters) | calibration control arm |
| v0.6.0 | 5 forced changes (Green Shoe, deployed-spend breakdown, per-allottee placement, stated % caps, promoter cost of acquisition) | gate 1 |
| v0.7.0 | pre-issue capital account: preference classes, lock-in, authorised-capital history, ESOP, pledges, offer allocation | gate 2 themes A–F |
| v0.8.0 | CWIP/depreciation, `SourceUnit.BILLION`, three litigation amounts, share-count qualifiers, materiality/creditor thresholds | gate 2 themes G–L |
| **v0.9.0** | **corrects a wrong v0.8.0 field**; adds CCDs, segment revenue, lock-in days. **First version under the 3-document rule** | gate 3 + measurement fix |

**Panel calibration: CLOSED.** Pre-registration v2 replaced free-text marker mining with **directed
structured questions**. C3 went 5/15 → **15/15** in one step. The claim is explicitly limited to
directed questions — unprompted detection is C1 15/15, C2 12/15, **C3 5/15**.

## The three things a fresh session must know

### 1. The dominant error class — single-document generalisation

Three times a field was built from ONE document and a later document contradicted it:

| field | built from | contradicted by |
|---|---|---|
| `pre_ipo_placement_*` | SAEL (a ceiling) | TVS names three tranched allottees |
| `…_pct_of_revenue` | IRCON (1% of revenue) | **4 of 5 documents use PAT** → shipped wrong in v0.8.0 |
| CWIP as two fields | split assumption | GMR prints one combined balance |

After the first I *wrote the lesson down* and then committed the next two. It is now a mechanical
rule:

> **No field from fewer than three documents. No field name may assert a basis the documents do
> not share.**

Applied for the first time in v0.9.0, it cut 18 candidates to **3 encodings + 2 corrections + 5
recorded non-encodings**.

### 2. The gate's measurement rule was biased — fixed, with consequences

The convergence filter used text similarity (`difflib ≥ 0.55`), which measures **phrasing**. Measured:
`gpt-6.2-astra` emitted **48.8%** of all findings but joined only **10/18** candidates — and its
verdicts *do* name the same substances (verified on 4 samples: keyword overlap 6–14 of the
disclosure's keywords).

Re-clustering the **same verdicts** with concept-token Jaccard:

| measure | candidates |
|---|---|
| text 0.55 (shipped) | 18 |
| concept 0.40 | 14 |
| **concept 0.35 (adopted)** | **31** |
| concept 0.30 | 44 |

**A verdict that swings 14→44 on a free parameter is not yet a verdict.** Adopted 0.35; recorded that
the count is a sensitivity, not a fact. Also: **219 clusters at 2–3 families were discarded unread**
— that tier is now a reading obligation, not a discard pile.

### 3. One rejection is contested — do not silently reverse it

The **offer-expenses** item ("who bears Offer expenses") was **rejected** at gate 1 and carried
forward. Under the corrected measure it is **5/5 across four documents**. The original reasoning
(qualitative prose → `Caveat`) is still coherent, but a feature that recurs in every OFS-heavy offer
and determines how net proceeds split looks structural.

**Gate 4 runs without the §4.4 exclusion list** so the panel's raw view is recorded. **Adjudicate it
explicitly next session, after reading the four documents** — do not flip it because a re-measure
raised its score.

## Next actions, in order

1. **Run gate 4** — pre-registration v6 is frozen and ready.
   `python scripts/16_schema_gate.py gate --workers 5 --max-usd 75`
   3 models × 98 probes = **294 calls ≈ $60** (measured ~$0.20/call; the $75 cap exists because
   gate 3 was **voided** by exceeding $85).
   **Pine Labs' three probes must run first** this time — gate 3 left it at 2/5 sections.
2. **Read the 2–3 family tier** before accepting any PASS. 219 clusters were discarded unread by the
   old measure; several looked substantive (bridge-loan confirmations, E-IPO commission caps,
   creditors counts).
3. **Adjudicate offer-expenses** with the four documents in hand.
4. **Re-check the 3-model panel decision** — it was justified on text-clustered coverage, which is the
   biased measure. Provisional until gate 4 confirms.
5. **Only then** consider freezing v1.0.0.
6. **Start the gold set.** It has been 0/100 for the entire session; P4 cannot begin without it and
   the roadmap already schedules a 5-document pilot (O4).

## Traps already paid for — do not re-learn

* **A spend limit is not a balance.** `limit`/`limit_remaining` is a per-key cap; `GET /api/v1/credits`
  gives `total_credits − total_usage`. An account with `limit: 250, limit_remaining: 242` had
  **−$0.11** of actual credit.
* **Undershot cost estimates three times** ($8→$13, $78→$85, $68→$78), always because a bigger schema
  grows the prompt. Estimate from a measured $/call, then add 20%.
* **Smoke-test the token budget on the real prompt** before a 90-call launch. `max_tokens=5000`
  voided a run at call 3; 16000 still failed until `reasoning.effort` was pinned — the models default
  to *different* efforts (kimi `max`, fable `high`, others `medium`).
* **A removal cannot be detected by name.** The model never sees the field it must report missing.
  That is why calibration uses directed questions on both arms.
* **`section:II` does not exist in pre-2016 filings** — they use chapter keys (`risk_factors`). The
  `SECTION_FALLBACKS` fix turned a "segmentation limitation" into full coverage.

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
docs/schema/v0.3/drhp.py                superseded draft (v0.3.0), 13 checks
docs/schema/v0.3/FINDINGS-v03.md        Offer share-count fields, deferred share check
docs/schema/v0.4/drhp.py                current contract (v0.4.0), ten G1–G10 changes
docs/schema/v0.4/FINDINGS-v04.md        verification of all ten gaps (verbatim quotes)
docs/schema/claims.jsonl                machine-readable claims ledger (14 rows)
docs/schema/CROSSCHECK-2026-11-19.md    D25 done: 8/8 unanimous supported, 0 contradicted
docs/p2/FINDINGS-vlm-bench-2026-11-20.md  O22 → D27: Docling primary, VLM fallback
docs/p2/FINDINGS-table-audit-2026-11-26.md  table header-drop bug (fixed), V1 beats V2
docs/p2/FINDINGS-sections-2026-11-27.md  chapter segmentation: method + 98.1% title-match
docs/p2/FINDINGS-reuse-2026-11-28.md   text reuse: 32 near-dup pairs, boilerplate 28.8%
docs/p2/GATE-selection-2026-11-28.md   the 20 D28 gate docs, OFS detector, disclosures
docs/p3/FINDINGS-gate-calibration-2026-11-28.md  calibration run 1 (VOID) + 8 real v0.3.0 gaps
docs/p3/GATE-preregistration-2026-11-28.md       frozen protocol + Amendment 1
docs/p3/AA-snapshot-2026-11-28.md               D32 panel-selection snapshot (no key needed)
docs/p1/FINDINGS-sources-2026-11-20.md  SEBI shape verified; BSE blocked, NSE pending
docs/p1/FINDINGS-crawl-2026-11-21.md    35 docs crawled; D30 verified at n=35; the
                                        pre-2016 detail-page bug; D29 still open
docs/p1/FINDINGS-crawl-corrupt-pdf-2026-11-25.md  corrupt page-tree crash + fix; final
                                        crawl stats; D30 at full-corpus scale
docs/p1/FINDINGS-reclassify-2026-11-26.md  audit of the 20 no_text_layer records; below
                                        classifier run; only 5 title-proven non-offer
                                        scans moved; filter + D30 contract refined
docs/p2/FINDINGS-table-audit-2026-11-26.md  table-fidelity audit: header-drop bug (fixed),
                                        V1/V2 model comparison, cell-level accuracy plan
src/indcorp/ingest/{fetch,manifest,sources}.py  sources.py: SEBI adapter implemented
src/indcorp/ingest/parse.py             P2 Docling parser (D27): markdown + pages + tables
src/indcorp/ingest/sections.py          P2 chapter segmentation (ToC + page-label map, fallback)
src/indcorp/ingest/shingle.py            P2 text reuse: word shingles, KMV MinHash, boilerplate
                                        + `para_weight` (R6 down-weighting policy)
tests/fixtures/sebi/                    saved SEBI HTML fixtures (listing + detail,
                                        incl. real 2013 pages with relative iframes)
tests/test_sources.py                    14 parser tests
tests/test_probe.py                     7 text-layer probe tests (synthesized PDFs + corrupt page tree)
tests/test_parse.py                     4 Docling parser tests (synthesized born-digital PDF)
tests/test_sections.py                  17 chapter-segmentation tests
tests/test_shingle.py                   22 text-reuse tests (shingles, KMV, boilerplate, weights)
tests/test_boilerplate_weights.py        3 tests pinning scalar vs vectorised weight policy
scripts/{01_snapshot,02_verify,03_probe,04_crosscheck}.py
scripts/{05_vlm_bench,06_vlm_eval,07_repair_identity,08_parse,09_parse_batch,10_reclassify_exclusions,11_table_accuracy,12_segment,13_reuse,14_boilerplate_minhash,15_select_gate}.py
runs/2026-11-20-vlm-bench/              transcriptions, manifest, eval.json (gitignored)
tests/                                  135 passing
data/samples/                           3 RHPs + extracted text (gitignored)
```

## Next actions, in order — the plan agreed for 2026-11-29

**Order is "3 then 2" (human-decided 2026-11-28): fix the schema first, then re-panel.**
**Step 3 DONE (v0.4.0). Step 2 DONE (panel re-selected, provider unblocked, run 2c executed).**
**Step 2a is now the blocker — and it needs a human decision.**

### Step 3 — the 20-document gate (NEXT, and blocked on pre-registration only)
1. **The panel is calibrated** (2026-11-29) — D31 binding 2 satisfied for *directed* questions.
2. **Pre-register the gate before running it.** Three open decisions:
   * **Scoping.** A DRHP is 500+ pages; one prompt cannot hold it. Decide per-section vs chunked,
     and cap it exactly as the calibration did (25k chars/section is the validated size).
   * **The criterion.** What counts as "the document forces a schema change"? The calibration
     validated three named axes; the gate needs either a fixed axis list or a rule for turning
     open-ended findings into a yes/no. This is the gate's actual substance — write it first.
   * **Coin-flip discipline.** A verdict per (document, axis) across 5 models, or per document?
3. **The 4 unseen documents must stay unread** until the gate runs. Any automated pass that touches
   them must be logged (this was already a flagged issue in session 8).
4. **Do not gate on the strength of the calibration's *stronger* sibling claim.** The unprompted
   result is C1 15/15, C2 12/15, C3 5/15; say so in the gate's write-up.

### Deliberately deferred
* **v0.6 from the ~119 unverified control findings** — do not absorb without reading the document.
  Six were absorbed into v0.5.0 that way; the rest are model claims.
* **The seeding-procedure defect** — variants do not rewrite dependent field descriptions. Fix
  before any future marker-based run treats its own output as a measurement.

### Step 2 — re-panel ✅ DONE
5. **Provider unblocked** — the in-flight budget was account-specific, not platform-wide. The
   current key passes every size incl. 5-way concurrency; no credits added.
6. **Panel re-selected per D32** — AA's top six are now serverable, so the run-1 panel was
   indefensible. Panel B is fable-5.2 / gpt-6.2-astra / gemini-4-neon / kimi-k3.1-pro /
   muse-wonder. Snapshot committed before any verdict.
7. **Run 2c executed** (Amendments 2–4): 90/90, 0 errors, $7.68. **Panel FAILED calibration,
   but on instrument power, not judgement.** C1 15/15; C2/C3 inconclusive because the intact
   control is densely wrong on those sections.

### Standing rules, unchanged
7. **Do not gate v0.4.0.** D31 binding 2: the panel has no authority. Beyond that, v0.4.0 is
   **not converged** — the intact control drew 199 findings / 45 verdicts, 5–6 per verdict on
   financials and objects. The gate question ("do 20 documents force zero changes") would fail
   on the merits even with a calibrated panel.

8. **Resolve the D15 cross-split near-dup** — `kronox-lab-sciences` 2023-12-04 (train) ↔ 2024-01-31 (dev), Jaccard 0.730 — and set a policy for the 0.699 `stallion-india-fluorochemicals` pair. Record doc_ids, not just a count (`pair list: runs/2026-11-28-reuse/neardup.txt`).
9. **A/B the R6 weighting policy at P4** — flat floor (alpha=0.3) is a mild correction (mean doc weight 0.9135); the largest template is still fed 902×. Compare against sublinear `1/(1+log n)` or a per-template exposure cap (`FINDINGS-reuse-2026-11-28.md` §5).
10. **Data-quality flag for P3:** ~0.5% of docs (2/400, both 2010) have a corrupt text layer (mojibake — `bharatiya-global-infomedia`, `gemini-engi-fab`). A text-*quality* gate is not yet part of `probe_pdf`; recorded, not fixed.
11. **Do not evaluate anything in the 2025 window** until a release candidate exists — AGENTS.md rule 3. Downloading was fine; scoring is not.

## Needs the human

**Nothing open.** D32 no longer needs an API key: the AA public leaderboard is readable via
the web tool and a dated snapshot is committed (`docs/p3/AA-snapshot-2026-11-28.md`). Add
`ARTIFICIAL_ANALYSIS_API_KEY` only if a *scriptable* snapshot is wanted.

**One thing to know for step 2:** AA's catalogue runs ahead of the serving providers'. On
2026-11-28 none of AA's top six models appeared on OpenRouter, so panel selection is a
**two-source join** (AA rank ∩ provider availability) — and the join must be recorded, since
a panel picked at AA rank #8 for availability is not the panel D32 describes.

For reference, nothing else is outstanding: D28/D29/D30 closed earlier, and the full crawl
found **no scanned DRHP** — 20 image-only 1-page scans in total, all ancillary filings
(15 `no_text_layer` real doc-types lost to a scan + 5 `not_an_offer_document` that are also
scans, reclassified 2026-11-26).
D30 does not need re-escalation. The only exclusions that remain are deliberate
(`not_an_offer_document`), genuine dead links (`fetch_failed` ×2), and one corrupt page
tree (`unreadable` ×1).

## Do not treat as settled

- **Boilerplate is measured two ways now, and neither reaches R5's "60–70%".** Exact
  (byte-identical) 28.8%; near-identical (10-word-shingle Jaccard ≥ 0.7) 32.0% (24.4%
  word-weighted); even a loose J≥0.3 is 52.2%. The gap is *semantic* templating, which
  shingles cannot see — the roadmap's R5/R6 wording should be corrected to the measured
  lexical figure rather than left as an assumption. Document-level near-dup *is*
  measured: 32 pairs ≥ 0.7, all same-issuer, 1 cross-split.
- **The corpus snapshot is final as of 2026-11-25** (2,016 records / 1,947 in corpus).
  It is a snapshot of *what SEBI hosts and is born-digital*, not a claim of completeness
  against the ~2,000 target — see the D29 bullet below.
- **D27 is amended by D30 and the roadmap is the record of that.** v1 has no OCR path.
  Nothing in v1 may claim scanned-page handling.
- **D30 holds at full-corpus scale, with a sharper qualification.** 20 documents were
excluded as image-only scans — but **15 are `no_text_layer`** (real doc-types lost to a
scan: 10 addendum notices, 2 abridged-prospectus application forms, 3 SEBI-labelled
"DRHP" 1-page scans that are really abridged prospectuses) and **5 are
`not_an_offer_document`** (public notices / issue ads / an objects-update notice that are
also scans — reclassified 2026-11-26, `docs/p1/FINDINGS-reclassify-2026-11-26.md`). **All
20 are 1-page ancillary filings; none is a full offer document.** A corpus DRHP is 100–600
pages, so "no scanned *offer document* found" still holds. One further document
(`prakash-steelage`) is excluded `unreadable`, not `no_text_layer`: born-digital but a
corrupt page tree. The title-filter gap is now closed for the two remaining titles
(`"issue ad"`, `"update in the objects"`); the 3 SEBI-labelled-"DRHP" abridged-prospectus
scans cannot be recovered from the title and stay honestly in `no_text_layer`.
- **The OCR fallback is still unbenchmarked.** D30 descoped it on the grounds that it was
  unjustifiable, not that a VLM was measured on a scan. `wog-technologies` (18 text-free
  pages of 504) is the test case if it is ever revisited.
- **C1 (risk taxonomy) is judged from n=3.** The claim that risk-factor grouping is
  issuer-specific could be wrong; three documents cannot establish a corpus-wide fact.
  Same applies to every "ALWAYS/computable" claim in `CHECK_SPEC`. D28 now says the
  string that closes this is 20 documents with the last ~4 unseen.
- **D29 is verified, not just derived.** The DRHP sub-listing holds **2,292** rows
  (2004-06-08 → 2026-11-25): 2,026 in the 2005–2025 window, 233 × 2026, 33 × 2004 — the
  latter two are correctly out of scope. The in-window count (2,026) clears the ~2,000
  target, so dropping BSE costs nothing real. The manifest's 2,016 records vs 2,026
  in-window rows is a ~10-row dedup/unresolvable delta, not a coverage hole. The
  withdrawn/lapsed question remains open.
- `docs/roadmap.md` §2 token estimate (~545k/document) comes from three documents.

---

# Session log (newest first)

## Session 9 (cont.) — 2026-11-29 (gate 3 VOID, v0.9.0, and the clustering fix)

**Goal:** keep pushing the schema toward convergence.

**Done**
- **Gate 3 on v0.8.0 → VOID.** 475/490 calls, $85.04, 0 errors. Void on two grounds, both mine: the
  pre-registered $85 spend cap was exceeded (my estimate was $78), and the cut-off left Pine Labs at
  2/5 sections. 18 candidates recorded as **leads, not gate output**.
- **v0.9.0** (`docs/schema/v0.9/drhp.py`, 166 tests): corrected v0.8.0's wrong materiality field and
  the CWIP split; added `ConvertibleDebentureClass`, `SegmentRevenue`, `LockIn.period_days`. **First
  version built under the 3-document rule.**
- **The 3-document rule**, adopted after three instances of single-document generalisation and
  applied mechanically for the first time: 18 candidates → **3 encodings + 2 corrections + 5 recorded
  non-encodings**.
- **Found the gate's clustering rule was measuring phrasing** (`FINDINGS-gate-measurement-2026-11-29.md`).
  `gpt-6.2-astra` emitted 48.8% of findings but joined 10/18 candidates; on 4 sampled absences its
  verdict named the same substance (keyword overlap 6–14). Concept-token Jaccard re-clustering of the
  *same* verdicts gives **18 → 31 candidates at ≥4/5** (44 at J≥0.30, 14 at J≥0.40).
- **Pre-registration v6 frozen** for gate 4: 3-model panel (294 calls, ~$60), concept clustering at
  J≥0.35, no §4.4 exclusion list, Pine Labs first, $75 cap.

**Got wrong / flagged**
1. **Undershot the run cost a third time** ($78 → $85.04), same direction as before: a bigger schema
   grows the prompt. Voided a run by capping spend below the true cost.
2. **Shipped a wrong field in v0.8.0** — `litigation_materiality_threshold_pct_of_revenue`, built from
   IRCON alone, with the basis in the name. 4 of 5 documents use PAT. Fixed in v0.9.0 by making
   `basis` data.
3. **Claimed "all 28 candidates adjudicated" in `FINDINGS-v08.md`** — false; gate-2 theme G (Tata
   pre-RHP rights issue) was neither encoded nor rejected.
4. **Justified the 3-model panel on the text-clustered coverage figures** — the exact measure shown
   one step later to be biased against the model being dropped. Flagged in v6 as provisional.
5. **Held out loan-level borrowing detail** saying "the data is in tables". The concept re-cluster
   surfaces it at 4/5 with a named lender, in prose. The hold-out reason (unverified at 3 docs) was
   honest; the added conclusion was not.
6. **Discarded 219 clusters at 2–3 families unread.** Under the corrected measure several are
   substantive. That tier is now a reading obligation.

**Open / next**
- Run gate 4 (pre-registration v6). Read the 2–3 family tier. Adjudicate offer-expenses explicitly.
  Re-check the 3-model panel. Then consider freezing v1.0.0. **Start the gold set.**

## Session 9 — 2026-11-29 (v0.4.0; provider unblocked; panel re-selected; calibration run 2c)

**Goal:** execute the 2026-11-29 plan — Step 3 (schema v0.4.0) then Step 2 (re-panel + calibrate).

**Done**
- **v0.4.0 written** (`docs/schema/v0.4/drhp.py`) — all **ten** gaps verified verbatim against
  the corpus before encoding (the "8" in the old status note was shorthand; §3.3 held ten).
  12 new contract tests (123 → 135). Findings with page + quote per gap:
  `docs/schema/v0.4/FINDINGS-v04.md`.
- **Provider blocker diagnosed and dissolved — it was account-specific.** Measured: the run-1
  key (new account, ~$10 lifetime, one day of history) hit a small fixed in-flight ceiling;
  the current key ($90.40 lifetime, `effective_budget: None`, 0 budgets) passes every size,
  including opus at 30k tok / 8192 max (~$0.284 hold) which previously 402'd, and 5-way
  concurrency. **No credits added.** `scripts/17_probe_provider.py`,
  `runs/2026-11-29-provider-probe/`.
- **Fresh AA snapshot + availability join (D32).** AA's catalogue has **caught up** with
  OpenRouter: all six of AA's top models are now served. So the run-1 panel's weakest member
  (grok-4.6, AA 31.0) was indefensible and the "open-weight caps panel strength" limitation is
  moot. Panel B: fable-5.2 64.8 / gpt-6.2-astra 62.2 / gemini-4-neon 61.5 / kimi-k3.1-pro
  46.6 / muse-wonder 43.7. `docs/p3/AA-snapshot-2026-11-29.md`.
- **Amendments 2–4 to the pre-registration**, all committed *before* the run that used them:
  A2 (panel B, audited schema → v0.4.0, rationale-only + paired-delta scoring, C3 vocabulary);
  A3 (`max_tokens` 5000 → 16000); A4 (pin `reasoning.effort=medium`).
- **Run 2c: 90/90 verdicts, 0 errors, $7.68, 8.7 min.** C1 **15/15 pass**; C2 0/15 and C3 1/15
  fail. **Panel FAILED calibration** under the frozen protocol — reported as such.

**The substantive finding (the bit that matters)**
- **The failure is instrument power, not panel judgement.** On financials and objects the
  *intact* v0.4.0 control emits **more** findings per verdict than the seeded variants
  (5.7 vs 5.2; 6.5 vs 6.4). No separating signal exists, so detection cannot be measured there.
  C1 is the contrast: on risk factors the intact schema is comparatively clean, and a seeded
  added field was detected **15/15** against a 6/15 control.
- **Therefore v0.4.0 is not converged.** 199 unverified findings across 45 control verdicts.
  D28's gate asks for *zero* forced changes; this schema would fail on the merits even with a
  perfect panel. Gating is moot until the schema gets another pass.
- Two instrument defects named: (a) a **removed** field can only be detected by naming an
  absence in free prose (C2 marker 3/15 while 13/15 produced findings); (b) a **paired delta
  cannot isolate one finding inside five**. Fix: seed defects as *additions* of a named wrong
  field (C1's shape) — structured, not prose.

**Got wrong / flagged**
1. **I estimated ~$8 for the run and wrote it down; run 2c cost $7.68 for 90 calls — but only
   after two aborted runs.** Runs 2a/2b were stopped at 27/90 and 22/90 once provably void,
   costing ~$2 plus probes. Session total ≈ $11.
2. **`max_tokens=5000` was too small for reasoning models and I did not check before launching.**
   gemini-4-neon and kimi-k3.1-pro spent the whole budget thinking and returned *empty content*
   at `finish=length`. A 2-call pre-flight on the real prompt would have caught this for cents.
   *Lesson: smoke-test the probe's token budget on the actual prompt before a 90-call launch.*
3. **Then 16000 alone was still wrong — the real bug was unpinned reasoning effort.** Each
   member defaults to a different effort (kimi `max`, fable `high`, others `medium`), so the
   panel was **never effort-matched in any arm**, and gemini's thinking was unbounded. Fixing
   the effort both bounds reasoning and makes the quorum a like-for-like comparison. *Lesson:
   when several models behave inconsistently, check whether each has a different default before
   blaming the prompt size.*
4. **I widened the C3 marker once after seeing run 1's outputs** (6/15 → 11/15) and disclosed
   it in Amendment 2 §A2.0 rather than hiding it. I refused to widen it a second time when run
   2c failed C2 — that is the point at which disclosure stops being enough.
5. **The printer iterates futures in submission order, not completion order**, so one slow call
   blocks all output. Cosmetic but it made two runs look stalled. Recorded, not fixed.
6. **`runs/` is gitignored**, so calibration artifacts are not committed — consistent with the
   no-raw-data rule, but the verdict files must be copied deliberately if they need preserving.

**Open / next**
- **Human decision:** another schema pass before the gate, or change the gate's question?
  Recommended: verify a sample of the 199 control findings by reading, absorb into v0.5.0,
  re-seed defects as additions, then re-calibrate.

## Session 9 (cont.) — schema v0.4.0 (Step 3 detail)

**Done**
- Verified all ten calibration-run gaps against the parsed corpus — HDFC Life p25/p32/p41/p347,
  Metropolis p17/p21/p27, Emaar p468/p501/p514/p525/p526/p570/p597/p598.
- Encoded G1–G10 in `docs/schema/v0.4/drhp.py`: nested `subgroup_heading`; `Money.currency` +
  currency-agnostic `SourceUnit` + nullable `value_crore` + a cross-currency validator;
  `FinancialYear.statement_kind`; `list[Financials]` + `ConsolidationBasis`; capital
  commitments; secured/unsecured borrowings; `LitigationAffects` enum with `subsidiary`;
  `RiskQuantification` (replaces `is_quantified`); heading cap 400→1000; `RiskFactor.body`.
- v0.4 lint-clean (uses `StrEnum`); v0.3.0 and all older versions untouched (rule 4).

**Got wrong / flagged**
1. The "8 gaps" count did not match findings §3.3, which held ten.
2. `pytest.raises(Exception)` is lint error B017 → `pydantic.ValidationError`.
3. A quoted `-> "Money"` annotation trips UP037 under `from __future__ import annotations`.
4. `make lint` is already red repo-wide (111 UP042 across frozen schema files); v0.4 avoids
   adding to it by using `StrEnum` in the new file only.

## Session 8 — 2026-11-28 (re-parse finished; text-reuse R5/R6 first pass)

**Goal:** resume after the overnight re-parse, run chapter segmentation over the fresh
parse, and start boilerplate / near-dup detection (the last outstanding P2 step).

**Done**
- Confirmed the re-parse finished cleanly: `1947 ok, 0 errors in 1145.7 min` (~19.1 h);
  all 1,947 dirs have `document.json` + `document.md`. Verified the header fix end-to-end
  on the fresh output: Akums p258 row 0 = full 7-column header, and spot-checked 5 more
  docs across eras (2006–2024) — every table's row 0 is a header, not a data row.
- Deleted the stale `data/parsed.pre-header-fix` fallback (6.4 GB) after the spot-check.
- **Ran chapter segmentation over the fresh parse** (`scripts/12_segment.py` → `data/sections/`):
  1,947 ok, 0 errors, **544 fallback (28%)**, 58,222 sections (29.9/doc), 30.1 s.
- **Built text-reuse primitives** (`src/indcorp/ingest/shingle.py`, 16 tests): Broder
  10-word shingles, stable `h64` (blake2b), bottom-k (KMV) MinHash with the m/k Jaccard
  estimator, exact-normalised-paragraph boilerplate counting. `scripts/13_reuse.py`
  (sketch / neardup / boilerplate; resumable per-doc caches).
- **Full-corpus text-reuse measurement** (`docs/p2/FINDINGS-reuse-2026-11-28.md`):
  * near-dup documents at Jaccard ≥ 0.7: **32 pairs, all same-issuer refilings, 1
    cross-split** (`kronox-lab-sciences` 2023-12-04 train ↔ 2024-01-31 dev, 0.730);
    4 pairs at 1.000, of which 3 look like manifest duplicates (spelling variants).
  * boilerplate (exact match): **28.8% of paragraphs/doc at ≥2-doc recurrence** (9.0% at
    ≥10, 3.0% at ≥50, 1.7% at ≥100); top paragraph in 1,130/1,947 docs (58%).
  * Verified the top boilerplate is real SEBI-mandated language, not noise.
- **Near-identical boilerplate pass** (`scripts/14_boilerplate_minhash.py`): per-paragraph
  10-word-shingle sets, anchor LSH + union-find, representative mode (validated to within
  ~1 pp of exact pairwise). Full corpus: J≥0.7 → **32.0% para / 24.4% word** (≥2 docs),
  12.3% (≥10), 5.1% (≥50); J≥0.5 → 41.7%; J≥0.3 → 52.2%. **Neither reaches R5's
  "60–70%" — the estimate is semantic, not lexical.**
- **R6 down-weighting artifact shipped** (`weights` subcommand): `shingle.para_weight`
  (scalar policy, tested) + a numpy vectorisation pinned to it by
  `tests/test_boilerplate_weights.py`. Emits `data/reuse/doc_weight.json` and
  `data/reuse/weights/<doc_id>.npz` (per paragraph: hash, nwords, spread, weight).
  Policy: spread≤1 → 1.0, spread≥10 → alpha (0.3), linear between; J≥0.7. Result:
  **mean doc weight 0.9135**, 8.1% of words fully down-weighted, 360.1 M → 329.0 M
  tokens (8.6% reduction).
- **123 tests passing (was 97).** Committed `shingle.py` + `13_reuse.py` +
  `14_boilerplate_minhash.py` + tests + docs. Added the undeclared `numpy` dependency
  (was only present transitively via docling) and re-locked.

**Got wrong / flagged**
1. **`head` on a pipeline killed the run before its summary printed.** I piped the ~2-min
   `neardup` through `| head -60`; `head` closing early sent SIGPIPE upstream, so the
   "cross-split pairs" and "closest pairs" summaries were never written. Re-ran with full
   output to a file. *Lesson: capture long-running command output to a file, not through
   `head` — `head` is a truncating consumer.*
2. **Three of my test expectations were wrong, not the module** — I wrote "50% overlap"
   but the construction was Jaccard 1/3, and my example paragraph/table were too short to
   clear `min_chars=100`. *Lesson: verify the oracle and the inputs before asserting.*
3. **First draft of `boilerplate_counts` re-streamed a generator (empty on the second
   pass) and missed per-doc dedup.** Caught in review before it ran. *Lesson: an
   `Iterable` consumed twice is a bug; materialise or dedupe once.*
4. **`typer.Option` in argument defaults trips ruff B008** — the same pre-existing pattern
   as `12_segment.py`/`09_parse_batch.py`; left consistent rather than diverging.
5. **Global-offset bug: I added the *last* doc's flat size instead of the *cumulative*
   sum**, so paragraph offsets into the concatenated shingle array were wrong (off[-1] =
   508k vs the true 9.38M on the 60-doc sample) and the clustering silently read the wrong
   shingles. Caught by the `e - s` uint64-overflow warning before trusting any number.
   *Lesson: a derived array that must be monotonic deserves a monotonicity assert; the
   overflow warning was the tell.*
6. **Full pairwise LSH is ~640M confirmations (one common 10-word shingle appears in
   13,617 paragraphs).** Switched to representative union (O(anchors) = 28.8M) and
   validated the ~1 pp undercount against exact pairwise on a 60-doc subset.
7. **`numpy` was never a declared dependency** — it was only present because docling
   happens to pull it in. Writing a P2 stage on top of it would have made the pipeline
   depend on a transitive import, exactly the class of breakage the stale `bs4` lock
   already caused once. Added it to `pyproject.toml` and re-locked.
8. **First `para_weight` returned `0.30000000000000004` instead of `0.3` at the floor** —
   `1.0 - (1.0 - 0.3) * 1.0` does not land on `alpha` in float. The test caught it; the
   fix is an explicit `spread >= min_docs -> return alpha` branch, not a looser assertion.
   *Lesson: a documented bound the caller may compare with `==` must be returned exactly,
   not computed into.*
9. **A weight floor does not cap exposure, and the summary now says so.** The largest
   template block is 1.0 M tokens (0.28% of the corpus) and is still fed to the model
   902 × 0.3 ≈ 271 effective times. `alpha=0.3` is a *mild* correction. Added
   `exposure_stats()` so the limitation is measured and printed, not hidden behind a
   reassuring "mean weight 0.91".

**Open / next**
- Resolve the kronox cross-split pair (D15) and set a policy for the 0.699 stallion pair.
- A/B the R6 weighting policy at P4 (flat floor vs sublinear vs exposure cap).
- Hand-check the 20 pinned gate docs (see below).

## Session 8 (cont.) — gate selection + corrections

**Goal:** select the 20 stratified documents for the D28 gate.

**Done**
- Wrote `scripts/15_select_gate.py` — deterministic selection (no LLM in the loop) with a
  `verify` command that checks the pinned list against all 12 D28 constraints. Every pick
  carries the evidence that put it in its stratum.
- **Pinned the 20** (`docs/p2/GATE-selection-2026-11-28.md`): 4 unseen (one per sector) +
  16 hand-checked. Verified: 4 financial, 4 OFS, 12 pre-2019, 5 pre-2013, 5 sectors,
  train/dev/test = 13/2/5, 20 unique issuers, 519–934 pp, 2006 → 2025.
- **Built an OFS detector** (3 signals on the first 400 KB): a `(the "Fresh Issue")`
  defined-term veto, explicit statements, and a cover sentence pairing
  `comprises|consisting of` with `offer for sale` and no `fresh issue` in the window.
  Validated on 9 hand-checked documents.
- **Corrected a standing claim:** `docs/status.md` and D28's rationale describe **Studds
  Accessories as "100% OFS"**. Its cover page has a ₹980.00 million fresh issue plus a
  3,939,000-share OFS. It is a mixed offer. The gate's OFS documents are now *detected*,
  not recalled. Correction recorded rather than back-edited (append-only log).
- 123 tests still pass; no test changes needed (selection is a script, not a contract).

**Got wrong / flagged**
1. **Two successive OFS detectors were wrong, each in a different way.** v1 matched
   `consisting of an offer for sale` as a substring and so flagged Crystal Crop and Flair
   Writing — both of which say `CONSISTING OF A FRESH ISSUE OF … AND AN OFFER FOR SALE`.
   v2 checked only the *first* cover-sentence match and still flagged CMR Green, whose
   document has a table row mentioning "offer for sale" *before* the real cover sentence;
   CMR Green has a ₹3,000.00 million fresh issue. The fix was a defined-term veto immune to
   ordering. *Lesson: a substring match on legal prose must be validated against documents
   that should be NEGATIVE, not only ones that should be positive.*
2. **The selection was unstable and I chased it for four iterations.** Each sector-rule fix
   shifted the greedy pick and produced new `unknown` labels, so I kept adding overrides.
   The underlying problem was design, not labels: largest-first picking systematically
   chose real-estate/infra DRHPs (they are the longest — one run gave 8/20 infra). Fixing
   the picker (diversify by least-represented sector) and then **pinning** the result was
   the answer. *Lesson: if a procedure keeps needing patches to converge, stop patching the
   output and fix the procedure — then freeze it.*
3. **Dedupe by `issuer_slug` silently failed** for `emaar-mgf-land-limited` vs
   `draft-prospectus-emaar-mgf-land-limited`, which put the same issuer in the gate three
   times. Only the `one_doc_per_issuer` constraint caught it. *Lesson: a constraint check
   that can fail is worth more than a clean-looking list.*
4. **The unseen clause was machine-touched and I nearly overlooked it.** The OFS detector
   reads 400 KB of every candidate's front matter, including the 4 unseen ones. It reduces
   each to one boolean and surfaces no quote (all 4 are `ofs_only = false`), and no human or
   model has read the content — but the exposure is disclosed in the findings rather than
   left implicit. *Lesson: "never read" needs a precise definition and an audit of every
   automated pass that touches the hidden set.*
5. **`is_roman`-style regex over-reach again:** the services rule matched `edu` inside
   `nuziveedu`, and the infra rule matched `steel|cement`, which belong to manufacturing.
   Fixed with `\bedu\b` and by moving those two terms. Keyword classification will always
   need a curated override table; it now has one, labelled as JUDGEMENT.

**Open / next**
- Run the hand-check on the 16, then the 4 unseen with the schema frozen.

## Session 7 — 2026-11-27 (re-parse launch + chapter segmentation scoping)

**Goal:** execute the deferred re-parse (V1-default + header fix) and start the next P2 step.

**Done**
- Confirmed state: git clean at `fded10e`, 80 tests passing, manifest 2,016 records / 1,947 in corpus.
- Smoke-tested the committed header fix on Akums `2024-02-13` (467pp, 423 tables): p258 now emits the full 7-column header as row 0 (`Particulars | Notes | Six months period ended 30 September 2023 | …`) with `Revenue from operations` as row 1 — the fix works end-to-end. p257's column-merge is the known V1-default model limitation, not the bug.
- Set aside stale `data/parsed` → `data/parsed.pre-header-fix` (6.4 GB fallback).
- **Launched the re-parse** (2026-11-27 ~09:22, PID 24985): `scripts/09_parse_batch.py --workers 4`, all 1,947 docs, output → `data/parsed`, log → `runs/2026-11-27-reparse/parse.log`. Healthy after 2.5 min (5 docs done, GPU 100% / 9.2 GB, 17 GB RAM headroom, swap 0).
- **Scoped chapter segmentation (Schedule VI).** Docling's `##` headings are too noisy (1,316 in Akums — cover-page `LISTING`/`BOOK RUNNING LEAD MANAGERS`/blank-page artefacts, definition terms). But the **Table of Contents is emitted as a table mapping section title → page number** and is the canonical Schedule VI map: Akums ToC shows Sections I–IX (General / Risk Factors / Introduction / About Our Company / Financial Information / Legal / Offer Information / Description of Equity Shares / Other Information) with sub-sections and start pages.

**Chapter segmentation (built this session)**
- Wrote `src/indcorp/ingest/sections.py`: a section map from the parser output. Method is
  three signals — (1) the printed page number is readable from each page's text (present
  on 88.5% of pages, monotonic), giving a direct PDF→printed map with no offset to fit;
  (2) the Table of Contents anchors the chapter order (78% of docs); (3) each anchored
  page's own leading heading names the label, which fixes merged ToC rows. Heading-
  detection fallback when the ToC is unusable, flagged `fallback=True`.
- `scripts/12_segment.py` (CLI, idempotent, atomic writes) + `tests/test_sections.py`
  (17 tests, full suite 80 → **97 passing**).
- **Measured on a random 400-doc sample (396 with >9pp):** ToC found 78%, fallback 27%,
  coverage median 99.2% / mean 98.2%, **title-on-start-page 98.1%**, 0 inverted spans.
  Era behaviour correct: modern SECTION I–IX with chapters rolled up; 2005–08 chapter-only
  (no SECTION labels, `section_roman=None`, honestly). Findings:
  `docs/p2/FINDINGS-sections-2026-11-27.md`.
- **Bugs found and fixed while building:** `[ivxlcdm]+` read "ICICI" as a roman numeral
  (strict roman syntax now rejects it); a definitions table (also full of dot leaders)
  was mistaken for the ToC (score rows by "trails in a page token"); coverage reported
  >100% because spans were summed instead of unioned. Three failing tests turned out to
  be wrong *expectations*, not bugs ("mix" is roman 1009; 2021 is a legal page number;
  a `SECTION II: RISK FACTORS` row is a section key, not a chapter key).
- **Data-quality finding:** ~0.5% of docs (2/400, both 2010) have a corrupt text layer
  (mojibake, `;#23#23…`). Not a segmentation bug; flagged for P3 / a future probe gate.

**Open / next**
- Re-parse completes ~2026-11-28 morning; then spot-check headers across a few docs and delete the pre-header-fix fallback.
- Run `scripts/12_segment.py` over the re-parsed `data/parsed` → `data/sections/` (validation so far ran on `data/parsed.pre-header-fix`).
- Then boilerplate / near-dup detection (R5/R6).

## Session 6 (cont.) — 2026-11-26 (P2 table-fidelity audit)

**Goal:** P2 exit gate — measure table recovery (don't assume). Started after the batch
parse finished (1,947/1,947, 740,472 pages, 0 errors).

**Done**
- Confirmed parse completion + integrity: 1,947 dirs, 0 missing/extra, all `.json`+`.md`.
- **Found and fixed a systematic header-drop bug.** `TableItem.export_to_dataframe()`
  puts the header cells in the pandas *column index*, so `.values` drops the header row —
  every table grid in the corpus lost its header. Fixed via `_grid_from_table()` (rebuild
  from raw `data.table_cells`, keep header, anchor spans). Verified on Akums p258; 3 unit
  tests. **The existing `data/parsed` is now stale and needs one re-parse.**
- **Rendered target pages and measured** (`docs/p2/FINDINGS-table-audit-2026-11-26.md`):
  Akums p257 V1-default merges the Notes column (6 vs 7) and merges the two bottom total
  rows (values concatenated); `do_cell_matching=False` fixes columns but scatters values;
  **TableFormer V2 gives correct full period headers on modern docs** but misses sub-headers
  on 2008 docs and found nothing on one ToC page; the bottom-row merge persists everywhere.
- Documented that `610,923 tables` is inflated by ToC / definition / signature blocks.

**Got wrong / flagged**
1. **Reported "610,923 tables" as if they were financial tables** — they are not; ToC,
   definitions and signature blocks dominate the non-financial share. Count by target type.
2. **The default is already `TableFormerMode.ACCURATE`** — I assumed a fast default caused
   the column merge; it did not. Check the actual default first.
3. **I made a premature model call: "V2 fixes headers."** The first comparison read V2 from
   raw cells but V1 from the *pre-fix export* (which dropped the header) — apples to
   oranges. The accuracy probe (§5, apples-to-apples) shows **V1-default wins 5/7**, and
   the header loss was the export bug, not the model. Lesson: compare variants through the
   *same* extraction path before preferring one.

**Accuracy probe (same day)** — `scripts/11_table_accuracy.py` over 7 tables / 4 docs:
V1-default precision 1.0 and merges 0 on 6/7 (loses only by flattening aadhar p199 to 1x1);
V2 precision 0.12–0.90 with 15–211 merges per table. **Re-parse is V1-default + header fix,
no model switch**, deferred to 2026-11-27 per the human. ~0.2% of tables flatten to 1x1
(≈1.1k tables corpus-wide, large statements); numbers survive in page text → P3 text
fallback.

**Open / next**
- Bounded cell-level accuracy probe (V1-default vs V2, ~12 target tables / 4 docs), then a
  **single** re-parse with the winner + header fix (~19 h). Do not re-parse twice.
- Then chapter segmentation (Schedule VI) + boilerplate/near-dup detection.

## Session 6 — 2026-11-26 (exclusion taxonomy audit; parse still running)

**Goal:** resume while the P2 batch parse runs; execute status next-action #2 —
re-classify the `no_text_layer` bucket post-hoc.

**Done**
- Batch parse health-checked: 1,379/1,947 docs done (~71%), 0 errors, GPU at ~100%. Left
  running untouched.
- **Audited all 20 `no_text_layer` records by rendering them to a contact sheet** and
  looking, not by trusting labels. All 20 are single-page image-only scans; all ancillary
  (10 addendum notices, 3 public notices, 1 issue ad, 1 objects-update, 3 abridged-
  prospectus/app-form scans, 2 addendum scans on bare rows). None is a full offer document.
- **The status note's '~18 should be not_an_offer_document' was wrong — the measured
  number is 5.** The other 15 are legitimate `addendum`/`abridged_prospectus` doc-types that
  happen to be 1-page scans; `no_text_layer` is the correct reason (14 born-digital 1-page
  addenda are already in the corpus, e.g. Aeroflex at 14,706 chars). Re-labelling them
  would call an addendum 'not an offer document' while 90 addenda sit in the corpus.
- Extended `_NOT_OFFER_MARKERS` with 'issue ad' and 'update in the objects' (each matched
  exactly 1 title; 0 false positives on genuine addenda — tested).
- **Relaxed the D30 contract** in `manifest.py`: `absent iff no_text_layer` became
  `absent implies excluded (either reason)`, keeping `no_text_layer implies absent`. A
  public notice can be both a scan and not an offer document; both are now recordable.
- Wrote `scripts/10_reclassify_exclusions.py` (idempotent, dry-run default), backed up the
  manifest, moved the 5. **`no_text_layer` 20->15, `not_an_offer_document` 46->51,
  exclusions still 69, corpus still 1,947, `by_text_layer: absent` still 20.**
- Findings: `docs/p1/FINDINGS-reclassify-2026-11-26.md`. Tests: 73 -> **77 passing**.

**Got wrong / flagged (the error pattern to inherit)**
1. **I nearly executed the status note's '~18' without measuring it.** A 'next action' is a
   hypothesis written by a previous session, not a fact. Checking cost one classifier call
   per record; not checking would have relabelled 15 real doc-types as non-documents.
   *Run the classifier before trusting a plan to reclassify by the classifier.*
2. **I briefly concluded the `addendum` doc_type was contaminated with newspaper ads**
   because 87 of 90 in-corpus addenda carry 'THIS IS A PUBLIC ANNOUNCEMENT ... NOT A
   PROSPECTUS' on page 1. It is a page-1 disclaimer; the documents are substantive (18–364
   pp). Read the whole document's shape, not one disclaimer line.
3. **A number repeated in three docs ('20 `no_text_layer`') was stale as soon as the rule
   under it changed.** Recompute on rule change; do not let a count outlive its definition.

**Open / next**
- Parse still running -> when done: measure table-recovery accuracy, then chapter
  segmentation + boilerplate/near-dup detection (next action #1).
- Note: 3 records are SEBI-labelled 'DRHP' but are 1-page abridged-prospectus scans —
  unfixable from the title (would need OCR, which D30 excludes). Recorded, not guessed.

## Session 5 — 2026-11-25 (crawl completion + corrupt-PDF fix)

**Goal:** resume after an overnight reboot, finish the corpus snapshot, close out D30 at
full-corpus scale.

**Done**
- Found both background jobs dead (reboot ~07:24). Restarted per `docs/p1/RESUME.md`
  (crawl first, then supervisor). The crawl resumed `2010 · 2017 · 2020 · 2021 · 2025`;
  the 16 completed years were skipped via `.done` markers. Manifest was intact (1,829
  records, 0 duplicates, 0 bad lines).
- The queue finished: identity repair (11 blank issuer names fixed, 0 unrepairable),
  retry (62/64 `fetch_failed` recovered — LIC, Zomato, TVS Supply Chain etc.), re-crawl
  of the resume years, final stats. **2 `fetch_failed` remain** (india-exposition-mart
  HTTP 404; pristine-logistics transport) — recorded, not lost.
- **D30 at full-corpus scale: 20 `no_text_layer`, all 1-page ancillary filings.**
  doc_type: 10 addenda, 8 drhp-typed (4 public-notice/ads, 1 "addendum", 1 "update in
  the objects of the issue", 2 bare 1-page notices), 2 abridged prospectuses. Zero
  scanned DRHPs — a corpus DRHP is 100–600 pages. D30's "no scanned *offer document*"
  holds.
- **Found and fixed the corrupt-page-tree crash.** The 2010 re-crawl died (rc=1) on
  `prakash-steelage-limited_2010-03-25` — a 290-page born-digital DRHP whose page tree
  cycles (`FzErrorFormat: cycle in page tree`) after page 5. `probe_pdf` iterated pages
  without catching it, so the whole year died mid-crawl and the PDF was orphaned on
  disk. Fixed in `4b79025`: the probe catches the mid-walk error, records
  `pdf_corrupt:read N/M pages`, returns `text_layer=unknown`, and both `fetch`/`retry`
  exclude it as `UNREADABLE` (corrupt structure, not a scan). Re-crawled 2010 to rc=0:
  recovered Jan (11) and Feb (5) docs and recorded Prakash Steelage as excluded.
- Final corpus: **2,016 records, 1,947 in corpus, 69 excluded (3.4%), 11.6 GB, all 21
  years (2005–2025) marked `.done`.** 73 tests passing (was 33 at session 2).
- **D29 verified.** The DRHP sub-listing holds 2,292 rows (2004-06-08 → 2026-11-25):
  2,026 in the 2005–2025 window + 233 × 2026 + 33 × 2004. No coverage hole; the
  in-window count clears ~2,000.
- **P2 parser built and verified.** `src/indcorp/ingest/parse.py` (Docling, do_ocr=False,
  D30) → markdown + page-provenance text + 2D tables; `scripts/08_parse.py` (single doc)
  + `scripts/09_parse_batch.py` (parallel, idempotent). Verified on JSW p350: all 6 rows
  + 3 totals correct, only the rotated header labels garble.
- **Full batch parse launched** (4 workers; see "Next actions"). First tried 6 workers —
  over-committed RAM (got wrong 3). Throughput ~9.8 pages/s, GPU-bound.

**Got wrong / flagged (the error pattern to inherit)**
1. I narrated the 18 no_text_layer records by paraphrase ("10 addenda, 1
   corrigendum-like") before quoting the `doc_type` field — the correct split was 9/7/2.
   Lesson: quote the field, don't re-narrate it.
2. The 2010 crash was invisible as "the year just stopped". A traceback buried mid-log
   is still a bug report: an exception in `probe_pdf` is a result that must be recorded,
   never a reason to silently leave a year incomplete. The missing `.done` marker was
   the tell — trust the markers, not "it looked finished".
3. **Docling's per-worker memory is ~10 GB, not 1-2 GB.** The first batch launch used 6
   workers on a 62 GB box and hit swap (7 GB) within minutes; each worker's RSS climbed
   to 7-11 GB. Restarted at 4 workers (~10 GB each, ~20 GB headroom, no swap growth).
   Lesson: measure a pipeline step's memory at n=1 before scaling the worker count.
4. **I called the 4090 "idle" after checking `onnxruntime`'s providers — wrong.** Docling
   has two backends: the layout model runs on onnxruntime (CPU, no CUDA provider), but
   the *table-structure model runs on torch*, which auto-detected CUDA. `nvidia-smi`
   shows the 4090 at 100% util with all 4 workers' table models resident (~10.4 GB) —
   the GPU is the bottleneck, not the CPU. Lesson: when judging whether a pipeline uses
   the GPU, check every model's backend, not one library's providers.

**Open / next**
- Wait for the batch parse, then **measure table-recovery accuracy** (don't assume),
  then chapter segmentation (Schedule VI) + boilerplate / near-dup detection.
- Re-classify the `no_text_layer` bucket post-hoc (title-filter gap), now safe since no
  crawl is live.
- D29 reconciliation — done same session (see above).
- If full-corpus re-parsing becomes recurring: benchmark `cuda_use_flash_attention2=True`
  on the 4090 (got wrong 4).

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
- Full 2005–2025 crawl (multi-hour, resumable); one `fetch_failed` left to retry.

## Session 4 — 2026-11-21 (part 2b: the rest of the crawl)

**Goal:** extend the crawl across eras after the first 35 documents.

**Done**
- Crawled 13 narrow date windows. Final: **98 records, 93 in corpus, 5 excluded
  (4 `not_an_offer_document`, 1 `fetch_failed`), 35,792 pages, 581 MB**, spanning
  2007 → 2025. Polycab (2018) fetched on retry.
- **D30 verdict at n=93: no scanned DRHP.** 91 `born_digital`, 2 `partial`, 0 `absent`.
  Text layers hold back to 2007-12-26.
- **Discovery that changes D30's framing:** four rows in the DRHP sub-listing are
  *single-page scans* — corrigenda and a public announcement. They were typed `drhp`,
  downloaded, and excluded as `no_text_layer`, which mistyped them and inflated the
  exclusion rate into looking like a scanning problem. Now recognised by title
  (`_out_of_scope_reason`), recorded as `not_an_offer_document`, and **not downloaded at
  all**. So the accurate claim is "no scanned *offer document* found", not "the archive is
  all digital".
- Pruned 3 mistyped records and re-crawled the affected windows (2010–2011, 2014–2015,
  2016–2017) to verify the fix live. Pruned doc_ids: `corrigendum-to-a-team-edutech-limited`
  (2011-12-22), `gvr-infra-projects-limited-public-announcement` (2015-11-20),
  `srei-equipment-finance-limited-corrigendum…` (2017-12-12).
- `partial` earned its place: `wog-technologies-limited` (2025) has 18 text-free pages of
  504 — a scanned annexure inside a digital DRHP, and the natural first test if the OCR
  fallback is ever revisited.
- 56 tests (was 53).

**Got wrong / flagged (the error pattern to inherit)**
1. **A silent run is not an empty window.** The first 2024–2025 crawl printed nothing and I
   nearly recorded "no filings in that window". Re-running printed four documents; the
   output had been swallowed and the run had actually succeeded. Assert on what a run
   *produced*, never on what it printed — the mirror image of the zero-records bug.
2. **Type classification was doing hidden work.** `_infer_doc_type` fell through to the
   sub-listing's base type, so anything in the DRHP list became a DRHP. Corrigenda and
   announcements are not offer documents, and treating them as such distorted the one
   number (the exclusion rate) that D30 is judged by. A classifier fallback that silently
   guesses is worse than one that returns UNKNOWN.
3. **Year coverage is not completeness.** Twelve windows × 8 documents is a stratified
   sample, not the archive. I have to keep saying this: 98 records does not answer D29.

**Open / next**
- Full crawl, no `--limit` (~2,290 rows, multi-hour, resumable).
- Retry `mtar-technologies-limited_2020-12-21` (`fetch_failed`).
- Then P2: Docling parse, with `wog-technologies` and the Aarvee addendum as known cases.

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

## Session 8 (cont.) — D31 calibration: void, but it found 8 real schema gaps

**Goal:** calibrate the 5-model panel (D31 binding 2) before running the 20-document gate.

**Done**
- Built `scripts/16_schema_gate.py` + froze `docs/p3/GATE-preregistration-2026-11-28.md`
  *before* the first call: panel, 4 seeded variants, per-defect probe documents, the prompt
  verbatim, thresholds (C1–C3 ≥ 12/15 detected; C4 ≤ 3/15).
- Run 1: 62/90 completed, $7.97. **VOID** — 28 × HTTP 402 left C4/financials at 2/15 and
  C4/objects at 1/15, below the pre-registered denominator. The panel therefore has no
  authority and the 20-document gate cannot run.
- **Detection works where it completed:** C1 (invented `RiskFactor.severity`) **15/15**,
  C2 (destroyed `source_unit`/`source_value`) **14/15**. C3 marker scored 6/15 although
  14/15 flagged *something* — a marker-vocabulary artefact, recorded unresolved rather than
  retro-fitted.
- **The intact v0.3.0 control produced 42 findings.** Convergent + verbatim-verified gaps:
  nested `RiskFactor.group_heading` (4/4 families; HDFC Life prints `INTERNAL RISKS` →
  `Risks Related to Our Business`), INR-only `SourceUnit` vs `AED 5.97 million` /
  `MUR 0.79 million` (Metropolis), insurer two-primary-statement `FinancialYear`, no
  consolidated/standalone dimension, capital commitments, secured/unsecured borrowings,
  `LitigationCase.affects` lacking `subsidiary`, `is_quantified` losing the data.
- Blocked on the provider, measured precisely: allowance ≈ **$0.02/request**
  (2k prompt + 1k output → 200; 4k + 2k → 402) while the key holds $242/$250. `workers` 5→1
  and `Retry-After` honouring both failed (the latter livelocked: failed attempts re-reserve).

**Got wrong / flagged**
1. **My C4 criterion was invalid by construction.** "The control must produce ≤3 findings"
   assumes the schema is adequate — the exact property under test. A calibration cannot
   assume its own conclusion. Corrected to a paired-delta marker test, and the correction is
   disclosed as a post-hoc amendment in pre-registration Amendment 1, not passed off as
   pre-registered. *Lesson: a control condition must be something the manipulation can move,
   not a property you hope holds.*
2. **My first prompt design could not have passed C1.** Asking only "can the schema represent
   what the document discloses?" cannot detect an *extra* invented field, because nothing is
   unrepresented. Caught before running, and fixed by adding direction (B) "unsupported
   field". *Lesson: check that the seeded defect is detectable through the question asked,
   before spending on the run.*
3. **C3's seeded defect is undetectable in a 100%-OFS filing** (no proceeds to allocate).
   Probing HDFC Life / Metropolis for C3 would have measured the document, not the panel.
   Probes are now per-defect. *Lesson: a negative test needs a positive-case document.*
4. **I spent four runs fighting the throttle before measuring it.** Workers, Retry-After,
   subschema scoping, cheaper models — all tried before taking the size ladder that answered
   it in one table. *Lesson: measure the constraint before engineering around it.*
5. **`max_tokens=2000` silently produced empty content** on reasoning models that spent 3,759
   tokens thinking. Same failure as session 2 with a different cause; the tell was
   `completion_tokens` at the cap with empty `content`.

**Open / next**
- Unblock the provider (credits, or re-pre-register an open-weight panel on HF Inference
  Providers — `HF_TOKEN` is set; DeepSeek must stay excluded).
- Write v0.4.0 from the 8 gaps, verify each, then re-gate v0.4.0 against v0.3.0.
