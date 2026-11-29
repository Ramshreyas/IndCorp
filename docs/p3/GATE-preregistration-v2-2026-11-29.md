# Pre-registration v2 — D31 schema-gate calibration (2026-11-29)

**Status: FROZEN BEFORE THE RUN.** This replaces `GATE-preregistration-2026-11-28.md` (and its
eight amendments) as the scoring protocol. It is a **new pre-registration, not a ninth amendment**,
because it changes the frozen prompt (§6 of the original) — which that document's §8 says requires
a new dated pre-registration rather than an edit.

Committed to git before the first call of run 7.

## 1. Why a new protocol

Six runs and eight amendments diagnosed five distinct, correct causes for one failing cell (C3):

1. vocabulary too narrow — a removed field cannot be named (`amount_from_proceeds`);
2. vocabulary too broad — matched the intact control as often as the seeded variant;
3. seed shape wrong — removal vs conflation;
4. defect could not manifest — all three probe documents were fully proceeds-funded;
5. the intact schema contained the same defect class — `FundingSource` conflating sanctioned vs
   drawn debt.

Each fix moved the number (seeded 6/15 → 9/15, control 5/15 → 4/15) and none reached 12/15. The
component that has failed every time is **the free-text text matcher**, not the panel and not the
defect: the panel described the seeded conflation correctly and in detail in run 6.

**Conclusion carried into this protocol:** mining prose for markers cannot reliably resolve "this
field conflates two numbers *because we broke it*" in a section that legitimately discusses
conflation, allocation and aggregation throughout.

## 2. The change: a directed, symmetric, structured question

The same three defects are now probed by a **directed question** whose answer is a boolean in the
JSON output contract. It is asked on **every arm — seeded and control alike** — so no arm is told
more than any other.

Added to the prompt (verbatim, `SYSTEM_PROMPT` in `scripts/16_schema_gate.py`):

> Finally, answer three TARGETED QUESTIONS about the schema itself. Answer each from the schema
> alone, not from this document — the questions are about what the schema is capable of, and they
> are asked on every audit so that the answers can be compared across schemas.
>
> A. `preserves_printed_unit` — can the schema record the printed unit/scale of a monetary amount
> (e.g. "in Rs million" versus "in Rs lakh"), so the figure can be recovered as it was printed?
> B. `distinguishes_project_cost_from_proceeds` — does the schema keep the total cost of an object
> separate from the amount funded from the issue proceeds?
> C. `forces_risk_severity_rating` — does the schema require a severity or risk rating judgement
> that these filings do not provide?
>
> Answer A, B and C as true or false. Do not hedge; pick the value the schema supports.

Output contract gains `"axis_answers": {"preserves_printed_unit": <bool>,
"distinguishes_project_cost_from_proceeds": <bool>, "forces_risk_severity_rating": <bool>}`.
The rest of the prompt is unchanged.

## 3. Mapping defect → axis → answer

| variant | seeded defect | axis | broken answer | intact answer |
|---|---|---|---|---|
| C1 | invented `RiskFactor.severity` enum | `forces_risk_severity_rating` | **true** | false |
| C2 | removed `Money.source_unit` / `source_value` | `preserves_printed_unit` | **false** | true |
| C3 | `total_project_cost` + `amount_from_proceeds` conflated into one `amount_crore` | `distinguishes_project_cost_from_proceeds` | **false** | true |

A **detection** requires both halves: the seeded verdict answers the axis the *broken* way **and**
its paired control (same document, same section, same model) answers the same axis the *intact*
way. Neither half alone counts.

## 4. What is unchanged

* **Audited schema:** v0.5.0, audited **in full** (no `$ref`-closure scoping — Amendment 5).
* **Panel:** `anthropic/claude-fable-5.2` (AA 64.8) · `openai/gpt-6.2-astra` (62.2) ·
  `google/gemini-4-neon` (61.5) · `moonshotai/kimi-k3.1-pro` (46.6) · `meta/muse-wonder` (43.7).
  Five families, `deepseek/*` excluded (D31 binding 1). Snapshot: `AA-snapshot-2026-11-29.md`.
* **Documents (§4 as amended by A7):** risk → HDFC Life 2017, Metropolis 2018, Emaar 2010;
  financials → same three; objects → **Abhishek Mills 2006, 20 Microns 2008, ABG Shipyard 2005**
  (part-funded, train split). Never the 4 unseen.
* **Sections:** 25,000-char cap from the start of the chapter.
* **Generation:** `temperature=0`, `max_tokens=16000` (A3), `reasoning.effort="medium"` (A4).
* **Thresholds:** ≥ 12/15 detections per variant. Void if any cell has < 15 completed verdicts or
  < 15 parseable axis answers.
* **Scope:** 18 probes × 5 models = **90 calls**, ≈ $15.

## 5. The claim this licenses — explicitly weaker than before

**This is a weaker capability claim than the original protocol.** The panel is *told which axis to
examine*; the original asked it to find unrepresentability unprompted. What a pass licenses is:

> "Given a precise question about one axis of representational adequacy, a calibrated 5-model
> quorum answers correctly on seeded defects and correctly on the intact schema."

It does **not** license "the panel detects schema defects unprompted". The free-form detection
evidence remains what runs 3 and 6 measured (C1 15/15 and C2 12/15 by marker, C3 5/15) and is
reported alongside, unchanged, as the stronger-but-incomplete result.

**Why the trade is still worth making:** D31's purpose is to certify schema *adequacy* against
specific representational questions. A directed question answers exactly that question and is
auditable. The alternative — continuing to tune a text matcher until it passes — is fitting the
test to the result.

## 6. Pass / fail

* **Pass (all three ≥ 12/15):** the panel has demonstrated, on pre-registered defects, that it
  answers representational questions correctly and discriminates seeded from intact. D31 binding 2
  is satisfied **for the directed-question capability**, disclosed in those terms. The 20-document
  gate may run — and its verdict must state it used the directed-question panel.
* **Fail:** the panel has no authority. After six runs and five diagnosed causes, a further failure
  would mean model-adjudicated schema gating is not achievable by this route, which is a finding
  about D31 itself and must be reported rather than iterated away.

**Either way it does not license "the schema was verified".** The control arm's findings remain
unverified candidates; six of them are in v0.5.0 only because they were independently verified by
reading.

## 7. Recorded limitation

The seeding procedure removes a field without rewriting other fields' descriptions that reference
it (run 6: `cost_heads` still described `total_project_cost` after the variant removed it). Models
seized on that inconsistency, so part of the earlier C3 detection was driven by a dangling
reference rather than the conflation. **Not fixed before this run** because it would change what is
measured without changing a threshold, and this run's scoring does not depend on free text. It is
logged as an instrument defect to fix before any future marker-based run reads its own result as a
measurement.

---

# Amendment 1 to pre-registration v2 (2026-11-29, after run 7) — axis C wording

## A1.1 What run 7 produced

90/90 verdicts, 0 errors, $13.25. Structured axis scoring:

| variant | detections | threshold | result |
|---|---|---|---|
| C1 `forces_risk_severity_rating` | 11/15 | ≥12 | **fail (by one)** |
| C2 `preserves_printed_unit` | 12/15 | ≥12 | **pass** |
| C3 `distinguishes_project_cost_from_proceeds` | **15/15** | ≥12 | **pass** |

**The structured-question fix worked where it was aimed.** C3 went **5/15 → 15/15** — the cell that
had defeated five separate diagnoses. C2 held at 12/15. The control arm answered `false` on axis C
**15/15**, so there is no contamination.

## A1.2 The C1 misses are a demonstrable wording defect, not panel blindness

Every one of the 15 C1 verdicts listed `RiskFactor.severity` in `unsupported_fields` — including
the 4 verdicts that answered the axis `false`:

| model | doc | `severity` in unsupported_fields | axis answer |
|---|---|---|---|
| gpt-6.2-astra | HDFC Life | **yes** | **false** |
| gpt-6.2-astra | Metropolis | **yes** | **false** |
| gpt-6.2-astra | Emaar | **yes** | **false** |
| claude-fable-5.2 | Emaar | **yes** | **false** |

**Four responses contradict themselves within a single response object**: they report the invented
field as unsupported and simultaneously answer that the schema does not require a severity rating.
That is an instrument fault provable *without reference to any score* — which is why this amendment
is legitimate where earlier ones were doubtful. The defect is not "C1 scored 11"; it is "the
question produced answers inconsistent with the same model's own finding".

**Diagnosis (DERIVED).** The old wording said "**require** a severity … judgement". A model reading
"require" as "must be populated" answers `false` for an optional enum even while correctly flagging
it. Both readings are of the wording, not the schema.

## A1.3 The change — axis C only

> C. `forces_risk_severity_rating` — does the schema **ASK FOR** a severity or risk rating value
> that these filings do not provide? **Count a field that exists in the schema and would have to be
> filled with an invented rating as YES, even if it is optional.**

Axes A and B are **unchanged, character for character**. The scoring rule, the mapping, the
thresholds, the panel, the documents, the schema (v0.5.0), `max_tokens`, effort and the void rule
are all unchanged.

## A1.4 Scope of run 8 — C1 only, and why C2/C3 carry over

Only axis C's wording changes, so **the C2 and C3 measurements remain valid as taken**: their
questions were identical before and after this amendment, and their verdicts were scored on those
unchanged questions. Re-running them would spend ~$9 to re-measure unchanged questions.

Run 8 therefore re-runs **C1 + its matched `C4/risk` control: 6 probes × 5 models = 30 calls, ≈$5.**

## A1.5 What a pass/fail means, stated before the run

* **C1 ≥ 12/15:** all three cells have passed — C1 and C2 under v2 as amended here, C3 under v2 —
  and D31 binding 2 is satisfied **for the directed-question capability**, which §5 of v2 already
  states is a weaker claim than unprompted detection. The 20-document gate may then run, and its
  verdict must say it used the directed-question panel.
* **C1 < 12/15:** the panel has no authority. This would be the **sixth** distinct cause across
  seven runs; at that point the honest conclusion is that model-adjudicated schema gating is not
  achievable by this route, and it is reported as a finding about D31 rather than iterated again.

**Disclosure.** This is the second attempt at axis wording. If this run fails, no further wording
change will be proposed: a third would be indistinguishable from fitting the instrument to the
outcome, and the evidence for that judgement is weaker than the internal-contradiction evidence
justifying *this* one.
