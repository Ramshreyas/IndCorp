from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from indcorp.ingest.manifest import (  # noqa: E402
    DocType,
    DocumentRecord,
    ExclusionReason,
    Manifest,
    SourceSite,
    TextLayer,
    slugify,
)

HASH_A = "a" * 64
HASH_B = "b" * 64


def make(doc_id: str, sha: str = HASH_A, **kw) -> DocumentRecord:
    return DocumentRecord(doc_id=doc_id, sha256=sha, **kw)


def test_slugify():
    assert slugify("Acme Industries Ltd.") == "acme-industries-ltd"
    assert slugify("  Foo  &  Bar  ") == "foo-bar"


def test_identity_distinguishes_drhp_from_rhp():
    """The DRHP/RHP conflation that leaks eval data (roadmap R5)."""
    a, _ = DocumentRecord.build_identity("Acme Ltd", date(2024, 3, 1), DocType.DRHP)
    b, _ = DocumentRecord.build_identity("Acme Ltd", date(2024, 3, 1), DocType.RHP)
    assert a != b
    assert a == "acme-ltd_2024-03-01_drhp_v1"


def test_duplicate_hash_collapses_and_records_alternate_url():
    m = Manifest()
    first = m.add(make("acme_2024_drhp_v1", source_url="https://sebi.gov.in/a.pdf"))
    second = m.add(make("acme_2024_drhp_v1_copy", source_url="https://bseindia.com/a.pdf"))
    assert first == second
    assert len(m) == 1
    assert any("duplicate_url:https://bseindia.com/a.pdf" in n for n in m.get(first).notes)


def test_same_id_different_content_raises():
    m = Manifest()
    m.add(make("acme_2024_drhp_v1", sha=HASH_A))
    with pytest.raises(ValueError, match="doc_id collision"):
        m.add(make("acme_2024_drhp_v1", sha=HASH_B))


def test_jsonl_roundtrip(tmp_path: Path):
    m = Manifest()
    m.add(
        make(
            "acme_2024_drhp_v1",
            issuer_name="Acme Ltd",
            source_site=SourceSite.SEBI,
            filing_date=date(2024, 3, 1),
            size_bytes=1024,
        )
    )
    path = tmp_path / "manifest.jsonl"
    m.save(path)

    reloaded = Manifest.load(path)
    assert len(reloaded) == 1
    rec = reloaded.get("acme_2024_drhp_v1")
    assert rec is not None
    assert rec.source_site is SourceSite.SEBI
    assert rec.filing_date == date(2024, 3, 1)
    assert reloaded.by_sha(HASH_A) is rec


def test_bad_hash_rejected():
    with pytest.raises(ValueError, match="sha256"):
        make("x", sha="not-a-hash")


def test_stats_reports_the_things_that_bite():
    m = Manifest()
    m.add(make("a", sha=HASH_A, doc_type=DocType.DRHP, size_bytes=1024))
    m.add(make("b", sha=HASH_B, doc_type=DocType.RHP, size_bytes=2048))
    stats = m.stats()
    assert stats["documents"] == 2
    assert stats["by_type"] == {"drhp": 1, "rhp": 1}
    assert stats["missing_hash"] == 0
    assert stats["undated"] == 2


# -- D30: born-digital-only, exclusions are recorded not buried ---------------


def test_scanned_document_cannot_enter_the_corpus():
    """D30: no OCR path in v1, so text_layer=absent without an exclusion is a bug."""
    with pytest.raises(ValueError, match="D30"):
        make("scan_2024_drhp_v1", text_layer=TextLayer.ABSENT)


def test_no_text_layer_exclusion_requires_an_absent_layer():
    """The inverse error: claiming a scan for a document that has extractable text."""
    with pytest.raises(ValueError, match="requires text_layer=absent"):
        make(
            "text_2024_drhp_v1",
            text_layer=TextLayer.BORN_DIGITAL,
            excluded_reason=ExclusionReason.NO_TEXT_LAYER,
        )


def test_scanned_document_is_recorded_with_a_reason():
    rec = make(
        "scan_2019_drhp_v1",
        text_layer=TextLayer.ABSENT,
        excluded_reason=ExclusionReason.NO_TEXT_LAYER,
    )
    assert rec.in_corpus is False


def test_a_scan_that_is_also_not_an_offer_document_is_allowed():
    """A newspaper public notice is both image-only *and* not an offer document.

    D30's real invariant is "an absent layer must be excluded", not "by exactly one
    reason". Refined 2026-11-26 when five 1-page public notices / issue ads were moved
    from `no_text_layer` to `not_an_offer_document` (see script 10).
    """
    rec = make(
        "public_notice_2007_drhp_v1",
        text_layer=TextLayer.ABSENT,
        excluded_reason=ExclusionReason.NOT_AN_OFFER_DOCUMENT,
    )
    assert rec.in_corpus is False
    assert rec.excluded_reason is ExclusionReason.NOT_AN_OFFER_DOCUMENT


def test_a_not_an_offer_document_scan_still_cannot_enter_the_corpus():
    """Relaxing the biconditional must not re-open the OCR hole: absent is never
    in-corpus, whatever reason excludes it."""
    rec = make(
        "advertisement_2008_drhp_v1",
        text_layer=TextLayer.ABSENT,
        excluded_reason=ExclusionReason.NOT_AN_OFFER_DOCUMENT,
    )
    assert rec.in_corpus is False


def test_partial_text_layer_stays_in_the_corpus():
    """A mixed scan has usable text; it is flagged, not excluded (D30)."""
    rec = make("mixed_2024_drhp_v1", text_layer=TextLayer.PARTIAL)
    assert rec.in_corpus is True


def test_exclusion_rate_is_a_first_class_stat():
    """D30 is falsifiable: the exclusion rate must be visible, not inferred."""
    m = Manifest()
    m.add(make("ok_a", sha=HASH_A, text_layer=TextLayer.BORN_DIGITAL))
    m.add(make("ok_b", sha=HASH_B, text_layer=TextLayer.BORN_DIGITAL))
    m.add(
        make(
            "scan_c",
            sha="c" * 64,
            text_layer=TextLayer.ABSENT,
            excluded_reason=ExclusionReason.NO_TEXT_LAYER,
        )
    )
    m.add(make("dead_d", sha="", excluded_reason=ExclusionReason.FETCH_FAILED))

    stats = m.stats()
    assert stats["documents"] == 4
    assert stats["in_corpus"] == 2
    assert stats["excluded"] == 2
    assert stats["exclusion_rate"] == 0.5
    assert stats["by_exclusion_reason"] == {"no_text_layer": 1, "fetch_failed": 1}
    assert stats["by_text_layer"] == {"born_digital": 2, "absent": 1, "unknown": 1}
    assert [r.doc_id for r in m.corpus()] == ["ok_a", "ok_b"]


def test_text_layer_survives_jsonl_roundtrip(tmp_path: Path):
    m = Manifest()
    m.add(
        make(
            "scan_2019_drhp_v1",
            sha="d" * 64,
            text_layer=TextLayer.ABSENT,
            excluded_reason=ExclusionReason.NO_TEXT_LAYER,
        )
    )
    path = tmp_path / "manifest.jsonl"
    m.save(path)
    rec = Manifest.load(path).get("scan_2019_drhp_v1")
    assert rec is not None
    assert rec.text_layer is TextLayer.ABSENT
    assert rec.excluded_reason is ExclusionReason.NO_TEXT_LAYER
    assert rec.in_corpus is False


def test_extra_fields_still_forbidden():
    """extra='forbid' is the project rule — a typo'd exclusion field must not pass."""
    with pytest.raises(ValueError, match="extra"):
        make("x", exluded_reason=ExclusionReason.FETCH_FAILED)


def test_save_is_atomic(tmp_path: Path):
    """A crash mid-write must not be able to truncate the manifest.

    The snapshot saves after every document during a multi-hour crawl, so a half-written
    file is a real failure mode — the old truncate-then-write could lose the whole run.
    """
    m = Manifest()
    m.add(make("a", sha=HASH_A, text_layer=TextLayer.BORN_DIGITAL))
    path = tmp_path / "manifest.jsonl"
    m.save(path)
    assert path.exists()
    assert not (tmp_path / "manifest.jsonl.tmp").exists()
    assert len(Manifest.load(path)) == 1

    # A second save replaces the file wholesale, never appends to a stale one.
    m.add(make("b", sha=HASH_B, text_layer=TextLayer.BORN_DIGITAL))
    m.save(path)
    assert len(Manifest.load(path)) == 2
