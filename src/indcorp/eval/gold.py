"""Gold-set data contract — the validator that runs on every annotation save (D20).

A gold label is a `DRHPExtraction` payload (the current schema version) plus provenance
metadata. Two rules govern it, and this module enforces the mechanical half:

* **Schema validity (D20).** The payload must validate against the schema with
  `extra="forbid"` — a malformed annotation cannot enter the gold set.
* **Provenance (AGENTS.md 9).** Every extracted leaf must carry an `evidence` entry with a
  verbatim `quote`. This module *reports* gaps; it does not hard-fail on them, because the
  schema's parallel channels and bookkeeping fields are legitimately unevidenced.

This module does **not** produce labels — gold labels are human-produced (AGENTS.md 2). It
only defines the shape a human must fill and the checks that run on save.
"""

from __future__ import annotations

import importlib.util
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError

# The schema version the gold set is currently pinned to. Bumping the schema version bumps
# this constant and invalidates the gold set against older labels (schema README rule 3).
GOLD_SCHEMA_VERSION = "0.11.0"

_REPO_ROOT = Path(__file__).resolve().parents[3]
_SCHEMA_FILE = _REPO_ROOT / "docs" / "schema" / f"v{GOLD_SCHEMA_VERSION.rsplit('.', 1)[0]}" / "drhp.py"

# --- load the extraction schema by path, so the gold contract is the real schema ------------


def _load_schema_module():
    spec = importlib.util.spec_from_file_location(f"drhp_gold_{GOLD_SCHEMA_VERSION}", _SCHEMA_FILE)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    if mod.SCHEMA_VERSION != GOLD_SCHEMA_VERSION:
        raise SystemExit(
            f"gold contract pins v{GOLD_SCHEMA_VERSION} but {_SCHEMA_FILE} says {mod.SCHEMA_VERSION}"
        )
    return mod


_schema = _load_schema_module()
DRHPExtraction = _schema.DRHPExtraction
SCHEMA_VERSION = _schema.SCHEMA_VERSION


# --- the gold label --------------------------------------------------------


class GoldLabel(BaseModel):
    """One human-produced gold annotation of one document.

    `extraction` is the full labelled payload. The metadata records who, when and against
    which schema version, so no label can silently drift across schema bumps.
    """

    model_config = ConfigDict(extra="forbid")

    doc_id: str
    annotator: str = Field(default="", description="Annotator id (never a model).")
    annotated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    schema_version: str = GOLD_SCHEMA_VERSION
    extraction: DRHPExtraction
    notes: str = Field(default="", max_length=2000)


# --- validation ------------------------------------------------------------


def validate_gold_label(label: GoldLabel) -> tuple[bool, list[str], list[str]]:
    """Run the save gate. Returns (ok, errors, missing_evidence).

    `ok` is the hard gate: schema-valid and schema-version match. `missing_evidence` is the
    advisory provenance report — a non-empty list means the label must not be merged without
    the annotator addressing each pointer (AGENTS.md 9).
    """
    errors: list[str] = []
    if label.schema_version != GOLD_SCHEMA_VERSION:
        errors.append(
            f"schema_version {label.schema_version!r} != gold {GOLD_SCHEMA_VERSION!r}"
        )
    try:
        # DRHPExtraction validates on construction (extra="forbid"); this is a belt-and-braces
        # re-check so a payload built elsewhere and assigned still fails cleanly here.
        _ = DRHPExtraction.model_validate(label.extraction.model_dump())
    except ValidationError as exc:
        errors.append(f"extraction invalid: {exc.errors()[:5]}")
    missing = missing_evidence(label.extraction)
    return (not errors), errors, missing


def missing_evidence(extraction: DRHPExtraction) -> list[str]:
    """JSON Pointers of leaves a human actually extracted but did not evidence (advisory).

    "Extracted" is defined by comparing the payload against an all-defaults reference
    `DRHPExtraction()`: a leaf that differs from its default is content the annotator
    filled, and therefore owes an `evidence` entry (AGENTS.md 9). A leaf left at its default
    is not flagged — the guideline instead requires "absent / not stated" disclosures to go
    to `disclosure_gaps` rather than silently sitting at defaults (AGENTS.md 10).

    Skips the four parallel channels and the two bookkeeping fields, which are never
    evidence-keyed leaves themselves.
    """
    exclude = {
        "evidence",
        "disclosure_gaps",
        "placeholders",
        "caveats",
        "schema_version",
        "extraction_pass",
    }
    evidence: dict[str, Any] = extraction.evidence or {}
    ref = DRHPExtraction()
    missing: list[str] = []

    def walk(node: Any, refnode: Any, ptr: str) -> None:
        # Money (and any Money-shaped leaf) is a single evidence-bearing leaf.
        if isinstance(node, _schema.Money):
            if node != refnode and ptr not in evidence:
                missing.append(ptr)
            return
        if isinstance(node, BaseModel):
            # An optional sub-model filled by the annotator has `None` on the all-defaults
            # reference; compare its leaves against a fresh default instance of the same model,
            # not against None (which would flag every defaulted leaf as missing evidence).
            if not isinstance(refnode, type(node)):
                refnode = type(node)()
            for name, _field in type(node).model_fields.items():
                if name in exclude:
                    continue
                walk(getattr(node, name), getattr(refnode, name, None), f"{ptr}/{name}")
            return
        if isinstance(node, list):
            if node and not isinstance(node[0], BaseModel):
                # A list of scalars (e.g. `list[str]`) is a single leaf, evidenced at the
                # field pointer — do not descend into the individual strings.
                if node != refnode and ptr not in evidence:
                    missing.append(ptr)
                return
            # Each element is compared against its own default (a fresh instance of the
            # element model), NOT against None: a partially-filled block must flag only the
            # leaves the annotator actually set, not every default leaf in the container.
            for i, v in enumerate(node):
                if isinstance(refnode, list) and i < len(refnode):
                    rv = refnode[i]
                elif isinstance(v, BaseModel):
                    rv = type(v)()
                else:
                    rv = None
                walk(v, rv, f"{ptr}/{i}")
            return
        if node != refnode and ptr not in evidence:
            missing.append(ptr)

    walk(extraction, ref, "")
    return sorted(missing)


def evidence_quote_check(extraction: DRHPExtraction) -> list[str]:
    """JSON Pointers whose `evidence` entry exists but has an empty `quote` (AGENTS.md 9:
    "a span with no quote is worthless")."""
    return sorted(
        ptr
        for ptr, span in (extraction.evidence or {}).items()
        if not (span and getattr(span, "quote", "") and str(getattr(span, "quote", "")).strip())
    )
