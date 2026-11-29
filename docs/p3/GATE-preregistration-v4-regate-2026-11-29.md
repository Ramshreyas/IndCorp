# Pre-registration v4 — the D28 RE-GATE on v0.6.0 (2026-11-29)

**Status: FROZEN BEFORE THE RUN.** Committed before the first re-gate call. Supersedes
`GATE-preregistration-v3-gate-2026-11-29.md` for the second gate.

## 1. What changed since the first gate, and why

Gate 1 (v0.5.0) returned **FAIL with five forced changes**
(`docs/p3/GATE-verdict-2026-11-29.md`). v0.6.0 absorbs all five
(`docs/schema/v0.6/FINDINGS-v06.md`). Three things change in the protocol:

1. **The audited schema is v0.6.0.**
2. **Five sections are probed, not three.** Gate 1 covered risk / financials / objects, and four of
   its five forced changes were in `objects` — i.e. the schema's coverage of **offer mechanics**.
   The largest blocks **never audited at all** were litigation/regulatory approvals and capital
   structure/shareholding. Both are now probed.
3. **Known rejections are carried forward** (§4.4) so a candidate rejected on verification cannot be
   accepted by a later run.

## 2. The panel, the schema, the prompt — unchanged

Panel: `anthropic/claude-fable-5.2` · `openai/gpt-6.2-astra` · `google/gemini-4-neon` ·
`moonshotai/kimi-k3.1-pro` · `meta/muse-wonder`. Five families, `deepseek/*` excluded (D31 b1).
Prompt: pre-registration v2 (open findings + three directed axes). `temperature=0`,
`max_tokens=16000`, `reasoning.effort="medium"`. Schema audited **in full** (all four channels).

## 3. Scoping

| section | Schedule VI key | present in | covers |
|---|---|---|---|
| risk | `section:II` | 18/20 | `risk_factors` |
| financials | `section:V` | 17/20 | `financials` |
| objects | `objects` | 19/20 | `offer`, `use_of_proceeds`, `selling_shareholders` |
| **legal** | `section:VI` | 19/20 | `litigation`, `approvals`, `related_party_transactions` |
| **capital** | `capital_structure` | 20/20 | `capital_structure`, `promoters`, share counts |

**98 probes × 5 models = 490 calls, estimated ≈ $69** (gate 1 averaged $0.141/call). Sections capped
at 25,000 characters, as in the calibration.

### Correction: the gate-1 coverage gap was a scoping bug, not a segmentation limitation

Gate 1 recorded that `nuziveedu-seeds` yielded 1 of 3 sections and called it a segmentation
limitation. **That was wrong.** It is a 2015 filing with no SECTION I–IX labels, so the segmenter
emits *chapter* keys (`risk_factors`, `financial_statements`, `litigation`, `capital_structure`)
rather than `section:II` / `section:V` / `section:VI`. The harness only accepted the roman-numeral
keys, so a perfectly well-segmented document looked unsegmentable.

Chapter-key fallbacks are now applied (`SECTION_FALLBACKS` in `scripts/16_schema_gate.py`). After the
fix, **every one of the 20 documents yields at least 4 of the 5 sections**; two yield 4
(`tolins-tyres` has no risk section, `tvs-supply-chain` no objects section). Under §5's ≥3 rule all
20 can now count as passing — the previous gate had one document that structurally could not.

**Disclosed limitation, unchanged in kind:** five sections are still not the whole filing. Promoters,
management/board, business, history, dividend and tax chapters remain unprobed. The claim is
"zero forced changes across five high-value sections", never "across the whole documents".

**Not directly comparable to gate 1.** Two sections were added, so a candidate appearing now that
did not appear before is coverage, not regression — and a change-free result on the original three
would not by itself have implied a clean gate.

## 4. The criterion — unchanged from gate 1, with rejections carried forward

**4.1 Candidate gap.** A finding reported by **≥ 4 of 5 model families** on the same
(document, section), similarity ≥ 0.55 on normalised text. Convergence makes a finding worth
reading; it never makes it true.

**4.2 Verified gap.** Requires reading the document and establishing all three:
1. the disclosure exists, with a verbatim quote at a stated page;
2. the schema **cannot** represent it — *including* via `caveats`, `disclosure_gaps`,
   `placeholders` and `evidence`;
3. representing it needs a **new field or a changed field semantic**, not a caveat.

The distinguishing rule, applied consistently since gate 1:

> A `Caveat` carries **prose**. It suffices for a *qualitative* disclosure — a rule, a warning, a
> qualification. It does **not** suffice for *structured data* — numbers, parties, lists — that a
> consumer or a reconciliation check must read.

**4.3 Verdict.** **PASS** = zero verified gaps ⇒ freeze v1.0.0. **FAIL** = ≥1 verified gap ⇒ v0.7.0
and a third gate.

**4.4 Known rejections — carried forward, not re-litigated.**
A candidate rejected on verification in a previous gate stays rejected unless the schema changed in
a way that makes it representable-differently. Currently one:

* **Hathway Cable 2009 p71 — issue-expense apportionment.** Purely qualitative, no amounts stated
  (`[·]` throughout); a `Caveat` at `/offer/offer_expenses_crore` carries it verbatim. It **will**
  appear again at 4/5 convergence, because the panel reports it every time. **It is not a forced
  change.** Recorded here so that its reappearance is not mistaken for new evidence.

## 5. Void and coverage rules

* A (document, section) with **fewer than 5** completed verdicts is void; that cell is re-run before
  any verdict.
* A document with **fewer than 3** probed sections cannot count as passing (raised from 2, since 5
  sections are now in scope). After the CHAPTER-KEY FALLBACK fix above, all 20 documents yield ≥4,
  so this rule no longer excludes anything — but it stays, because a future segmenter regression
  must not be able to pass as a clean document.
* Spend cap **$80**; the run is void if exceeded.

## 6. Prior expectation, stated before the result

Gate 1's axis result was **0/270 broken** and its five findings were all offer-mechanics detail, not
structural failure. Two of the five newly-probed blocks (litigation, capital structure) have never
been audited by this panel at all, so the honest prior is:

> **More likely to fail than to pass**, but on a *different* schema area than gate 1 — and a pass is
> genuinely possible for the first time, because the offer-mechanics corpus that produced every gate-1
> finding has just been fixed.

## 7. What this licenses

* **PASS:** "zero schema changes were forced by 20 stratified documents across five high-value
  sections, under a calibrated 5-model quorum answering directed questions." ⇒ freeze v1.0.0.
  **Not** "the schema was verified", and not "over whole documents".
* **FAIL:** a list of candidate gaps requiring verification by reading; no claim beyond that.
* Either way **gold labels remain human** (AGENTS.md rule 2).
