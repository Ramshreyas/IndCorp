# munim

An open, domain-adapted language model for Indian corporate filings.

`munim` (मुनीम) reads a Draft Red Herring Prospectus and returns validated,
provenance-tagged JSON — not a chat reply. It extracts across the whole document, then
**reconciles** figures that must agree between chapters, and is explicit about what a
filing does not disclose.

> Status: pre-release. Planning complete; corpus acquisition and schema review in
> progress. See [`docs/roadmap.md`](docs/roadmap.md) for the full plan and
> [`AGENTS.md`](AGENTS.md) for the operating contract.

## Why

Indian corporate disclosure is a large, English-language, under-served corpus. DRHPs
are 300–600 pages of dense regulatory prose with hard internal constraints: the use of
proceeds in the summary chapter must equal the table in the objects chapter, which
must equal the fresh-issue size in the capital structure. Generic extraction tools
flatten that structure; a full document does not fit in any practical context window.

`munim` is built around three things instead:

1. **Schema-native** — a typed contract, not free text.
2. **Provenance-tagged** — every value carries a page, a character span and a verbatim
   quote, so an analyst can verify it.
3. **Reconciliation-trained** — agreement between chapters is an explicitly trained
   second pass, not a retrieval accident.

## Planned release

| Artefact | What |
|---|---|
| `munim-8b` | 8B model, 8-bit-friendly, self-hosted on a single 24 GB GPU |
| `munim-bench` | Open benchmark for Indian corporate filings, human gold, reported IAA |
| Corpus | Hash-pinned DRHP archive + parsed text + spans, with a takedown policy |
| Space | Schema-constrained demo on HF ZeroGPU |

Everything is released openly: code, weights, annotations, evaluation, manifests.

## Layout

```
docs/            roadmap, decisions, schema
  roadmap.md       <- read this first
  schema/v0/       extraction contract (draft)
src/indcorp/     ingest · schema · data · train · eval · serve
scripts/         numbered, reproducible pipeline steps
hf/              mirrors the Hub layout; publishing is a build step
```

## Quickstart

```bash
make setup     # uv sync + pre-commit
make test
python scripts/01_snapshot.py --help
```

## Licensing

Code Apache-2.0 · weights Apache-2.0 · annotations CC-BY-4.0.
Source filings are public documents; see `docs/roadmap.md` §8 for the legal basis.
