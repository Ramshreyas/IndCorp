# IndCorp — Roadmap & Planning Record

Status: **P0 — Planning**
Last updated: turn 5 of planning. Update the change log at the bottom and the phase table when things move.

Source documents: `brief` (primary brief), `notes.pdf` (origin notes — pipeline-first, later pivoted to model-first).

---

## 1. One-sentence pitch (draft — not final)

> An open, domain-adapted small language model that turns Indian corporate filings (DRHPs, annual
> reports) into validated, provenance-tagged JSON — matching frontier-model extraction quality at a
> fraction of the cost, running locally, with guaranteed schema compliance.

Not final. `§9 O12` requires we pick one claim and be able to prove it. The "beyond RAG" framing
from `brief` should not lead, because it is not provable at this scale (see `§7 R1`).

---

## 2. Where we are

| Phase | Name | Status | Notes |
|---|---|---|---|
| P0 | Planning & decisions | **complete** | All 14 listed decisions resolved (t10). Open items moved to `§4` |
| P1 | Corpus acquisition & snapshot | **in progress** | SEBI adapter verified & implemented (2,290 DRHP-list records reachable). **BSE dropped (D29)**; NSE pending and must not be cracked if it blocks. Time-sensitive (`§7 R4`) |
| P2 | Parsing & structuring | **in progress** | Ingestion tool chosen (D27: Docling primary). **Born-digital only (D30)** — no OCR fallback in v1. Highest engineering risk (`§7 R2`) |
| P3 | Schema v1 + reference set + baselines | **in progress** | Schema **v0.11.0** (`docs/schema/v0.11/drhp.py`), 177 tests, not converged. Gate run 4× (FAIL/FAIL/VOID/FAIL, 137 candidates). **Reference set: teacher-produced + human spot-check (D33).** Long pole in calendar time (`§7 R3`) |
| P4 | Continuous pre-training | 0% | Blocked on P2 |
| P5 | SFT + constrained decoding | 0% | Blocked on P3 |
| P6 | Evaluation & ablations | 0% | Harness starts in P3, not P6 |
| P7 | Release (models, dataset, Space, blog) | 0% | Packaging decided in P0, executed last |

Repo is scaffolded — schema v0.4.0, ingest scripts, cross-check harness, 135 tests. See `docs/status.md`; that, not this §2 snapshot, is the live "where we are".

---

## 3. Decisions locked

| # | Decision | Rationale |
|---|---|---|
| D1 | **India as the wedge** — DRHPs + annual reports + exchange disclosures | English-only (dodges EU multilingual fragmentation), under-served vs SEC EDGAR, high disclosure volume |
| D2 | **Qwen3 family, Apache-2.0** | True open licence. Llama's community licence (acceptable-use + naming clause) contradicts "absolutely everything open source" |
| D3 | **Start from a clean base model**, not a pre-fine-tuned extractor (NuExtract, Lift, etc.) | Avoids format "training tax"; base model has maximum plasticity for CPT. See `notes.pdf` |
| D4 | **Corpus sourced first-hand** from SEBI / issuer / lead-manager sites. Never aggregators. **BSE and NSE removed from the permitted list by D29** (conduct, not coverage) | Aggregator ToS (Chittorgarh, Prime Database, Trendlyne) likely prohibit redistribution; they also re-host copyrighted text |
| D5 | **Legal basis is strong**: DRHPs are mandatory public disclosure (ICDR 2018 Reg 26); annual reports likewise (LODR Reg 34/36/46). DPDP 2023 s.3(c)(ii)(B) puts that personal data out of scope | Documented in `§8` |
| D6 | **Eval-first**: a frozen reference set and baseline numbers exist *before* any training run | A checkpoint without a benchmark is not releasable. **Amended by D33:** the "reference set" is teacher-produced, not human gold — see D33 for the disclosure that travels with every metric |
| D7 | **Schema extraction is the product**; Q&A is a downstream byproduct, not a training objective | Avoids objective interference (strict JSON vs conversational prose) |
| D8 | **Full open release**: code + weights + annotations + eval | User requirement. Implies no commercial moat — deliberate (`§9 O12`) |
| D9 | **Compute**: DGX Spark (full-FT / long-ctx eval), 4090 (QLoRA, fast eval), RunPod for large runs | Budget $400–600 cloud of a $2k ceiling; rest to labelling |
| D10 | **Demo on HF ZeroGPU Space** | Free, H200-backed, quota-throttled — matches "throttled demo" requirement at $0 idle cost |
| D11 | **Provenance as a parallel channel** — clean payload + `evidence` map keyed by JSON path with page/char spans | Enables exact-span eval, auditability, and is the most defensible differentiator |
| D12 | **Vision at ingestion, text at training.** A VLM (Docling / Qwen2.5-VL / olmOCR class) parses PDFs offline into layout-faithful text + tables; CPT/SFT run on a text base model | Solves R2 (tables) and the OCR path without a 5–8× token inflation in the training budget. Vision-in-base would roughly quadruple CPT cost and kill the local/ZeroGPU deployment stories |
| D13 | **Single deployment story: 8B @ BF16**, self-hosted on a single 24GB GPU / server / ZeroGPU. Edge and consumer-GPU (Q4) targets explicitly **out of scope** | A Q4 SKU is a second artifact to validate, card, and support for a claim we don't care about. One tier = one model card, one Space, one eval, one benchmark row |
| D14 | **Model size: 8B only.** No 1.7B release tier | The 1.7B tier existed to serve edge/CPU, which D13 retires. Keep it as an ablation at most (does CPT help more at small scale?) but do not ship it |
| D15 | **Split strategy (O5): three-way temporal + template-stratified reporting.** Train ≤2023-12-31; dev 2024 H1; test 2024-07-01 → 2025-12-31, frozen and evaluated once | Temporal is defensible to reviewers and needs no decontamination gymnastics. Near-dup removal across the boundary (MinHash LSH, 10-shingle, Jaccard ≥0.7) plus a 13-gram overlap check against test |
| D16 | **Replay mix (O7): 15% general data**, fixed seed, held constant across runs | The usual 10–20% band. Accept ≤3% relative regression on a general held-out benchmark; measure before/after rather than trusting the ratio. Full-FT LR 1e-5–3e-5, cosine with warmup |
| D17 | **Benchmark is a first-class artifact (O16): `munim-bench`**, shipped separately with its own card, datasheet, license (CC-BY-4.0 annotations) and reported IAA | A rigorous open Indian-filings benchmark outlives the model and is arguably the more valuable release. Six task types: section extraction, full-document assembly, reconciliation, **absent-field detection**, table extraction, temporal generalisation |
| D18 | **Release includes parsed text (O18)**: PDFs + parsed text + page spans + hashes + takedown policy | *Correction to an earlier note*: parsed text does **not** sidestep copyright — it is a derivative of the same work, so the legal posture is the same as shipping the PDFs. We ship it because it is far more useful and the marginal risk is comparable, not because it is safer |
| D19 | **Cost targets (O19), measured not asserted**: ≤ **$0.10 amortised per 500-page DRHP** on one 4090 with vLLM batching, and ≥ **10× cheaper than a frontier API** on the same task | Not $0.01: generation is the bottleneck (~125k output tokens/doc across chunks at ~40 tok/s unbatched ≈ 1 hr). Batching and selective chunking are what earn the target. Report measured tokens in/out, wall-clock and $/doc |
| D20 | **Annotation tooling (O20): Argilla**, with a **Pydantic validator on save** | Span annotation, HF-native, self-hostable. The hard rule is that every record is schema-validated on save, so a malformed annotation cannot enter the gold set — tooling enforces the contract instead of drifting from it. Guideline written first, 3-doc pilot, measure hrs/doc. **Amended by D33:** Argilla hosts the human *spot-check / correction* pass over teacher-produced references, not a 100-doc human gold set |
| D21 | **Name: `munim`** — model family, benchmark, and project identity. HF org handle **`munim-lm`** | Confirmed t10. See `§11` for the trademark caveat that motivated the distinguishable handle |
| D22 | **Kill criteria defined up front** | See `§10`. Writing these while optimistic is far easier than in month four |
| D23 | **Teacher strategy (O6): two teachers, split by role.** Claude Sonnet for precision on the hard sections (~2k chunks); strongest open-weight model via HF Inference Providers `:cheapest` for bulk (~8k chunks); **disagreement between the two routes the field to human review** | Frontier wins on dense legal prose (risk factors, RPT, litigation); open-weight is ~10× cheaper on mechanical sections. Disagreement-driven routing turns teacher difference into an active-learning signal for the reference set — it attacks the 300–400 hr labelling bottleneck by telling you *which* documents deserve hours. **Amended by D33:** the teacher now *is* the reference producer, not just a routing signal. Budget ~$265 (cached) + ~$35 vs ~$405 uncached; prompt caching is mandatory, not optional |
| D24 | **Teacher selection is data-driven and re-checked at P3.** Use the Artificial Analysis MCP (`https://mcp.artificialanalysis.ai/mcp`) or REST API to snapshot pricing/intelligence into ADR 0001 | Open-weight rankings and prices move weekly; hardcoding model names anywhere in the codebase guarantees a stale ADR. Snapshot the numbers so the decision stays reproducible |

| D25 | **Self-verification via cross-checkers (D25).** Frontier models, queried independently, judge whether a cited passage supports a claim — `supported` / `contradicted` / `insufficient`. Agreement across models raises confidence; disagreement flags the row for human review. Also used to cross-read *visual* pages (rotated-header tables) where the text layer fails | Directly answers "how do we sanity-check the agent's work". A verdict is a **second opinion, never a source of truth** — reference labels are teacher-produced and disclosed as such (D33). Verifier model ids are resolved at run time from Artificial Analysis (D24), never hardcoded. Every prompt/response logged to `runs/crosscheck/` with cost |
| D26 | **Three-document handover protocol.** `docs/status.md` = resumption point (rewritten top, append-only log). `AGENTS.md` = unchanging rules. `docs/roadmap.md` = decisions + rationale | A new session must know *where we are* (status), *what is binding* (rules) and *why* (decisions) without re-deriving any of it. Findings docs hold the evidence, with page numbers and quotes |
| D27 | **Ingestion: Docling primary, VLM fallback (O22).** P2 parses born-digital PDFs with Docling; a vision-OCR fallback (D12's Qwen/olmOCR class) is reserved for pages whose text layer is absent or corrupted | Benchmarked 2026-11-20 on 10 table-heavy pages (`docs/p2/FINDINGS-vlm-bench-2026-11-20.md`). Docling matched Qwen2.5-VL-72B on numeric fidelity (0 hallucinated digits each) and beat olmOCR-2-7B (6 spurious + 1 empty page). Free, CPU-only, markdown output → D19. The OCR fallback path itself is **not yet benchmarked** (no scanned docs in the sample set). **Amended by D30:** the fallback is descoped from v1 entirely — v1 is born-digital-only |
| D28 | **Schema v1 gate: 20 hand-checked documents, stratified.** The count is fixed — the assistant's earlier "20" is now the human's decision and is binding. Count alone is not the criterion: v1 is called when the 20th document parses cleanly *and* forces zero schema changes | Adopted 2026-11-21. "20" was originally an assistant proposal (flagged as such in `status.md`); it is now locked so the gate cannot drift. The convergence clause is unchanged from the v0.x promotion bar — a count without convergence rewards schema churn, and convergence without a count never terminates. **Stratification locked 2026-11-21** (the human accepted the proposed spec): ≥2 financial-services issuers (NBFC / bank / insurer), ≥2 OFS-heavy (100% offer-for-sale, exercising C3's counts-vs-amounts reversal), ≥2 pre-2019 filings and ≥1 pre-2013 (older Schedule VI layouts), spread across manufacturing / services / infra / pharma. **Unseen clause locked:** the final ~4 documents must never have been read before parsing. Without it, "zero schema changes" is circular — the gate would only re-read what shaped the schema. **Amended 2026-11-28 by D31:** "hand-checked" is replaced by a calibrated, family-independent 5-model quorum; the human audits the quorum rather than adjudicating each document |
| D29 | **BSE is out of scope. Corpus sources are SEBI + issuer + lead-manager sites only.** This narrows D4's source list; it does not widen it | Adopted 2026-11-21. BSE is Akamai-403'd on both the page and the API, and the only routes past it are ways of defeating an anti-bot control — which `AGENTS.md` ("we are a guest") and D4's politeness rule do not license. The coverage cost is close to zero: D4 already permits SEBI and SEBI hosts the DRHP itself, and the DRHP listing paginated to **2,290 records** — at or above the ~2,000 target. *Verified 2026-11-25 by the full crawl:* the listing holds 2,292 rows (2004-06-08 → 2026-11-25); 2,026 fall inside the 2005–2025 window, 233 are 2026 filings and 33 are 2004 — both correctly out of scope. The in-window offer-document count (2,026) still clears ~2,000 and there is no coverage hole, so the decision stands. **Precedent:** the same conduct rule now applies to NSE, which stays unverified and must not be cracked if it blocks |
| D30 | **v1 is born-digital-only. The vision-OCR fallback is descoped.** D27's fallback is not built, not benchmarked and not claimed for v1 | Adopted 2026-11-21. The fallback could not be justified without real scanned documents, and rasterising our own PDFs would produce a number while evidencing nothing (no skew, noise, or degradation). Scoping it out is the honest option; keeping it would leave D27 overstated in the roadmap and imply a capability we never measured. **Operational consequence (binding):** a document with no usable text layer is **excluded from the corpus and recorded as excluded, with the reason** — never OCR'd on a best-effort basis and never handed to the extractor. P1 must record born-digital-vs-scanned per document so the exclusion rate is visible rather than a silent shrink of the corpus. **If that rate turns out to be material, this decision is wrong** — the corpus would be survivorship-biased toward recent filings, and the fix is a real OCR benchmark, not a wider net. **Reason split (refined 2026-11-26):** `no_text_layer` is reserved for offer-family doc-types lost to a scan (addenda, abridged prospectuses); a scan that is *also* not an offer document (a public notice, an issue advertisement, an objects-update notice) is recorded as `not_an_offer_document` — both facts are true, and the primary reason is that it was never a corpus candidate. At full-corpus scale: **20 image-only 1-page scans = 15 `no_text_layer` + 5 `not_an_offer_document`; zero scanned offer documents.** See `docs/p1/FINDINGS-reclassify-2026-11-26.md` |
| D31 | **The schema gate is model-adjudicated, not hand-checked. This amends D28's "20 hand-checked documents".** A blind quorum of 5 frontier models from *distinct families, excluding the implementing assistant's family*, decides whether each of the 20 documents forces a schema change. The human does not adjudicate; they audit the quorum. | Adopted 2026-11-28 at the human's direction. **Reason:** 20 documents × ~700 pages ≈ 14,000 pages is not a task one person performs carefully, and a model with the document in context recalls disclosed fields better than a human skimming. Pretending otherwise produced a gate that would have been satisfied by skimming. **What this buys:** a defensible, repeatable, auditable procedure where the alternative was an unfeasible one. **What it costs, stated plainly:** D28's gate was designed to be *independent* of the models whose output the schema will grade. Replacing it with a model quorum reintroduces a weaker version of the circularity AGENTS.md rule 2 guards against. Three bindings follow. **(1) Conflict exclusion:** no model from the implementing assistant's family (currently `deepseek/*`) may sit on the panel — the assistant that drafted the schema must not vote on it. **(2) Calibration is a precondition, not a nicety:** before any quorum verdict counts, the panel must detect *seeded* schema defects (an invented field added, a needed field removed, a conflated field split) at a pre-registered rate; a panel that cannot reject a deliberately broken schema is not a judge and its verdict is void. **(3) Disclosure:** any release or paper must state that schema adequacy was model-adjudicated and name the panel, so the claim is never read as human-verified. **Amended by D33:** the reference labels the student is graded against are teacher-produced and human-spot-checked, not human gold. The quorum still judges *schema adequacy*, never field values. The honest claim this licenses is "zero schema changes were forced under a calibrated 5-model quorum" — **not** "the schema was verified." |
| D32 | **Panel composition is data-driven via Artificial Analysis, and snapshotted at run time.** The D31 judging panel is not hand-picked: members are chosen from the strongest currently-available models per Artificial Analysis' benchmark data, for the required families, with the implementing assistant's family excluded. The snapshot (model ids, benchmark name + score + date, price in/out, provider) is written into the pre-registration before the run. | Adopted 2026-11-28, extending D24 (which already says teacher selection is data-driven at P3 and numbers are snapshotted into the ADR) to the *judging* panel. **Reason:** hand-picking a panel invites selection bias — choosing judges whose agreement is likely — and "strongest" is a moving, measurable claim rather than an opinion. **Bindings:** (1) the snapshot is committed before any verdict, so the panel cannot be re-chosen after seeing results; (2) D31 binding 1 still excludes `deepseek/*`; (3) if AA data does not cover a needed family, the gap is recorded and the family is either dropped or substituted with a documented reason — never silently filled by preference. **Resolved same day (2026-11-28):** the API is not needed — the public leaderboard is readable via the web tool, so the snapshot can be taken without a key. The key remains optional for a scriptable snapshot. **Two constraints found while taking the snapshot** (`docs/p3/AA-snapshot-2026-11-28.md`): (a) AA's catalogue runs *ahead* of the serving providers', so selection is a **two-source join** (AA rank ∩ provider availability) and the join must be recorded, because a panel picked at AA rank #8 for availability is not the same panel as one at rank #1; (b) the open-weight route (HF Inference Providers) caps achievable panel strength well below the frontier tier — that cost is disclosed, not glossed. | — pre-registered 2026-11-28 (`docs/p3/GATE-preregistration-2026-11-28.md`); run 1 VOID. Open: (a) the provider's in-flight allowance (≈$0.02/request) blocks the panel — needs credits or a re-pre-registered panel on another provider; (b) the C4 "clean control" criterion was invalid by construction and is corrected in Amendment 1 to a paired-delta marker test, chosen *after* seeing run 1 (disclosed as a pre-registration violation); (c) C3 marker vocabulary unresolved | D28/D31 gate; P3 |
| D33 | **Reference labels are teacher-produced; a human spot-check bounds the teacher's error. Amends D6's gold-set premise and AGENTS.md rule 2.** The 100-document human gold set is abandoned as infeasible for a solo spare-time project (300–400 hrs; K2's own 2× threshold would have fired at >600 hrs). Reference labels are a frontier teacher's extraction (selected data-driven per D24), and a human spot-check on a sample measures the teacher's error rate, which is disclosed alongside every agreement number. | Adopted 2026-12-07. **The published claim becomes:** "the student agrees with frontier teacher X%; teacher error ≈ Y% (human-verified on n)". This is **weaker** than "measured correctness" — every model card, blog and paper must say so in those words. **Bindings:** (1) teacher output is the reference and is disclosed as teacher-produced, never presented as human gold; (2) the human spot-check is mandatory — precision **and** recall, with n recorded and reported with every agreement metric; (3) the reference is fixed and frozen before any training run and never re-derived from the student's own output (that is the circularity this rule exists to prevent). **Sibling to D31's disclosure rule:** "reference labels were teacher-produced; teacher error was human-verified at n=X." First teacher-verify pass recorded in `docs/gold/FINDINGS-teacher-verify-2026-12-07.md`. **Open successor (O25):** a paid blind human annotation pilot may replace this estimate with a measured teacher error rate, and if affordable may supersede D33 for a full human reference set. | D6/D20/D23/D25/D31; P3 |
---

## 4. Decisions: status

### Still open
| # | Question | Blocks |
|---|---|---|
| O23 | **Calibration protocol for D31** — pre-registered 2026-11-28 (`docs/p3/GATE-preregistration-2026-11-28.md`); run 1 VOID. Open: (a) the provider's in-flight allowance (≈$0.02/request) blocks the panel; (b) the C4 "clean control" criterion was invalid by construction and is corrected in Amendment 1 to a paired-delta marker test, chosen *after* seeing run 1 (disclosed as a pre-registration violation); (c) C3 marker vocabulary unresolved; (d) panel selection via Artificial Analysis (D32) is unblocked — public leaderboard suffices — but needs a fresh snapshot plus an availability join against the chosen provider | D28/D31 gate; P3 |
| O25 | **Paid human annotation pilot (re-opens D33's premise).** Proposal 2026-12-07, sized 2026-12-08 to **30 docs** (5 pinned dev shakedown + 25 stratified test): a CA labels *blind* through the self-contained dossier (`scripts/23_gold_entry.py dossier`), so the teacher's error rate becomes a measured number rather than an agent estimate. **Vendor + price secured 2026-12-18:** Shivakumar CA at **₹3,000 per report including GST**, on a **5-report blind trial first** with the rest after accuracy is verified (invoice to the company; the vendor deferred invoicing until the work is done). **Open:** whether the human set then extends to all 100 (supersedes D33) or the 30 stay a calibration anchor (D33 stands with a measured Y), and a second independent reader if human-vs-human IAA is wanted (one firm ≠ two article assistants). **Binding regardless of outcome:** annotation is blind to teacher output (the dossier embeds no teacher data); disagreements are adjudicated without revealing which value is the machine's. **Tooling done 2026-12-08:** dossier UI, PR submission (`24_submit_gold.py`), pinned 30-doc selection (`20_select_gold.py verify30`). **Handoff sent 2026-12-21** via a shared Google Drive folder (`IndCorp/Gold/Shakedown`); data-terms drafted and sent (`DATA-TERMS.md`), vendor guide rewritten for the Drive flow (`VENDOR-HOWTO.html`). Awaiting the CA's 5 fills. | D33, P3 reference set |
| O3 | **Schema v0 field set** — v0.4.0 drafted at `docs/schema/v0.4/drhp.py`; v0.3.0 superseded. **Superseded in form by D31:** promotion to v1 is now a calibrated-quorum verdict, not a human read. Still open: the *panel composition* and the *calibration thresholds* are not yet fixed — an uncalibrated quorum must not be treated as a gate | Everything downstream |

### Resolved → see §3

| O | Decision | O | Decision |
|---|---|---|---|
| O1 | model size → D14 | O12 | kill criteria → D22 |
| O2 | DRHP-only for v1 (t9) | O13 | text now, VLM variant only if v2 needs it (t10) |
| O4 | pilot 5 docs, then commit (t10) | O14 | char offsets + page/bbox where available (t10) |
| O5 | split → D15 | O15 | **trained reconciliation, option (c)** (t9) |
| O6 | two teachers → D23/D24 | O16 | benchmark as artifact → D17 |
| O7 | replay → D16 | O17 | tuned hybrid retrieval + reranking (t10) |
| O8 | snapshot now (t9) | O18 | parsed text in release → D18 |
| O9 | name → D21 (`munim-lm`) | O19 | cost targets → D19 |
| O10 | ship PDFs + hashes + takedown (t9) | O20 | Argilla + validator → D20 |
| O11 | **blog + arXiv workshop paper** (t10) | O21 | search for pre-annotated corpora at implementation start (t10) |
|  |  | **O22** | **ingestion VLM → D27 (Docling primary, VLM fallback)** |

**On O11:** committing to arXiv raises the bar. A workshop paper needs real baselines, ablations, related work, and reported IAA — roughly 3–4 weeks of writing on top of the blog. Budget it explicitly rather than discovering it in P7. Target a short workshop paper (8pp), not a main-conference submission.

**On O17, "tuned" means concretely:** section-aware chunking rather than fixed windows; hybrid BM25 + dense retrieval; a reranker over top-k; the *same* extraction prompt and schema as the fine-tuned model; generous top-k. Anything less and the comparison is a strawman a reviewer will dismantle.

---

## 5. Phase plan & exit criteria

### P0 — Planning (current)
Exit: O1–O5 resolved; schema v0 draft reviewed; repo scaffold exists; this doc updated.

### P1 — Corpus acquisition & snapshot
- Crawl SEBI public-issues index ~~BSE/NSE IPO archives~~, issuer + lead-manager sites. **BSE dropped (D29, conduct); NSE unverified and subordinate to the same conduct rule**
- Politely: rate-limit, cache, respect robots.txt. Never defeat an anti-bot control (`D29`)
- Record per document: source URL, retrieval timestamp, SHA-256, page count, doc type, issuer, CIN, filing date, **and born-digital-vs-scanned (D30)**
- Model document identity as `(issuer, filing_date, doc_type, version)` — DRHP → addenda → revised DRHP → RHP → prospectus
- Include withdrawn/lapsed filings (rare negative examples; DRHPs are otherwise survivorship-biased)
- **Excluded documents are recorded as excluded, with the reason (D30)** — never silently dropped, so the exclusion rate is measurable
- Target: ~2,000 DRHPs (~400–500M tokens), 5,000 annual reports (~650M tokens) for a later v2. *The DRHP target is now bounded by what SEBI hosts and by the D30 born-digital filter, not by BSE*
- Exit: manifest + hashes committed; local archive; no dead links; document count reported **plus the exclusion count and its reasons**

### P2 — Parsing & structuring (highest engineering risk)
- PDF → text: Docling (D27). **Born-digital only in v1 (D30)** — no OCR path
- **Table structure recovery** — restated financials and use-of-proceeds tables are the highest-value targets and the hardest part
- Chapter segmentation against the Schedule VI section order
- Boilerplate detection and template clustering (see R1)
- Near-duplicate detection (MinHash / LSH)
- Exit: **20 stratified, born-digital documents parse cleanly, the last ~4 unseen before parsing, and force zero schema changes under a calibrated 5-model quorum (D28 as amended by D31)**; table recovery accuracy measured, not assumed

### P3 — Schema v1, reference set, baselines
- Pydantic v1 schema + JSON-Schema export (for constrained decoding)
- Reference set: teacher-produced labels (D33), with a human spot-check that measures the teacher's error rate (precision **and** recall) on a recorded n
- IAA measured as human-vs-teacher agreement on the spot-check sample
- Baseline table: (i) Qwen3 base zero-shot, (ii) base + RAG, (iii) frontier API + RAG, (iv) ours
- Exit: **numbers exist for all four baselines before P4 begins**

### P4 — Continuous pre-training
- 1–3B tokens, replay mix per O7
- Run: RunPod 8×H100/A100 for the headline run; Spark for experiments
- Log loss curves, held-out domain perplexity, general-capability regression check
- Exit: CPT beats base on held-out domain perplexity without general regression beyond threshold

### P5 — SFT + constrained decoding
- Teacher distillation → programmatic validation guards → filtered pairs
- QLoRA/LoRA on 4090 for iteration; full FT on RunPod if it earns the spend
- Outlines / XGrammar vocab-level enforcement so invalid JSON is physically impossible
- Exit: 100% schema validity rate, field-level F1 reported per field

### P6 — Evaluation & ablations
- Metrics: schema validity, field-level F1, span IoU, hallucination rate, cross-chapter reconciliation pass rate, cost/doc, latency
- Ablations: with/without CPT, with/without constrained decoding, model size
- Exit: ablation table that justifies each component

### P7 — Release
- Model cards (2 tiers), dataset card, Space demo, blog series
- Zenodo DOI for the exact artifact set
- Exit: HF org populated, cards reviewed, reproducibility verified by re-running the pipeline from the manifest

---

## 6. Metrics we intend to report

| Metric | Why |
|---|---|
| Schema validity rate | Should be 100% with constrained decoding; shows the guarantee is real |
| Field-level F1 / exact match | The number that competes with frontier models |
| Span IoU / provenance accuracy | Unique to us; proves the citations are real, not decorative |
| Cross-chapter reconciliation pass rate | The genuinely novel metric — no comparable benchmark exists |
| Hallucination rate (fields present in output, absent in source) | The one that finance reviewers will care about most |
| ₹ cost per document vs frontier API | The commercial argument, and the honest one |
| Latency / VRAM footprint | Justifies the deploy-locally claim |

---

## 7. Risk register

| R | Risk | L | I | Mitigation |
|---|---|---|---|---|
| R1 | **"Beyond RAG" claim is unprovable at this scale.** CPT teaches register and vocabulary; SFT teaches the task. A 1–8B model will not beat frontier + RAG on raw extraction accuracy | High | High | Reframe the claim to cost, privacy, schema guarantees, and cross-chapter reconciliation. Never lead the blog with "no RAG" |
| R2 | **Tables defeat the parser.** Restated financials are the highest-value target and the hardest extraction problem | High | High | Resolved by D12: VLM-based ingestion, not text-layer scraping. Still measure table accuracy explicitly at P2 — do not assume the VLM is right. Text-layer extraction kept only as a cross-check |
| R3 | **Labelling is the calendar bottleneck**, not compute. 300–400 hours solo | High | High | Start P3 early and in parallel with P2; consider partial programmatic pre-fill + human verification rather than pure manual entry |
| R4 | **Link rot / SEBI pruning.** A dead link breaks reproducibility permanently | Med | High | Snapshot in P1, hash everything, keep the archive durable. Do not defer |
| R5 | **Template leakage.** ~~~60–70% of a DRHP is near-identical boilerplate across issuers~~ — **measured 2026-11-28: 28.8% exact, 32.0% near-identical (10-word shingle J≥0.7), 52.2% at a loose J≥0.3.** The original 60–70% was semantic, not lexical. A random split leaks template style across train/test and inflates scores | Med | Med | Template-cluster-aware split plus temporal split. **Measured:** 32 near-dup doc pairs ≥0.7, all same-issuer, 1 cross-split. Report the boilerplate-share figure in the blog — it is a genuinely interesting finding |
| R6 | **Boilerplate dominates CPT.** ~~Training on raw text spends most tokens re-learning the same paragraph 2,000 times~~ — **measured: only 45 paragraphs recur verbatim in ≥50 docs; a flat weight floor (α=0.3, spread≥10) removes 8.6% of tokens but does NOT cap exposure (largest template = 1.0M tokens, still seen 902×)** | Med | Med | Cluster and down-weight boilerplate before CPT. **Artifact shipped** (`data/reuse/doc_weight.json` + per-paragraph weights). A/B flat floor vs sublinear `1/(1+log n)` vs a per-template exposure cap at P4 |
| R7 | **Catastrophic forgetting** during CPT | Med | Med | Replay mix (O7); before/after general benchmark |
| R8 | **Scope creep** into annual reports / Q&A / chat before v1 ships | High | Med | O2 resolves scope to DRHP-only for v1 |
| R9 | **Full-open release removes commercial upside.** `notes.pdf` identifies a buyer segment (boutique i-banks, VCs, equity research) | Certain | Med | Conscious choice per D8 — reputation and benchmark as the asset. Do not drift into half-open later |
| R10 | **One-person project risk** — illness, motivation, context loss between sessions | Med | High | This doc plus `AGENTS.md` exist to preserve context. Keep decisions written down |

---

## 8. Legal & corpus notes (resolved, for reference)

- **DRHPs are mandatory public disclosure.** SEBI ICDR 2018 Reg 26(1): draft offer document must be hosted on the websites of the issuer, SEBI, the stock exchanges, and the lead managers for ≥21 days. Reg 26(2): public announcement within 2 days.
- **Annual reports** — SEBI LODR 2015: Reg 34(1) (PDF to exchanges by dispatch date), Reg 36 (dispatch ≥21 days pre-AGM), **Reg 46(2)** (host publicly on company website). Exchange disclosures under Reg 30. BRSR for the top 1,000 by market cap.
- **Public ≠ public domain.** Prospectus text is copyrighted by the issuer (typically assigned to the merchant banker / counsel). Facts are not copyrightable, so annotations, schema and eval set are cleanly ours. Weights trained on the corpus are standard practice and low risk. Only raw-PDF redistribution is a live question (O10).
- **DPDP Act 2023 s.3(c)(ii)(B)** excludes personal data made public by a person under a legal obligation to do so. DRHP promoter PAN/DIN/addresses fall inside that carve-out — no consent or notice obligation. Redact PAN/passport numbers anyway: fraud risk, and SEBI itself treats them as sensitive. Good practice, not legal cover.
- **Sourcing rule (D4):** first-hand only. Rate-limit and cache. Do not touch aggregators.

---

## 9. Still to be planned (checklist)

Data:
- [ ] O8 snapshot timing
- [x] **Choose the ingestion VLM** (D12) — → D27 (Docling primary)
- [ ] Boilerplate clustering approach (R6)
- [ ] Table extraction accuracy measurement protocol (R2) — the VLM must be scored, not trusted
- [x] ~~OCR threshold for older scans~~ — **moot: no OCR path in v1 (D30)**. Reopens only if the D30 exclusion rate proves material
- [ ] Storage/checksum conventions

Schema:
- [ ] O3 schema v0 field set
- [ ] Provenance keypath convention (`field.sub[0].amount` vs JSON Pointer)
- [ ] Unit normalisation: canonical ₹ crore as `Decimal`, `source_unit` preserved
- [ ] Cross-chapter reconciliation rules — which fields must agree, and tolerance

Labeling:
- [x] O4 → D33: reference set is teacher-produced; the human spot-check sample is the "annotator" + IAA subset
- [x] Annotation tool → D20 (Argilla) + the verify-pack HTML UI (`scripts/22_verify_report.py`)
- [x] Guideline document → `docs/gold/GUIDELINE.md` (teacher extraction + human spot-check)

Training:
- [ ] O1 model sizes
- [ ] O7 replay mix
- [ ] Sequence packing, LR schedule, epoch count
- [ ] Forgetting measurement protocol

Evaluation:
- [ ] Baseline harness (O6-adjacent)
- [ ] Metric definitions and gold-span matching tolerance
- [x] O5 split strategy → D15
- [ ] O12 success / kill criteria

Release & ops:
- [ ] O9 naming, HF org, trademark check
- [ ] O10 redistribution decision
- [ ] O11 publication format
- [ ] Card templates, licence files, Zenodo archiving
- [ ] Takedown contact and policy wording

---

## 10. Kill criteria

Written now, while optimistic. Revisit only to make them stricter.

| K | Condition | Response |
|---|---|---|
| K1 | After P2, fewer than ~500 DRHPs parse with acceptable table fidelity | Narrow the schema to the three highest-value blocks (use of proceeds, risk factors, promoter/governance) and ship a smaller, sharper model |
| K2 | ~~Gold-set~~ reference-set creation (D33) exceeds 2× the estimate (>600 hrs of *human* time) | Cut to 50 documents and top-25 fields. A small rigorous benchmark beats a large sloppy one |
| K3 | CPT shows no held-out domain perplexity gain, or general regression >5% | Ship SFT-only and **publish the finding**. "Is domain CPT worth it for extraction at 8B / 2B tokens?" is a genuinely interesting negative result |
| K4 | After SFT, the model doesn't beat a tuned RAG + frontier baseline on field F1 | Reposition to *near-frontier quality at ~1/10th the cost, self-hosted, schema-guaranteed, reconciliation-capable*. Publish honest numbers. Do not overclaim |
| K5 | The model can't beat **base + RAG** (the small-model baseline, not the frontier one) | CPT and SFT added nothing. Ship `munim-bench` + the dataset as the contribution and say so plainly |
| K6 | P0–P3 (through baselines) not done in 4 months | Cut to DRHP-only with a 50-doc reference set (D33) and ship |
| K7 | Any redistribution concern materialises (takedown, objection) | Switch to references-only corpus distribution and keep the weights |

**Non-negotiable (amended by D33):** the reference standard is teacher-produced, and that provenance is disclosed with every metric. Never present teacher output as human gold, and never re-derive the reference from the student's own output — the latter is the circularity that invalidates the release.

---

## 11. Naming

**`munim`** (मुनीम) — Hindi/Urdu, from Persian, for accountant or bookkeeper. Evocative, apt, and carries the right posture: the one who knows every transaction and every rule, without owning the business.

**⚠️ Collision, flagged before commitment:**

- **`themunim.com`** — "Munim: Billing, Accounting & GST Filing Software", 1 lakh+ Indian businesses, and their certifications page lists a **registered Trademark Certificate**.
- **`munimca.com`** — "MunimCA — GST Billing, Accounting & CA Portal for Indian Businesses", English and Hindi.

So this is not a hypothetical. Two active Indian accounting-software products hold the name in *exactly* the adjacent domain, and one holds a trademark. `munim` is also a common word, which weakens its distinctiveness as a mark.

**Recommendation:** keep `munim` as the model family name used descriptively ("munim-8b"), but register the HF org under a distinguishable handle — `munim-lm` or as a repo under an unrelated org — and never present it as a brand or logo. Check HF org availability and do a quick Indian TM search in classes 9/42 before the first public commit. If the holder objects, renaming before release is cheap; after release it is a migration.

---

## 12. Change log

- **2026-12-21 (session 15)** — **O25 handoff sent via Google Drive; HOWTO rewritten for the Drive flow.** The human reversed session 14's email decision and used their own Google Drive (`IndCorp/Gold/Shakedown`, shared manually — no MCP/service account). `docs/gold/VENDOR-HOWTO.html` rewritten: three email references → Drive (download/unzip/upload into a `fills-shivakumar-ca` subfolder) plus a warning that Drive's preview strips the form's JS and will not save. Confirmed the dossier is self-contained (page text embedded in `index.html`; `source.pdf` is a convenience `#page=N` link). Wrote `docs/gold/SHARE-NOTE.txt` (the send-note, addressed "Sir") and sent the handoff. `DATA-TERMS.md` unchanged. `EMAIL-SEND.md` and `GDRIVE-SETUP.md` now stale (email superseded; old folder name). Next: confirm the folder is loaded, then the fills-back loop (`--dry-run` → `--fill` → hrs/doc + teacher-vs-human on the 5).

- **2026-12-19 (session 14)** — **Email handoff written end-to-end; git pushed; laptop bundle packaged.** The three deferred session-13 items landed: `docs/gold/VENDOR-HOWTO.html` rewritten for the email flow (was Drive-upload), `docs/gold/EMAIL-SEND.md` (send-email draft + attachment plan), and `docs/gold/DATA-TERMS.md` (the "simple terms before you start" the deck promised). **Correction surfaced:** Gmail's 25 MB cap is on the base64-encoded size, so the session-13 "3 emails" note did not fit — bajaj (19 MB → ~25 MB encoded) alone exceeds one attachment; the plan is now WeTransfer-primary with a 4-message Gmail split as the fallback. The 3 session-13 commits are pushed to `origin/master`, and the non-git data (5 dossiers + `data/manifest.jsonl` + teacher packs + 5 parsed docs — everything git can't carry) is packaged into a 68 MB laptop bundle. **Flagged, not fixed:** `data/manifest.jsonl` is fully gitignored, so a fresh clone is not corpus-reproducible from git alone — worth resolving later (the manifest is metadata, not raw corpus). Next: send the email, then the fills-back loop.

- **2026-12-18 (session 13)** — **O25 vendor secured: Shivakumar CA at ₹3,000/report incl GST.** The cost quote — O25's last unpriced item — is closed: Shivakumar CA agreed to **₹3,000 per report including GST** on a **5-report blind trial first**, with the remainder after accuracy is verified; invoice to the company, and the vendor deferred invoicing until the work is done. This supersedes the session-11 ~$75–120 pilot-cost guess, which was ~10× off (5 reports = ₹15,000; 30 = ₹90,000). One firm engaged, not two article assistants — so human-vs-human IAA on the shakedown would need a second independent reader. Data-handling terms remain to be drafted and sent. Next: send the 5 dossiers, then `24_submit_gold.py` the fills and measure hrs/doc + teacher-vs-human on the 5.

- **2026-12-08 (session 12)** — **O25 Stage-1 tooling: self-contained dossier, PR submission, 30-doc selection.** (1) `scripts/23_gold_entry.py dossier <doc_id>` emits `dossier/<doc_id>/index.html` + `source.pdf` — one interface for a paid annotator: an embedded "How to label" panel (generic rules, contamination-clean — no doc-specific answers), per-field semantic hints (`FIELD_HINTS`, mirroring the teacher's), chapter-tabbed source (page text **and** parsed tables; quick-links resolve chapters via Schedule-VI `roman:V` + keyword match), autosave (localStorage + Chrome/Edge File System Access save-to-file), and a Finish-&-submit step (completeness gate → canonical `annotator__<doc_id>.fill.json` → receipt). (2) `scripts/24_submit_gold.py` — the submission boundary: reconstructs each fill through the importer's exact pointer contract, runs the save gate, and **refuses** anything schema-invalid, unevidenced, quote-less, or without an annotator/doc_id; accepted labels are written to `gold/<doc_id>/<annotator>.label.json` (committed CC-BY-4.0) and opened as a PR from a `gold-submit/<ts>` branch (operator-authenticated `gh`; annotators need no GitHub account). (3) `scripts/20_select_gold.py select30`/`verify30` — pinned **30-doc** pilot = 5 dev shakedown + 25 stratified test docs (page-count terciles × sector round-robin, one-per-issuer, born-digital, 100+ pages, addenda excluded). (4) `.gitignore`: `dossier/` ignored (working UI + PDF copy), `gold/` kept. Repo on GitHub (`Ramshreyas/IndCorp`, public). 184 tests; all three scripts ruff-clean.

- **2026-12-07 (session 11, cont.)** — **Annotation tooling hardened for a paid outsider (Stage 0 of O25).** `scripts/23_gold_entry.py`: (1) **localStorage autosave/resume** — a 3-hour annotation survives a closed tab, previously it was lost unless exported; (2) **per-field "document does not disclose → record gap"** checkbox, so absence is a deliberate, countable act rather than a freeform afterthought (this is the recall control the teacher's own omission pattern demanded); (3) **progress state** (filled / gaps / untouched + a complete badge) and a confirm-before-export when untouched rows remain; (4) **pilot scoping** — `form --scope pilot` (default) generates the ~78-row form for the exact 30-field teacher list (`FIELD_SPECS`), not the 1,729-row full schema, so hrs/doc is not inflated 20×. New `tests/test_gold_entry.py` pins the pointer contract shared with the browser form and proves every pilot template resolves to a real leaf. `docs/gold/GUIDELINE.md` gains §11: one worked example per trap class, from `le-travenues`. 184 tests (was 177). Worked example and the gap path round-trip through `import` and `validate_gold_label` verified end to end.
- **2026-12-07 (session 11)** — **D33: reference labels are teacher-produced; human spot-check bounds the teacher's error.** The 100-doc human gold set is abandoned as infeasible (300–400 hrs solo; K2's own >600-hr kill threshold would have fired). Reference = a frontier teacher's extraction (data-driven per D24); a human spot-check on a sample measures the teacher's error rate (precision **and** recall), disclosed with every agreement number. Published claim becomes "student agrees with frontier teacher X%; teacher error ≈ Y% (human-verified on n)" — weaker than measured correctness, and stated in those words everywhere. Amends D6, D20, D23, D25, D31 and §10's non-negotiable; AGENTS.md rule 2 rewritten to match. **First teacher-verify pass (agent, not the binding human check):** 173 rows across the 5 pilot docs, `claude-fable-5.2`, **0/173 wrong values, 173/173 verbatim quotes**; the demo's two systematic errors (`offer_type`→composition, `proceeds_received`→sentence) did **not** recur on the typed field list. **Recall is the weak side:** `net_worth_crore` omitted in 0/5 docs, `shareholding[]` partial/absent in 3/5, `consolidation_basis` 4/5. le-travenues `financials` = 0 rows is **correct** — its summary pages 77–79 are blank in the source PDF. `docs/gold/FINDINGS-teacher-verify-2026-12-07.md`.
- **2026-11-29 (session 9, cont.)** — **Gate 3 VOID; v0.9.0; the gate's clustering rule was found to be measuring phrasing.** Gate 3 (v0.8.0) ran 475/490 calls at $85.04 and was **void** on two grounds, both mine: the pre-registered $85 cap was exceeded (estimate $78 — the third undershoot), and the cut-off left Pine Labs at 2/5 sections. Its 18 candidates are leads. **v0.9.0** corrected a wrong field I had shipped in v0.8.0 (`litigation_materiality_threshold_pct_of_revenue`, generalised from IRCON alone; 4 of 5 documents use PAT, so the basis is now data via `MaterialityPolicy{scope,basis,pct,amount,lookback}`) and the CWIP split, and added convertible debentures, segment revenue and lock-in days — the **first version built under the 3-document rule** (no field from <3 documents; no field name asserting a basis the documents do not share), which cut 18 candidates to 3 encodings + 2 corrections + 5 recorded non-encodings. **Then the measurement problem:** the gate's convergence filter used text similarity, which measures wording — `gpt-6.2-astra` emitted **48.8%** of all findings yet joined only **10/18** candidates, while its verdicts named the same substances (verified on 4 samples). Re-clustering the *same* verdicts with concept-token Jaccard gives **18 → 31 candidates** (14 at J≥0.40, 44 at J≥0.30) — a verdict that moves 3× on a free parameter is not yet a verdict, so the measure is now pinned at J≥0.35 and its count described as a sensitivity. **219 clusters at 2–3 families were discarded unread** and are now a reading obligation. One rejection is **contested**: the offer-expenses item scores 5/5 across four documents under the corrected measure, so gate 4 runs without the §4.4 exclusion list and the item is adjudicated explicitly rather than silently reversed. Pre-registration v6 freezes gate 4: 3-model panel (recall saturates at 3 — gemini 18/18, fable 17/18, muse 16/18), 294 calls, **~$60**, $75 cap, Pine Labs first. `docs/p3/GATE-verdict-3-void-2026-11-29.md`, `docs/schema/v0.9/FINDINGS-v09.md`, `docs/p3/FINDINGS-gate-measurement-2026-11-29.md`.
- **2026-11-29 (session 9, cont.)** — **Calibration run 2c executed: panel FAILED, but on instrument power, not judgement.** Provider blocker dissolved (account-specific, not platform-wide — no credits added). Panel re-selected per D32 (AA's top six are now serverable, so the run-1 panel was indefensible): fable-5.2 64.8 / gpt-6.2-astra 62.2 / gemini-4-neon 61.5 / kimi-k3.1-pro 46.6 / muse-wonder 43.7. Amendments 2–4 committed before the run (panel B, audited schema → v0.4.0, rationale-only + paired-delta scoring, `max_tokens` 5000→16000, `reasoning.effort` pinned to `medium`). Run 2c: **90/90 verdicts, 0 errors, $7.68**. **C1 passed 15/15**; C2 (0/15) and C3 (1/15) failed because the *intact* v0.4.0 control emits **more** findings per verdict than the seeded variants (financials 5.7 vs 5.2; objects 6.5 vs 6.4) — no separating signal exists. **Two instrument defects named:** a *removed* field can only be detected by naming an absence in free prose, and a paired delta cannot isolate one finding inside five. **Substantive consequence: v0.4.0 is not converged** — 199 unverified findings across 45 control verdicts, so D28's "zero forced changes" gate would fail on the merits regardless of the panel. Fix direction: seed defects as *additions* of a named wrong field (C1's shape), and verify the control findings by reading before v0.5.0. `docs/p3/FINDINGS-gate-calibration-2c-2026-11-29.md`.
- **2026-11-29 (session 9)** — **Schema v0.4.0 written; all ten calibration-run gaps verified and encoded.** Step 3 of the "3 then 2" plan is complete. Every gap from `docs/p3/FINDINGS-gate-calibration-2026-11-28.md` §3 was verified verbatim against the corpus before encoding (`docs/schema/v0.4/FINDINGS-v04.md`, page numbers + quotes, OBSERVED/DERIVED/JUDGEMENT): nested risk headings (`subgroup_heading`), foreign-currency `Money` (`currency` + currency-agnostic `SourceUnit`, nullable `value_crore` with a cross-currency validator), insurer two-statement `FinancialYear` (`statement_kind`), `list[Financials]` + `ConsolidationBasis`, capital commitments, secured/unsecured borrowings, `LitigationAffects` enum with `subsidiary`, `RiskQuantification` replacing `is_quantified`, heading cap 400→1000, and `RiskFactor.body`. 12 new contract tests (135 total); v0.3.0 untouched. Next: Step 2 re-panel on HF Inference Providers.
- **2026-11-28 (session 8)** — **D32 unblocked: AA's public leaderboard suffices; no API key needed.** Captured a dated snapshot (`docs/p3/AA-snapshot-2026-11-28.md`): Claude Fable 5.2 / GPT-6.2 Astra / Gemini 4 Neon lead on intelligence (65/62/62); DeepSeek V4.1 Flash (this assistant) scores 32, and V4 Pro 23 — the concrete reason for D31's family exclusion. **Two constraints surfaced:** AA's catalogue runs ahead of the serving providers' (none of AA's top six appears on OpenRouter the same day), so panel selection is a two-source join whose result must be recorded; and the open-weight route caps panel strength well below frontier, a cost to disclose.
- **2026-11-28 (session 8)** — **D31 calibration attempt: VOID, and it found 8 real v0.3.0 gaps.** Pre-registered a 4-variant (C1 invented field / C2 destroyed unit+sign / C3 conflated proceeds / C4 control) × 3 docs × 5-model panel; run 1 lost 28/90 calls to OpenRouter `in_flight_budget_exhausted`, leaving C4 cells at 2/15 and 1/15 → void under the pre-registration. Blocked, not failed: measured in-flight allowance ≈ **$0.02/request** (2k prompt + 1k output passes, 4k + 2k fails) against a 25k-char section, on a key with $242/$250 credit remaining. Detection did work where it completed: **C1 15/15, C2 14/15**. The control (intact v0.3.0) produced **42 findings**, of which the convergent, verbatim-verified ones are real defects: nested `RiskFactor.group_heading` (all 4 families, HDFC Life p25–68), INR-only `SourceUnit` vs AED/MUR litigation amounts (Metropolis p20–49), insurer two-primary-statement `FinancialYear`, missing consolidated/standalone dimension, capital commitments, secured/unsecured borrowings, `LitigationCase.affects` subsidiary, and an over-length `RiskFactor.heading` limit. **v0.4.0 is needed before re-gating.** Two process corrections recorded in Amendment 1: the "C4 must be clean" criterion was invalid by construction (it assumed the schema was adequate — the thing under test), corrected to a paired-delta marker test; and a probe-scoping change forced by the provider. `docs/p3/FINDINGS-gate-calibration-2026-11-28.md`.
- **2026-11-28 (session 8)** — **D31: the schema gate is model-adjudicated (amends D28).** At the human's direction, "20 hand-checked documents" becomes a blind quorum of 5 frontier models from distinct families, **excluding the implementing assistant's family (`deepseek/*`)** so the draftsman does not sit on the jury. Rationale: 14,000 pages is not a human task, and a model with the document in context recalls disclosed fields better than a human skimming — the hand-check gate was measuring willingness to skim. **Bindings:** (1) family exclusion; (2) a **calibration precondition** — the panel must detect seeded schema defects at a pre-registered rate before any verdict counts, or the gate is void; (3) releases must disclose that schema adequacy was model-adjudicated. **Not amended:** gold labels stay human (AGENTS.md rule 2) — the quorum judges schema adequacy, never field values. The licensed claim is "zero schema changes were forced under a calibrated 5-model quorum", not "the schema was verified." New open item O23 (calibration protocol) must be pre-registered before the first real verdict.
- **2026-11-28 (session 8)** — **R6 down-weighting artifact shipped.** `scripts/14_boilerplate_minhash.py weights` emits `data/reuse/doc_weight.json` + `data/reuse/weights/<doc_id>.npz` (per paragraph: normalised-text hash, nwords, spread, weight). Policy `shingle.para_weight`: spread≤1 → 1.0, spread≥10 → α (default 0.3), linear between; J≥0.7. Result: **mean doc weight 0.9135**, 8.1% of words fully down-weighted, 360.1M → 329.0M tokens (8.6% reduction). **Honest limitation, now measured and printed:** a weight floor does not cap exposure — the largest template block is 1.0M tokens (0.28% of the corpus) and is still fed to the model 902×0.3 ≈ 271 effective times. `exposure_stats()` reports this. P4 should A/B a flat floor against sublinear `1/(1+log n)` or a per-template exposure cap. Also added the undeclared `numpy` dependency and re-locked. 123 tests.
- **2026-11-28 (session 8)** — **Re-parse finished; chapter segmentation run on fresh data; text-reuse (R5/R6) first pass.** The 1,947-doc re-parse completed cleanly (`1947 ok, 0 errors`, 19.1 h) with the header fix verified end-to-end; the 6.4 GB pre-header-fix fallback was deleted. `scripts/12_segment.py` ran over the fresh parse (1,947 docs, 28% fallback, 58,222 sections). Built `src/indcorp/ingest/shingle.py` (Broder 10-word shingles, bottom-k MinHash with m/k Jaccard, exact-match boilerplate counting) + `scripts/13_reuse.py`. **Full-corpus results:** 32 near-duplicate doc pairs at Jaccard ≥ 0.7 — all same-issuer refilings, **1 cross-split** (`kronox-lab-sciences` train↔dev, 0.730), 4 exact dups (3 look like spelling-variant duplicate listings). **Boilerplate measured two ways:** exact (byte-identical) **28.8% of paragraphs/doc at ≥2-doc recurrence**, and near-identical (10-word-shingle Jaccard clustering, `scripts/14_boilerplate_minhash.py`) **32.0% at J≥0.7** (24.4% word-weighted), 41.7% at J≥0.5, 52.2% at J≥0.3. **Neither reaches R5's "60–70%" — that estimate is semantic, not lexical; flagged for correction.** `docs/p2/FINDINGS-reuse-2026-11-28.md`. Next: manifest dedup audit + pick the R6 down-weighting definition.
- **2026-11-26 (session 6)** — **D30 exclusion taxonomy audited; 5 records reclassified.** Rendered the 20 `no_text_layer` PDFs and applied the current classifier: only **5** are title-proven non-offer scans (Cairn ×2 + Spice public notices, Emaar issue ad, Montecarlo objects-update); the other 15 are legitimate `addendum`/`abridged_prospectus` doc-types lost to a 1-page scan and stay `no_text_layer`. Added `"issue ad"`/`"update in the objects"` markers; relaxed the D30 contract from `absent ⟺ no_text_layer` to `absent ⇒ excluded (either reason)`. `no_text_layer` 20→15, `not_an_offer_document` 46→51, exclusions unchanged at 69. `docs/p1/FINDINGS-reclassify-2026-11-26.md`.
- **2026-11-20 (session 3, continued)** — **P1 started: SEBI source adapter verified and implemented.** Live shape confirmed (AJAX `getnewslistinfo.jsp`, `doDirect` paging, WAF needs `Referer`, detail-page iframe → PDF, embedded abridged-prospectus links); `SEBIAdapter.parse_listing/parse_detail/discover` written against saved fixtures, 7 parser tests, `implemented` flag; `01_snapshot.py fetch` runs end-to-end (discover → download → manifest → `02_verify` OK). BSE edge-blocked (Akamai 403), NSE URL pending. `docs/p1/FINDINGS-sources-2026-11-20.md`.
- **2026-11-20 (session 3)** — **O22 resolved → D27: Docling primary, VLM fallback.** Benchmarked Docling / Qwen2.5-VL-72B / olmOCR-2-7B on 10 table-heavy RHP pages (incl. the rotated-header table at JSW p350): `scripts/05_vlm_bench.py` + `scripts/06_vlm_eval.py`, findings in `docs/p2/FINDINGS-vlm-bench-2026-11-20.md`. Docling and Qwen tied at **0 hallucinated digits**; olmOCR emitted 6 numbers absent from the text layer and returned **empty output on the widest table** (JSW p441). Docling chosen as the free, CPU-only, markdown-emitting primary parser; VLM path retained only as an OCR fallback (not yet benchmarked — no scanned docs in the sample set).
- **2026-11-19 (session 2)** — **Schema v0.2.0 and v0.3.0 written; cross-check harness built and run.** v0.2 applies the six FINDINGS-batch2 corrections (RiskCategory enum removed for verbatim `group_heading`; three checks demoted ALWAYS→CONDITIONAL; `UseOfProceeds.proceeds_received` + nullable money + `GapReason.NOT_APPLICABLE_TO_OFFER`; `SellingShareholder` gains `promoter_group`; `BlankToken` enum; `ShareholdingLine.shares` note). v0.3 adds `Offer` share-count fields (fresh/OFS/total) for C3's counts-vs-amounts reversal. `scripts/04_crosscheck.py` (D25) built on HF Inference Providers; the 14-row claims ledger cross-checked **8/8 unanimous supported, 0 contradicted**. 26 contract tests. Phase table above and `docs/status.md` are current.
- **t12** — **Schema v0.1.0 written** (`docs/schema/v0.1/drhp.py`), applying all six changes from the document walkthrough: `placeholders` and `caveats` as parallel channels, `UseOfProceedsItem` split into project cost / deployed / from-proceeds / from-other-sources, `severity`+`subcategory` removed, pre-issue `ShareholdingLine.shares` restored, `CheckId` split into numeric/assertional/structural with `CHECK_SPEC` computability metadata. Also added `Money.source_repr` (sign-loss detection), `Qualifier` (ceilings vs point values), `SellingShareholder`, `Offer.offer_type`, `GapReason.NIL_IN_CATEGORY`. 13 checks, 2 marked PROSPECTUS_ONLY. 27KB JSON Schema — still inside constrained-decoding budget. Contract locked by `tests/test_schema.py` (18 tests passing). `docs/schema/README.md` adds versioning rules. **P3 schema work is not done:** v1 needs a financial-services issuer and an OFS-heavy issuer.
- **t11** — **Schema v0 validated against a real document** (JSW Cement RHP, 774pp). Findings recorded in `docs/schema/v0/FINDINGS-jsw-cement.md`. Project scaffolded (`AGENTS.md`, `README.md`, package layout, polite fetcher, hash-pinned manifest, verify script, 7 passing tests). Four schema changes required before v1: **(a) `[●]` placeholder state** — an RHP is filed pre-pricing, so Net Proceeds, price band, share counts and GCP are all deliberately blank; today the schema would fabricate a number or log a false gap. **(b) `UseOfProceedsItem` conflates project cost with proceeds allocated** (₹26,972m project funded by ₹8,000m proceeds + ₹6,569m loan). **(c) drop `severity` and `subcategory`** — the document explicitly disclaims quantification and has only 3 ICDR groupings; both fields were invented. **(d) checks need RHP-vs-Prospectus computability metadata** — R1/R2 are dead on every RHP. Also discovered a genuinely new check class: **placeholder bound satisfiability** (GCP ≤ 25% of gross proceeds is provable without any placeholder value). **Document length was underestimated 2.2×: ~545k tokens, not 150–250k** — chunking argument strengthened.
- **t10** — All 14 decision-list items answered; **P0 closed**. Name confirmed as `munim` under HF org `munim-lm` (D21). Publication set to blog + arXiv workshop paper (O11), with a realistic 3–4 week writing budget flagged. O17 "tuned RAG" defined concretely (section-aware chunking, hybrid BM25+dense, reranker, shared prompt/schema, generous top-k). O13 text-only for v1, O14 char offsets + bbox where available, O21 corpus search at implementation start, O4 pilot-5-first. §4 restructured into open/resolved. Schema v0 drafted at `docs/schema/v0/drhp.py`.
- **t9** — User confirmed items 1–6 of the decision list: O15 → **(c)** trained reconciliation; O2 DRHP-only; O3 draft approved; O8 snapshot approved; O10 ship-PDFs agreed; O6 → D23 (two-teacher) + D24 (AA-driven selection, MCP available at `mcp.artificialanalysis.ai/mcp`). Items 7–14 still awaiting reply. **Revised teacher budget**: `notes.pdf`'s $150–300 holds only with prompt caching; uncached is ~$405 before retries.
- **t8** — Resolved O5/O7/O16/O18/O19/O20 on delegated authority (D15–D20). Name fixed as `munim` (D21), trademark caveat recorded in `§11`. Added kill criteria (D22, `§10`). O4 deferred to implementation alongside new O21 (search for pre-annotated corpora). **Corrected an earlier error**: D18 previously claimed parsed text "sidesteps" copyright — it does not; it is a derivative of the same work.
- **t7** — Single 8B@BF16 tier confirmed; edge and consumer-GPU dropped (D13), 1.7B release tier dropped (D14), O1 closed. Opened O15–O20. **Flagged O15 as an internal contradiction**: cross-chapter reconciliation was named the differentiator, but a 600-page / 150–250k-token document cannot fit an 8B model's 32k context, so reconciliation must become an explicitly trained task or the claim must be dropped.
- **t6** — Added D12 (vision at ingestion, text at training) and D13 (two tiers / three deployment stories). Revised R2 from "open risk" to "mitigated by D12, but must be measured". Opened O13 (VLM base as v2) and O14 (provenance unit for the vision path). Noted that 8GB is an inference budget, not a training one.
- **t5** — Created. Locked D1–D11 from planning discussion. Opened O1–O12. Added risk register (R1–R10) and the unresolved checklist. Noted that no repo scaffold exists on disk yet.
