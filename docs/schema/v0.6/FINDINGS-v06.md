# Schema v0.6 — findings and decisions

v0.6.0 supersedes v0.5.0. **All five changes were forced by the D28 gate** — the calibrated panel's
candidates on 20 stratified documents, each then **verified by reading the source document** before
encoding. Gate verdict: `docs/p3/GATE-verdict-2026-11-29.md`.

Labels: `OBSERVED` (verbatim quote, page) · `DERIVED` · `JUDGEMENT` (design choice).

One candidate was **rejected**, and that rejection is recorded here as a result in its own right.

---

## H7 — Green Shoe Option → `Offer.green_shoe_*`

**OBSERVED.** Sahara Prime City 2009 p59:

> "We propose to avail of an option for allocating Equity Shares in excess of the Equity Shares
> included in the Issue … **the Green Shoe Option** … Mr. Subrata Roy Sahara, one of our Promoters
> has agreed to lend the Loaned Shares to the Stabilising Agent … In terms of the SEBI Regulations,
> **the Loaned Shares shall not exceed 15% of the Issue size.**"

Same page: JM Financial as stabilising agent; stabilisation "shall not continue for a period
exceeding **30 days**". p91:

> "Any additional funds received by the Company pursuant to the exercise of the Green Shoe Option
> and consequent overallotment of Equity Shares, **will form a part of the gross proceeds of the
> Issue.**"

**DERIVED.** v0.5.0 modelled the *mirror-image* contingency — `pre_ipo_placement_*`, which
**reduces** the fresh issue — and nothing for the one that **adds** shares and proceeds. Six fields
added: on/off, % cap, stabilising agent, share lender, window, and whether over-allotment joins
gross proceeds.

**JUDGEMENT.** Not caveatable: a % cap, named parties and a day count are data, and
`green_shoe_adds_to_gross_proceeds` changes the gross-proceeds denominator that other checks use.

---

## H8 — `already_deployed` split into components + funding

**OBSERVED.** Sahara 2009 p91:

> "**Includes Rs. 13,937.74 lacs** deployed towards acquisition of land/development rights and
> **Rs. 69,838.57 lacs** deployed towards development and construction costs of Ongoing Projects and
> Forthcoming Projects, **funded from the internal accruals** of the Company."

**DERIVED.** One `Money` cannot hold two printed figures — the same class as W2, one level down.
Reuses `CostHead` (H2) for the components and `FundingSource` (H1) for the source, so no new models.

**JUDGEMENT.** The breakdown is optional and independent of `cost_heads`: a filing may break down
either the total project cost or the amount already spent, or both. They are not the same split and
must not be merged into one list.

---

## H9 — per-allottee Pre-IPO Placement detail

**OBSERVED.** TVS Supply Chain 2023 p85:

> "This includes proposed allotment of **2,777,778 Series E CPPS aggregating to ₹ 500 million to
> Allanzers Fin Net Private Limited**, **2,222,223 Series E CPPS aggregating to ₹ 400 million to
> Satta Securities Private Limited** and **555,556 Series E CPPS aggregating to ₹ 100 million to
> Western India Logistics Company Private Limited.**"

**DERIVED — and a lesson.** H4 (v0.5.0) modelled the placement as one ceiling, one percentage and a
boolean, because **SAEL was the only document consulted**. TVS is the counter-example: the same
disclosure carries a named, tranched structure. **One document was not enough to generalise a
field**, which is precisely the error class the v0.1 findings note (C1, risk taxonomy) had already
named.

**JUDGEMENT.** `PlacementAllottee{name, instrument_class, securities_count, amount_crore}`, and
`Offer.pre_ipo_placement_allottees`. Empty when only a ceiling is stated (the SAEL shape), so both
documents are representable.

---

## H10 — stated percentage ceilings are data, not constants

**OBSERVED.** Coffee Day 2015 p123:

> "To be finalised upon determination of the Issue Price. The amount **shall not exceed 25% of the
> Gross Proceeds.**"

Pine Labs 2025 p25:

> "The amount to be utilised for general corporate purposes and unidentified inorganic acquisitions
> **shall together not exceed 35% of the Gross Proceeds.** The amount to be utilised for each of
> general corporate purposes or for unidentified inorganic acquisitions individually, **shall not
> exceed 25% of the Gross Proceeds.**"

**DERIVED.** `CHECK_SPEC.GCP_WITHIN_REGULATORY_CAP` is a *check*, not a field — its description is
"GCP <= 25% of gross proceeds". So (a) the issuer's stated cap had nowhere to be stored, and (b) the
check cannot be computed without it, and (c) **its constant 25% is wrong for Pine Labs' 35%
combined cap.** Two issuers, two caps: the threshold is data.

**JUDGEMENT.** Three additive fields rather than a restructuring of `CHECK_SPEC`:
`UseOfProceedsItem.stated_max_pct_of_proceeds`, `UseOfProceeds.stated_combined_cap_pct`, and a
`stated_cap_basis` so the denominator is explicit (both documents say Gross Proceeds; it is stated,
not assumed). The check's `CHECK_SPEC` entry is left as CONDITIONAL — it now has inputs, and
re-pointing it at the stated cap is P3 reconciliation work, not a schema-only edit.

---

## H11 — Promoter cost of acquisition

**OBSERVED.** TVS Supply Chain 2023 p83:

> "**Average cost of acquisition of Equity Shares by our Promoters and the Selling Shareholders** as
> at the date of this Draft Red Herring Prospectus, is:"

**DERIVED.** `SellingShareholder.waca_per_share_rupees` existed; `Promoter` had no equivalent, so
promoters who are not selling had nowhere to hold it — while the document prints the two side by
side specifically so they can be compared.

**JUDGEMENT.** Named `cost_of_acquisition_per_share_rupees`, not `waca_*`, because the disclosure is
an average cost, not a weighted average sale consideration; the two are related but not the same
figure.

---

## The rejected candidate — recorded so it stays rejected

**Hathway Cable 2009 p71** (4/5 families):

> "…brokerage, SEBI filing fees and Stock exchange fees … will be shared between the Company and the
> Selling Shareholders in the proportion of the Equity Shares being issued /offered in the Fresh
> Issue and Offer for Sale respectively. **All other Issue expenses** … will be paid by the
> Company."

**JUDGEMENT — rejected.** Purely **qualitative**: no amounts are stated anywhere (the filing prints
`[·]`). A `Caveat` at `/offer/offer_expenses_crore` carries the rule verbatim, quote included.
Adding an expense-bearer model would be schema growth for prose, and `Offer.offer_expenses_crore`
still holds the total once priced.

This is written down deliberately. A rejection that is not recorded gets "re-discovered" on the next
gate and accepted by a different reviewer — the candidate would look new.

---

## The rule the gate applied, now used consistently

> A `Caveat` carries **prose** at a pointer. It is adequate when the disclosure is *qualitative* — a
> rule, a warning, a qualification. It is **not** adequate when the disclosure is *structured data* —
> numbers, parties, lists — that a consumer or a reconciliation check must read.

Applied to all seven candidates it accepted five changes and rejected one. Written here because it
is the criterion that decides `forced` vs `caveatable`, and it will be applied again at the re-gate.

---

## State and cost

Additive and optional throughout, so v0.5 payloads still validate; per README rule 3 this is still a
**minor** bump, so v0.5 measurements are invalidated. New model: `PlacementAllottee` (1). New fields:
12. `$defs`: 41 → 42. Contract tests: 38 → 44 (suite 142 → 148).

**v1.0.0 is not frozen.** The re-gate on v0.6.0 needs a fresh pre-registration first. Two things
should probably change in it:

1. **Probe more sections.** The gate covered risk / financials / objects only; four of the five
   forced changes were in `objects` and one in `risk`. Capital structure, promoters, litigation,
   related-party transactions and approvals were never probed — at ~$14 per added section, worth it.
2. **Fix `nuziveedu-seeds`.** It yielded 1 of 3 sections, so under the pre-registration it could not
   count as passing. A document that cannot be probed is not a clean document.
