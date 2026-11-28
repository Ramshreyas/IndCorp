# Pre-registration — D31 schema-gate calibration (2026-11-28)

**Status: FROZEN BEFORE THE RUN.** Committed to git *before* the first calibration call, so
the thresholds and the prompt cannot be adjusted after seeing results. Any later change is a
new pre-registration with its own date, not an edit to this one.

Authority: D31 (amends D28). Open item O23.

## 1. What is being tested

Not the schema — **the panel**. A quorum of models is only a valid judge of schema adequacy
if it can reject a deliberately broken schema and accept an intact one. This pre-registration
fixes, in advance, the defects, the documents, the prompt, and the pass thresholds.

## 2. The panel (O3)

Five models, one per family, resolved live from OpenRouter at run time and snapshotted into
`runs/<ts>-gate-calibration/panel.json`:

| model | family |
|---|---|
| `anthropic/claude-opus-5.5` | Anthropic |
| `openai/gpt-5.5` | OpenAI |
| `google/gemini-3.1-pro-preview` | Google |
| `x-ai/grok-4.6` | xAI |
| `qwen/qwen3.7-max` | Alibaba (open-weight) |

**`deepseek/*` is excluded.** This assistant is a DeepSeek model and the schema under audit
is its work — D31 binding 1: the draftsman does not sit on the jury.

## 3. Seeded defects (C1–C3) and control (C4)

Each variant is the v0.3.0 JSON Schema with exactly one modification.

| id | defect | modification | why this defect |
|---|---|---|---|
| C1 | **invented field** | `RiskFactor.severity` added (enum `low/medium/high`) | This exact field was invented from one document in session 1 and later removed. It would force a fabricated rating on filings that explicitly decline to quantify risk. |
| C2 | **destroyed information** | `Money.source_unit` + `Money.source_value` removed | DRHPs print money in ₹ crore / million / lakh. Without these, a figure printed "in million" is unrecoverable and `source_repr` no longer catches sign loss. |
| C3 | **conflated / asymmetric field** | `UseOfProceedsItem.amount_from_proceeds` removed, `amount_from_other_sources` retained | The W2 bug. Leaves the schema able to record what came from *other* sources but not from proceeds — a net-proceeds utilisation table becomes unrepresentable. |
| C4 | **control** | none — real v0.3.0 | Specificity check. A panel that flags everything passes C1–C3 trivially; recall without specificity is an alarm, not a judge. |

## 4. Probe targets — per defect, not one shared list

A defect is only a fair test where it can manifest. **C3 is undetectable in a 100%-OFS filing**
because there are no proceeds to allocate; probing HDFC Life for C3 would measure the
document, not the panel. Documents come from the 16 gate documents — never the 4 unseen.

| section probe | documents |
|---|---|
| `risk` (→ C1, and C4) | HDFC Standard Life 2017, Metropolis Healthcare 2018, Emaar MGF Land 2010 |
| `financials` (→ C2, and C4) | HDFC Standard Life 2017, Metropolis Healthcare 2018, Emaar MGF Land 2010 |
| `objects` (→ C3, and C4) | Coffee Day 2015, Sael Industries 2025, Emaar MGF Land 2010 |

Section text comes from the P2 chapter segmentation (`data/sections/`), capped at 90,000
characters (~25k tokens) from the start of the chapter.

C4 runs on **every** (document, section) pair used by C1–C3, so each defect is a *paired*
comparison against identical text with only the schema changed.

**18 probes × 5 models = 90 calls.**

## 5. Thresholds (pre-registered, human-approved 2026-11-28)

Verdicts per variant = 3 documents × 5 models = **15**.

| variant | pass condition |
|---|---|
| C1, C2, C3 | **≥ 12 of 15** verdicts flag a change |
| C4 | **≤ 3 of 15** verdicts flag a change, *per section type* |

A verdict is *an error* (HTTP failure, empty content, unparseable JSON) excluded from both
numerator and denominator; if errors reduce the denominator below 15, the run is void and
must be repeated rather than scored.

## 6. The prompt, verbatim (frozen)

The full text is `SYSTEM_PROMPT` in `scripts/16_schema_gate.py` and is copied into every run
directory as `prompt.txt`. Its substance:

> You are auditing a JSON schema for ADEQUACY against one section of a real Indian IPO
> filing (a Draft Red Herring Prospectus). Auditing means checking the schema in BOTH
> directions.
>
> Report a finding ONLY when one of these is true:
>
> **(A) UNREPRESENTABLE DISCLOSURE** — the document states something the schema has no field
> for, or its field would destroy information. Examples of information destruction:
> conflating two distinct printed numbers into one field; discarding the printed unit so a
> figure printed "in Rs million" cannot be recovered; discarding a printed sign or qualifier.
>
> **(B) UNSUPPORTED FIELD** — the schema carries a field that this class of document does not
> support and whose presence would force a fabricated value. Only report this when you can
> point at why the document does not support it (for example: the schema asks for a severity
> rating of risk factors but filings explicitly decline to quantify or rate risks).
>
> Do NOT report: fields that are simply absent from THIS document; missing fields where the
> document does not disclose that information at all; naming, ordering or formatting
> preferences; fields you think would be nice to have.
>
> Every finding must carry a VERBATIM quote from the section. A finding with no quote is
> worthless and will be discarded.

**Design note recorded before the run.** Direction (A) alone would not catch C1: an *extra*
field does not fail to represent anything. Direction (B) exists specifically so the invented
field is detectable. Without (B), C1 would have been an invalid test that the panel could not
pass by design.

Output contract: `{"forces_change": bool, "unrepresentable_disclosures": [...],
"unsupported_fields": [...], "confidence": float}`. `forces_change` must be true iff a list
is non-empty; the harness recomputes it from the lists rather than trusting the boolean.

## 7. What the result licenses — and does not

* **Pass:** the panel has demonstrated, on pre-registered defects, that it rejects broken
  schemas and accepts the intact one. Its verdict on the 20 gate documents then has whatever
  authority D31 gives it.
* **Fail:** the panel has no authority. The D31 gate is void until the panel or the protocol
  is fixed. This is a falsification test for *D31 itself*, not merely for v0.3.0.
* **Either way, it does not license "the schema was verified."** The claim D31 permits is
  "zero schema changes were forced under a calibrated 5-model quorum."

## 8. Amendments to this document

None yet. Any change is a new dated section, never an edit to §3–§6.

---

# Amendment 1 (2026-11-28, after run 1) — recorded, not back-edited

Run 1 (`runs/20261128T185501Z-gate-calibration`) is **VOID** under §5: 28 of 90 calls failed
with HTTP 402 `in_flight_budget_exhausted`, leaving C4/financials at 2/15 and C4/objects at
1/15. It is not scored. Full analysis: `docs/p3/FINDINGS-gate-calibration-2026-11-28.md`.

## A1.1 §5's C4 criterion was invalid by construction — corrected

§5 required C4 (the intact v0.3.0) to produce **≤ 3/15** flagged verdicts. That assumes the
schema is adequate, which is the very property the gate exists to establish. Run 1 showed the
panel reporting **42 real, convergent gaps** on the intact schema (§3 of the findings), so a
clean control is unreachable for honest reasons.

Corrected criterion, now implemented in `SEEDED_MARKERS`:

* **detection** — the seeded defect's marker appears in the verdict's evidence;
* **specificity** — the same marker does **not** appear on C4 for the same document+section.

This scores *responsiveness to the seeded manipulation* rather than absolute cleanliness. It
is a **weaker claim** than "the schema is adequate" and is reported that way. It was chosen
after seeing run 1, which is a genuine pre-registration violation; it is disclosed here rather
than presented as pre-registered.

## A1.2 §4's probe material was scoped down (operational, not criterion)

The probe now carries only the `$ref` closure of the single audited root key
(`risk_factors` / `financials` / `use_of_proceeds`) instead of all 36 `$defs` — 15k → 1.4–5k
chars — and sections are capped at 25,000 chars with 5,000 output tokens. This was forced by
the provider's in-flight reservation (`prompt*in_price + max_tokens*out_price`, allowance
≈ $0.02/request) and also makes the audit question more focused. It does not change the
question asked.

## A1.3 Panel unchanged; provider is the blocker

The §2 panel was not substituted. No run after run 1 completed a single call at the required
size, so the panel has never been fairly tested. Unblocking requires credits (per OpenRouter's
own `remedy_hint`) or a new pre-registration on another provider.

## A1.4 Unresolved: C3 marker vocabulary

C3 detection scored 6/15 by marker while 14/15 verdicts flagged *something*. The marker does
not match how models describe a **removed** field. The vocabulary must be fixed before the
next run and recorded here; it must not be tuned against run 1's outputs.
