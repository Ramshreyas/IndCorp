"""Tests for identity repair (see `ingest/repair.py`)."""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from indcorp.ingest.manifest import DocType, DocumentRecord, ExclusionReason  # noqa: E402
from indcorp.ingest.repair import repair_blank_issuers  # noqa: E402

HASH = "c" * 64


def broken(doc_id: str, label: str, **kw) -> DocumentRecord:
    return DocumentRecord(
        doc_id=doc_id,
        issuer_name="",
        issuer_slug="",
        doc_type=DocType.DRHP,
        filing_date=date(2022, 11, 7),
        sha256=HASH,
        local_path=f"archive//{doc_id}.pdf",
        notes=[f"listing_label:{label}"],
        **kw,
    )


def test_blank_issuer_is_rederived_from_the_listing_label():
    rec = broken("_2022-11-07_drhp_v1", "DRHP of SBFC FINANCE LIMITED")
    repaired, moves, unrepairable = repair_blank_issuers([rec])

    assert len(repaired) == 1
    assert repaired[0].issuer_name == "SBFC FINANCE LIMITED"
    assert repaired[0].doc_id == "sbfc-finance-limited_2022-11-07_drhp_v1"
    assert (
        repaired[0].local_path
        == "archive/sbfc-finance-limited/sbfc-finance-limited_2022-11-07_drhp_v1.pdf"
    )
    assert moves[0].old_doc_id == "_2022-11-07_drhp_v1"
    assert moves[0].new_doc_id == repaired[0].doc_id
    assert any(n.startswith("identity_repaired_from:") for n in repaired[0].notes)
    assert unrepairable == []


def test_good_records_are_untouched():
    good = DocumentRecord(
        doc_id="acme_2022-11-07_drhp_v1",
        issuer_name="Acme Ltd",
        issuer_slug="acme-ltd",
        sha256="d" * 64,
    )
    repaired, moves, unrepairable = repair_blank_issuers([good])
    assert repaired == [good]
    assert moves == []
    assert unrepairable == []


def test_unparseable_label_is_named_not_guessed():
    """A record we cannot identify stays as it is, visibly, rather than inventing a name."""
    rec = broken("_2022-11-07_drhp_v1", "   ")
    repaired, moves, unrepairable = repair_blank_issuers([rec])
    assert repaired == [rec]
    assert moves == []
    assert unrepairable == ["_2022-11-07_drhp_v1"]


def test_repair_never_lands_on_an_existing_doc_id():
    existing = DocumentRecord(
        doc_id="sbfc-finance-limited_2022-11-07_drhp_v1",
        issuer_name="SBFC Finance Limited",
        issuer_slug="sbfc-finance-limited",
        sha256="e" * 64,
    )
    rec = broken("_2022-11-07_drhp_v1", "DRHP of SBFC FINANCE LIMITED")
    repaired, moves, unrepairable = repair_blank_issuers([existing, rec])
    assert moves == []
    assert len(unrepairable) == 1 and "=>" in unrepairable[0]
    assert len(repaired) == 2


def test_excluded_record_keeps_its_exclusion_through_repair():
    rec = broken(
        "_2022-11-07_addendum_v1",
        "Addendum to DRHP of Fusion Micro Finance Limited",
        excluded_reason=ExclusionReason.FETCH_FAILED,
    ).model_copy(update={"doc_type": DocType.ADDENDUM})
    repaired, moves, _ = repair_blank_issuers([rec])
    assert len(moves) == 1
    assert repaired[0].excluded_reason is ExclusionReason.FETCH_FAILED
    assert repaired[0].issuer_name == "Fusion Micro Finance Limited"
