# Schema v0 vs. a real document — findings

**Sample:** JSW Cement Limited — Red Herring Prospectus, dated 1 August 2025.
774 pages · 403,343 words (~545k tokens) · 12.3 MB · text layer present (Aspose producer).
SHA-256 `50844b88dd3481d495d7c50d03785dcbdeddcc3cc82b1aa6633ecc729a34ca4a`
Source: issuer website (`jswcement.in`), reached via SEBI public-issues listing. First-hand
per D4 — not an aggregator.

Chapter map (PDF pages): Risk Factors 45 · Basis for Offer Price 177 · Our Business 283 ·
Capital Structure 349 · Our Management 360 · Financial Information 507. Objects of the
Offer 155.

Purpose: answer the six `# REVIEW` questions in `drhp.py` empirically rather than by
guess, and find the gaps I did not know to ask about.

---

## Corrections to the roadmap

**Document length was underestimated by 2.2×.** `roadmap.md` says a DRHP is 150–250k
tokens. This RHP is **~545k**. The chunking argument therefore gets stronger, not
weaker: at Qwen3-8B's 32k context, a document is ~17 context windows, not ~5. Fix the
figure in `§2`, `§7 R5` and the O15 write-up.

---

## The six REVIEW questions

### Q2 — `severity` : **drop it**

The document disclaims it in the chapter's own preamble:

> "Unless specified or quantified in the relevant risk factors below, we are not in a
> position to quantify the financial or other implications of any of the risks
> mentioned in this section."

Severity is never stated, never implied by a numbering scheme, and explicitly
disclaimed. It is a model judgement with no ground truth — it cannot be scored, it will
depress IAA, and it has no place in an extraction benchmark. If it is wanted at all it
belongs to a separate downstream task with its own annotation effort.

**Action:** delete `RiskFactor.severity`.

### Q1 — risk taxonomy : **drop `subcategory`**

The actual structure is three ICDR groupings — `INTERNAL RISKS`, `EXTERNAL RISKS`,
`RISKS RELATING TO THE OFFER` — each followed by a **flat numbered list** of risks.
There is no operational / regulatory / financial / legal second level. I invented that
taxonomy; it does not exist in the source, so it has no ground truth and the same
fatal flaw as `severity`.

**Action:** keep `category` as a 3-value enum (`internal` / `external` /
`offer_related`); delete `subcategory`. If sub-classification is valuable, it is a
downstream classifier over extracted risk text, not an extraction target.

### Q5 — is total issue size stated? : **yes, keep it**

Stated numerically on the cover: *"aggregating up to ₹36,000 million"*, equal to
Fresh Issue ₹16,000.00 million + Offer for Sale ₹20,000.00 million exactly. So
`total_issue_crore` is a real disclosed field and check R3
(`issue_size_fresh_plus_ofs`) is computable and exact.

**Action:** keep all three. Add a note that OFS is *larger* than the fresh issue here
(₹2,000 cr vs ₹1,600 cr) — headline "raise size" is a misleading number in this domain,
which is precisely why the split matters.

### Q6 — share counts : **drop them**

`[●]` appears 56 times in the document, and share counts are among the placeholders:
the shares do not exist at RHP stage. An RHP cannot supply share counts.

**Action:** remove `shares` from `ShareholdingLine` and `lot_size_shares` from `Offer`
for RHP inputs, or model them as placeholders (see below). Restore only for the final
Prospectus.

### Q4 — Ind AS note-level detail : **confirmed out of scope for v1**

Restated consolidated financials run from p507 and the notes are dense. Extraction
value is real but it is a second project. Leaving out of v1 is correct.

### Q3 — evidence / gaps granularity : **needs a third state, see below**

Not answerable from the document alone, but the document revealed that the current
two-channel model (`evidence`, `disclosure_gaps`) is **insufficient**. See finding 1.

---

## Findings I did not know to ask about

### 1. `[●]` is a first-class third state, and the schema cannot represent it

This is the most important change. An RHP is filed **before pricing**, so a large set of
high-value fields are deliberately blank:

| Field | Value in this RHP |
|---|---|
| Net Proceeds | `[●]` — depends on offer expenses, unknown until pricing |
| Price band (floor/ceiling) | `[●]` — "THE PRICE BAND AND THE MINIMUM BID LOT WILL BE DECIDED" |
| Offer price | `[● ]` |
| General corporate purposes amount | `[●]` |
| Share counts, lot size | `[●]` |
| Market cap, P/E | `[●]` (derived from price) |

Today those must be forced into either a fabricated number or a `disclosure_gap`. Both
are wrong: the document *did* disclose the field, it just did not price it yet. And the
distinction is exactly the kind of thing a downstream analyst cares about — "not
applicable yet" is different from "not disclosed".

**Action:** add a `PlaceholderState` / `Value` wrapper so a leaf can be
`priced` · `placeholder` · `not_disclosed`. This also makes RHP-vs-Prospectus
extraction comparable.

### 2. Two of the eight reconciliation checks are dead on RHPs

R1 (`uop_sums_to_net_proceeds`) and R2 (`uop_pcts_sum_to_100`) both need Net Proceeds,
which is `[●]`. They will return `unverifiable` for every RHP. That is honest — but a
benchmark where 25% of checks are permanently unverifiable is a badly designed
benchmark.

**Action:** mark each check as RHP-computable / Prospectus-only, and report
reconciliation accuracy only over the computable denominator.

### 3. A new check class: placeholder bound satisfiability ✅

Found by accident and genuinely interesting. The summary chapter states:

> "The amount utilised for general corporate purposes shall not exceed 25% of the Gross
> Proceeds."

We can *compute* without knowing any placeholder value:

- Gross proceeds (fresh) = ₹16,000.00 m → GCP cap = **₹4,000 m**
- Nagaur ₹8,000 + debt repayment ₹5,200 = ₹13,200 m from Net Proceeds
- So Net Proceeds ∈ [13,200, 16,000] → GCP = Net Proceeds − 13,200 ∈ **[0, 2,800]**
- 2,800 < 4,000 → **constraint satisfied**

A check that passes even when every input is `[●]`, by reasoning over bounds. This is a
distinctly "beyond extraction" capability and a strong blog/paper point: reconciliation
as *constraint satisfaction*, not just equality.

**Action:** add `GCP_WITHIN_REGULATORY_CAP` to `CheckId`, and a general bound-solver
check type.

### 4. `UseOfProceedsItem` conflates project cost with proceeds allocated

This is a schema bug. The actual structure is three-layered:

| | ₹ million |
|---|---|
| Total estimated cost, Nagaur project | 26,972.50 |
| Already deployed as of 30 Jun 2025 | 12,403.58 |
| Balance to be funded | 14,568.92 |
| ├ from Net Proceeds | 8,000.00 |
| └ from Project Loan | 6,568.92 |

One `amount_crore` field cannot hold this. Extraction would silently produce ₹8,000 as
"the amount", losing the ₹26,972 project scale — a material error for anyone doing capex
analysis.

**Action:** split into `total_project_cost`, `already_deployed`,
`amount_from_proceeds`, `amount_from_other_sources[]`, `sources_note`.

### 5. General corporate purposes is an *item*, not an "unallocated" field

GCP appears as line #4 in the objects table. `UseOfProceeds.unallocated_crore` is a
field that will be empty in practice.

**Action:** delete `unallocated_crore`; make GCP an item with `category="general_corporate"`.

### 6. OFS proceeds are explicitly excluded from Net Proceeds

> "Our Company will not receive any proceeds from the Offer for Sale, and accordingly,
> the proceeds from the Offer for Sale will not form a part of the Net Proceeds."

Good news: the document states the invariant that check R3 and the fresh/OFS split
encode. Worth turning into an explicit check.

**Action:** add `OFS_EXCLUDED_FROM_NET_PROCEEDS`.

### 7. Everything is ₹ million, including narrative

Even in prose: "the total estimated cost for the Nagaur Project is ₹ 26,972.50 million".
The `Money.source_unit` design pays off immediately; a `float` in crore would have been
a silent 10× error.

---

## Verdict

Schema v0's *shape* survives — the three-channel design, `Money` with source units, the
closed `CheckId` enum, and pass-1/pass-2 reconciliation all held up and made the
analysis above possible.

Four things must change before v1: **placeholder state**, **UOP cost/proceeds split**,
**drop severity and subcategory**, and **check computability metadata**. None of them
would have been found by reasoning; all of them would have poisoned the SFT labels
silently.

Next: two more documents chosen to stress different schema areas — a financial-services
issuer (different Ind AS treatment, different risk taxonomy) and an OFS-heavy issuer
(where fresh issue is small).

---

## Decisions taken during the walkthrough (running log)

Accumulated as we read the document page by page. These supersede the corresponding
REVIEW questions in `drhp.py`.

| # | Decision | Rationale |
|---|---|---|
| W1 | **`Issuer.registered_state` only** — no street address | State is all any real field needs (jurisdiction); dropping the street address removes a release-day privacy problem for promoters and directors. Confirmed by user. |
| W2 | **Document identity = three layers**: `sha256` (bytes) · `(CIN, filing_date, doc_type, version)` (document) · `doc_id` slug (human key) | CIN is the right issuer key, not a name slug — `JSW CEMENT LIMITED` / `JSW CEMENT LTD.` / `JSW Cement Ltd` share one CIN. Recorded because `filing_date` must come from the *document* (2025-08-01), never the listing page (Oct 2026). |
| W3 | **`SellingShareholder` is v1** — name, type, amount, weighted average cost of acquisition | One small table on the cover plus a fuller version in Offer Structure. Cost basis is genuinely useful and it unlocks a fully-computable cross-table check. |
| W4 | **Checks split into two explicit classes**: `numeric` (computed from values) vs `assertional` (a stated invariant, verified by quote + containment) | They fail for completely different reasons; conflating them makes the reconciliation metric mushy. Example: `ofs_excluded_from_net_proceeds` is asserted in prose, not computed. |
| W5 | **`deployment_schedule` is v2, with a promotion trigger** | Sparse (capex objects only) and format-heterogeneous (`FY26/FY27` vs "as incurred" vs "as per project report"). **Promote to v1 if ≥70% of capex objects in the P3 pilot carry a real multi-period schedule with rupee amounts.** |
| W6 | **`amount_from_other_sources` is v1** | Prevents the 3.4× error: ₹26,972.50m project cost vs ₹8,000m from proceeds, with ₹6,568.92m from a project loan. One number in the same row. |

## Checks discovered by reading a real document

Added to `CheckId`, all verified computable on this RHP:

| Check | Class | Verified |
|---|---|---|
| `ofs_total_equals_sum_of_selling_shareholders` | numeric | 9,318 + 9,385 + 1,297 = 20,000.00 ✓ |
| `project_cost_equals_deployed_plus_balance` | numeric | 12,403.58 + 14,568.92 = 26,972.50 ✓ |
| `balance_equals_debt_plus_proceeds` | numeric | 6,568.92 + 8,000.00 = 14,568.92 ✓ |
| `gcp_within_regulatory_cap` | numeric (bounds) | GCP ∈ [0, 2,800] vs cap 4,000 ✓ — **passes with every input `[●]`** |
| `cin_matches_incorporation_year` | structural | MH / 2006 encoded in `U26957MH2006PLC160839` |
| `ofs_excluded_from_net_proceeds` | assertional | stated verbatim on p155 |
| `uop_sums_to_net_proceeds` | numeric | ✗ **uncomputable on RHPs** — Net Proceeds is `[●]` |
| `uop_pcts_sum_to_100` | numeric | ✗ **uncomputable on RHPs** |

## Document defects found (a benchmark must not "fix" these silently)

- **Utilization of Net Proceeds table is numbered 1, 2, 4.** There is no row 3. Verified
  in both the text layer and the rendered page — a defect in the RHP, not a parsing
  artifact.
- **The 25% GCP cap lives in footnote (2)**, not in any table. Constraints hide in
  footnotes; a table-only extractor never sees them. Direct argument for D12.
- Numbers like the ₹12,403.58m "deployed" figure are **date-stamped** (as of 30 Jun 2025)
  and meaningless without it.

### Walkthrough step 5–6 additions

| # | Decision | Rationale |
|---|---|---|
| W7 | **Fourth parallel channel `caveats: [{applies_to: <pointer>, text, quote}]`** | Some disclosures attach to a *group* of fields, not one value. Neither `evidence` (a value's citation) nor `disclosure_gaps` (something missing) can hold them. Carries: FY2023 vs FY2024/25 non-comparability due to deconsolidation; CRISIL data being commissioned and paid for by the issuer; "fund requirements not appraised by any bank or financial institution". |
| W8 | **`RiskFactor.severity` and `.subcategory` deleted** | Confirmed empirically. Chapter is 60 pages of 774, structured as exactly three groups (`INTERNAL` p46 / `EXTERNAL` p94 / `RISKS IN RELATION TO THE OFFER` p100), 59 numbered risks, flat numbering restarted per group, no second level. The preamble explicitly disclaims quantification. Both fields were invented and have no ground truth. |
| W9 | **Placeholders are a sibling `placeholders: [pointer]` list, not a type on `Money`** | Proven by p177: "the Offer Price is **`[●]`** times the face value" — the placeholder is a *multiplier*, not money. A Money-only qualifier cannot represent it. Any leaf can be a placeholder. |
| W10 | **`PeerComparison` block proposed** (name, metric, year, value, source-flag) | p177 carries a CO2-emission-intensity peer table with real numbers for 7 peers and `-` for not-reported. p179 carries a peer P/E table. Note the `-` is a *third-party* non-disclosure, distinct from `[●]`. |
| W11 | **Claims chapters must not be extracted as facts** | "Basis for Offer Price" is a superlatives page: "among the top 10", "India's largest", "lowest CO2 intensity". Self-serving, issuer-commissioned evidence. If extracted at all, every CRISIL-derived claim gets a `caveat` recording sponsorship. |
