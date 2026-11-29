# Gate 3 — VOID on protocol, 18 new candidates, and the error class behind them (2026-11-29)

Run: `runs/20261129T190419Z-gate` (log: `runs/2026-11-29-gate3/run.log`).
Pre-registration: `GATE-preregistration-v5-gate3-2026-11-29.md`.

## 1. The run is VOID — for two independent reasons, both mine

**VOID 1 — spend cap exceeded.** §4 sets a $85 cap and voids the run if exceeded. The run reached
**$85.04 at 475 of 490 calls**, and the harness stopped. My cost estimate was **$78**; actual was
**$85.04**, because v0.8.0's larger schema raises prompt tokens (~$0.179/call vs gate 2's $0.160).
That is the **third** time in this session I have underestimated a run's cost.

**VOID 2 — a document fell below the coverage floor.** The truncated tail was Pine Labs, leaving it
with **2 of 5 sections**. §4 requires ≥3 for a document to count as passing.

So this run cannot be scored. Its 18 candidates are still model output worth reading — but they are
**leads, not gate output**, and nothing here is a gate verdict.

## 2. The 18 candidates, grouped

4 of them converge on one thing, and it is a defect I introduced in v0.8.0 an hour earlier.

### A. Materiality thresholds — my v0.8.0 field is WRONG (4 candidates, verified across 5 documents)

| doc | page | stated basis |
|---|---|---|
| IRCON 2018 | p693 | "Rs.330.10 million … material pending litigation" = **1% of total revenue** |
| **Metropolis 2018** | **p515** | "in excess of **two per cent. of the consolidated profit after tax**" |
| **SAEL 2025** | **p646** | "5% of the average of the absolute value of the **profit/loss after tax**" (₹103.19m) |
| **Tata Capital 2025** | **p632** | "5% of the average of the absolute value of **profit or loss after tax**, as per the last three restated consolidated financial statements" (₹1,654.6m) |
| **Tolins Tyres 2024** | **p413** | "5% of the average of the absolute value of **profit or loss after tax**" |

**Four of five documents use PAT; one uses revenue.** In v0.8.0 I added
`Financials.litigation_materiality_threshold_pct_of_revenue` — a field whose **name bakes in the
basis** — from IRCON alone. The pipeline would write Metropolis's **2** and SAEL's **5** into a field
called `..._of_revenue`, silently mislabelling the denominator. That is the information-destruction
class the schema exists to prevent, and I introduced it while fixing an information-destruction bug.

The panel said so, independently and in the same words: *"The only percentage field is
`litigation_materiality_threshold_pct_of_revenue`. Recording 2 there would mislabel the base as
revenue; there is no field for the threshold basis (PAT)."*

**Separately**, materiality for **creditors** is a different policy with a different basis — SAEL
p659: "creditors … to whom an amount exceeding **5% of the total trade payables**". So there are at
least two materiality policies, each with its own basis, and v0.8.0 conflated them into one
revenue-denominated field plus a bare creditors threshold.

### B. Shape errors — one field where the document prints two, or two where it prints one (3)
| # | M | doc | issue |
|---|---|---|---|
| 8 | 4 | GMR 2014 p65 | v0.8.0 split CWIP and intangibles-under-development into **two** fields, but GMR prints **one combined balance** — so a combined figure cannot be stored without inventing a split |
| 1 | 5 | Brainbees 2024 | `shareholder_count` is one number; the filing prints **equity and preference holders separately** |
| 12 | 4 | GMR 2014 | `LitigationCase.affects` is a **single** enum; one criminal case is filed jointly against the issuer **and** a director |

### C. Coverage still missing (7)
| # | M | doc | issue |
|---|---|---|---|
| 7 | 4 | GMR 2014 | revenue by **stream** (electrical energy / mining / CERs) and per plant |
| 13 | 4 | Hathway 2009 | revenue by **stream** (cable vs broadband) — same gap, different era |
| 9 | 4 | House of Pearl 2006 | **loan-level** secured borrowings: lender, facility type, security package |
| 5 | 4 | HDB 2024 | anchor lock-in periods printed in **days** (90/30); `LockIn.period_months` only |
| 2 | 5 | Tata 2025 | **rights issue** before the RHP — a third contingent offer mechanic |
| 6 | 4 | SAEL 2025 | **CCDs** (17,400 × ₹100,000) — convertible *debentures*, not preference shares |
| 18 | 4 | TVS 2023 | related-party transactions **eliminated on consolidation** as a separate set |

### D. Probably caveat-representable (2, unverified)
| # | doc | issue |
|---|---|---|
| 10 | BPTP 2009 | licences held in land owners' names with transfer applications filed |
| 11 | Brainbees 2024 | ceiling on aggregate foreign investment at 49.50% of post-listing holding |

## 3. The finding that matters more than any candidate

**Three separate times in this session I generalised a schema field from a single document, and each
time a later document showed the generalisation was wrong:**

| # | field added | built from | contradicted by | cost |
|---|---|---|---|---|
| 1 | `Offer.pre_ipo_placement_*` (v0.5 H4) | SAEL only — states a ceiling | TVS names three tranched allottees | v0.6 H9 had to add a list |
| 2 | `litigation_materiality_threshold_pct_of_revenue` (v0.8 H22) | IRCON only — 1% of revenue | Metropolis 2% of PAT; SAEL/Tata/Tolins 5% of avg absolute PAT | **wrong now**; the name asserts a false basis |
| 3 | `capital_work_in_progress_crore` + `intangible_…` (v0.8 H18) | split fields | GMR prints one combined balance | combined figures unrepresentable |

I wrote the lesson down after instance 1 — *"one document is not enough to generalise a field"* —
in `v0.7/FINDINGS-v07.md`, and then committed instances 2 and 3 in the very next version.

**This is the dominant failure mode of the whole schema effort, and it is a process failure, not a
knowledge failure.** The gate keeps finding it, which means the gate works and my encoding step does
not.

### The process fix, before any v0.9.0

**No field may be encoded from fewer than three documents, and its *name* may not assert a basis the
documents do not share.** Concretely, for every proposed field:

1. grep the corpus for the disclosure across eras and sectors (the candidate's own quotes are a
   starting point, not the sample);
2. record at least three instances with page + quote in the findings note, *including disagreeing
   ones*;
3. if the basis, units or shape vary, model the variation explicitly (`basis` as a field, or a list)
   and keep the varying part out of the field name;
4. where a field's name already carries an assumption (`…_pct_of_revenue`), rename it so the
   assumption is data.

Applied to the materiality case this yields:

```
MaterialityPolicy{scope, basis, pct, amount_crore, lookback}
   scope: litigation | creditors
   basis: revenue | pat | average_absolute_pat | trade_payables
```
as a list on `Financials` — one policy per scope, basis always explicit, no basis in any name.

## 4. Status, stated exactly

* **Gate 3: VOID.** Not failed, not passed. The 18 candidates are leads.
* **All 28 gate-2 candidates remain adjudicated** (16 in v0.7.0, 7 in v0.8.0, 5 rejected).
* **v0.8.0 contains at least one wrong field** (`litigation_materiality_threshold_pct_of_revenue`) and
  one wrong shape (split CWIP). It should not be treated as a candidate for freezing.
* **Theme G from gate 2 was never encoded.** `docs/schema/v0.8/FINDINGS-v08.md` claims "all 28
  candidates adjudicated"; the pre-RHP rights issue (Tata Capital) was listed as theme G in the
  gate-2 register and then skipped — neither encoded nor explicitly rejected. Gate 3 resurfaced it at
  **5/5**. That claim in FINDINGS-v08 is **wrong as written** and is corrected here.

## 5. What I would do next

1. **Correct v0.8.0's two errors** (materiality basis, CWIP shape) — these are wrong now, not
   merely incomplete.
2. **Apply the 3-document rule** to every remaining candidate before encoding: revenue-by-stream,
   loan-level borrowings, `affects` multiplicity, lock-in days, holder-count split, CCDs/convertible
   securities, rights issue, RPT eliminated-on-consolidation.
3. **Only then re-gate**, with a corrected spend cap (~$100, from a measured $0.179/call × 490) and
   with Pine Labs' missing probes run first.

Re-gating v0.8.0 now would spend ~$90 to rediscover the 18 candidates this void run already produced.
