"""Tests for the native-PDF probe that feeds D30 (born-digital-only v1).

The probe decides whether a document may enter the corpus, so its verdicts are tested
against PDFs built here rather than against `data/samples/` (gitignored, and three
documents cannot cover the cases that matter). A blank page stands in for a scan: it is
the property that a page carries no text layer, not the provenance of the pixels.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1]


def _load_snapshot_module():
    """`01_snapshot.py` has a numeric name, so it cannot be a normal import."""
    spec = importlib.util.spec_from_file_location(
        "snapshot_01", ROOT / "scripts" / "01_snapshot.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


snapshot = _load_snapshot_module()
probe_pdf = snapshot.probe_pdf
MIN_CHARS = snapshot.MIN_TEXT_CHARS_PER_PAGE


def _pdf(*pages: str) -> bytes:
    doc = pymupdf.open()
    try:
        for text in pages:
            page = doc.new_page()
            if text:
                page.insert_text((72, 72), text)
        return doc.tobytes()
    finally:
        doc.close()


def test_all_pages_with_text_is_born_digital():
    body = _pdf("A" * (MIN_CHARS + 5), "B" * (MIN_CHARS + 5))
    pages, layer, notes = probe_pdf(body)
    assert pages == 2
    assert layer.value == "born_digital"
    assert any("text_layer:0/2" in n for n in notes)


def test_blank_pages_are_absent_and_must_be_excluded():
    pages, layer, notes = probe_pdf(_pdf("", ""))
    assert pages == 2
    assert layer.value == "absent"
    assert any("text_layer:2/2" in n for n in notes)


def test_mostly_scanned_document_is_partial_not_excluded():
    """A partly-scanned document still has a usable text layer (D30)."""
    body = _pdf(*([""] * 3 + ["C" * (MIN_CHARS + 5)] * 2))  # 3/5 empty = 60%
    _, layer, notes = probe_pdf(body)
    assert layer.value == "partial"
    assert any("text_layer:3/5" in n for n in notes)


def test_one_sparse_page_in_a_long_filing_is_born_digital():
    """A cover page is not a scan.

    Observed 2026-11-21: real 2013 DRHPs had 1-2 sparse pages out of 386-434. Calling
    that "partial" would have flagged every genuine filing, so the ratio decides.
    """
    body = _pdf(*([""] + ["D" * (MIN_CHARS + 5)] * 99))  # 1/100 = 1%
    _, layer, notes = probe_pdf(body)
    assert layer.value == "born_digital"
    assert any("text_layer:1/100" in n for n in notes)


def test_unicode_text_counts_as_text():
    """`get_text` on a Devanagari page must not be mistaken for an empty scan."""
    _, layer, _ = probe_pdf(_pdf("धोखा पत्र " * 10))
    assert layer.value == "born_digital"


def test_garbage_bytes_are_unknown_not_assumed_born_digital():
    pages, layer, notes = probe_pdf(b"not a pdf at all")
    assert pages == 0
    assert layer.value == "unknown"
    assert any(n.startswith("pdf_unopenable:") for n in notes)


def test_corrupt_page_tree_is_reported_not_raised():
    """A PDF that opens but fails mid-walk must not kill the crawl.

    Observed 2026-11-25: the Prakash Steelage DRHP (2010-03-25) declares 290 pages and
    carries real text on the first pages, but MuPDF raises 'cycle in page tree' part-way
    through. probe_pdf must return a verdict with the evidence, never raise — a raised
    error aborts the whole year's crawl and leaves the PDF orphaned on disk.
    """
    import pymupdf as real_pymupdf

    class _Page:
        def __init__(self, text: str) -> None:
            self._text = text

        def get_text(self, _kind: str) -> str:
            return self._text

    class _CorruptDoc:
        page_count = 5

        def __iter__(self):
            yield _Page("A" * 100)
            yield _Page("B" * 100)
            raise real_pymupdf.mupdf.FzErrorFormat("cycle in page tree")

        def close(self) -> None:
            pass

    original_open = real_pymupdf.open
    real_pymupdf.open = lambda stream=None, filetype=None: _CorruptDoc()
    try:
        pages, layer, notes = probe_pdf(b"anything")
    finally:
        real_pymupdf.open = original_open

    assert pages == 5
    assert layer.value == "unknown"
    assert any(n.startswith("pdf_corrupt:") for n in notes)
    assert any("text_layer:0/2" in n for n in notes)


def test_notes_are_plain_strings():
    """The notes go straight into the manifest, so they must serialise as-is."""
    _, _, notes = probe_pdf(_pdf("D" * (MIN_CHARS + 5)))
    assert all(isinstance(n, str) for n in notes)


def test_short_page_falls_below_the_threshold():
    """A page with a handful of characters is not a usable text layer.

    This is the judgement MIN_CHARS encodes; it is a threshold, not a fact, and it is
    recorded per document in `notes` so a wrong call is visible rather than silent.
    """
    _, layer, notes = probe_pdf(_pdf("E" * 5))
    assert layer.value == "absent"
    assert any("text_layer:1/1" in n for n in notes)


def test_pending_retries_selects_only_failed_downloads_with_a_url():
    """The retry pass must not re-fetch exclusions that are decisions, not accidents.

    A `no_text_layer` document was downloaded successfully and set aside on purpose;
    retrying it forever would be busywork. A `fetch_failed` row with no URL cannot be
    retried at all.
    """
    from indcorp.ingest.manifest import DocumentRecord, ExclusionReason, Manifest, TextLayer

    m = Manifest()
    m.add(
        DocumentRecord(
            doc_id="failed_with_url",
            source_url="https://example.test/a.pdf",
            excluded_reason=ExclusionReason.FETCH_FAILED,
        )
    )
    m.add(
        DocumentRecord(
            doc_id="failed_no_url",
            excluded_reason=ExclusionReason.FETCH_FAILED,
        )
    )
    m.add(
        DocumentRecord(
            doc_id="scanned_deliberately",
            source_url="https://example.test/b.pdf",
            text_layer=TextLayer.ABSENT,
            excluded_reason=ExclusionReason.NO_TEXT_LAYER,
        )
    )
    m.add(DocumentRecord(doc_id="fine", source_url="https://example.test/c.pdf"))

    assert [r.doc_id for r in snapshot.pending_retries(m)] == ["failed_with_url"]
