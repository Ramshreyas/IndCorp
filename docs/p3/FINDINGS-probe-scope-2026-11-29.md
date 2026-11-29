# Findings — the probe was auditing a schema with its answer key removed (2026-11-29)

**This supersedes the substantive conclusion of
`FINDINGS-gate-calibration-2c-2026-11-29.md` §4.** That section said "v0.4.0 is not converged"
on the strength of 199 control findings. **That conclusion is withdrawn.** The count was
systematically inflated by a defect in the probe, found while verifying the findings by
reading — which is exactly what the verification step was for.

## 1. The defect

`scope_schema()` (Amendment 1.2) reduces the audited schema to **one root key and its `$ref`
closure**, to fit OpenRouter's in-flight budget. The four parallel channels live at the *root*
as siblings of `doc` / `issuer` / `financials` / … :

```
evidence, disclosure_gaps, placeholders, caveats
```

They are therefore **not in any root key's closure**, and were **absent from every schema
fragment the panel has ever audited** — runs 1, 2a, 2b and 2c. Verified:

```
--- risk (root_key=risk_factors) ---      contains caveats: False
--- financials (root_key=financials) ---  contains caveats: False
--- objects (root_key=use_of_proceeds) --- contains caveats: False
```

**Those four channels are the schema's designed answer to the most common complaint the panel
makes.** `disclosure_gaps` is literally how AGENTS.md rule 10 ("absent ≠ null") is expressed.
`caveats` is the pointer-scoped channel for "true but means less than it looks". The panel spent
199 findings telling a schema that *it had no place to put things* — while the place to put
them had been sliced out of the document it was shown.

This was never a semantic decision. It was an operational workaround for a provider limit
(Amendment 1.2), and its semantic consequence was never examined.

## 2. The measurement

A/B on one document section (SAEL objects), same prompt, same effort, only the schema differs:

| model | scoped schema | full schema | change |
|---|---|---|---|
| gpt-6.2-astra | 15 findings | **9** | −40% |
| claude-fable-5.2 | 5 findings | **3** | −40% |

The surviving full-schema findings are also *different in kind* — specific and structural
(security charge rankings per borrowing, guarantee duration, the GCP cap applying to Gross not
Net Proceeds, OFS entitlement net of expenses) rather than "there is no field for X".

**This also explains the C2/C3 calibration failure better than the instrument-power argument
in the 2c findings doc.** C1 passed because its seeded defect is an *added field inside
`RiskFactor`*, which is present in the closure — it did not depend on the channels. C2 and C3
remove fields whose absence models compensate for by complaining that nuance has nowhere to
go, i.e. by generating the very category of finding the hidden channels exist to absorb. The
control arm saturated **because its answer key was missing**, not because the schema is
densely wrong.

The 2c finding "detection of a removed field cannot be scored by name" still stands (§3a of
that doc). The claim that the control is legitimately dense does not.

## 3. Why the scoping is no longer needed

| | chars | ≈ tokens |
|---|---|---|
| full v0.4.0 schema | 33,640 | ~9k |
| scoped `risk` | 3,365 | |
| scoped `financials` | 6,683 | |
| scoped `objects` | 5,767 | |

Scoping was introduced because a ~15k-char schema pushed expensive panel members over a ~$0.02
per-request in-flight allowance (A1.2). **That allowance was an artefact of the run-1 key on a
new account** (Amendment 2 §A2.6). The current key passes a $0.69 hold. The reason for the
workaround is gone; the workaround outlived it because nobody re-priced it after the provider
analysis.

**Pre-flight on the full schema**, all five members, financials section, `max_tokens=16000`,
`effort=medium` — every one returned `finish=stop` with valid JSON:

| model | prompt tok | out tok | cost |
|---|---|---|---|
| claude-fable-5.2 | 25,112 | 2,021 | $0.282 |
| gpt-6.2-astra | 17,069 | 2,108 | $0.255 |
| gemini-4-neon | 18,331 | 7,389 | $0.166 |
| kimi-k3.1-pro | 17,120 | 3,237 | $0.047 |
| muse-wonder | 17,023 | 2,498 | $0.117 |

~$0.87 per probe-set ⇒ **~$16 for a 90-call run.** No truncation, no 402.

## 4. What I got wrong

I reported "v0.4.0 is not converged — 199 unverified findings" as a strategic conclusion. It
was derived from a contaminated measurement, and I stated it with more confidence than the
instrument warranted. The verification step caught it, which is the process working — but the
claim should never have been made before the instrument was checked.

The pattern worth inheriting: **a derived count is only as good as the instrument that produced
it, and an operational workaround silently changes what is being measured.** The scoping note
in the code explains *why* the schema was scoped (token budget) and never asks *what* it
removes.

## 5. The three gaps that did verify — and what they now mean

Verified verbatim against the source documents before the probe defect was found:

1. **Pre-IPO Placement** — SAEL p2, p27, p28:
   > "Our Company, in consultation with the BRLMs, may consider a Pre-IPO Placement of
   > Specified Securities aggregating up to ₹7,500.00 million … If the Pre-IPO Placement is
   > completed, the amount raised pursuant to the Pre-IPO Placement will be reduced from the
   > Fresh Issue"

2. **Auditors differ by period within one restated block** — HDFC Life p317:
   > "…the years ended 31 March, 2016 and 2015 were done by Price Waterhouse Chartered
   > Accountants LLP along with Haribhakti & Co. LLP … and … 31 March, 2014 and 2013 were done
   > by Haribhakti & Co. LLP … and S. B. Billimoria & Co. LLP"

3. **Unmodified opinion containing an "Other Matters" paragraph** — HDFC Life p320:
   > "The Auditors' Report … includes an other matter paragraph that the actuarial valuation of
   > liabilities for life policies in-force … is the responsibility of the Company's Appointed
   > Actuary"
   alongside "there are no qualifications in the Auditor's Report which require any
   adjustments".

**Re-assessed against the hidden channels (JUDGEMENT):** all three are *representable today* —
via `caveats` (2 and 3) and `disclosure_gaps`/`caveats` (1). They are therefore **not
demonstrated "unrepresentable disclosure" gaps**, which was the claim the panel made. What
remains defensible is weaker: they are poorly *structured* for reconciliation (a caveat carries
prose, not a per-year auditor map; a pre-IPO placement has a ceiling and a conditional offset
that a caveat cannot express as data). Whether that justifies new fields is a design question,
not a correctness one, and it should be decided on the merits — not on a model's say-so.

## 6. Consequence for the plan

The agreed next step was "verify findings → absorb into v0.5.0". **Step 1 is invalidated**: the
findings came from a handicapped probe and most of the 197 are complaints that the hidden
channels exist to absorb. Absorbing them into v0.5.0 would add fields to answer questions the
schema already answers.

Corrected order:

1. **Fix the probe — audit the full schema** (Amendment 5). No scoping.
2. **Re-run calibration** (~$16). The control arm is then a real control for the first time.
3. **Then** verify whatever the control actually reports, and only then decide v0.5.0.
