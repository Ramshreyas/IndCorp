"""Contract tests for the extraction schema.

These lock the things that must never drift silently: the version string, the
completeness of the check registry, the four parallel channels, the blank-token
inventory, and the two representations that a naive implementation gets wrong (signed
figures and ceilings).
"""

from __future__ import annotations

import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "docs" / "schema" / "v0.11"))

import drhp  # noqa: E402


def test_version_is_pinned():
    assert drhp.SCHEMA_VERSION == "0.11.0"
    assert drhp.DRHPExtraction().schema_version == drhp.SCHEMA_VERSION


def test_every_check_has_a_spec():
    """A check with no class/computability would quietly enter the metric denominator."""
    missing = [c for c in drhp.CheckId if c not in drhp.CHECK_SPEC]
    assert missing == [], f"checks without CHECK_SPEC: {missing}"


def test_net_proceeds_checks_are_marked_prospectus_only():
    """Net Proceeds is `[●]` on every RHP (FINDINGS, step 4)."""
    for check in (drhp.CheckId.UOP_SUMS_TO_NET_PROCEEDS, drhp.CheckId.UOP_PCTS_SUM_TO_100):
        assert drhp.CHECK_SPEC[check].computability is drhp.Computability.PROSPECTUS_ONLY


def test_offer_checks_are_conditional_not_always():
    """C4: three checks need priced inputs, or a GCP line to exist at all."""
    for check in (
        drhp.CheckId.ISSUE_SIZE_FRESH_PLUS_OFS,
        drhp.CheckId.OFS_TOTAL_EQUALS_SUM_OF_SELLING_SHAREHOLDERS,
        drhp.CheckId.GCP_WITHIN_REGULATORY_CAP,
    ):
        assert drhp.CHECK_SPEC[check].computability is drhp.Computability.CONDITIONAL


def test_only_genuinely_always_checks_survive():
    """C4 net: numeric ALWAYS checks shrink to the two that don't depend on pricing.

    `OFS_EXCLUDED_FROM_NET_PROCEEDS` stays ALWAYS because it is *assertional* (W4), and
    the prose statement is present in all three documents — including the pure-OFS one
    ("will not receive any proceeds").
    """
    always = {
        c for c, spec in drhp.CHECK_SPEC.items() if spec.computability is drhp.Computability.ALWAYS
    }
    assert always == {
        drhp.CheckId.SHAREHOLDING_PCTS_SUM_TO_100,
        drhp.CheckId.DEMAT_NOT_EXCEEDING_TOTAL,
        drhp.CheckId.OFS_EXCLUDED_FROM_NET_PROCEEDS,
        drhp.CheckId.CIN_MATCHES_INCORPORATION_YEAR,
        drhp.CheckId.CIN_MATCHES_REGISTERED_STATE,
    }


def test_all_three_check_classes_present():
    classes = {spec.check_class for spec in drhp.CHECK_SPEC.values()}
    assert classes == {
        drhp.CheckClass.NUMERIC,
        drhp.CheckClass.ASSERTIONAL,
        drhp.CheckClass.STRUCTURAL,
    }


def test_negative_figures_keep_their_literal():
    """FY2025 was a loss printed as (1,637.69). Sign loss must be detectable."""
    m = drhp.Money(
        value_crore=Decimal("-163.7690"),
        source_unit=drhp.SourceUnit.MILLION,
        source_value=Decimal("-1637.69"),
        source_repr="(1,637.69)",
    )
    assert m.value_crore < 0
    assert m.source_repr == "(1,637.69)"


def test_ceiling_is_not_a_point_value():
    """'Up to ₹16,000 million' is not ₹16,000 million."""
    m = drhp.Money(
        value_crore=Decimal("1600.0000"),
        source_unit=drhp.SourceUnit.MILLION,
        source_value=Decimal("16000.00"),
        qualifier=drhp.Qualifier.UPPER_BOUND,
    )
    assert m.qualifier is drhp.Qualifier.UPPER_BOUND


def test_four_parallel_channels_exist_and_are_independent():
    """A `[●]` is not a gap, and a caveat is neither."""
    x = drhp.DRHPExtraction()
    x.placeholders.append(drhp.Placeholder(pointer="/use_of_proceeds/net_proceeds_crore"))
    x.disclosure_gaps.append(
        drhp.DisclosureGap(pointer="/promoters/0/din", reason=drhp.GapReason.NOT_APPLICABLE)
    )
    x.caveats.append(
        drhp.Caveat(
            applies_to="/financials/years",
            kind=drhp.CaveatKind.NON_COMPARABLE_PERIODS,
            text="FY2023 not comparable: deconsolidation of JSW Cement FZC",
        )
    )
    x.evidence["/issuer/cin"] = drhp.Span(page=1, quote="U26957MH2006PLC160839")

    assert len(x.placeholders) == 1
    assert len(x.disclosure_gaps) == 1
    assert len(x.caveats) == 1
    assert len(x.evidence) == 1
    # and they never collide
    assert x.placeholders[0].pointer != x.disclosure_gaps[0].pointer


def test_use_of_proceeds_carries_project_cost_and_funding_split():
    """The 3.4x error v0 would have made (FINDINGS, step 4)."""
    item = drhp.UseOfProceedsItem(
        purpose="Part financing the cost of establishing a new integrated cement unit at Nagaur, Rajasthan",
        category=drhp.ProceedsCategory.CAPEX,
        total_project_cost=drhp.Money(value_crore=Decimal("2697.2500")),
        already_deployed=drhp.Money(value_crore=Decimal("1240.3580")),
        amount_from_proceeds=drhp.Money(value_crore=Decimal("800.0000")),
        amount_from_other_sources=[
            drhp.FundingSource(
                source="Project Loan", amount_crore=drhp.Money(value_crore=Decimal("656.8920"))
            )
        ],
    )
    assert item.total_project_cost.value_crore == Decimal("2697.2500")
    assert item.amount_from_proceeds.value_crore == Decimal("800.0000")
    assert item.amount_from_other_sources[0].amount_crore.value_crore == Decimal("656.8920")


def test_use_of_proceeds_has_no_proceeds_state():
    """C5: a 100%-OFS document receives no proceeds; fields are None, not ₹0."""
    uop = drhp.UseOfProceeds(proceeds_received=False)
    assert uop.proceeds_received is False
    assert uop.gross_proceeds_crore is None
    assert uop.net_proceeds_crore is None
    assert uop.offer_expenses_crore is None
    assert uop.items == []

    gap = drhp.DisclosureGap(
        pointer="/use_of_proceeds/net_proceeds_crore",
        reason=drhp.GapReason.NOT_APPLICABLE_TO_OFFER,
    )
    assert gap.reason is drhp.GapReason.NOT_APPLICABLE_TO_OFFER


def test_use_of_proceeds_item_money_fields_are_optional():
    """C5: an NBFC object states a purpose with no project cost, split or amount."""
    item = drhp.UseOfProceedsItem(
        purpose="Augmenting our capital base to meet future business requirements",
    )
    assert item.total_project_cost is None
    assert item.already_deployed is None
    assert item.amount_from_proceeds is None
    assert item.amount_from_other_sources == []


def test_deleted_fields_stay_deleted():
    """severity, subcategory, the invented RiskCategory and the v0.3 `is_quantified`
    boolean must not creep back (v0.4, G8)."""
    fields = set(drhp.RiskFactor.model_fields)
    assert "severity" not in fields
    assert "subcategory" not in fields
    assert "category" not in fields
    assert "is_quantified" not in fields
    assert not hasattr(drhp, "RiskCategory")
    assert "group_heading" in fields
    assert "subgroup_heading" in fields
    assert "quantification" in fields


def test_risk_group_heading_is_verbatim_and_optional():
    """C1: risk grouping is issuer-specific; capture the heading, don't impose one."""
    flat = drhp.RiskFactor(heading="Competition in the cement industry")
    assert flat.group_heading is None
    grouped = drhp.RiskFactor(
        group_heading="EXTERNAL RISK FACTORS", heading="Competition in the cement industry"
    )
    assert grouped.group_heading == "EXTERNAL RISK FACTORS"


def test_blank_token_inventory_documented():
    """N1: blank tokens are more than `[●]` — the enum names the observed forms."""
    assert {t for t in drhp.BlankToken} == {
        drhp.BlankToken.BULLET,
        drhp.BlankToken.SMALL_BULLET,
        drhp.BlankToken.DASH,
        drhp.BlankToken.NIL,
        drhp.BlankToken.NOT_APPLICABLE,
        drhp.BlankToken.ZERO,
    }
    p = drhp.Placeholder(pointer="/offer/price_band_low_rupees", token=drhp.BlankToken.SMALL_BULLET)
    assert p.token is drhp.BlankToken.SMALL_BULLET


def test_selling_shareholder_promoter_group():
    """N4: promoter_group selling shareholders are distinct from promoter individuals."""
    s = drhp.SellingShareholder(name="Chand Khurana", shareholder_type="promoter_group")
    assert s.shareholder_type == "promoter_group"


def test_pre_issue_share_counts_are_representable():
    """v0 dropped these; the reference RHP discloses 295,000,000 shares."""
    line = drhp.ShareholdingLine(
        holder_category="promoter", shares=196_006_985, pre_issue_pct=Decimal("66.44")
    )
    assert line.shares == 196_006_985


def test_offer_share_counts_are_representable():
    """C3: D2/D3 state share counts with ₹[●] amounts; a [●] count is None, not 0."""
    offer = drhp.Offer(
        fresh_issue_shares=10_453_575,
        offer_for_sale_shares=5_638_620,
        total_issue_shares=16_092_195,
    )
    assert offer.total_issue_shares == offer.fresh_issue_shares + offer.offer_for_sale_shares
    assert drhp.Offer().fresh_issue_shares is None
    assert drhp.Offer().offer_for_sale_shares is None
    assert drhp.Offer().total_issue_shares is None


def test_schema_is_emittable_for_grammar_generation():
    schema = drhp.DRHPExtraction.model_json_schema()
    assert "properties" in schema
    assert len(schema["properties"]) >= 20


# ---------------------------------------------------------------------------
# v0.4 — the ten verified gaps (docs/schema/v0.4/FINDINGS-v04.md)
# ---------------------------------------------------------------------------


def test_source_unit_is_currency_agnostic_scale():
    """G2: `SourceUnit` is now a scale; the ISO code lives on `Money.currency`."""
    assert {u for u in drhp.SourceUnit} == {
        drhp.SourceUnit.WHOLE,
        drhp.SourceUnit.LAKH,
        drhp.SourceUnit.MILLION,
        drhp.SourceUnit.CRORE,
        drhp.SourceUnit.BILLION,  # added in v0.8 (H19): HDFC Life prints PVNBP in INR billion
        drhp.SourceUnit.UNKNOWN,
    }
    # the INR-specific members from v0.3 must not survive
    assert not hasattr(drhp.SourceUnit, "RUPEES")


def test_foreign_currency_money_is_preserved_not_converted():
    """G2: AED 5.97 million keeps its currency and scale; value_crore stays None."""
    m = drhp.Money(
        currency="AED",
        source_unit=drhp.SourceUnit.MILLION,
        source_value=Decimal("5.97"),
        source_repr="AED 5.97 million",
    )
    assert m.currency == "AED"
    assert m.source_unit is drhp.SourceUnit.MILLION
    assert m.source_value == Decimal("5.97")
    assert m.value_crore is None  # never invent an exchange rate


def test_cross_currency_conversion_is_rejected():
    """G2: a Money with a foreign currency must not carry an INR-canonical value."""
    with pytest.raises(ValidationError):
        drhp.Money(currency="AED", value_crore=Decimal("1.0"))


def test_inr_money_still_accepts_value_crore():
    """G2: the INR path is unchanged in spirit."""
    m = drhp.Money(
        currency="INR",
        value_crore=Decimal("10.3800"),
        source_unit=drhp.SourceUnit.MILLION,
        source_value=Decimal("103.80"),
    )
    assert m.value_crore == Decimal("10.3800")
    assert m.currency == "INR"


def test_risk_factor_two_level_group_heading():
    """G1: INTERNAL RISKS -> Risks Related to Our Business -> numbered item."""
    r = drhp.RiskFactor(
        group_heading="INTERNAL RISKS",
        subgroup_heading="Risks Related to Our Business",
        heading="1. We may be unable to implement our growth strategies",
    )
    assert r.group_heading == "INTERNAL RISKS"
    assert r.subgroup_heading == "Risks Related to Our Business"
    # flat documents keep the sub-level absent
    assert drhp.RiskFactor(heading="Competition in the cement industry").subgroup_heading is None


def test_risk_heading_accepts_long_printed_heading():
    """G9: a real heading measured 430 chars; the cap is now 1000."""
    long_heading = (
        "Our Company is currently not in possession of certain of its secretarial records "
        "and filings for the period since its incorporation until 2010. There have also "
        "been inadvertent discrepancies in relation to certain secretarial records and "
        "filings by our Company. Accordingly, we cannot assure you that our Company will "
        "not be subject to any action, including monetary penalties, by the relevant "
        "regulatory authority in this regard."
    )
    assert 400 < len(long_heading) <= 1000
    assert drhp.RiskFactor(heading=long_heading).heading == long_heading


def test_risk_quantification_holds_the_number():
    """G8: a quantified risk stores its number, not just a boolean."""
    r = drhp.RiskFactor(
        heading="9. Following the listing ... our Promoters will collectively control ...",
        quantification=[
            drhp.RiskQuantification(
                subject="promoter post-offer shareholding",
                value=Decimal("81.30"),
                unit="pct",
                qualifier=drhp.Qualifier.APPROXIMATE,
            )
        ],
    )
    assert r.quantification[0].value == Decimal("81.30")
    assert r.quantification[0].qualifier is drhp.Qualifier.APPROXIMATE
    # unquantified risks carry an empty list, not a False boolean
    assert drhp.RiskFactor(heading="plain risk").quantification == []


def test_risk_factor_has_body_for_enumerated_detail():
    """G10: enumerated detail lives in `body`, not `summary`."""
    r = drhp.RiskFactor(
        heading="9. ...",
        summary="promoter control risk",
        body="... each of HDFC and Standard Life Mauritius shall have the right to: "
        "(i) nominate one Director ... (ii) nominate up to two Directors ...",
    )
    assert "(i)" in r.body
    assert r.summary == "promoter control risk"


def test_financial_year_statement_kind():
    """G3: an insurer files two primaries per period."""
    revenue = drhp.FinancialYear(
        fiscal_year="FY2017", statement_kind=drhp.StatementKind.REVENUE_ACCOUNT
    )
    pnl = drhp.FinancialYear(
        fiscal_year="FY2017", statement_kind=drhp.StatementKind.PROFIT_AND_LOSS
    )
    assert revenue.statement_kind is drhp.StatementKind.REVENUE_ACCOUNT
    assert pnl.statement_kind is drhp.StatementKind.PROFIT_AND_LOSS
    # ordinary company defaults to a single P&L
    assert drhp.FinancialYear().statement_kind is drhp.StatementKind.PROFIT_AND_LOSS


def test_financials_carries_consolidation_basis_and_commitments():
    """G4 + G5: one block per consolidation scope, with capital commitments."""
    block = drhp.Financials(
        consolidation_basis=drhp.ConsolidationBasis.CONSOLIDATED,
        capital_commitments_crore=drhp.Money(value_crore=Decimal("0.0000")),
        capital_commitments_note="amount not separately disclosed as it cannot be ascertained",
    )
    assert block.consolidation_basis is drhp.ConsolidationBasis.CONSOLIDATED
    assert block.capital_commitments_note != ""
    # the root holds a list, so a dual-basis company can store both
    x = drhp.DRHPExtraction()
    x.financials.append(drhp.Financials(consolidation_basis=drhp.ConsolidationBasis.CONSOLIDATED))
    x.financials.append(drhp.Financials(consolidation_basis=drhp.ConsolidationBasis.STANDALONE))
    assert [f.consolidation_basis for f in x.financials] == [
        drhp.ConsolidationBasis.CONSOLIDATED,
        drhp.ConsolidationBasis.STANDALONE,
    ]


def test_borrowings_split_secured_unsecured():
    """G6: secured and unsecured borrowings are separate fields."""
    year = drhp.FinancialYear(
        total_borrowings_crore=drhp.Money(value_crore=Decimal("100.0000")),
        secured_borrowings_crore=drhp.Money(value_crore=Decimal("60.0000")),
        unsecured_borrowings_crore=drhp.Money(value_crore=Decimal("40.0000")),
    )
    assert year.secured_borrowings_crore.value_crore == Decimal("60.0000")
    assert year.unsecured_borrowings_crore.value_crore == Decimal("40.0000")


def test_litigation_affects_has_subsidiary():
    """G7: `affects` is a closed enum with `subsidiary`."""
    case = drhp.LitigationCase(affects=drhp.LitigationAffects.SUBSIDIARY)
    assert case.affects is drhp.LitigationAffects.SUBSIDIARY
    assert {a for a in drhp.LitigationAffects} == {
        drhp.LitigationAffects.ISSUER,
        drhp.LitigationAffects.PROMOTER,
        drhp.LitigationAffects.DIRECTOR,
        drhp.LitigationAffects.GROUP_COMPANY,
        drhp.LitigationAffects.SUBSIDIARY,
        drhp.LitigationAffects.OTHER,
    }


# ---------------------------------------------------------------------------
# v0.5 — the six verified gaps (docs/schema/v0.5/FINDINGS-v05.md)
# ---------------------------------------------------------------------------


def test_funding_source_separates_sanction_from_drawn():
    """H1: Abhishek Mills p51 — loan component Rs.14,990 lacs vs sanctions Rs.21,200 lacs."""
    fs = drhp.FundingSource(
        source="Rupee term loans for the Expansion Project",
        amount_crore=drhp.Money(value_crore=Decimal("1499.0000")),
        sanctioned_crore=drhp.Money(value_crore=Decimal("2120.0000")),
        lender="nine banks",
    )
    assert fs.amount_crore.value_crore == Decimal("1499.0000")
    assert fs.sanctioned_crore.value_crore == Decimal("2120.0000")
    assert fs.amount_crore.value_crore != fs.sanctioned_crore.value_crore
    # a filing that states one figure leaves the sanction empty, not zero
    assert drhp.FundingSource().sanctioned_crore.value_crore is None


def test_use_of_proceeds_item_carries_cost_heads():
    """H2: capex printed by head must not collapse into one total."""
    item = drhp.UseOfProceedsItem(
        purpose="Part fund the Expansion Project",
        total_project_cost=drhp.Money(value_crore=Decimal("2187.8000")),
        cost_heads=[
            drhp.CostHead(
                head="Building", amount_crore=drhp.Money(value_crore=Decimal("252.5000"))
            ),
            drhp.CostHead(
                head="Plant & machinery",
                amount_crore=drhp.Money(value_crore=Decimal("1346.6000")),
                note="imported 12,289 / indigenous 911 lacs",
            ),
            drhp.CostHead(
                head="Sampling unit and marketing office",
                amount_crore=drhp.Money(value_crore=Decimal("25.0000")),
            ),
        ],
    )
    assert len(item.cost_heads) == 3
    assert item.cost_heads[1].head == "Plant & machinery"
    assert "imported" in item.cost_heads[1].note
    # absent breakdown is an empty list, never a fabricated single head
    assert drhp.UseOfProceedsItem().cost_heads == []


def test_intermediaries_record_express_negatives():
    """H3: Abhishek Mills p30 states a monitoring agency AND that grading/trustees do not apply."""
    i = drhp.Intermediaries(
        monitoring_agency="UTI Bank Limited",
        ipo_grading="Not opted for grading of this Issue",
        trustees="Not required - Equity Shares",
    )
    assert i.monitoring_agency == "UTI Bank Limited"
    assert i.ipo_grading != ""
    assert i.trustees != ""


def test_offer_models_pre_ipo_placement():
    """H4: SAEL p2 — a contingent ceiling that conditionally reduces the Fresh Issue."""
    o = drhp.Offer(
        pre_ipo_placement_crore=drhp.Money(value_crore=Decimal("750.0000")),
        pre_ipo_placement_max_pct_of_fresh_issue=Decimal("20"),
        pre_ipo_placement_reduces_fresh_issue=True,
    )
    assert o.pre_ipo_placement_crore.value_crore == Decimal("750.0000")
    assert o.pre_ipo_placement_max_pct_of_fresh_issue == Decimal("20")
    assert o.pre_ipo_placement_reduces_fresh_issue is True
    # absent by default: most filings mention no pre-IPO placement
    assert drhp.Offer().pre_ipo_placement_crore is None
    assert drhp.Offer().pre_ipo_placement_reduces_fresh_issue is False


def test_financial_year_carries_period_auditor():
    """H5: HDFC Life p317 — joint auditors differ by period inside one restated block."""
    fy = drhp.FinancialYear(
        fiscal_year="FY2016",
        auditor="Price Waterhouse Chartered Accountants LLP along with Haribhakti & Co. LLP",
    )
    assert "Haribhakti" in fy.auditor
    assert drhp.FinancialYear().auditor == ""


def test_auditor_other_matters_are_not_qualifications():
    """H6: HDFC Life p320 — an unmodified report can still carry Other Matter paragraphs."""
    f = drhp.Financials(
        auditor="S.R. Batliboi & Co.",
        auditor_qualifications=[],
        auditor_other_matters=[
            "Actuarial valuation of liabilities is the responsibility of the Appointed Actuary"
        ],
        auditor_reliance_on_other_auditors=True,
    )
    assert f.auditor_qualifications == []
    assert len(f.auditor_other_matters) == 1
    assert f.auditor_reliance_on_other_auditors is True
    # the two lists are distinct channels and must not be conflated
    assert f.auditor_other_matters != f.auditor_qualifications


def test_v05_still_forbids_extra_keys():
    """extra='forbid' must hold on the new models too (constrained decoding)."""
    import pytest
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        drhp.CostHead(head="Building", unexpected_field=1)  # type: ignore[call-arg]


# ---------------------------------------------------------------------------
# v0.6 — the five changes the D28 gate forced (docs/p3/GATE-verdict-2026-11-29.md)
# ---------------------------------------------------------------------------


def test_green_shoe_option_is_modelled():
    """H7: Sahara p59 — 'the Loaned Shares shall not exceed 15% of the Issue size'."""
    o = drhp.Offer(
        green_shoe_option=True,
        green_shoe_max_pct_of_issue_size=Decimal("15"),
        green_shoe_stabilising_agent="JM Financial",
        green_shoe_share_lender="Mr. Subrata Roy Sahara",
        green_shoe_window_days=30,
        green_shoe_adds_to_gross_proceeds=True,
    )
    assert o.green_shoe_option is True
    assert o.green_shoe_max_pct_of_issue_size == Decimal("15")
    assert o.green_shoe_window_days == 30
    assert o.green_shoe_adds_to_gross_proceeds is True
    # absent by default, and never conflated with the (opposite-direction) pre-IPO placement
    assert drhp.Offer().green_shoe_option is False
    assert drhp.Offer().pre_ipo_placement_reduces_fresh_issue is False


def test_already_deployed_breakdown_and_funding():
    """H8: Sahara p91 — two printed components, funded from internal accruals."""
    item = drhp.UseOfProceedsItem(
        already_deployed=drhp.Money(value_crore=Decimal("837.7631")),
        already_deployed_breakdown=[
            drhp.CostHead(
                head="acquisition of land/development rights",
                amount_crore=drhp.Money(value_crore=Decimal("139.3774")),
            ),
            drhp.CostHead(
                head="development and construction costs",
                amount_crore=drhp.Money(value_crore=Decimal("698.3857")),
            ),
        ],
        already_deployed_funding=[drhp.FundingSource(source="internal accruals")],
    )
    assert len(item.already_deployed_breakdown) == 2
    assert item.already_deployed_funding[0].source == "internal accruals"


def test_pre_ipo_placement_allottees():
    """H9: TVS p85 — three named CPPS allottees with counts and amounts."""
    a = drhp.PlacementAllottee(
        name="Allanzers Fin Net Private Limited",
        instrument_class="Series E CPPS",
        securities_count=2_777_778,
        amount_crore=drhp.Money(value_crore=Decimal("50.0000")),
    )
    o = drhp.Offer(
        pre_ipo_placement_crore=drhp.Money(value_crore=Decimal("1000.0000")),
        pre_ipo_placement_allottees=[a],
    )
    assert o.pre_ipo_placement_allottees[0].securities_count == 2_777_778
    assert o.pre_ipo_placement_allottees[0].instrument_class == "Series E CPPS"
    # a filing that states only a ceiling leaves the list empty
    assert drhp.Offer().pre_ipo_placement_allottees == []


def test_stated_percentage_caps_are_data_not_constants():
    """H10: Coffee Day 25%; Pine Labs 35% combined / 25% each. The cap is not a constant."""
    item = drhp.UseOfProceedsItem(stated_max_pct_of_proceeds=Decimal("25"))
    uop = drhp.UseOfProceeds(
        items=[item], stated_combined_cap_pct=Decimal("35"), stated_cap_basis="gross_proceeds"
    )
    assert uop.items[0].stated_max_pct_of_proceeds == Decimal("25")
    assert uop.stated_combined_cap_pct == Decimal("35")
    assert uop.stated_cap_basis == "gross_proceeds"
    # the check still exists and is still conditional — it just now has inputs
    assert drhp.CHECK_SPEC[drhp.CheckId.GCP_WITHIN_REGULATORY_CAP].computability is (
        drhp.Computability.CONDITIONAL
    )


def test_promoter_cost_of_acquisition():
    """H11: TVS p83 — disclosed for promoters and selling shareholders side by side."""
    p = drhp.Promoter(name="A Promoter", cost_of_acquisition_per_share_rupees=Decimal("12.5000"))
    s = drhp.SellingShareholder(name="A Seller", waca_per_share_rupees=Decimal("8.7500"))
    assert p.cost_of_acquisition_per_share_rupees == Decimal("12.5000")
    assert s.waca_per_share_rupees == Decimal("8.7500")
    assert drhp.Promoter().cost_of_acquisition_per_share_rupees is None


def test_rejected_gate_candidate_left_out():
    """Hathway p71 (issue-expense apportionment) was rejected as caveat-sufficient.

    The rejection must stay a rejection: no expense-bearer model was added.
    """
    assert "expense_bearer" not in drhp.Offer.model_fields
    assert "expense_apportionment" not in drhp.Offer.model_fields
    # the caveat channel is the documented home for it
    c = drhp.Caveat(
        applies_to="/offer/offer_expenses_crore",
        kind=drhp.CaveatKind.OTHER,
        text="Certain issue expenses are shared with selling shareholders pro rata; all others "
        "are borne by the Company.",
    )
    assert c.applies_to == "/offer/offer_expenses_crore"


# ---------------------------------------------------------------------------
# v0.7 — the pre-issue capital account (docs/p3/GATE-verdict-2-2026-11-29.md themes A-F)
# ---------------------------------------------------------------------------


def test_preference_class_separates_outstanding_from_conversion():
    """H12: TVS p165 — 3,153,220 Series D CCPS convert into a MAXIMUM of 7,097,626 shares.

    The ratio is not 1:1, so one field would conflate two printed numbers.
    """
    p = drhp.PreferenceShareClass(
        class_name="Series D CCPS",
        shares_outstanding=3_153_220,
        converts_into_equity_shares=7_097_626,
        conversion_trigger="prior to filing of the RHP with the RoC",
        is_compulsorily_convertible=True,
    )
    assert p.shares_outstanding != p.converts_into_equity_shares
    assert p.converts_into_equity_shares == 7_097_626
    assert drhp.CapitalStructure().preference_shares == []


def test_lock_ins_carry_counts_period_and_basis():
    """H13: IRCON p107 — 18,810,315 shares, 20% of post-Offer capital, three years."""
    li = drhp.LockIn(
        holder_category="promoter",
        shares=18_810_315,
        pct_of_post_offer_capital=Decimal("20"),
        period_months=36,
        basis="post-Offer capital",
    )
    assert li.shares == 18_810_315
    assert li.period_months == 36
    cs = drhp.CapitalStructure(lock_ins=[li])
    assert len(cs.lock_ins) == 1


def test_authorised_capital_history_is_dated_and_split_by_class():
    """H14: BPTP p82 — dated resolution, Rs.3,250m = 325,000,000 equity + Rs.250m preference."""
    ch = drhp.AuthorisedCapitalChange(
        resolution_date=date(2007, 7, 30),
        amount_crore=drhp.Money(value_crore=Decimal("325.0000")),
        equity_shares=325_000_000,
        preference_amount_crore=drhp.Money(value_crore=Decimal("25.0000")),
    )
    assert ch.equity_shares == 325_000_000
    assert ch.preference_amount_crore.value_crore == Decimal("25.0000")


def test_share_premium_keeps_the_printed_rupee_figure():
    """H14: GMR p87 — Rs.20,397,913,861.50 does not fit in 4 dp of a crore.

    The canonical crore rounds; `source_value` must keep the exact printed figure. Recorded
    rather than silently tolerated (v0.7 change log, 'RECORDED, NOT CHANGED').
    """
    m = drhp.Money(
        value_crore=Decimal("2039.7914"),
        source_unit=drhp.SourceUnit.WHOLE,
        source_value=Decimal("20397913861.50"),
        source_repr="20,397,913,861.50",
    )
    assert m.source_value == Decimal("20397913861.50")
    assert m.value_crore == Decimal("2039.7914")


def test_esop_pool_counts():
    """H15: Tata Capital p83 — granted / lapsed / vested-not-exercised / exercised."""
    e = drhp.EsopPool(
        options_granted=73_106_031,
        options_lapsed_forfeited=14_010_817,
        options_vested_not_exercised=4_721_548,
        options_exercised=44_266_193,
    )
    assert e.options_granted == 73_106_031
    assert drhp.CapitalStructure().esop is None


def test_pledges_carry_count_and_pledgee():
    """H16: TVS p125 — absolute counts per promoter, named pledgee."""
    p = drhp.Promoter(
        name="T.S. Rajam Rubbers Private Limited",
        pledges=[drhp.Pledge(shares=43_213_408, pledgee="Vistra ITCL (India) Limited")],
    )
    assert p.pledges[0].shares == 43_213_408
    assert p.pledges[0].pledgee == "Vistra ITCL (India) Limited"
    # the percentage field survives for filings that state only a total
    assert drhp.Promoter().shares_pledged_pct is None


def test_offer_allocation_is_a_list_not_fixed_fields():
    """H17: IRCON p112/p103 — category splits and an employee reservation portion."""
    o = drhp.Offer(
        employee_reservation_shares=500_000,
        allocations=[
            drhp.OfferAllocation(
                category="qib", pct_of_net_offer=Decimal("50"), note="5% of the QIB portion to MFs"
            ),
            drhp.OfferAllocation(category="nii", pct_of_net_offer=Decimal("15")),
            drhp.OfferAllocation(category="retail", pct_of_net_offer=Decimal("35")),
        ],
    )
    assert len(o.allocations) == 3
    assert o.employee_reservation_shares == 500_000
    assert {a.category for a in o.allocations} == {"qib", "nii", "retail"}
    # no reservation is None, not 0 — absent != zero
    assert drhp.Offer().employee_reservation_shares is None


# ---------------------------------------------------------------------------
# v0.8 — re-gate themes G-L (docs/schema/v0.8/FINDINGS-v08.md)
# ---------------------------------------------------------------------------


def test_billion_is_a_printed_unit():
    """H19: HDFC Life p574 — 'INR 162 billion'. Without this the scale becomes `unknown`."""
    assert drhp.SourceUnit.BILLION.value == "billion"
    m = drhp.Money(
        value_crore=Decimal("16200.0000"),
        source_unit=drhp.SourceUnit.BILLION,
        source_value=Decimal("162"),
        source_repr="INR 162 billion",
    )
    assert m.source_unit is drhp.SourceUnit.BILLION
    assert m.value_crore == Decimal("16200.0000")


def test_financial_year_measurement_detail():
    """H18: GMR p65 capital WIP; Hathway p372 depreciation across three years."""
    fy = drhp.FinancialYear(
        capital_work_in_progress_crore=drhp.Money(value_crore=Decimal("1500.0000")),
        intangible_assets_under_development_crore=drhp.Money(value_crore=Decimal("75.0000")),
        depreciation_and_amortisation_crore=drhp.Money(
            value_crore=Decimal("95.6210"),
            source_unit=drhp.SourceUnit.MILLION,
            source_value=Decimal("956.21"),
        ),
    )
    assert fy.capital_work_in_progress_crore.value_crore == Decimal("1500.0000")
    assert fy.depreciation_and_amortisation_crore.source_unit is drhp.SourceUnit.MILLION


def test_litigation_case_holds_three_printed_amounts():
    """H20: Sahara p668 — original demand, reduced demand, paid under protest."""
    c = drhp.LitigationCase(
        case_type="tax",
        amount_crore=drhp.Money(value_crore=Decimal("1.2919")),
        amount_demanded_crore=drhp.Money(value_crore=Decimal("542.3416")),
        amount_reduced_crore=drhp.Money(value_crore=Decimal("1.2919")),
        amount_paid_under_protest_crore=drhp.Money(value_crore=Decimal("0.3000")),
    )
    assert c.amount_demanded_crore.value_crore == Decimal("542.3416")
    assert c.amount_reduced_crore.value_crore != c.amount_demanded_crore.value_crore
    assert c.amount_paid_under_protest_crore.value_crore == Decimal("0.3000")


def test_share_counts_carry_a_qualifier():
    """H21: Nuziveedu p138 — 'up to 11,869,466 Equity Shares'. A ceiling is not a point value."""
    o = drhp.Offer(
        offer_for_sale_shares=11_869_466,
        offer_for_sale_shares_qualifier=drhp.Qualifier.UPPER_BOUND,
    )
    assert o.offer_for_sale_shares_qualifier is drhp.Qualifier.UPPER_BOUND
    # default stays exact, so existing payloads keep their meaning
    assert drhp.Offer().offer_for_sale_shares_qualifier is drhp.Qualifier.EXACT


def test_materiality_basis_is_a_field_not_a_field_name():
    """H23 correction: five documents disagree on the denominator, so `basis` must be data.

    v0.8.0 shipped `litigation_materiality_threshold_pct_of_revenue`, built from IRCON alone.
    Metropolis uses 2% of consolidated PAT; SAEL/Tata/Tolins use 5% of average absolute PAT.
    Writing those into a field named `..._of_revenue` would mislabel the denominator.
    """
    f = drhp.Financials(
        materiality_policies=[
            drhp.MaterialityPolicy(
                scope="litigation",
                basis="pat",
                pct=Decimal("2"),  # Metropolis p515
            ),
            drhp.MaterialityPolicy(
                scope="litigation",
                basis="average_absolute_pat",
                pct=Decimal("5"),
                amount_crore=drhp.Money(value_crore=Decimal("165.4600")),
                lookback="last three restated consolidated statements",  # Tata p632
            ),
            drhp.MaterialityPolicy(
                scope="creditors",
                basis="trade_payables",
                pct=Decimal("5"),  # SAEL p659
            ),
        ],
        dues_to_creditors_crore=drhp.Money(value_crore=Decimal("507.8180")),
        material_creditors_count=12,
    )
    assert [p.basis for p in f.materiality_policies] == [
        "pat",
        "average_absolute_pat",
        "trade_payables",
    ]
    assert {p.scope for p in f.materiality_policies} == {"litigation", "creditors"}
    # the wrong v0.8.0 fields must not survive
    assert "litigation_materiality_threshold_pct_of_revenue" not in drhp.Financials.model_fields
    assert "material_creditor_threshold_crore" not in drhp.Financials.model_fields


def test_the_four_rejected_candidates_stay_rejected():
    """Themes G-L: four candidates were rejected as caveat-representable.

    If any of these grows a field, the rejection was silently reversed and the next
    gate will report it as new.
    """
    fin = set(drhp.Financials.model_fields)
    assert "wilful_defaulter_declaration" not in fin  # (a) express negative
    assert "dividends_declared" not in fin  # (b) qualitative negative
    uop = set(drhp.UseOfProceeds.model_fields)
    assert "pending_deployment_instruments" not in uop  # (c) boilerplate prose
    assert "material_developments_statement" not in fin  # (d) boilerplate


# ---------------------------------------------------------------------------
# v0.9 — the 3-document rule applied (docs/schema/v0.9/FINDINGS-v09.md)
# ---------------------------------------------------------------------------


def test_combined_cwip_does_not_force_an_invented_split():
    """H18b: GMR p65 prints ONE combined CWIP + intangibles-under-development balance."""
    fy = drhp.FinancialYear(
        capital_work_in_progress_and_intangibles_combined_crore=drhp.Money(
            value_crore=Decimal("2500.0000")
        )
    )
    assert fy.capital_work_in_progress_and_intangibles_combined_crore.value_crore == (
        Decimal("2500.0000")
    )
    # and the split form still works for filings that print them apart
    fy2 = drhp.FinancialYear(
        capital_work_in_progress_crore=drhp.Money(value_crore=Decimal("1500.0000")),
        intangible_assets_under_development_crore=drhp.Money(value_crore=Decimal("75.0000")),
    )
    assert fy2.capital_work_in_progress_and_intangibles_combined_crore.value_crore is None


def test_segment_revenue_is_a_list():
    """H25: Aster p456, Brainbees p185, Metropolis p145 — three verified splits."""
    fy = drhp.FinancialYear(
        revenue_by_segment=[
            drhp.SegmentRevenue(
                segment_name="International",
                amount_crore=drhp.Money(value_crore=Decimal("120")),
                basis="geography",
            ),
            drhp.SegmentRevenue(
                segment_name="India",
                amount_crore=drhp.Money(value_crore=Decimal("1267")),
                basis="geography",
            ),
        ]
    )
    assert len(fy.revenue_by_segment) == 2
    assert fy.revenue_by_segment[0].basis == "geography"


def test_lock_in_period_can_be_days():
    """H26: anchor lock-ins are 30 or 90 days — Aster p102, Sahara p84, Tata p133."""
    li = drhp.LockIn(holder_category="anchor_investor", period_days=90)
    assert li.period_days == 90
    assert li.period_months is None


def test_convertible_debentures_are_not_preference_shares():
    """H24: Coffee Day p100, SAEL p1, Emaar p21. A CCD is a debenture that converts."""
    ccd = drhp.ConvertibleDebentureClass(
        units=27_160_000,
        face_value_rupees=Decimal("100"),
        holder="KKR Mauritius PE Investments II Limited",
    )
    cs = drhp.CapitalStructure(convertible_debentures=[ccd])
    assert cs.convertible_debentures[0].units == 27_160_000
    assert cs.preference_shares == []  # distinct channels
    assert drhp.CapitalStructure().convertible_debentures == []


def test_offer_expense_allocation_is_structured():
    """H27: the offer-expenses rule is data, not prose (8 docs, 2009-2025).

    Adjudicated 2026-11-30 — reverses the gate-1 rejection. See
    docs/p3/FINDINGS-offer-expenses-adjudication-2026-11-30.md.
    """
    alloc = drhp.OfferExpenseAllocation(
        bearer=drhp.OfferExpenseBearer.SHARED,
        basis="pro rata to the shares issued in the Fresh Issue and sold in the Offer for Sale",
        carve_outs=[
            drhp.OfferExpenseCarveOut(head="listing fees", borne_by=drhp.OfferExpenseBearer.COMPANY),
        ],
        reimbursement="paid by the Company in the first instance and reimbursed by the Selling Shareholders",
    )
    offer = drhp.Offer(expense_allocation=alloc)
    assert offer.expense_allocation.bearer is drhp.OfferExpenseBearer.SHARED
    assert offer.expense_allocation.carve_outs[0].borne_by is drhp.OfferExpenseBearer.COMPANY
    assert drhp.Offer().expense_allocation is None  # optional; absent when no rule is stated


def test_offer_expense_bearer_covers_observed_parties():
    """H27: every observed bearer is representable — company, SS, shared, BRLMs."""
    assert {b.value for b in drhp.OfferExpenseBearer} == {
        "company",
        "selling_shareholders",
        "shared",
        "brlms",
        "other",
    }


def test_issued_capital_history_is_distinct_from_authorised():
    """H28: issued/paid-up capital events (allotment, buy-back, bonus, sub-division).

    Four docs: HDB p35, HDFC Life p111, IRCON p105, Metropolis p94.
    """
    ev = drhp.ShareCapitalEvent(
        event_type=drhp.ShareCapitalEventType.SUB_DIVISION,
        event_date=date(2018, 9, 20),
        shares=10_035_736,
        face_value_rupees=Decimal("10"),
        ratio="10 to 2",
        shares_after=50_178_680,
    )
    cs = drhp.CapitalStructure(issued_capital_history=[ev])
    assert cs.issued_capital_history[0].shares_after == 50_178_680
    assert cs.authorised_capital_history == []  # distinct channels
    assert drhp.CapitalStructure().issued_capital_history == []


def test_debt_repayment_loan_separates_outstanding_from_proceeds():
    """H29: a debt-repayment object prints the outstanding principal separately from the part
    paid from Net Proceeds (BPTP p99: Rs.3,250m of Rs.7,716.11m)."""
    uop = drhp.UseOfProceedsItem(
        amount_from_proceeds=drhp.Money(value_crore=Decimal("3250")),
        outstanding_principal_crore=drhp.Money(value_crore=Decimal("7716.11")),
        outstanding_as_of=date(2009, 12, 2),
        debt_repayment_loans=[
            drhp.DebtRepaymentLoan(
                lender="LIC", outstanding_crore=drhp.Money(value_crore=Decimal("5000"))
            ),
        ],
    )
    assert uop.amount_from_proceeds.value_crore == Decimal("3250")
    assert uop.outstanding_principal_crore.value_crore == Decimal("7716.11")
    assert uop.debt_repayment_loans[0].lender == "LIC"


def test_below_the_bar_candidates_stay_out():
    """v0.9 recorded five candidates as below the 3-document bar. They must not creep in.

    If any appears, either the bar was waived silently or a single document drove a field again.
    """
    lit = set(drhp.LitigationCase.model_fields)
    assert "affects_parties" not in lit  # 1 verified instance (GMR)
    cs = set(drhp.CapitalStructure.model_fields)
    assert "preference_shareholder_count" not in cs  # 1 instance (Brainbees)
    offer = set(drhp.Offer.model_fields)
    assert "rights_issue_crore" not in offer  # 1 instance (Tata) - gate-2 theme G
    assert "consolidation_eliminated" not in set(
        drhp.RelatedPartyTransaction.model_fields
    )  # 1 instance (TVS)
