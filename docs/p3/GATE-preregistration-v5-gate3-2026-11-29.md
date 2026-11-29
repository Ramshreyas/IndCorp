# Pre-registration v5 — the D28 gate, third run, on v0.8.0 (2026-11-29)

**Status: FROZEN BEFORE THE RUN.** Supersedes `GATE-preregistration-v4-regate-2026-11-29.md`.

## 1. Why a third gate, and what is different

Gate 2 (v0.6.0) returned **28 candidates**, all now adjudicated:

| outcome | count | where |
|---|---|---|
| forced, encoded in **v0.7.0** (themes A–F, capital account) | 16 | `docs/schema/v0.7/FINDINGS-v07.md` |
| forced, encoded in **v0.8.0** (themes G–L) | 7 | `docs/schema/v0.8/FINDINGS-v08.md` |
| **rejected** as caveat-representable, plus one carried forward | 5 | same |

**The candidate register is exhausted.** Unlike gates 1 and 2, there is no known unverified
backlog going in. So this run answers a genuinely open question: does v0.8.0 draw *new* candidates,
and does the schema finally hold?

## 2. Unchanged

* **Schema under audit:** v0.8.0, audited **in full** (all four channels).
* **Panel:** `claude-fable-5.2` / `gpt-6.2-astra` / `gemini-4-neon` / `kimi-k3.1-pro` /
  `muse-wonder`. Five families, `deepseek/*` excluded (D31 b1).
* **Prompt:** pre-registration v2 (open findings + three directed axes). `temperature=0`,
  `max_tokens=16000`, `reasoning.effort="medium"`.
* **Scoping:** the same **5 sections** — risk, financials, objects, legal, capital — at the 25,000
  character cap, with the `SECTION_FALLBACKS` chapter-key fix. **98 probes × 5 models = 490 calls,
  ≈ $78.**
* **Criterion:** candidate = ≥4/5 families on the same (document, section), similarity ≥0.55;
  forced change only after reading the document **and** establishing the four channels cannot hold
  it; `Caveat` suffices for qualitative prose, not for structured data (numbers, parties, lists).

## 3. Known rejections — now five, carried forward

Per §4.4 these are **not** re-accepted without new grounds. All five will reappear; the panel
reports them every time, and their reappearance is **not** evidence.

| # | doc | candidate | why rejected |
|---|---|---|---|
| 1 | Hathway 2009 p71 | issue-expense apportionment between Company and Selling Shareholders | qualitative, no amounts |
| 2 | House of Pearl 2009 p439 | "none … are on the list of willful defaulters of the RBI" | express negative, no data |
| 3 | Emaar MGF 2010 p453 | "no dividends have been declared … on equity shares" | qualitative negative |
| 4 | Hathway 2009 p75 | pending-deployment instrument policy | boilerplate prose |
| 5 | House of Pearl 2009 p451 | Board statement that nothing material has arisen | boilerplate |

**HDFC Life p147** (offer expenses borne by Selling Shareholders) is the §4.4 item #1 theme and is
treated as covered by rejection #1.

A rejection may be revisited **only** if the schema changed in a way that makes the disclosure newly
representable-differently — never because it scored 4/5 again.

## 4. Void and coverage rules

* A (document, section) with **fewer than 5** completed verdicts is void ⇒ re-run that cell.
* A document with **fewer than 3** probed sections cannot count as passing. All 20 yield ≥4 after
  the fallback fix.
* Spend cap **$85**; the run is void if exceeded.

## 5. Prior expectation, stated before the result

The panel has an **excellent specificity record on this corpus**: of 35 candidates across two gates,
30 were verified real, 5 were rejected as caveat-representable, and **zero were pure hallucinations**
— every candidate's quote was found on the page. Gate 2's axis answers were 0/490 broken, and every
forced change was *detail coverage* rather than *structural failure*.

So the honest prior is: **a real chance of passing**, and if it fails, the new candidates are more
likely to be further detail (a missing measurement line, another contingent offer mechanic) than a
missing concept.

**But the prior is also that this schema is still not converged.** Two gates have each found 5 and
28 candidates respectively; three schema versions in one session is a fast-feedback loop, and a
clean gate on the third attempt should be read as "no new candidates at this section coverage",
never as "the schema is right".

## 6. What a pass would and would not license

* **PASS** ⇒ freeze v1.0.0. Claim: "zero schema changes were forced by 20 stratified documents
  across five high-value sections, under a calibrated 5-model quorum answering directed questions."
  **Not** "the schema was verified", **not** "over whole documents".
* **FAIL** ⇒ a further candidate register; no claim beyond it.
* Either way: **gold labels remain human** (rule 2), and the **known limitation of directed axes**
  recorded in `v0.8/FINDINGS-v08.md` §H19 carries into every downstream statement — the axes detect
  structural absences reliably but did **not** catch a missing enum member.
