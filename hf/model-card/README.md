# munim-8b — model card (DRAFT, not yet published)

<!-- This file is the source of truth. Publishing copies it to
     hf.co/munim-lm/munim-8b. Never hand-edit on the Hub. -->

---
language:
  - en
license: apache-2.0
library_name: transformers
base_model: TBD  # pinned at P4; record exact revision
pipeline_tag: text-generation
tags:
  - indian-corporate-filings
  - drhp
  - structured-extraction
  - ind-as
  - sebi
  - financial-nlp
---

## What this is

`munim-8b` maps Indian corporate filings — Draft Red Herring Prospectuses — into a
validated, provenance-tagged JSON object. Two passes: per-section extraction, then a
trained cross-chapter reconciliation pass.

Not a chatbot. Not a RAG wrapper (see Limitations).

## Status

**Not released.** This card is a placeholder that pins the required fields.

## TODO before publish

- [ ] Base model + exact revision
- [ ] Training data description + corpus manifest hash
- [ ] **Teacher lineage** — which teachers, and whether the distillation teacher
      shares the student's base family (AGENTS.md publishing contract)
- [ ] Benchmark table vs. base zero-shot, base + tuned RAG, frontier + tuned RAG
- [ ] Ablations: CPT on/off, constrained decoding on/off
- [ ] Reconciliation check pass rates per `CheckId`
- [ ] Span / provenance accuracy
- [ ] Cost per document and latency on a single 24 GB GPU
- [ ] Schema version this checkpoint was trained against
- [ ] Licence, takedown contact, suggested citation
