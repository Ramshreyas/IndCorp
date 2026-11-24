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


def test_mixed_document_is_partial_not_excluded():
    """A partly-scanned document still has a usable text layer (D30)."""
    _, layer, notes = probe_pdf(_pdf("C" * (MIN_CHARS + 5), ""))
    assert layer.value == "partial"
    assert any("text_layer:1/2" in n for n in notes)


def test_unicode_text_counts_as_text():
    """`get_text` on a Devanagari page must not be mistaken for an empty scan."""
    _, layer, _ = probe_pdf(_pdf("धोखा पत्र " * 10))
    assert layer.value == "born_digital"


def test_garbage_bytes_are_unknown_not_assumed_born_digital():
    pages, layer, notes = probe_pdf(b"not a pdf at all")
    assert pages == 0
    assert layer.value == "unknown"
    assert any(n.startswith("pdf_unopenable:") for n in notes)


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
