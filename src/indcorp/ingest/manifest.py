"""The corpus manifest — the reproducibility backbone of the project.

Every document in the corpus is described by one `DocumentRecord`. The manifest is
append-only JSONL so it diffs cleanly and survives partial writes. Rules:

* SHA-256 is computed over the **source PDF bytes**, never over parsed text.
* A document's identity is `(issuer_slug, filing_date, doc_type, version)`. One IPO
  emits DRHP -> addendum -> revised DRHP -> RHP -> prospectus; conflating them leaks
  a prospectus into a DRHP eval split (roadmap R5).
* Duplicate content (same hash, different URL) is collapsed and the alternate URL is
  kept as a provenance note rather than a second record.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from datetime import date, datetime, timezone
from enum import Enum
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, field_validator


class DocType(str, Enum):
    """Mirrors `docs/schema/v0/drhp.py::DocType`. Keep the two in sync."""

    DRHP = "drhp"
    REVISED_DRHP = "revised_drhp"
    ADDENDUM = "addendum"
    RHP = "rhp"
    PROSPECTUS = "prospectus"
    ABRIDGED_PROSPECTUS = "abridged_prospectus"
    UNKNOWN = "unknown"


class SourceSite(str, Enum):
    SEBI = "sebi"
    BSE = "bse"
    NSE = "nse"
    ISSUER = "issuer"
    LEAD_MANAGER = "lead_manager"


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


class DocumentRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # identity
    doc_id: str = Field(description="Stable id: <issuer-slug>_<filing-date>_<doc-type>_<version>")
    issuer_name: str = ""
    issuer_slug: str = ""
    cin: str = ""
    doc_type: DocType = DocType.UNKNOWN
    version: str = "v1"
    filing_date: date | None = None

    # provenance of the bytes
    source_url: str = ""
    source_site: SourceSite = SourceSite.ISSUER
    retrieved_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc), description="UTC."
    )
    http_status: int = 0
    sha256: str = ""
    size_bytes: int = Field(default=0, ge=0)
    page_count: int = Field(default=0, ge=0)

    # local archive (relative to data/)
    local_path: str = ""
    content_type: str = ""

    # bookkeeping
    notes: list[str] = Field(default_factory=list)

    @field_validator("sha256")
    @classmethod
    def _hash_shape(cls, v: str) -> str:
        if v and (len(v) != 64 or any(c not in "0123456789abcdef" for c in v)):
            raise ValueError("sha256 must be 64 lowercase hex characters")
        return v

    @classmethod
    def build_identity(
        cls, issuer_name: str, filing_date: date | None, doc_type: DocType, version: str = "v1"
    ) -> tuple[str, str]:
        slug = slugify(issuer_name)
        dt = filing_date.isoformat() if filing_date else "undated"
        return f"{slug}_{dt}_{doc_type.value}_{version}", slug


class Manifest:
    """Append-only collection of `DocumentRecord`, keyed by doc_id, deduped by sha256."""

    def __init__(self, records: list[DocumentRecord] | None = None) -> None:
        self._by_id: dict[str, DocumentRecord] = {}
        self._hash_to_id: dict[str, str] = {}
        for rec in records or []:
            self.add(rec)

    def __len__(self) -> int:
        return len(self._by_id)

    def __iter__(self):  # type: ignore[no-untyped-def]
        return iter(self._by_id.values())

    def add(self, record: DocumentRecord) -> str:
        """Add a record. Returns the winning doc_id after duplicate resolution."""
        if record.sha256 and record.sha256 in self._hash_to_id:
            winner = self._hash_to_id[record.sha256]
            existing = self._by_id[winner]
            if record.source_url and record.source_url not in existing.notes:
                existing.notes.append(f"duplicate_url:{record.source_url}")
            return winner

        existing = self._by_id.get(record.doc_id)
        if existing and existing.sha256 and existing.sha256 != record.sha256:
            raise ValueError(
                f"doc_id collision with differing content: {record.doc_id}. "
                "Bump `version` — this is exactly the DRHP/RHP conflation R5 warns about."
            )

        self._by_id[record.doc_id] = record
        if record.sha256:
            self._hash_to_id[record.sha256] = record.doc_id
        return record.doc_id

    def get(self, doc_id: str) -> DocumentRecord | None:
        return self._by_id.get(doc_id)

    def by_sha(self, sha256: str) -> DocumentRecord | None:
        doc_id = self._hash_to_id.get(sha256)
        return self._by_id.get(doc_id) if doc_id else None

    # -- persistence -------------------------------------------------------

    @classmethod
    def load(cls, path: Path | str) -> Manifest:
        path = Path(path)
        if not path.exists():
            return cls()
        records = [
            DocumentRecord.model_validate_json(line)
            for line in path.read_text().splitlines()
            if line.strip()
        ]
        return cls(records)

    def save(self, path: Path | str) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w") as fh:
            for rec in sorted(self._by_id.values(), key=lambda r: r.doc_id):
                fh.write(rec.model_dump_json() + "\n")

    # -- reporting ---------------------------------------------------------

    def stats(self) -> dict[str, object]:
        docs = list(self._by_id.values())
        return {
            "documents": len(docs),
            "unique_hashes": len(self._hash_to_id),
            "total_mb": round(sum(d.size_bytes for d in docs) / (1024 * 1024), 1),
            "by_type": dict(Counter(d.doc_type.value for d in docs)),
            "by_site": dict(Counter(d.source_site.value for d in docs)),
            "undated": sum(1 for d in docs if d.filing_date is None),
            "missing_hash": sum(1 for d in docs if not d.sha256),
            "zero_page": sum(1 for d in docs if d.page_count == 0),
        }


def write_jsonl(records: list[dict], path: Path | str) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as fh:
        for rec in records:
            fh.write(json.dumps(rec, default=str) + "\n")
