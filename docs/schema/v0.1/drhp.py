"""munim — DRHP extraction schema, v0.1.0 DRAFT.

Supersedes `v0/drhp.py`. Every change here is traceable to something a real document
did that v0 could not represent — see `v0/FINDINGS-jsw-cement.md` and
`v0/FINDINGS-jsw-cement.md#decisions-taken-during-the-walkthrough-running-log`.

STATUS: reviewed against one issuer only (JSW Cement RHP, 774pp). Not v1. Still needs
a financial-services issuer and an OFS-heavy issuer.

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

2. **Money is canonical INR crore as Decimal; `source_unit`, `source_value` and
   `source_repr` are always preserved.** Filings mix ₹ million (restated financials,
   per ICDR Schedule VI) with ₹ crore (narrative) and put per-share data in ₹ inside the
   same table. `source_repr` keeps the literal text — `"(1,637.69)"` — so a lost minus
   sign is detectable after the fact rather than silently plausible.

3. **`qualifier` distinguishes a ceiling from a point value.** "Up to ₹16,000 million"
   is not ₹16,000 million.

4. **Constrained-decoding friendly**: no `Union`, no `Any`, no free-form dicts in the
   payload. Every field is required-with-default. Closed enums for every categorical.

5. **Checks carry their own metadata in code, not in the payload** (`CHECK_SPEC`), so
   the decoding grammar stays small and the eval knows its denominator.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

SCHEMA_VERSION = "0.1.0"

# RFC 6901 JSON Pointer, rooted at the payload object.
JsonPointer = Annotated[str, StringConstraints(pattern=r"^(/[^/]+)*$")]


# ---------------------------------------------------------------------------
# Primitives
# ---------------------------------------------------------------------------


class SourceUnit(str, Enum):
    """Unit as printed in the source. Capture verbatim; never infer."""

    CRORE = "inr_crore"
    MILLION = "inr_million"
    LAKH = "inr_lakh"
    RUPEES = "inr_rupees"
    UNKNOWN = "unknown"


class Qualifier(str, Enum):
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
    """A monetary amount. `value_crore` is the only field downstream code may read."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    value_crore: Decimal = Field(default=Decimal(0), max_digits=26, decimal_places=4)
    qualifier: Qualifier = Qualifier.EXACT
    source_unit: SourceUnit = SourceUnit.UNKNOWN
    source_value: Decimal | None = Field(
        default=None, description="As printed, sign applied. Never overwrite."
    )
    source_repr: str | None = Field(
        default=None,
        max_length=40,
        description="Literal text, e.g. '(1,637.69)' or '16,000.00'. Catches sign loss.",
    )
    as_of: date | None = Field(default=None, description="Period the figure refers to.")


class ResultStatus(str, Enum):
    PASS = "pass"
    FAIL = "fail"
    UNVERIFIABLE = "unverifiable"  # a required input was `[●]` or absent


# ---------------------------------------------------------------------------
# Parallel channels
# ---------------------------------------------------------------------------


class GapReason(str, Enum):
    NOT_DISCLOSED = "not_disclosed"
    NOT_APPLICABLE = "not_applicable"
    NOT_FOUND_IN_SOURCE = "not_found_in_source"
    NIL_IN_CATEGORY = "nil_in_category"  # a `-` in the issuer's own table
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
    fills_in: str = Field(
        default="prospectus", description="Which later document resolves it."
    )


class CaveatKind(str, Enum):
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


class DocType(str, Enum):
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


class OfferType(str, Enum):
    BOOK_BUILT_100 = "book_built_100"
    BOOK_BUILT_75 = "book_built_75"
    FIXED_PRICE = "fixed_price"
    COMPOSITE = "composite"


class Offer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    offer_type: OfferType = Field(
        default=OfferType.BOOK_BUILT_100, description="From the cover page."
    )
    total_issue_crore: Money = Field(default_factory=Money)
    fresh_issue_crore: Money = Field(default_factory=Money)
    offer_for_sale_crore: Money = Field(default_factory=Money)
    price_band_low_rupees: Decimal | None = None
    price_band_high_rupees: Decimal | None = None
    face_value_rupees: Decimal | None = None
    lot_size_shares: int | None = Field(default=None, ge=1)
    post_issue_paid_up_crore: Money = Field(default_factory=Money)
    post_issue_market_cap_crore: Money = Field(default_factory=Money)
    promoter_post_issue_pct: Decimal | None = Field(default=None, ge=0, le=100)
    listing_venues: list[str] = Field(default_factory=list)


class SellingShareholder(BaseModel):
    """v1 per W3. The weighted average cost of acquisition reveals the seller's gain."""

    model_config = ConfigDict(extra="forbid")

    name: str = ""
    shareholder_type: str = Field(
        default="", description="investor | promoter | bank | other"
    )
    shares_offered: int | None = Field(
        default=None, description="Usually a placeholder on an RHP."
    )
    amount_crore: Money = Field(default_factory=Money)
    waca_per_share_rupees: Decimal | None = Field(
        default=None, description="Weighted average cost of acquisition per share."
    )


# ---------------------------------------------------------------------------
# Use of proceeds — the block v0 got wrong
# ---------------------------------------------------------------------------


class ProceedsCategory(str, Enum):
    CAPEX = "capex"
    DEBT_REPAYMENT = "debt_repayment"
    WORKING_CAPITAL = "working_capital"
    ACQUISITIONS = "acquisitions"
    BRAND_BUILDING = "brand_building"
    GENERAL_CORPORATE = "general_corporate"
    OTHER = "other"


class FundingSource(BaseModel):
    """Non-proceeds funding for an object, e.g. a project loan."""

    model_config = ConfigDict(extra="forbid")

    source: str = Field(default="", max_length=300)
    amount_crore: Money = Field(default_factory=Money)


class DeploymentYear(BaseModel):
    """v2 per W5 — promote only if >=70% of capex objects in the pilot carry one."""

    model_config = ConfigDict(extra="forbid")

    period: str = Field(default="", description="e.g. 'FY2026'.")
    amount_crore: Money = Field(default_factory=Money)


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
    total_project_cost: Money = Field(
        default_factory=Money, description="Full cost of the object, if it is a project."
    )
    already_deployed: Money = Field(
        default_factory=Money, description="Amount already spent; only meaningful with as_of."
    )
    amount_from_proceeds: Money = Field(default_factory=Money)
    amount_from_other_sources: list[FundingSource] = Field(default_factory=list)
    deployment_schedule: list[DeploymentYear] = Field(default_factory=list)
    timeline_notes: str = Field(default="", max_length=600)


class UseOfProceeds(BaseModel):
    model_config = ConfigDict(extra="forbid")

    gross_proceeds_crore: Money = Field(default_factory=Money)
    offer_expenses_crore: Money = Field(default_factory=Money)
    net_proceeds_crore: Money = Field(
        default_factory=Money, description="`[●]` on every RHP. Usually resolvable only from the Prospectus."
    )
    items: list[UseOfProceedsItem] = Field(default_factory=list)
    objects_summary: str = Field(
        default="",
        max_length=2000,
        description="Narrative from the Summary chapter; must agree with `items` (R4).",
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
        description="Pre-issue counts ARE disclosed (restored in v0.1); fresh-issue counts are not.",
    )
    pre_issue_pct: Decimal | None = Field(default=None, ge=0, le=100)
    post_issue_pct: Decimal | None = Field(default=None, ge=0, le=100)
    shares_dematerialised: int | None = Field(default=None, ge=0)


class CapitalStructure(BaseModel):
    model_config = ConfigDict(extra="forbid")

    authorised_crore: Money = Field(default_factory=Money)
    paid_up_pre_issue_crore: Money = Field(default_factory=Money)
    paid_up_post_issue_crore: Money = Field(default_factory=Money)
    shareholding: list[ShareholdingLine] = Field(default_factory=list)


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


class FinancialYear(BaseModel):
    """Restated financials for one fiscal year. All values INR crore."""

    model_config = ConfigDict(extra="forbid")

    fiscal_year: str = Field(default="", description="e.g. 'FY2025'.")
    period_end: date | None = None
    revenue_crore: Money = Field(default_factory=Money)
    ebitda_crore: Money = Field(default_factory=Money)
    pat_crore: Money = Field(default_factory=Money)
    total_equity_crore: Money = Field(
        default_factory=Money, description="Distinct from net worth. Do not conflate."
    )
    net_worth_crore: Money = Field(default_factory=Money)
    total_borrowings_crore: Money = Field(default_factory=Money)
    cash_and_equivalents_crore: Money = Field(default_factory=Money)
    operating_cash_flow_crore: Money = Field(default_factory=Money)
    eps_basic_rupees: Decimal | None = None
    eps_diluted_rupees: Decimal | None = None
    nav_per_share_rupees: Decimal | None = None
    roe_pct: Decimal | None = Field(default=None, ge=-200, le=200)
    is_audited: bool = True
    is_restated: bool = True


class Financials(BaseModel):
    model_config = ConfigDict(extra="forbid")

    basis: str = Field(default="", description="ind_as | as (Indian GAAP) | other")
    years: list[FinancialYear] = Field(default_factory=list)
    auditor: str = ""
    auditor_qualifications: list[str] = Field(default_factory=list)
    contingent_liabilities_crore: Money = Field(default_factory=Money)


# ---------------------------------------------------------------------------
# Risk, RPT, litigation, approvals
# ---------------------------------------------------------------------------


class RiskCategory(str, Enum):
    """The only taxonomy the document actually uses (W8). Three values, no sub-level."""

    INTERNAL = "internal"
    EXTERNAL = "external"
    OFFER_RELATED = "offer_related"


class RiskFactor(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: RiskCategory = RiskCategory.INTERNAL
    heading: str = Field(default="", max_length=400)
    summary: str = Field(default="", max_length=800)
    mitigation_noted: bool = False
    is_quantified: bool = Field(
        default=False,
        description="Does the filing attach a number or range? Usually it explicitly does not.",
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


class LitigationCase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    case_number: str = ""
    forum: str = ""
    parties: str = ""
    case_type: str = Field(default="", description="criminal | civil | tax | regulatory | other")
    amount_crore: Money = Field(default_factory=Money)
    status: str = ""
    affects: str = Field(default="", description="issuer | promoter | director | group_company")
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


# ---------------------------------------------------------------------------
# Reconciliation
# ---------------------------------------------------------------------------


class CheckId(str, Enum):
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


class CheckClass(str, Enum):
    """They fail for different reasons, so they must not share one metric (W4)."""

    NUMERIC = "numeric"
    ASSERTIONAL = "assertional"
    STRUCTURAL = "structural"


class Computability(str, Enum):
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
        CheckClass.NUMERIC, Computability.ALWAYS, "total = fresh issue + offer for sale"
    ),
    CheckId.OFS_TOTAL_EQUALS_SUM_OF_SELLING_SHAREHOLDERS: CheckSpec(
        CheckClass.NUMERIC, Computability.ALWAYS, "OFS total = sum of per-seller amounts"
    ),
    CheckId.PROJECT_COST_EQUALS_DEPLOYED_PLUS_BALANCE: CheckSpec(
        CheckClass.NUMERIC, Computability.CONDITIONAL, "total cost = deployed + balance to fund"
    ),
    CheckId.BALANCE_EQUALS_DEBT_PLUS_PROCEEDS: CheckSpec(
        CheckClass.NUMERIC, Computability.CONDITIONAL, "balance = debt + net proceeds"
    ),
    CheckId.GCP_WITHIN_REGULATORY_CAP: CheckSpec(
        CheckClass.NUMERIC, Computability.ALWAYS, "GCP <= 25% of gross proceeds"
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
    financials: Financials = Field(default_factory=Financials)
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
# CHANGES vs v0.0.0 — each traceable to a document observation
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
