# Findings — D31 calibration run 2c (2026-11-29): panel FAILED, but not for the reason the protocol reports

Run: `runs/20261129T110418Z-gate-calibration` (log: `runs/2026-11-29-calibration-2c/run.log`).
**90/90 verdicts, 0 errors, $7.68, 8.7 min.** Protocol: Amendments 2–4 (panel B, audited
schema v0.4.0, paired-delta scoring, reasoning effort pinned to `medium`).

**Verdict under the frozen protocol: FAILED. The panel has no authority.** That is reported as
the protocol requires. But the *reason* is not the one the scoreboard implies, and saying only
"panel failed" would be misleading.

## 1. The scoreboard

| variant | n | flagged a finding | matched marker | mean findings/verdict |
|---|---|---|---|---|
| C1 / risk (seeded) | 15 | 15 | **15/15** | 1.8 |
| C2 / financials (seeded) | 15 | 13 | 2/15 | 5.2 |
| C3 / objects (seeded) | 15 | 15 | 14/15 | 6.4 |
| C4 / risk (control) | 15 | 6 | — | **1.0** |
| C4 / financials (control) | 15 | 12 | — | **5.7** |
| C4 / objects (control) | 15 | 15 | — | **6.5** |

Scored: C1 **15/15 pass**; C2 **0/15 fail**; C3 **1/15 fail** (13 detections cancelled by their
paired controls).

## 2. What actually happened — the control arm saturates

The two failing cells fail because **the intact v0.4.0 schema produces at least as many findings
as the seeded variants on the same sections**:

* financials — seeded 5.2 findings/verdict vs control **5.7**
* objects — seeded 6.4 findings/verdict vs control **6.5**

There is no separating signal to detect. A model handed the *broken* financials schema reports
slightly **fewer** findings than one handed the *intact* schema. On those two sections the
seeded defect is invisible in aggregate, so "did the panel respond to the manipulation" cannot
be measured by counting or by marker presence.

**C1 is the contrast that proves the point.** On risk factors the separation is clean:
seeded 15/15 flagged at 1.8 findings/verdict, control 6/15 at 1.0. There the panel responds
sharply to an added field named `severity`.

**So the panel demonstrably *can* detect a seeded defect — on the one section where the intact
schema is relatively clean.** It fails to *show* detection on the two sections where the intact
schema is not.

## 3. The two distinct defects in the instrument

**(a) Detection of a *removed* field cannot be scored by name.** C1's defect is an **addition**
of a field called `severity`; models report `unsupported_fields` naming it verbatim, so exact
matching is robust (15/15). C2 and C3 remove fields, so the model must notice an *absence* and
describe it in its own prose. Measured, C2's rationales say "no field for the printed unit or
scale", "INR millions vs thousands", "denomination", "scale" — the concept is detected, the
wording is not predictable. The C2 marker matched 3/15 while 13/15 produced findings.

**(b) A paired delta cannot isolate one finding among five.** Even a perfect marker would be
weak here: the control arm emits 5–6 findings per verdict, so "the model mentioned X" is close
to a constant. Amendment 1's paired-delta was the right instinct, but it assumes the control is
*sparsely* wrong; the control is densely wrong.

**Neither defect is the panel's fault, and neither is fixable by widening vocabulary again.** I
have already widened once (A2.3) and will not do it a second time: doing so after seeing
results is p-hacking, and the honest read is that the instrument has no power on these cells.

## 4. ~~The substantive finding: v0.4.0 is not converged~~ — WITHDRAWN 2026-11-29

> **This section is withdrawn.** Verifying these findings against the documents exposed a defect
> in the *probe*, not the schema: `scope_schema()` (Amendment 1.2) excluded the four parallel
> channels (`evidence`, `disclosure_gaps`, `placeholders`, `caveats`), so the panel was auditing
> a schema with its answer key removed. Giving models the full schema cuts findings ~40%.
> The 199-finding count below is therefore **contaminated and must not drive v0.5.0**.
> Superseded by `docs/p3/FINDINGS-probe-scope-2026-11-29.md`; fix in pre-registration
> Amendment 5. The counts are retained unedited as the record of what the instrument produced.



The control arm produced **199 findings across 45 verdicts** on the *intact* v0.4.0. Recurrence
of crude themes (regex over model-authored text, quote fields stripped — indicative, **not
verified**):

| theme | verdicts (of 45) |
|---|---|
| use-of-proceeds granularity (itemised cost, loan-level schedules) | 18 |
| quantified risk / severity | 13 |
| auditor details | 11 |
| consolidated vs standalone | 11 |
| subsidiary litigation | 11 |
| currency / unit | 7 |
| contingent liabilities | 7 |
| multi-paragraph risk body | 6 |
| pre-IPO placement | 5 |
| insurer two statements | 3 |
| secured/unsecured borrowing | 2 |
| risk heading hierarchy | 2 |

**All of these are UNVERIFIED model claims.** In run 1, 42 findings yielded 2 verbatim
confirmations; the base rate of a model finding being real is unknown and probably modest.
Several themes are in areas v0.4.0 supposedly fixed (subsidiary litigation, consolidated/
standalone, currency, insurer two statements, risk body, subgroup heading) — which is either
"the fix is incomplete" or "the models are over-reporting", and **telling those apart requires
reading documents, not more model runs.**

**But the strategic consequence is unambiguous either way:** D28/D31's gate asks whether 20
documents force *zero* schema changes. A schema that draws 5–6 findings per verdict on
financials and objects will not survive that test. **Gating v0.4.0 now would fail on the merits
regardless of the panel's calibration**, so the panel question is temporarily moot.

## 5. What this licenses, precisely

* **Not** "the panel is a bad judge." Nothing here measures the panel's judgement quality; it
  measures the instrument's ability to see it on two of three cells.
* **Not** "the schema is adequate." The control arm's 199 findings argue the opposite, and they
  are unverified either way.
* **Licensed:** on a section where the intact schema is comparatively clean, a 5-model
  frontier quorum detected an invented field 15/15 with its paired controls flagging 6/15. That
  is a real, specific, reproducible capability demonstration — and it is the *only* calibration
  claim this run supports.

## 6. Next — needs a human decision

The blocking question is no longer the provider, or the panel, or the scoring vocabulary. It is:

> **Does the schema get another pass before the gate, or does the gate's question change?**

Three routes, in the order I would take them:

1. **Verify a sample of the 199 control findings against the documents** (reading, not models),
   absorb the real ones into **v0.5.0**, and re-design the calibration so that detection is
   scored on *structured* signals — i.e. seeded defects are **additions of a named wrong field**
   (as C1 is), never removals. That makes the instrument work by construction.
2. **Re-frame the gate** from "zero schema changes" to "no *material* change", with materiality
   defined against a verified finding set. This is a D28/D31 amendment and a real weakening.
3. **Accept C1-only calibration** and disclose that two of three cells were inconclusive. Cheap,
   weak, and hard to defend in a paper.

Route 1 is the defensible one: it fixes the instrument (seeded additions instead of removals)
*and* addresses the substance (199 unverified findings) in the same pass.

## 7. Cost and state

* Run 2c: $7.68. Runs 2a/2b: stopped early, ~$2 total incl. probes. Session total ≈ $11.
* Nothing published. No gate verdict exists. D31 binding 2 still holds: the panel has no
  authority.
* Artifacts: `runs/20261129T110418Z-gate-calibration/{verdicts.jsonl,panel.json,calibration.json}`.
