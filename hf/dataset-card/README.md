# munim-bench — dataset card (DRAFT, not yet published)

<!-- Source of truth. Publishing copies to hf.co/datasets/munim-lm/munim-bench. -->

---
language:
  - en
license: cc-by-4.0
task_categories:
  - text-generation
  - structured-output
tags:
  - indian-corporate-filings
  - drhp
  - sebi
  - benchmark
---

## What this is

A human-annotated benchmark for extracting structured data from Indian IPO
Draft Red Herring Prospectuses, with span-level provenance.

## Task types (D17)

1. Section-level extraction
2. Full-document assembly
3. **Cross-chapter reconciliation**
4. **Absent-field detection** — the document doesn't disclose it; say so
5. Table extraction
6. Temporal generalisation (2024-07-01 → 2025-12-31 holdout)

## Required disclosures

- [ ] Document count, by year and sector
- [ ] Annotator count and reported **inter-annotator agreement** (required — no release
      without it)
- [ ] Boilerplate share of the corpus (roadmap R5) — we intend to report this
- [ ] Split provenance: `train ≤ 2023-12-31`, `dev = 2024 H1`,
      `test = 2024-07-01 → 2025-12-31`
- [ ] Source document licensing and redistribution basis (roadmap §8, D18)
- [ ] Takedown contact and policy
- [ ] Datasheet (Gebru et al. format)

## Gold-label rule

Gold labels are human-produced. Nothing in this dataset is derived from teacher-model
output — deriving gold from a teacher makes evaluation circular (AGENTS.md rule 2).
