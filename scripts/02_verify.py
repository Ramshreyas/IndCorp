#!/usr/bin/env python3
"""Verify the local archive against the manifest.

    python scripts/02_verify.py --manifest data/manifest.jsonl

Fails loudly on any of:
  * a recorded local file that is missing
  * a SHA-256 mismatch between disk and manifest
  * a duplicate hash under two doc_ids (identity bug, roadmap R5)
  * a record with no hash (unshipped document)

This is the "ship what you hash" check (AGENTS.md rule 7). Run it before every
release and in CI.
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import typer
from rich.console import Console

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from indcorp.ingest import Manifest  # noqa: E402

app = typer.Typer(add_completion=False)
console = Console()


@app.command()
def main(manifest_path: Path = typer.Option(Path("data/manifest.jsonl"), "--manifest")) -> None:
    manifest = Manifest.load(manifest_path)
    if not len(manifest):
        console.print(f"[yellow]empty manifest at {manifest_path}[/yellow]")
        raise typer.Exit(code=1)

    problems: list[str] = []
    seen: dict[str, str] = {}

    for rec in manifest:
        if not rec.sha256:
            problems.append(f"{rec.doc_id}: no sha256")
        elif rec.sha256 in seen:
            problems.append(f"{rec.doc_id}: duplicate hash of {seen[rec.sha256]} (R5)")
        else:
            seen[rec.sha256] = rec.doc_id

        if not rec.local_path:
            problems.append(f"{rec.doc_id}: no local_path")
            continue

        path = Path("data") / rec.local_path
        if not path.exists():
            problems.append(f"{rec.doc_id}: missing file {path}")
            continue

        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != rec.sha256:
            problems.append(f"{rec.doc_id}: hash mismatch (disk {digest[:12]}… != record)")

    if problems:
        console.print(f"[red]{len(problems)} problem(s):[/red]")
        for p in problems:
            console.print(f"  - {p}")
        raise typer.Exit(code=1)

    console.print(f"[green]OK[/green] {len(manifest)} documents verified against {manifest_path}")


if __name__ == "__main__":
    app()
