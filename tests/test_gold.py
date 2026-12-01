"""Gold-set contract tests — the save gate must reject malformed or version-drifted labels."""

from __future__ import annotations

from decimal import Decimal

from indcorp.eval import gold
from indcorp.eval.gold import DRHPExtraction, GoldLabel
from indcorp.eval.gold import _schema as S


def test_gold_contract_pins_the_current_schema():
    assert gold.SCHEMA_VERSION == gold.GOLD_SCHEMA_VERSION == "0.11.0"


def test_valid_label_passes():
    extraction = DRHPExtraction(
        offer=S.Offer(
            total_issue_crore=S.Money(value_crore=Decimal("100")),
        ),
        evidence={"/offer/total_issue_crore": S.Span(page=1, quote="total issue size")},
    )
    label = GoldLabel(doc_id="x", annotator="human-1", extraction=extraction)
    ok, errors, missing = gold.validate_gold_label(label)
    assert ok is True, errors
    assert errors == []
    assert missing == []


def test_wrong_schema_version_is_rejected():
    extraction = DRHPExtraction()
    label = GoldLabel(doc_id="x", schema_version="0.9.0", extraction=extraction)
    ok, errors, _ = gold.validate_gold_label(label)
    assert ok is False
    assert any("schema_version" in e for e in errors)


def test_missing_evidence_reports_only_extracted_leaves():
    # Populated Money -> must be evidenced; everything else is default and ignored.
    extraction = DRHPExtraction(
        offer=S.Offer(total_issue_crore=S.Money(value_crore=Decimal("100")))
    )
    missing = gold.missing_evidence(extraction)
    assert missing == ["/offer/total_issue_crore"]


def test_evidenced_leaves_are_not_missing():
    extraction = DRHPExtraction(
        offer=S.Offer(total_issue_crore=S.Money(value_crore=Decimal("100"))),
        evidence={"/offer/total_issue_crore": S.Span(page=1, quote="total issue size")},
    )
    assert gold.missing_evidence(extraction) == []


def test_evidence_without_quote_is_flagged():
    extraction = DRHPExtraction(evidence={"/x": S.Span(page=1, quote=None)})
    assert gold.evidence_quote_check(extraction) == ["/x"]


def test_default_label_has_nothing_to_evidence():
    assert gold.missing_evidence(DRHPExtraction()) == []


def test_partially_filled_list_flags_only_set_leaves():
    # A block with one populated leaf must flag only that leaf — not every default
    # leaf in the container (regression: list elements were compared against None).
    extraction = DRHPExtraction(
        financials=[
            S.Financials(
                years=[S.FinancialYear(fiscal_year="FY2024")],
            )
        ]
    )
    assert gold.missing_evidence(extraction) == ["/financials/0/years/0/fiscal_year"]


def test_list_of_scalars_is_one_leaf():
    extraction = DRHPExtraction(
        intermediaries=S.Intermediaries(lead_managers=["Kotak", "ICICI"]),
        evidence={"/intermediaries/lead_managers": S.Span(page=1, quote="BRLMs")},
    )
    assert gold.missing_evidence(extraction) == []
