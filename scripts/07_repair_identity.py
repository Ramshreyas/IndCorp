#!/usr/bin/env python3
"""Repair manifest records whose issuer name failed to parse (see ingest/repair.py).

    python scripts/07_repair_identity.py --manifest data/manifest.jsonl
    python scripts/07_repair_identity.py --manifest data/manifest.jsonl --dry-run
    python scripts/07_repair_identity.py --manifest data/manifest.jsonl --migrate-batch 2022

Only safe to run when no crawl is writing the manifest — a running crawler holds its own
in-memory copy and rewrites the file after every document, which would revert the repair.
`scripts/post_crawl.sh` enforces that ordering; a human should too.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import typer
from rich.console import Console

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from indcorp.ingest.manifest import DocumentRecord, Manifest  # noqa: E402
from indcorp.ingest.repair import repair_blank_issuers  # noqa: E402

app = typer.Typer(add_completion=False, help=__doc__)
console = Console()


@app.command()
def main(
    manifest_path: Path = typer.Option(Path("data/manifest.jsonl"), "--manifest"),
    data_root: Path = typer.Option(Path("data"), help="Archive root that paths are relative to."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Report only; change nothing."),
    migrate_batch: str = typer.Option(
        "",
        "--migrate-batch",
        help="Copy repaired bytes to the new path instead of moving (slower, safer on FAT).",
    ),
) -> None:
    m = Manifest.load(manifest_path)
    records = list(m)
    repaired, moves, unrepairable = repair_blank_issuers(records)

    if not moves and not unrepairable:
        console.print(f"[green]nothing to repair[/green] ({len(records)} records)")
        return

    console.print(f"repairs: {len(moves)}   unrepairable: {len(unrepairable)}")
    for mv in moves:
        console.print(f"  {mv.old_doc_id}\n  -> {mv.new_doc_id}")
    for bad in unrepairable:
        console.print(f"  [yellow]left alone[/yellow] {bad}")

    if dry_run:
        console.print("[yellow]dry run[/yellow] — nothing written")
        return

    if moves:
        repaired_by_id = {r.doc_id for r in repaired}
        fresh = Manifest([r for r in repaired if r.doc_id in repaired_by_id])
        # Files first: a record pointing at a moved file is recoverable, a file with no
        # record is lost.
        for mv in moves:
            src = data_root / mv.old_rel
            dst = data_root / mv.new_rel
            if not mv.old_rel or not src.exists() or src == dst:
                continue
            dst.parent.mkdir(parents=True, exist_ok=True)
            if migrate_batch:
                shutil.copy2(src, dst)
            else:
                shutil.move(str(src), str(dst))
        fresh.save(manifest_path)

    stats = Manifest.load(manifest_path).stats() if moves else m.stats()
    console.print(
        f"manifest: {stats['in_corpus']} in corpus, {stats['excluded']} excluded -> {manifest_path}"
    )


if __name__ == "__main__":
    app()
