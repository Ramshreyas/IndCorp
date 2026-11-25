#!/usr/bin/env python3
"""P2 — run the Docling parser over corpus documents and write structured output.

    python scripts/08_parse.py --doc-id <doc_id> [--manifest data/manifest.jsonl]
    python scripts/08_parse.py --path data/samples/JSW_Cement_RHP.pdf

Output (per document) is written under `data/parsed/<doc_id>/`:

    document.md    full markdown, tables as pipe tables (human review / text pipeline)
    document.json  page-provenance text + recovered tables as 2D grids (feeds P3)

Born-digital only (D30): `text_layer=absent` records are excluded at P1 and must not
be parsed here. `partial` is allowed (born-digital pages still carry text).
"""

from __future__ import annotations

import sys
from pathlib import Path

import typer
from rich.console import Console

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from indcorp.ingest.manifest import DocumentRecord, Manifest, TextLayer
from indcorp.ingest.parse import parse_pdf_path, write_parsed

app = typer.Typer(add_completion=False, help=__doc__)
console = Console()


def _record_for_doc_id(manifest: Manifest, doc_id: str) -> DocumentRecord | None:
    for rec in manifest:
        if rec.doc_id == doc_id:
            return rec
    return None


def _write(doc, out_dir: Path) -> None:
    write_parsed(doc, out_dir)
    console.print(
        f"[green]+[/green] {doc.doc_id}: {doc.page_count}pp, "
        f"{len(doc.pages)} text pages, {len(doc.tables)} tables -> {out_dir}"
    )


@app.command()
def run(
    doc_id: str = typer.Option("", "--doc-id", help="Manifest doc_id to parse."),
    path: Path = typer.Option(None, "--path", help="Parse a PDF path directly (bypasses manifest)."),
    manifest_path: Path = typer.Option(Path("data/manifest.jsonl"), "--manifest"),
    out_dir: Path = typer.Option(None, "--out-dir", help="Override output dir."),
) -> None:
    """Parse one born-digital document (by doc_id, or by explicit --path)."""
    if bool(doc_id) == bool(path):
        raise typer.BadParameter("pass exactly one of --doc-id or --path")

    if path:
        doc = parse_pdf_path(path, doc_id=path.stem)
        target = out_dir or (Path("data") / "parsed" / doc.doc_id)
        _write(doc, target)
        return

    manifest = Manifest.load(manifest_path)
    rec = _record_for_doc_id(manifest, doc_id)
    if rec is None:
        raise typer.BadParameter(f"doc_id {doc_id!r} not in {manifest_path}")

    if rec.text_layer is TextLayer.ABSENT:
        console.print(f"[red]refusing:[/red] {doc_id} is text_layer=absent (D30 — no OCR path)")
        raise typer.Exit(code=2)

    pdf = Path("data") / rec.local_path
    if not pdf.exists():
        console.print(f"[red]missing:[/red] {pdf}")
        raise typer.Exit(code=2)

    doc = parse_pdf_path(pdf, doc_id=rec.doc_id)
    target = out_dir or (Path("data") / "parsed" / rec.doc_id)
    _write(doc, target)


if __name__ == "__main__":
    app()
