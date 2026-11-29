# Pre-registration v6 — gate 4: 3-model panel, concept clustering (2026-11-29)

**Status: FROZEN BEFORE THE RUN.** To be executed in the next session. Supersedes
`GATE-preregistration-v5-gate3-2026-11-29.md`.

## 1. Why this version exists

Gate 3 was **VOID** (spend cap $85 exceeded at $85.04; Pine Labs cut to 2/5 sections). Its 18
candidates are leads. While triaging them, two measurement problems surfaced that change the
protocol, not the schema.

### 1.1 The clustering measure was measuring phrasing, not agreement

The convergence filter used **difflib ratio ≥ 0.55 on the finding text**. Measured consequence:
`gpt-6.2-astra` produced **48.8% of all gate-3 findings but appeared in only 10/18 candidates**.
It is not noisy — its verdicts name the same substances. On the 8 candidates it was absent from,
**4 of 4 sampled had keyword overlap of 6–14 of the disclosure's keywords** in its own verdict.
It words findings differently, so they never joined a cluster.

### 1.2 And the choice of measure moves the result by 3×

Re-clustering the **same 475 gate-3 verdicts** (`scripts/19_recluster.py`, no new spend):

| measure | candidates at ≥4/5 |
|---|---|
| text difflib ≥ 0.55 (shipped) | **18** |
| concept Jaccard ≥ 0.40 | 14 |
| concept Jaccard ≥ **0.35** (adopted) | **31** |
| concept Jaccard ≥ 0.30 | 44 |

**A gate verdict that swings from 14 to 44 on an unprincipled parameter is not a verdict.** The
measure is therefore a protocol parameter, pinned here at **Jaccard ≥ 0.35 of content tokens**
(stop-words and words of ≤3 chars removed).

### 1.3 What the extra candidates turned out to be

21 candidates appear under concept clustering that text clustering never surfaced. They are not
junk — they include:

* **`[5/5]` "Who bears the Offer expenses: the Selling Shareholders, pro rata to their Offered
  Shares"** — HDFC Life. **This item was REJECTED at gate 1 and carried forward under §4.4.** Under
  concept matching it is the single strongest signal in the run, at **5/5 and across four
  documents** (HDFC Life, IRCON, HDB Financial, Hathway).
* `[5/5]` HDB Financial — allotment-by-allotment share capital history
* `[5/5]` GMR — borrowings split long-term / short-term
* `[5/5]` Metropolis — creditor materiality as 5% of consolidated trade payables
* `[4/5]` Hathway — facility-level borrowing detail with a **named lender (ICICI)** — the item
  v0.9.0 held out as "0 verified instances; the data is in tables". It exists in the prose.
* `[4/5]` SAEL — **Emphasis of Matter** paragraphs, distinct from "Other Matters"
* `[4/5]` BPTP — aggregate fund requirement across all objects
* `[4/5]` House of Pearl — Green Shoe sized as an **absolute share count**, not only a percentage

**Do not act on these in this version.** They are candidates under a changed measure, and acting on
a changed measure before the run is how a protocol gets fitted to its results. They are recorded so
the next session knows what to expect and cannot be surprised into an ad-hoc fix.

## 2. The change: 3-model gate panel

| | gate 1–3 | gate 4 |
|---|---|---|
| models | 5 | **3** |
| calls | 490 | **294** |
| est. cost | ~$100 | **~$60** |

`GATE_PANEL = claude-fable-5.2 · gemini-4-neon · muse-wonder`.

**Grounds (measured):** recall saturates — gemini appeared in **18/18** gate-3 candidates,
fable 17/18, muse 16/18; kimi 15/18; gpt 10/18. A 3-member panel covers the same subjects at 60% of
the cost.

**Disclosed limitation, and it matters:** the decision to drop `gpt-6.2-astra` rests on coverage
measured with the *text* clusterer, which penalised exactly that model. Under concept clustering its
value is higher than that measurement showed. **The 3-model panel is therefore provisional** until a
concept-clustered run confirms it, and no release claim may cite panel size as validated.

**The 5-member panel is retained for calibration** (D31 binding 2 needs a 5-model quorum to certify
the judges). Only the gate runs on 3.

## 3. Unchanged

* **Schema:** v0.9.0, audited in full (all four channels).
* **Prompt:** pre-registration v2 (open findings + three directed axes); `temperature=0`,
  `max_tokens=16000`, `reasoning.effort="medium"`.
* **Sections:** risk, financials, objects, legal, capital — 98 probes, 25,000-char cap,
  `SECTION_FALLBACKS` for pre-2016 chapter keys.
* **Convergence threshold:** ≥4 of the panel on the same (document, section). With 3 models that is
  effectively near-unanimity; if that proves too strict it must be re-pre-registered, not lowered
  mid-run.
* **Criterion for a forced change:** exists verbatim on a stated page, cannot be held by the four
  channels, and needs a new field or changed semantic rather than a caveat.
* **The 3-document rule** for encoding (`v0.9/FINDINGS-v09.md` §2).

## 4. Known rejections — one now contested

§4.4 carried five rejections. **#1 (offer expenses borne by the Selling Shareholders) is now
contested**: under the corrected measure it scores 5/5 across four documents, where the original
rejection rested on it being qualitative prose in a single document.

**This pre-registration does not reverse it.** Reversing a rejection on a re-measure, before
re-running, is precisely fitting the protocol to the result. Instead:

* gate 4 runs **without** the §4.4 exclusion list, so the panel's raw view is recorded;
* the next session adjudicates offer-expenses explicitly, with the four documents read, and either
  encodes an `expense_bearer` structure or re-rejects with the multi-document evidence in hand.

The other four rejections (wilful defaulter, no dividends, pending-deployment instruments, Board
material-developments statement) remain and may be re-flagged without being re-accepted.

## 5. Void rules and the cost lesson

* Cap **$75** (3-model run measured at ~$0.20/call ⇒ 294 calls ≈ $59; the margin absorbs the
  larger v0.9.0 prompts). A run that exceeds its cap is **void** — that is what voided gate 3.
* **Pine Labs' three unrun probes run first** this time; do not leave a document at 2/5 sections.
* A document with **fewer than 3** probed sections cannot pass.

**Three cost estimates were wrong this session** ($8→$13, $78→$85, and the gate-2 $68→$78). Each was
under-estimated in the same direction: prompt growth from a bigger schema. Estimate from a measured
per-call figure, then add 20%.

## 6. What gate 4 can conclude

* **Zero verified forced changes** ⇒ v1.0.0 may freeze, with the claim limited to: three high-value
  sections, a 3-model panel, concept clustering, and the panel-size and axis limits disclosed.
* **Any verified forced change** ⇒ the loop continues; the candidates are now measured by a
  phrasing-independent rule, which is the point of changing the measure.
* **Either way**, the axis instrument's known blind spot (`v0.8/FINDINGS-v08.md` §H19 — it did not
  catch a missing enum member) carries into every downstream statement.
