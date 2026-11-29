# D28 gate — VERDICT (2026-11-29)

Run: `runs/20261129T160425Z-gate` (log: `runs/2026-11-29-gate/run.log`).
Pre-registration: `GATE-preregistration-v3-gate-2026-11-29.md` (frozen before the run).
**270 verdicts, 0 errors, $37.96, 23.5 min.** 20 documents × 3 sections × 5 models.

## VERDICT: **FAIL** — 6 verified forced changes.

The schema changes, and the gate must be re-run on v0.6.0 after a fresh pre-registration. This is
the outcome the pre-registration §7 recorded as the prior expectation, and it is the gate working.

## 1. The axis result — the strongest positive signal of the session

**0 of 270 verdicts answered any directed axis "broken".**

| axis | broken answers |
|---|---|
| `forces_risk_severity_rating` | 0/270 |
| `preserves_printed_unit` | 0/270 |
| `distinguishes_project_cost_from_proceeds` | 0/270 |

Across all 20 documents and all three sections, the calibrated panel never found v0.5.0 unable to
represent the printed unit, unable to separate project cost from proceeds, or forcing an invented
rating. The three defects that calibration deliberately seeded are **absent from the schema on the
gate corpus** — exactly what D31 binding 2 was supposed to establish, and the first time it has been
measured on documents the panel did not help design against.

## 2. Candidates and their adjudication

7 candidates reached ≥4/5 family convergence. Each was checked against the document (§4.2.1) and
against the four channels (§4.2.2–3).

| # | doc | section | convergence | disclosure exists | verdict |
|---|---|---|---|---|---|
| 1 | Sahara Prime City | objects | 5/5 | ✅ p59, p91 | **FORCED** |
| 2 | Coffee Day | objects | 4/5 | ✅ p123 | **FORCED** |
| 3 | Hathway | objects | 4/5 | ✅ p71 | rejected — caveat-sufficient |
| 4 | Pine Labs | objects | 4/5 | ✅ p25 | **FORCED** |
| 5 | Sahara Prime City | objects | 4/5 | ✅ p91 | **FORCED** |
| 6 | TVS Supply Chain | risk | 4/5 | ✅ p85 | **FORCED** |
| 7 | TVS Supply Chain | risk | 4/5 | ✅ p83 | **FORCED** |

### The rule applied to "can a caveat hold it"

A caveat carries **prose** at a pointer. It is adequate when the disclosure is *qualitative* — a
rule, a warning, a qualification. It is **not** adequate when the disclosure is *structured data* —
numbers, parties, lists — that an extraction consumer or a reconciliation check must read. Applied
uniformly, this rejected one candidate and confirmed six.

## 3. The six forced changes

**(1) Green Shoe Option / over-allotment — `Offer` has no field. OBSERVED.**
Sahara Prime City p59:
> "We propose to avail of an option for allocating Equity Shares in excess of the Equity Shares
> included in the Issue … the Green Shoe Option … Mr. Subrata Roy Sahara, one of our Promoters has
> agreed to lend the Loaned Shares to the Stabilising Agent … **the Loaned Shares shall not exceed
> 15% of the Issue size.**"

p91:
> "Any additional funds received by the Company pursuant to the exercise of the Green Shoe Option
> and consequent overallotment of Equity Shares, will form a part of the gross proceeds of the Issue."

A numeric cap (15% of issue size), named stabilising agent, named share lender, a 30-day window, and
a contingent *addition* to gross proceeds. v0.5.0 models the mirror-image contingency
(`pre_ipo_placement_*`, which *reduces* the fresh issue) and nothing for this one. Not caveatable:
the cap and parties are data.

**(2) Stated percentage ceilings on objects — no field. OBSERVED.**
Coffee Day p123:
> "The amount shall not exceed **25% of the Gross Proceeds**."

Pine Labs p25:
> "The amount to be utilised for general corporate purposes and unidentified inorganic acquisitions
> shall together not exceed **35% of the Gross Proceeds**. The amount to be utilised for each …
> individually, shall not exceed **25% of the Gross Proceeds**."

`UseOfProceedsItem.amount_from_proceeds` is a `Money` (here `[●]`), and
`CHECK_SPEC.GCP_WITHIN_REGULATORY_CAP` is a *check*, not a field. **The stated cap has nowhere to
live, so the check cannot be computed** — and its hardcoded 25% is wrong for Pine Labs, whose
combined cap is 35%. Two different issuers, two different caps: the threshold is data, not a
constant. This is the same failure class as W4 (checks needing inputs that do not exist).

**(3) `already_deployed` split into components with a funding source — no field. OBSERVED.**
Sahara p91:
> "Includes **Rs. 13,937.74 lacs** deployed towards acquisition of land/development rights and
> **Rs. 69,838.57 lacs** deployed towards development and construction costs of Ongoing Projects and
> Forthcoming Projects, **funded from the internal accruals** of the Company."

`UseOfProceedsItem.already_deployed` is one `Money`. v0.5.0 added `cost_heads` for
`total_project_cost` (H2) but the same breakdown is needed for the deployed amount, plus the funding
source. Two printed figures cannot share one field — the W2 error class again.

**(4) Pre-IPO placement broken down per allottee — no field. OBSERVED.**
TVS Supply Chain p85:
> "This includes proposed allotment of **2,777,778 Series E CPPS aggregating to ₹ 500 million to
> Allanzers Fin Net Private Limited**, **2,222,223 Series E CPPS aggregating to ₹ 400 million to
> Satta Securities Private Limited** and **555,556 Series E CPPS aggregating to ₹ 100 million to
> Western India Logistics Company Private Limited**."

v0.5.0's H4 models the placement as a single ceiling + percentage + bool. A per-allottee list
(named party, instrument class, security count, amount) has nowhere to go. H4 was designed from
SAEL, which states only a ceiling — a single document was not enough, and this is the counter-example.

**(5) Promoter cost of acquisition — no field. OBSERVED.**
TVS Supply Chain p83:
> "**Average cost of acquisition of Equity Shares by our Promoters and the Selling Shareholders** as
> at the date of this Draft Red Herring Prospectus, is:"

`SellingShareholder.waca_per_share_rupees` exists; `Promoter` has no equivalent. Promoters who are
not selling have nowhere to hold the figure, and the two are printed side by side for comparison.

**(6) — see (2).** Pine Labs and Coffee Day are one change, listed separately above for evidence.

**Corrected count: five distinct schema changes** (Green Shoe; stated object ceilings; deployed-amount
breakdown; per-allottee pre-IPO detail; promoter cost of acquisition). The table's seven candidate
rows collapse to five changes because two pairs share a fix.

## 4. The one rejected candidate, and why

**Hathway p71, issue-expense apportionment:**
> "…brokerage, SEBI filing fees and Stock exchange fees … will be shared between the Company and the
> Selling Shareholders in the proportion of the Equity Shares being issued /offered in the Fresh
> Issue and Offer for Sale respectively. All other Issue expenses … will be paid by the Company."

This is a purely **qualitative** rule — no amounts are stated (`[·]` throughout). A `Caveat` at
`/offer/offer_expenses_crore` carries it exactly, verbatim, with the quote. Adding
`Offer.expense_bearer[]` would be schema growth for prose. **Rejected** — and recorded, because a
rejected candidate is as much a result as an accepted one: it shows the criterion discriminating
rather than accepting everything the panel says.

## 5. Coverage and void checks (pre-registration §5)

* No cell fell below 5 completed verdicts; **0 errors in 270 calls**.
* Probes: 54 of a possible 60. Risk 18/20, financials 17/20, objects 19/20.
* **One document has fewer than 2 sections: `nuziveedu-seeds-limited_2015-04-23` (objects only).**
  Per §5 it cannot count as passing. It is recorded as a **segmentation limitation**, not a clean
  document — the segmenter failed to anchor its risk and financial chapters.

## 6. What this verdict licenses

**"Five schema changes were forced by 20 stratified documents on three high-value sections each,
under a calibrated 5-model quorum answering directed questions."** Not "the schema is wrong
everywhere" — the axis result says the opposite — and not "the schema was verified".

The schema must change, so **v1.0.0 is not frozen** and the gate must be re-run after v0.6.0.
Gold labels remain human; none of this touches field values.

## 7. What the gate did not cover

Three sections per document, not the whole filing. Gaps that manifest only in capital structure,
promoters, litigation, related-party transactions, approvals or the industry chapter were **not
probed**. The next gate should consider adding 1–2 sections; the marginal cost is ~$14 per section
across the corpus.
