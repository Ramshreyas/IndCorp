# Findings — ingestion VLM benchmark (O22) — 2026-11-20

Resolves roadmap O22: **choose the ingestion VLM** (D12) by benchmarking the three
candidates — **Docling**, **Qwen2.5-VL-72B**, and **olmOCR-2-7B** — on 10 table-heavy
RHP pages, including the rotated-header table at `JSW_Cement_RHP.pdf` p350.

## Verdict (read this first)

**Docling is the P2 primary parser for born-digital RHPs.** It matched the 72B VLM
on numeric fidelity (zero hallucinated digits), recovered the rotated-header table,
and is free, local, deterministic and needs no serving stack. The vision path is
retained **only as an OCR fallback** for pages whose text layer is absent or broken
(pre-2010 scans, image-only pages) — that path was *not* exercised by this benchmark
(all three sample documents are born-digital). This is consistent with D12, which
listed Docling as one of the "VLM class" candidates, and with D19 (cost), which
favours the zero-cost tool.

## Method

- **Pages.** 10 pages, stratified by table type across the three sample RHPs:

  | Page | Table type |
  |---|---|
  | JSW p350 | rotated-header shareholding pattern (landscape) — the O22 hard case |
  | JSW p352 | brief financial highlights (restated financials) |
  | JSW p169 | borrowings — lender/nature |
  | JSW p441 | notes to restated consolidated financials (14-col PP&E) |
  | JSW p628 | BRLM price information of past issues |
  | Laxmi p091 | equity share allotment history (capital structure) |
  | Laxmi p234 | selling-shareholder guarantees |
  | Laxmi p325 | PP&E note (restated financials) |
  | Studds p269 | restated consolidated P&L |
  | Studds p494 | list of allottees |

  Page ids are 1-indexed PDF page numbers; each was rendered to PNG at 2.5× zoom and
  also exported as a single-page PDF. Manifest: `runs/2026-11-20-vlm-bench/pages/manifest.json`.

- **Ground truth.** The born-digital PDF text layer (these are digitally-generated
  SEBI filings, not scans), which is authoritative for *what* numbers appear on a page.
  Two metrics:
  - **recall** — share of text-layer numbers present in the tool output (normalised by
    stripping commas; HTML tags stripped so `colspan="3"` attributes are not counted).
  - **spurious** — numbers in the output that are **not** anywhere in the text layer.
    A hard hallucination (or, for note markers, a transcription the text layer lacks).

- **Tools.** Docling 2.x (local library, runs on the single-page PDF), Qwen2.5-VL-72B
  via HF Inference Providers (image input, `temperature=0`), olmOCR-2-7B-1025-FP8 via
  the `olmocr` toolkit on a local vLLM server. Runner: `scripts/05_vlm_bench.py`,
  evaluation: `scripts/06_vlm_eval.py`.

## Results

| Tool | Spurious numbers (10 pages) | Failed/empty pages | p350 rotated header | Output format |
|---|---|---|---|---|
| Docling | **0** | 0 | all 6 rows + 3 totals correct; rotated header *labels* garbled | markdown pipe tables |
| Qwen2.5-VL-72B | **0** | 0 | all 6 rows + 3 totals correct; header labels clean | markdown pipe tables |
| olmOCR-2-7B | **6** (2 financial + 4 note markers) | **1** (JSW p441, empty) | data correct; header as HTML with one mislabel | HTML tables |

Numeric recall was ≥0.929 for all three tools on every page (the only missed value
on p350 for all three is the printed page number `346`, which is page furniture).
There is no meaningful recall gap between the three tools; the differentiators are
**spurious output, the p441 failure, output format, and cost**.

### Spurious numbers (OBSERVED)

`0` for Docling and Qwen on all 10 pages. olmOCR emitted numbers absent from the
authoritative text layer:

- **JSW p350**: none (the earlier `3` was a `colspan` attribute — metric artifact, fixed).
- **Laxmi p325**: `0.58` (parenthesised in a table cell — a financial value the text
  layer does not contain), plus `1.9`, `2`, `3`, `4` (note-reference markers; the text
  layer carries `1.9` only as a substring of `1.93`).
- **Studds p269**: `0.92` (financial value the text layer does not contain).

DERIVED: the `0.58` and `0.92` are hallucinated financial values (they appear inside
table cells in value position and match no text-layer number); the `1.9/2/3/4` are
note-marker transcriptions the born-digital layer encodes differently. JUDGEMENT:
for a schema-extraction product where a hallucinated number is the worst failure mode
(AGENTS.md rule 10), olmOCR's behaviour is disqualifying *relative to* the other two
on this evidence.

### The p441 empty-output failure (OBSERVED)

`olmocr` logged `No document text for …/JSW_Cement_RHP_p441.pdf` and wrote no output.
The single-page PDF is valid (1 page, landscape 842×596, 3,118 text chars, renders
non-blank), so this is a model/render failure, not an extraction bug. p441 is the
widest table in the set (14-column PP&E note); olmOCR renders pages at a 1024px
longest edge, which compresses such a table. Docling and Qwen both extracted p441
(recall 0.995 / 0.973, 0 spurious).

### Rotated-header table (JSW p350)

All three tools recovered the six row labels `(A)…(C2), Total` and the three checkable
totals `57,597 / 295,000,000 / 294,155,932`. Differences:

- Docling: correct column→value association, but the rotated header *text* is garbled
  (e.g. `Number of fully paid- up equity shares held`), because rotation breaks its
  text-order assumption. The data is right; the labels need care.
- Qwen: clean header labels and correct data (the one imperfection: an extra `196,006,985`
  in the `(A)` row's convertible-securities column where the ground truth has `-`).
- olmOCR: correct data and a richer header (`rowspan`/`colspan`), but one sub-header
  group is mislabelled (`Number of Voting Rights` placed over the % column's span).

## Cost / throughput / deployment (OBSERVED)

| Tool | Cost | Hardware | Throughput (this box) | Serving/deploy |
|---|---|---|---|---|
| Docling | free | CPU (no GPU) | 1.3–5.2 s/page after warmup | `pip install docling` |
| Qwen2.5-VL-72B | API per token | none (API) | 12.4–48.7 s/page, ~1,243 out tok/page | HF Inference Providers, or a 72B server |
| olmOCR-2-7B | free | 1×4090 (24 GB) | ~238 out tok/s; ~75 s for 10 pages after warmup | vLLM/SGLang stack: 11 GB venv + 9.4 GB model, ~25 s cold start (CUDA-graph capture) |

Docling's per-page cost is effectively zero at the 2,000-DRHP (~1M-page) scale, and it
parallelises on CPU. Qwen2.5-VL-72B at ~1,243 output tokens/page is the D19 story in
reverse — an API bill at corpus scale. olmOCR is free but adds a serving stack and was
less accurate here.

## Decision

**O22 → resolved.** P2 parsing uses **Docling** for born-digital PDFs, with a
**vision-OCR fallback** (to be chosen separately, D12's Qwen/olmOCR class) for pages
whose text layer is absent or corrupted. Rationale, in order: (1) zero hallucinated
digits vs olmOCR's six; (2) VLM-parity on the rotated-header hard case; (3) free and
CPU-only (D19); (4) markdown output, which feeds the existing text pipeline directly.

Recorded as **D27** in `docs/roadmap.md`.

## Limitations (do not over-read this)

- **n=10, born-digital only.** The OCR path (pre-2010 scans, image-only pages) is the
  whole reason a VLM fallback exists and it was **not benchmarked** — no scanned pages
  are in the sample set yet. The "Docling is enough" claim holds only for born-digital
  SEBI filings; P1 must record how many of its 2,000 DRHPs are born-digital vs scanned
  before this generalises.
- The spurious/recall metric is against the text layer, which is authoritative for
  born-digital PDFs but would be meaningless for scans (it would be empty).
- Qwen2.5-VL was tested at 72B (fidelity ceiling). A local 7–8B Qwen-VL was not tested;
  its fidelity will be lower and should be benchmarked before the fallback is chosen.

## Artefacts

- `runs/2026-11-20-vlm-bench/pages/` — manifest + PNGs + single-page PDFs
- `runs/2026-11-20-vlm-bench/{docling,qwen,olmocr}/` — transcriptions
- `runs/2026-11-20-vlm-bench/{docling,qwen}.jsonl`, `olmocr-workspace/results/*.jsonl` — logs
- `runs/2026-11-20-vlm-bench/eval.json` — per-page recall/spurious
- `scripts/05_vlm_bench.py`, `scripts/06_vlm_eval.py` — runner + evaluator

## Setup recipes (so the olmOCR leg can be re-run after cleanup)

olmOCR needs its own venv (it pins `vllm==0.11.2` + `torch>=2.7`, incompatible with the
main venv). The model cache and venv were removed after the run; re-create with:

```bash
uv venv .venv-olmocr
uv pip install --python .venv-olmocr/bin/python "olmocr[gpu]"   # ~11 GB venv
# serve the model yourself — olmocr's auto-launched vLLM fails silently:
.venv-olmocr/bin/python -m vllm.entrypoints.openai.api_server \
  --model allenai/olmOCR-2-7B-1025-FP8 --max-model-len 8192 --gpu-memory-utilization 0.85
# then point the pipeline at the explicit server:
.venv-olmocr/bin/python -m olmocr.pipeline <workspace> --pdfs <pages>/*.pdf \
  --model allenai/olmOCR-2-7B-1025-FP8 --server http://localhost:8000/v1 --markdown
```

The model (`allenai/olmOCR-2-7B-1025-FP8`, ~9.4 GB, ungated) auto-downloads via HF.
