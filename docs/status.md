# Status — read this first

Last updated: **2026-11-19**, end of session 2.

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

**P0 complete. P1 scaffolded. P3 schema at v0.3.0 — share-count fields added to `Offer`, still not v1.**

Everything is planning and scaffolding — no model training has started, and nothing has
been published. There is no corpus yet, only three sample documents.

| Phase | State |
|---|---|
| P0 Planning | **done** — D1–D24 |
| P1 Corpus snapshot | **scaffolded, not run.** `fetch.py` + `manifest.py` + `verify.py` work; source adapters are deliberate stubs awaiting live verification |
| P2 Parsing | not started. Ingestion VLM not chosen (O22) |
| P3 Schema | v0.0.0 → v0.1.0 → v0.2.0 → **v0.3.0** written, 26 tests passing. Still not v1 — convergence criterion not met |
| P3 Gold set / baselines | not started |
| P4–P7 | not started |

## What exists

```
docs/status.md                          <- you are here
docs/roadmap.md                         D1–D24, open items, risks, kill criteria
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
src/indcorp/ingest/{fetch,manifest,sources}.py
scripts/{01_snapshot,02_verify,03_probe,04_crosscheck}.py
tests/                                  26 passing
data/samples/                           3 RHPs + extracted text (gitignored)
```

## Next actions, in order

1. **Pick the ingestion VLM** (O22) — benchmark Docling / Qwen2.5-VL / olmOCR on 10
   table-heavy pages, including the rotated-header table at `JSW_Cement_RHP.pdf` p350.
2. **Only then** start P1 for real (adapters → manifest → snapshot).

## Needs the human

- `HF_TOKEN` in `.env` (one token is enough; needs the "Inference Providers"
  permission). Closed-model keys (Anthropic/OpenAI/Google) are optional and only
  matter at P5, not for cross-checking.
- Decision on how many documents the P2 parse must clear before the schema can be
  called v1 — currently "20 documents" per roadmap P2, which is my number, not yours.

## Do not treat as settled

- **C1 (risk taxonomy) is judged from n=3.** The claim that risk-factor grouping is
  issuer-specific could be wrong; three documents cannot establish a corpus-wide fact.
  Same applies to every "ALWAYS/computable" claim in `CHECK_SPEC`.
- Nothing is v1. `SCHEMA_VERSION = "0.3.0"` and it means it. The promotion bar is
  convergence: a new, unread, stratified document must force zero schema changes.
- `docs/roadmap.md` §2 token estimate (~545k/document) comes from three documents.

---

# Session log (newest first)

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
