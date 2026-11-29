# Pre-registration — the D28 gate on 20 documents (2026-11-29)

**Status: FROZEN BEFORE THE RUN.** Committed to git before the first gate call, so the criterion
cannot be adjusted after seeing what the panel reports.

Authority: D28 (the gate), D31 (model-adjudicated, calibrated quorum), D32 (panel from AA data).
Calibration is satisfied — `docs/p3/FINDINGS-calibration-closed-2026-11-29.md`.

## 1. The question

D28: do the 20 stratified documents **force zero schema changes**? This is the P2 exit gate and the
condition for freezing the schema at v1.0.0.

The schema under audit is **v0.5.0**, audited **in full** (all four parallel channels visible —
Amendment 5; the absence of those channels invalidated runs 1–2c).

## 2. The panel

`anthropic/claude-fable-5.2` (AA 64.8) · `openai/gpt-6.2-astra` (62.2) · `google/gemini-4-neon`
(61.5) · `moonshotai/kimi-k3.1-pro` (46.6) · `meta/muse-wonder` (43.7). Five families;
`deepseek/*` excluded (D31 binding 1). Snapshot: `AA-snapshot-2026-11-29.md`.

Prompt: **pre-registration v2** (`GATE-preregistration-v2-2026-11-29.md`), i.e. open-ended findings
**plus** three directed axis answers. Generation identical to the calibration: `temperature=0`,
`max_tokens=16000`, `reasoning.effort="medium"`.

## 3. Scoping — 3 sections per document

A DRHP is 500–900 pages; one prompt cannot hold it. Each document is probed on the same three
sections the calibration validated, at the same 25,000-character cap:

| section | Schedule VI key | present in |
|---|---|---|
| risk factors | `section:II` | 18/20 |
| financial statements | `section:V` | 17/20 |
| objects of the offer | `objects` | 19/20 |

**54 probes × 5 models = 270 calls, ≈ $40.** A section the segmenter did not produce is recorded as
a **coverage gap**, never silently dropped (§5). One document (`nuziveedu-seeds`, 2015) has only one
of the three; that is a segmentation limitation, recorded, not a pass.

**Disclosed limitation:** three sections are not the whole document. A gap that manifests only in
an unprobed chapter (capital structure, promoters, litigation, RPT, approvals, industry) will not be
found by this gate. The claim is therefore *"zero forced changes across the 20 documents on the
three highest-value sections"*, not "across the whole documents".

## 4. The criterion — candidates ≠ forced changes

**A finding is not a forced change.** The control arm produced 125 findings across 45 verdicts in
calibration run 7, most of them complaints the schema's own channels already answer. So:

**4.1 Candidate gap.** A finding reported by **≥ 4 of 5 model families** on the same
(document, section), where similarity is ≥ 0.55 on normalised text (`difflib` ratio).
Convergence makes a finding *worth reading*; it never makes it true.

**4.2 Verified gap.** A candidate becomes a forced change only if a session **reads the document**
and establishes all three of:

1. the disclosure exists, with a verbatim quote at a stated page;
2. the schema **cannot represent it** — including via `caveats`, `disclosure_gaps`,
   `placeholders` and `evidence`, which are the channels built for exactly this;
3. representing it needs a **new field or a changed field semantic**, not a caveat.

**4.3 Verdict.**
- **PASS:** zero verified gaps across all 20 documents. The schema may then be frozen at v1.0.0.
- **FAIL:** ≥ 1 verified gap. The schema changes, and the gate is re-run on the new version after
  a fresh pre-registration.

**4.4 Axis signals are evidence, not verdicts.** If ≥ 4/5 families answer an axis "broken" on a
document, that is strong evidence the schema fails that axis *for that document* — but it is still
a candidate under 4.2 until verified. In particular an axis answer cannot by itself force a field.

## 5. Void and coverage rules

- A (document, section) with fewer than 5 completed verdicts is **void**; that document is
  re-run before any verdict is issued. A `402` or empty response is an error, not a finding.
- A document with **fewer than 2** probed sections is flagged as a coverage gap and **cannot count
  as passing** — an unprobed document is not a clean one.
- Spend is capped at **$60**; the harness stops and the run is void if that is exceeded.

## 6. The 4 unseen documents

`aster-dm-healthcare` (2017), `sahara-prime-city` (2009), `tata-capital` (2025 revised DRHP),
`nuziveedu-seeds` (2015).

**Disclosed, not glossed:** these have been *machine-processed* twice already — the OFS detector
read 400 KB of each front matter (session 8) and the chapter segmenter indexed all of them
(session 8). Every one of those passes reduced content to a boolean or a page span and was logged.
**No human and no model has read their content.** This gate is the first read. Any further automated
pass that touches them must be logged the same way.

## 7. Prior expectation, stated before the result

**The honest prior is that this gate will FAIL on its first run.** v0.5.0 absorbed six gaps found
by the calibration control arm in one section each; 20 documents × 3 sections is a much wider net,
and the schema is a draft. Recording this now so a failure is read as the gate working, not as
something to explain away — and so a pass is not quietly reinterpreted as easier than it is.

## 8. What this licenses

Whichever way it goes:

* **PASS** licenses: "zero schema changes were forced by 20 stratified documents, on three
  high-value sections each, under a calibrated 5-model quorum answering directed questions."
  **Not** "the schema was verified", and not "on the whole documents".
* **FAIL** licenses nothing except a list of candidate gaps, each requiring verification by
  reading before it enters the schema.
* In both cases **gold labels remain human** (AGENTS.md rule 2). The quorum judges schema
  adequacy, never field values.
