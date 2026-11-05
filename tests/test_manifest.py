from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from indcorp.ingest.manifest import (  # noqa: E402
    DocType,
    DocumentRecord,
    Manifest,
    SourceSite,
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
