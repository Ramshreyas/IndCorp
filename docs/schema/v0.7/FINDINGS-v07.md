# Schema v0.7 — the pre-issue capital account

v0.7.0 supersedes v0.6.0. All eight changes come from the **D28 re-gate**
(`docs/p3/GATE-verdict-2-2026-11-29.md`), where 16 of 28 candidates sat in `capital_structure` — a
section the panel had never been shown. Each quote was checked against the page before encoding.

Labels: `OBSERVED` (verbatim, page) · `DERIVED` · `JUDGEMENT`.

**This is one pass on one subject**, not eight patches. Preference classes, lock-in, share-capital
history, option pools, pledges and offer allocation are all facets of the same question — *what is
the capital account before the Issue, and how does it become the post-Issue one?* Fixing them
together is why the version exists rather than six.

---

## H12 — preference share classes → `PreferenceShareClass`, `CapitalStructure.preference_shares`

**OBSERVED.** Brainbees Solutions 2024 p133:

> "**35,183,570 Preference Shares shall be converted into 35,183,570 Equity Shares** prior to filing
> of the Red Herring Prospectus with the RoC."

GMR Energy 2014 p87:

> "Cumulative Preference Shares: **Up to 981,610,756 Equity Shares** of"

Emaar MGF 2010 p92:

> "The Company issued and allotted an aggregate of **629,550,000 redeemable cumulative Preference
> Shares** to Citibank International Plc on July 20, 2010 upon conversion of 62,955 fully convertible
> debentures"

TVS Supply Chain 2023 p165:

> "**3,153,220 Series D CCPS shall be converted into a maximum of 7,097,626** fully paid-up Equity
> Shares of face value of ₹1 each"

**DERIVED.** Four documents, four different shapes: 1:1 conversion (Brainbees), a cap (GMR), issuance
on debenture conversion (Emaar), and a non-1:1 ratio with a named class (TVS). v0.6.0 had authorised
and paid-up `Money` plus a shareholding list — pre-issue capital *classes* had nowhere to live.

**JUDGEMENT — the important one.** `shares_outstanding` and `converts_into_equity_shares` are
**separate fields**. TVS alone proves it: 3,153,220 CCPS become *up to* 7,097,626 shares. A single
"number of preference shares" field would silently conflate two printed figures — the W2 error class
that v0.1 was written to prevent, recurring three schema versions later in a section nobody had
looked at.

---

## H13 — lock-in terms → `LockIn`, `CapitalStructure.lock_ins`

**OBSERVED.** Sahara Prime City 2009 p80:

> "Such lock-in shall commence from the date of Allotment and shall continue for a period of **three
> years** from the date of Allotment."

BPTP 2009 p88:

> "In addition to the lock-in of the Promoter's Contribution, **the entire pre-Issue equity share
> capital** of our Company … shall be locked in for a period of **one year**"

HDB Financial Services 2024 p126:

> "an aggregate of **20% of the fully diluted post-Offer Equity Share capital** … held by the
> Promoter, shall be **locked in for a period of 18 months**"

IRCON 2018 p107:

> "consented to include, **18,810,315 Equity Shares**"

**DERIVED.** Lock-in is a regulatory requirement (ICDR), but its *terms* vary by holder category,
era and capital basis — 3 years vs 18 months vs 1 year, "post-Issue" vs "fully diluted post-Offer",
absolute counts vs percentages. A field per regulatory default would encode the regulation, not the
document; hence a list of terms as printed.

**JUDGEMENT.** `basis` is a verbatim string, not an enum: HDB's "fully diluted post-Offer" and
Sahara's "post-Issue" are different denominators, and inventing a closed set from four documents is
the C1 mistake (impose nothing).

---

## H14 — share-capital history, premium, holder count → four fields

**OBSERVED.** BPTP 2009 p82:

> "The authorised share capital of our Company was **re-classified pursuant to a resolution of the
> shareholders of our Company dated July 30, 2007**, as **Rs. 3,250 million comprising 325,000,000
> Equity Shares and Rs. 250 million** …"

GMR Energy 2014 p87:

> "**20,397,913,861.50**" (share premium account balance before the Issue)

Tata Capital 2025 p133:

> "our Company has **35,781** \* Shareholders (based on **beneficiary position statement available on
> July 31, 2025**)"

**DERIVED.** `CapitalStructure` held the *current* authorised figure only. BPTP shows authorised
capital is a *history*: a dated resolution, a reclassification between equity and preference, two
amounts and a share count. A single `authorised_crore` cannot say any of that.

**RECORDED, NOT CHANGED — a precision limit.** `Money.value_crore` has `decimal_places=4`, so 4 dp of
a crore is ₹10,000. GMR's ₹20,397,913,861.50 becomes 2039.7914 crore — a rounding of about ₹13,861.
Accepted rather than fixed: `source_value` keeps the exact rupee figure, and the error is immaterial
to every check at the 1% default tolerance. **But it is a real loss of information**, so it is
recorded here rather than silently tolerated — the alternative is a `decimal_places` bump that
changes the wire format for every Money in the schema.

---

## H15 — option pool → `EsopPool`, `CapitalStructure.esop`

**OBSERVED.** Tata Capital 2025 p83:

> "an aggregate of **73,106,031 options have been granted** (including an aggregate of **14,010,817
> lapsed, expired and forfeited** options), **4,721,548 options have been vested and not exercised**
> and an aggregate of **44,266,193** optio[ns exercised]"

**DERIVED.** Four counts describing one pool's lifecycle. They cannot be collapsed: granted includes
lapsed, and exercised plus vested-not-exercised do not sum to granted.

**JUDGEMENT.** Modelled as one optional `EsopPool`, not four nullable fields on `CapitalStructure` —
they co-occur and are meaningless apart.

---

## H16 — pledges as data → `Pledge`, `Promoter.pledges`

**OBSERVED.** TVS Supply Chain 2023 p125:

> "**43,213,408 Equity Shares** held by T.S. Rajam Rubbers Private Limited and **19,489,555 Equity
> Shares** held by TVS Mobility Private Limited **are pledged in favour of Vistra ITCL (India)
> Limited**"

**DERIVED.** v0.6.0 had `shares_pledged_pct` only. The document gives absolute counts *per promoter*
with a named pledgee — and pledged shares are a governance risk item where the pledgee matters,
because a release condition can bind the promoter's ability to act.

**JUDGEMENT.** The percentage field stays (some filings state only that), and `pledges` is additive.
Two representations of the same fact is acceptable here because they genuinely differ in
granularity; conflating them was the alternative, and that is what W2 taught us to avoid.

---

## H17 — offer allocation → `OfferAllocation`, `Offer.allocations`, `employee_reservation_shares`

**OBSERVED.** IRCON 2018 p112:

> "**50% of the Net Offer shall be allocated to QIBs** on a proportionate basis"

with 5% of the QIB portion to mutual funds, not less than 15% to non-institutional bidders and not
less than 35% to retail. p103:

> "**Upto 500,000 Equity Shares may be reserved for allocation and Allotment to Eligible Employees**
> Bidding in the Employee Reservation Portion."

**DERIVED.** The allocation split is a structural feature of every book-built offer, and it is
absent entirely from v0.6.0 — the `Offer` had an issue size and a price band, nothing about how the
offer is distributed.

**JUDGEMENT — a list, deliberately.** Fixed fields (`qib_pct`, `nii_pct`, `retail_pct`) would encode
today's ICDR split. SME offers, pre-2010 offers and employee reservations structure differently.
**This is the H4/H9 lesson applied in advance:** v0.5's `pre_ipo_placement_*` was built from a single
document and v0.6 had to add a per-allottee list when a second document arrived. A list does not
need that second version.

---

## §4.4 — the carried-forward rejection

The re-gate returned **candidate #27 (HDFC Life, offer expenses borne by selling shareholders)**. It
is the **rejected** Hathway theme from gate 1 and is **not** encoded. Nothing in the v0.6.0 → v0.7.0
diff would make it representable-differently, so §4.4 applies unchanged: a `Caveat` at
`/offer/offer_expenses_crore` carries it.

Recording this because it is the second time the candidate has appeared. Each future gate will
surface it again; the rejection must outlive the run.

---

## State and what remains

Additive and optional throughout; per README rule 3 this is still a **minor** bump, so v0.6
measurements are invalidated. New models: 6 (`PreferenceShareClass`, `LockIn`,
`AuthorisedCapitalChange`, `EsopPool`, `Pledge`, `OfferAllocation`). New fields: 15. `$defs`:
42 → 48. Contract tests: 44 → 51 (suite 148 → 155).

**Themes A–F are done.** Themes **G–L** from the re-gate register are **not** encoded and remain
unverified candidates:

* **G** pre-RHP rights issue that does not reduce the Fresh Issue (Tata Capital)
* **H** litigation: several amounts per case, materiality policy, wilful-defaulter declaration
* **I** capital WIP / intangibles under development, dividends-declared, depreciation
* **J** creditors and the material-creditor threshold
* **K** pending-deployment instruments; OFS share count as a ceiling
* **L** insurer VNB / APE / PVNBP, printed in INR **billion**

Several of these look caveat-representable (#6 wilful-defaulter declaration, #21 no dividends, #24
materiality policy are qualitative). They need the reading step, not another schema version by
reflex.

**Next:** verify G–L by reading, encode only the forced ones, then re-gate on the result. A re-gate
before that would spend ~$78 to rediscover the same 28 candidates.
