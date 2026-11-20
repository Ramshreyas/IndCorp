# Cross-check run — 2026-11-19

First D25 run over the machine-readable claims ledger (`docs/schema/claims.jsonl`),
using three independent open-weight verifiers via Hugging Face Inference Providers.

## Run metadata

| Field | Value |
|---|---|
| Run id | `20261119T111233Z` |
| Git SHA | `119b549` |
| Schema version | `0.2.0` (claims are document facts, not schema) |
| Verifiers | `deepseek-ai/DeepSeek-V4.1-Flash-1017`, `zai-org/GLM-5.3`, `moonshotai/Kimi-K2.5` |
| Route | `auto` (OpenRouter balanced routing) |
| `max_tokens` / `reasoning_effort` | 2048 / `low` |
| Config hash | `b2c12f661960b360` |
| Command | `scripts/04_crosscheck.py docs/schema/claims.jsonl` |
| Artefacts | `runs/crosscheck/20261119T111233Z/` (config, requests, summary) |

## Harness fix required before this run

The first attempt used `max_tokens=256` and no `reasoning_effort`. The reasoning
models (GLM-5.3, DeepSeek V4.1 Flash) spent the whole budget on chain-of-thought and
returned `content: null` with `finish_reason: "length"` — so 5/24 verdicts were
unparseable. Fix: `max_tokens=2048` and `reasoning_effort="low"`, plus a fallback that
reads `message.reasoning` when `content` is null. Re-run produced **0 errors, 0
unparseable** across 24 calls. This is the error pattern to remember: **reasoning
models need a real token budget even for a one-line verdict.**

## Results (8 checkable claims × 3 verifiers)

| Claim | DeepSeek | GLM | Kimi | State |
|---|---|---|---|---|
| 2 — D1 has three risk-group headings at p46/94/100 | insufficient | insufficient | supported | **DISAGREE** |
| 3 — D2 has two risk-group headings at p71/74 | insufficient | insufficient | insufficient | AGREE (insufficient) |
| 7 — D1 states a fixed fresh-issue ceiling of ₹16,000m | insufficient | supported | insufficient | **DISAGREE** |
| 8 — D2 states fresh-issue count with `[●]` amount | supported | supported | supported | AGREE |
| 9 — D3 is 100% OFS, no proceeds | supported | supported | supported | AGREE |
| 10 — D2 objects are capital augmentation, no amounts | insufficient | supported | supported | **DISAGREE** |
| 12 — D3 industry data is issuer-commissioned | supported | supported | supported | AGREE |
| 13 — D1 risk chapter disclaims quantification | supported | supported | supported | AGREE |

**Zero `contradicted` verdicts.** No claim was rejected by any model. The three
disagreements are all `supported` vs `insufficient`, and the reasons show the same
root cause: **the claim asserts more than the verbatim quote contains.**

## Root cause of the three disagreements

The verifiers were precise, not wrong:

- **Claims 2 & 3** bundle *headings* (in the quote) with *page numbers* (not in the
  quote). DeepSeek: "does not establish that they appear at pages 46, 94, and 100."
- **Claim 7** says "fresh-issue ceiling"; the quote says only "aggregating up to
  ₹16,000.00 million" with no "fresh issue" qualifier.
- **Claim 10** asserts *absence* of amounts; a quote cannot prove an absence.

This is a claims-ledger precision problem, not an evidence problem. The fix is to make
each checkable claim assert exactly what its quote shows, and demote page-location and
absence assertions to human/probe verification (or to claims that carry their own
page-stamped evidence).

## Next action

Tighten claims 2, 3, 7, 10 (split heading-exists from page-number; drop or qualify the
"fresh issue" and "no amounts" assertions), then re-run. Claims 8, 9, 12, 13 already
pass unanimously and need no change.

---

## Re-run after tightening — run `20261119T131509Z`

Claims 2, 3, 7, 10 were rewritten so each checkable claim asserts exactly what its
verbatim quote shows (page-location and absence assertions moved to `note`). Config
hash `90aad26c20f2b607`, git SHA `119b549`, same three verifiers.

Result: **8/8 checkable claims `supported` 3/3 — unanimous, 0 errors, 0 unparseable.**
All three disagreement rows from the first run resolved. No claim in the ledger was
contradicted by any verifier in either run.

This closes the D25 check of the 14-row ledger: 8 rows machine-verified unanimous,
6 rows (absence/DERIVED/JUDGEMENT) remain human-verified by design. Artefacts:
`runs/crosscheck/20261119T131509Z/`.
