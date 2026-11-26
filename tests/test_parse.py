"""Tests for the P2 Docling parser (D27).

The parser is the bridge between the P1 snapshot and P3 schema extraction. These tests
lock its contract — provenance (page numbers), table recovery, and determinism — against
a synthesised born-digital PDF, so the corpus-scale run inherits a verified shape.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from indcorp.ingest.parse import ParsedDocument, _grid_from_table, parse_pdf_bytes  # noqa: E402

MIN_CHARS = 25


# -- header retention (2026-11-26) -------------------------------------------
# `export_to_dataframe()` turns the header cells into pandas column labels, so
# `df.values` drops the header row. Measured on Akums p258: the raw table is a correct
# 42x7 with a full period header, but the old extractor emitted 41 rows starting at
# 'Revenue from operations' — the column semantics were gone. These tests lock the fix.


class _Cell:
    def __init__(self, r: int, c: int, text: str, rs: int = 1, cs: int = 1) -> None:
        self.start_row_offset_idx = r
        self.start_col_offset_idx = c
        self.row_span = rs
        self.col_span = cs
        self.text = text


class _Data:
    def __init__(self, nrows: int, ncols: int, cells: list[_Cell]) -> None:
        self.num_rows = nrows
        self.num_cols = ncols
        self.table_cells = cells


class _Table:
    def __init__(self, data: _Data) -> None:
        self.data = data


def test_grid_from_table_keeps_the_header_row():
    """The header row must be row 0 of the grid, not lost to pandas columns."""
    t = _Table(
        _Data(
            2,
            2,
            [
                _Cell(0, 0, "Particulars"),
                _Cell(0, 1, "Amount"),
                _Cell(1, 0, "Fresh issue"),
                _Cell(1, 1, "1,000"),
            ],
        )
    )
    assert _grid_from_table(t) == [["Particulars", "Amount"], ["Fresh issue", "1,000"]]


def test_grid_from_table_places_a_spanned_cell_in_its_anchor_only():
    """A merged header spanning two columns keeps text in the anchor, blank elsewhere."""
    t = _Table(
        _Data(
            2,
            2,
            [
                _Cell(0, 0, "Assets", cs=2),
                _Cell(1, 0, "Cash"),
                _Cell(1, 1, "5"),
            ],
        )
    )
    grid = _grid_from_table(t)
    assert grid[0] == ["Assets", ""]
    assert grid[1] == ["Cash", "5"]


def test_grid_from_table_ignores_out_of_bounds_cells():
    """A cell index past the declared shape is skipped, not a crash."""
    t = _Table(_Data(1, 1, [_Cell(0, 0, "ok"), _Cell(5, 5, "oops")]))
    assert _grid_from_table(t) == [["ok"]]


def _pdf_with_table() -> bytes:
    """A 2-page born-digital PDF: page 1 text, page 2 a simple grid of text."""
    doc = pymupdf.open()
    try:
        page1 = doc.new_page()
        page1.insert_text((72, 72), "DRAFT RED HERRING PROSPECTUS")
        page1.insert_text((72, 100), "SECTION V - INTRODUCTION " + "x" * 80)

        page2 = doc.new_page()
        page2.insert_text((72, 72), "PARTICULARS OF THE ISSUE")
        # a 3x2 grid of text that Docling's table model should see as a table
        rows = [("Particulars", "Amount"), ("Fresh issue", "1,000"), ("Offer for sale", "500")]
        y = 110
        for a, b in rows:
            page2.insert_text((72, y), a)
            page2.insert_text((300, y), b)
            y += 40
        return doc.tobytes()
    finally:
        doc.close()


def test_parse_pdf_bytes_returns_structure():
    doc = parse_pdf_bytes(_pdf_with_table(), doc_id="synthetic-test")

    assert isinstance(doc, ParsedDocument)
    assert doc.doc_id == "synthetic-test"
    assert doc.page_count == 2
    assert len(doc.sha256) == 64
    assert doc.markdown.strip(), "markdown must not be empty"
    assert doc.pages, "page-provenance text must be captured"


def test_page_provenance_is_1_indexed():
    """P3 cites page numbers; they must match the human-facing PDF numbering."""
    doc = parse_pdf_bytes(_pdf_with_table(), doc_id="synthetic-test")
    page_nos = {p for p, _ in doc.pages}
    assert 1 in page_nos and 2 in page_nos


def test_text_is_verbatim_and_page_scoped():
    doc = parse_pdf_bytes(_pdf_with_table(), doc_id="synthetic-test")
    all_text = "\n".join(t for _, t in doc.pages)
    assert "DRAFT RED HERRING PROSPECTUS" in all_text
    # page 1 text must not leak into page 2's text bucket
    assert "DRAFT RED HERRING PROSPECTUS" in doc.text_for_page(1)
    assert "DRAFT RED HERRING PROSPECTUS" not in doc.text_for_page(2)


def test_tables_are_2d_string_grids():
    doc = parse_pdf_bytes(_pdf_with_table(), doc_id="synthetic-test")
    # A table may or may not be detected on the synthetic grid (the table model is
    # trained on real filings), so this asserts the *shape*, not the count: any table
    # the parser does find must be a rectangular grid of plain strings.
    for t in doc.tables:
        assert isinstance(t.grid, list)
        for row in t.grid:
            assert isinstance(row, list)
            assert all(isinstance(c, str) for c in row)
        assert t.page_no >= 1
