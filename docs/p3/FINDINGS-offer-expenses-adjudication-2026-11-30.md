# Offer-expenses adjudication — ENCODE `Offer.expense_allocation` (2026-11-30)

Pre-registration v6 §4: the offer-expenses rejection (carried since gate 1) is **contested** under the
corrected measure, and "the next session adjudicates it explicitly, after reading the four documents —
do not flip it because a re-measure raised its score." This is that adjudication, on the merits.

Labels: `OBSERVED` (verbatim, page) · `DERIVED` · `JUDGEMENT`.

## 1. The four documents read (OBSERVED)

| doc | page | quote |
|---|---|---|
| HDFC Life 2017 | p147 | "All expenses with respect to the Offer will be borne by the Selling Shareholders in proportion to their respective Offered Shares and in accordance with applicable law. Payments, if any, made by our Company in relation to the Offer shall be on behalf of the Selling Shareholders and such payments will be reimbursed by the Selling Shareholders to our Company in proportion to their respective Offered Shares." |
| IRCON 2018 | p114 | "All Offer related expenses shall be borne by the Selling Shareholder through the DIPAM. However, expenses in relation to: (i) the filing fees to SEBI; (ii) NSE/BSE charges for use of software for the book building; (iii) payments required to be made to Depository or the Depository Participants …; and (iv) fees payable to Stock Exchange … shall be payable by BRLMs but on a reimbursable basis from the Company; and printing and stationery expenses, shall be borne by the BRLMs. Payments, if any, made by our Company in relation to the Offer shall be on behalf of the Selling Shareholder and such payments will be reimbursed to our Company." |
| HDB Financial 2024 | p140 | "our Company and the Promoter Selling Shareholder agree to share the costs and expenses directly attributable to the Offer, on a pro rata basis, in proportion to the number of Equity Shares issued and Allotted by the Company through the Fresh Issue and sold by the Promoter Selling Shareholder through the Offer for Sale, upon listing of the Equity Shares…" |
| Hathway 2009 | p71 | "underwriting commissions, brokerage, SEBI filing fees and Stock exchange fees for usage of book building facility will be shared between the Company and the Selling Shareholders in the proportion of the Equity Shares being issued/offered in the Fresh Issue and Offer for Sale respectively. All other Issue expenses, such as printing, advertisement, listing fee, auditors fees, registrar fee, legal fees, etc will be paid by the Company." |

## 2. Four more documents say the same thing (OBSERVED — beyond the four the pre-reg required)

| doc | page | quote (abbrev.) |
|---|---|---|
| Metropolis 2018 | p111 | "other than the listing fees which will be paid by our Company, all costs, fees and expenses with respect to the Offer will be shared amongst our Selling Shareholders, on a pro rata basis, in proportion to the number of Equity Shares sold by each Selling Shareholder in the Offer for Sale…" |
| Canara HSBC 2025 | p121 | "…shall be borne by the Selling Shareholders in proportion to the Equity Shares offered in the Offer. All the expenses relating to the Offer shall be paid by our Company in the first instance. Upon commencement of listing … each Selling Shareholder shall reimburse our Company…" |
| TVS Supply Chain 2023 | p191 | "Other than (i) the listing fees which shall be solely borne by the Company; and (ii) fees for counsel to the Selling Shareholders … solely borne by the respective Selling Shareholders; all costs, fees and expenses with respect to the Offer shall be shared by the Company and the Selling Shareholders, on a pro rata basis…" |
| Aster 2017 | p118 | "The fees and expenses relating to the Offer shall be shared, upon successful completion of the Offer, in the proportion … in proportion to the respective Equity Shares offered by each of them…" |

**Eight documents, 2009–2025, spanning pure-OFS (IRCON, HDFC Life) and mixed (HDB, Hathway, TVS,
Aster, Metropolis, Canara HSBC).**

## 3. The structure these eight documents share (DERIVED)

Every instance has the same four components, none idiosyncratic:

1. **bearer** — who bears the expenses: the Company, the Selling Shareholder(s), shared, or the BRLMs.
2. **basis** — the allocation basis: "pro rata to Offered Shares" / "pro rata to shares issued in the
   Fresh Issue and sold in the Offer for Sale". The denominator wording varies; the concept does not.
3. **carve-outs** — heads that depart from the default bearer: listing fees → Company (Metropolis,
   TVS, Canara); SEBI/NSE/depository/stock-exchange fees → BRLMs on a reimbursable basis (IRCON);
   "all other Issue expenses" → Company (Hathway); counsel fees → respective SS (TVS).
4. **reimbursement** — payment mechanics: Company pays first / on behalf, then the SS reimburses
   (HDFC Life, IRCON, Canara HSBC).

## 4. The decision: ENCODE (JUDGEMENT)

The gate-1 rejection ("qualitative prose, no amounts → a Caveat carries it") was coherent at the time
and remains half-true — the text *is* prose, and a Caveat *can* hold the rule as a string. But three
things, none of them the re-measured score, tip it:

1. **It is not prose.** It is an allocation rule with an enumerable bearer and a shared basis, stated
   in eight documents across sixteen years. A Caveat stores the *sentence*; it does not store *who
   bears, on what basis, with what carve-outs* as data — and those are the facts the rule asserts.
2. **It determines how net proceeds split.** In a mixed offer the Company's and the Selling
   Shareholders' shares of the offer expenses are different numbers; in a pure-OFS offer the expenses
   belong entirely to the Selling Shareholder side. The existing `UseOfProceeds.offer_expenses_crore`
   is a single scalar keyed to the Company's proceeds and **cannot** express this. This is the
   conflation class the schema exists to prevent, not "nice-to-have" detail.
3. **The current schema silently loses the fact for pure-OFS documents.** `UseOfProceeds` is the
   Company's-proceeds block; IRCON and HDFC Life receive no proceeds, so their offer-expense
   statement has no field at all — it is not even Caveat-carried today, it is dropped.

The "no amounts" objection is answered: at DRHP stage the amounts are `[●]`, so there is nothing to
allocate numerically — but the **rule** is stated and is the data that survives into the RHP.

## 5. What is encoded (v0.10.0)

`Offer.expense_allocation: OfferExpenseAllocation | None`, with:

- `OfferExpenseBearer` (StrEnum): `company` / `selling_shareholders` / `shared` / `brlms` / `other`.
- `OfferExpenseAllocation.bearer` — the default bearer.
- `.basis` (free text ≤500) — the allocation basis in the filing's words.
- `.carve_outs: list[OfferExpenseCarveOut]` — `{head, borne_by}` for heads that depart from the default.
- `.reimbursement` (free text ≤500) — the payment/reimbursement mechanics.

`basis` and `reimbursement` are free text because their exact wording varies while the concept is
shared; forcing an enum there would be exactly the single-document-generalisation error the
3-document rule forbids.

## 6. What is NOT encoded (recorded, not silently dropped)

- **Per-head amount breakdown** (HDFC Life p147 "break-up for the Offer expenses"; IRCON p114
  "estimated Offer expenses"). Amounts are `[●]` at DRHP; a per-head amount list is a Prospectus-stage
  fact. Recorded, deferred.
- **Withdrawal contingency** (Aster p118: if the Offer is withdrawn, the Company bears all). One
  document — below the 3-document bar.
- **The `offer_expenses_crore` scalar is not moved or split.** `UseOfProceeds.offer_expenses_crore`
  stays as-is (rule 4: no in-place mutation). The new `Offer.expense_allocation` records the *rule*;
  splitting the *amount* into Company/SS shares is Prospectus-stage and is noted as such in the
  field's description.

## 7. Housekeeping

- This **reverses** the gate-1 / v0.4–v0.9 "KNOWN REJECTION" for offer expenses, on new grounds
  (multi-document evidence + the pure-OFS loss), not on the re-measured score. The old rejection
  notes in `v0.7/v0.8/v0.9` comments are superseded and are left untouched (append-only rule).
- The other four §4.4 rejections (wilful defaulter, no dividends, pending-deployment instruments,
  Board material-developments statement) are **not** re-opened by this decision.
