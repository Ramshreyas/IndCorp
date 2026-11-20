"""Contract tests for the extraction schema.

These lock the things that must never drift silently: the version string, the
completeness of the check registry, the four parallel channels, the blank-token
inventory, and the two representations that a naive implementation gets wrong (signed
figures and ceilings).
"""

from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "docs" / "schema" / "v0.3"))

import drhp  # noqa: E402


def test_version_is_pinned():
    assert drhp.SCHEMA_VERSION == "0.3.0"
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
    """severity, subcategory and the invented RiskCategory must not creep back."""
    fields = set(drhp.RiskFactor.model_fields)
    assert "severity" not in fields
    assert "subcategory" not in fields
    assert "category" not in fields
    assert not hasattr(drhp, "RiskCategory")
    assert "group_heading" in fields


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
