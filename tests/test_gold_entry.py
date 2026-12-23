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
