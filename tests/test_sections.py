"""Tests for P2 chapter segmentation (`sections.py`).

The segmenter maps a parsed document's pages to Schedule VI chapter ranges, so P3 can
chunk section-aware and tag `evidence` spans with a chapter. These tests lock the
contract against synthetic page/tables shaped like the real corpus (measured
2026-11-27):

* the printed page number is the last (or first) bare line of a page;
* roman numerals must be *syntactically* roman (\"icici\" is not \"i c i c i\");
* a Table of Contents maps titles to printed pages, which resolve to PDF pages;
* a merged ToC row (two titles / two pages) names each page by its own heading;
* a document with no ToC falls back to heading detection, flagged as such;
* coverage counts each page once and no span is inverted.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from indcorp.ingest.sections import (  # noqa: E402
    build_page_map,
    is_roman,
    match_chapter,
    monotonicity,
    parse_section_header,
    parse_toc,
    read_page_label,
    segment_document,
)

# -- printed page labels -----------------------------------------------------


def test_footer_label_is_read():
    assert read_page_label("some body text\nmore\n27").value == 27  # type: ignore[union-attr]


def test_header_label_is_read_when_no_footer_number():
    lab = read_page_label("iii\n20 MICRONS LIMITED\nDEFINITIONS")
    assert lab is not None and lab.scheme == "roman" and lab.value == "iii"


def test_a_year_is_a_number_but_a_sentence_is_not():
    # A bare 2021 in a footer is a legal page number (1..9999); a *sentence* is not.
    assert read_page_label("body\n2021") is not None
    assert read_page_label("body\nThe Offer is made at 2021 per share") is None


def test_strict_roman_rejects_words():
    assert is_roman("ii") and is_roman("iv") and is_roman("xiv") and is_roman("IX")
    # all-roman-letter words that are *not* valid numerals must be rejected
    assert not is_roman("icici") and not is_roman("dim") and not is_roman("civic")
    assert not is_roman("livid")


def test_monotonicity_counts_consecutive_steps():
    pages = [(1, "a\n1"), (2, "b\n2"), (3, "c\n3"), (4, "d\n9"), (5, "e\n5")]
    pm = build_page_map(pages)
    agree, disagree = monotonicity(pm)
    assert agree == 2 and disagree == 2  # 1->2, 2->3 agree; 3->9 and 9->5 disagree


# -- chapter / section vocabulary -------------------------------------------


def test_match_chapter_variants():
    assert match_chapter("RISK FACTORS")[0] == "risk_factors"  # type: ignore[index]
    assert match_chapter("OBJECTS OF THE ISSUE")[0] == "objects"  # type: ignore[index]
    assert match_chapter("Basis for Issue Price")[0] == "basis_price"  # type: ignore[index]
    assert match_chapter("Some random sentence that is not a chapter") is None


def test_parse_section_header():
    assert parse_section_header("SECTION II: RISK FACTORS") == ("II", "RISK FACTORS")
    assert parse_section_header("Section 32 of the Companies Act") is None


# -- ToC parsing -------------------------------------------------------------


def _toc_table(rows: list[list[str]], page_no: int = 3) -> dict:
    return {"page_no": page_no, "grid": rows}


def test_parse_toc_from_table_with_dot_leaders():
    tables = [
        _toc_table(
            [
                ["DEFINITIONS AND ABBREVIATIONS ........", "1"],
                ["RISK FACTORS ..........................", "13"],
                ["SUMMARY ...............................", "28"],
                ["CAPITAL STRUCTURE ....................", "72"],
            ]
        )
    ]
    entries = parse_toc([], tables)
    assert [e.title for e in entries] == [
        "DEFINITIONS AND ABBREVIATIONS",
        "RISK FACTORS",
        "SUMMARY",
        "CAPITAL STRUCTURE",
    ]
    assert [e.refs for e in entries] == [["1"], ["13"], ["28"], ["72"]]


def test_text_toc_is_read_only_from_the_marker_page():
    pages = [
        (
            2,
            "TABLE OF CONTENTS\nRISK FACTORS ......... 13\nSUMMARY ......... 28\nCAPITAL STRUCTURE ...... 72\nFOO .... 9",
        ),
        (6, "DEFINITIONS\nICICI ................ Erstwhile ICICI Limited."),  # definition rows
    ]
    entries = parse_toc(pages, [])
    titles = [e.title for e in entries]
    assert "RISK FACTORS" in titles and "SUMMARY" in titles
    assert all("ICICI" not in t for t in titles)  # definition rows excluded


def test_multi_ref_row_kept_as_multiple_refs():
    tables = [
        _toc_table(
            [
                ["DEFINITIONS ......", "1"],
                ["FORWARD ......", "5"],
                ["SUMMARY ......", "10"],
                ["GENERAL INFORMATION .......... CAPITAL STRUCTURE ..........", "65 72"],
            ]
        )
    ]
    entries = parse_toc([], tables)
    assert entries[-1].refs == ["65", "72"]


# -- end-to-end segmentation -------------------------------------------------


def _modern_doc():
    """Akums-like: +5 offset, arabic labels, table ToC with one merged row."""
    pages: list[tuple[int, str]] = []
    # front matter p1..p5 unlabelled/roman
    pages.append((1, "cover page"))
    for i in range(2, 6):
        pages.append((i, f"front matter\n({['i', 'ii', 'iii', 'iv'][i - 2]})"))
    # body: label = pdf_page - 5
    body = {
        6: ("SECTION I: GENERAL", 1),
        10: ("DEFINITIONS AND ABBREVIATIONS", 5),
        20: ("RISK FACTORS", 15),
        30: ("GENERAL INFORMATION", 25),
        40: ("CAPITAL STRUCTURE", 35),
        50: ("OBJECTS OF THE OFFER", 45),
        60: ("DECLARATION", 55),
    }
    for pdf in range(6, 61):
        head, printed = body.get(pdf, ("filler", pdf - 5))
        pages.append((pdf, f"{head}\nbody text here\n{printed}"))
    tables = [
        _toc_table(
            [
                ["SECTION I: GENERAL ............", "1"],
                ["DEFINITIONS AND ABBREVIATIONS ....", "5"],
                ["SECTION II: RISK FACTORS .....", "15"],
                ["GENERAL INFORMATION ....... CAPITAL STRUCTURE .....", "25 35"],
                ["OBJECTS OF THE OFFER .....", "45"],
                ["DECLARATION .....", "55"],
            ],
            page_no=5,
        )
    ]
    return pages, tables


def test_segment_modern_document_resolves_pdf_pages():
    pages, tables = _modern_doc()
    ds = segment_document("doc", pages, tables, page_count=60)
    assert not ds.fallback and ds.toc_found
    starts = {s.key: s.start_page for s in ds.sections}
    assert starts["definitions"] == 10
    # a "SECTION II: RISK FACTORS" ToC row is a section, not a separate chapter
    assert starts["section:II"] == 20
    assert starts["general_info"] == 30
    assert starts["capital_structure"] == 40  # merged row: 2nd ref labelled by heading
    assert starts["objects"] == 50
    assert starts["declaration"] == 60


def test_merged_row_labels_each_page_by_its_heading():
    pages, tables = _modern_doc()
    ds = segment_document("doc", pages, tables, page_count=60)
    gi = next(s for s in ds.sections if s.key == "general_info")
    cs = next(s for s in ds.sections if s.key == "capital_structure")
    assert gi.title == "General Information"
    assert cs.title.startswith("Capital Structure")


def test_section_context_rolls_forward():
    pages, tables = _modern_doc()
    ds = segment_document("doc", pages, tables, page_count=60)
    assert ds.section_for_page(20).section_roman == "II"  # risk factors under Section II


def test_ranges_are_contiguous_and_not_inverted():
    pages, tables = _modern_doc()
    ds = segment_document("doc", pages, tables, page_count=60)
    for s in ds.sections:
        assert s.end_page >= s.start_page
    for a, b in zip(ds.sections, ds.sections[1:], strict=False):
        assert b.start_page > a.start_page


def test_coverage_counts_each_page_once():
    pages, tables = _modern_doc()
    ds = segment_document("doc", pages, tables, page_count=60)
    assert 0.0 < ds.coverage <= 1.0


def test_fallback_when_no_toc():
    pages = [
        (1, "cover"),
        (2, "DEFINITIONS AND ABBREVIATIONS\nstuff\n1"),
        (3, "RISK FACTORS\nstuff\n2"),
        (4, "CAPITAL STRUCTURE\nstuff\n3"),
        (5, "OBJECTS OF THE OFFER\nstuff\n4"),
        (6, "DECLARATION\nstuff\n5"),
    ]
    ds = segment_document("doc", pages, [], page_count=6)
    assert ds.fallback is True
    keys = [s.key for s in ds.sections]
    assert "definitions" in keys and "risk_factors" in keys


def test_empty_document_is_not_segmented_into_nonsense():
    ds = segment_document("doc", [(1, "")], [], page_count=1)
    assert ds.sections == []
    assert any("no chapters" in w for w in ds.warnings)
