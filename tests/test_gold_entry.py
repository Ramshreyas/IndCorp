"""Gold-entry tool tests — pilot scoping and the pointer contract shared with the browser form.

The form exports per-field gaps with a JSON Pointer built in JavaScript; the importer rebuilds
the same pointer in Python. If those two disagree, a gap silently attaches to the wrong field,
so the pointer format is pinned here.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parents[1]
_ENTRY = _REPO / "scripts" / "23_gold_entry.py"


def _load_entry_module():
    spec = importlib.util.spec_from_file_location("gold_entry_tool", _ENTRY)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def entry():
    return _load_entry_module()


def test_canon_collapses_list_indices(entry):
    assert entry._canon("financials[0].years[2].revenue_crore") == (
        "financials[].years[].revenue_crore"
    )
    assert entry._canon("capital_structure.shareholding[3].pre_issue_pct") == (
        "capital_structure.shareholding[].pre_issue_pct"
    )
    # A scalar path is unchanged.
    assert entry._canon("offer.offer_type") == "offer.offer_type"


def test_pointer_matches_the_browser_form_format(entry):
    # scripts/23_gold_entry.py JS:  p.replace(/\[(\d+)\]/g,'.$1').split('.').join('/')
    assert entry._to_pointer("financials[0].years[2].revenue_crore") == (
        "/financials/0/years/2/revenue_crore"
    )
    assert entry._to_pointer("use_of_proceeds.net_proceeds_crore") == (
        "/use_of_proceeds/net_proceeds_crore"
    )


def test_every_pilot_template_resolves_to_a_real_leaf(entry):
    """A template that matches no schema leaf means schema drift or a typo — fail loudly."""
    leaves = entry._leaves(entry.DRHPExtraction)
    concrete = entry._concretize_leaves(leaves)
    produced = {entry._canon(r["path"]) for r in concrete}
    missing = [t for t in entry.PILOT_TEMPLATES if t not in produced]
    assert missing == [], f"pilot templates with no schema leaf: {missing}"


def test_pilot_scope_is_small_enough_for_a_paid_annotator(entry):
    leaves = entry._leaves(entry.DRHPExtraction)
    concrete = entry._concretize_leaves(leaves)
    wanted = set(entry.PILOT_TEMPLATES)
    pilot = [r for r in concrete if entry._canon(r["path"]) in wanted]
    # The full schema is ~1,700 rows; the pilot is the ~30-field teacher list plus slots.
    assert 30 <= len(pilot) <= 200, len(pilot)


def test_gap_pointer_round_trips_into_a_disclosure_gap(entry):
    extraction = entry.DRHPExtraction()
    extraction.disclosure_gaps = [
        entry._schema.DisclosureGap(
            pointer=entry._to_pointer("use_of_proceeds.net_proceeds_crore"),
            reason="not_disclosed",
            note="printed as [●]",
        )
    ]
    assert extraction.disclosure_gaps[0].pointer == "/use_of_proceeds/net_proceeds_crore"


def test_numeric_values_are_normalised_from_printed_forms(entry):
    """Annotators type figures as printed: separators, accounting negatives, currency marks."""
    from decimal import Decimal

    assert entry._parse_number("1,200.00") == Decimal("1200.00")
    assert entry._parse_number("3,200,000") == Decimal("3200000")
    assert entry._parse_number("(210.94)") == Decimal("-210.94")
    assert entry._parse_number("₹ 30,000") == Decimal("30000")
    assert entry._parse_number("(1,637.69)") == Decimal("-1637.69")
    # Currency-prefixed / unicode minus.
    assert entry._parse_number("\u22125.5") == Decimal("-5.5")


def test_money_and_int_rows_with_formatted_strings_reconstruct(entry):
    doc = {
        "doc_id": "x",
        "annotator": "ca",
        "rows": [
            {
                "path": "offer.fresh_issue_crore",
                "kind": "money",
                "value": {
                    "source_value": "1,200.00",
                    "source_unit": "million",
                    "currency": "INR",
                    "source_repr": "₹ 1,200.00 million",
                },
                "page": 1,
                "quote": "aggregating up to ₹ 1,200.00 million",
            },
            {
                "path": "offer.offer_for_sale_shares",
                "kind": "int",
                "value": "3,200,000",
                "page": 1,
                "quote": "Up to 3,200,000 Equity Shares",
            },
        ],
        "gaps": [],
        "placeholders": [],
        "notes": "",
    }
    label = entry.reconstruct_gold_label(doc)
    assert str(label.extraction.offer.fresh_issue_crore.source_value) == "1200.00"
    assert label.extraction.offer.offer_for_sale_shares == 3200000


def test_placeholder_pointers_are_normalised_and_wrapped_quotes_merged(entry):
    doc = {
        "doc_id": "x",
        "annotator": "ca",
        "rows": [],
        "gaps": [],
        "placeholders": [
            {"pointer": "offer.total_issue_crore", "page": "1", "quote": "[●] Equity"},
            {"pointer": "Shares of", "page": "", "quote": ""},
            {"pointer": "face value ₹", "page": "", "quote": ""},
            {"pointer": "/offer/price_band_low_rupees", "page": "453", "quote": "₹ [●]"},
        ],
        "notes": "",
    }
    label = entry.reconstruct_gold_label(doc)
    phs = label.extraction.placeholders
    assert [p.pointer for p in phs] == [
        "/offer/total_issue_crore",
        "/offer/price_band_low_rupees",
    ]
    assert "Shares of face value" in phs[0].quote
    assert phs[1].page == 453


def test_gap_dotted_pointer_is_normalised(entry):
    doc = {
        "doc_id": "x",
        "annotator": "ca",
        "rows": [],
        "gaps": [{"pointer": "use_of_proceeds.net_proceeds_crore", "reason": "not_disclosed"}],
        "placeholders": [],
        "notes": "",
    }
    label = entry.reconstruct_gold_label(doc)
    assert label.extraction.disclosure_gaps[0].pointer == "/use_of_proceeds/net_proceeds_crore"


def test_continuation_words_are_not_treated_as_placeholder_pointers(entry):
    doc = {
        "doc_id": "x",
        "annotator": "ca",
        "rows": [],
        "gaps": [],
        "placeholders": [
            {"pointer": "offer.total_issue_crore", "page": "1", "quote": "[●] Equity"},
            {"pointer": "each", "page": "", "quote": ""},
            {"pointer": "/each", "page": "", "quote": ""},
        ],
        "notes": "",
    }
    label = entry.reconstruct_gold_label(doc)
    assert [p.pointer for p in label.extraction.placeholders] == ["/offer/total_issue_crore"]
    assert "each" in label.extraction.placeholders[0].quote


def test_value_crore_is_auto_derived_from_source_unit(entry):
    """INR unit scaling is exact; derive canonical crore when the annotator left it blank."""
    from decimal import Decimal

    def money(value):
        doc = {
            "doc_id": "x",
            "annotator": "ca",
            "rows": [
                {"path": "offer.fresh_issue_crore", "kind": "money", "value": value, "page": 1, "quote": "q"}
            ],
            "gaps": [],
            "placeholders": [],
            "notes": "",
        }
        return entry.reconstruct_gold_label(doc).extraction.offer.fresh_issue_crore

    m = money({"source_value": "30,000", "source_unit": "million", "currency": "INR"})
    assert m.value_crore == Decimal("3000.0000")  # 30,000 million = 3,000 crore
    m = money({"source_value": "78,195,752,730", "source_unit": "whole", "currency": "INR"})
    assert m.value_crore == Decimal("7819.5753")  # rupees -> crore, rounded to 4 dp
    m = money({"source_value": "50", "source_unit": "lakh", "currency": "INR"})
    assert m.value_crore == Decimal("0.5000")  # 50 lakh = 0.5 crore
    # An explicit value_crore is never overwritten.
    m = money({"value_crore": "123", "source_value": "30,000", "source_unit": "million", "currency": "INR"})
    assert m.value_crore == Decimal("123")


def test_value_crore_is_not_derived_for_foreign_or_unknown_unit(entry):
    """Never invent a rate: non-INR currency or an unknown unit leaves value_crore None."""
    def money(value):
        doc = {
            "doc_id": "x",
            "annotator": "ca",
            "rows": [
                {"path": "offer.fresh_issue_crore", "kind": "money", "value": value, "page": 1, "quote": "q"}
            ],
            "gaps": [],
            "placeholders": [],
            "notes": "",
        }
        return entry.reconstruct_gold_label(doc).extraction.offer.fresh_issue_crore

    assert money({"source_value": "5.97", "source_unit": "million", "currency": "AED"}).value_crore is None
    assert money({"source_value": "100", "source_unit": "unknown", "currency": "INR"}).value_crore is None


def test_gap_on_placeholder_pointer_is_dropped(entry):
    """A [●] placeholder is disclosed-but-redacted; the duplicate gap tick loses (placeholder wins)."""
    doc = {
        "doc_id": "x",
        "annotator": "ca",
        "rows": [],
        "gaps": [
            {"pointer": "/offer/total_issue_shares", "reason": "not_disclosed"},
            {"pointer": "/offer/price_band_low_rupees", "reason": "not_disclosed"},
        ],
        "placeholders": [
            {"pointer": "offer.total_issue_shares", "page": "1", "quote": "Up to [●]"},
        ],
        "notes": "",
    }
    label = entry.reconstruct_gold_label(doc)
    assert [g.pointer for g in label.extraction.disclosure_gaps] == ["/offer/price_band_low_rupees"]
    assert [p.pointer for p in label.extraction.placeholders] == ["/offer/total_issue_shares"]
