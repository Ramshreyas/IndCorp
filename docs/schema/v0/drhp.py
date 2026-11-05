"""munim — DRHP extraction schema, v0 DRAFT.

STATUS: draft for review. Nothing downstream (SFT pairs, constrained-decoding grammar,
eval metrics, benchmark) is stable until this is promoted to v1. Mark this file up
freely; `REVIEW:` comments flag the places I am least confident and want your input.

Design rules
------------
1. Three parallel channels, one payload.
     payload            -> the extracted data (clean, no provenance noise)
     evidence           -> JSON Pointer -> verbatim Span, one per extracted leaf
     disclosure_gaps    -> pointers the model asserts are NOT disclosed, with reason

   Keeping provenance out of the payload keeps the constrained-decoding grammar small
   and keeps the JSON readable by a human analyst. Keeping gaps as a first-class
   channel is what makes "absent field detection" a scorable task (D17 task type 4)
   instead of an unmeasurable aspiration. A model that invents a value for an
   undisclosed field is the single most dangerous failure mode here.

2. Money is canonicalised to INR crore as Decimal. `source_unit` and `source_value`
   are always preserved. Filings put restated financials in INR million (ICDR
   Schedule VI) while narrative prose uses crore, often within the same sentence.
   Losing the source unit is unrecoverable.

3. Absent != null. `None` means "we looked and the schema has no value here".
   A field the document does not disclose belongs in `disclosure_gaps`, not as None.

4. Constrained-decoding friendliness (Outlines / XGrammar): no `Union` types, no
   `Any`, no free-form dicts in the payload. Every field is required-with-default so
   partial extractions remain representable.

5. Text model only for v1 (D13/D14/O13). `Span` carries bbox so the vision path
   (O14) can be added later without a schema break.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

SCHEMA_VERSION = "0.1.0"

# JSON Pointer as defined by RFC 6901, rooted at the payload object.
JsonPointer = Annotated[str, StringConstraints(pattern=r"^(/[^/]+)*$")]


# ---------------------------------------------------------------------------
# Primitives
# ---------------------------------------------------------------------------


class SourceUnit(str, Enum):
    """Unit as printed in the source document. Never infer; capture verbatim."""

    CRORE = "inr_crore"
    MILLION = "inr_million"
    LAKH = "inr_lakh"
    RUPEES = "inr_rupees"
    UNKNOWN = "unknown"


class Span(BaseModel):
    """Verbatim provenance for one leaf value.

    A span with no `quote` is worthless for audit; `quote` is what a human analyst
    or an eval script checks against the source. Keep it short (<= ~200 chars) and
    exact — no paraphrase, no ellipsis, no markdown.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    page: int | None = Field(default=None, ge=1)
    char_start: int | None = Field(default=None, ge=0)
    char_end: int | None = Field(default=None, ge=0)
    bbox: tuple[float, float, float, float] | None = Field(
        default=None, description="x0,y0,x1,y1 in PDF points. Vision path only (O14)."
    )
    quote: str | None = Field(default=None, max_length=400)
    section: str | None = Field(
        default=None, description="ICDR Schedule VI chapter, e.g. 'VI. Risk Factors'."
    )


class Money(BaseModel):
    """A monetary amount. `value_crore` is the only field downstream code may use."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    value_crore: Decimal = Field(default=Decimal(0), max_digits=24, decimal_places=4)
    source_unit: SourceUnit = SourceUnit.UNKNOWN
    source_value: Decimal | None = Field(
        default=None, description="As printed, before normalisation. Never overwrite."
    )
    as_of: date | None = Field(default=None, description="Fiscal period the figure refers to.")


class ResultStatus(str, Enum):
    PASS = "pass"
    FAIL = "fail"
    UNVERIFIABLE = "unverifiable"  # required inputs were not disclosed


# ---------------------------------------------------------------------------
# Document identity
# ---------------------------------------------------------------------------


class DocType(str, Enum):
    """Versioned identity matters: one IPO emits all of these in sequence (R5)."""

    DRHP = "drhp"
    REVISED_DRHP = "revised_drhp"
    ADDENDUM = "addendum"
    RHP = "rhp"
    PROSPECTUS = "prospectus"
    ABRIDGED_PROSPECTUS = "abridged_prospectus"


class DocumentMeta(BaseModel):
    model_config = ConfigDict(extra="forbid")

    doc_id: str = Field(default="", description="Stable id, e.g. '<issuer-slug>_<date>_drhp'.")
    filename: str = ""
    doc_type: DocType = DocType.DRHP
    version: str = Field(default="", description="e.g. 'v1', 'addendum-2'.")
    filing_date: date | None = None
    page_count: int = Field(default=0, ge=0)
    source_url: str = ""
    sha256: str = Field(default="", description="Of the source PDF. Never of the parsed text.")
    retrieved_at: date | None = None
    # REVIEW: should `parser_version` / `ingestion_vlm` live in the payload or in a
    # sibling manifest file? Payload is simpler for eval; manifest is cleaner if we
    # ever re-parse. Currently leaning manifest.
    parser_version: str = ""


class Issuer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    legal_name: str = ""
    cin: str = Field(default="", description="21-char MCA Corporate Identity Number.")
    # REVIEW: PAN is present for the issuer but is arguably PII-adjacent. Redact to
    # 'XXXXX####F' in the released corpus (see §8), or drop the field entirely?
    pan_redacted: str = ""
    incorporation_date: date | None = None
    registered_state: str = Field(default="", description="State only. No street address.")
    sector: str = ""
    industry: str = ""
    business_description: str = Field(default="", max_length=2000)
    employee_count: int | None = Field(default=None, ge=0)
    is_listed_elsewhere: bool = False


# ---------------------------------------------------------------------------
# The offer
# ---------------------------------------------------------------------------


class Offer(BaseModel):
    model_config = ConfigDict(extra="forbid")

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
    # REVIEW: keep pre/post-issue share counts, or is crore-denominated capital
    # enough? Share counts make the dilution check exact; crore-denominated doesn't.


class UseOfProceedsItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    purpose: str = Field(default="", max_length=600)
    amount_crore: Money = Field(default_factory=Money)
    pct_of_net_proceeds: Decimal | None = Field(default=None, ge=0, le=100)
    timeline_notes: str = Field(default="", max_length=600)
    # REVIEW: is this closed enum right for Schedule VI? Open to a better set.
    category: str = Field(
        default="",
        description="capex | debt_repayment | working_capital | acquisitions | "
        "brand_building | general_corporate | other",
    )


class UseOfProceeds(BaseModel):
    model_config = ConfigDict(extra="forbid")

    net_proceeds_crore: Money = Field(default_factory=Money)
    items: list[UseOfProceedsItem] = Field(default_factory=list)
    unallocated_crore: Money = Field(default_factory=Money)
    objects_summary: str = Field(
        default="",
        max_length=1500,
        description="Narrative from the 'Summary' chapter. Must agree with `items`; "
        "this is the primary target of reconciliation check R4.",
    )


# ---------------------------------------------------------------------------
# Ownership and people
# ---------------------------------------------------------------------------


class ShareholdingLine(BaseModel):
    model_config = ConfigDict(extra="forbid")

    holder_category: str = Field(
        default="",
        description="promoter | promoter_group | public | employee | other",
    )
    pre_issue_pct: Decimal | None = Field(default=None, ge=0, le=100)
    post_issue_pct: Decimal | None = Field(default=None, ge=0, le=100)
    shares: int | None = Field(default=None, ge=0)


class CapitalStructure(BaseModel):
    model_config = ConfigDict(extra="forbid")

    authorised_crore: Money = Field(default_factory=Money)
    paid_up_pre_issue_crore: Money = Field(default_factory=Money)
    paid_up_post_issue_crore: Money = Field(default_factory=Money)
    shareholding: list[ShareholdingLine] = Field(default_factory=list)


class Promoter(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = ""
    din: str = Field(default="", description="Director Identification Number, if a director.")
    pan_redacted: str = ""
    shareholding_pre_issue_pct: Decimal | None = Field(default=None, ge=0, le=100)
    shareholding_post_issue_pct: Decimal | None = Field(default=None, ge=0, le=100)
    shares_pledged_pct: Decimal | None = Field(
        default=None, ge=0, le=100, description="Pledged as % of their holding."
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
        default="", description="subsidiary | associate | joint_venture | group_company | other"
    )
    holding_pct: Decimal | None = Field(default=None, ge=0, le=100)
    is_consolidated: bool = False


# ---------------------------------------------------------------------------
# Financials
# ---------------------------------------------------------------------------


class FinancialYear(BaseModel):
    """Restated financials for one fiscal year. Values in INR crore."""

    model_config = ConfigDict(extra="forbid")

    fiscal_year: str = Field(default="", description="e.g. 'FY2024'.")
    period_end: date | None = None
    revenue_crore: Money = Field(default_factory=Money)
    ebitda_crore: Money = Field(default_factory=Money)
    pat_crore: Money = Field(default_factory=Money)
    net_worth_crore: Money = Field(default_factory=Money)
    total_debt_crore: Money = Field(default_factory=Money)
    cash_and_equivalents_crore: Money = Field(default_factory=Money)
    operating_cash_flow_crore: Money = Field(default_factory=Money)
    eps_rupees: Decimal | None = None
    roe_pct: Decimal | None = Field(default=None, ge=-100, le=200)
    is_audited: bool = True
    is_restated: bool = True


class Financials(BaseModel):
    model_config = ConfigDict(extra="forbid")

    basis: str = Field(default="", description="ind_as | as (Indian GAAP) | other")
    years: list[FinancialYear] = Field(default_factory=list)
    auditor: str = ""
    # REVIEW: auditors often issue qualifications/emphasis-of-matter paragraphs.
    # Do we extract those in v1? High analyst value, but hard to bound the field set.
    auditor_qualifications: list[str] = Field(default_factory=list)
    contingent_liabilities_crore: Money = Field(default_factory=Money)


# ---------------------------------------------------------------------------
# Risk, RPT, litigation, approvals
# ---------------------------------------------------------------------------


class RiskFactor(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # REVIEW: the ICDR Schedule VI taxonomy is coarse (internal / external /
    # offer-related). Analyst value is in a second level. Proposed two-level enum
    # below — needs validating against a real DRHP's actual headings.
    category: str = Field(
        default="",
        description="internal | external | offer_related",
    )
    subcategory: str = Field(
        default="",
        description="e.g. regulatory, operational, financial, legal, market, "
        "supply_chain, promoter, governance, technology, environmental",
    )
    severity: int | None = Field(
        default=None,
        ge=1,
        le=5,
        description="Annotator/model judgement. Subjective — must be reported with IAA.",
    )
    summary: str = Field(default="", max_length=800)
    mitigation_noted: bool = False
    is_quantified: bool = Field(
        default=False, description="Does the filing attach a number or range to the risk?"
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
    forum: str = Field(default="", description="NCLT | NCLAT | High Court | Supreme Court | ...")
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
    required_before: str = Field(default="", description="e.g. 'listing', 'ROC filing'")


class Intermediaries(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lead_managers: list[str] = Field(default_factory=list)
    legal_counsel_issuer: str = ""
    legal_counsel_lead_managers: str = ""
    registrar: str = ""
    credit_rating: str = ""


# ---------------------------------------------------------------------------
# Reconciliation — the differentiator (D15/O15, option (c))
# ---------------------------------------------------------------------------


class CheckId(str, Enum):
    """Closed set. Each maps to a programmatic rule the model must satisfy in pass 2."""

    UOP_SUMS_TO_NET_PROCEEDS = "uop_sums_to_net_proceeds"  # R1
    UOP_PCTS_SUM_TO_100 = "uop_pcts_sum_to_100"  # R2
    ISSUE_SIZE_FRESH_PLUS_OFS = "issue_size_fresh_plus_ofs"  # R3
    OBJECTS_SUMMARY_MATCHES_UOP = "objects_summary_matches_uop"  # R4
    PROMOTER_PRE_PLUS_NEW_EQUALS_POST = "promoter_pre_plus_new_equals_post"  # R5
    MARKET_CAP_FROM_PRICE_BAND = "market_cap_from_price_band"  # R6
    CAPITAL_HISTORY_TIES_TO_PAID_UP = "capital_history_ties_to_paid_up"  # R7
    LITIGATION_TOTAL_SUMS = "litigation_total_sums"  # R8


class ReconciliationCheck(BaseModel):
    """One cross-chapter invariant.

    In pass 1 the model emits only `id` and, if visible, `value_a` / `value_b`.
    In pass 2 (reconciliation) it fills `status` and `note`. Splitting the passes is
    what makes option (c) trainable: pass-2 SFT targets are
    (chunk-A extract, chunk-B extract) -> reconciled object.
    """

    model_config = ConfigDict(extra="forbid")

    id: CheckId
    status: ResultStatus = ResultStatus.UNVERIFIABLE
    value_a_crore: Decimal | None = None
    value_b_crore: Decimal | None = None
    value_b_pointer: JsonPointer | None = Field(
        default=None, description="Where value_b came from, so a failure is traceable."
    )
    tolerance_rel: Decimal = Field(
        default=Decimal("0.01"), description="1% default. Tighten if it hides real errors."
    )
    note: str = Field(default="", max_length=400)


# ---------------------------------------------------------------------------
# Gaps
# ---------------------------------------------------------------------------


class GapReason(str, Enum):
    NOT_DISCLOSED = "not_disclosed"
    NOT_APPLICABLE = "not_applicable"
    NOT_FOUND_IN_SOURCE = "not_found_in_source"
    ILLEGIBLE = "illegible"


class DisclosureGap(BaseModel):
    """A schema field the document does not supply. Positive assertion, not silence."""

    model_config = ConfigDict(extra="forbid")

    pointer: JsonPointer
    reason: GapReason = GapReason.NOT_DISCLOSED
    searched_section: str = Field(default="", description="Where the model looked.")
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

    # Parallel channels — not part of the payload shape an analyst reads.
    evidence: dict[JsonPointer, Span] = Field(
        default_factory=dict,
        description="Every extracted leaf should have an entry. Evaluated as span accuracy.",
    )
    disclosure_gaps: list[DisclosureGap] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# REVIEW — open questions I could not settle from general knowledge.
# ---------------------------------------------------------------------------
#
# Q1. Is the risk-factor two-level taxonomy worth it? It is the most subjective
#     field in the schema and will drag down IAA. Alternative: extract the risk
#     text and let category be a downstream classifier, keeping the extraction
#     benchmark objective. Strong argument for deferring it to v2.
#
# Q2. `severity` is a model judgement with no ground truth in the document. It is
#     unfalsifiable as an extraction target. Recommend dropping it, and if kept,
#     reporting it separately and never in the headline F1.
#
# Q3. Should `evidence` and `disclosure_gaps` be excluded from the JSON the student
#     is trained to emit in pass 1, and only required in a separate "citation"
#     pass? Trade-off: richer single call vs. more reliable, smaller grammar.
#
# Q4. Financial notes (Ind AS note-level detail: revenue disaggregation, lease
#     liabilities, ECL provisions) are where the real analyst value sits and where
#     tables bite hardest. Out of v1 scope? Currently yes, and I think that is
#     right, but it is the biggest scope judgement in this file.
#
# Q5. Should `total_issue_crore` be stored, or derived from fresh + OFS? Storing a
#     derived field creates a third thing to disagree with the other two. Leaning
#     toward keeping it because filings do state it, and R3 exists precisely to
#     catch disagreement.
#
# Q6. Share counts (`shares`) vs crore-denominated capital. Exact dilution checks
#     need share counts; crore rounding loses information. Recommend adding share
#     counts as required fields and treating crore as the convenience view.
