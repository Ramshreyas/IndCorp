#!/usr/bin/env python3
"""P2 — segment parsed documents into Schedule VI chapter ranges.

    python scripts/12_segment.py                 # whole corpus (reads data/parsed)
    python scripts/12_segment.py --limit 200     # first N docs (fast sanity run)
    python scripts/12_segment.py --doc-id <id>   # one document, printed to stdout
    python scripts/12_segment.py --dry-run       # list docs that would be written

Reads the P2 parser output (`data/parsed/<doc_id>/document.json`) and writes
`data/sections/<doc_id>.json` (the `DocumentSections` shape from `sections.py`). P3
uses it to chunk section-aware and to fill `evidence[*].section`.

Idempotent: an existing output file is overwritten (segmentation is cheap — JSON parse
only — so a re-run is harmless and always reflects the current parser output). Writes
atomically so a crash cannot leave a half file.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import typer
from rich.console import Console

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from indcorp.ingest.sections import segment_document, to_dict

app = typer.Typer(add_completion=False, help=__doc__, no_args_is_help=True)
console = Console()


def _load_doc(parsed_dir: Path, doc_id: str) -> dict | None:
    f = parsed_dir / doc_id / "document.json"
    if not f.exists():
        return None
    return json.loads(f.read_text())


def _segment(doc: dict) -> dict:
    pages = [(p["page_no"], p["text"]) for p in doc.get("pages", [])]
    tables = doc.get("tables", [])
    ds = segment_document(doc.get("doc_id", ""), pages, tables, page_count=doc.get("page_count"))
    return to_dict(ds)


def _write(obj: dict, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp = out_dir / (obj["doc_id"] + ".json.tmp")
    final = out_dir / (obj["doc_id"] + ".json")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2))
    os.replace(tmp, final)


@app.command()
def run(
    parsed_dir: Path = typer.Option(Path("data/parsed"), "--parsed-dir"),
    out_dir: Path = typer.Option(Path("data/sections"), "--out-dir"),
    limit: int = typer.Option(0, "--limit", help="Max docs; 0 = all."),
    doc_id: str = typer.Option("", "--doc-id", help="Segment one doc, print JSON."),
    dry_run: bool = typer.Option(False, "--dry-run"),
) -> None:
    """Segment every parsed doc into Schedule VI chapter ranges."""
    if doc_id:
        doc = _load_doc(parsed_dir, doc_id)
        if doc is None:
            console.print(f"[red]not found:[/red] {parsed_dir / doc_id}")
            raise typer.Exit(code=2)
        console.print_json(json.dumps(_segment(doc)))
        return

    doc_ids = sorted(p.name for p in parsed_dir.iterdir() if (p / "document.json").exists())
    if limit:
        doc_ids = doc_ids[:limit]
    if dry_run:
        console.print(f"would segment {len(doc_ids)} docs from {parsed_dir} -> {out_dir}")
        return

    ok = err = fallback = 0
    n_sec = 0
    t0 = time.time()
    for doc_id_ in doc_ids:
        try:
            doc = _load_doc(parsed_dir, doc_id_)
            if doc is None:
                continue
            obj = _segment(doc)
            _write(obj, out_dir)
            ok += 1
            n_sec += len(obj["sections"])
            if obj["fallback"]:
                fallback += 1
        except Exception as exc:  # a bad doc must not kill the batch
            err += 1
            console.print(f"[red]-[/red] {doc_id_}: {type(exc).__name__}: {exc}")

    dt = time.time() - t0
    avg = (n_sec / ok) if ok else 0.0
    console.print(
        f"done: {ok} ok ({fallback} fallback), {err} errors, "
        f"{n_sec} sections total ({avg:.1f}/doc) in {dt:.1f}s"
    )


if __name__ == "__main__":
    app()
