# AGENTS.md — operating contract for `munim`

**Read `docs/status.md` first, then this file, then `docs/roadmap.md`.**

- `docs/status.md` — where we are and what is next. Rewritten every session; its log is
  append-only. Start here so you do not redo finished work.
- this file — the rules that do not change.
- `docs/roadmap.md` — every locked decision (D1–D26), open items, risk register, kill
  criteria. If you are about to do something that contradicts it, either stop or update
  it deliberately. Do not silently diverge.

## Session hygiene

- At the end of every session: rewrite the top of `docs/status.md`, append a dated log
  entry, and record anything you got **wrong** — the error pattern is the most useful
  thing the next session can inherit.
- Every factual claim about a document carries a page number and a verbatim quote, and
  is labelled `OBSERVED` / `DERIVED` / `JUDGEMENT`. Never let a judgement wear an
  observation's clothes.
- Structural numbers come from `make probe DOC=...`, not from prose.

## What this project is

An open, domain-adapted 8B language model that maps Indian corporate filings (DRHPs)
into validated, provenance-tagged JSON. Two passes: per-section extraction, then
trained cross-chapter reconciliation. Plus `munim-bench`, an open benchmark.

Not a chatbot. Not a RAG app. Schema extraction is the product (D7).

## Non-negotiables

1. **Eval-first (D6).** No checkpoint ships without running the frozen harness. Every
   result is recorded with its schema version, git SHA, config hash, and exact command.
2. **Reference labels are teacher-produced, and that provenance is disclosed (D33).**
   The reference standard is a frontier teacher's extraction, not human gold. A human
   spot-check on a sample measures the teacher's error rate, which is reported with every
   agreement metric. Never re-derive the reference from the student's own output — that is
   the circularity this rule exists to prevent.
3. **Test set is frozen.** `train ≤ 2023-12-31`, `dev = 2024 H1`, `test = 2024-07-01 →
   2025-12-31`. Evaluate test **once** per release candidate. Never tune against it.
4. **Schema is versioned.** Changing the schema invalidates comparisons. Bump the
   version and record it with every metric. Never mutate a released schema in place.
5. **Sourcing is first-hand (D4).** SEBI, BSE, NSE, issuer and lead-manager sites only.
   **Never** aggregators (Chittorgarh, Prime Database, Trendlyne, IPO Central) — their
   ToS likely prohibit redistribution and they re-host copyrighted text.
6. **No raw data in git.** `data/` is gitignored. Every document is referenced through
   the manifest, with SHA-256, source URL, and retrieval timestamp.
7. **Hash what you ship, ship what you hash.** Corpus files are identified by
   SHA-256 — of the *source PDF*, never of parsed text.
8. **PII.** Redact promoter PAN and passport numbers in any released artefact. DPDP
   2023 s.3(c)(ii)(B) exempts this data (it is published under legal obligation), so
   this is fraud-risk hygiene, not legal cover — but do it anyway.
9. **Provenance is mandatory.** Every extracted leaf gets an `evidence` entry with a
   verbatim `quote`. A span with no quote is worthless.
10. **Absent ≠ null.** A field the document does not disclose goes in
    `disclosure_gaps`, never as a plausible-looking invented value.

## Engineering conventions

- Python 3.11+, `uv` for env, `ruff` for lint/format, `pytest` for tests.
- Pydantic v2 for every data contract. Use `model_config = ConfigDict(extra="forbid")`.
- `Decimal` for money, never `float`. Canonical unit is **INR crore**; preserve
  `source_unit` and `source_value` always (see `docs/schema/v0/drhp.py`).
- Fetch politely: rate-limit per host, respect `robots.txt`, cache to disk, retry with
  backoff. NSE has aggressive anti-bot. This matters — we are a guest.
- No `Union` types or `Any` in payload schemas; it degrades constrained decoding.
- **Never hardcode model names** (D24). Teacher/model selection is data-driven at P3
  via the Artificial Analysis API/MCP. Snapshot numbers into the ADR.
- Logs and run artefacts go to `runs/<date>-<slug>/`, not the repo root.
- If a script is not reproducible from the manifest, it is not done.

## Publishing contract (P7)

- HF org handle: **`munim-lm`** (see `docs/roadmap.md` §11 for the trademark caveat —
  do not use logo/brand styling, keep the name descriptive).
- Model repos: `munim-lm/munim-8b-cpt`, `munim-lm/munim-8b` and successors.
- Benchmark: `munim-lm/munim-bench`.
- `hf/` in this repo mirrors the Hub layout. Publishing is assembled from it by a
  script — never hand-edited on the Hub.
- Licences: code Apache-2.0 · weights Apache-2.0 · annotations CC-BY-4.0.
- Every card must declare teacher lineage, including whether the distillation teacher
  shares the student's base family.
- Publish a takedown contact and policy with the dataset.

## Status

- P0 complete. P1 (corpus snapshot) approved and scaffolded here. P3 schema v0 is a
  draft at `docs/schema/v0/drhp.py` and has **not** been reviewed yet — do not build
  on it as if it were stable.
- The source adapters in `src/indcorp/ingest/sources.py` are **unverified stubs**.
  Confirm the real page/API shapes before trusting them.
