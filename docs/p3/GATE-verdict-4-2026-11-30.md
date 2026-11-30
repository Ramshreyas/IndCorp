# Gate 4 — executed cleanly; FAIL on the merits: 137 candidates (2026-11-30)

Run: `runs/20261130T101809Z-gate` (console log: `runs/gate4.log`; artifacts: `gate.json`,
`verdicts.jsonl`, `panel.json`, `prompt.txt`).
Pre-registration: `GATE-preregistration-v6-gate4-2026-11-29.md` (frozen 2026-11-29).

## 1. Run record

| field | value |
|---|---|
| Command | `python scripts/16_schema_gate.py gate --workers 5 --max-usd 75` |
| Schema | **v0.9.0** |
| Panel | `anthropic/claude-fable-5.2` · `google/gemini-4-neon` · `meta/muse-wonder` (3, distinct families) |
| Convergence | **≥2/3** distinct families (concept-token Jaccard ≥ **0.35**) |
| Probes / calls | 98 probes / **294 calls** |
| Result | **294/294 verdicts, 0 errors, $57.08**, 30.8 min |
| Spend cap | $75 — **not exceeded** (the gate-3 failure was not repeated) |
| Coverage | all 20 documents ≥4 sections; **Pine Labs 5/5** (gate 3 left it at 2/5) |
| Axis answers | **0/294 broken** on all three directed axes |
| Git SHA | `ff0e366` (HEAD) — script fixes below are uncommitted working-tree edits |
| Config hash | `ff4ff99883a45e40` |

## 2. Two protocol corrections were required before the run

The gate script (`scripts/16_schema_gate.py`) had only been partially updated for pre-registration
v6. The dry-run caught four defects, each of which would have voided or invalidated the run:

1. **`SCHEMA_VERSION` was `0.8.0`** — the gate would have audited the wrong schema. Fixed to
   `0.9.0` (pre-reg §3: "Schema: v0.9.0, audited in full").
2. **The gate task loop used `PANEL` (5 models)** while the header claimed 294 calls — it would have
   run 490 calls ≈ $100 and exceeded the $75 cap. Fixed to `GATE_PANEL` (3 models).
3. **`GATE_CONVERGENCE` was 4** — unreachable with a 3-model panel (max 3 distinct families), so
   every report would have been empty by construction. **Re-pre-registered to 2** (≥2/3), the
   3-model analog of "≥4/5" ("at most one dissent"), which pre-reg §3 itself calls "near-unanimity".
   Recorded here, not silently: the frozen doc carried "≥4" unmodified and is internally
   unsatisfiable.
4. **"Pine Labs first" (pre-reg §5) was not implemented.** Added a sort so Pine Labs' probes are
   submitted and collected first.

Post-run, a cosmetic label in the console report (`[n/5]` per candidate) was corrected to
`[n/{panel_size}]`; `gate.json` was always correct (`n_families` ∈ {2, 3}).

## 3. The result

**137 candidates at ≥2/3** family convergence, broken down:

| families agreeing | candidates |
|---|---|
| **3/3 (unanimous)** | **31** |
| 2/3 (near-unanimous) | 106 |

All three **directed axes stayed intact** on the audited schema — 0/294 "broken" answers — so the
schema's three validated guarantees (preserves printed unit, separates project cost from proceeds,
does not force a risk-severity rating) held across all 20 documents and all 3 models.

**This is a FAIL on D28's "zero forced changes" criterion.** 137 candidates is nowhere near zero —
but candidates are **unverified leads**, not forced changes. The pre-registered criterion for a
forced change is: *exists verbatim on a stated page, cannot be held by the four channels, and needs
a new field or changed semantic rather than a caveat.* Verification by reading is the next step, and
nothing here is a verdict until that is done.

## 4. The 31 unanimous (3/3) candidates

Grouped provisionally (JUDGEMENT — grouping is not verification; each needs reading):

**Offer-expenses (the contested rejection — adjudicate explicitly):**
- HDFC Life `objects`: "Who bears the Offer expenses: the Selling Shareholders, pro rata to their Offered Shares, with the C…"
- IRCON `objects`: "Who bears the offer expenses: the Selling Shareholder through DIPAM bears all of them, with certain …"
- Hathway `objects`: "Issue expenses are itemised by head, and certain heads are shared between the Company and the Sellin…"

**Share-capital history / allotments (several already encoded in v0.7–v0.9):**
- HDFC Life `capital`, IRCON `capital`, Metropolis `capital`, HDB Financial `capital` (row-by-row), Hathway `capital` (preference allotment), Coffee Day `capital` (CCPS named holder + premium), BPTP `capital` (authorised-capital change), GMR `capital` (authorised capital as three classes), Tolins Tyres `capital` (×4: allotment history, bonus issue, sub-division, promoter build-up), TVS `capital` (×3: share-history events, ESOP fair value, CCPS holders)
- ESOP: Canara HSBC `capital` (max pool size), HDB `capital` (multiple schemes), TVS `capital` (three schemes)

**Borrowings (loan-level / tenor — v0.9.0 held out the loan-level detail):**
- Aster `objects`: per-loan schedule of borrowings repaid from Net Proceeds
- GMR `financials`: borrowings split by tenor (long/short)
- House of Pearl `objects`: one sanctioned term loan covers two objects

**Objects-of-the-offer mechanics:**
- BPTP `objects`, GMR `objects`: debt-repayment object states the aggregate outstanding loan amount
- Hathway `objects`: interim use of Net Proceeds pending deployment
- House of Pearl `capital`: Green Shoe as an absolute share count (not only a percentage)

**Financials / audit / accounting (several new):**
- Pine Labs `financials`: auditor's **adverse opinion on internal financial controls**
- BPTP `financials`: exceptional loss item (NOIDA plot restructuring)
- Sahara `financials`: revenue-recognition policy (percentage-of-completion, 30% threshold)
- Tata Capital `objects`: **NBFC capital-adequacy metrics** (CRAR, Tier I/II, RWA)
- HDFC Life `legal`: **Indian Embedded Value (IEV)** of the insurer

**Litigation / legal:**
- Emaar `legal`: demand partly paid in instalments, balance still due
- SAEL `legal`: direct/indirect tax claims disclosed in consolidated form
- Pine Labs `legal`: FX tax liability with INR equivalent + exchange rate

**Foreign-currency / conversion:**
- Aster `objects`: explicit FX conversion rates with as-of date

**Other capital:**
- Aster `capital`: promoter shares held in escrow under the SPA
- Tata Capital `capital`: planned pre-issue rights issue (₹17,480.0m)

## 5. What this means

- **The loop continues.** v0.9.0 is not converged; 31 unanimous candidates alone exceed zero.
- **The offer-expenses item must now be adjudicated explicitly** — it is 3/3 in HDFC Life and IRCON,
  with a related 3/3 item in Hathway. Pre-reg v6 §4: "the next session adjudicates offer-expenses
  explicitly, with the four documents read." Do not silently reverse the gate-1 rejection.
- **The 3-model panel decision is due for re-check** (pre-reg §2 flags it as provisional). This run
  is the concept-clustered run that re-check needed: recall saturates at 3 is now testable against
  this data.
- **Sensitivity is recorded, not hidden:** 137 candidates at ≥2/3, or 31 at ≥3/3 (unanimity). The
  number depends on the convergence bar; any release claim must say so.

## 6. Next actions (in order)

1. **Verify the 31 unanimous candidates by reading**, against the document and the four channels.
2. **Adjudicate offer-expenses** with HDFC Life / IRCON / HDB Financial / Hathway read.
3. **Read the 2/3 tier** (106) — the status's "2–3 family tier is a reading obligation, not a
   discard pile."
4. **Re-check the 3-model panel** against this concept-clustered run.
5. Encode verified forced changes as v0.10.0 (3-document rule), then re-gate.
6. **Start the gold set** — it has been 0/100 for the entire session; P4 cannot begin without it.
