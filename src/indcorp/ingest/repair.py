"""Identity repair for manifest records whose issuer name failed to parse.

Some SEBI listing labels put the issuer *after* the doc-type marker —
`Addendum to DRHP of Fusion Micro Finance Limited`. The old extractor cut at the marker
and returned `''`, so those six records got an empty `issuer_name`/`issuer_slug` and a
`doc_id` of `_2022-11-07_drhp_v1`. That id is not unique: two issuers filing the same
document type on the same day produce the same one, which the manifest rejects as a
collision and would abort a crawl.

The parser is fixed (`sources._extract_issuer`), but the six records written before the
fix are still wrong on disk. This module re-derives their identity from the listing label
that was preserved in `notes`, and reports what it could not repair rather than guessing.

Pure function over records: no I/O, so it is testable and reversible.
"""

from __future__ import annotations

from dataclasses import dataclass

from .manifest import DocumentRecord
from .sources import _extract_issuer


@dataclass(frozen=True)
class RepairMove:
    """A record whose identity changed, and the archive path that must follow it."""

    old_doc_id: str
    new_doc_id: str
    old_rel: str
    new_rel: str


def listing_label(rec: DocumentRecord) -> str:
    for note in rec.notes:
        if note.startswith("listing_label:"):
            return note.split(":", 1)[1].strip()
    return ""


def repair_blank_issuers(
    records: list[DocumentRecord],
) -> tuple[list[DocumentRecord], list[RepairMove], list[str]]:
    """Re-derive identity for records with a blank issuer.

    Returns (repaired_records, moves, unrepairable_doc_ids). Records that are already
    correct are returned untouched. A record whose listing label does not yield a usable
    issuer is left alone and named in `unrepairable` — an unrepaired record with a visible
    reason beats a silently invented company name.
    """
    existing_ids = {r.doc_id for r in records}
    repaired: list[DocumentRecord] = []
    moves: list[RepairMove] = []
    unrepairable: list[str] = []

    for rec in records:
        if rec.issuer_name.strip() and rec.issuer_slug.strip():
            repaired.append(rec)
            continue

        issuer = _extract_issuer(listing_label(rec))
        if len(issuer) < 4:
            unrepairable.append(rec.doc_id)
            repaired.append(rec)
            continue

        new_doc_id, slug = DocumentRecord.build_identity(issuer, rec.filing_date, rec.doc_type)
        # New identity must not land on an id that already belongs to another document.
        clash = new_doc_id != rec.doc_id and new_doc_id in existing_ids
        if clash:
            unrepairable.append(f"{rec.doc_id}=>${new_doc_id}")
            repaired.append(rec)
            continue

        new_rel = f"archive/{slug}/{new_doc_id}.pdf" if rec.local_path else ""
        repaired.append(
            rec.model_copy(
                update={
                    "doc_id": new_doc_id,
                    "issuer_name": issuer,
                    "issuer_slug": slug,
                    "local_path": new_rel,
                    "notes": [*rec.notes, f"identity_repaired_from:{rec.doc_id}"],
                }
            )
        )
        moves.append(
            RepairMove(
                old_doc_id=rec.doc_id,
                new_doc_id=new_doc_id,
                old_rel=rec.local_path,
                new_rel=new_rel,
            )
        )

    return repaired, moves, unrepairable
