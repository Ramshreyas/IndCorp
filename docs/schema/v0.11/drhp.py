"""munim — DRHP extraction schema, v0.9.0 DRAFT.

Supersedes `v0.8/drhp.py`. See `v0.9/FINDINGS-v09.md` for the page and verbatim quote behind each
change.

**This version exists mainly to correct a mistake in v0.8.0 and to change how fields get added.**
v0.8.0 shipped `litigation_materiality_threshold_pct_of_revenue`, generalised from ONE document
(IRCON, 1% of revenue). Verification across five documents found four of them use profit after tax
instead — so the field name asserted a false basis and the pipeline would have mislabelled the
denominator. That is the information-destruction class this schema exists to prevent.

The rule adopted here, after three separate instances of the same error: **no field may be encoded
from fewer than three documents, and no field name may assert a basis the documents do not share.**
Every field added in this version is backed by three verified page-and-quote instances; the ones that
are not are recorded as below the bar in `v0.9/FINDINGS-v09.md` rather than encoded.

STATUS: not v1.

Design rules
------------
1. **Four parallel channels, one clean payload.**
     evidence         -> JSON Pointer -> verbatim Span        (proof of each value)
     disclosure_gaps  -> pointers the document does not supply (absent != null)
     placeholders     -> pointers rendered as `[●]`            (not yet determined)
     caveats          -> pointer-scoped warnings               (true but misleading)

   These are four genuinely different states and conflating any two of them produces a
   different kind of wrong answer:

     `[●]`        the field exists, the value isn't determined yet (pricing)
     `-`          nil in this category, or the third party didn't report it
     gap          the document does not disclose this at all
     caveat       the value is correct but means less than it appears to

   In particular an RHP is filed *before pricing*, so Net Proceeds, price band, share
   counts and every valuation ratio are `[●]`. Without a placeholder channel the model
   is pushed to either fabricate or file a false gap.

2. **Money is canonical INR crore as Decimal; `currency`, `source_unit`, `source_value`
   and `source_repr` are always preserved.** Filings mix ₹ million (restated financials,
   per ICDR Schedule VI) with ₹ crore (narrative) and put per-share data in ₹ inside the
   same table. `source_repr` keeps the literal text — `"(1,637.69)"` — so a lost minus
   sign is detectable after the fact rather than silently plausible. **v0.4:** `currency`
   carries the ISO 4217 code so a foreign-currency amount (`AED 5.97 million`) is
   preserved verbatim rather than destroyed as `unknown` or silently converted to crore.

3. **`qualifier` distinguishes a ceiling from a point value.** "Up to ₹16,000 million"
   is not ₹16,000 million.

4. **Constrained-decoding friendly**: no `Union`, no `Any`, no free-form dicts in the
   payload. Every field is required-with-default. Closed enums for every categorical.

5. **Checks carry their own metadata in code, not in the payload** (`CHECK_SPEC`), so
   the decoding grammar stays small and the eval knows its denominator.

6. **Currency is never converted across currencies.** `value_crore` exists only when
   `currency == "INR"`; a foreign-currency amount leaves `value_crore` as `None` and is
   carried by `currency` + `source_unit` + `source_value` + `source_repr`. Inventing an
   exchange rate is a fabrication, and a validator forbids it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

SCHEMA_VERSION = "0.11.0"

# RFC 6901 JSON Pointer, rooted at the payload object.
JsonPointer = Annotated[str, StringConstraints(pattern=r"^(/[^/]+)*$")]


# ---------------------------------------------------------------------------
# Primitives
# ---------------------------------------------------------------------------


class SourceUnit(StrEnum):
    """Scale/denomination as printed, currency-agnostic (v0.4, G2).

    The ISO code lives on `Money.currency`; this is only the scale. Captured verbatim:
    `AED 5.97 million` is `currency="AED"`, `source_unit="million"`. Never infer; never
    convert across currencies.
    """

    WHOLE = "whole"  # base units (rupees, dirhams, shillings, shares) — no scale suffix
    LAKH = "lakh"  # 10^5 (Indian numbering; in practice INR only)
    MILLION = "million"  # 10^6
    CRORE = "crore"  # 10^7 (Indian numbering; in practice INR only)
    BILLION = "billion"  # 10^9 (v0.8, H19). HDFC Life 2017 p574 prints PVNBP as "INR 162 billion";
    # without this member the printed scale is destroyed and `source_unit` has to lie ("unknown").
    UNKNOWN = "unknown"


class Qualifier(StrEnum):
    """How to read a number. `UP` means 'up to' — a ceiling, not a point value."""

    EXACT = "exact"
    UPPER_BOUND = "upper_bound"
    LOWER_BOUND = "lower_bound"
    APPROXIMATE = "approximate"


class Span(BaseModel):
    """Verbatim provenance for one leaf. A span with no `quote` is worthless."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    page: int | None = Field(default=None, ge=1)
    char_start: int | None = Field(default=None, ge=0)
    char_end: int | None = Field(default=None, ge=0)
    bbox: tuple[float, float, float, float] | None = Field(
        default=None, description="x0,y0,x1,y1 in PDF points. Populated once D12 lands."
    )
    quote: str | None = Field(default=None, max_length=400)
    section: str | None = Field(
        default=None, description="e.g. 'IV. Particulars of the Offer / Objects of the Offer'."
    )


class Money(BaseModel):
    """A monetary amount.

    `value_crore` is the canonical INR figure downstream code may read. It is `None`
    when `currency != "INR"` — never invent an exchange rate (v0.4, G2).
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    currency: str = Field(
        default="INR",
        pattern=r"^[A-Z]{3}$",
        description="ISO 4217 code, verbatim. Default INR. Foreign amounts (AED, MUR, "
        "USD, ...) are preserved here, never folded into `unknown` (v0.4, G2).",
    )
    value_crore: Decimal | None = Field(
        default=None,
        max_digits=26,
        decimal_places=4,
        description="Canonical INR crore. None when currency != INR. 0 is a real value; "
        "None means 'not a convertible INR amount' (v0.4, G2).",
    )
    qualifier: Qualifier = Qualifier.EXACT
    source_unit: SourceUnit = SourceUnit.UNKNOWN
    source_value: Decimal | None = Field(
        default=None, description="As printed, sign applied. Never overwrite."
    )
    source_repr: str | None = Field(
        default=None,
        max_length=40,
        description="Literal text, e.g. '(1,637.69)' or 'AED 5.97 million'. Catches sign "
        "loss and foreign currency.",
    )
    as_of: date | None = Field(default=None, description="Period the figure refers to.")

    @model_validator(mode="after")
    def _no_cross_currency_conversion(self) -> Money:
        if self.currency != "INR" and self.value_crore is not None:
            raise ValueError(
                "value_crore is INR-canonical; leave it None when currency != 'INR' "
                "(converting would invent an exchange rate)."
            )
        return self


class ResultStatus(StrEnum):
    PASS = "pass"
    FAIL = "fail"
    UNVERIFIABLE = "unverifiable"  # a required input was `[●]` or absent


class BlankToken(StrEnum):
    """Observed blank-token inventory (N1) — the literal forms a filing uses to render
    'no value / not yet determined'.

    This is a *rendering* taxonomy, orthogonal to the semantic channels: `[●]` / `[•]`
    are `Placeholder`s, while `-`, `Nil`, `0.00` and `Not applicable` are gap markers
    (`GapReason`). Record the token so provenance stays faithful to what was actually
    on the page instead of normalising all blanks to one glyph.
    """

    BULLET = "bullet"  # [●]
    SMALL_BULLET = "small_bullet"  # [•]
    DASH = "dash"  # -
    NIL = "nil"  # Nil
    NOT_APPLICABLE = "not_applicable"  # Not applicable / N.A.
    ZERO = "zero"  # 0.00


# ---------------------------------------------------------------------------
# Parallel channels
# ---------------------------------------------------------------------------


class GapReason(StrEnum):
    NOT_DISCLOSED = "not_disclosed"
    NOT_APPLICABLE = "not_applicable"
    NOT_APPLICABLE_TO_OFFER = "not_applicable_to_offer"  # pure-OFS doc: no proceeds exist (C5)
    NOT_FOUND_IN_SOURCE = "not_found_in_source"
    NIL_IN_CATEGORY = "nil_in_category"  # a `-`, `Nil` or `0.00` in the issuer's own table (N1)
    ILLEGIBLE = "illegible"


class DisclosureGap(BaseModel):
    """A schema field the document does not supply. A positive assertion, not silence."""

    model_config = ConfigDict(extra="forbid")

    pointer: JsonPointer
    reason: GapReason = GapReason.NOT_DISCLOSED
    searched_section: str = ""
    note: str = Field(default="", max_length=400)


class Placeholder(BaseModel):
    """A field the document renders as `[●]` — exists, value pending pricing.

    Distinct from a gap: this will be filled in later, and the final Prospectus is the
    answer key. Pairing RHP -> Prospectus for the same issuer yields document-level
    supervision for exactly these fields.
    """

    model_config = ConfigDict(extra="forbid")

    pointer: JsonPointer
    page: int | None = Field(default=None, ge=1)
    quote: str | None = Field(default=None, max_length=200)
    token: BlankToken = Field(
        default=BlankToken.BULLET, description="The literal glyph, e.g. [●] vs [•] (N1)."
    )
    fills_in: str = Field(default="prospectus", description="Which later document resolves it.")


class CaveatKind(StrEnum):
    NON_COMPARABLE_PERIODS = "non_comparable_periods"
    SPONSORED_INDUSTRY_DATA = "sponsored_industry_data"
    NOT_APPRAISED = "not_appraised"
    ESTIMATE = "estimate"
    RESTATED = "restated"
    NEGATIVE_EXPECTATION = "negative_expectation"
    OTHER = "other"


class Caveat(BaseModel):
    """A pointer-scoped warning: the value is right but means less than it looks.

    Some disclosures attach to a *group* of fields, not to any single one — e.g. a
    deconsolidation that makes one fiscal year not comparable with the others. Neither
    `evidence` (a citation) nor `disclosure_gaps` (something missing) can hold that.
    """

    model_config = ConfigDict(extra="forbid")

    applies_to: JsonPointer
    kind: CaveatKind = CaveatKind.OTHER
    text: str = Field(default="", max_length=800)
    quote: str | None = Field(default=None, max_length=400)


# ---------------------------------------------------------------------------
# Document identity
# ---------------------------------------------------------------------------


class DocType(StrEnum):
    """Versioned identity: one IPO emits all of these in sequence (roadmap R5)."""

    DRHP = "drhp"
    REVISED_DRHP = "revised_drhp"
    ADDENDUM = "addendum"
    RHP = "rhp"
    PROSPECTUS = "prospectus"
    ABRIDGED_PROSPECTUS = "abridged_prospectus"


class DocumentMeta(BaseModel):
    model_config = ConfigDict(extra="forbid")

    doc_id: str = Field(default="", description="<cin-or-slug>_<filing-date>_<doc-type>_<version>")
    filename: str = ""
    doc_type: DocType = DocType.RHP
    version: str = "v1"
    filing_date: date | None = Field(
        default=None, description="From the DOCUMENT. Never the listing page."
    )
    page_count: int = Field(default=0, ge=0)
    source_url: str = ""
    sha256: str = Field(default="", description="Of the source PDF, never of parsed text.")
    retrieved_at: date | None = None
    parser_version: str = ""


class Issuer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    legal_name: str = ""
    cin: str = Field(default="", description="21 chars; encodes state and incorporation year.")
    pan_redacted: str = ""
    incorporation_date: date | None = None
    registered_state: str = Field(default="", description="State only. No street address.")
    company_secretary: str = Field(default="", description="Contact person on the cover.")
    sector: str = ""
    industry: str = ""
    business_description: str = Field(default="", max_length=2000)
    employee_count: int | None = Field(default=None, ge=0)
    is_listed_elsewhere: bool = False


# ---------------------------------------------------------------------------
# The offer
# ---------------------------------------------------------------------------


class OfferType(StrEnum):
    BOOK_BUILT_100 = "book_built_100"
    BOOK_BUILT_75 = "book_built_75"
    FIXED_PRICE = "fixed_price"
    COMPOSITE = "composite"


class PlacementAllottee(BaseModel):
    """One named allottee in a Pre-IPO Placement (v0.6, H9).

    TVS Supply Chain 2023 p85: "proposed allotment of 2,777,778 Series E CPPS aggregating to
    Rs.500 million to Allanzers Fin Net Private Limited, 2,222,223 Series E CPPS aggregating to
    Rs.400 million to Satta Securities Private Limited and 555,556 Series E CPPS aggregating to
    Rs.100 million to Western India Logistics Company Private Limited."
    """

    model_config = ConfigDict(extra="forbid")

    name: str = Field(default="", max_length=300)
    instrument_class: str = Field(
        default="", max_length=120, description="e.g. 'Series E CPPS', 'equity shares'."
    )
    securities_count: int | None = Field(default=None, ge=0)
    amount_crore: Money = Field(default_factory=Money)


class OfferExpenseBearer(StrEnum):
    """Who bears the Offer expenses (gate 4, offer-expenses adjudication).

    Eight documents, 2009-2025: HDFC Life 2017 p147 / IRCON 2018 p114 (Selling
    Shareholders); HDB Financial 2024 p140, Hathway 2009 p71, TVS 2023 p191, Aster 2017
    p118 (shared); Metropolis 2018 p111, Canara HSBC 2025 p121 (Selling Shareholders with a
    listing-fee carve-out); IRCON p114 names the BRLMs as bearer of two carve-out heads.
    """

    COMPANY = "company"
    SELLING_SHAREHOLDERS = "selling_shareholders"
    SHARED = "shared"
    BRLMS = "brlms"
    OTHER = "other"


class OfferExpenseCarveOut(BaseModel):
    """A head that departs from the default bearer.

    Metropolis 2018 p111 / TVS 2023 p191 / Canara HSBC 2025 p121: listing fees -> Company.
    Hathway 2009 p71: "all other Issue expenses" -> Company. IRCON 2018 p114: SEBI/NSE/
    depository/stock-exchange fees payable by the BRLMs on a reimbursable basis from the
    Company, and printing/stationery borne by the BRLMs.
    """

    model_config = ConfigDict(extra="forbid")

    head: str = Field(default="", max_length=200, description="The expense head, e.g. 'listing fees'.")
    borne_by: OfferExpenseBearer = Field(
        default=OfferExpenseBearer.OTHER, description="Who bears this head."
    )


class OfferExpenseAllocation(BaseModel):
    """Who bears the Offer expenses, on what basis, with what carve-outs (v0.10, H27).

    The gate-1 rejection said this was qualitative prose a Caveat carries. It is not: it is an
    allocation rule with an enumerable bearer and a shared basis, and in a pure-OFS offer the
    expenses belong to the Selling Shareholder side while `UseOfProceeds.offer_expenses_crore`
    is keyed to the Company's proceeds — so the fact is otherwise lost, not caveat-carried.
    """

    model_config = ConfigDict(extra="forbid")

    bearer: OfferExpenseBearer = Field(
        default=OfferExpenseBearer.OTHER,
        description="Default bearer of the Offer expenses.",
    )
    basis: str = Field(
        default="",
        max_length=500,
        description="Allocation basis in the filing's words, e.g. 'pro rata to the Offered "
        "Shares' / 'pro rata to the shares issued in the Fresh Issue and sold in the Offer for "
        "Sale'. Free text: the denominator wording varies, the concept does not.",
    )
    carve_outs: list[OfferExpenseCarveOut] = Field(
        default_factory=list, description="Heads that depart from the default bearer."
    )
    reimbursement: str = Field(
        default="",
        max_length=500,
        description="Payment/reimbursement mechanics, e.g. 'paid by the Company in the first "
        "instance and reimbursed by the Selling Shareholders' (HDFC Life p147, IRCON p114, "
        "Canara HSBC p121).",
    )


class Offer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    offer_type: OfferType = Field(
        default=OfferType.BOOK_BUILT_100, description="From the cover page."
    )
    total_issue_crore: Money = Field(default_factory=Money)
    fresh_issue_crore: Money = Field(default_factory=Money)
    offer_for_sale_crore: Money = Field(default_factory=Money)
    total_issue_shares: int | None = Field(
        default=None,
        ge=0,
        description="Stated total offer share count. `[●]` on some RHPs; stated as a "
        "count with a `₹[●]` amount on others (C3).",
    )
    fresh_issue_shares: int | None = Field(
        default=None,
        ge=0,
        description="Stated fresh-issue share count, e.g. 10,453,575 (D2). `[●]` on D1. "
        "None when the offer has no fresh issue (pure OFS, D3).",
    )
    offer_for_sale_shares: int | None = Field(
        default=None,
        ge=0,
        description="Stated offer-for-sale share count, e.g. 5,638,620 (D2), 7,786,120 (D3).",
    )
    total_issue_shares_qualifier: Qualifier = Field(
        default=Qualifier.EXACT,
        description="How to read `total_issue_shares` (v0.8, H21). Nuziveedu 2015 p138: 'an Offer "
        "for Sale of up to 11,869,466 Equity Shares' — a ceiling, not a point value.",
    )
    fresh_issue_shares_qualifier: Qualifier = Field(default=Qualifier.EXACT)
    offer_for_sale_shares_qualifier: Qualifier = Field(default=Qualifier.EXACT)
    price_band_low_rupees: Decimal | None = None
    price_band_high_rupees: Decimal | None = None
    face_value_rupees: Decimal | None = None
    lot_size_shares: int | None = Field(default=None, ge=1)
    pre_ipo_placement_crore: Money | None = Field(
        default=None,
        description="Ceiling on a contingent Pre-IPO Placement (H4). SAEL 2025 p2: 'may consider "
        "a Pre-IPO Placement of Specified Securities aggregating up to Rs.7,500.00 million'. "
        "None when the filing does not mention one.",
    )
    pre_ipo_placement_max_pct_of_fresh_issue: Decimal | None = Field(
        default=None, ge=0, le=100, description="Stated percentage cap, e.g. 20% (H4)."
    )
    pre_ipo_placement_reduces_fresh_issue: bool = Field(
        default=False,
        description="True when the placement, if completed, reduces the Fresh Issue by the amount "
        "raised (H4). A contingent adjustment a caveat cannot express as data.",
    )
    pre_ipo_placement_allottees: list[PlacementAllottee] = Field(
        default_factory=list,
        description="Per-allottee detail of the placement when the filing names the buyers (H9). "
        "TVS Supply Chain 2023 p85: three named CPPS allottees with counts and amounts. Empty when "
        "the filing states only a ceiling — a single ceiling field was not enough (H4).",
    )
    # --- Green Shoe Option (H7) ---
    # Sahara Prime City 2009 p59/p91. The mirror image of `pre_ipo_placement_*`: that one REDUCES
    # the fresh issue, this one ADDS shares to the offer and its proceeds to gross proceeds.
    green_shoe_option: bool = Field(
        default=False, description="Does the Issue carry a Green Shoe Option (over-allotment)? (H7)"
    )
    green_shoe_max_pct_of_issue_size: Decimal | None = Field(
        default=None,
        ge=0,
        le=100,
        description="Stated cap on the loaned/over-allotted shares as a % of issue size (H7). "
        "Sahara p59: 'the Loaned Shares shall not exceed 15% of the Issue size'.",
    )
    green_shoe_stabilising_agent: str = Field(
        default="", max_length=300, description="Named stabilising agent (H7). Sahara: JM Financial."
    )
    green_shoe_share_lender: str = Field(
        default="",
        max_length=300,
        description="Party lending the shares for stabilisation ('Green Shoe Lender') (H7).",
    )
    green_shoe_window_days: int | None = Field(
        default=None, ge=0, description="Stated stabilisation window in days (H7). Sahara: 30."
    )
    allocations: list[OfferAllocation] = Field(
        default_factory=list,
        description="Category-wise allocation of the Net Offer (H17): QIB / NII / retail / employee "
        "/ anchor. A list, not fixed fields — SME and pre-2010 offers split differently.",
    )
    employee_reservation_shares: int | None = Field(
        default=None,
        ge=0,
        description="Employee Reservation Portion, when the Offer has one (H17). IRCON 2018 p103: "
        "'Upto 500,000 Equity Shares may be reserved for allocation and Allotment to Eligible "
        "Employees'. None when there is no reservation — distinct from 0.",
    )
    green_shoe_adds_to_gross_proceeds: bool = Field(
        default=False,
        description="True when the filing states over-allotment proceeds form part of gross "
        "proceeds (H7). Sahara p91: 'will form a part of the gross proceeds of the Issue'.",
    )
    post_issue_paid_up_crore: Money = Field(default_factory=Money)
    post_issue_market_cap_crore: Money = Field(default_factory=Money)
    promoter_post_issue_pct: Decimal | None = Field(default=None, ge=0, le=100)
    listing_venues: list[str] = Field(default_factory=list)
    expense_allocation: OfferExpenseAllocation | None = Field(
        default=None,
        description="Who bears the Offer expenses and on what basis (H27). Present in OFS-bearing "
        "offers; None when the filing states no allocation rule. The per-head AMOUNT split is "
        "Prospectus-stage and is not encoded — this records the rule, not the rupees.",
    )


class SellingShareholder(BaseModel):
    """v1 per W3. The weighted average cost of acquisition reveals the seller's gain."""

    model_config = ConfigDict(extra="forbid")

    name: str = ""
    shareholder_type: str = Field(
        default="",
        description="investor | promoter | promoter_group | bank | other (N4)",
    )
    shares_offered: int | None = Field(default=None, description="Usually a placeholder on an RHP.")
    amount_crore: Money = Field(default_factory=Money)
    waca_per_share_rupees: Decimal | None = Field(
        default=None, description="Weighted average cost of acquisition per share."
    )


# ---------------------------------------------------------------------------
# Use of proceeds — the block v0 got wrong
# ---------------------------------------------------------------------------


class ProceedsCategory(StrEnum):
    CAPEX = "capex"
    DEBT_REPAYMENT = "debt_repayment"
    WORKING_CAPITAL = "working_capital"
    ACQUISITIONS = "acquisitions"
    BRAND_BUILDING = "brand_building"
    GENERAL_CORPORATE = "general_corporate"
    OTHER = "other"


class FundingSource(BaseModel):
    """Non-proceeds funding for an object, e.g. a project loan.

    v0.5 (H1): a lender's **sanction** and the amount actually **drawn for this object** are two
    distinct printed numbers. Abhishek Mills p51: "the rupee term loan component of the Project
    Cost of Rs. 14,990 lacs, we have received final sanction letters from nine banks totaling to
    Rs. 21,200 lacs". A single `amount_crore` silently conflates them.
    """

    model_config = ConfigDict(extra="forbid")

    source: str = Field(default="", max_length=300)
    amount_crore: Money = Field(
        default_factory=Money,
        description="Amount of this source applied to the object — i.e. drawn/availed, not the "
        "sanction ceiling (H1).",
    )
    sanctioned_crore: Money = Field(
        default_factory=Money,
        description="Amount the lender sanctioned/committed, which may exceed what is drawn "
        "(H1). Empty when the filing states only one figure.",
    )
    lender: str = Field(
        default="",
        max_length=300,
        description="Named lender(s) when stated; `source` stays the free-text description (H1).",
    )


class DeploymentYear(BaseModel):
    """v2 per W5 — promote only if >=70% of capex objects in the pilot carry one."""

    model_config = ConfigDict(extra="forbid")

    period: str = Field(default="", description="e.g. 'FY2026'.")
    amount_crore: Money = Field(default_factory=Money)


class CostHead(BaseModel):
    """One capex head within an object's project cost (v0.5, H2).

    Abhishek Mills p42 prints the expansion cost by head — building Rs.2,525 lacs, plant &
    machinery Rs.13,466 lacs (imported 12,289 + indigenous 911 + clearing/forwarding + erection),
    sampling unit and office Rs.250 lacs. v0.4's single `total_project_cost` collapses those into
    one number and destroys the component figures.
    """

    model_config = ConfigDict(extra="forbid")

    head: str = Field(default="", max_length=300, description="Verbatim cost head as printed.")
    amount_crore: Money = Field(default_factory=Money)
    note: str = Field(
        default="",
        max_length=400,
        description="E.g. 'imported 12,289 / indigenous 911', or a source citation.",
    )


class DebtRepaymentLoan(BaseModel):
    """One loan/facility being repaid (partly) out of Net Proceeds (v0.11, H29).

    Three documents: Aster 2017 p114 (Federal Bank, secured term loan of Rs.3,750m, sanction
    letter March 22 2017, agreement March 29 2017); BPTP 2009 p99 (LIC + PNB, aggregate
    outstanding Rs.7,716.11m of which Rs.3,250m from proceeds); GMR 2014 p109 (outstanding
    Rs.21,303.85m as on March 18 2014, Rs.4,500m from proceeds). v0.10 had no home for a loan
    being repaid — `FundingSource` is for non-proceeds funding, `CostHead` for project-cost heads.
    """

    model_config = ConfigDict(extra="forbid")

    lender: str = Field(default="", max_length=300, description="Named lender(s).")
    facility_type: str = Field(
        default="", max_length=200, description="e.g. 'secured term loan facility'."
    )
    sanctioned_crore: Money = Field(
        default_factory=Money, description="Amount sanctioned/availed (distinct from repaid - H1)."
    )
    outstanding_crore: Money = Field(
        default_factory=Money, description="Outstanding principal of this loan, when printed."
    )
    amount_to_repay_crore: Money = Field(
        default_factory=Money, description="Portion of this loan repaid from Net Proceeds."
    )
    sanction_date: date | None = None
    agreement_date: date | None = None
    note: str = Field(default="", max_length=400)


class UseOfProceedsItem(BaseModel):
    """One object of the offer.

    v0 had a single `amount_crore` here, which conflated the project cost with the
    proceeds allocated to it — in the reference document one project cost ₹26,972.50m
    but only ₹8,000.00m came from proceeds, the rest from a project loan. A one-field
    model under-reports capex by 3.4x while looking entirely confident.
    """

    model_config = ConfigDict(extra="forbid")

    purpose: str = Field(default="", max_length=600)
    category: ProceedsCategory = ProceedsCategory.OTHER
    total_project_cost: Money | None = Field(
        default=None,
        description="Full cost of the object, if it is a project. None when not a project (C5).",
    )
    already_deployed: Money | None = Field(
        default=None,
        description="Amount already spent; only meaningful with as_of. None when absent (C5).",
    )
    already_deployed_breakdown: list[CostHead] = Field(
        default_factory=list,
        description="Per-component breakdown of `already_deployed` (H8). Sahara p91: "
        "Rs.13,937.74 lacs land/development rights + Rs.69,838.57 lacs construction. One Money "
        "cannot hold two printed figures.",
    )
    already_deployed_funding: list[FundingSource] = Field(
        default_factory=list,
        description="How the already-deployed spend was funded (H8). Sahara p91: 'funded from the "
        "internal accruals of the Company'.",
    )
    amount_from_proceeds: Money | None = Field(
        default=None, description="None when the object carries no rupee amount (C5)."
    )
    outstanding_principal_crore: Money | None = Field(
        default=None,
        description="Aggregate outstanding principal of the debt being repaid, separate from "
        "`amount_from_proceeds` (H29). BPTP p99: repay Rs.3,250m of Rs.7,716.11m outstanding; "
        "GMR p109: Rs.4,500m of Rs.21,303.85m outstanding as on March 18 2014.",
    )
    outstanding_as_of: date | None = Field(
        default=None, description="Date the outstanding principal is stated as of (H29)."
    )
    debt_repayment_loans: list[DebtRepaymentLoan] = Field(
        default_factory=list,
        description="Per-loan detail of the debt being repaid (H29). Empty when the filing states "
        "only an aggregate.",
    )
    stated_max_pct_of_proceeds: Decimal | None = Field(
        default=None,
        ge=0,
        le=100,
        description="The issuer's OWN stated ceiling for this object as a % of proceeds (H10). "
        "Coffee Day 2015 p123: 'shall not exceed 25% of the Gross Proceeds'; Pine Labs 2025 p25: "
        "25% individually. Distinct from the regulatory cap baked into CHECK_SPEC, which is a "
        "constant and is wrong where an issuer states a different one (Pine Labs: 35% combined).",
    )
    cost_heads: list[CostHead] = Field(
        default_factory=list,
        description="Per-head breakdown of `total_project_cost` where the filing prints one "
        "(H2). Empty when the document states a single total.",
    )
    amount_from_other_sources: list[FundingSource] = Field(default_factory=list)
    deployment_schedule: list[DeploymentYear] = Field(default_factory=list)
    timeline_notes: str = Field(default="", max_length=600)


class UseOfProceeds(BaseModel):
    model_config = ConfigDict(extra="forbid")

    proceeds_received: bool = Field(
        default=True,
        description="False for a pure-OFS document: the company receives no proceeds, so "
        "the money fields below are None and `items` is empty (C5).",
    )
    gross_proceeds_crore: Money | None = Field(default=None)
    offer_expenses_crore: Money | None = Field(default=None)
    net_proceeds_crore: Money | None = Field(
        default=None, description="`[●]` on every RHP. Usually resolvable only from the Prospectus."
    )
    items: list[UseOfProceedsItem] = Field(default_factory=list)
    objects_summary: str = Field(
        default="",
        max_length=2000,
        description="Narrative from the Summary chapter; must agree with `items` (R4).",
    )
    stated_combined_cap_pct: Decimal | None = Field(
        default=None,
        ge=0,
        le=100,
        description="Cap stated over a GROUP of objects, as a % (H10). Pine Labs p25: general "
        "corporate purposes and unidentified inorganic acquisitions 'shall together not exceed "
        "35% of the Gross Proceeds'.",
    )
    stated_cap_basis: str = Field(
        default="",
        max_length=40,
        description="Denominator the stated caps are measured against (H10): 'gross_proceeds' | "
        "'net_proceeds'. Coffee Day and Pine Labs both state Gross Proceeds.",
    )


# ---------------------------------------------------------------------------
# Ownership and people
# ---------------------------------------------------------------------------


class ShareholdingLine(BaseModel):
    model_config = ConfigDict(extra="forbid")

    holder_category: str = Field(
        default="",
        description="promoter | promoter_group | public | non_promoter_non_public | employee | other",
    )
    shares: int | None = Field(
        default=None,
        ge=0,
        description="Pre-issue shareholding count for this holder. Pre-issue counts are "
        "disclosed; do not use this field for fresh-issue shares — those belong to `Offer`, "
        "and some documents state them as counts with a `₹[●]` amount (C3).",
    )
    pre_issue_pct: Decimal | None = Field(default=None, ge=0, le=100)
    post_issue_pct: Decimal | None = Field(default=None, ge=0, le=100)
    shares_dematerialised: int | None = Field(default=None, ge=0)


class PreferenceShareClass(BaseModel):
    """One class of preference shares outstanding before the Issue (v0.7, H12).

    Brainbees 2024 p133: "35,183,570 Preference Shares shall be converted into 35,183,570 Equity
    Shares prior to filing of the Red Herring Prospectus with the RoC". GMR Energy 2014 p87: "Up to
    981,610,756 Equity Shares". Emaar 2010 p92: 629,550,000 redeemable cumulative preference shares
    issued on conversion of 62,955 fully convertible debentures. TVS 2023 p165: Series D CCPS
    3,153,220 converting into a maximum of 7,097,626 equity shares.

    v0.6.0 could represent none of this: `CapitalStructure` had authorised/paid-up Money and a
    shareholding list, and pre-issue capital classes had nowhere to live.
    """

    model_config = ConfigDict(extra="forbid")

    class_name: str = Field(
        default="", max_length=200, description="Verbatim class, e.g. 'Series D CCPS'."
    )
    shares_outstanding: int | None = Field(default=None, ge=0)
    converts_into_equity_shares: int | None = Field(
        default=None,
        ge=0,
        description="Maximum equity shares on conversion, when stated (TVS: 7,097,626; GMR: up to "
        "981,610,756). Distinct from `shares_outstanding` — the ratio is not always 1:1.",
    )
    conversion_trigger: str = Field(
        default="",
        max_length=300,
        description="When conversion happens, verbatim (e.g. 'prior to filing of the RHP with "
        "the RoC').",
    )
    is_compulsorily_convertible: bool = False
    redemption_terms: str = Field(
        default="", max_length=300, description="Redemption terms for non-convertible classes (H12)."
    )
    amount_crore: Money = Field(default_factory=Money)


class LockIn(BaseModel):
    """One lock-in term on pre- or post-Issue capital (v0.7, H13).

    Sahara 2009 p80; BPTP 2009 p88 ("the entire pre-Issue equity share capital ... shall be locked
    in for a period of one year"); HDB Financial 2024 p126 ("20% of the fully diluted post-Offer
    Equity Share capital ... locked in for a period of 18 months"); IRCON 2018 p107 (18,810,315
    shares, 20% of post-Offer capital, three years).

    Lock-in is regulatory but its *terms* vary by holder category and era, and reconciliation needs
    them as data — not prose.
    """

    model_config = ConfigDict(extra="forbid")

    holder_category: str = Field(
        default="",
        max_length=120,
        description="promoter | promoter_group | anchor_investor | pre_issue_all | other.",
    )
    shares: int | None = Field(default=None, ge=0, description="Absolute count when printed (H13).")
    pct_of_post_offer_capital: Decimal | None = Field(default=None, ge=0, le=100)
    period_months: int | None = Field(default=None, ge=0)
    period_days: int | None = Field(
        default=None,
        ge=0,
        description="Period in days, when the filing prints days rather than months (v0.9, H26). "
        "Anchor-investor lock-ins are routinely 30 or 90 days: Aster DM 2017 p102, Sahara 2009 p84, "
        "Tata Capital 2025 p133 (50% at 90 days, remainder at 30).",
    )
    basis: str = Field(
        default="",
        max_length=120,
        description="What the percentage is measured against, verbatim (e.g. 'fully diluted "
        "post-Offer Equity Share capital').",
    )
    note: str = Field(default="", max_length=300)


class AuthorisedCapitalChange(BaseModel):
    """A dated change to authorised share capital (v0.7, H14).

    BPTP 2009 p82: authorised capital "re-classified pursuant to a resolution ... dated July 30,
    2007, as Rs. 3,250 million comprising 325,000,000 Equity Shares and Rs. 250 million ..." — a
    dated resolution, two amounts, and two security classes.
    """

    model_config = ConfigDict(extra="forbid")

    resolution_date: date | None = None
    amount_crore: Money = Field(default_factory=Money, description="Total authorised after change.")
    equity_shares: int | None = Field(default=None, ge=0)
    preference_amount_crore: Money = Field(default_factory=Money)
    note: str = Field(default="", max_length=400)


class EsopPool(BaseModel):
    """ESOP/option pool counts (v0.7, H15).

    Tata Capital 2025 p83: "an aggregate of 73,106,031 options have been granted (including an
    aggregate of 14,010,817 lapsed, expired and forfeited options), 4,721,548 options have been
    vested and not exercised and an aggregate of 44,266,193 optio[ns exercised]".
    """

    model_config = ConfigDict(extra="forbid")

    options_granted: int | None = Field(default=None, ge=0)
    options_lapsed_forfeited: int | None = Field(default=None, ge=0)
    options_vested_not_exercised: int | None = Field(default=None, ge=0)
    options_exercised: int | None = Field(default=None, ge=0)


class Pledge(BaseModel):
    """A share pledge with its pledgee (v0.7, H16).

    TVS 2023 p125: "43,213,408 Equity Shares held by T.S. Rajam Rubbers Private Limited and
    19,489,555 Equity Shares held by TVS Mobility Private Limited are pledged in favour of Vistra
    ITCL (India) Limited". v0.6.0 had only `Promoter.shares_pledged_pct` — no absolute count, no
    pledgee, no instrument, no release condition.
    """

    model_config = ConfigDict(extra="forbid")

    shares: int | None = Field(default=None, ge=0)
    pledgee: str = Field(default="", max_length=300)
    instrument: str = Field(default="", max_length=300)
    release_condition: str = Field(default="", max_length=300)


class OfferAllocation(BaseModel):
    """One allocation category of the Net Offer (v0.7, H17).

    IRCON 2018 p112: "50% of the Net Offer shall be allocated to QIBs on a proportionate basis",
    with 5% of the QIB portion to mutual funds, not less than 15% to non-institutional bidders and
    not less than 35% to retail. A list rather than fixed fields, because SME and pre-2010 offers
    split differently and one document is not enough to generalise a fixed shape (the H4/H9 lesson).
    """

    model_config = ConfigDict(extra="forbid")

    category: str = Field(
        default="", max_length=120, description="qib | nii | retail | employee | anchor_investor."
    )
    pct_of_net_offer: Decimal | None = Field(default=None, ge=0, le=100)
    shares: int | None = Field(default=None, ge=0)
    note: str = Field(
        default="", max_length=300, description="Sub-caps, e.g. '5% of the QIB portion to MFs'."
    )


class ConvertibleDebentureClass(BaseModel):
    """A class of compulsorily/fully convertible debentures outstanding pre-Issue (v0.9, H24).

    Three documents verified: Coffee Day 2015 p100 ("27,160,000 and 35,998,232 compulsorily
    convertible debentures of Rs.100 each ("CCD") to KKR Mauritius PE Investments II Limited and
    Arduino Holdings Limited"); SAEL 2025 p1 ("Capital Structure - Terms of conversion of
    Preference Shares and Compulsorily Convertible Debentures"); Emaar 2010 p21 ("loans (excluding
    compulsorily convertible debentures)").

    A separate model from `PreferenceShareClass`: a CCD is a DEBENTURE that converts, not a share.
    Folding them together would conflate two instruments with different face values, holders and
    conversion mechanics — the W2 error class.
    """

    model_config = ConfigDict(extra="forbid")

    description: str = Field(default="", max_length=300, description="Verbatim class/description.")
    units: int | None = Field(default=None, ge=0, description="Number of debentures.")
    face_value_rupees: Decimal | None = Field(default=None, description="Face value per debenture.")
    converts_into_equity_shares: int | None = Field(default=None, ge=0)
    holder: str = Field(default="", max_length=300, description="Holder, when named.")


class ShareCapitalEventType(StrEnum):
    """Kinds of event in the ISSUED/paid-up equity share capital history (v0.11, H28)."""

    ALLOTMENT = "allotment"
    BUY_BACK = "buy_back"
    BONUS_ISSUE = "bonus_issue"
    SUB_DIVISION = "sub_division"
    CONSOLIDATION = "consolidation"
    OTHER = "other"


class ShareCapitalEvent(BaseModel):
    """A dated event in the ISSUED/paid-up equity share capital history (v0.11, H28).

    Four documents: HDB Financial 2024 p35 (allotment-history table: date, shares, face value,
    issue price, nature, consideration, allottees, cumulative count and paid-up); HDFC Life 2017
    p111 (dated preferential allotments to named allottees); IRCON 2018 p105 (sub-division, a
    1:1 and 1:4 bonus, a buy-back of 4,928,426 shares at Rs.386.72); Metropolis 2018 p94
    (allotments, a 1:25 bonus, sub-division from Rs.10 to Rs.2). `AuthorisedCapitalChange` covers
    the AUTHORISED capital; this covers the ISSUED capital, which is what the documents print.
    """

    model_config = ConfigDict(extra="forbid")

    event_type: ShareCapitalEventType = ShareCapitalEventType.OTHER
    event_date: date | None = None
    shares: int | None = Field(default=None, ge=0, description="Shares involved in this event.")
    face_value_rupees: Decimal | None = Field(default=None, description="Face value per share.")
    issue_price_rupees: Decimal | None = Field(
        default=None, description="Allotment/buy-back price per share, when printed (IRCON: 386.72)."
    )
    allottees: str = Field(default="", max_length=400, description="Named allottee(s), free text.")
    nature: str = Field(
        default="",
        max_length=200,
        description="e.g. 'preferential allotment', 'ESOS exercise', 'consideration other than cash'.",
    )
    ratio: str = Field(
        default="", max_length=80, description="e.g. bonus '1:25' or sub-division '10 to 2' (H28)."
    )
    shares_after: int | None = Field(
        default=None, ge=0, description="Cumulative shares after the event."
    )
    paid_up_after_crore: Money = Field(
        default_factory=Money, description="Cumulative paid-up capital after the event."
    )
    note: str = Field(default="", max_length=400)


class SegmentRevenue(BaseModel):
    """Revenue for one segment/stream/geography (v0.9, H25).

    Three documents verified: Aster DM 2017 p456 (segment revenue); Brainbees 2024 p185
    ("Our International Segment represented 8.65% of our Revenue from Operations"); Metropolis 2018
    p145 ("revenue from operations by geographical segment for the financial years 2018, 2017 and
    2016"). `FinancialYear.revenue_crore` is one figure and cannot hold a split.
    """

    model_config = ConfigDict(extra="forbid")

    segment_name: str = Field(default="", max_length=300, description="Verbatim segment/stream name.")
    amount_crore: Money = Field(default_factory=Money)
    basis: str = Field(
        default="",
        max_length=80,
        description="What the split is by: business | geography | stream | product (H25).",
    )


class MaterialityPolicy(BaseModel):
    """A Board-approved materiality threshold, with its BASIS as data (v0.9, H23).

    Five documents verified, and they disagree on the denominator — which is exactly why the basis
    cannot live in a field name:

      * IRCON 2018 p693 — 1% of total revenue (Rs.330.10 million)
      * Metropolis 2018 p515 — 2% of consolidated profit after tax
      * SAEL 2025 p646 — 5% of the average absolute profit/loss after tax (Rs.103.19 million)
      * Tata Capital 2025 p632 — 5% of average absolute PAT over the last three restated statements
        (Rs.1,654.6 million)
      * Tolins Tyres 2024 p413 — 5% of average absolute PAT

    v0.8.0 shipped `Financials.litigation_materiality_threshold_pct_of_revenue`, generalised from
    IRCON ALONE, with the basis baked into the name. Writing Metropolis's 2 or SAEL's 5 into a field
    called "..._of_revenue" would mislabel the denominator. The basis is data.
    """

    model_config = ConfigDict(extra="forbid")

    scope: str = Field(
        default="",
        max_length=80,
        description="What the policy governs: litigation | creditors | other (H23). Creditors are a "
        "separate policy — SAEL p659 uses 5% of total trade payables.",
    )
    basis: str = Field(
        default="",
        max_length=80,
        description="Denominator, verbatim in spirit: revenue | pat | average_absolute_pat | "
        "trade_payables | other (H23).",
    )
    pct: Decimal | None = Field(default=None, ge=0, le=100)
    amount_crore: Money = Field(
        default_factory=Money, description="The threshold as an amount, when the filing prints one."
    )
    lookback: str = Field(
        default="",
        max_length=120,
        description="Averaging window when stated, e.g. 'last three restated consolidated "
        "statements' (H23).",
    )
    note: str = Field(default="", max_length=300)


class CapitalStructure(BaseModel):
    model_config = ConfigDict(extra="forbid")

    authorised_crore: Money = Field(default_factory=Money)
    paid_up_pre_issue_crore: Money = Field(default_factory=Money)
    paid_up_post_issue_crore: Money = Field(default_factory=Money)
    shareholding: list[ShareholdingLine] = Field(default_factory=list)
    # --- v0.7: the pre-issue capital account (H12-H17) ---
    preference_shares: list[PreferenceShareClass] = Field(
        default_factory=list,
        description="Preference classes outstanding before the Issue and their conversion terms "
        "(H12). Empty when the filing has none — the common case.",
    )
    convertible_debentures: list[ConvertibleDebentureClass] = Field(
        default_factory=list,
        description="Convertible debenture classes outstanding pre-Issue (v0.9, H24). Separate from "
        "`preference_shares` because a CCD is a debenture that converts, not a share.",
    )
    lock_ins: list[LockIn] = Field(
        default_factory=list,
        description="Lock-in terms by holder category and period (H13).",
    )
    authorised_capital_history: list[AuthorisedCapitalChange] = Field(
        default_factory=list,
        description="Dated changes to authorised capital (H14). Empty when no history is given.",
    )
    share_premium_crore: Money = Field(
        default_factory=Money,
        description="Share premium account balance before the Issue (H14). GMR 2014 p87: "
        "20,397,913,861.50.",
    )
    shareholder_count: int | None = Field(
        default=None, ge=0, description="Total shareholders at a stated date (H14). Tata Capital "
        "2025 p133: 35,781."
    )
    shareholder_count_as_of: date | None = Field(
        default=None, description="The beneficiary-position date the count refers to (H14)."
    )
    esop: EsopPool | None = Field(
        default=None, description="Option-pool counts when disclosed (H15)."
    )
    issued_capital_history: list[ShareCapitalEvent] = Field(
        default_factory=list,
        description="Dated events in the ISSUED/paid-up equity share capital (H28): allotments, "
        "buy-backs, bonus issues, sub-divisions. Distinct from `authorised_capital_history`, which "
        "is for changes to the AUTHORISED capital.",
    )


class Promoter(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = ""
    entity_type: str = Field(
        default="individual",
        description="individual | company | trust | partnership | huf | other",
    )
    din: str = Field(default="", description="Only individuals have one.")
    pan_redacted: str = ""
    shareholding_pre_issue_pct: Decimal | None = Field(default=None, ge=0, le=100)
    shareholding_post_issue_pct: Decimal | None = Field(default=None, ge=0, le=100)
    shares_pledged_pct: Decimal | None = Field(default=None, ge=0, le=100)
    pledges: list[Pledge] = Field(
        default_factory=list,
        description="Individual pledges with counts and pledgee (H16). `shares_pledged_pct` above "
        "stays for filings that state only a total percentage.",
    )
    cost_of_acquisition_per_share_rupees: Decimal | None = Field(
        default=None,
        description="Average cost of acquisition, when the filing prints it for Promoters (H11). "
        "TVS Supply Chain 2023 p83 discloses it for 'our Promoters and the Selling Shareholders' "
        "side by side; `SellingShareholder.waca_per_share_rupees` existed but Promoters had none.",
    )
    has_personal_litigation: bool = False
    other_entities: list[str] = Field(default_factory=list)


class Person(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = ""
    din: str = ""
    designation: str = ""
    age: int | None = Field(default=None, ge=15, le=110)
    appointed_on: date | None = None
    remuneration_crore: Money = Field(default_factory=Money)
    is_promoter: bool = False
    other_directorships: list[str] = Field(default_factory=list)


class GroupEntity(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = ""
    cin: str = ""
    relationship: str = Field(
        default="", description="holding | subsidiary | associate | joint_venture | group_company"
    )
    holding_pct: Decimal | None = Field(default=None, ge=0, le=100)
    is_consolidated: bool = False


# ---------------------------------------------------------------------------
# Financials
# ---------------------------------------------------------------------------


class StatementKind(StrEnum):
    """Which primary statement a line belongs to (v0.4, G3).

    Most companies file one P&L per period. Insurers file two primaries — a Revenue
    Account (Policyholders' / Technical) and a Profit & Loss Account (Shareholders' /
    Non-Technical) — so `Financials.years` carries two entries per fiscal year,
    distinguished by this field.
    """

    PROFIT_AND_LOSS = (
        "profit_and_loss"  # ordinary P&L, or an insurer's Shareholders'/Non-Technical account
    )
    REVENUE_ACCOUNT = "revenue_account"  # insurer's Policyholders'/Technical account
    OTHER = "other"


class ConsolidationBasis(StrEnum):
    """Consolidation scope of a `Financials` block (v0.4, G4).

    Older Indian-GAAP filings print "unconsolidated" where later ones print
    "standalone" — same concept, recorded under `standalone`.
    """

    CONSOLIDATED = "consolidated"
    STANDALONE = "standalone"
    UNKNOWN = "unknown"


class FinancialYear(BaseModel):
    """Restated financials for one fiscal year. All values INR crore unless `currency` says otherwise."""

    model_config = ConfigDict(extra="forbid")

    fiscal_year: str = Field(default="", description="e.g. 'FY2025'.")
    statement_kind: StatementKind = StatementKind.PROFIT_AND_LOSS
    period_end: date | None = None
    revenue_crore: Money = Field(default_factory=Money)
    ebitda_crore: Money = Field(default_factory=Money)
    pat_crore: Money = Field(default_factory=Money)
    total_equity_crore: Money = Field(
        default_factory=Money, description="Distinct from net worth. Do not conflate."
    )
    net_worth_crore: Money = Field(default_factory=Money)
    total_borrowings_crore: Money = Field(default_factory=Money)
    secured_borrowings_crore: Money = Field(
        default_factory=Money,
        description="Borrowings secured by charge/mortgage. Disclosed separately from "
        "unsecured in the source (v0.4, G6).",
    )
    unsecured_borrowings_crore: Money = Field(
        default_factory=Money,
        description="Unsecured borrowings/debentures (v0.4, G6).",
    )
    cash_and_equivalents_crore: Money = Field(default_factory=Money)
    operating_cash_flow_crore: Money = Field(default_factory=Money)
    capital_work_in_progress_crore: Money = Field(
        default_factory=Money,
        description="Capital work-in-progress at period end (v0.8, H18). GMR Energy 2014 p65 prints "
        "`capital work-in-progress and intangible assets under development` as a combined balance.",
    )
    intangible_assets_under_development_crore: Money = Field(
        default_factory=Money,
        description="Intangible assets under development at period end (v0.8, H18). Kept separate "
        "from CWIP because some filings print them separately.",
    )
    capital_work_in_progress_and_intangibles_combined_crore: Money = Field(
        default_factory=Money,
        description="Combined balance, for filings that print ONE figure for both (v0.9, H18 fix). "
        "GMR Energy 2014 p65: 'Our combined capital work-in-progress and intangible assets under "
        "development'. Splitting a combined figure would have to invent an allocation.",
    )
    revenue_by_segment: list[SegmentRevenue] = Field(
        default_factory=list,
        description="Revenue split by segment/stream/geography, when the filing gives one "
        "(v0.9, H25). Empty when a single top-line is stated.",
    )
    depreciation_and_amortisation_crore: Money = Field(
        default_factory=Money,
        description="Depreciation/amortisation for the period (v0.8, H18). Hathway 2009 p372: "
        "'Rs. 392.61 million in Fiscal 2007, Rs. 588.80 million in Fiscal 2008 and Rs. 956.21 "
        "million in Fiscal 2009'.",
    )
    eps_basic_rupees: Decimal | None = None
    auditor: str = Field(
        default="",
        max_length=400,
        description="Auditors of THIS period, when they differ across the restated years (H5). "
        "HDFC Life 2017 p317: '...2016 and 2015 were done by Price Waterhouse Chartered "
        "Accountants LLP along with Haribhakti & Co. LLP ... and ... 2014 and 2013 were done by "
        "Haribhakti & Co. LLP ... and S. B. Billimoria & Co. LLP'. Empty = `Financials.auditor` "
        "applies to every year.",
    )
    eps_diluted_rupees: Decimal | None = None
    nav_per_share_rupees: Decimal | None = None
    roe_pct: Decimal | None = Field(default=None, ge=-200, le=200)
    is_audited: bool = True
    is_restated: bool = True


class Financials(BaseModel):
    """One financial block: a consolidation scope + accounting basis + its years.

    v0.3 had a single `financials` object, so a company that restates on both a
    consolidated and a standalone/unconsolidated basis had nowhere to put the second
    block (v0.4, G4). The root now carries `list[Financials]`.
    """

    model_config = ConfigDict(extra="forbid")

    consolidation_basis: ConsolidationBasis = ConsolidationBasis.UNKNOWN
    basis: str = Field(default="", description="ind_as | as (Indian GAAP) | other")
    years: list[FinancialYear] = Field(default_factory=list)
    auditor: str = ""
    auditor_qualifications: list[str] = Field(default_factory=list)
    auditor_other_matters: list[str] = Field(
        default_factory=list,
        description="'Other Matter' paragraphs, which are explicitly NOT qualifications (H6). "
        "HDFC Life 2017 p320: an unmodified report ('there are no qualifications in the "
        "Auditor's Report which require any adjustments') that nonetheless 'includes an other "
        "matter paragraph that the actuarial valuation of liabilities ... is the responsibility "
        "of the Company's Appointed Actuary'. Recording these under `auditor_qualifications` "
        "would label an unmodified opinion as qualified.",
    )
    auditor_reliance_on_other_auditors: bool = Field(
        default=False,
        description="True when the reporting auditor relied on other auditors' reports for "
        "periods/components (H6).",
    )
    contingent_liabilities_crore: Money = Field(default_factory=Money)
    materiality_policies: list[MaterialityPolicy] = Field(
        default_factory=list,
        description="Board-approved materiality thresholds, one per scope, each with its BASIS "
        "(v0.9, H23). REPLACES v0.8.0's `litigation_materiality_threshold_pct_of_revenue`, which "
        "named the denominator from a single document and was wrong for 4 of the 5 documents "
        "verified. These thresholds are what make `LitigationCase.is_material` decidable — a "
        "boolean without one is an opinion, not a computation.",
    )
    dues_to_creditors_crore: Money = Field(
        default_factory=Money,
        description="Total dues to creditors (trade payables) as at the stated date (v0.8, H22). "
        "Pine Labs 2025 p508: Rs.5,078.18 million.",
    )
    material_creditors_count: int | None = Field(
        default=None, ge=0, description="Number of material creditors (v0.8, H22)."
    )
    capital_commitments_crore: Money = Field(
        default_factory=Money,
        description="Capital commitments, disclosed separately from contingent "
        "liabilities (v0.4, G5).",
    )
    capital_commitments_note: str = Field(
        default="",
        max_length=1000,
        description="E.g. 'amount not separately disclosed as it cannot be ascertained' "
        "(v0.4, G5).",
    )


# ---------------------------------------------------------------------------
# Risk, RPT, litigation, approvals
# ---------------------------------------------------------------------------


class RiskQuantification(BaseModel):
    """A number a risk factor attaches to itself (v0.4, G8).

    v0.3's `is_quantified: bool` could only say *that* a risk was quantified; the number
    itself had nowhere to go. Example (HDFC Life risk #9): "approximately 81.30% of our
    outstanding Equity Shares".
    """

    model_config = ConfigDict(extra="forbid")

    subject: str = Field(
        default="",
        max_length=300,
        description="What is quantified, e.g. 'promoter post-offer shareholding'.",
    )
    value: Decimal | None = Field(default=None, description="Point value, when stated.")
    range_low: Decimal | None = Field(default=None, description="Lower bound, when a range.")
    range_high: Decimal | None = Field(default=None, description="Upper bound, when a range.")
    unit: str = Field(default="", description="pct | crore | million | shares | times | ...")
    qualifier: Qualifier = Field(
        default=Qualifier.EXACT, description="'approximately' -> APPROXIMATE."
    )


class RiskFactor(BaseModel):
    model_config = ConfigDict(extra="forbid")

    group_heading: str | None = Field(
        default=None,
        max_length=400,
        description="Top-level risk-group heading, e.g. 'EXTERNAL RISK FACTORS'. "
        "None when the chapter is a flat numbered list with no grouping (C1).",
    )
    subgroup_heading: str | None = Field(
        default=None,
        max_length=400,
        description="Second-level group heading, e.g. 'Risks Related to Our Business' "
        "under 'INTERNAL RISKS' (v0.4, G1). None when the group has no sub-level.",
    )
    heading: str = Field(default="", max_length=1000)
    summary: str = Field(default="", max_length=800)
    body: str = Field(
        default="",
        max_length=5000,
        description="Full risk-factor text beyond the heading. Enumerated detail "
        "(i)…(ii)… lives here, not squeezed into `summary` (v0.4, G10).",
    )
    mitigation_noted: bool = False
    quantification: list[RiskQuantification] = Field(
        default_factory=list,
        description="The numbers a risk attaches to itself. Empty when unquantified "
        "(v0.4, G8, replaces `is_quantified`).",
    )
    ordinal: int | None = Field(
        default=None, ge=1, description="The document's own numbering, which restarts per group."
    )


class RelatedPartyTransaction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    counterparty: str = ""
    relationship: str = ""
    nature: str = Field(default="", description="purchase | sale | loan | guarantee | rent | other")
    amount_crore: Money = Field(default_factory=Money)
    fiscal_year: str = ""
    pct_of_revenue: Decimal | None = Field(default=None, ge=0)


class LitigationAffects(StrEnum):
    """Who a litigation is against / affects (v0.4, G7)."""

    ISSUER = "issuer"
    PROMOTER = "promoter"
    DIRECTOR = "director"
    GROUP_COMPANY = "group_company"
    SUBSIDIARY = "subsidiary"
    OTHER = "other"


class LitigationCase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    case_number: str = ""
    forum: str = ""
    parties: str = ""
    case_type: str = Field(default="", description="criminal | civil | tax | regulatory | other")
    amount_crore: Money = Field(
        default_factory=Money,
        description="The amount involved, as the filing's headline figure. Use the sub-fields below "
        "when it prints several (v0.8, H20).",
    )
    amount_demanded_crore: Money = Field(
        default_factory=Money,
        description="Original demand, when the filing prints one (v0.8, H20). Sahara Prime City 2009 "
        "p668 prints the original tax demand, the demand as reduced on rectification and an amount "
        "paid under protest — three distinct numbers in one case.",
    )
    amount_reduced_crore: Money = Field(
        default_factory=Money, description="Demand as reduced on rectification/appeal (v0.8, H20)."
    )
    amount_paid_under_protest_crore: Money = Field(
        default_factory=Money, description="Amount paid under protest (v0.8, H20)."
    )
    status: str = ""
    affects: LitigationAffects = LitigationAffects.OTHER
    is_material: bool = False


class Approval(BaseModel):
    model_config = ConfigDict(extra="forbid")

    authority: str = ""
    approval_name: str = ""
    status: str = Field(default="", description="obtained | pending | not_required")
    required_before: str = ""


class Intermediaries(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lead_managers: list[str] = Field(default_factory=list)
    legal_counsel_issuer: str = ""
    legal_counsel_lead_managers: str = ""
    registrar: str = ""
    credit_rating: str = ""
    monitoring_agency: str = Field(
        default="",
        description="Monitoring agency appointed to monitor utilisation of proceeds (H3). "
        "Mandatory above a proceeds threshold, so a present/absent fact worth recording; "
        "Abhishek Mills p30: 'UTI Bank Limited has been appointed as monitoring agency.'",
    )
    ipo_grading: str = Field(
        default="", description="Grading obtained, or the issuer's statement that it opted out (H3)."
    )
    trustees: str = Field(
        default="", description="Debenture trustees, or why none are required (equity-only issue)."
    )


# ---------------------------------------------------------------------------
# Reconciliation
# ---------------------------------------------------------------------------


class CheckId(StrEnum):
    """Closed set. Metadata lives in `CHECK_SPEC`, not in the payload."""

    # numeric — verified computable on the reference RHP
    ISSUE_SIZE_FRESH_PLUS_OFS = "issue_size_fresh_plus_ofs"
    OFS_TOTAL_EQUALS_SUM_OF_SELLING_SHAREHOLDERS = "ofs_total_equals_sum_of_selling_shareholders"
    PROJECT_COST_EQUALS_DEPLOYED_PLUS_BALANCE = "project_cost_equals_deployed_plus_balance"
    BALANCE_EQUALS_DEBT_PLUS_PROCEEDS = "balance_equals_debt_plus_proceeds"
    GCP_WITHIN_REGULATORY_CAP = "gcp_within_regulatory_cap"
    SHAREHOLDING_PCTS_SUM_TO_100 = "shareholding_pcts_sum_to_100"
    DEMAT_NOT_EXCEEDING_TOTAL = "demat_not_exceeding_total"
    DEPLOYMENT_SCHEDULE_SUMS_TO_PROCEEDS = "deployment_schedule_sums_to_proceeds"
    # numeric — dead on RHPs
    UOP_SUMS_TO_NET_PROCEEDS = "uop_sums_to_net_proceeds"
    UOP_PCTS_SUM_TO_100 = "uop_pcts_sum_to_100"
    # assertional — a stated invariant, not a computation
    OFS_EXCLUDED_FROM_NET_PROCEEDS = "ofs_excluded_from_net_proceeds"
    # structural — derived from an identifier's own encoding
    CIN_MATCHES_INCORPORATION_YEAR = "cin_matches_incorporation_year"
    CIN_MATCHES_REGISTERED_STATE = "cin_matches_registered_state"


class CheckClass(StrEnum):
    """They fail for different reasons, so they must not share one metric (W4)."""

    NUMERIC = "numeric"
    ASSERTIONAL = "assertional"
    STRUCTURAL = "structural"


class Computability(StrEnum):
    ALWAYS = "always"
    PROSPECTUS_ONLY = "prospectus_only"
    CONDITIONAL = "conditional"


@dataclass(frozen=True)
class CheckSpec:
    check_class: CheckClass
    computability: Computability
    description: str


CHECK_SPEC: dict[CheckId, CheckSpec] = {
    CheckId.ISSUE_SIZE_FRESH_PLUS_OFS: CheckSpec(
        CheckClass.NUMERIC,
        Computability.CONDITIONAL,
        "total = fresh issue + offer for sale; needs both amounts priced (C4)",
    ),
    CheckId.OFS_TOTAL_EQUALS_SUM_OF_SELLING_SHAREHOLDERS: CheckSpec(
        CheckClass.NUMERIC,
        Computability.CONDITIONAL,
        "OFS total = sum of per-seller amounts; needs seller amounts priced (C4)",
    ),
    CheckId.PROJECT_COST_EQUALS_DEPLOYED_PLUS_BALANCE: CheckSpec(
        CheckClass.NUMERIC, Computability.CONDITIONAL, "total cost = deployed + balance to fund"
    ),
    CheckId.BALANCE_EQUALS_DEBT_PLUS_PROCEEDS: CheckSpec(
        CheckClass.NUMERIC, Computability.CONDITIONAL, "balance = debt + net proceeds"
    ),
    CheckId.GCP_WITHIN_REGULATORY_CAP: CheckSpec(
        CheckClass.NUMERIC,
        Computability.CONDITIONAL,
        "GCP <= 25% of gross proceeds; needs a GCP line to exist at all (C4)",
    ),
    CheckId.SHAREHOLDING_PCTS_SUM_TO_100: CheckSpec(
        CheckClass.NUMERIC, Computability.ALWAYS, "category percentages sum to 100"
    ),
    CheckId.DEMAT_NOT_EXCEEDING_TOTAL: CheckSpec(
        CheckClass.NUMERIC, Computability.ALWAYS, "dematerialised <= total shares"
    ),
    CheckId.DEPLOYMENT_SCHEDULE_SUMS_TO_PROCEEDS: CheckSpec(
        CheckClass.NUMERIC, Computability.CONDITIONAL, "yearly deployment = amount from proceeds"
    ),
    CheckId.UOP_SUMS_TO_NET_PROCEEDS: CheckSpec(
        CheckClass.NUMERIC, Computability.PROSPECTUS_ONLY, "objects sum to net proceeds"
    ),
    CheckId.UOP_PCTS_SUM_TO_100: CheckSpec(
        CheckClass.NUMERIC, Computability.PROSPECTUS_ONLY, "object percentages sum to 100"
    ),
    CheckId.OFS_EXCLUDED_FROM_NET_PROCEEDS: CheckSpec(
        CheckClass.ASSERTIONAL, Computability.ALWAYS, "no OFS figure leaked into net proceeds"
    ),
    CheckId.CIN_MATCHES_INCORPORATION_YEAR: CheckSpec(
        CheckClass.STRUCTURAL, Computability.ALWAYS, "CIN year segment = incorporation year"
    ),
    CheckId.CIN_MATCHES_REGISTERED_STATE: CheckSpec(
        CheckClass.STRUCTURAL, Computability.ALWAYS, "CIN state segment = registered state"
    ),
}


class ReconciliationCheck(BaseModel):
    """One cross-chapter invariant.

    Pass 1 fills `value_a` / `value_b`. Pass 2 (reconciliation) fills `status` and
    `note`. Splitting passes is what makes the reconciliation task trainable: pass-2
    SFT targets are (chunk-A extract, chunk-B extract) -> reconciled object.
    """

    model_config = ConfigDict(extra="forbid")

    id: CheckId
    status: ResultStatus = ResultStatus.UNVERIFIABLE
    value_a_crore: Decimal | None = None
    value_b_crore: Decimal | None = None
    value_b_pointer: JsonPointer | None = None
    tolerance_rel: Decimal = Field(
        default=Decimal("0.01"), description="1% default. Tighten if it hides real errors."
    )
    note: str = Field(default="", max_length=400)


# ---------------------------------------------------------------------------
# Root
# ---------------------------------------------------------------------------


class DRHPExtraction(BaseModel):
    """The output contract. One instance per (document, pass)."""

    model_config = ConfigDict(extra="forbid")

    schema_version: str = SCHEMA_VERSION
    extraction_pass: int = Field(
        default=1, ge=1, le=2, description="1 = per-section extract, 2 = reconciliation."
    )

    doc: DocumentMeta = Field(default_factory=DocumentMeta)
    issuer: Issuer = Field(default_factory=Issuer)
    offer: Offer = Field(default_factory=Offer)
    selling_shareholders: list[SellingShareholder] = Field(default_factory=list)
    use_of_proceeds: UseOfProceeds = Field(default_factory=UseOfProceeds)
    capital_structure: CapitalStructure = Field(default_factory=CapitalStructure)
    promoters: list[Promoter] = Field(default_factory=list)
    board: list[Person] = Field(default_factory=list)
    group_companies: list[GroupEntity] = Field(default_factory=list)
    financials: list[Financials] = Field(
        default_factory=list,
        description="One block per consolidation basis (v0.4, G4). A normal company has "
        "one; a company restating on both bases has two.",
    )
    risk_factors: list[RiskFactor] = Field(default_factory=list)
    related_party_transactions: list[RelatedPartyTransaction] = Field(default_factory=list)
    litigation: list[LitigationCase] = Field(default_factory=list)
    approvals: list[Approval] = Field(default_factory=list)
    intermediaries: Intermediaries = Field(default_factory=Intermediaries)
    reconciliation: list[ReconciliationCheck] = Field(default_factory=list)

    # --- parallel channels: not part of the payload an analyst reads ---
    evidence: dict[JsonPointer, Span] = Field(
        default_factory=dict, description="Every extracted leaf should have an entry."
    )
    disclosure_gaps: list[DisclosureGap] = Field(default_factory=list)
    placeholders: list[Placeholder] = Field(default_factory=list)
    caveats: list[Caveat] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# CHANGES vs v0.10.0 (this file is v0.11.0) — gate-4 unanimous-tier verification
# ---------------------------------------------------------------------------
#
# H28. `ShareCapitalEventType` + `ShareCapitalEvent` + `CapitalStructure.issued_capital_history`.
#      Four documents: HDB Financial 2024 p35, HDFC Life 2017 p111, IRCON 2018 p105, Metropolis
#      2018 p94. The issued/paid-up equity capital history (allotments, buy-backs, bonus issues,
#      sub-divisions) had no home — `authorised_capital_history` is for the AUTHORISED capital.
#
# H29. `DebtRepaymentLoan` + `UseOfProceedsItem.outstanding_principal_crore` / `.outstanding_as_of`
#      / `.debt_repayment_loans`. Three documents: Aster 2017 p114, BPTP 2009 p99, GMR 2014 p109.
#      A debt-repayment object prints the aggregate outstanding principal separately from the
#      portion paid from Net Proceeds, and a per-loan schedule; v0.10's single `amount_from_proceeds`
#      held only the latter and had nowhere for the former.
#
# RECORDED, NOT ENCODED (below the 3-document bar, or a carried rejection):
#      escrow (Aster p[?]) 1 doc; exceptional loss (BPTP) 1; part-payment without protest (Emaar)
#      1; Indian Embedded Value (HDFC Life) 1; green-shoe absolute share count (House of Pearl) 1;
#      adverse ICFR opinion (Pine Labs) 1; consolidated tax claims (SAEL) 1; revenue-recognition
#      policy (Sahara) 1; NBFC CRAR (Tata Capital) 1; planned rights issue (Tata Capital) 1;
#      borrowings tenor split (GMR) 1; cross-object funding facility (House of Pearl) 1; FX rate +
#      INR equivalent (Aster + Pine Labs) 2; ESOP ceiling / multi-scheme (Canara + HDB) 2;
#      preference class holder/face/premium (Coffee Day + Hathway) 2; authorised preference share
#      count (BPTP + GMR) 2. "Interim use of proceeds" (Hathway) is a CARRIED REJECTION, not
#      re-opened. See docs/p3/FINDINGS-gate4-unanimous-2026-11-30.md.
#
# ---------------------------------------------------------------------------
# CHANGES vs v0.9.0 (this file is v0.10.0) — the offer-expenses adjudication
# ---------------------------------------------------------------------------
#
# H27. `OfferExpenseBearer` + `OfferExpenseCarveOut` + `OfferExpenseAllocation` + the
#      `Offer.expense_allocation` field. This REVERSES a rejection carried since gate 1
#      ("qualitative prose -> Caveat") on new grounds, per pre-registration v6 §4 and
#      docs/p3/FINDINGS-offer-expenses-adjudication-2026-11-30.md. Eight documents, 2009-2025:
#        HDFC Life 2017 p147   SS bears, pro rata to Offered Shares, Company reimbursed
#        IRCON 2018 p114       SS (DIPAM) bears; SEBI/NSE/depository/stock-exchange fees ->
#                              BRLMs reimbursable from Company; printing -> BRLMs
#        HDB Financial 2024 p140  shared, pro rata to shares issued (FI) and sold (OFS)
#        Hathway 2009 p71      shared heads pro rata; "all other" -> Company
#        Metropolis 2018 p111  SS share pro rata; listing fees -> Company
#        Canara HSBC 2025 p121 SS bear pro rata; Company pays first, SS reimburses
#        TVS 2023 p191         shared pro rata; listing -> Company, counsel -> respective SS
#        Aster 2017 p118       shared pro rata to shares offered
#      `basis` and `reimbursement` are free text (the wording varies, the concept does not);
#      forcing an enum there would repeat the single-document-generalisation error. The per-head
#      AMOUNT breakdown and Aster's withdrawal contingency are NOT encoded (amounts are `[●]` at
#      DRHP; the contingency is one document — below the 3-document bar).
#
# ---------------------------------------------------------------------------
# CHANGES vs v0.8.0 (this file is v0.9.0) — two corrections and three encodings, 3-document rule
# ---------------------------------------------------------------------------
#
# H23. **CORRECTION.** `Financials.litigation_materiality_threshold_pct_of_revenue` and
#      `.litigation_materiality_threshold_crore` are REMOVED; `Financials.materiality_policies:
#      list[MaterialityPolicy]` replaces them, and `material_creditor_threshold_crore` is folded in.
#      Five documents, and they disagree on the denominator:
#        IRCON 2018 p693     1% of total revenue (Rs.330.10m)
#        Metropolis 2018 p515 2% of consolidated profit after tax
#        SAEL 2025 p646       5% of average absolute PAT (Rs.103.19m)
#        Tata Capital 2025 p632 5% of average absolute PAT, last 3 restated statements (Rs.1,654.6m)
#        Tolins Tyres 2024 p413 5% of average absolute PAT
#      `basis` is now a FIELD, not part of a field name. Creditor materiality is a separate policy
#      with its own basis (SAEL p659: 5% of total trade payables). This is a BREAKING change to a
#      one-day-old field, made because the field was wrong rather than incomplete.
# H18b. **CORRECTION.** `FinancialYear.capital_work_in_progress_and_intangibles_combined_crore`
#      added. v0.8.0 split CWIP and intangibles-under-development into two fields, but GMR Energy
#      2014 p65 prints ONE combined balance — splitting it would have to invent an allocation.
# H24. `ConvertibleDebentureClass` + `CapitalStructure.convertible_debentures`. Three verified:
#      Coffee Day 2015 p100 (27,160,000 + 35,998,232 CCDs of Rs.100 to KKR Mauritius and Arduino
#      Holdings); SAEL 2025 p1 ("Terms of conversion of Preference Shares and Compulsorily
#      Convertible Debentures"); Emaar 2010 p21 ("loans (excluding compulsorily convertible
#      debentures)"). Kept SEPARATE from `PreferenceShareClass`: a CCD is a debenture that converts.
# H25. `SegmentRevenue` + `FinancialYear.revenue_by_segment`. Three verified: Aster DM 2017 p456
#      (segment revenue); Brainbees 2024 p185 ("Our International Segment represented 8.65% of our
#      Revenue from Operations"); Metropolis 2018 p145 (revenue from operations by geographical
#      segment, FY2018/2017/2016).
# H26. `LockIn.period_days`. Three verified: Aster DM 2017 p102 (anchor shares "locked in for a
#      period of 30 days"), Sahara 2009 p84 (30 days), Tata Capital 2025 p133 (50% at 90 days,
#      remainder at 30). `period_months` alone cannot express a 30-day anchor lock-in.
#
# BELOW THE 3-DOCUMENT BAR — recorded, deliberately NOT encoded (see v0.9/FINDINGS-v09.md §3)
#   * `LitigationCase.affects` multiplicity (one case jointly against issuer + a director):
#     1 verified instance (GMR 2014). `parties: str` already carries the joint description.
#   * Shareholder count split equity vs preference: 1 instance (Brainbees 2024).
#   * Pre-Issue rights issue that does not reduce the Fresh Issue: 1 instance (Tata Capital 2025).
#     This was gate-2 "theme G" and was never encoded — an omission corrected in FINDINGS-v09.
#   * Loan-level secured-borrowing detail (lender, facility, security package): the disclosures live
#     in TABLES, and the page-text search found prose only. Needs a table-aware check before any
#     field is proposed.
#   * Related-party transactions eliminated on consolidation as a separate set: 1 instance (TVS 2023).
#
# ---------------------------------------------------------------------------
# CHANGES vs v0.7.0 (this file was v0.8.0) — kept as the historical record
# --------------------------------------------------------------------------- — re-gate themes G-L, verified by reading
# ---------------------------------------------------------------------------
#
# Additive; per README rule 3 this is a MINOR bump (one enum member changes, fields added), so
# v0.7 measurements are invalidated.
#
# H18. `FinancialYear.capital_work_in_progress_crore`, `.intangible_assets_under_development_crore`,
#      `.depreciation_and_amortisation_crore`. GMR Energy 2014 p65 prints "our combined capital
#      work-in-progress and intangible assets under development" as a balance per period end;
#      Hathway 2009 p372 prints depreciation for three years ("Rs.392.61 million in Fiscal 2007,
#      Rs.588.80 million in Fiscal 2008 and Rs.956.21 million in Fiscal 2009"). An EBITDA-only
#      P&L could not recover either.
# H19. `SourceUnit.BILLION`. HDFC Life 2017 p574: "The Present Value of New Business Premium
#      ('PVNBP') ... is INR **162 billion**." The enum had no `billion`, so the printed scale had to
#      be recorded as `unknown` — a `preserves_printed_unit` failure the axis question did NOT
#      catch (see v0.8/FINDINGS-v08.md §5 on that blind spot).
# H20. `LitigationCase.amount_demanded_crore`, `.amount_reduced_crore`,
#      `.amount_paid_under_protest_crore`. Sahara Prime City 2009 p668 prints one tax case with
#      three distinct amounts: the original demand (Rs.54,23,41,644), the demand as reduced on
#      rectification (Rs.1,29,19,798) and an amount paid under protest (Rs.30,00,000). `amount_crore`
#      holds one Money.
# H21. `Offer.total_issue_shares_qualifier`, `.fresh_issue_shares_qualifier`,
#      `.offer_for_sale_shares_qualifier`. Nuziveedu 2015 p138: "an Offer for Sale of **up to**
#      11,869,466 Equity Shares". The share-count fields are `int` with no qualifier, so a ceiling
#      and a point value are indistinguishable — the same defect `Qualifier` was added for on Money
#      in v0.0.0, never propagated to counts.
# H22. `Financials.litigation_materiality_threshold_pct_of_revenue` / `_crore`,
#      `.dues_to_creditors_crore`, `.material_creditor_threshold_crore`, `.material_creditors_count`.
#      IRCON 2018 p693: "Rs.330.10 million, are to be considered as material pending litigation"
#      (1% of total revenue). Pine Labs 2025 p508: total dues Rs.5,078.18 million, material-creditor
#      threshold Rs.253.91 million. `LitigationCase.is_material` is a boolean with no threshold in
#      the schema: without it, "material" is an opinion rather than a computation.
#
# REJECTED at this step as caveat-representable (recorded so they are not re-litigated)
#   (a) House of Pearl 2009 p439 — "None of the companies or persons ... are on the list of willful
#       defaulters of the Reserve Bank of India." Express NEGATIVE declaration, no data: a Caveat,
#       or a disclosure_gaps entry with NIL_IN_CATEGORY.
#   (b) Emaar MGF 2010 p453 — "no dividends have been declared by the Company on equity shares
#       during the years ended ...". Qualitative negative, no amounts.
#   (c) Hathway 2009 p75 — pending-deployment instrument policy ("we intend to invest the funds in
#       high quality interest/dividend bearing liquid instruments"). Standard boilerplate prose.
#   (d) House of Pearl 2009 p451 — Board statement that nothing material has arisen since the last
#       financial statements. Boilerplate.
#
# ALSO NOT ENCODED: HDFC Life 2017 p147 (offer expenses borne by the Selling Shareholders) —
# carried-forward KNOWN REJECTION per pre-registration v4 §4.4; it is the Hathway expense theme,
# which is qualitative and caveat-representable.
#
# ---------------------------------------------------------------------------
# CHANGES vs v0.6.0 (this file was v0.7.0) — kept as the historical record
# --------------------------------------------------------------------------- — forced by the D28 re-gate, verified by reading
# ---------------------------------------------------------------------------
#
# Additive and optional throughout, so v0.6 payloads still validate — but per README rule 3 this is
# a MINOR bump: fields are added, so v0.6 measurements are invalidated.
#
# THEME: one pass on the pre-issue capital account. 16 of the re-gate's 28 candidates were here,
# in a section that had never been probed. Every quote below was checked against the page.
#
# H12. `PreferenceShareClass` + `CapitalStructure.preference_shares`. Brainbees 2024 p133:
#      "35,183,570 Preference Shares shall be converted into 35,183,570 Equity Shares prior to
#      filing of the Red Herring Prospectus with the RoC"; GMR 2014 p87 "Up to 981,610,756 Equity
#      Shares"; Emaar 2010 p92 629,550,000 redeemable cumulative preference shares on conversion of
#      debentures; TVS 2023 p165 Series D CCPS 3,153,220 -> max 7,097,626 equity shares.
#      Note `shares_outstanding` and `converts_into_equity_shares` are SEPARATE fields: the ratio is
#      not 1:1 (TVS) and one field would conflate them — the W2 error class again.
# H13. `LockIn` + `CapitalStructure.lock_ins`. Sahara 2009 p80; BPTP 2009 p88 ("the entire pre-Issue
#      equity share capital ... shall be locked in for a period of one year"); HDB Financial 2024
#      p126 ("20% of the fully diluted post-Offer Equity Share capital ... 18 months"); IRCON 2018
#      p107 (18,810,315 shares, 20%, three years). Terms vary by holder category and era.
# H14. `AuthorisedCapitalChange` + `authorised_capital_history`, `share_premium_crore`,
#      `shareholder_count`, `shareholder_count_as_of`. BPTP 2009 p82 (dated reclassification,
#      Rs.3,250m = 325,000,000 equity + Rs.250m preference); GMR 2014 p87 share premium
#      20,397,913,861.50; Tata Capital 2025 p133 "35,781 Shareholders (based on beneficiary position
#      statement available on July 31, 2025)".
# H15. `EsopPool` + `CapitalStructure.esop`. Tata Capital 2025 p83: 73,106,031 granted (incl.
#      14,010,817 lapsed/forfeited), 4,721,548 vested-not-exercised, 44,266,193 exercised.
# H16. `Pledge` + `Promoter.pledges`. TVS 2023 p125: "43,213,408 Equity Shares held by T.S. Rajam
#      Rubbers ... and 19,489,555 ... by TVS Mobility ... are pledged in favour of Vistra ITCL
#      (India) Limited". v0.6 had only `shares_pledged_pct` — no count, pledgee or instrument.
# H17. `OfferAllocation` + `Offer.allocations`, `Offer.employee_reservation_shares`. IRCON 2018
#      p112 ("50% of the Net Offer shall be allocated to QIBs", 5% of that to MFs, >=15% NII,
#      >=35% retail) and p103 ("Upto 500,000 Equity Shares may be reserved for ... Eligible
#      Employees"). A LIST, not fixed fields: SME and pre-2010 offers split differently, and the
#      H4/H9 lesson is that one document is not enough to generalise a fixed shape.
#
# KNOWN REJECTIONS carried forward (pre-registration v4 §4.4) — do NOT re-accept without new grounds
#   * Hathway 2009 p71 issue-expense apportionment: purely qualitative, no amounts; a Caveat at
#     `/offer/offer_expenses_crore` carries it. Reappeared in the re-gate as candidate #27.
#
# RECORDED, NOT CHANGED
#   * `Money.value_crore` has `decimal_places=4`, i.e. 4 dp of a crore = Rs.10,000 granularity. For
#     the GMR share premium (Rs.20,397,913,861.50) that rounds to 2039.7914 crore. Accepted, because
#     `source_value` keeps the exact rupee figure and the rounding error is immaterial to any check
#     at the 1% default tolerance — but it is a real loss of precision and is noted rather than
#     silently tolerated.
#
# ---------------------------------------------------------------------------
# CHANGES vs v0.5.0 (this file was v0.6.0) — kept as the historical record
# --------------------------------------------------------------------------- — each forced by the D28 gate and verified by reading
# ---------------------------------------------------------------------------
#
# Additive and optional throughout, so v0.5 payloads still validate — but per README rule 3 this is
# a MINOR bump: fields are added, so v0.5 measurements are invalidated.
#
# H7.  Green Shoe Option on `Offer`: `green_shoe_option`, `_max_pct_of_issue_size`,
#      `_stabilising_agent`, `_share_lender`, `_window_days`, `_adds_to_gross_proceeds`.
#      Sahara Prime City 2009 p59: "the Loaned Shares shall not exceed 15% of the Issue size",
#      named stabilising agent (JM Financial) and share lender (Subrata Roy Sahara), 30-day window;
#      p91: over-allotment funds "will form a part of the gross proceeds of the Issue".
#      Note the direction: `pre_ipo_placement_*` REDUCES the fresh issue, this ADDS shares.
# H8.  `UseOfProceedsItem.already_deployed_breakdown` (CostHead[]) and
#      `.already_deployed_funding` (FundingSource[]). Sahara p91: Rs.13,937.74 lacs land +
#      Rs.69,838.57 lacs construction, "funded from the internal accruals of the Company".
#      v0.5's single `already_deployed` Money could not hold two printed figures.
# H9.  `PlacementAllottee` + `Offer.pre_ipo_placement_allottees`. TVS Supply Chain 2023 p85 names
#      three CPPS allottees with instrument class, count and amount. H4 modelled only a ceiling,
#      because SAEL states only a ceiling — one document was not enough.
# H10. Stated percentage ceilings: `UseOfProceedsItem.stated_max_pct_of_proceeds`,
#      `UseOfProceeds.stated_combined_cap_pct` and `.stated_cap_basis`. Coffee Day 2015 p123
#      "shall not exceed 25% of the Gross Proceeds"; Pine Labs 2025 p25 "together not exceed 35%
#      ... individually, shall not exceed 25%". `CHECK_SPEC.GCP_WITHIN_REGULATORY_CAP` is a check,
#      not a field, so the stated cap had nowhere to live and the check could not be computed —
#      and its constant 25% is WRONG for Pine Labs' 35% combined cap. The threshold is data.
# H11. `Promoter.cost_of_acquisition_per_share_rupees`. TVS 2023 p83 discloses average cost of
#      acquisition "by our Promoters and the Selling Shareholders" side by side.
#      `SellingShareholder.waca_per_share_rupees` existed; Promoters had no equivalent.
#
# DELIBERATELY NOT CHANGED — a gate candidate that was REJECTED on verification
#   * Hathway 2009 p71 issue-expense apportionment ("shared between the Company and the Selling
#     Shareholders in the proportion of the Equity Shares being issued/offered ... all other Issue
#     expenses ... will be paid by the Company"). Purely qualitative — no amounts are stated — so a
#     `Caveat` at `/offer/offer_expenses_crore` carries it exactly. Adding an expense-bearer model
#     would be schema growth for prose. Recorded so the rejection is auditable, and so the same
#     candidate is not "re-discovered" and accepted on a later gate.
#
# ---------------------------------------------------------------------------
# CHANGES vs v0.4.0 (this file was v0.5.0) — kept as the historical record
# --------------------------------------------------------------------------- — each verified against a real document
# ---------------------------------------------------------------------------
#
# Additive and optional throughout, so v0.4 payloads still validate — but per README rule 3
# this is a MINOR bump: fields are added, so comparisons against v0.4 results are invalidated.
#
# H1. `FundingSource.sanctioned_crore` + `lender`. A lender's sanction and the amount drawn
#     for the object are two printed numbers (Abhishek Mills p51: "the rupee term loan
#     component of the Project Cost of Rs. 14,990 lacs, we have received final sanction
#     letters from nine banks totaling to Rs. 21,200 lacs"). One `amount_crore` conflated
#     them. This is also the defect that made the C3 calibration unsatisfiable, because the
#     panel found it on the INTACT schema.
# H2. `CostHead` + `UseOfProceedsItem.cost_heads`. Capex is printed by head (Abhishek Mills
#     p42: building Rs.2,525 lacs; plant & machinery Rs.13,466 lacs = imported 12,289 +
#     indigenous 911 + clearing/forwarding + erection; sampling unit/office Rs.250 lacs).
#     `total_project_cost` collapsed them into one figure.
# H3. `Intermediaries.monitoring_agency` / `.ipo_grading` / `.trustees`. Abhishek Mills p30:
#     "UTI Bank Limited has been appointed as monitoring agency"; the same block states
#     grading was not opted for and trustees are not required — express negatives that had
#     nowhere to go.
# H4. `Offer.pre_ipo_placement_crore` / `_max_pct_of_fresh_issue` / `_reduces_fresh_issue`.
#     SAEL 2025 p2: "may consider a Pre-IPO Placement of Specified Securities aggregating up
#     to Rs.7,500.00 million ... If the Pre-IPO Placement is completed, the amount raised
#     pursuant to the Pre-IPO Placement will be reduced from the Fresh Issue". A contingent
#     ceiling with a conditional offset — a caveat cannot express it as data.
# H5. `FinancialYear.auditor`. Joint auditors differ by period inside one restated block
#     (HDFC Life 2017 p317). `Financials.auditor` is a single block-level string.
# H6. `Financials.auditor_other_matters` + `.auditor_reliance_on_other_auditors`. An
#     UNMODIFIED report can carry "Other Matter" paragraphs (HDFC Life p320: "there are no
#     qualifications in the Auditor's Report which require any adjustments", yet the report
#     "includes an other matter paragraph that the actuarial valuation of liabilities ... is
#     the responsibility of the Company's Appointed Actuary"). Filing those under
#     `auditor_qualifications` mislabels an unmodified opinion as qualified.
#
# DELIBERATELY NOT CHANGED
#   * No new reconciliation checks. `secured + unsecured == total_borrowings` and
#     `sum(cost_heads) == total_project_cost` are real invariants, but pass-2 checks belong
#     in P3 gold-set work, not as schema-only scaffolding (unchanged from v0.4).
#   * Insurer statement LINE ITEMS still unmodelled — only the two-primary-statement
#     structure is represented.
#
# ---------------------------------------------------------------------------
# CHANGES vs v0.3.0 (this file was v0.4.0) — kept as the historical record
# ---------------------------------------------------------------------------
#
# All ten changes below come from the D31 calibration run's intact-v0.3.0 control
# (`docs/p3/FINDINGS-gate-calibration-2026-11-28.md` §3) and were verified against the
# corpus before encoding. Page numbers and verbatim quotes: `v0.4/FINDINGS-v04.md`.
#
# 1.  `RiskFactor.subgroup_heading` added. v0.3's single `group_heading` dropped or
#     concatenated the two levels DRHPs actually print (HDFC Life: `INTERNAL RISKS` →
#     `Risks Related to Our Business`). (G1)
# 2.  `Money.currency` added; `SourceUnit` is now currency-agnostic scale; `Money.
#     value_crore` is `Decimal | None`. Litigation is disclosed in AED / MUR (Metropolis
#     p21/p27); v0.3 could only record `unknown` or invent an exchange rate. A validator
#     forbids `value_crore` when `currency != "INR"`. (G2)
# 3.  `FinancialYear.statement_kind` added. Insurers file two primaries per period — a
#     Revenue Account (Policyholders'/Technical) and a P&L (Shareholders'/Non-Technical)
#     (HDFC Life p347). v0.3 had one `revenue_crore`/`pat_crore` per year. (G3)
# 4.  `Financials.consolidation_basis` added and `DRHPExtraction.financials` is now
#     `list[Financials]`. Emaar MGF restates on both consolidated and unconsolidated
#     bases (p501); v0.3 could store only one. (G4)
# 5.  `Financials.capital_commitments_crore` + `capital_commitments_note` added.
#     Disclosed separately from contingent liabilities (Emaar p468/p514/p570). (G5)
# 6.  `FinancialYear.secured_borrowings_crore` / `unsecured_borrowings_crore` added.
#     Emaar discloses secured facilities (p525) and unsecured debentures (p526); v0.3
#     had only `total_borrowings_crore`. (G6)
# 7.  `LitigationCase.affects` is now a closed enum `LitigationAffects` with `subsidiary`.
#     Metropolis discloses "Litigation against our Subsidiaries" (p27). (G7)
# 8.  `RiskFactor.is_quantified: bool` replaced by `quantification: list[
#     RiskQuantification]`. The boolean said *that* a risk was quantified; the number
#     itself had nowhere to go (HDFC Life risk #9: "approximately 81.30%"). (G8)
# 9.  `RiskFactor.heading` max_length 400 -> 1000. A printed heading measured 430 chars
#     (HDFC Life risk #21, p41). (G9)
# 10. `RiskFactor.body` added (max 5000). Risk factors carry multi-paragraph enumerated
#     detail beyond the heading; `summary` (800) was not the place for it. (G10)
#
# DELIBERATELY NOT CHANGED
#   * Insurer statement *line items* (gross/net premium, benefits paid, surplus) are not
#     modelled — only the structural gap (two primaries) is closed here. Line-item
#     granularity waits for a financial-services issuer in the gold set.
#   * No new reconciliation check for secured+unsecured == total; pass-2 checks are
#     built in P3 gold-set work, not as schema-only scaffolding.
#
# ---------------------------------------------------------------------------
# CHANGES vs v0.2.0 (this file was v0.3.0) — kept as the historical record
# ---------------------------------------------------------------------------
#
# 1. `Offer` gains `total_issue_shares`, `fresh_issue_shares` and
#    `offer_for_sale_shares` (`int | None`). C3 showed the counts-vs-amounts pattern
#    reverses between issuers: D1 states a ₹ ceiling with `[●]` counts, while D2 and D3
#    state share counts with `₹[●]` amounts. Until now the count side had nowhere to go.
#    A `[●]` count is still represented as None + a `Placeholder`, like every other leaf.
#
# DELIBERATELY NOT ADDED
#   * A share-count reconciliation check (`total = fresh + OFS`, computable on D2:
#     16,092,195 = 10,453,575 + 5,638,620) would mirror `ISSUE_SIZE_FRESH_PLUS_OFS`,
#     but `ReconciliationCheck` currently only carries `value_a_crore` / `value_b_crore`.
#     Adding it means generalising that model beyond money — do it when pass-2
#     reconciliation is actually built (P3 gold-set work), not as schema-only scaffolding.
#
# ---------------------------------------------------------------------------
# CHANGES vs v0.1.0 (this file was v0.2.0) — kept as the historical record
# ---------------------------------------------------------------------------
#
# 1. `RiskCategory` enum removed; `RiskFactor.group_heading: str | None` records the
#    verbatim group heading instead. Three issuers, three structures — impose nothing.
#    (C1)
# 2. `ISSUE_SIZE_FRESH_PLUS_OFS`, `OFS_TOTAL_EQUALS_SUM_OF_SELLING_SHAREHOLDERS` and
#    `GCP_WITHIN_REGULATORY_CAP` demoted ALWAYS -> CONDITIONAL: their inputs are `[●]`
#    on some documents or the GCP line does not exist at all. (C4)
# 3. `UseOfProceeds.proceeds_received: bool` (False = pure OFS, no proceeds) and all
#    money sub-fields made `None`-able; `GapReason.NOT_APPLICABLE_TO_OFFER` added so a
#    100%-OFS document is not recorded as gappy. (C5)
# 4. `SellingShareholder.shareholder_type` documents `promoter_group`. (N4)
# 5. `BlankToken` enum documents the observed blank-token inventory and `Placeholder`
#    records which glyph rendered the blank. (N1)
# 6. `ShareholdingLine.shares` note corrected: pre-issue only; fresh-issue share counts
#    belong to `Offer` and are stated-as-counts in some documents. (C3)
#
# OPEN, deliberately not changed here: `Offer` has no field for a stated fresh-issue /
# OFS share *count* (D2/D3 state counts with `₹[●]` amounts). Flag for v0.3 review, not
# silently added to a mechanical revision.
#
# ---------------------------------------------------------------------------
# CHANGES vs v0.0.0 — kept as the historical record
# ---------------------------------------------------------------------------
#
# 1. `placeholders` channel. `[●]` is pervasive and attaches to any leaf, including
#    non-money values ("the Offer Price is [●] times the face value"). A qualifier on
#    Money alone could not represent that. (W9)
# 2. `caveats` channel. Some disclosures attach to a group of fields — FY non-
#    comparability after a deconsolidation, CRISIL data being issuer-commissioned,
#    project costs "not appraised by any bank or financial institution". (W7)
# 3. `UseOfProceedsItem` split into total_project_cost / already_deployed /
#    amount_from_proceeds / amount_from_other_sources[]. v0 conflated them.
# 4. `unallocated_crore` deleted — general corporate purposes is an ordinary item.
# 5. `RiskFactor.severity` and `subcategory` deleted; `category` is a 3-value enum
#    matching the document's actual structure. (W8)
# 6. `ShareholdingLine.shares` restored — pre-issue counts ARE disclosed; only fresh-
#    issue counts are placeholders. v0 threw away real data.
# 7. `Money.source_repr` added — "(1,637.69)" means negative; keep the literal.
# 8. `Qualifier` added — "up to ₹16,000m" is a ceiling, not a point value.
# 9. `CheckId` reworked: classes + computability metadata in `CHECK_SPEC`; two checks
#    marked PROSPECTUS_ONLY because Net Proceeds is `[●]` on every RHP. (W4)
# 10. New blocks: `SellingShareholder` (W3), `Offer.offer_type`, `GapReason.
#     NIL_IN_CATEGORY`, `DeploymentYear` (v2, W5), `Promoter.entity_type` (promoters can
#     be companies and trusts), `FinancialYear.total_equity` kept distinct from
#     `net_worth`, `RiskFactor.ordinal`.
#
# DELIBERATELY NOT INCLUDED
#   * PeerComparison — v2 (W10). Patchy metrics, not load-bearing.
#   * Deployment schedule is modelled but stays v2 pending the pilot trigger (W5).
#   * Industry/market-size block — issuer-commissioned data; would need its own caveat
#     discipline. Out of scope for v1.
#   * Ind AS note-level detail — v2 (Q4).
#   * Risk severity / sub-classification — a downstream model over extracted text.
