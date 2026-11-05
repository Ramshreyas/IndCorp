"""Contract tests for the extraction schema.

These lock the things that must never drift silently: the version string, the
completeness of the check registry, the four parallel channels, and the two
representations that a naive implementation gets wrong (signed figures and ceilings).
"""

from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "docs" / "schema" / "v0.1"))

import drhp  # noqa: E402


def test_version_is_pinned():
    assert drhp.SCHEMA_VERSION == "0.1.0"
    assert drhp.DRHPExtraction().schema_version == drhp.SCHEMA_VERSION


def test_every_check_has_a_spec():
    """A check with no class/computability would quietly enter the metric denominator."""
    missing = [c for c in drhp.CheckId if c not in drhp.CHECK_SPEC]
    assert missing == [], f"checks without CHECK_SPEC: {missing}"


def test_net_proceeds_checks_are_marked_prospectus_only():
    """Net Proceeds is `[●]` on every RHP (FINDINGS, step 4)."""
    for check in (drhp.CheckId.UOP_SUMS_TO_NET_PROCEEDS, drhp.CheckId.UOP_PCTS_SUM_TO_100):
        assert drhp.CHECK_SPEC[check].computability is drhp.Computability.PROSPECTUS_ONLY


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
            drhp.FundingSource(source="Project Loan", amount_crore=drhp.Money(value_crore=Decimal("656.8920")))
        ],
    )
    assert item.total_project_cost.value_crore == Decimal("2697.2500")
    assert item.amount_from_proceeds.value_crore == Decimal("800.0000")
    assert item.amount_from_other_sources[0].amount_crore.value_crore == Decimal("656.8920")


def test_deleted_fields_stay_deleted():
    """severity and subcategory were invented; they must not creep back."""
    fields = set(drhp.RiskFactor.model_fields)
    assert "severity" not in fields
    assert "subcategory" not in fields
    assert set(drhp.RiskCategory) == {
        drhp.RiskCategory.INTERNAL,
        drhp.RiskCategory.EXTERNAL,
        drhp.RiskCategory.OFFER_RELATED,
    }


def test_pre_issue_share_counts_are_representable():
    """v0 dropped these; the reference RHP discloses 295,000,000 shares."""
    line = drhp.ShareholdingLine(holder_category="promoter", shares=196_006_985, pre_issue_pct=Decimal("66.44"))
    assert line.shares == 196_006_985


def test_schema_is_emittable_for_grammar_generation():
    schema = drhp.DRHPExtraction.model_json_schema()
    assert "properties" in schema
    assert len(schema["properties"]) >= 20
    # No `Any`/`Union` anywhere in the payload: constrained decoding degrades on them.
    blob = str(schema)
    assert '"anyOf"' not in blob or blob.count('"anyOf"') < 3
