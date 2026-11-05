# Status — read this first

Last updated: **2026-11-05**, end of session 1.

This is the resumption point. `AGENTS.md` holds the rules, `docs/roadmap.md` holds the
*why* (decisions D1–D24), this file holds *where we are and what is next*.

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

**P0 complete. P1 scaffolded. P3 schema at v0.1, one revision (v0.2) pending.**

Everything is planning and scaffolding — no model training has started, and nothing has
been published. There is no corpus yet, only three sample documents.

| Phase | State |
|---|---|
| P0 Planning | **done** — D1–D24 |
| P1 Corpus snapshot | **scaffolded, not run.** `fetch.py` + `manifest.py` + `verify.py` work; source adapters are deliberate stubs awaiting live verification |
| P2 Parsing | not started. Ingestion VLM not chosen (O22) |
| P3 Schema | v0.0.0 → v0.1.0 written, 18 contract tests passing. **v0.2 required** |
| P3 Gold set / baselines | not started |
| P4–P7 | not started |

## What exists

```
docs/status.md                          <- you are here
docs/roadmap.md                         D1–D24, open items, risks, kill criteria
docs/schema/README.md                   versioning rules
docs/schema/v0/drhp.py                  superseded draft + the 6 REVIEW questions
docs/schema/v0/FINDINGS-jsw-cement.md   W1–W11 decisions, page-by-page walkthrough
docs/schema/v0.1/drhp.py                current contract, 13 checks
docs/schema/v0.1/FINDINGS-batch2.md     C1–C5 corrections, N1–N4 findings, claims ledger
src/indcorp/ingest/{fetch,manifest,sources}.py
scripts/{01_snapshot,02_verify,03_probe}.py
tests/                                  18 passing
data/samples/                           3 RHPs + extracted text (gitignored)
```

## Next actions, in order

1. **Write schema v0.2** — six changes listed at the end of
   `FINDINGS-batch2.md`. Small, mechanical, tests already cover most of it.
2. **Build the cross-check harness** (`scripts/04_crosscheck.py`, D25) — see below.
   Needs `.env` keys from the human.
3. **Re-run the claims ledger through cross-checkers** and record agreement.
4. **Pick the ingestion VLM** (O22) — benchmark Docling / Qwen2.5-VL / olmOCR on 10
   table-heavy pages, including the rotated-header table at `JSW_Cement_RHP.pdf` p350.
5. **Only then** start P1 for real (adapters → manifest → snapshot).

## Needs the human

- `.env` with at least two provider keys (`.env.example` is ready).
- Decision on how many documents the P2 parse must clear before the schema can be
  called v1 — currently "20 documents" per roadmap P2, which is my number, not yours.

## Do not treat as settled

- **C1 (risk taxonomy) is judged from n=3.** The claim that risk-factor grouping is
  issuer-specific could be wrong; three documents cannot establish a corpus-wide fact.
  Same applies to every "ALWAYS/computable" claim in `CHECK_SPEC`.
- Nothing is v1. `SCHEMA_VERSION = "0.1.0"` and it means it.
- `docs/roadmap.md` §2 token estimate (~545k/document) comes from three documents.

---

# Session log (newest first)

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
