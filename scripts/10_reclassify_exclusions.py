#!/usr/bin/env python3
"""P1 — reclassify historical `no_text_layer` exclusions against the *current* filter.

    python scripts/10_reclassify_exclusions.py            # dry-run (default)
    python scripts/10_reclassify_exclusions.py --apply    # write the manifest

Why this exists
---------------
The full crawl (2026-11-24/25) ran under a title filter that was still being fixed.
Public notices and issue advertisements were downloaded before `_NOT_OFFER_MARKERS`
learned to recognise them, so they landed in the manifest as `no_text_layer` (they are
1-page scans) instead of `not_an_offer_document` (they are not offer documents).

That is two facts about the same file, and D30 only ever required the weaker one — an
absent text layer must be *excluded*, not that it be excluded by one particular reason.
This script re-applies the current classifier to every `no_text_layer` record and moves
the ones whose title says "not an offer document" to that reason instead, leaving the
genuine scans (addenda, abridged prospectuses) alone.

It deliberately reclassifies **only** what the title proves. A 1-page scan literally
labelled "DRHP" that is really an abridged prospectus cannot be recovered from the title,
so it stays `no_text_layer` — the honest outcome, not a guess.

Idempotent: a record already carrying the `reclassified:` note is skipped.
"""

from __future__ import annotations

import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

import typer
from rich.console import Console

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from indcorp.ingest.manifest import ExclusionReason, Manifest  # noqa: E402
from indcorp.ingest.sources import _out_of_scope_reason  # noqa: E402

app = typer.Typer(add_completion=False, help=__doc__, no_args_is_help=True)
console = Console()

NOTE_PREFIX = "reclassified:"


def _label(rec) -> str:  # type: ignore[no-untyped-def]
    for n in rec.notes:
        if n.startswith("listing_label:"):
            return n.split("listing_label:", 1)[1]
    return ""


@app.command()
def run(
    manifest_path: Path = typer.Option(Path("data/manifest.jsonl"), "--manifest"),
    apply: bool = typer.Option(False, "--apply", help="Write changes (default is dry-run)."),
) -> None:
    """Move title-proven non-offer-document scans out of the no_text_layer bucket."""
    manifest = Manifest.load(manifest_path)
    moved: list[tuple[str, str]] = []

    for rec in manifest:
        if rec.excluded_reason is not ExclusionReason.NO_TEXT_LAYER:
            continue
        if any(n.startswith(NOTE_PREFIX) for n in rec.notes):
            continue  # already done — idempotent
        label = _label(rec)
        if _out_of_scope_reason(label) != "not_an_offer_document":
            continue
        moved.append((rec.doc_id, label))

    if not moved:
        console.print("nothing to reclassify")
        return

    console.print(f"{len(moved)} record(s) to reclassify:")
    for doc_id, label in moved:
        console.print(f"  [yellow]→[/yellow] {doc_id}\n      was no_text_layer; title={label!r}")

    if not apply:
        console.print("\n[dim]dry-run — re-run with --apply to write[/dim]")
        return

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup = manifest_path.with_suffix(manifest_path.suffix + f".bak-{stamp}")
    shutil.copy2(manifest_path, backup)
    console.print(f"[dim]backup: {backup}[/dim]")

    # Replace in place. `Manifest.add` dedupes by sha256 and would keep the *old*
    # record (the bytes are identical — only the exclusion reason changed), so this
    # maintenance path overwrites the keyed entry directly after re-validating it.
    by_id = manifest._by_id  # noqa: SLF001 — one-off maintenance script
    for doc_id, _ in moved:
        rec = by_id[doc_id]
        updated = rec.model_copy(
            update={
                "excluded_reason": ExclusionReason.NOT_AN_OFFER_DOCUMENT,
                "notes": [
                    *rec.notes,
                    f"{NOTE_PREFIX}not_an_offer_document from no_text_layer "
                    f"(title filter gap; still a {rec.page_count}-page scan)",
                ],
            }
        )
        # Force the D30 contract to re-run on the new record.
        by_id[doc_id] = type(rec).model_validate(updated.model_dump())

    manifest.save(manifest_path)
    stats = manifest.stats()
    console.print(
        f"\nmoved {len(moved)}; by_exclusion_reason={stats['by_exclusion_reason']}"
    )
    console.print(
        f"{stats['in_corpus']} in corpus, {stats['excluded']} excluded "
        f"({stats['exclusion_rate']:.1%}) -> {manifest_path}"
    )


if __name__ == "__main__":
    app()
