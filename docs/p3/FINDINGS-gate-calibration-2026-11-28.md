# Findings — D31 schema-gate calibration (2026-11-28)

**Verdict on the calibration: VOID.** 28 of 90 calls failed, leaving two C4 cells below the
pre-registered denominator of 15, so §5 of the pre-registration voids the run rather than
scoring it. The panel therefore has **no authority**, and the D31 gate on the 20 documents
cannot be run yet.

Two things of real value did come out of it, and neither depends on the calibration
completing:

1. **v0.3.0 has genuine, model-convergent gaps.** 42 findings on the *intact* schema across
   17 completed control verdicts, with specific gaps reproduced independently by 3–4 model
   families. This is the schema work P3 needed, discovered by the mechanism built to
   discover it.
2. **The blocker is the provider's in-flight budget, not the models or the prompt.** Measured
   at roughly **$0.02 per request** on this key — far too small to send a document section.

Code: `scripts/16_schema_gate.py`. Pre-registration:
`docs/p3/GATE-preregistration-2026-11-28.md`. Raw: `runs/20261128T185501Z-gate-calibration/`.

## 1. What ran

Pre-registered design: 4 schema variants (C1 invented field, C2 destroyed unit/sign info,
C3 conflated proceeds field, C4 control) × 3 documents × 5 models = **90 calls**. Run 1
completed 62, cost **$7.97**.

| variant | completed | marker-detected | pre-registered need |
|---|---|---|---|
| C1 invented `RiskFactor.severity` | 15/15 | **15/15** | ≥ 12 → **pass** |
| C2 destroyed `Money.source_unit`/`source_value` | 15/15 | **14/15** | ≥ 12 → **pass** |
| C3 conflated `amount_from_proceeds` | 15/15 | **6/15** | ≥ 12 → **fail (marker)** |
| C4/risk control | 14/15 | — | needs 15 → **VOID** |
| C4/financials control | 2/15 | — | needs 15 → **VOID** |
| C4/objects control | 1/15 | — | needs 15 → **VOID** |

**C3's 6/15 is a marker artefact, not a panel failure.** The panel flagged *something* on
14/15 C3 verdicts; only 6 used the pre-registered vocabulary (`amount_from_proceeds`,
`from proceeds`, `proceeds allocated`). Models described the removed field in their own
words. Widening the marker now would be fitting the criterion to the result, which is
exactly what pre-registration exists to prevent. Recorded as unresolved, not patched.

## 2. ~~The blocker, measured~~ — CORRECTED 2026-11-29

> **This section is wrong and is corrected here rather than edited in place** (append-only log).
> It says "It is **not** credit exhaustion: the key has $242 of a $250 limit remaining."
>
> **That conflated a spend cap with a balance.** `limit` / `limit_remaining` in
> `GET /api/v1/key` is a per-key **spend cap**; it says nothing about money in the account.
> `GET /api/v1/credits` on the same account (checked 2026-11-29) returned
> `total_credits: 10`, `total_usage: 10.11` — a **balance of −$0.11**. The account had bought
> $10 ever and had spent it. There was never $242 of credit.
>
> Consequences that follow:
> * The "$0.02 in-flight allowance" inference is **unreliable** — it was measured against an
>   account that could not afford the request anyway, and the error's `limit_source` has been
>   observed as both `openrouter_in_flight_budget` and `openrouter_credits` on it.
> * Raising that key's limit from $250 to $500 changed **nothing** (re-probed 2026-11-29:
>   identical `402`, `limit_source: openrouter_credits`, "can only afford 1425" tokens).
>   A limit is a cap, not a wallet.
> * The "newer account without established spending history" theory is **unverified**. It may
>   still be true, but this evidence does not establish it.
>
> **What actually works:** the other key on a funded account
> (`sk-or-v1-05f…`, usage $165.93, `limit: None`) passes every rung of the size ladder,
> including opus at 30k tokens / 8192 max (≈$0.284 hold). Re-probed 2026-11-29: 4/4 × 200 OK.
> That key carried every run from 2c onward.
>
> **Lesson:** a limit is not a balance. Read `GET /api/v1/credits`
> (`total_credits − total_usage`) before concluding anything about affordability — and branch on
> `error.metadata.limit_source`, never on the prose of the message.

## 2. The blocker, measured

OpenRouter returns

```
402 in_flight_budget_exhausted
{"message":"This request would exceed your available credits given your current
 in-flight requests...","metadata":{"reason":"in_flight_budget_exhausted",
 "headers":{"Retry-After":"120"}}}
```

It is **not** credit exhaustion: the key has $242 of a $250 limit remaining. OpenRouter
reserves `prompt_tokens*input_price + max_tokens*output_price` per in-flight request and
enforces a small allowance. Size ladder measured on `claude-sonnet-5.5`:

| prompt | max_tokens | result |
|---|---|---|
| ~2,000 tok | 1,000 | **200 OK** |
| ~4,000 tok | 2,000 | 402 |
| ~8,000 tok | 2,000 | 402 |
| ~8,000 tok | 4,000 | 402 |

A 25,000-character document section is ~6,000 tokens before the schema or the prompt. **The
allowance is roughly an order of magnitude too small for this task.**

Mitigations attempted and their outcomes (all committed):

* `workers 5 → 2 → 1` — no effect; the cap is per request, not concurrency.
* Honour `Retry-After: 120` and retry 6× — **livelock**: each failed attempt re-reserves,
  so the window never drains. 6.5 minutes produced zero successful calls.
* Scope the prompt to one root key's `$ref` closure instead of all 36 `$defs` (15k → 1.4–5k
  chars) and cap sections at 25k chars — better design, still over budget on expensive
  models.
* Swap Opus/GPT-5.5 for Sonnet-5.5/GPT-5.4 (half the reservation) — still 402.

**What would unblock it:** adding credits at `openrouter.ai/settings/credits`, which
OpenRouter's own `remedy_hint` says "raises your in-flight budget, up to a capped ceiling".
Alternatively a provider whose limits are not reservation-based — `HF_TOKEN` is already set,
and HF Inference Providers carries Qwen, Kimi, GLM and Llama (open-weight frontier class,
and no DeepSeek, which keeps D31's conflict rule). That is a different panel and would need
its own pre-registration.

## 3. The substantive finding — v0.3.0 has real gaps

The control variant is the **untouched** v0.3.0. Its findings are therefore candidate
schema defects. Across 17 completed C4 verdicts: **42 findings**. The ones reproduced
independently by 3–4 families are the credible ones; singles are unverified.

### 3.1 Nested risk-group headings — found by 4/4 models on 3 documents

`RiskFactor.group_heading` is a single string, but DRHPs print two levels. Verified verbatim
in HDFC Standard Life p25–68:

> `INTERNAL RISKS`  /  `Risks Related to Our Business`  /  `1. We may be unable to implement
> our growth strategies …`

Storing one string either drops a level or concatenates two distinct printed headings. This
is the same class of error as C1 and C3 — a field that looks sufficient and silently loses
structure.

### 3.2 `SourceUnit` is INR-only, but litigation is denominated in foreign currency — 3/4 models

Verified verbatim in Metropolis Healthcare p20–49:

> "Our Company also filed a suit before the Bombay High Court in July 2015 to recover an
> amount of **AED 5.97 million**, together with interest at the rate of 18% per annum."
>
> "…Amount involved in relation to litigation involving Metropolis Bramser Lab Services
> (Mtius) Limited is **MUR 0.79 million**."

`SourceUnit` is `inr_crore | inr_million | inr_lakh | inr_rupees | unknown`. Recording AED as
`unknown` destroys the currency; converting to crore silently invents an exchange rate. This
also violates the corpus rule that `source_unit`/`source_value` are preserved verbatim.

### 3.3 Other convergent gaps

| gap | claim | families |
|---|---|---|
| `LitigationCase.affects` has no `subsidiary` | Metropolis discloses litigation against subsidiaries; enum is issuer/promoter/director/group_company | 2 |
| `RiskFactor` has no body field | summaries are capped at 800 chars, but risk factors carry enumerated detail | 1–2 |
| `is_quantified` is a bare boolean | the *quantified data itself* has nowhere to go | 2 |
| `FinancialYear` has one `revenue_crore`/`pat_crore` | insurers file a Policyholders' Revenue Account **and** a Shareholders' P&L — two primaries per period | 2 |
| no consolidated/standalone dimension on `Financials` | Emaar restates on both bases; the pair cannot be stored | 1 |
| `Financials` lacks capital commitments | disclosed separately from contingent liabilities | 1 |
| borrowings not split secured/unsecured | only `total_borrowings_crore` exists | 1 |
| `RiskFactor.heading` `maxLength=400` | a printed risk heading exceeded 400 chars | 1 |

**Relevance to D28's strata:** the insurer two-statement gap (3.3) is exactly what the
"≥2 financial-services issuers" stratum was designed to surface, and it surfaced on the first
insurer examined. That is evidence the stratification is doing its job.

## 4. What this means for the gate

* **The gate has not been passed or failed.** It has not been reached. The panel is
  uncalibrated, and D31 binding 2 says an uncalibrated panel has no authority.
* **v0.3.0 does not warrant promotion regardless.** Eight candidate gaps, several verified
  verbatim and several convergent, means the answer to "does the schema force changes" is
  already *yes* — a quorum would be confirming a conclusion the evidence already supports.
  The next schema version should absorb §3 and then be gated.
* **Do not treat the 42 findings as gold.** They are model-produced candidates. Three were
  verified by reading (§3.1, §3.2, and the `severity` question); the rest are unverified
  leads. AGENTS.md rule 2 still binds: these are contributions to schema design, not labels.

## 5. Next

1. **Unblock the provider** — add credits, or re-pre-register on HF Inference Providers with
   an open-weight panel (Qwen / Kimi / GLM / Llama; DeepSeek excluded).
2. **Write v0.4.0** absorbing §3.1–3.3 with the verification each one still needs, then re-run
   calibration against v0.4.0 and v0.3.0 as a pair.
3. **Resolve the C3 marker** by choosing vocabulary *before* the next run, and record it.
4. One calibration finding is already useful beyond this gate: a control variant that must
   report **zero** findings is an invalid design unless the schema is known-good. Any future
   calibration should score *responsiveness to a seeded manipulation* (paired delta), never
   absolute cleanliness.
